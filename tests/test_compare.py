import unittest

from bench.compare import WARMUP_NS, changes, figures, match, summary
from bench.feed import Quote
from bench.normalize import rounded

S = 10**9
KEY = (1, "regular", 0, "moneyline", None)


def q(t, prices, snapshot=False, market=KEY, sport="soccer"):
    return Quote("live", sport, market, prices, WARMUP_NS + t, snapshot)


class Changes(unittest.TestCase):
    def test_first_price_snapshot_and_warmup_are_not_changes(self):
        qs = [Quote("live", "soccer", KEY, (100, -120), 0, True),
              Quote("live", "soccer", KEY, (105, -125), 5 * S, False),     # in the warm-up
              q(1 * S, (110, -130), snapshot=True),                          # a resend after a reconnect
              q(2 * S, (115, -135))]
        self.assertEqual([c.prices for c in changes(qs, 0)], [(115, -135)])


class Match(unittest.TestCase):
    def test_each_change_is_used_once(self):
        a = [q(0, (100, -120)), q(1 * S, (110, -130)), q(2 * S, (100, -120))]
        b = [q(int(0.5 * S), (100, -120))]
        pairs = match(a, b)
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0][0].t, a[0].t)

    def test_the_nearest_pair_wins(self):
        # b goes A -> B -> A; a's return to A pairs with b's return, not with b's first A
        a = [q(10 * S, (100, -120))]
        b = [q(0, (100, -120)), q(5 * S, (110, -130)), q(11 * S, (100, -120))]
        self.assertEqual(match(a, b)[0][1].t, b[2].t)

    def test_outside_the_window_is_not_a_pair(self):
        self.assertEqual(match([q(0, (100, -120))], [q(61 * S, (100, -120))]), [])

    def test_the_order_of_the_feeds_does_not_matter(self):
        a = [q(0, (100, -120)), q(3 * S, (100, -120)), q(4 * S, (110, -130))]
        b = [q(1 * S, (100, -120)), q(int(4.2 * S), (110, -130))]
        ab = sorted((x.t, y.t) for x, y in match(a, b))
        ba = sorted((y.t, x.t) for x, y in match(b, a))
        self.assertEqual(ab, ba)


class Figures(unittest.TestCase):
    def test_rounded(self):
        q = Quote("live", "soccer", (1, "regular", 0, "handicap", -0.5), (3.709, 1.251, None), 0, False)
        self.assertEqual(rounded(q, 2).prices, (3.71, 1.25, None))

    def test_summary(self):
        s = summary([1000.0, 300.0, -200.0, 50.0])
        self.assertEqual(s["first"], [75.0, 25.0])
        self.assertEqual(summary([0.0, 10.0])["first"], [50.0, 50.0])    # a tie counts for the second feed
        self.assertEqual(s["median_lead_ms"], [300, 200])
        self.assertEqual(s["median_difference_ms"], 50)      # the lower of the middle two of -200, 50, 300, 1000
        self.assertEqual(s["ahead"][0], [75.0, 25.0])
        self.assertEqual(s["sizes"][0], [25.0, 0.0])

    def test_locations_and_sports_weigh_the_same(self):
        rows = ([("us", "live", "soccer", 100.0)] * 300 + [("us", "live", "tennis", -100.0)] * 100
                + [("gb", "live", "soccer", 100.0)] * 100)
        f = figures(rows)["live"]
        self.assertEqual(f["us"]["all"]["first"], [75.0, 25.0])
        self.assertEqual(f["us"]["all_equal"]["first"], [50.0, 50.0])
        self.assertEqual(f["all"]["soccer"]["first"], [100.0, 0.0])
        self.assertEqual(f["all"]["all"]["first"], [87.5, 12.5])         # us 75%, gb 100%
        self.assertEqual(f["all"]["all_equal"]["first"], [50.0, 50.0])   # soccer 100%, tennis 0%

    def test_a_small_sport_is_left_out(self):
        rows = [("us", "live", "soccer", 100.0)] * 60 + [("us", "live", "tennis", -100.0)] * 10
        self.assertNotIn("tennis", figures(rows)["live"]["us"])


if __name__ == "__main__":
    unittest.main()
