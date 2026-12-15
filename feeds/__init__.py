from .oddssea import OddsseaFeed
from .owlsinsight import OwlsInsightFeed
from .pinnfeed import PinnFeedFeed
from .pinnodds import PinnoddsFeed

FEEDS = {f.name.lower(): f for f in (OddsseaFeed, OwlsInsightFeed, PinnFeedFeed, PinnoddsFeed)}
