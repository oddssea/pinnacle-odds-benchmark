"""pinnradar's "live" stream, records in the shape of feeds/records.py: a snapshot, then one record per update, in
play and prematch both. Its prices are American."""
from .records import RecordsFeed


class PinnradarFeed(RecordsFeed):
    name = "pinnradar"

    def url(self):
        return f"wss://pinnradar.com/ws/feed?key={self.key}"
