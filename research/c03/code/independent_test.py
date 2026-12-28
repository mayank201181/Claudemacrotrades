"""Independent checks from definitions.md. Synthetic inputs only.

Run from this directory with python independent_test.py. No release history,
prices, fitted cells or holdout artifacts are opened by this test.
"""
from __future__ import annotations

import math
import unittest
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction as F

UTC = timezone.utc
DAY = timedelta(days=1)

# Calendar gaps exercise the two sides of the Bartlett boundary.
DAYS = [date(2019, 2, 4) + k * DAY for k in
        [0, 1, 5, 17, 28, 61, 62, 63, 64, 72, 88, 94, 112, 170, 172, 181, 238, 241]]
Z = [-2, 1, 3, -1, 0, None, -3, 2, None, -4, 1, 0, -2, 4, -5, 1, 2, 5]
RAW = [F(k, 10) if k is not None else None for k in
       [-3, 2, 5, -4, 0, 1, -7, 6, None, -12, 1, 0, -5, 11, -9, 2, 6, 7]]
D0 = [3, 0, -4, 1, 2, -3, 5, -1, 3, 0, None, -1, -2, -2, 8, 2, -5, -3]
LEG = [-1, 3, 2, 0, 3, 4, 1, 0, -1, 2, 5, -5, 1, 3, 1, -2, -1, 0]


def student_tail(t, df):
    # Substitution u=sqrt(df)*cot(theta) reduces the two-sided t tail to
    # the integral of sin(theta) ** (df-1). Evaluate by parts, no CDF library.
    def integral(angle):
        a, b = angle, 1 - math.cos(angle)
        for m in range(2, df):
            a, b = b, ((m - 1) * a - math.cos(angle) * math.sin(angle) ** (m - 1)) / m
        return a if df == 1 else b
    return integral(math.atan2(math.sqrt(df), abs(t))) / integral(math.pi / 2)


def reference_inference(estimate, scores, divisor, parameters):
    n = len(scores)
    # Exact rational arithmetic over ordered pairs, including both off-diagonals.
    quadratic = sum(si * sj * max(F(0), 1 - F(abs((di - dj).days), 63))
                    for di, si in scores for dj, sj in scores)
    variance = quadratic * F(n, n - parameters) / divisor**2
    if variance == 0:
        return None, None
    t = float(estimate) / math.sqrt(variance)
    return t, student_tail(t, n - parameters)


def reference_fit(x, y, step=F(1), side=0, days=DAYS):
    pairs = [(d, F(a) / step, F(b)) for d, a, b in zip(days, x, y)
             if a is not None and b is not None and (side == 0 or a * side > 0)]
    n = len(pairs)
    sx = sum(a for _, a, _ in pairs)
    sy = sum(b for _, _, b in pairs)
    sxx = sum(a * a for _, a, _ in pairs) - sx * sx / n
    sxy = sum(a * b for _, a, b in pairs) - sx * sy / n
    syy = sum(b * b for _, _, b in pairs) - sy * sy / n
    if n < 5 or sxx == 0:
        return dict(n=n, slope=None, t=None, r2=None)
    slope = sxy / sxx
    alpha = (sy - slope * sx) / n
    scores = [(d, (a - sx / n) * (b - alpha - slope * a)) for d, a, b in pairs]
    t, p = reference_inference(slope, scores, sxx, 2)
    nonzero = [(a, b) for _, a, b in pairs if a != 0]
    return dict(n=n, nonzero=len(nonzero), slope=float(slope), t=t, p=p,
                r2=float(sxy**2 / (sxx * syy)) if syy else None, mean=float(sy / n),
                hit=sum(a * b * slope > 0 for a, b in nonzero) / len(nonzero),
                same=sum(a * b > 0 for a, b in nonzero) / len(nonzero))


def reference_drift(days=DAYS):
    # Eligibility uses native surprise, including an observation without z.
    values = [(day, leg if initial > 0 else -leg)
              for day, raw, initial, leg in zip(days, RAW, D0, LEG)
              if raw and initial and leg is not None]
    n = len(values)
    avg = F(sum(v for _, v in values), n)
    t, p = reference_inference(avg, [(d, v - avg) for d, v in values], n, 1)
    return dict(n=n, mean=float(avg), share=sum(v > 0 for _, v in values) / n, t=t, p=p)


def reference_bh(probabilities):
    # For each distinct p, use the smallest adjusted threshold over p or larger.
    # Missing tests count at one, yet have no q of their own.
    ordered = sorted(1 if p is None else p for p in probabilities)
    factors = [min(1, p * len(ordered) / i) for i, p in enumerate(ordered, 1)]
    return [None if p is None else min(factors[ordered.index(p):]) for p in probabilities]


def sessions():
    # 16:00 UTC test marks. The two deleted blocks break the exit and the entry.
    values = {}
    start = datetime(2020, 12, 29, 16, tzinfo=UTC)
    for i in range(368):
        d = start + i * DAY
        if d.weekday() >= 5 or "2021-03-05" <= str(d.date()) <= "2021-03-15" or (
                "2021-04-05" <= str(d.date()) <= "2021-04-14"):
            continue
        values[d] = 10000 + i * 11 + (i * 19) % 53
        if d.date() == date(2021, 2, 4):
            values[d] = values[d - DAY]  # a flat candidate
    return values


def categories(release):
    # 18 hours of lag moves a Thursday anchor to Wednesday 22:00 UTC.
    d = str(release.date())
    if d == "2021-05-05":
        return None, None
    if d == "2021-02-17":
        return "hiking", "low"
    if d == "2021-02-24":
        return "hold", "high"
    if d == "2021-05-12" or release.hour != 22 or release.weekday() != 2:
        return "cutting", "high"
    return "hiking", "high"


ANCHOR = datetime(2021, 1, 14, 16, tzinfo=UTC)
LAG = timedelta(hours=18)
OTHER = ANCHOR + 14 * DAY


def reference_candidates():
    values = sessions()
    all_marks = sorted(values)
    result = {}
    for i, d in enumerate(all_marks):
        if i == 0 or d in (ANCHOR, OTHER) or d.year != ANCHOR.year or d.weekday() != ANCHOR.weekday():
            continue
        if categories(d - LAG) != categories(ANCHOR - LAG):
            continue
        span = all_marks[i - 1:i + 6]
        if len(span) != 7 or any(y - x > 7 * DAY for x, y in zip(span, span[1:])):
            continue
        if span[-1].year != 2021:
            continue
        immediate = values[d] - values[span[0]]
        if immediate:
            follow = values[span[-1]] - values[d]
            result[d] = follow if immediate > 0 else -follow
    return result


def exact_tail_half():
    # Eight independent draws from {-1,+1}. A mean >= .5 needs six positives.
    return sum(math.comb(8, i) for i in (6, 7, 8)) / 2**8


# Production imports below this point. Reference values above use only Python's
# standard library and rational arithmetic, independently of the estimator.
import numpy as np

import engine
import state
import statistics_c03 as stats
import windows


def array(x):
    return np.asarray(x, dtype=float)


def ordinal_days():
    return np.array([(d - date(1970, 1, 1)).days for d in DAYS])


class SyntheticStates:
    def policy_state(self, country, t):
        assert country == "US"
        codes = {"hiking": 1, "hold": 0, "cutting": -1, None: 9}
        return np.array([codes[categories(datetime.fromtimestamp(int(s), UTC))[0]] for s in t])

    def risk_state(self, t):
        codes = {"high": 1, "low": 0, None: 9}
        return np.array([codes[categories(datetime.fromtimestamp(int(s), UTC))[1]] for s in t])


class IndependentTests(unittest.TestCase):
    def fields(self, got, expected):
        for k, v in expected.items():
            with self.subTest(field=k):
                if v is None:
                    self.assertTrue(math.isnan(got[k]))
                else:
                    self.assertAlmostEqual(got[k], v, places=11)

    def test_fit_and_sign(self):
        main = reference_fit(Z, D0)
        native = reference_fit(RAW, D0, F(1, 10))
        pos, neg = reference_fit(Z, D0, side=1), reference_fit(Z, D0, side=-1)
        mask = np.ones(len(DAYS), dtype=bool)
        pre = np.arange(len(DAYS)) % 2 == 0
        got = stats.estimate(ordinal_days(), array(RAW), array(Z), array(D0), mask, pre, .1)
        self.fields(got, dict(n=main["n"], n_nonzero=main["nonzero"], slope_1sd=main["slope"],
                              t_hac=main["t"], r2=main["r2"], n_raw=native["n"],
                              n_raw_nonzero=native["nonzero"], slope_step=native["slope"],
                              t_step_hac=native["t"], r2_step=native["r2"], hit_rate=main["hit"],
                              same_sign_share=main["same"], n_pos=pos["n"], n_neg=neg["n"],
                              slope_pos_1sd=pos["slope"], slope_neg_1sd=neg["slope"],
                              mean_pos=pos["mean"], mean_neg=neg["mean"], event_n=17,
                              n_at_consensus=2, mean_abs_at_consensus=1.5))
        self.assertAlmostEqual(stats.p_two(got["t_hac"], main["n"] - 2), main["p"], places=12)
        self.assertAlmostEqual(got["same_sign_share_raw"], native["same"])

    def test_degenerate_and_drift(self):
        for x in (np.arange(4), np.ones(10)):
            self.assertTrue(all(math.isnan(v) for v in stats.fit(np.arange(len(x)), x, 2 * x + 1)))
        x = np.arange(10)
        self.assertTrue(math.isnan(stats.fit(x, x, 2 * x + 1)[1]))
        got = reference_drift()
        self.assertEqual(got["n"], 12)
        self.assertEqual(got["share"], .25)
        self.assertAlmostEqual(got["mean"], -5 / 6)
        active = np.array([bool(x and move) for x, move in zip(RAW, D0)])
        actual = np.sign(array(D0)) * array(LEG)
        result = stats.drift(ordinal_days(), actual, active, np.zeros((len(DAYS), 1999)), np.zeros(len(DAYS)))
        self.fields(result, dict(n=got["n"], aligned_mean=got["mean"], extend_share=got["share"],
                                 t_hac=got["t"], p=got["p"], matched_n=0, placebo_p=None))
        small = active & (active.cumsum() <= 7)
        result = stats.drift(ordinal_days(), actual, small, np.zeros((len(DAYS), 1999)), np.zeros(len(DAYS)))
        self.fields(result, dict(n=7, t_hac=None, p=None))

    def test_bh_and_gates(self):
        probabilities = [0, None, 1e-7, 1e-7, 1e-5, .01, .1, 1] + [None] * 16440
        expected = reference_bh(probabilities)
        np.testing.assert_allclose(stats.bh(array(probabilities)), array(expected), atol=1e-15, equal_nan=True)
        development = dict(p=.03, aligned_mean=1.)
        passing = dict(p=.04, q=.09999, aligned_mean=1., matched_mean=1.,
                       matched_n=8, matched_share=.8, placebo_p=.04999)
        self.assertEqual(stats.label(development, passing)[0], "TRADABLE DRIFT")
        for change in (dict(q=.1), dict(matched_n=7), dict(matched_share=.7999),
                       dict(matched_mean=-1.), dict(placebo_p=.05)):
            self.assertEqual(stats.label(development, dict(passing, **change))[0], "WATCH")
        for change in (dict(aligned_mean=-1.), dict(aligned_mean=0), dict(p=.1, q=.1), dict(p=np.nan)):
            self.assertEqual(stats.label(development, dict(passing, **change))[0], "NONE")

    def test_placebo_calendar_and_sign(self):
        candidates = reference_candidates()
        self.assertEqual(len(candidates), 39)
        prices = state.Series.make([(int(d.timestamp()), v) for d, v in sessions().items()])
        t = np.array([int((x - LAG).timestamp()) for x in (ANCHOR, OTHER)])
        w = windows.Window(prices, "VIX", t)
        states = SyntheticStates()
        # Include a second, ineligible announcement that is still forbidden as a control.
        args = ("US_CPI", np.array([True, False]), states, states.policy_state("US", t), states.risk_state(t), "is")
        draws, count = w.controls(*args)
        self.assertEqual(draws.shape, (2, 1999))
        np.testing.assert_array_equal(count, [len(candidates), 0])
        self.assertTrue(np.isnan(draws[1]).all())
        self.assertEqual(set(draws[0]), set(candidates.values()))
        # A uniform sample of dates assigns mass by date count, not by unique return.
        for value in set(candidates.values()):
            prob = list(candidates.values()).count(value) / len(candidates)
            bound = 5 * math.sqrt(prob * (1 - prob) / 1999)
            self.assertAlmostEqual(float(np.mean(draws[0] == value)), prob, delta=bound)
        np.testing.assert_array_equal(w.controls(*args)[0], draws)

    def test_placebo_fixed_tail_and_matched_subset(self):
        # Eight matched observations have mean +.5, two unmatched make the
        # overall mean negative. The specified development direction is positive.
        sample = array([0, 1] * 4 + [-9, -8])
        flags = np.ones(10, bool)
        counts = np.array([2] * 8 + [0, 0])
        random = np.random.default_rng(20261127).choice([-1, 1], (10, 1999))
        days = np.arange(10) * 70
        got = stats.drift(days, sample, flags, random, counts, direction=1)
        number = sum(sum(column) >= 4 for column in random[:8].T)
        self.fields(got, dict(matched_n=8, matched_share=.8, matched_mean=.5, placebo_p=(1 + number) / 2000))
        self.assertAlmostEqual(got["placebo_p"], exact_tail_half(), delta=.04)
        other = stats.drift(days, sample, flags, random, counts, direction=-1)
        self.assertAlmostEqual(other["placebo_p"], (1 + sum(sum(v) <= 4 for v in random[:8].T)) / 2000)
        zero = stats.drift(days, sample, flags, random * 0, counts, direction=1)
        self.assertAlmostEqual(zero["placebo_p"], 1 / 2000)

    def test_clocks_units_and_scale(self):
        start = datetime(2018, 1, 1, tzinfo=UTC)
        t = datetime(2021, 1, 1, tzinfo=UTC)
        hist = [(start - DAY, -900)] + [(start + i * DAY, x) for i, x in enumerate([1, -2, 0, 0, -1, 2, -3, 3])]
        hist += [(t, 900), (t + DAY, 901)]
        self.assertEqual(state.scale_asof(t, hist), (8, 2.))
        self.assertEqual(state.scale_asof(t, hist[2:]), (7, None))
        prices = state.Series.make([(int((t + i * DAY).timestamp()), 100 + i) for i in range(25)])
        tie = np.array([int((t + DAY).timestamp())])
        for asset, change in (("VIX", lambda i: i), ("US_2Y", lambda i: 100 * i),
                              ("US_EQ", lambda i: 100 * math.log((100 + i) / 100))):
            w = windows.Window(prices, asset, tie)
            for h in (0, 1, 5, 20):
                self.assertAlmostEqual(w.moves["D" + str(h)][0], change(h + 2), places=11)
            self.assertAlmostEqual(w.aligned[0], change(7) - change(2), places=11)
        self.assertTrue(math.isnan(windows.Window(prices.clip(tie[0]), "VIX", tie).moves["D0"][0]))

    def test_gap_across_event(self):
        # A long halt straddling the announcement still breaks the window even
        # if the baseline and next observation are each less than a week away.
        first = int(datetime(2021, 1, 1, 12, tzinfo=UTC).timestamp())
        release = np.array([first + 5 * 86400])
        for gap in (7, 10):
            prices = state.Series.make([(first, 10), (first + gap * 86400, 12)])
            w = windows.Window(prices, "VIX", release)
            delta = w.moves["D0"][0]
            if gap == 7:
                self.assertEqual(delta, 2.)
            else:
                self.assertTrue(math.isnan(delta))

    def test_regime_boundaries(self):
        day = int(datetime(2021, 11, 30, tzinfo=UTC).timestamp())
        base = day - 183 * 86400
        rates = state.Series.make([(base - 86400, 2.), (base, 9.), (day - 86400, 2.01), (day, 0.)])
        vix = state.Series.make([(day - (252 - i) * 86400, v)
                                 for i, v in enumerate(list(range(1, 252)) + [126, 999])])
        states = state.States({"US_POLICY": rates, "VIX": vix})
        np.testing.assert_array_equal(states.policy_state("US", np.array([day + 1, day + 15 * 86400])), [1, 9])
        # Median including the 252nd mark equals it, a low-regime tie.
        times = np.array([day - 86400, day, day + 1, day + 7 * 86400, day + 7 * 86400 + 1])
        np.testing.assert_array_equal(states.risk_state(times), [9, 0, 1, 1, 9])

    def test_synthetic_development_grid(self):
        # A synthetic weekly release. Each block has one baseline and six daily
        # observations. Every third release has no strict quote. Its z never
        # enters the strict fit, whose scale is deliberately twice the main one.
        start = datetime(2019, 1, 7, 16, tzinfo=UTC)
        days = [(start + 7 * j * DAY).date() for j in range(len(D0))]
        points, announcements, strict_x, legs = [], [], [], []
        for i, (raw, z, move, leg) in enumerate(zip(RAW, Z, D0, LEG)):
            mark = start + 7 * i * DAY
            before = mark - DAY
            points.append((int(before.timestamp()), 100))
            strict = i % 3 != 0
            pre_z = z / 2 if strict and z is not None else None
            strict_x.append(pre_z)
            legs.append(leg if move is not None else None)
            for h in range(6):
                level = 100 + (move or 0) + (leg if h == 5 else 0)
                points.append((int((mark + h * DAY).timestamp()), level))
            if move is None:
                continue
            announcements.append(dict(country="US", release_utc=(mark - timedelta(hours=1)).isoformat(),
                                      surprise=float(raw) if raw is not None else None,
                                      z=z, pre_z=pre_z, timing="pre_release" if strict else "retrospective"))
        prices = state.Series.make(points)
        states = state.States({})
        series = windows.Events(announcements, states)
        grid = list(engine.cell_rows("US_CPI", "VIX", series, prices, states, "is", {}, ""))
        self.assertEqual(len(grid), 160)
        self.assertEqual(len({(r["window"], r["regime"]) for r in grid}), 160)
        exported = engine.apply_tests(grid, {}, "is", 32)
        self.assertEqual(len(exported), 32)
        lookup = {(r["window"], r["regime"]): r for r in grid}
        for key, x in (("all", Z), ("pre_only/all", strict_x)):
            expected = reference_fit(x, D0, days=days)
            self.fields(lookup["D0", key], dict(n=expected["n"], slope_1sd=expected["slope"],
                                               t_hac=expected["t"], hit_rate=expected["hit"]))
        self.assertEqual(lookup["D0", "hiking"]["n"], 0)
        self.assertEqual(lookup["D0", "2012_2019"]["n"], lookup["D0", "all"]["n"])
        self.assertEqual(lookup["D0", "all"]["label"], "DESCRIPTIVE")
        actual = lookup["DRIFT_1_5", "all"]
        expected, fit = reference_drift(days), reference_fit(Z, legs, days=days)
        self.fields(actual, dict(is_n=expected["n"], is_aligned_mean=expected["mean"], is_p=expected["p"],
                                 is_t_hac=expected["t"], is_extend_share=expected["share"],
                                 slope_1sd=fit["slope"], t_hac=fit["t"]))
        self.assertEqual(actual["label"], "PENDING")

    def test_development_boundary(self):
        # Only sentinel endpoint integers cross the boundary, never market data.
        event = dict(country="US", timing="pre_release", surprise=1, z=None, pre_z=None)
        series = windows.Events([dict(event, release_utc=f"2021-12-{i:02d}T17:00:00Z")
                                 for i in (12, 13)], state.States({}))
        class Endpoints:
            aligned = np.array([1., 1.])
            ends = {"D5": np.array([windows.BOUND - 1, windows.BOUND])}
        np.testing.assert_array_equal(series.drift_mask(Endpoints(), "is"), [True, False])


if __name__ == "__main__":
    unittest.main()
