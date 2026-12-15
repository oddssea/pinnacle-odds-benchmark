"""A recording read back into quotes through its feed's class."""
import gzip
import json
import os
import zlib

from feeds import FEEDS
from .feed import OddsFeed, Quote


def rows(path: str):
    """A recording's rows. A file cut short (the machine stopped mid-write) ends at its last whole row."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except ValueError:
                    return
    except (EOFError, zlib.error):
        return


def read(path: str, feed: OddsFeed) -> tuple[list[Quote], dict]:
    """The recording's quotes in arrival order, and what was read: where it starts, its frames and how many of them
    the feed's class failed on.

    A market repeated at the price it already had is left out. The oddssea stream resends a whole event for one
    change, so this keeps a slot's quotes small."""
    quotes, last = [], {}
    info = {"start": None, "frames": 0, "unreadable": 0}
    for t, kind, data in rows(path):
        if kind == "start":
            info["start"] = t
        elif kind == "connected":
            feed.reset()
        elif kind == "f":
            info["frames"] += 1
            try:
                for q in feed.quotes(json.loads(data), t):
                    # A market with a side missing has no price to compare.
                    if q.prices[0] is None or q.prices[1] is None:
                        continue
                    if last.get((q.phase, q.market)) != q.prices:
                        last[(q.phase, q.market)] = q.prices
                        quotes.append(q)
            except Exception:
                info["unreadable"] += 1
    return quotes, info


def read_slot(run_dir: str, run: dict, slot: dict) -> list[tuple[list[Quote], dict]]:
    """Both feeds' recordings of a slot, in the order of run["feeds"]."""
    return [read(os.path.join(run_dir, slot["files"][name]), FEEDS[name]("")) for name in run["feeds"]]
