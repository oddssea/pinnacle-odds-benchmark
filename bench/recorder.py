"""Records one feed into a file, in a process of its own, so nothing the other feed does delays this one's stamps.

Each message is stamped with time.perf_counter_ns() as soon as it arrives and written as it came. Nothing is parsed
while recording except messages short enough to be a ping. perf_counter is monotonic and the same clock in every
process on the machine, so the two feeds' stamps compare directly.

The file is gzip, one JSON list per line:
    [t, "start", {"feed": name, "wall": unix time at t}]
    [t, "connected", {"handshake_ms": ..., "edge": the CDN data centre that answered, if any}]
    [t, "f", message text]
    [t, "closed", {"reason": ...}]"""
import asyncio
import gzip
import json
import time

import websockets

from .feed import RECONNECT, OddsFeed

SILENT_S = 60           # a connection that sends nothing for this long is opened again
FIRST_WAIT_S = 2
MAX_WAIT_S = 60
STABLE_S = 60           # a connection that lasted this long starts the waits from FIRST_WAIT_S again
CONTROL_SIZE = 1000     # messages shorter than this are offered to the feed's control()


def now() -> int:
    return time.perf_counter_ns()


class Recorder:
    def __init__(self, feed: OddsFeed, proxy: str | None, path: str):
        self.feed = feed
        self.proxy = proxy
        self.path = path
        self.stats = {"feed": feed.name, "frames": 0, "connects": 0, "closes": [], "connected_s": 0.0,
                      "handshake_ms": [], "edges": []}

    async def record(self, deadline: int) -> dict:
        """Record until perf_counter_ns() reaches deadline, connecting again after any failure. Returns the stats."""
        self.file = gzip.open(self.path, "wt", encoding="utf-8", compresslevel=1)
        with self.file:
            self.write(now(), "start", {"feed": self.feed.name, "wall": time.time()})
            wait = FIRST_WAIT_S
            while now() < deadline:
                opened, reason = await self.connection(deadline)
                closed = now()
                if opened is not None:
                    self.write(closed, "closed", {"reason": reason})
                    self.stats["connected_s"] += (closed - opened) / 1e9
                    if closed - opened > STABLE_S * 1e9:
                        wait = FIRST_WAIT_S
                if reason == "end":
                    break
                self.stats["closes"].append(reason)
                print(f"{self.feed.name}: {reason}", flush=True)
                if reason == "asked to reconnect":
                    continue
                await asyncio.sleep(max(0.0, min(wait, (deadline - now()) / 1e9)))
                wait = min(wait * 2, MAX_WAIT_S)
        self.stats["connected_s"] = round(self.stats["connected_s"], 1)
        return self.stats

    async def connection(self, deadline: int) -> tuple[int | None, str]:
        """One connection, until it ends. Returns when it opened (None if it never did) and why it ended."""
        began, opened = now(), None
        try:
            async with websockets.connect(self.feed.url(), additional_headers=self.feed.headers(), proxy=self.proxy,
                                          compression=None, max_size=None, open_timeout=30) as ws:
                opened = now()
                # Behind Cloudflare, the cf-ray header ends with the data centre's code.
                edge = (ws.response.headers.get("cf-ray") or "").rpartition("-")[2] or None
                handshake_ms = round((opened - began) / 1e6)
                self.write(opened, "connected", {"handshake_ms": handshake_ms, "edge": edge})
                self.stats["connects"] += 1
                self.stats["handshake_ms"].append(handshake_ms)
                if edge and edge not in self.stats["edges"]:
                    self.stats["edges"].append(edge)
                await ws.send(self.feed.subscribe())
                return opened, await self.receive(ws, deadline)
        except websockets.InvalidStatus as e:
            return opened, f"HTTP {e.response.status_code}"
        except Exception as e:      # whatever happens, the recording goes on
            return opened, type(e).__name__

    async def receive(self, ws, deadline: int) -> str:
        while (left_s := (deadline - now()) / 1e9) > 0:
            try:
                message = await asyncio.wait_for(ws.recv(), min(left_s, SILENT_S))
            except TimeoutError:
                return "silent" if now() < deadline else "end"
            t = now()
            if isinstance(message, bytes):
                message = message.decode("utf-8", "replace")
            self.write(t, "f", message)
            self.stats["frames"] += 1
            if len(message) < CONTROL_SIZE:
                try:
                    answer = self.feed.control(json.loads(message))
                except ValueError:
                    continue
                if answer is RECONNECT:
                    return "asked to reconnect"
                if answer is not None:
                    await ws.send(answer)
        return "end"

    def write(self, *row):
        self.file.write(json.dumps(row, separators=(",", ":")) + "\n")


def record(feed: OddsFeed, proxy: str | None, path: str, deadline: int) -> dict:
    """Record one feed until deadline. The entry point of a recorder process."""
    return asyncio.run(Recorder(feed, proxy, path).record(deadline))
