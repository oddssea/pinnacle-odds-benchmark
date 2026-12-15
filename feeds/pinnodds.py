"""pinnodds' stream: a snapshot, then one record per update. An update may carry only the fields that changed, so the
class remembers each record. Sport 10 is volleyball and handball together; handball matches nothing in the other
feed."""
import json

from bench.feed import SIDES, OddsFeed, Quote, line_value, unit_name

MARKETS = {"moneyline": "moneyline", "spread": "handicap", "total": "total"}


class PinnoddsFeed(OddsFeed):
    name = "pinnodds"
    sports = {1: "soccer", 3: "basketball", 2: "tennis", 4: "hockey", 11: "e-sports", 10: "volleyball"}

    def __init__(self, key):
        super().__init__(key)
        self.reset()

    def reset(self):
        self.records = {}

    def url(self):
        return f"wss://pinnodds.com/ws/feed?key={self.key}"

    def subscribe(self):
        return json.dumps({"type": "subscribe", "streams": ["live"], "sport_ids": list(self.sports)})

    def control(self, message):
        return '{"type":"pong"}' if message.get("type") == "ping" else None

    def quotes(self, message, t):
        if message.get("type") == "live":
            if message.get("op") == "del":
                return
            records, snapshot = [message.get("rec") or {}], False
        elif message.get("type") == "snapshot":
            records, snapshot = message.get("events") or [], True
        else:
            return
        for update in records:
            record = self.records.setdefault(update.get("id"), {"id": update.get("id")})
            record.update((k, v) for k, v in update.items() if v is not None and k != "markets")
            if "sport_id" in message:
                record["sport_id"] = message["sport_id"]
            sport = self.sports.get(record.get("sport_id"))
            if record.get("type", "matchup") != "matchup" or sport is None:
                continue
            # Prematch records come on topics ending in "/pre".
            prematch = record.get("isLive") is False or str(message.get("topic", "")).endswith("/pre")
            match = record.get("parentId") or record["id"]
            for m in update.get("markets") or []:
                market = MARKETS.get(m.get("type"))
                if market is None or m.get("status", "open") != "open":
                    continue
                sides = {p.get("designation"): p for p in m.get("prices") or []}
                prices = tuple((sides.get(side) or {}).get("price") for side in SIDES[market])
                # A handicap's line is the home side's points, a total's the over's.
                line = None if market == "moneyline" else (sides.get(SIDES[market][0]) or {}).get("points")
                key = (match, unit_name(record.get("units")), m.get("period"), market, line_value(line))
                yield Quote("prematch" if prematch else "live", sport, key, prices, t, snapshot)
