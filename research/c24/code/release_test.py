"""Public-output consistency checks. These need no cache, Git refs or network.

These tests were added after estimation. They reconcile displays against the
locked outputs and do not fit a model, choose a sample, or change a grade.
"""
from pathlib import Path
import json
import re
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control


ROOT = Path(__file__).resolve().parents[1]


def table(name):
    return pd.read_csv(ROOT / "tables" / f"{name}.csv")


def test_source_receipts():
    for name in ("market_receipts", "options_receipts", "schedule_sources", "ecb_rule"):
        data = pd.read_csv(ROOT / f"{name}.csv")
        assert data.sha256.str.fullmatch(r"[a-f0-9]{64}").all()
        for u in data.url:
            parts = urlsplit(u)
            assert parts.scheme == "https" and parts.hostname and not parts.username and not parts.password
            params = {k.lower() for k in parse_qs(parts.query)}
            assert params.isdisjoint({"token", "key", "password", "api_key", "apikey", "access_token"})


def test_research_record_and_common_dates():
    doc = json.loads((ROOT / "codex_research.json").read_text())
    pooled = table("pooled")
    low = pooled.query("event == 'rv_low' and horizon == 1").set_index("denominator")
    assert doc["n"] == low.loc[21, "n"] and doc["grade"] == low.loc[21, "grade"]
    assert doc["base_rate"] == low.loc[21, "normal"]
    common = table("sensitivity").query("event == 'rv_low' and horizon == 1 and period == 'all'")
    for scale in (21, 250):
        ref = common[common.check == f"common_{scale}"].iloc[0]
        row = low.loc[scale]
        for key in ("n", "cases", "normal", "raised"):
            assert ref[key] == row[key]
        for key in ("normal", "raised"):
            assert f"{row[key]:.1%}" in doc["headline"]
    assert low.loc[21, "cases"] == low.loc[250, "cases"]


def test_forecast_table_and_cutoffs():
    doc = json.loads((ROOT / "today.json").read_text())
    report = (ROOT / "verdict.md").read_text()
    checks = table("snapshot").set_index("market", verify_integrity=True)
    assert len(checks) == len(doc["markets"]) == 56
    for rank, row in enumerate(doc["markets"], 1):
        ticker = row["market"]
        match = checks.loc[ticker]
        assert match["rank"] == rank and row["close"] == match.origin <= doc["as_of"]
        assert row["last_price_known_utc"] <= row["close_utc"]
        assert row["target_sessions"] == sorted(set(row["target_sessions"]))
        assert row["target_sessions"][-1] == match.end
        assert bool(match.holiday_thinned) == row["holiday_thinned"]
        np.testing.assert_allclose([match.estimate, match.normal], [row["probability"], row["normal"]])
        if rank <= 10 or rank > 46:
            item = f"| {rank} | {ticker} | {row['probability']:.2%} | {row['normal']:.2%} |"
            assert item in report
        if match.end <= doc["as_of"]:
            assert f"**{int(match.origin[-2:])}–{int(match.end[-2:])} Dec**" in report


def test_market_and_event_order():
    for name in ("by_market", "distinct_by_market", "by_event"):
        cells = table(name)
        event = name == "by_event"
        group = ["horizon", "event" if event else "market"]
        count = cells.groupby(group)["rank"].count()
        assert count.isin([0, 5] if event else [3]).all()
        for _, g in cells[cells["rank"].notna()].groupby(group):
            ranked = g.sort_values("rank")
            assert ranked["rank"].tolist() == list(range(1, len(g) + 1))
            known = ranked[ranked.selection != "early pooled reference"]
            assert (known.early_n >= 20).all() and (known.early_lift > 0).all()
            assert known.early_lift.is_monotonic_decreasing
            assert ranked["market" if event else "event"].is_unique


def test_annual_and_global_multiplicity():
    data = pd.read_csv(ROOT / "tests.csv")
    for p, q in (("p_annual", "q"), ("p_global", "q_global")):
        np.testing.assert_allclose(false_discovery_control(data[p]), data[q], atol=1e-8)
    score = (data["pass_cut"].astype(int) + data.both.astype(int) + data.beats_matches.astype(int))
    actual = np.select([data.lift < 0, (data.lift <= 0) | (data.n < 10), score == 3, score == 2],
                       ["D", "C", "A", "B"], default="C")
    assert (actual == data.grade).all()
    detail = ["what_looked_good", "what_broke", "what_remains"]
    assert data.loc[data.grade.isin(["C", "D"]), detail].notna().all().all()


def test_price_comparison_in_report():
    common = table("spx_strip").set_index("event").loc["all"]
    prices = table("implied")
    levels = prices.query("period == 'all' and cut == 'strict'")
    both = np.r_[levels.p_long, levels.p_short]
    np.testing.assert_allclose(false_discovery_control(both), np.r_[levels.q_long, levels.q_short],
                               atol=1e-8)
    report = (ROOT / "verdict.md").read_text()
    for field in ["day_bp", "month_bp"]:
        premium = common[field]
        net = premium - common.realised_bp - common.round_trip_bp - 0.10 * premium
        assert f"{net:+.2f} bp".replace("-", "−") in report.splitlines()[0]
    cash = levels[(levels["index"] == "VIX1D_CASH") & (levels.horizon == 1)]
    for r in cash[cash.event.isin(["all", "us_event", "fed", "us_cpi", "payrolls"])].itertuples():
        values = [r.avg_abs_bp, r.implied_abs_bp, r.total_cost_bp]
        row = [str(r.n), *(f"{x:.2f}" for x in values),
               f"{r.mean_net_bp:+.2f}", f"{r.mean_short_bp:+.2f}"]
        assert " | ".join(row).replace("-", "−") in report


def test_scores_and_calibration_in_report():
    report = (ROOT / "verdict.md").read_text()
    scores = table("brier")
    broad = scores[scores["sample"] == "all"]
    for (period, block), t in broad.groupby(["period", "block"]):
        t = t.sort_values("horizon")
        if period == "late":
            assert " | ".join(f"{x:.6f}" for x in t.brier) in report
        if period != "all" and block == "neighbours":
            assert " | ".join(f"{x:.2%}" for x in t.skill_vs_normal) in report
    bins = table("calibration")
    for attr in ["actual", "predicted"]:
        groups = ["sample", "period", "horizon", "block"]
        weighted = (bins[attr] * bins.mass).groupby([bins[k] for k in groups]).sum()
        expected = scores.set_index(groups).loc[weighted.index]
        np.testing.assert_allclose(weighted / expected.dates, expected[attr], atol=1e-8)


def test_thin_cell_sizes_and_signed_paths():
    data = pd.read_csv(ROOT / "thin.csv")
    keys = ["metric", "market", "event", "index", "period", "horizon", "denominator"]
    assert not data.duplicated(keys + ["date"]).any()
    counts = data.groupby(keys, dropna=False).date.transform("size")
    assert counts.between(3, 9).all() and counts.eq(data.n).all()
    assert data.signed_path_z.str.split(" / ").map(len).eq(data.horizon).all()
    assert data.chance_two_sided_iid.between(0, 1).all()
    assert (data.date < data.end).all()


def test_reader_contains_published_samples():
    html = (ROOT / "reader.html").read_text()
    payload = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>',
                                   html, flags=re.DOTALL)[1])
    main = pd.read_csv(ROOT / "tests.csv")
    iv = table("implied")
    for tag, frame in [("odds", main[main.metric == "odds"]), ("gaps", main[main.metric == "net_gap"]),
                       ("paired", table("matched_iv")), ("prices", iv[iv.cut == "strict"])]:
        cols, *rows = payload[tag]
        assert len(rows) == len(frame)
        actual = pd.DataFrame(rows, columns=cols)
        for key in cols:
            expected = frame[key].reset_index(drop=True)
            if pd.api.types.is_numeric_dtype(expected) and key != "index":
                np.testing.assert_allclose(actual[key].astype(float), expected, equal_nan=True)
            else:
                assert actual[key].fillna("").tolist() == expected.fillna("").tolist()
    assert payload["snapshot"] == json.loads((ROOT / "today.json").read_text())["markets"]
