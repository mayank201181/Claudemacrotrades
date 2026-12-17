"""Synthetic-only regression checks. No research data or production code."""

import csv
import math
import statistics
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from . import stat_audit as audit
else:
    import stat_audit as audit


def fixture():
    # The first two trials tie, with disjoint exceedances. The fourth is a
    # poor alternative whose recentering matters to the first trial's SPA.
    a = np.tile([1.0, -1.0], 500)
    zeros = np.zeros(1000)
    shifts = np.stack([a, -a, a, -a, zeros, a * 1e-13, zeros, zeros])
    table = pd.DataFrame({
        "cell": [f"synth{i}" for i in range(8)],
        "asset_class": ["FX", "FX", "Equities", "FX"] + ["Rates"] * 4,
        "family": ["Reversal", "TSMOM", "Reversal", "Reversal"] + ["Trend"] * 4,
        "h": [5, 5, 20, 60, 20, 5, 60, 60],
        "regime": ["all"] + ["fed"] * 7,
        "n": [100, 20, 30, 40, 0, 3, 1, 8],
        "ev_net": [1.0, -0.25, -2.0, 3.0, np.nan, 5.0, 1.0, 1.0],
        "delta_atr": [0.0, 1.0, 2.0, -3.0, np.nan, 2.0, 1.0, 1.0],
        "n_eff": [40.5, 20.0, 30.0, 40.0, np.nan, 1.9, 1.0, 8.0],
        "sr": [0.9, -0.1, 0.1, 0.2, np.nan, 5.0, np.nan, 1.0],
        "skew": [0.3, -0.6, np.nan, 0.1, np.nan, 0.0, np.nan, 1.0],
        "kurtosis": [3.0, 2.0, np.nan, 4.0, np.nan, 5.0, np.nan, 1.0],
    })
    return table, shifts


def reference(table, shifts):
    """Small brute-force reference. Rebuild each hypothesis's entire test set."""
    se = np.array([statistics.stdev(x) for x in shifts])
    n = len(table)
    t = np.zeros(n)
    boot = np.zeros_like(shifts)
    for i, row in table.iterrows():
        if se[i] > 1e-12 and row.n:
            t[i] = (row.ev_net if row.regime == "all" else row.delta_atr) / se[i]
            boot[i] = shifts[i] / se[i]

    def p(samples, observed):
        return (1 + sum(x >= observed - 1e-12 for x in samples)) / 1001

    raw = np.array([p(boot[i], t[i]) for i in range(n)])
    rw = [p(boot[t <= x].max(axis=0), x) for x in t]
    step = np.array([max(v for y, v in zip(t, rw) if y >= x) for x in t])
    bh = [min(n * r / sum(raw <= r) for r in raw if r >= x) for x in raw]
    spa = []
    cutoff = -math.sqrt(2 * math.log(math.log(1827)))
    for _, row in table.iterrows():
        group = table.index[(table.asset_class == row.asset_class) & (table.family == row.family)]
        reference_draws = [np.zeros(1000)]
        for j in group:
            reference_draws.append(boot[j] + (t[j] if t[j] < cutoff else 0))
        spa.append(p(np.max(reference_draws, axis=0), max(0.0, max(t[group]))))

    norm = statistics.NormalDist()
    gamma = 0.5772156649015329
    sr_sd = statistics.stdev(table.loc[(table.n_eff >= 2) & np.isfinite(table.sr), "sr"])
    hurdle = sr_sd * (
        (1 - gamma) * norm.inv_cdf(1 - 1 / n) + gamma * norm.inv_cdf(1 - 1 / (math.e * n))
    )
    scores = np.full(n, np.nan)
    for i, row in table.iterrows():
        var = 1 - row["skew"] * row.sr + (row["kurtosis"] - 1) * row.sr**2 / 4
        if row.n >= 2 and row.n_eff >= 2 and var > 0:
            scores[i] = (row.sr - hurdle) * math.sqrt((row.n_eff - 1) / var)
    return dict(se=se, t_stat=t, p_raw=raw, rw_p=step, q=bh, spa_p=spa, dsr_z=scores,
                dsr_prob=[norm.cdf(z) for z in scores])


def validation_weights():
    """Independently evolve the stationary bootstrap by explicit time recursion."""
    # First eight SHA-256 bytes of 20261214|SB|validation in little-endian order.
    rng = np.random.default_rng(18347436158448516500)
    path = rng.integers(1827, size=(1000, 1827))
    restart = rng.random(path.shape) < 1 / 63
    for day in range(1, 1827):
        keep = ~restart[:, day]
        path[keep, day] = (path[keep, day - 1] + 1) % 1827
    return np.array([np.bincount(x, minlength=1827) - 1 for x in path], dtype=np.int32)


class SyntheticTests(unittest.TestCase):
    def test_correlated_trials_and_row_order(self):
        rng = np.random.default_rng(478311)
        size = 37
        common = rng.normal(size=(1, 1000))
        scale = np.exp(rng.normal(size=(size, 1)))
        shifts = scale * (0.8 * common + 0.6 * rng.normal(size=(size, 1000)))
        table = pd.DataFrame({
            "cell": [f"key{i}" for i in range(size)],
            "asset_class": rng.choice(["FX", "Equities", "Rates"], size),
            "family": rng.choice(["Trend", "Carry"], size),
            "regime": rng.choice(["all", "quad_us", "inflation"], size),
            "h": rng.choice([5, 20, 60], size),
            "n": np.full(size, 260),
            "ev_net": scale[:, 0] * rng.normal(0, 2, size),
            "delta_atr": scale[:, 0] * rng.normal(0, 2, size),
            "sr": rng.normal(0, 0.3, size),
            "skew": rng.uniform(-0.9, 0.9, size),
            "kurtosis": rng.uniform(2, 6, size),
            "n_eff": rng.uniform(2, 260, size),
        })
        reference_values = reference(table, shifts)
        # The full brute-force answer is unchanged if every row is repeated
        # equally often, except DSR whose prespecified grid size must grow.
        for copies in (1, 15):
            order = rng.permutation(np.tile(np.arange(size), copies))
            rows = table.iloc[order].reset_index(drop=True)
            calc = audit.estimates(rows, shifts[order], 1827)
            for k, expected in reference_values.items():
                with self.subTest(field=k, copies=copies):
                    if copies > 1 and k.startswith("dsr_"):
                        self.assertFalse(np.allclose(calc[k], np.asarray(expected)[order]))
                    else:
                        np.testing.assert_allclose(calc[k], np.asarray(expected)[order],
                                                   atol=1e-12, rtol=0, equal_nan=True)

    def test_all_estimates(self):
        table, shifts = fixture()
        calc = audit.estimates(table, shifts, 1827)
        for k, expected in reference(table, shifts).items():
            with self.subTest(field=k):
                np.testing.assert_allclose(calc[k], expected, atol=1e-12, rtol=0, equal_nan=True)
        self.assertEqual(calc["rw_p"][:2].tolist(), [1.0, 1.0])
        self.assertEqual(calc["spa_p"][0], 501 / 1001)
        self.assertEqual(calc["spa_p"][2], 1 / 1001)
        self.assertEqual(calc["p_raw"][4:].tolist(), [1.0] * 4)

    def test_stepdown_running_max_and_tolerance(self):
        table, shifts = fixture()
        # Two top tests, weaker with a smaller unadjusted step p-value.
        shifts[0] = np.tile([math.sqrt(2), -math.sqrt(2), 0, 0], 250)
        table.loc[0, "ev_net"] = 1.1
        table.loc[1, "delta_atr"] = 1.05
        table.loc[2, "delta_atr"] = 1.0 + 5e-13
        calc = audit.estimates(table, shifts, 1827)
        self.assertEqual(calc["p_raw"][1], 1 / 1001)
        self.assertEqual(calc["p_raw"][2], 501 / 1001)
        self.assertEqual(calc["rw_p"][:2].tolist(), [251 / 1001] * 2)
        table.loc[2, "delta_atr"] = 1.0 + 2e-12
        self.assertEqual(audit.estimates(table, shifts, 1827)["p_raw"][2], 1 / 1001)

    def test_missingness_and_dispersion(self):
        table, _ = fixture()
        table.loc[1:, "sr"] = np.nan
        for col in audit.deflated_sharpe(table):
            self.assertTrue(np.isnan(col).all())
        for x, y, status in [(1, 1 + 9e-10, "PASS"), (1, 1 + 2e-9, "FAIL"),
                             (np.nan, np.nan, "PASS"), (np.nan, 0, "FAIL"),
                             (np.inf, np.inf, "FAIL")]:
            self.assertEqual(audit.compare("z", np.array([x]), np.array([y]))[1], status)

    def test_cli_and_corruption(self):
        table, shifts = fixture()
        table = table.assign(**reference(table, shifts))
        weights = validation_weights()
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            directory = Path(tmp)
            report = directory / "checks.csv"
            args = ["--summary", tmp, "--split", "validation", "--out", str(report)]

            def run(expected_status):
                table.to_csv(directory / "cells_validation.csv.gz", index=False)
                np.save(directory / "validation_weights.npy", weights)
                np.save(directory / "validation_null.npy", shifts)
                self.assertEqual(audit.main(args), expected_status)
                with report.open(encoding="utf-8") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), 9)
                return {r["check"] for r in rows if r["status"] == "FAIL"}

            self.assertEqual(run(0), set())
            weights[123, 6] -= 1
            weights[123, 7] += 1
            table.loc[0, "q"] -= 0.01
            table.loc[1, "dsr_z"] = np.nan
            self.assertEqual(run(1), {"weights", "q", "dsr_z"})


if __name__ == "__main__":
    unittest.main()
