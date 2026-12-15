"""PinnWire's "live" and "prematch" streams: the same records as pinnodds', so they are read the same way. Its
prematch isn't on "live" as pinnodds' is: the "prematch" stream sends a snapshot, then each push as a "prematch_ws"
frame on a topic ending in "/pre". One connection per key: a second evicts the first.

Its prices are American, except some markets (seen on soccer handicaps and totals) whose numbers are decimal odds
times 100: 152 and 252 for 1.52 and 2.52. As American those two would add up to a 68% book, which no market is, so a
market whose prices are all 100 or more and whose American reading adds up to under 100% is read as decimal. Those
carry two places only (1.25 where the other feed has 1.251), so this feed's comparisons are at two places, both
feeds' prices alike (price_places)."""
import json

from bench.feed import SIDES, Quote, from_american, line_value, unit_name

from .pinnodds import MARKETS, PinnoddsFeed


def decimal_times_100(prices):
    """True when a market's prices can only be decimal odds times 100."""
    if not prices or any(p is None or p < 100 for p in prices):
        return False
    return sum(100 / (p + 100) for p in prices) < 1


class PinnwireFeed(PinnoddsFeed):
    name = "pinnwire"
    price_places = 2

    def url(self):
        return f"wss://pinnwire.com/ws/feed?key={self.key}"

    def subscribe(self):
        return json.dumps({"type": "subscribe", "streams": ["live", "prematch"], "sport_ids": list(self.sports)})

    def quotes(self, message, t):
        if message.get("type") == "prematch_ws":
            message = {**message, "type": "live"}
        elif message.get("type") == "snapshot" and message.get("stream") == "prematch":
            message = {**message, "topic": "prematch/pre"}
        return super().quotes(message, t)

    def markets(self, update, record, phase, sport, t, snapshot):
        for m in update.get("markets") or []:
            market = MARKETS.get(m.get("type"))
            if market is None or m.get("status", "open") != "open":
                continue
            sides = {p.get("designation"): p for p in m.get("prices") or []}
            raw = [(sides.get(side) or {}).get("price") for side in SIDES[market]]
            if decimal_times_100([p for p in raw if p is not None]):
                prices = tuple(None if p is None else round(p / 100, 3) for p in raw)
            else:
                prices = tuple(from_american(p) for p in raw)
            line = None if market == "moneyline" else (sides.get(SIDES[market][0]) or {}).get("points")
            key = (record["id"], unit_name(record.get("units")), m.get("period"), market, line_value(line))
            yield Quote(phase, sport, key, prices, t, snapshot)
