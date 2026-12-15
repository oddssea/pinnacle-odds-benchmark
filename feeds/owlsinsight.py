"""Owls Insight's "pinnacle-realtime" stream, over Socket.IO. The subscription goes in the connect packet, so the
first frames are already narrowed to it. Their separate PS3838 feed is switched off ("realtime": {"ps3838": false})
and the consensus feed narrowed to Pinnacle; neither is read.

Each frame carries one sport's changed events, each event whole, so a market is read as it stands in the event. An
in-play match comes under its prematch id or under its in-play event's id, either, so it is read as a match
(match_ids: bench/normalize.py). A tennis event carries the sets' markets or, when those are off, the games' under
the same names: a total over 5.5 or a handicap beyond 2.5 is games (a handicap of 1.5 alone is read as sets). Basketball comes as NBA, NCAAB and WNBA, hockey as NHL only; no volleyball, and e-sports is a separate
stream that needs a league named, so it isn't recorded. Prices are American, converted to decimal to be compared."""
import json
import re

from bench.feed import OddsFeed, Quote, from_american, line_value

SPORTS = {"soccer": "soccer", "tennis": "tennis", "nba": "basketball", "ncaab": "basketball", "wnba": "basketball",
          "nhl": "hockey"}
MARKETS = {"h2h": "moneyline", "spreads": "handicap", "totals": "total"}
SET_WINNER = re.compile(r"(\d)(?:st|nd|rd|th)_set_winner")
SET_TOTAL = re.compile(r"(\d)(?:st|nd|rd|th)_set_totals")


class OwlsInsightFeed(OddsFeed):
    name = "OwlsInsight"
    sports = SPORTS
    match_ids = True

    def url(self):
        return f"wss://api.owlsinsight.com/socket.io/?EIO=4&transport=websocket&apiKey={self.key}"

    def subscribe(self):
        subscription = {"sports": list(SPORTS), "books": ["pinnacle"], "realtime": {"ps3838": False}}
        return "40" + json.dumps({"subscription": subscription})

    def control(self, message):
        # Socket.IO's ping is the packet "2", which reads as the number 2; the pong is "3".
        return "3" if message == 2 else None

    def parse(self, text):
        # An event is "42" and a JSON list: [name, payload].
        return json.loads(text[2:]) if text.startswith("42[") else None

    def quotes(self, message, t):
        if not isinstance(message, list) or len(message) < 2 or message[0] != "pinnacle-realtime":
            return
        for name, events in message[1].items():
            sport = SPORTS.get(name)
            if sport is None or not isinstance(events, list):
                continue
            for event in events:
                for quote in self.event(event, sport, t):
                    yield quote

    def event(self, event, sport, t):
        if event.get("phase") in ("suspended", "closed") or event.get("status") == "closed":
            return
        phase = "live" if event.get("isLive") else "prematch"
        unit = tennis_unit(event) if sport == "tennis" else "regular"
        sides = {event.get("home_team"): "home", event.get("away_team"): "away", "Draw": "draw", "Over": "over",
                 "Under": "under"}
        for book in event.get("bookmakers") or []:
            if book.get("key") != "pinnacle":
                continue
            for m in book.get("markets") or []:
                market, period = market_of(m.get("key", ""))
                if market is None or m.get("suspended"):
                    continue
                # A set's total counts its games.
                market_unit = "games" if SET_TOTAL.fullmatch(m["key"]) else unit
                for line, prices in lines(market, m.get("outcomes") or [], sides):
                    key = (int(event["id"]), market_unit, period, market, line_value(line))
                    yield Quote(phase, sport, key, prices, t, False)


def market_of(key):
    """The market and the period of one of their market keys."""
    if key in MARKETS:
        return MARKETS[key], 0
    if key.startswith("first_half_") and key[11:] in MARKETS:
        return MARKETS[key[11:]], 1
    if won := SET_WINNER.fullmatch(key):
        return "moneyline", int(won[1])
    if total := SET_TOTAL.fullmatch(key):
        return "total", int(total[1])
    return None, None


def tennis_unit(event):
    for book in event.get("bookmakers") or []:
        for m in book.get("markets") or []:
            for o in m.get("outcomes") or []:
                point = abs(o.get("point") or 0)
                if (m.get("key") == "totals" and point > 5.5) or (m.get("key") == "spreads" and point > 2.5):
                    return "games"
    return "sets"


def lines(market, outcomes, sides):
    """Each line of a market and its prices in the order of SIDES. A handicap's line is the home side's points, a
    total's the over's; the alternate lines come on each side, a home -0.5 with the away +0.5."""
    by_side = {sides.get(o.get("name")): o for o in outcomes}
    if market == "moneyline":
        yield None, tuple(from_american((by_side.get(s) or {}).get("price")) for s in ("home", "away", "draw"))
        return
    first, second = ("home", "away") if market == "handicap" else ("over", "under")
    flip = -1 if market == "handicap" else 1
    a, b = by_side.get(first) or {}, by_side.get(second) or {}
    rungs_b = {line_value(r.get("point")): r.get("price") for r in [b, *(b.get("alternateLines") or [])]}
    for rung in [a, *(a.get("alternateLines") or [])]:
        point = line_value(rung.get("point"))
        if point is None:
            continue
        yield point, (from_american(rung.get("price")), from_american(rungs_b.get(line_value(flip * point))))
