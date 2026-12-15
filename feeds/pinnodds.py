"""pinnodds' "live" stream, records in the shape of feeds/records.py. Its prices are American only (it has no other
format).

Their "prematch" stream isn't used: it resends each matchup's markets as their board has them, every 25-45 seconds.
Where its prices are ones the other feed had too, the pushes on "live" had delivered them first (a 10-minute test,
2026-12-15: 13-150 s later than the other feed, 23 s at the median), so it would only add late duplicates."""
from .records import RecordsFeed


class PinnoddsFeed(RecordsFeed):
    name = "pinnodds"

    def url(self):
        return f"wss://pinnodds.com/ws/feed?key={self.key}"
