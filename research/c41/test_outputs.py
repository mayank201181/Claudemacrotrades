"""End-to-end checks on the published evidence. No download or price cache required."""
import json
from pathlib import Path
import re
import numpy as np
import pandas as pd
import pytest
from scipy.special import erfc
from scipy.stats import false_discovery_control

from config import (ASOF, CLASS, CLASSES, CUTS, DAYS, DRAWS, ERAS, FOCUS, HERE, HS,
                    NY, SCHEDULE, SIDES, verify_task)

ONE = "USDJPY/new/close/5/fade"


def read(name):
    return pd.read_csv(HERE / name, low_memory=False)


def data(name):
    return json.loads((HERE / name).read_text(), parse_constant=lambda a: pytest.fail(a))


@pytest.fixture(scope="module")
def t():
    return read("tests.csv").set_index("test", verify_integrity=True)


@pytest.fixture(scope="module")
def m():
    return read("moves.csv.gz")


@pytest.fixture(scope="module")
def p():
    return read("paths.csv.gz")


def near(a, b):
    np.testing.assert_allclose(a, b, rtol=2e-8, atol=3e-8, equal_nan=True)


def test_task_and_release_exclusions():
    verify_task()
    r = read("releases.csv")
    assert not r.duplicated(["date", "series"]).any()
    assert r.utc.notna().all() and (pd.to_datetime(r.utc, utc=True) <= ASOF).all()
    near(r.cut.to_numpy(), r.series.map(CUTS).to_numpy())
    assert (r.gap.abs().ge(r.cut) == r.side.notna()).all()
    assert set(r.side.dropna()) == set(SIDES)
    x = r[r.fresh_leader]
    assert len(x) == 642 and x.date.is_unique
    assert not x.c33_date.any()
    assert not x.side.isin(["NFP_below", "CPI_above"]).any()
    assert r.loc[r.side == "CPI_above", "c33_date"].all()
    strict = r[r.same_pre_side]
    assert (pd.to_datetime(strict.capture_utc, utc=True) < pd.to_datetime(strict.utc, utc=True)).all()
    assert (strict.signed_pre_units * np.sign(strict.gap) >= 1).all()
    assert len(x[x.same_pre_side]) == 37


def test_state_known_before_print():
    a = read("audit/known_at_release.csv")
    priced = a[a.priced_bp.notna()]
    assert (priced.effr_cut < priced.zq_prior).all()
    assert (priced.zq_prior < priced.date).all()
    assert (priced.date <= priced.meeting).all()
    assert (priced.zq_prior.str[:7] == priced.meeting.str[:7]).all()
    assert (pd.to_datetime(priced.date) - pd.to_datetime(priced.zq_prior)).dt.days.between(1, 4).all()
    meeting = pd.to_datetime(priced.meeting)
    assert ((meeting.dt.days_in_month - meeting.dt.day) >= 4).all()
    c = a[a.cot_yen_short.notna()]
    assert (pd.to_datetime(c.cot_safe) < pd.to_datetime(c.date)).all()
    assert (pd.to_datetime(c.date)-pd.to_datetime(c.cot_asof)).dt.days.between(0, 25).all()
    rel = pd.to_datetime(c.cot_release, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    assert (pd.to_datetime(c.cot_safe) - rel).dt.days.eq(7 * c.cot_timing.eq("estimated calendar")).all()
    assert not (c.cot_yen_short & c.cot_yen_long).any()


def test_market_scope_clocks_and_rolls():
    a = read("markets.csv").set_index("market")
    assert set(a.index) == set(CLASS) and len(a) == 56 and a.same_as_C33.all()
    assert a.ohlc_including_separate_ranges.gt(0).all()
    assert (a.n_ohlc == 0).sum() == 6
    assert (a["class"] == a.index.map(CLASS)).all()
    assert a.round_trip.gt(0).all() and a.floor.gt(0).all()
    assert a.cost_grid.str.startswith("https://").all()
    fx = a[a["class"] == "FX"]
    assert fx.cut.eq("17:00").all() and fx.zone.eq(NY).all()
    clock = read("audit/fx_clock.csv").set_index("market")
    assert set(clock.index) == set(fx.index)
    assert clock.loc["USDCNH", "n"] == 0
    assert (read("audit/cnh_daily.csv").n < 30).all()
    assert clock.closest.value_counts().to_dict() == {"previous": 18, "same": 2}
    checks = read("audit/market_checks.csv")
    assert set(checks.loc[checks.reference.eq("main C13 NY17 terminal H1"), "market"]) == set(fx.index)
    rolls = read("roll_days.csv")
    assert len(rolls) == a.rolls.sum() == 1979
    assert not rolls.duplicated(["market", "date"]).any()
    assert (rolls.prior < rolls.date).all()
    assert (rolls.paired_as_of.notna() == rolls.method.ne("omitted bridge")).all()
    assert (rolls.dropna().paired_as_of <= rolls.dropna().prior).all()


def test_event_and_publication_clocks(m):
    assert not m.duplicated(["market", "h", "date", "side"]).any()
    assert (m.h.isin(HS)).all()
    stamps = {k: pd.to_datetime(m[k], utc=True) for k in
              ("utc", "prior_utc", "bell_utc", "available_utc", "end_utc", "end_available_utc")}
    for a, b in [("prior_utc", "utc"), ("utc", "bell_utc"), ("bell_utc", "end_utc")]:
        assert (stamps[a] < stamps[b]).all()
    assert (stamps["available_utc"] >= stamps["bell_utc"]).all()
    assert (stamps["end_available_utc"] >= stamps["end_utc"]).all()
    assert (stamps["end_available_utc"] <= ASOF).all()
    assert (stamps["end_available_utc"][m.date < "2019"].dt.tz_convert(NY).dt.year < 2019).all()
    fx = m.market.map(CLASS).eq("FX")
    for k in ("bell_utc", "end_utc"):
        mark = stamps[k][fx].dt.tz_convert(NY)
        assert (mark.dt.hour.eq(17) & mark.dt.minute.eq(0)).all()
    assert stamps["bell_utc"][fx].dt.tz_convert(NY).dt.strftime("%Y-%m-%d").eq(m.date[fx]).all()
    assert not m.loc[m.market.eq("US2Y"), "announced"].any()


def test_every_control_older_and_costed(m, p):
    for frame in (m, p):
        assert frame.cost_z.gt(0).all()
        near(frame.net_fade_z, frame.gross_fade_z - frame.cost_z)
        near(frame.control_net_z, frame.control_fade_z - frame.control_cost_z)
        assert frame.control_n.between(0, 3).all()
        assert frame.big.eq(frame.first_z.abs() >= 2).all()
        paired = frame[frame.control_n > 0].copy()
        assert paired.control_cost_z.gt(0).all()
        assert (paired.control_first_z * paired.first_z > 0).all()
        donors = paired.control_dates.str.split("|", regex=False)
        assert donors.str.len().eq(paired.control_n).all()
        stacked = donors.explode()
        assert (stacked < paired.date.reindex(stacked.index)).all()
        assert not stacked.isin(set(read("releases.csv").date)).any()


def test_full_shift_family(t):
    shifts = read("audit/shifts.csv")
    assert len(shifts) == DRAWS == 2000
    assert shifts.draw.tolist() == list(range(1, 2001))
    for era, n in [("early", (DAYS.year < 2019).sum()), ("late", (DAYS.year >= 2019).sum())]:
        assert shifts[era + "_offset"].between(21, n - 21).all()
    assert t.index[0] == ONE and len(t) == 2654
    assert t.n.eq(t.early_n + t.late_n).all()
    for prefix in ("", "early_", "late_"):
        prob = t[prefix + "p"]
        assert prob.between(1 / 2001 - 1e-10, 1).all()
        near(prob * 2001, np.rint(prob * 2001))
        near(false_discovery_control(prob), t[prefix + "q"])
        assert t[prefix + "valid_shifts"].between(0, 2000).all()
    assert set(t[t.group.eq("new") & t.basis.eq("close")].market) == set(CLASS) | {"ALL"}
    for market in FOCUS:
        for side in SIDES:
            for h in HS:
                for metric in ("fade", "kept"):
                    assert f"{market}/{side}/close/{h}/{metric}" in t.index


def test_recompute_every_new_daily_result(m, t):
    eligible = m[m.fresh_leader & m.control_n.gt(0)].copy()
    eligible["event"] = (eligible.gross_fade_z > 0).astype(float)
    eligible["size"] = eligible.first_z.abs()
    eligible["matching_size"] = eligible.control_first_z.abs()
    for h in HS:
        x = eligible[eligible.h == h]
        assert not x.duplicated(["market", "date"]).any()
        blocks = {**dict(tuple(x.groupby("market"))), "ALL": x.groupby("date", as_index=False).mean(numeric_only=True)}
        for market in [*CLASS, "ALL"]:
            r = t.loc[f"{market}/new/close/{h}/fade"]
            if market not in blocks:
                assert r.n == 0 and r.p == 1 and r.grade == "C"
                continue
            rows = blocks[market]
            for prefix, y in [("", rows), ("early_", rows[rows.date < "2019"]), ("late_", rows[rows.date >= "2019"])]:
                assert r[prefix + "n"] == len(y)
                if len(y):
                    near([r[prefix + c] for c in ("rate", "matched", "kept", "base_kept", "net_z", "fee_z")],
                         [y.event.mean(), y.control_reversal.mean(), 1-y.gross_fade_z.sum()/y["size"].sum(),
                          1-y.control_fade_z.sum()/y.matching_size.sum(), y.net_fade_z.mean(), y.cost_z.mean()])


def test_path_and_hour_accounting(p, t):
    x = p[(p.basis == "touch") & p.fresh_leader & p.control_n.gt(0)]
    assert x.touch.eq(x.touch_day.notna()).all()
    assert (x.run_low >= 0).all() and (x.run_high >= x.run_low).all()
    assert (x.loc[x.touch.eq(1), "touch_day"] <= x.h[x.touch.eq(1)]).all()
    near(x.walk, erfc(x.first_z.abs()/np.sqrt(2*x.h)))
    assert x.precise.all()
    assert not p.loc[p.anchor.eq("prior_cash_close"), "hour"].notna().any()
    assert not p.market.eq("US2Y").any()
    for (market, h), a in x.groupby(["market", "h"]):
        r = t.loc[f"{market}/new/pre/{h}/touch"]
        near([r.n, r.hits, r.rate, r.matched, r.walk, r.median_day],
             [len(a), a.touch.sum(), a.touch.mean(), a.base_touch.mean(), a.walk.mean(), a.touch_day.median()])
    hour = p[p.basis.eq("hour") & p.fresh_leader & p.control_n.gt(0)]
    assert hour.hour.abs().ge(.25).all()
    near(hour.half, (np.sign(hour.hour)*hour.pre_to_close <= .5*hour.hour.abs()).astype(float))
    for h in HS:
        a = hour[(hour.market == "USDJPY") & (hour.h == h)]
        r = t.loc[f"USDJPY/half_vs_held/hour/{h}/fade"]
        assert r.n == a.half.sum() and r.ref_n == (a.half == 0).sum()
        near(r.edge, r.rate - r.matched - r.ref_rate + r.ref_matched)


def test_every_thin_arm_appears_once_per_date(t):
    thin = read("thin.csv")
    assert thin.p_arm.between(0, 1).all() and thin.p_test.between(0, 1).all()
    assert thin.n.between(3, 9).all()
    assert not thin.duplicated(["test", "era", "arm", "date"]).any()
    assert thin.interpretation.eq("thin, never proof").all()
    near(thin.gross_z - thin.cost_z, thin.net_z)
    assert (thin.loc[thin.era.eq("early"), "date"] < "2019").all()
    assert (thin.loc[thin.era.eq("late"), "date"] >= "2019").all()
    for arm, k in [("event", "n"), ("reference", "ref_n")]:
        for era, prefix in [("all", ""), ("early", "early_"), ("late", "late_")]:
            x = thin[(thin.arm == arm) & (thin.era == era)]
            counts = t.loc[t.market.isin(CLASS), prefix + k]
            actual = x.groupby("test").size()
            wanted = counts[counts.between(3, 9)]
            assert actual.to_dict() == wanted.to_dict()
            near(x.p_test, t[prefix + "p"].reindex(x.test))
    assert len(thin) == 2923


def test_drop_years_and_classes(t):
    y = read("robustness.csv.gz")
    z = read("asset_drops.csv")
    assert len(y) == len(t)*6 and y.groupby(["test", "era", "method"]).size().eq(1).all()
    assert set(y.method) == {"crises", "best_two"}
    assert y.loc[y.method == "crises", "years"].eq("2008|2020").all()
    near(y.gross_z - y.fee_z, y.net_z)
    for name in CLASSES:
        members = t[(t.market.map(CLASS) != name) & t.market.ne("ALL")]
        other = z[z.market.eq("ex_" + name)]
        assert len(other) == 8
        q = false_discovery_control(np.r_[members.p, other.p])
        near(q[:len(members)], members["q_without_" + name])
        near(q[len(members):], t.loc[t.market.eq("ALL"), "q_without_" + name])
    assert t.filter(regex="^q_without_").min().min() > .10
    assert set(z.market) == {"ex_" + c for c in CLASSES}


def test_grades_and_explanations(t):
    assert t.pass_cut.eq(t.q.le(.10)).all()
    assert not t.pass_cut.any()
    assert t.loc[ONE, "grade"] == "B"
    assert t.loc["USDJPY/new/close/5/kept", "grade"] == "D"
    checks = t[["pass_cut", "holds_both", "beats_matches"]].sum(axis=1)
    assert t.grade.eq("B").eq(checks.eq(2)).all()
    assert t.loc[t.n.lt(10) | (t.contrast & t.ref_n.lt(10)), "grade"].eq("C").all()
    cd = t[t.grade.isin(["C", "D"])]
    for k in ("looked_good", "broke_it", "still_supports"):
        assert cd[k].str.len().ge(16).all()
        assert not cd[k].str.contains(r"\bnan\b|\binf\b", case=False, regex=True).any()
    near(t.gross_z - t.fee_z, t.net_z)
    near(t.matched_gross_z - t.matched_fee_z, t.matched_net_z)


def test_independent_reconciliation(t):
    independent = data("audit/independent_summary.json")
    assert independent["block_rule"] == "timestamp"
    source = read("audit/release_and_hour_sources.csv").set_index("file")
    for f, h in independent["raw_sha256"].items():
        assert source.loc[f, "sha256"] == h
    c = read("audit/independent_comparison.csv")
    assert c.maximum_absolute_error.max() < 1.e-8
    assert c.donor_sets_differ.eq(0).all()
    base, touch = t.loc[ONE], t.loc["USDJPY/new/pre/5/touch"]
    for part, prefix in [("all", ""), ("2007_2018", "early_"), ("2019_2026", "late_")]:
        s = independent[part]
        for row, expected in [(base, {"n": "paired", "hits": "reversed", "rate": "reversal_rate",
                                      "matched": "matched_rate", "kept": "kept", "gross_z": "mean_fade_z",
                                      "net_z": "mean_fade_net_z"}),
                              (touch, {"n": "touch_paired", "hits": "touched", "rate": "touch_rate",
                                       "matched": "touch_matched", "walk": "touch_walk"})]:
            for col, key in expected.items():
                near(row[prefix + col], s[key])
    old = read("audit/c33_replication.csv").set_index("era")
    for era, n, declines in [("early", 34, 17), ("late", 21, 4)]:
        assert old.at[era, "n"] == old.at[era, "original_n"] == n
        assert old.at[era, "fell_after_close"] == old.at[era, "original_falls"] == declines
    assert old.at["late", "fell_in_hour"] == 17 and old.at["late", "both_fell"] == 1


def test_cards_calendar_and_summary(t):
    cards = data("release_cards.json")
    assert len(cards) == 12
    assert {(r["release"], r["side"]) for r in cards} == {(k, s) for k in SCHEDULE for s in ["above", "below"]}
    for c in cards:
        tag = c["release"] + "_" + c["side"]
        a = t.loc[f"USDJPY/{tag}/close/5/fade"]
        b = t.loc[f"USDJPY/{tag}/pre/5/touch"]
        assert c["scheduled_sgt"].startswith("2027-" + SCHEDULE[c["release"]])
        assert pd.Timestamp(c["scheduled_utc"]) == pd.Timestamp(c["scheduled_sgt"])
        assert c["grade"] == a.grade and c["touch_grade"] == b.grade
        near([c["cases"], c["share_kept_5"], c["touch_cases_5"], c["touch_5"]], [a.n, a.kept, b.n, b.rate])
        assert len(re.findall(r"[.!?]", c["sentence"])) == 1
    now = data("today.json")
    assert not now["today_has_print"] and len(now["calendar"]) == 6
    assert now["current"]["dec_contract_overlap"] == now["current"]["dec_contract_equal_closes"] == 18
    assert pd.Timestamp(now["as_of"]) == ASOF
    today_pce = now["not_in_window"]["sides"]
    assert len(today_pce) == 2 and all(r["release"] == "PCE" for r in today_pce)
    profile = data("codex_research.json")
    assert set(profile) == set("topic headline n base_rate caveat assets as_of grade why_rejected".split())
    assert profile["n"] == t.loc[ONE, "n"] and profile["grade"] == t.loc[ONE, "grade"]
    near(profile["base_rate"], t.loc[ONE, "matched"])
    assert profile["why_rejected"] and profile["as_of"] == ASOF.date().isoformat()


def test_joint_accounts_and_bootstrap(t):
    x = read("audit/clock_comparison.csv")
    assert (x.touched_finished_original_side + x.touched_finished_at_or_across == x.touches).all()
    assert (x.m1_disagrees == 0).all()
    for row in read("precision.csv").itertuples():
        assert row.low < row.high and row.draws == 2000
        pre = "" if row.era == "all" else row.era + "_"
        kind = "walk" if row.metric == "over_walk" else "touch"
        key = f"USDJPY/new/close/{row.h}/fade" if row.basis == "close" else f"USDJPY/new/pre/{row.h}/{kind}"
        col = {"cost_z": "fee_z", "over_walk": "edge"}.get(row.metric, row.metric)
        near(row.estimate, t.at[key, pre + col])
        assert row.dates == t.at[key, pre + "n"]


def test_secondary_shift_audit(t):
    x = read("audit/primary_null.csv")
    assert x.draw.tolist() == list(range(2001))
    for prefix in ("", "early_", "late_"):
        a = x[prefix + "excess"]
        near(a.iloc[0], t.at[ONE, prefix + "edge"])
        near((1 + (a.iloc[1:] >= a.iloc[0] - 1e-12).sum()) / len(a), t.at[ONE, prefix + "p"])
    assert (x.n == x.early_n+x.late_n).all()


def test_published_tables_and_headline(t):
    from reader_tables import tables, market_table
    report = (HERE / "verdict.md").read_text()
    lines = report.splitlines()
    assert len(lines) <= 200 and all(lines[:5]) and not lines[5]
    assert "Nothing clears" in lines[0] and "330/628" in lines[0]
    assert "127/253" in lines[1] and "475/604" in lines[4]
    for _, body in tables(t):
        assert body in report
    coverage = (HERE / "completeness.md").read_text()
    assert market_table() in coverage
    assert coverage.count("| done |") > 50 and "| partial |" in coverage
    for name in ("verdict.md", "README.md", "completeness.md", "frozen.md"):
        for url in re.findall(r"\]\(([^)]+)\)", (HERE / name).read_text()):
            if not url.startswith("https://"):
                assert (HERE / url.split("#")[0]).is_file(), url
    literature = read("prior_research.csv")
    assert len(literature) == 18
    assert literature.does_our_result_agree.notna().all()
    assert not literature.does_our_result_agree.str.contains("Pending").any()


def test_three_charts_with_links():
    from PIL import Image
    pics = list((HERE / "charts").glob("*.png"))
    assert len(pics) == 3
    for png in pics:
        assert f"(charts/{png.name})" in (HERE / "verdict.md").read_text()
        with Image.open(png) as picture:
            assert picture.width >= 1500 and picture.height >= 900
            picture.verify()


def test_receipts_and_data_boundary():
    for table in ["paper_sources", "market_receipts", "release_and_hour_sources",
                  "options_receipts", "range_sources", "cnh_daily"]:
        x = read("audit/" + table + ".csv")
        assert x.url.str.startswith("https://").all()
        if "status" in x:
            x = x[x.status == 200]
        assert x.sha256.str.fullmatch("[0-9a-f]{64}").all()
        stamp = next(key for key in ("utc", "retrieved_utc", "fetched_utc") if key in x)
        assert pd.to_datetime(x[stamp], format="mixed", utc=True).notna().all()
    for filename in HERE.rglob("*.csv*"):
        keys = set(pd.read_csv(filename, nrows=0))
        if filename.name == "precision.csv":
            # These are bootstrap bounds on a statistic, with no daily observations.
            assert {"estimate", "metric", "quarters", "draws"} <= keys and "date" not in keys
            keys -= {"low", "high"}
        if filename.name == "usdjpy_eligibility.csv":
            assert set(pd.read_csv(filename)["close"]) <= {"paired", "no control", "missing or zero start", "incomplete outcome"}
            keys -= {"close"}
        assert not keys.intersection({"open", "high", "low", "close", "adjclose", "price", "bid", "ask"}), filename
    cards = data("release_cards.json")
    sessions = {"ISM_M": 15, "ISM_S": 13, "NFP": 12, "AHE": 12, "CPI": 9, "RETAIL": 7}
    assert {c["release"]: c["us_sessions_to_fomc"] for c in cards} == sessions
    assert all(c["fed_within_ten"] == (sessions[c["release"]] <= 10) for c in cards)
