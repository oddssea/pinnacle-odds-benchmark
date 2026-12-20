"""Head to head: for every price change both feeds delivered, which was first and by how much.

A change is a market moving to a new price in a feed. Its first price, a snapshot and a resend after a reconnect are
never changes, and changes in the first WARMUP_NS of a recording are left out. Each change of one feed is paired with
a change of the other to the same market and prices within WINDOW_NS, each change used once, the nearest pairs
first: a price that comes back to an earlier value is paired with its own move, not the old one. Only changes both
feeds delivered count, and the first arrival is time zero.

A lead is the second feed's arrival minus the first's, in ms: above zero when the first feed was first."""
from bisect import bisect_left, bisect_right
from collections import defaultdict

from .feed import Quote

WARMUP_NS = 20 * 10**9
WINDOW_NS = 60 * 10**9
MIN_CHANGES = 50                # a sport with fewer changes at a location isn't shown for it
AHEAD_MS = range(0, 4001, 20)
SIZES_MS = [(0, 100), (100, 500), (500, 1000), (1000, 2000), (2000, float("inf"))]


def changes(quotes: list[Quote], start: int) -> list[Quote]:
    last, out = {}, []
    for q in quotes:
        before = last.get((q.phase, q.market))
        last[(q.phase, q.market)] = q.prices
        if not q.snapshot and before is not None and before != q.prices and q.t >= start + WARMUP_NS:
            out.append(q)
    return out


def slot_changes(a: list[Quote], b: list[Quote]) -> tuple[list[Quote], list[Quote]]:
    """Both feeds' changes in a slot. The warm-up counts from whichever recording started later."""
    if not a or not b:
        return [], []
    start = max(a[0].t, b[0].t)
    return changes(a, start), changes(b, start)


def match(a: list[Quote], b: list[Quote]) -> list[tuple[Quote, Quote]]:
    """The pairs of changes both feeds delivered, (a's, b's), in a's arrival order. Both lists in arrival order."""
    arrivals = defaultdict(list)
    for j, q in enumerate(b):
        arrivals[(q.phase, q.market, q.prices)].append((q.t, j))
    candidates = []
    for i, q in enumerate(a):
        same = arrivals.get((q.phase, q.market, q.prices))
        if same:
            lo = bisect_left(same, (q.t - WINDOW_NS, -1))
            hi = bisect_right(same, (q.t + WINDOW_NS, len(b)))
            candidates += [(abs(t - q.t), i, j) for t, j in same[lo:hi]]
    candidates.sort()
    used_a, used_b, pairs = set(), set(), []
    for _, i, j in candidates:
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            pairs.append((a[i], b[j]))
    pairs.sort(key=lambda pair: pair[0].t)
    return pairs


def weighted_median(values: list[tuple[float, float]]) -> float:
    """The median of (value, weight) pairs."""
    values = sorted(values)
    half, total = sum(w for _, w in values) / 2, 0.0
    for v, w in values:
        total += w
        if total >= half:
            return v


def summary(leads: list[float], weights: list[float] | None = None) -> dict:
    """What the charts show: each figure as a pair, the first feed's and the second's. The first feed is oddssea, so a
    tie (the same arrival time in the table, to the microsecond) counts for the second: the measured feed.
    Each lead weighs 1 unless weights are given."""
    if weights is None:
        weights = [1.0] * len(leads)
    total = sum(weights)
    a = [(lead, w) for lead, w in zip(leads, weights) if lead > 0]
    b = [(-lead, w) for lead, w in zip(leads, weights) if lead <= 0]

    def share(side, low=0, high=float("inf")):
        return round(100 * sum(w for lead, w in side if low <= lead < high) / total, 2)

    def median(side):
        return round(weighted_median(side)) if side else None

    return {"n": len(leads),
            "first": [share(a), share(b)],
            "median_lead_ms": [median(a), median(b)],
            # over every change, whichever was first: above zero when the first feed was ahead at the median
            "median_difference_ms": round(weighted_median(list(zip(leads, weights)))) if leads else None,
            "ahead": [[share(a, ms), share(b, ms)] for ms in AHEAD_MS],
            "sizes": [[share(a, low, high), share(b, low, high)] for low, high in SIZES_MS]}


def summary_by_group(groups: list[tuple[list[float], float]]) -> dict:
    """The summary of groups of leads, each group weighing as much in all as its weight."""
    leads = [lead for group, _ in groups for lead in group]
    weights = [weight / len(group) for group, weight in groups for _ in group]
    return summary(leads, weights)


def figures(rows: list[tuple[str, str, str, float]]) -> dict:
    """Every figure of a run from its rows (location, phase, sport, lead):
    {phase: {location or "all": {sport, "all" (every change once), "all_equal" (each sport the same)}}}.

    Under "all" each location weighs the same, and a sport weighs only at the locations that had it."""
    cells = defaultdict(list)
    for location, phase, sport, lead in rows:
        cells[(phase, location, sport)].append(lead)
    out = {}
    for phase in sorted({phase for phase, _, _ in cells}):
        leads = {(location, sport): group for (p, location, sport), group in cells.items()
                 if p == phase and len(group) >= MIN_CHANGES}
        if leads:
            out[phase] = phase_figures(leads)
    return out


def phase_figures(leads: dict[tuple[str, str], list[float]]) -> dict:
    """One phase's figures from its leads by (location, sport)."""
    out = {}
    for location in sorted({location for location, _ in leads}):
        here = {sport: group for (at, sport), group in leads.items() if at == location}
        out[location] = {sport: summary(group) for sport, group in here.items()}
        out[location]["all"] = summary([lead for group in here.values() for lead in group])
        out[location]["all_equal"] = summary_by_group([(group, 1) for group in here.values()])

    changes_at, locations_of = defaultdict(int), defaultdict(int)
    for (location, sport), group in leads.items():
        changes_at[location] += len(group)
        locations_of[sport] += 1
    everywhere = {}
    for sport in sorted(locations_of):
        everywhere[sport] = summary_by_group([(group, 1) for (_, s), group in leads.items() if s == sport])
    # Every change once within a location, each location the same.
    everywhere["all"] = summary_by_group([(group, len(group) / changes_at[location])
                                          for (location, _), group in leads.items()])
    # Each sport the same, shared equally by the locations that had it.
    everywhere["all_equal"] = summary_by_group([(group, 1 / locations_of[sport])
                                                for (_, sport), group in leads.items()])
    out["all"] = everywhere
    return out
