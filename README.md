# Pinnacle odds benchmark

Which Pinnacle odds feed delivers a price change first? This records the oddssea stream and another feed side by
side on one machine and, for every price change both delivered, counts which arrived first and by how much.

Results and the method in full: https://oddssea.dev/benchmark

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
same figures.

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
