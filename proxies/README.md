# Locations

A run records from several countries, one at a time, through an HTTP proxy in each. Copy `example.json` to
`locations.json` (never committed) and fill in your own proxies:

- `id` is the country's ISO 3166 code. Before each slot the run checks that the proxy's traffic leaves from that
  country and records the city; a slot whose proxy is elsewhere is skipped.
- `url` is the proxy as `http://user:password@host:port`. Use one fixed IP per country: both feeds then take the
  same path from the proxy to your machine, so that part cancels out of the difference.

The list's order is the order the slots take. Our runs use the United States, the United Kingdom, Singapore and
Japan, in that order, from datacenter IPs.
