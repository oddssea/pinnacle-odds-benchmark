"""Record oddssea and another feed side by side, in slots that take the locations in turn.

    python -m bench.run FEED HOURS [--slot-minutes 60] [--direct] [--dirty]

FEED is a file in feeds/ (pinnodds, pinnfeed). Keys come from the environment: ODDSSEA_KEY and <FEED>_KEY. Each
location is a proxy in proxies/locations.json; --direct records from this machine's own connection instead. Every
slot's recordings go in runs/<feed>-<start>/ with run.json, which says what was run and how it went. The run refuses
to start on uncommitted changes, so a run always names the exact code that recorded it (--dirty for a test)."""
import argparse
import json
import math
import multiprocessing
import os
import platform
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import websockets

from feeds import FEEDS
from .recorder import now, record

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def locations(direct: bool) -> list[dict]:
    if direct:
        return [{"id": "direct", "url": None}]
    with open(os.path.join(ROOT, "proxies", "locations.json"), encoding="utf-8") as fh:
        return json.load(fh)


def exit_of(proxy: str) -> dict:
    """Where a proxy's traffic leaves from, or {} if it doesn't answer."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    for attempt in range(3):
        if attempt:
            time.sleep(5)
        try:
            with opener.open("https://ipinfo.io/json", timeout=20) as r:
                where = json.load(r)
            return {"country": where.get("country", "").lower(), "city": where.get("city"),
                    "region": where.get("region")}
        except OSError:
            pass
    return {}


def record_slot(slot: dict, location: dict, keys: dict[str, str], folder: str, deadline: int) -> None:
    """Record both feeds through the location's proxy until deadline, each in a process of its own."""
    slot["files"] = {name: f"{slot['slot']:02d}-{location['id']}-{name}.frames.gz" for name in keys}
    with ProcessPoolExecutor(len(keys), mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = {name: pool.submit(record, FEEDS[name](key), location["url"],
                                     os.path.join(folder, slot["files"][name]), deadline)
                   for name, key in keys.items()}
        slot["feeds"] = {}
        for name, future in futures.items():
            try:
                slot["feeds"][name] = future.result()
            except Exception as e:
                slot["feeds"][name] = {"error": f"the recorder stopped: {type(e).__name__}"}


def main():
    parser = argparse.ArgumentParser(description="Record oddssea and another feed side by side.")
    parser.add_argument("feed", choices=sorted(name for name in FEEDS if name != "oddssea"))
    parser.add_argument("hours", type=float)
    parser.add_argument("--slot-minutes", type=float, default=60)
    parser.add_argument("--direct", action="store_true", help="no proxies: this machine's own connection")
    parser.add_argument("--dirty", action="store_true",
                        help="allow uncommitted changes (a test, never a published run)")
    args = parser.parse_args()

    if sys.version_info < (3, 13):
        sys.exit("Python 3.13 or newer is needed (on Windows earlier versions' clock is too coarse)")
    keys = {name: os.environ.get(f"{name.upper()}_KEY") for name in ("oddssea", args.feed)}
    if not all(keys.values()):
        sys.exit("set " + " and ".join(f"{name.upper()}_KEY" for name in keys))
    dirty = bool(git("status", "--porcelain"))
    if dirty and not args.dirty:
        sys.exit("uncommitted changes: commit them first (or --dirty for a test)")

    places = locations(args.direct)
    folder = os.path.join(ROOT, "runs", f"{args.feed}-{datetime.now(timezone.utc):%Y%m%dT%H%M}")
    os.makedirs(folder, exist_ok=True)
    run = {"feeds": list(keys), "commit": git("rev-parse", "HEAD"), "dirty": dirty,
           "python": platform.python_version(), "websockets": websockets.__version__, "system": platform.system(),
           "started": utc(time.time()), "slot_minutes": args.slot_minutes, "slots": []}

    slot_ns = int(args.slot_minutes * 60e9)
    origin = now()
    for i in range(math.ceil(args.hours * 60 / args.slot_minutes)):
        location = places[i % len(places)]
        deadline = origin + (i + 1) * slot_ns
        slot = {"slot": i, "location": location["id"], "start": utc(time.time())}
        if location["url"]:
            slot["exit"] = exit_of(location["url"])
        if location["url"] and slot["exit"].get("country") != location["id"]:
            slot["skipped"] = "the proxy's exit isn't in the location's country (or didn't answer)"
            print(f"slot {i} ({location['id']}): skipped, {slot['skipped']}", flush=True)
            time.sleep(max(0.0, (deadline - now()) / 1e9))
        else:
            print(f"slot {i} ({location['id']}): recording until {utc(time.time() + (deadline - now()) / 1e9)}",
                  flush=True)
            record_slot(slot, location, keys, folder, deadline)
            slot["end"] = utc(time.time())
        run["slots"].append(slot)
        with open(os.path.join(folder, "run.json"), "w", encoding="utf-8") as fh:
            json.dump(run, fh, indent=1)
    print(f"done: {folder}", flush=True)


if __name__ == "__main__":
    main()
