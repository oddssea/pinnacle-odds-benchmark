from .oddssea import OddsseaFeed
from .pinnfeed import PinnFeedFeed
from .pinnodds import PinnoddsFeed

FEEDS = {f.name.lower(): f for f in (OddsseaFeed, PinnFeedFeed, PinnoddsFeed)}
