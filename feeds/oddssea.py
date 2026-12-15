"""oddssea's stream: a snapshot of every event the subscription covers, then the whole event again each time it
changes. The websockets library answers its pings."""
import json

from bench.feed import RECONNECT, SIDES, OddsFeed, Quote, decimal, line_value, unit_name


class OddsseaFeed(OddsFeed):
    name = "oddssea"
    sports = {29: "soccer", 4: "basketball", 33: "tennis", 19: "hockey", 12: "e-sports", 34: "volleyball"}

    def __init__(self, key, by_match=False):
        super().__init__(key)
        self.by_match = by_match
        self.matches = {}       # each event's matchId, for a feed that may name a match by either

    def url(self):
        return "wss://api.oddssea.dev/v1/stream"

    def headers(self):
        return {"X-API-Key": self.key}

    def subscribe(self):
        # Without "live": true the stream carries prematch and in play. Decimal is the stream's own price; its other
        # formats are converted from it.
        return json.dumps({"op": "subscribe", "sports": list(self.sports), "oddsFormat": "decimal"})

    def control(self, message):
        # Sent before the server restarts. A new connection starts with a fresh snapshot.
        return RECONNECT if message.get("type") == "reconnect" else None

    def quotes(self, message, t):
        if message.get("type") not in ("snapshot", "update"):
            return
        event = message["event"]
        sport = self.sports.get(event.get("sportId"))
        if sport is None:
            return
        phase = "live" if event.get("live") else "prematch"
        for m in event.get("markets") or []:
            market = "moneyline" if m["market"] == "1x2" else m["market"]
            if m.get("status") != "open" or market not in SIDES:
                continue
            prices = tuple(decimal((m.get("prices") or {}).get(side)) for side in SIDES[market])
            # The event's own id, as most feeds give an in-play event the id it has in play; the matchId (the
            # prematch id) for a feed that keeps a match under it in play too.
            event_id = event["id"]
            if self.by_match and event.get("matchId"):
                event_id = self.matches[event["id"]] = event["matchId"]
            key = (event_id, unit_name(event.get("unit")), m["period"], market, line_value(m.get("line")))
            yield Quote(phase, sport, key, prices, t, message["type"] == "snapshot")
