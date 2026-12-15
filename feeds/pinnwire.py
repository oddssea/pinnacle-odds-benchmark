"""PinnWire's "live" stream: the same frames as pinnodds' (the same subscribe, ping, snapshot and live records), so
it is read the same way; only the address differs. One connection per key: a second evicts the first."""
from .pinnodds import PinnoddsFeed


class PinnwireFeed(PinnoddsFeed):
    name = "pinnwire"

    def url(self):
        return f"wss://pinnwire.com/ws/feed?key={self.key}"
