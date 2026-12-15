"""A recording read back into quotes through its feed's class."""
import gzip
import json
import os
import zlib
from dataclasses import replace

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
                for q in feed.quotes(feed.parse(data), t):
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
    """Both feeds' recordings of a slot, in the order of run["feeds"].

    A feed with match_ids names a match by its prematch id or by its in-play event's id, so there oddssea's side is
    keyed by the matchId, and the other feed's ids are put through oddssea's table of each event's matchId.

    A feed whose prices carry fewer than three decimal places has both feeds' prices rounded to its places: the same
    rule for both, so a change neither feed can show at that precision is a change for neither."""
    by_match = any(FEEDS[name].match_ids for name in run["feeds"])
    feeds = [FEEDS[name]("", by_match=by_match) if name == "oddssea" else FEEDS[name]("") for name in run["feeds"]]
    read_back = [read(os.path.join(run_dir, slot["files"][name]), feed) for name, feed in zip(run["feeds"], feeds)]
    if by_match:
        matches = next(feed.matches for feed in feeds if feed.name == "oddssea")
        read_back = [(quotes if feed.name == "oddssea" else [as_match(q, matches) for q in quotes], info)
                     for feed, (quotes, info) in zip(feeds, read_back)]
    places = min(feed.price_places for feed in feeds)
    if places < 3:
        read_back = [([rounded(q, places) for q in quotes], info) for quotes, info in read_back]
    return read_back


def rounded(q: Quote, places: int) -> Quote:
    return replace(q, prices=tuple(None if p is None else round(p, places) for p in q.prices))


def as_match(q: Quote, matches: dict) -> Quote:
    event = matches.get(q.market[0], q.market[0])
    return q if event == q.market[0] else replace(q, market=(event, *q.market[1:]))
