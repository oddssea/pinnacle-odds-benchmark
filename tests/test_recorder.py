"""The recorder against a local server: pings answered, every message stamped and written, a dropped connection
opened again, and the recording read back."""
import asyncio
import json
import os
import tempfile
import unittest

import websockets

from bench.compare import changes
from bench.normalize import read
from bench.recorder import Recorder, now
from feeds import PinnoddsFeed


def rec(price):
    return {"id": 5, "parentId": 77, "units": "Regular", "isLive": True, "type": "matchup", "markets": [
        {"type": "moneyline", "period": 0, "prices": [{"designation": "home", "price": price},
                                                      {"designation": "away", "price": -price - 20}]}]}


class LocalFeed(PinnoddsFeed):
    port = 0

    def url(self):
        return f"ws://127.0.0.1:{self.port}"


class Recording(unittest.TestCase):
    def test_record_and_read(self):
        pongs, connections = [], []

        async def serve(ws):
            connections.append(json.loads(await ws.recv()))
            await ws.send(json.dumps({"type": "snapshot", "sport_id": 1, "events": [rec(100)]}))
            await ws.send(json.dumps({"type": "ping"}))
            pongs.append(json.loads(await ws.recv()))
            for price in (110, 120):
                await asyncio.sleep(0.05)
                await ws.send(json.dumps({"type": "live", "op": "upd", "sport_id": 1, "rec": rec(price)}))
            if len(connections) == 1:
                return                                  # the first connection ends: the recorder opens another
            await asyncio.sleep(5)

        async def main(path):
            async with websockets.serve(serve, "127.0.0.1", 0) as server:
                LocalFeed.port = server.sockets[0].getsockname()[1]
                return await Recorder(LocalFeed("k"), None, path).record(now() + 3 * 10**9)

        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.frames.gz")
            stats = asyncio.run(main(path))
            quotes, info = read(path, LocalFeed(""))
        self.assertEqual(len(connections), 2)
        self.assertEqual(pongs, [{"type": "pong"}, {"type": "pong"}])
        self.assertEqual(stats["connects"], 2)
        self.assertEqual(info["frames"], 8)
        self.assertEqual(info["unreadable"], 0)
        # the second connection's snapshot resends price 100: a snapshot, never a change
        self.assertEqual([q.prices[0] for q in quotes], [2.0, 2.1, 2.2, 2.0, 2.1, 2.2])
        self.assertEqual([q.snapshot for q in quotes], [True, False, False, True, False, False])
        self.assertEqual(changes(quotes, quotes[0].t - 10**11), [quotes[1], quotes[2], quotes[4], quotes[5]])


if __name__ == "__main__":
    unittest.main()
