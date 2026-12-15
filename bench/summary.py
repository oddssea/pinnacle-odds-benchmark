"""Every figure of a run.

    python -m bench.summary runs/<run>              the run's recordings into matches.csv.gz, then summary.json
    python -m bench.summary path/to/matches.csv.gz  a published table into summary.json beside it

Both ways the figures come from the table of matched changes, so the published table gives the published figures.
summary.json names the commit that made them ("code"), beside the run's own record of the commit that recorded it."""
import csv
import gzip
import json
import os
import subprocess
import sys

from .compare import figures, match, slot_changes
from .normalize import read_slot

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLUMNS = ["slot", "location", "phase", "sport", "match", "unit", "period", "market", "line", "prices"]


def write_table(run_dir: str) -> str:
    """The run's matched changes, with both feeds' arrival times in ms from the slot's start."""
    with open(os.path.join(run_dir, "run.json"), encoding="utf-8") as fh:
        run = json.load(fh)
    path = os.path.join(run_dir, "matches.csv.gz")
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS + [f"{name}_ms" for name in run["feeds"]])
        for slot in run["slots"]:
            if "files" not in slot:
                continue
            (a, a_info), (b, b_info) = read_slot(run_dir, run, slot)
            pairs = match(*slot_changes(a, b))
            if not pairs:
                continue
            start = min(a_info["start"], b_info["start"])
            for x, y in pairs:
                prices = "/".join("" if p is None else str(p) for p in x.prices)
                writer.writerow([slot["slot"], slot["location"], x.phase, x.sport, *x.market, prices,
                                 f"{(x.t - start) / 1e6:.3f}", f"{(y.t - start) / 1e6:.3f}"])
    return path


def table_rows(path: str) -> list[tuple[str, str, str, float]]:
    """(location, phase, sport, lead) for every row of a table."""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        next(reader)
        return [(row[1], row[2], row[3], float(row[-1]) - float(row[-2])) for row in reader]


def code() -> dict:
    """The commit of the code making the figures, and whether it had uncommitted changes."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def main():
    target = sys.argv[1]
    table = write_table(target) if os.path.isdir(target) else target
    folder = os.path.dirname(table)
    run = None
    if os.path.exists(os.path.join(folder, "run.json")):
        with open(os.path.join(folder, "run.json"), encoding="utf-8") as fh:
            run = json.load(fh)
    with open(os.path.join(folder, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump({"run": run, "code": code(), "figures": figures(table_rows(table))}, fh)
    print(f"{table}\n{os.path.join(folder, 'summary.json')}")


if __name__ == "__main__":
    main()
