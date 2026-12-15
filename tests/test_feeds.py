"""Each feed's class on hand-made messages in its documented shape: the same match gives the same market key."""
import unittest

from feeds import OddsseaFeed, PinnFeedFeed, PinnoddsFeed
from bench.feed import RECONNECT

MATCH = 1641550124


def keys(feed, *messages):
    return {(q.phase, q.sport, q.market, q.prices, q.snapshot) for m in messages for q in feed.quotes(m, 0)}


class Feeds(unittest.TestCase):
    def test_the_same_market_in_every_feed(self):
        ours = keys(OddsseaFeed(""), {"type": "update", "event": {
            "id": 1641561892, "matchId": MATCH, "sportId": 4, "live": True, "unit": "Regular", "markets": [
                {"market": "moneyline", "period": 0, "status": "open", "prices": {"home": 963, "away": -2500}},
                {"market": "handicap", "period": 0, "line": 8.5, "status": "open",
                 "prices": {"home": -122, "away": -109}},
                {"market": "total", "period": 1, "line": 110.5, "status": "suspended",
                 "prices": {"over": -110, "under": -110}}]}})
        theirs = keys(PinnoddsFeed(""), {"type": "live", "op": "upd", "sport_id": 3, "topic": "x/live/ld", "rec": {
            "id": 99, "parentId": MATCH, "units": "Regular", "isLive": True, "type": "matchup", "markets": [
                {"type": "moneyline", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "price": 963}, {"designation": "away", "price": -2500}]},
                {"type": "spread", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "price": -122, "points": 8.5},
                    {"designation": "away", "price": -109, "points": -8.5}]},
                {"type": "team_total", "period": 0, "status": "open", "prices": []}]}})
        pf = PinnFeedFeed("")
        pinnfeed = keys(pf, {"type": "delta", "changes": [
            {"kind": "event", "op": "upsert", "event": {"id": 7, "parentId": MATCH, "units": "Regular", "live": True,
                                                        "sportId": 3}},
            {"kind": "market", "op": "upsert", "market": {"eventId": 7, "type": "moneyline", "period": 0,
                                                          "outcomes": [{"name": "home", "american": 963},
                                                                       {"name": "away", "american": -2500}]}},
            {"kind": "market", "op": "upsert", "market": {"eventId": 7, "type": "spread", "period": 0, "line": 8.5,
                                                          "outcomes": [{"name": "home", "american": -122},
                                                                       {"name": "away", "american": -109}]}}]})
        expected = {("live", "basketball", (MATCH, "regular", 0, "moneyline", None), (963, -2500, None), False),
                    ("live", "basketball", (MATCH, "regular", 0, "handicap", 8.5), (-122, -109), False)}
        self.assertEqual(ours, expected)
        self.assertEqual(theirs, expected)
        self.assertEqual(pinnfeed, expected)

    def test_other_sports_are_dropped(self):
        baseball = {"type": "update", "event": {"id": 1, "sportId": 3, "live": True, "markets": [
            {"market": "moneyline", "period": 0, "status": "open", "prices": {"home": 100, "away": -110}}]}}
        self.assertEqual(keys(OddsseaFeed(""), baseball), set())

    def test_pinnodds_remembers_a_record(self):
        feed = PinnoddsFeed("")
        keys(feed, {"type": "snapshot", "sport_id": 1, "events": [
            {"id": 5, "parentId": MATCH, "units": "Regular", "isLive": False, "type": "matchup", "markets": []}]})
        got = keys(feed, {"type": "live", "op": "upd", "rec": {"id": 5, "markets": [
            {"type": "total", "period": 0, "prices": [{"designation": "over", "price": -105, "points": 2.5},
                                                      {"designation": "under", "price": -115, "points": 2.5}]}]}})
        self.assertEqual(got, {("prematch", "soccer", (MATCH, "regular", 0, "total", 2.5), (-105, -115), False)})

    def test_control(self):
        self.assertEqual(PinnoddsFeed("").control({"type": "ping"}), '{"type":"pong"}')
        self.assertIs(OddsseaFeed("").control({"type": "reconnect"}), RECONNECT)
        self.assertIsNone(OddsseaFeed("").control({"type": "ready"}))


if __name__ == "__main__":
    unittest.main()
