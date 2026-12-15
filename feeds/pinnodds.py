"""pinnodds' "live" stream: a snapshot, then one record per update, in play and prematch (prematch on topics ending
in "/pre"). An update may carry only the fields that changed, so the class remembers each record. Sport 10 is
volleyball and handball together; handball matches nothing in the other feed. Its prices are American only (it has
no other format), converted to decimal to be compared.

Their "prematch" stream isn't used: it resends each matchup's markets as their board has them, every 25-45 seconds.
Where its prices are ones the other feed had too, the pushes on "live" had delivered them first (a 10-minute test,
2026-12-15: 13-150 s later than the other feed, 23 s at the median), so it would only add late duplicates."""
import json

from bench.feed import SIDES, OddsFeed, Quote, from_american, line_value, unit_name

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
        kind = message.get("type")
        if kind == "live":
            if message.get("op") == "del":
                return
            updates, snapshot = [message.get("rec") or {}], False
        elif kind == "snapshot":
            updates, snapshot = message.get("events") or [], True
        else:
            return
        for update in updates:
            record = self.remember(update, message)
            sport = self.sports.get(record.get("sport_id"))
            if record.get("type", "matchup") != "matchup" or sport is None:
                continue
            # Prematch records come on topics ending in "/pre".
            prematch = record.get("isLive") is False or str(message.get("topic", "")).endswith("/pre")
            for quote in self.markets(update, record, "prematch" if prematch else "live", sport, t, snapshot):
                yield quote

    def remember(self, update, message):
        record = self.records.setdefault(update.get("id"), {"id": update.get("id")})
        record.update((k, v) for k, v in update.items() if v is not None and k != "markets")
        if "sport_id" in message:
            record["sport_id"] = message["sport_id"]
        return record

    def markets(self, update, record, phase, sport, t, snapshot):
        for m in update.get("markets") or []:
            market = MARKETS.get(m.get("type"))
            if market is None or m.get("status", "open") != "open":
                continue
            sides = {p.get("designation"): p for p in m.get("prices") or []}
            prices = tuple(from_american((sides.get(side) or {}).get("price")) for side in SIDES[market])
            # A handicap's line is the home side's points, a total's the over's.
            line = None if market == "moneyline" else (sides.get(SIDES[market][0]) or {}).get("points")
            key = (record["id"], unit_name(record.get("units")), m.get("period"), market, line_value(line))
            yield Quote(phase, sport, key, prices, t, snapshot)
