"""Validate the price-free publication independently of run.py. No network."""

import csv
import json
import re
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import false_discovery_control

P = Path(__file__).resolve().parent
PERIODS = ("through_2018", "2019_2026", "all")


def sheet(name):
    return pd.read_csv(P / f"{name}.csv")


def doc(name):
    return json.loads(
        (P / f"{name}.json").read_text(), parse_constant=lambda _: pytest.fail("Non-standard JSON number")
    )


def test_output_schema_and_sources():
    for f in P.glob("*.csv"):
        with f.open(encoding="utf-8") as fp:
            lines = csv.reader(fp)
            head = next(lines)
            assert len(head) == len(set(head)), f.name
            assert not (
                {"open", "high", "low", "close", "iv", "spot", "price", "front", "settle"}
                & set(map(str.lower, head))
            ), f.name
            assert all(len(line) == len(head) for line in lines), f.name
    sources = sheet("sources")
    assert sources.url.str.startswith("https://").all()
    assert sources.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert sources.utc.notna().all()
    assert sources.loc[sources.status.ne(200), "file"].str.startswith("vx/").all()
    assert not sources.duplicated(["book", "url"]).any()
    for p in sheet("pins").itertuples():
        assert any(sources.sha256.eq(p.sha256))
    older = sheet("prior_research")
    assert len(older) >= 10 and older.notna().all().all()
    assert not older.does_our_result_agree.str.contains("Pending").any()


def test_required_markets_and_rolls():
    inventory = sheet("markets")
    shared = inventory[inventory.shared.eq(1)]
    assert shared.market.is_unique
    assert shared.groupby("asset").size().to_dict() == {
        "FX": 21,
        "yield": 9,
        "commodity": 7,
        "equity": 18,
        "volatility": 1,
    }
    assert shared.accepted_ohlc.gt(0).all()
    assert shared.accepted_ohlc.le(shared.accepted).all()
    assert shared.accepted.le(shared.n).all()
    assert shared["floor"].gt(0).all()
    assert set(shared.query("asset=='FX'").market) == set(sheet("fx_dates").symbol)
    clocks = sheet("clocks")
    assert set(inventory.market) <= set(clocks.market)
    assert set(inventory.market) == set(sheet("costs").market)
    assert sheet("costs").rt_from_2003.gt(0).all()
    fx = clocks[clocks.market.isin(shared.loc[shared.asset.eq("FX"), "market"])]
    assert fx.loc[fx.accepted.gt(0), "clock"].eq("NY17").all()
    for season in ("jan", "jul"):
        assert clocks.sort_values(season + "_minutes")[season + "_order"].is_monotonic_increasing
    r = sheet("rolls")
    assert set(r.market) == {"BRENT", "WTI", "NATGAS", "TTF", "SILVER", "COPPER"}
    assert not r.duplicated(["market", "incoming"]).any()
    assert (pd.to_datetime(r.incoming) > pd.to_datetime(r.outgoing)).all()
    v = sheet("vol_rolls")
    assert (pd.to_datetime(v.far) > pd.to_datetime(v.near)).all()
    assert (pd.to_datetime(v.near) > pd.to_datetime(v.day)).all()


def test_eras_family_grades_and_breadth():
    a = sheet("tests").set_index("test")
    long = sheet("periods")
    assert a.index.is_unique and set(a.family) == set("T" + str(n) for n in range(1, 8))
    assert len(a) == 316
    assert set(long.test) == set(a.index)
    assert set(long.period) == set(PERIODS)
    assert not long.duplicated(["test", "period"]).any()
    assert (a.n == a.pre_n + a.post_n).all()
    assert (a.n <= a.observations).all() and (a.n >= a.matched_n).all()
    assert (a.loc[a["index"] != "ASIA", "n"] == a.loc[a["index"] != "ASIA", "observations"]).all()
    assert (a.loc[a["index"] == "ASIA", "n"] < a.loc[a["index"] == "ASIA", "observations"]).any()
    assert a.p.between(1 / 2001 - 1e-9, 1).all()
    np.testing.assert_allclose(a.q, false_discovery_control(a.p.to_numpy()), atol=2e-7)
    assert np.allclose(a.p * 2001, np.round(a.p * 2001), atol=1e-4, rtol=0)
    assert (a.valid <= 2000).all()
    assert len(sheet("placebo_offsets")) == 2000
    first = (a.n >= 10) & (a.q <= 0.10) & (a.sign * a.effect > 0)
    holds = (a.pre_n >= 10) & (a.post_n >= 10) & (a.sign * a.pre_effect > 0) & (a.sign * a.post_effect > 0)
    match = (a.matched_n >= 10) & (a.sign * a.matched_effect > 0)
    checks = first.astype(int) + holds.astype(int) + match.astype(int)
    reverse = (a.post_n >= 10) & (a.sign * a.post_effect < 0)
    grade = np.select([reverse, checks == 3, checks == 2], ["D", "A", "B"], default="C")
    assert (a.grade == grade).all()
    cd = a[a.grade.isin(["C", "D"])]
    assert cd[["looked_good", "broke", "still_for"]].notna().all().all()
    assert cd.broke.str.contains(r"\d|Zero").all()
    omit = sheet("class_drops")
    assert (omit.groupby("test").omit.nunique() == 5).all()
    assert omit.loc[omit.omit.isin(["equity", "volatility"]), "defined"].eq(0).all()
    assert a.rt.notna().all() and long.rt.notna().all()


def test_no_future_event_or_return_leak():
    ev = sheet("calendar").dropna(subset=["signal"])
    gap = (pd.to_datetime(ev.event_date) - pd.to_datetime(ev.signal)).dt.days
    assert gap.between(1, 7).all() and (ev.signal > ev.known).all()
    w = ev.dropna(subset=["retired"])
    assert (w.signal < w.retired).all()
    assert not ev.duplicated(["index", "state", "event_date"]).any()
    rel = sheet("relative_paths")
    ages = (pd.to_datetime(rel.date) - pd.to_datetime(rel.us_date)).dt.days
    assert ages.between(1, 5).all()
    ny = sheet("currency_dates")
    assert (ny.known_fx < ny.date).all() and (ny.start >= ny.date).all()
    for name, outcome in [
        ("state_dates", "end21"),
        ("thin", "end"),
        ("relative_paths", "end"),
        ("currency_dates", "end5"),
    ]:
        v = sheet(name)
        assert (v[outcome] > v.date).all(), name
        assert (v[outcome] <= "2026-12-25").all(), name
        assert ((v.date >= "2019-01-01") | (v[outcome] < "2019-01-01")).all(), name
    assert sheet("big_days").z.abs().ge(2 - 1e-7).all()


def test_thin_is_exhaustive_and_primary_counts_match():
    thin = sheet("thin")
    assert thin.n.between(3, 9).all()
    assert thin[["date", "z", "outcome", "p"]].notna().all().all()
    assert not thin.duplicated(["test", "period", "date"]).any()
    assert thin.inference.str.contains("description only").all()
    assert thin.groupby(["test", "period"]).size().equals(thin.groupby(["test", "period"]).n.first())
    primary = thin.loc[~thin.test.str.startswith("aux.")]
    all_tests = sheet("periods")
    expected = all_tests.loc[(all_tests["index"] != "ASIA") & all_tests.n.between(3, 9)]
    assert set(zip(primary.test, primary.period)) == set(zip(expected.test, expected.period))
    assert primary.merge(expected[["test", "period", "p"]], on=["test", "period", "p"], how="inner").shape[
        0
    ] == len(primary)


def test_accounting_and_publication_dates():
    premium = sheet("premium")
    years = sheet("by_year")
    dates = sheet("state_dates")
    assert not dates.duplicated(["index", "date"]).any()
    p = premium.loc[premium["sample"].eq("own") & premium.period.eq("all")].set_index("index")
    assert p.n.sort_index().equals(years.groupby("index").n.sum())
    assert p.n.sort_index().equals(dates.groupby("index").size())
    assert (p.worst_month_n >= 10).all()
    assert dates.loc[dates["index"] == "iVX", "date"].max() == "2018-02-14"
    assert not dates.duplicated(["index", "date"]).any()
    omitted = sheet("index_exclusions")
    assert not len(omitted.merge(dates, on=["index", "date"]))
    for key, g in dates.groupby("index"):
        assert g.premium.median() == pytest.approx(p.loc[key, "median_gap"], abs=1e-6)
    path = sheet("relative_paths")
    for h in ("5", "10", "21"):
        np.testing.assert_allclose(
            path["local" + h] + path["us" + h], path["closure" + h], atol=1e-5, equal_nan=True
        )
    trace = path[path.gradeable.eq(1)]
    assert (trace.full_time.dropna() >= trace.half_time.loc[trace.full_time.notna()]).all()
    assert (trace.half_adverse <= trace.full_adverse + 1e-7).all()
    over = sheet("overnight").dropna(subset=["n_windows"])
    np.testing.assert_allclose(over.cover_day - over.cover_day_plus_gap, over.gap_tips_over, atol=1e-7)


def test_state_json_links_to_exact_matured_cell():
    v = doc("vol_state")
    today = doc("today")["indices"]
    assert set(v) == set(today) == set(sheet("indices")["index"])
    t = sheet("tests").set_index("test")
    for key, rec in v.items():
        market = today[key]
        assert rec["last_date"] == market["last_iv_date"]
        state = rec["state"]
        assert state == market["state"]
        if rec["last_date"] < market["reference_close"]:
            assert not state and market["status"].startswith("stale by")
        if state:
            assert state["sentence"].endswith(".") and ". " not in state["sentence"]
            assert all(0 <= state[f"percentile_{k}y"] <= 100 for k in (1, 3, 10))
            r = t.loc[market["test"]]
            assert state["n"] == r.n and state["grade"] == r.grade
            assert state["median_iv_less_next_rv21"] == pytest.approx(r["median"], abs=1e-6)
            assert state["normal_median"] == pytest.approx(r.normal_median, abs=1e-6)


def test_five_independent_recomputations():
    blind = sheet("verification")
    assert len(blind) == 5 and blind.metric.is_unique
    rel = sheet("relative")
    jp = rel[(rel.period == "all") & (rel["index"] == "NKVI") & (rel["tail"] == "wide")].iloc[0]
    hk = rel[(rel.period == "all") & (rel["index"] == "VHSI") & (rel["tail"] == "cheap")].iloc[0]
    val = sheet("premium")
    kr = val[(val.period == "2019_2026") & (val["index"] == "VKOSPI") & (val["sample"] == "own")].iloc[0]
    spot = sheet("spot_vol")
    up = spot[
        (spot.period == "all") & (spot["index"] == "KOSPI") & (spot.state == "co_up") & (spot.h == 21)
    ].iloc[0]
    gap = sheet("overnight")
    flip = gap[(gap.period == "all") & (gap["index"] == "VKOSPI") & (gap["sample"] == "paired")].iloc[0]
    np.testing.assert_allclose(
        blind.value,
        [jp.mean_closure, hk.mean_closure, kr.median_gap, up.share_up, flip.gap_tips_over],
        rtol=0,
        atol=5e-8,
    )
    assert list(blind["count"]) == [jp.n, hk.n, kr.n, up.up, flip.n_windows]
    assert list(blind.numerator.dropna()) == [up.signals, round(flip.n_windows * flip.gap_tips_over)]
    np.testing.assert_allclose(blind.local_contribution.dropna(), [jp.local_mean, hk.local_mean], atol=1e-7)
    np.testing.assert_allclose(blind.us_contribution.dropna(), [jp.us_mean, hk.us_mean], atol=1e-7)


def test_editorial_contract():
    from PIL import Image

    v = (P / "verdict.md").read_text()
    lines = v.splitlines()
    assert len(lines) <= 200 and all(row.strip() for row in lines[:5])
    assert len(list(P.glob("*.png"))) == 3
    for chart in P.glob("*.png"):
        with Image.open(chart) as im:
            assert im.width >= 1400 and im.height >= 800
            im.verify()
    for mk in P.glob("*.md"):
        for url in re.findall(r"\]\(([^)]+)\)", mk.read_text()):
            if not url.startswith(("http:", "https:", "#")):
                assert (P / url.split("#")[0]).is_file(), url
    entry = doc("codex_research")
    assert set(entry) == set("topic headline n base_rate caveat assets as_of grade why_rejected".split())
    assert len(re.split(r"[.!?] +", entry["headline"])) <= 2 and entry["headline"].endswith(".")
    assert 0 <= entry["base_rate"] <= 1
    assert set(entry["grade"]) <= set("ABCD")
    assert (P / "completeness.md").is_file()
    path = P.parents[1] / "astra_tasks/C43_asian_index_vol_2026-12-27.md"
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "ebe4b020dbceadc9435781b562d322330c05241ac0fffd62b88205182c5e1df3"
    )


def test_verdict_tables_trace_to_saved_outputs():
    """Catch signs, denominators and rounding errors without any live price input."""
    tables = []
    before = False
    for line in (P / "verdict.md").read_text().splitlines():
        if line.startswith("|"):
            if not before:
                tables.append([])
            tables[-1].append([s.strip() for s in line.strip("|").split("|")])
            before = True
        else:
            before = False
    assert [len(tb) - 2 for tb in tables] == [8, 4, 11, 5, 11, 3]
    for tb in tables:
        assert all(len(line) == len(tb[0]) for line in tb)

    def verify(row, wanted):
        vals = re.findall(r"(?<![A-Za-z])[-+−]?(?:[0-9][0-9,]*)?\.[0-9]+|[-+−]?[0-9][0-9,]*", " ".join(row))
        assert len(vals) == len(wanted), row
        for token, target in zip(vals, wanted):
            value = float(token.replace("−", "-").replace(",", ""))
            places = len(token.split(".")[1]) if "." in token else 0
            assert abs(value - target) <= 0.5002 * 10 ** (-places), (row, token, target)

    tests = sheet("tests").set_index("test")
    rel = sheet("relative").query('period=="all"').set_index(["index", "tail"])
    paths = sheet("relative_paths").groupby(["index", "tail"]).closure5.mean()
    entries = [
        ("NKVI", "wide"),
        ("VHSI", "cheap"),
        ("VKOSPI", "wide"),
        ("INDIAVIX", "wide"),
        ("VHSI", "wide"),
        ("NKVI", "cheap"),
        ("VKOSPI", "cheap"),
        ("INDIAVIX", "cheap"),
    ]
    for row, (key, side) in zip(tables[0][2:], entries):
        d = tests.loc[f"T4.{side}.{key}"]
        v = rel.loc[(key, side)]
        assert row[-1].startswith(d.grade)
        verify(
            row[1:],
            [
                paths.loc[key, side],
                v.mean_closure,
                d.sign * d.pre_effect,
                d.sign * d.post_effect,
                d.sign * d.matched_effect,
                v.full_touch_n,
                v.paths,
                v.full_hit_median_days,
                v.full_adverse_p90,
                d.q,
            ],
        )

    states = "fall melt quiet21 top bottom co_up election us_vote budget lunar policy".split()
    for row, state in zip(tables[2][2:], states):
        v = tests.loc["T2." + state + ".ASIA"]
        assert row[-1] == v.grade
        verify(
            row[1:-1], [v.n, v["median"], v.normal_median, v.pre_effect, v.post_effect, v.matched_effect]
        )
    costs = sheet("costs").set_index("market")
    up = sheet("spot_vol").query('period=="all" and h==21').set_index(["index", "state"])
    for row, key in zip(tables[3][2:], ["KOSPI", "VKOSPI", "VIXTWN", "NKVI", "VIX"]):
        event = up.loc[key, "co_up"], up.loc[key, "all_up"]
        d, b = event
        verify(
            row[1:],
            [
                d.signals,
                d.up,
                100 * d.share_all,
                d.median_ret_pct,
                b.median_ret_pct,
                d.median_div,
                b.median_div,
                costs.loc[d.cash, "rt_from_2003"],
                d.median_ret_less_rt,
            ],
        )
    gap = sheet("overnight").query('period=="all" and sample=="paired"').set_index("index")
    for row, key in zip(tables[4][2:], doc("vol_state")):
        d = gap.loc[key]
        verify(
            row[1:], [100 * d.gap_share, 100 * d.cover_day, 100 * d.cover_day_plus_gap, 100 * d.cover_cc]
        )
    for row, key in zip(tables[5][2:], ["NKVI", "VKOSPI", "VIXTWN"]):
        for j, direction in enumerate(["fx_leads", "iv_leads"]):
            d = tests.loc[f"T6.{direction}.{key}"]
            verify([row[j + 1]], [d.effect, d.n])
            assert f"({d.grade})" in row[j + 1]
    card = doc("codex_research")
    j = tests.loc["T4.wide.NKVI"]
    assert (card["base_rate"], card["n"], card["grade"]) == (j.normal_positive, j.n, j.grade)
    assert card["as_of"] == doc("today")["as_of"]
