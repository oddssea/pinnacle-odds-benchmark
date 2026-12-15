"""PinnFeed's stream: events and markets arrive as separate changes, and a market names only its event, so the class
remembers each event. Its "spread" is the other feeds' "handicap". Its prices are read from "american": its
"decimal" is the American price converted at four places, so the American one is converted here as in the other
feeds."""
import json

from bench.feed import SIDES, OddsFeed, Quote, from_american, line_value, unit_name

MARKETS = {"moneyline": "moneyline", "spread": "handicap", "total": "total"}


class PinnFeedFeed(OddsFeed):
    name = "PinnFeed"
    sports = {1: "soccer", 3: "basketball", 2: "tennis", 4: "hockey", 11: "e-sports", 10: "volleyball"}

    def __init__(self, key):
        super().__init__(key)
        self.reset()

    def reset(self):
        self.events = {}

    def url(self):
        return "wss://pinnfeed.io/v1/stream"

    def headers(self):
        return {"x-api-key": self.key}

    def subscribe(self):
        # Without a "live" filter the stream carries prematch and in play.
        return json.dumps({"type": "subscribe", "markets": list(MARKETS)})

    def control(self, message):
        return '{"type":"pong"}' if message.get("type") == "ping" else None

    def quotes(self, message, t):
        if message.get("type") == "snapshot":
            events, markets, snapshot = message.get("events") or [], message.get("markets") or [], True
        elif message.get("type") == "delta":
            upserts = [c for c in message.get("changes") or [] if c.get("op") == "upsert"]
            events = [c.get("event") or c for c in upserts if c.get("kind") == "event"]
            markets = [c.get("market") or c for c in upserts if c.get("kind") == "market"]
            snapshot = False
        else:
            return
        for e in events:
            if "id" in e:
                self.events[e["id"]] = e
        for m in markets:
            event = self.events.get(m.get("eventId"))
            market = MARKETS.get(m.get("type"))
            if event is None or market is None:
                continue
            sport = self.sports.get(event.get("sportId"))
            if sport is None:
                continue
            outcomes = {o.get("name"): from_american(o.get("american")) for o in m.get("outcomes") or []}
            prices = tuple(outcomes.get(side) for side in SIDES[market])
            line = None if market == "moneyline" else line_value(m.get("line"))
            key = (event["id"], unit_name(event.get("units")), m.get("period"), market, line)
            yield Quote("live" if event.get("live") else "prematch", sport, key, prices, t, snapshot)
