"""A run's recordings into the table of matched changes, and the table into the same figures."""
import gzip
import json
import os
import tempfile
import unittest

from bench.compare import changes, figures, match
from bench.feed import from_american
from bench.normalize import read
from bench.summary import table_rows, write_table
from feeds import OddsseaFeed, PinnoddsFeed

S = 10**9


def ours(t, home):
    return [t, "f", json.dumps({"type": "update", "event": {"id": 2, "matchId": 77, "sportId": 29, "live": True,
            "markets": [{"market": "1x2", "period": 0, "status": "open",
                         "prices": {"home": from_american(home), "away": 4.0, "draw": 3.5}}]}})]


def theirs(t, home):
    return [t, "f", json.dumps({"type": "live", "op": "upd", "sport_id": 1, "rec": {
            "id": 2, "isLive": True, "type": "matchup", "markets": [
                {"type": "moneyline", "period": 0, "prices": [{"designation": "home", "price": home},
                                                              {"designation": "away", "price": 300},
                                                              {"designation": "draw", "price": 250}]}]}})]


def write(path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


class Summary(unittest.TestCase):
    def test_table_gives_the_figures(self):
        homes = [100 + 5 * (i % 7) for i in range(1, 80)]        # 79 moves, some prices coming back
        a = [[0, "start", {"feed": "oddssea", "wall": 0}], [0, "connected", {}], ours(S, 90)]
        b = [[0, "start", {"feed": "pinnodds", "wall": 0}], [0, "connected", {}], theirs(S, 90)]
        for i, h in enumerate(homes):
            t = (30 + 2 * i) * S
            a.append(ours(t, h))
            b.append(theirs(t + (300 if i % 4 else -200) * 10**6, h))   # theirs 300 ms later, every 4th 200 earlier
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.gz"), a)
            write(os.path.join(d, "b.gz"), b)
            run = {"feeds": ["oddssea", "pinnodds"],
                   "slots": [{"slot": 0, "location": "us", "files": {"oddssea": "a.gz", "pinnodds": "b.gz"}}]}
            with open(os.path.join(d, "run.json"), "w") as fh:
                json.dump(run, fh)
            table, counts = write_table(d)
            rows = table_rows(table)
            qa, _ = read(os.path.join(d, "a.gz"), OddsseaFeed(""))
            qb, _ = read(os.path.join(d, "b.gz"), PinnoddsFeed(""))
        direct = [("us", x.phase, x.sport, (y.t - x.t) / 1e6) for x, y in match(changes(qa, 0), changes(qb, 0))]
        self.assertEqual(len(rows), 79)
        self.assertEqual(figures(rows), figures(direct))
        f = figures(rows)["live"]["all"]["soccer"]
        self.assertEqual(f["median_lead_ms"], [300, 200])
        self.assertEqual(f["first"], [74.68, 25.32])
        self.assertEqual(counts, {"live": {"us": {"soccer": [79, 79, 79]}}})


if __name__ == "__main__":
    unittest.main()
