"""Each feed's class on hand-made messages in its documented shape: the same match gives the same market key."""
import unittest

import json

from feeds import OddsseaFeed, OwlsInsightFeed, PinnFeedFeed, PinnoddsFeed, PinnradarFeed, PinnwireFeed
from bench.feed import RECONNECT, from_american
from feeds import FEEDS

MATCH = 1641550124     # the prematch match
EVENT = 1641561892     # its in-play event, the id every feed gives it


def keys(feed, *messages):
    return {(q.phase, q.sport, q.market, q.prices, q.snapshot) for m in messages for q in feed.quotes(m, 0)}


class Feeds(unittest.TestCase):
    def test_the_same_market_in_every_feed(self):
        ours = keys(OddsseaFeed(""), {"type": "update", "event": {
            "id": EVENT, "matchId": MATCH, "sportId": 4, "live": True, "unit": "Regular", "markets": [
                {"market": "moneyline", "period": 0, "status": "open", "prices": {"home": 10.63, "away": 1.04}},
                {"market": "handicap", "period": 0, "line": 8.5, "status": "open",
                 "prices": {"home": 1.819, "away": 1.917}},
                {"market": "total", "period": 1, "line": 110.5, "status": "suspended",
                 "prices": {"over": -110, "under": -110}}]}})
        theirs = keys(PinnoddsFeed(""), {"type": "live", "op": "upd", "sport_id": 3, "topic": "x/live/ld", "rec": {
            "id": EVENT, "units": "Regular", "isLive": True, "type": "matchup", "markets": [
                {"type": "moneyline", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "price": 963}, {"designation": "away", "price": -2500}]},
                {"type": "spread", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "price": -122, "points": 8.5},
                    {"designation": "away", "price": -109, "points": -8.5}]},
                {"type": "team_total", "period": 0, "status": "open", "prices": []}]}})
        pf = PinnFeedFeed("")
        pinnfeed = keys(pf, {"type": "delta", "changes": [
            {"kind": "event", "op": "upsert", "event": {"id": EVENT, "parentId": MATCH, "units": "Regular", "live": True,
                                                        "sportId": 3}},
            {"kind": "market", "op": "upsert", "market": {"eventId": EVENT, "type": "moneyline", "period": 0,
                                                          "outcomes": [{"name": "home", "american": 963},
                                                                       {"name": "away", "american": -2500}]}},
            {"kind": "market", "op": "upsert", "market": {"eventId": EVENT, "type": "spread", "period": 0, "line": 8.5,
                                                          "outcomes": [{"name": "home", "american": -122},
                                                                       {"name": "away", "american": -109}]}}]})
        expected = {("live", "basketball", (EVENT, "regular", 0, "moneyline", None), (10.63, 1.04, None), False),
                    ("live", "basketball", (EVENT, "regular", 0, "handicap", 8.5), (1.819, 1.917), False)}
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
            {"id": EVENT, "units": "Regular", "isLive": False, "type": "matchup", "markets": []}]})
        got = keys(feed, {"type": "live", "op": "upd", "rec": {"id": EVENT, "markets": [
            {"type": "total", "period": 0, "prices": [{"designation": "over", "price": -105, "points": 2.5},
                                                      {"designation": "under", "price": -115, "points": 2.5}]}]}})
        self.assertEqual(got, {("prematch", "soccer", (EVENT, "regular", 0, "total", 2.5), (1.952, 1.869), False)})

    def test_record_feeds_read_one_update_alike(self):
        update = {"type": "live", "op": "upd", "sport_id": 2, "topic": "matchups/reg/sp/33/live/ld", "rec": {
            "id": EVENT, "units": "Regular", "isLive": True, "type": "matchup", "markets": [
                {"type": "spread", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "points": -2.5, "price": 111},
                    {"designation": "away", "points": 2.5, "price": -134}]}]}}
        self.assertEqual(keys(PinnradarFeed(""), update), keys(PinnoddsFeed(""), update))
        self.assertEqual(keys(PinnradarFeed(""), update),
                         {("live", "tennis", (EVENT, "regular", 0, "handicap", -2.5), (2.11, 1.746), False)})
        self.assertIn("pinnradar", FEEDS)
        self.assertEqual(keys(PinnwireFeed(""), update), keys(PinnoddsFeed(""), update))
        self.assertIn("pinnwire", FEEDS)

    def test_pinnwire_decimal_markets(self):
        # 152 / 252 can't be American (a 68% book): PinnWire sends some markets as decimal odds times 100.
        update = {"type": "live", "op": "upd", "sport_id": 1, "topic": "guest/1/live/ld", "rec": {
            "id": EVENT, "units": "Regular", "isLive": True, "type": "matchup", "markets": [
                {"type": "spread", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "points": 0.75, "price": 152},
                    {"designation": "away", "points": -0.75, "price": 252}]},
                {"type": "moneyline", "period": 0, "status": "open", "prices": [
                    {"designation": "home", "price": 196}, {"designation": "away", "price": 170},
                    {"designation": "draw", "price": 169}]}]}}
        self.assertEqual(keys(PinnwireFeed(""), update), {
            ("live", "soccer", (EVENT, "regular", 0, "handicap", 0.75), (1.52, 2.52), False),
            ("live", "soccer", (EVENT, "regular", 0, "moneyline", None), (2.96, 2.7, 2.69), False)})

    def test_pinnwire_prematch(self):
        update = {"type": "prematch_ws", "topic": "guest/3/pre", "op": "upd", "sport_id": 3, "rec": {
            "id": EVENT, "markets": [{"type": "spread", "period": 0, "status": "open", "prices": [
                {"designation": "home", "points": -9, "price": 130}, {"designation": "away", "points": 9, "price": -150}]}]}}
        self.assertEqual(keys(PinnwireFeed(""), update),
                         {("prematch", "basketball", (EVENT, "regular", 0, "handicap", -9.0), (2.3, 1.666), False)})
        snapshot = {"type": "snapshot", "stream": "prematch", "sport_id": 3, "events": [update["rec"]]}
        self.assertEqual({q[0] for q in keys(PinnwireFeed(""), snapshot)}, {"prematch"})
        self.assertIn("prematch", PinnwireFeed("").subscribe())

    def test_from_american(self):
        # -264 is 1.3787..., which the oddssea stream gives as 1.378.
        self.assertEqual([from_american(p) for p in (-264, 178, -1600, -499, 963, None)],
                         [1.378, 2.78, 1.062, 1.2, 10.63, None])

    def test_owlsinsight_keys_a_match_by_its_prematch_id(self):
        ours = keys(OddsseaFeed("", by_match=True), {"type": "update", "event": {
            "id": EVENT, "matchId": MATCH, "sportId": 29, "live": True, "unit": "Regular", "markets": [
                {"market": "1x2", "period": 0, "status": "open", "prices": {"home": 8.03, "away": 1.425, "draw": 3.45}},
                {"market": "handicap", "period": 1, "line": -0.5, "status": "open",
                 "prices": {"home": 2.67, "away": 1.454}},
                {"market": "total", "period": 0, "line": 2.0, "status": "open", "prices": {"over": 1.884, "under": 1.854}}]}})
        frame = "42" + json.dumps(["pinnacle-realtime", {"timestamp": "2026-12-15T13:36:43.000Z", "delta": True, "soccer": [
            {"id": str(MATCH), "home_team": "Al-Arabi", "away_team": "Al-Lewaa", "isLive": True, "status": "live",
             "bookmakers": [{"key": "pinnacle", "markets": [
                 {"key": "h2h", "outcomes": [{"name": "Al-Arabi", "price": 703}, {"name": "Al-Lewaa", "price": -235},
                                             {"name": "Draw", "price": 245}]},
                 {"key": "first_half_spreads", "outcomes": [
                     {"name": "Al-Arabi", "price": 114, "point": -0.25, "alternateLines": [{"point": -0.5, "price": 167}]},
                     {"name": "Al-Lewaa", "price": -155, "point": 0.25, "alternateLines": [{"point": 0.5, "price": -220}]}]},
                 {"key": "totals", "suspended": True, "outcomes": [{"name": "Over", "price": -113, "point": 2},
                                                                  {"name": "Under", "price": -117, "point": 2}]},
                 {"key": "team_totals", "outcomes": []}]}]}]}])
        feed = OwlsInsightFeed("")
        theirs = keys(feed, feed.parse(frame))
        both = ("live", "soccer", (MATCH, "regular", 0, "moneyline", None), (8.03, 1.425, 3.45), False)
        self.assertIn(both, ours)
        self.assertIn(both, theirs)
        self.assertIn(("live", "soccer", (MATCH, "regular", 1, "handicap", -0.5), (2.67, 1.454), False), theirs)
        self.assertIn(("live", "soccer", (MATCH, "regular", 1, "handicap", -0.25), (2.14, 1.645), False), theirs)
        self.assertEqual(len(theirs), 3)        # the suspended total and the team total left out
        self.assertIsNone(feed.parse('40{"sid":"x"}'))
        self.assertEqual(keys(feed, feed.parse('42["odds-update",{"soccer":[]}]')), set())

    def test_control(self):
        self.assertEqual(OwlsInsightFeed("").control(2), "3")
        self.assertTrue(OwlsInsightFeed("").subscribe().startswith('40{"subscription"'))
        self.assertEqual(PinnoddsFeed("").control({"type": "ping"}), '{"type":"pong"}')
        self.assertIs(OddsseaFeed("").control({"type": "reconnect"}), RECONNECT)
        self.assertIsNone(OddsseaFeed("").control({"type": "ready"}))


if __name__ == "__main__":
    unittest.main()
