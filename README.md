# Pinnacle odds benchmark

Which Pinnacle odds feed delivers a price change first? This records the oddssea stream and another feed side by
side on one machine. For every price change both delivered, it counts which arrived first and by how much.

Results and the method in full: https://oddssea.dev/benchmark

## Results

Recorded 15–16 December 2026, one run per feed from four countries (the US, the UK, Singapore, Japan), sports
weighted equally. "First" is the share of changes both feeds delivered that reached the machine first through
oddssea; a tie counts for the other feed. The leads are the medians of the side that was first.

| Feed | Hours | In play: changes | oddssea first | Median lead, oddssea / feed | Prematch: changes | oddssea first | Median lead, oddssea / feed |
|---|---|---|---|---|---|---|---|
| PinnWire | 20 | 1,465,357 | 78% | 432 ms / 28 ms | 225,767 | 86% | 1.9 s / 43 ms |
| pinnodds | 24 | 2,056,424 | 89% | 692 ms / 191 ms | 220,926 | 98% | 5.8 s / 2.0 s |
| pinnradar | 24 | 2,063,599 | 89% | 717 ms / 175 ms | 224,317 | 98% | 5.7 s / 932 ms |
| PinnFeed | 24 | 2,073,647 | 93% | 694 ms / 130 ms | 292,796 | 96% | 3.5 s / 1.3 s |
| Owls Insight | 24 | 570,274 | 99% | 3.3 s / 4.6 s | 128,942 | 99% | 9.3 s / 3.9 s |

Over every change compared, whichever feed was first, the median difference was in oddssea's favour against each
feed: in play 261 ms (PinnWire), 616 ms (pinnodds), 640 ms (pinnradar), 660 ms (PinnFeed) and 3.3 s (Owls Insight);
prematch 1.7 s, 5.7 s, 5.6 s, 3.5 s and 9.3 s.

PinnWire sends some prices at two decimal places, so both feeds are compared at two for it. Each run's figures are
in `results/<feed>/<run>/summary.json`, with the commit of the code that made them; `run.json` is the recording's.

Each run's matched changes, one line per change both feeds delivered with both arrival times, are attached to the
release `runs-2026-12-15` as `<run>.matches.csv.gz`. To check a run's figures, put its table in a folder of its own
and run `python -m bench.summary <folder>/<run>.matches.csv.gz`: the `figures` in the `summary.json` it writes there
are the same as in `results/`.

## Run it

Python 3.13 or newer.

```sh
pip install -r requirements.txt
export ODDSSEA_KEY=...  PINNODDS_KEY=...

python -m bench.run pinnodds 24
python -m bench.check runs/pinnodds-20261215T0800
python -m bench.summary runs/pinnodds-20261215T0800
```

`bench.run` records for 24 hours in one-hour slots, taking the countries in `proxies/locations.json` in turn
(`proxies/README.md`), or from your own connection with `--direct`. It refuses to start with uncommitted changes and
writes the commit to the run's `run.json`, so every run names the code that recorded it.

`bench.check` prints each feed's price changes per sport and how many of them were paired with the other feed's. A
sport far below the others means a feed's class reads it wrong.

`bench.summary` writes `matches.csv.gz`, one line per change both feeds delivered with both arrival times, and
`summary.json`, every figure on the results page and the commit of the code that made them. Given a published `matches.csv.gz` instead of a run, it gives the
same figures. From a run it also counts each feed's changes, compared or not (`changes` in `summary.json`); a table
holds only the compared ones, so that part comes from the recordings.

## How it measures

Each feed records in its own process, and every message is stamped the moment it arrives, before it is read.

A change is a market moving to a new price. A feed's first price for a market, its snapshot and a resend after a
reconnect are not changes. The first 20 seconds of each slot are left out. A market is the event's own id (both feeds
use Pinnacle's ids), its unit, period, market type and line. Prices are compared as decimal odds at three places: the
oddssea stream sends them so, and a feed that sends only American odds is converted, cut to three places.

A change in one feed is paired with the other feed's change to the same market and prices nearest in time, within
60 seconds, each change used once. Whichever arrived first is time zero.

Only changes both feeds delivered count. In play and prematch are measured apart, over six sports: soccer,
basketball, tennis, hockey, e-sports and volleyball. The countries weigh the same; the sports either the same or by
their number of changes.

## Add a feed

One file in `feeds/`: a subclass of `OddsFeed` with its URL, its subscribe message, the answer to its pings and how
its messages become quotes. Add it to `feeds/__init__.py`.

## Tests

```sh
python -m unittest
```
