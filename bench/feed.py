"""The base class of a feed: where to connect, what to send, and how its messages become quotes.

The recorder uses url(), headers(), subscribe() and control() while recording. quotes() runs only when a recording
is read back, so a mistake in it is fixed by reading the recording again."""
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

RECONNECT = object()    # what control() returns when the feed asks the client to connect again

# The order of a market's prices, the same in every feed.
SIDES = {"moneyline": ("home", "away", "draw"), "handicap": ("home", "away"), "total": ("over", "under")}


@dataclass(frozen=True, slots=True)
class Quote:
    """One market's prices as a feed delivered them."""
    phase: str          # "live" (in play) or "prematch"
    sport: str          # soccer, basketball, tennis, hockey, e-sports or volleyball
    market: tuple       # (match id, unit, period, market, line): the same key in every feed
    prices: tuple       # American odds in the order of SIDES; None for a side the market lacks (no draw)
    t: int              # arrival in ns, on the recorder's clock
    snapshot: bool      # part of the feed's starting state, so never a change


class OddsFeed(ABC):
    name: str
    sports: dict[int, str]      # the feed's own ids of the compared sports, and their names

    def __init__(self, key: str):
        self.key = key

    @abstractmethod
    def url(self) -> str: ...

    def headers(self) -> dict[str, str]:
        return {}

    @abstractmethod
    def subscribe(self) -> str: ...

    def control(self, message: dict) -> str | object | None:
        """The answer to a short message such as a ping: text to send back, RECONNECT, or None."""
        return None

    def reset(self) -> None:
        """Forget what the last connection sent. Called at each new connection while reading a recording."""

    @abstractmethod
    def quotes(self, message: dict, t: int) -> Iterator[Quote]: ...


def unit_name(unit: str | None) -> str:
    # A match's own score comes as "Regular" or with no unit at all.
    return (unit or "regular").lower()


def line_value(line) -> float | None:
    # Feeds send lines as numbers or strings; 2.5 and "2.50" must give the same key.
    return None if line is None else round(float(line), 2)
