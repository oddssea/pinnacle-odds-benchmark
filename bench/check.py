"""Whether a run reads right, before its figures mean anything.

    python -m bench.check runs/<run> [SLOT ...]

Per phase and sport: each feed's changes and the share of them paired with the other feed's. A sport far below the
others is a reading mistake in a feed's class (a sport, unit or market named differently), not a result. Then each
slot's connections."""
import json
import os
import sys
from collections import Counter
from statistics import median

from .compare import match, slot_changes
from .normalize import read_slot


def main():
    run_dir, wanted = sys.argv[1], {int(s) for s in sys.argv[2:]}
    with open(os.path.join(run_dir, "run.json"), encoding="utf-8") as fh:
        run = json.load(fh)
    a, b = run["feeds"]
    changes_a, changes_b, paired = Counter(), Counter(), Counter()
    notes = []
    for slot in run["slots"]:
        if wanted and slot["slot"] not in wanted:
            continue
        name = f"slot {slot['slot']} {slot['location']}"
        if "files" not in slot:
            notes.append(f"{name}: skipped, {slot.get('skipped')}")
            continue
        (quotes_a, info_a), (quotes_b, info_b) = read_slot(run_dir, run, slot)
        slot_a, slot_b = slot_changes(quotes_a, quotes_b)
        changes_a.update((q.phase, q.sport) for q in slot_a)
        changes_b.update((q.phase, q.sport) for q in slot_b)
        paired.update((q.phase, q.sport) for q, _ in match(slot_a, slot_b))
        for feed, info in ((a, info_a), (b, info_b)):
            stats = slot["feeds"].get(feed, {})
            notes.append(f"{name} {feed}: {info['frames']:,} frames, {info['unreadable']} unreadable, "
                         f"{stats.get('connects', 0)} connects, closes {stats.get('closes')}, "
                         f"connected {stats.get('connected_s', 0):,.0f} s, "
                         f"handshake {median(stats.get('handshake_ms') or [0])} ms, edge {stats.get('edges')}")

    print(f"{'phase':9} {'sport':11} {a + ' changes':>17} {b + ' changes':>17} {'paired':>8} "
          f"{'of ' + a:>12} {'of ' + b:>12}")
    for phase, sport in sorted(changes_a.keys() | changes_b.keys()):
        n, of_a, of_b = paired[phase, sport], changes_a[phase, sport], changes_b[phase, sport]
        share_a = f"{100 * n / of_a:.0f}%" if of_a else "-"
        share_b = f"{100 * n / of_b:.0f}%" if of_b else "-"
        print(f"{phase:9} {sport:11} {of_a:17,} {of_b:17,} {n:8,} {share_a:>12} {share_b:>12}")
    print()
    print("\n".join(notes))


if __name__ == "__main__":
    main()
