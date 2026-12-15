"""pinnradar's "live" stream: the same frames as pinnodds' (the same subscribe, ping, snapshot and live records), so
it is read the same way; only the address differs."""
from .pinnodds import PinnoddsFeed


class PinnradarFeed(PinnoddsFeed):
    name = "pinnradar"

    def url(self):
        return f"wss://pinnradar.com/ws/feed?key={self.key}"
