"""Verify saved tables without importing the signal, data or inference code."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import false_discovery_control

BASE = Path(os.environ.get("C32_OUTPUT", Path(__file__).resolve().parent))
DATES = ["date", "obs", "entry", "exit"]
SPLIT = pd.Timestamp("2019-01-01")


def same(x, y):
    np.testing.assert_allclose(x, y, rtol=2e-7, atol=1e-6, equal_nan=True)


@pytest.fixture(scope="module")
def data():
    rows = pd.read_csv(BASE / "tests.csv").set_index("test")
    tape = pd.read_csv(BASE / "dates.csv.gz", parse_dates=DATES)
    return rows, tape


def test_outputs_dates_and_nonoverlap(data):
    rows, tape = data
    assert rows.index.is_unique and tape.test.isin(rows.index).all()
    assert not tape.duplicated(["test", "date"]).any()
    assert (tape.obs <= tape.date).all()
    assert (tape.exit < SPLIT).eq(tape.date < SPLIT).all()
    assert tape.exit.le("2026-12-25").all()
    h = tape.test.map(rows.horizon)
    assert (tape.entry[h>0] > tape.date[h>0]).all()
    assert (tape.exit[h>0] > tape.entry[h>0]).all()
    assert (tape.exit[h==0] == tape.date[h==0]).all()
    assert (((tape.exit - tape.entry).dt.days <= 2*h + 10) | (tape.legs > 1)).all()
    assert np.isfinite(tape[["z", "rank", "y", "net", "cost"]]).all().all()
    same(tape.net, tape.test.map(rows.sign) * tape.y - tape.cost)
    assert tape.cost.ge(0).all()
    assert (tape.cost.gt(0) == tape.test.map(rows.metric).eq("move")).all()
    assert (tape.legs[tape.test.map(rows.scope) == "single"] == 1).all()
    for key, seq in tape.groupby("test", sort=False):
        date_text = "|".join(seq.date.dt.strftime("%Y-%m-%d"))
        assert sha256(date_text.encode()).hexdigest() == rows.loc[key, "case_sha256"]


def test_outputs_summary(data):
    rows, tape = data
    assert rows.pre_n.add(rows.post_n).eq(rows.n).all()
    assert rows.n.le(rows.normal_n).all()
    for label, subset in [("", tape), ("pre_", tape[tape.date < SPLIT]), ("post_", tape[tape.date >= SPLIT])]:
        r = subset.assign(paired=subset.net-subset.test.map(rows.sign)*subset.control).groupby("test")
        counts = r.size().reindex(rows.index, fill_value=0)
        assert np.array_equal(counts, rows[label + "n"])
        same(r.y.median().reindex(rows.index), rows[label+"median"])
        same(r.net.median().reindex(rows.index), rows[label+"net"])
        same(r.paired.median().reindex(rows.index), rows[label+"matched_edge"])
        same(rows[label+"net"] - rows.sign * rows[label+"normal"], rows[label+"edge"])
        assert np.array_equal(r.paired.count().reindex(rows.index, fill_value=0), rows[label+"matched_n"])
    assert rows.grade.isin(list("ABCD")).all()
    assert rows.loc[rows.grade.isin(["C","D"]), "why"].notna().all()
    assert rows.loc[rows.n < 10, "grade"].eq("C").all()


def test_outputs_luck_and_grades(data):
    rows, tape = data
    placebo = pd.read_csv(BASE / "placebo.csv")
    assert len(placebo) == placebo.shift_weekdays.nunique() == 2000
    assert (placebo.shift_weekdays > 0).all() and rows.draws.eq(2000).all()
    assert placebo.as_or_more_extreme.sum() == rows.exceed.sum()
    same((rows.exceed + 1) / 2001, rows.p)
    same(false_discovery_control((rows.exceed+1) / 2001), rows.q)
    r = tape.groupby("test")
    same((r["rank"].sum()/np.sqrt(r.size())).reindex(rows.index), rows.statistic)
    checks = [(rows.q <= .10) & (rows.edge > 0), (rows.pre_n >= 10) & (rows.post_n >= 10)
              & (rows.pre_edge > 0) & (rows.post_edge > 0),
              (rows.matched_n >= 10) & (rows.matched_n*5 >= rows.n*4) & (rows.matched_edge > 0)]
    for name, check in zip(["pass_cut","holds","beats_match"], checks):
        assert (rows[name] == check).all()
    rev = (rows.post_n >= 10) & (rows.post_gross_edge < 0) & (
        (rows.pre_gross_edge > 0) | (rows.gross_edge < 0))
    points = sum(np.asarray(i, int) for i in checks)
    assert np.array_equal(np.select([rows.n < 10, rev, points == 3, points == 2],
                                    ["C", "D", "A", "B"], default="C"), rows.grade)
    cut = pd.read_csv(BASE / "class_cut.csv")
    assert set(cut.omit) == {"none", "equity", "metals", "volatility", "energy", "rates", "credit", "FX"}
    for v in cut.itertuples():
        x = rows[~rows["classes"].str.contains(v.omit)]
        q = false_discovery_control((x.exceed+1)/2001)
        assert len(x) == v.tests and (q<=.1).sum() == v.below_cut
        same(q.min(), v.min_q)

def test_outputs_thin_and_breakdowns(data):
    rows, tape = data
    t = pd.read_csv(BASE/"thin.csv")
    single = rows[rows.scope=="single"]
    assert t.chance_binomial.between(0,1).all()
    assert not t.duplicated(["test","sample","date"]).any()
    for tag, n in [("all","n"), ("through_2018","pre_n"), ("2019_2026","post_n")]:
        s = t[t["sample"] == tag]
        groups = s.groupby("test").size()
        target = single.loc[single[n].between(3,9), n]
        assert set(groups.index) == set(target.index)
        assert groups.eq(target.loc[groups.index]).all()
    x = pd.read_csv(BASE/"contributions.csv")
    legs = x[x.period == "all"].groupby("test").net_mean.sum()
    selected = tape[tape.test.isin(legs.index)].groupby("test")
    same(legs, selected.net.mean().reindex(legs.index))


def test_outputs_watch(data):
    rows, tape = data
    today = json.loads((BASE / "today.json").read_text())
    watch = json.loads((BASE / "watch_candidates.json").read_text())
    assert len(watch) == today["current"]
    current = {a["signal"] for a in today["signals"] if a["fresh"] and a["active"]}
    assert {a["signal"] for a in watch} == current
    assert not (current & set(today["stale_active"]))
    for a in watch:
        assert a["sentence"].endswith(".") and a["grade"] == a["d20"]["grade"]
        for h in [5,20]:
            key = ".".join([a["signal"],a["target"],str(h)])
            r = rows.loc[key]
            obj = a[f"d{h}"]
            assert obj["n"] == r.n and obj["grade"] == r.grade
            if r.n:
                same([r["median"], r.normal, r.cost], [obj["median"], obj["normal"], obj["cost"]])
            assert obj["dates"] == tape.loc[tape.test==key,"date"].dt.strftime("%Y-%m-%d").tolist()


def test_outputs_markets_receipts():
    x = pd.read_csv(BASE/"markets.csv")
    assert x.market.is_unique and x.requested.sum() == 56
    assert (x.ohlc > 0).sum() >= 55
    assert (x.ohlc <= x.n).all() and x.floor.gt(0).all() and x.round_trip.gt(0).all()
    assert x.current_z[x.stale_days > 0].isna().all()
    z = pd.read_csv(BASE/"market_z.csv.gz")
    assert set(z.columns) == {"date","known","market","z","big"}
    assert (z.known >= z.date).all() and z.known.max() <= "2026-12-25"
    assert not z.duplicated(["date","market"]).any()
    assert (z.loc[z.big, "z"].abs() >= 2-1e-7).all()
    for name in ["auction","fx","energy","market"]:
        r = pd.read_csv(BASE / (name + "_receipts.csv"))
        assert r.sha256.str.fullmatch("[a-f0-9]{64}").all()
        assert r.url.str.startswith("https://").all()
        when = "utc" if "utc" in r else "fetched_utc"
        assert pd.to_datetime(r[when], utc=True, format="mixed").notna().all()

def test_country_headline_is_date_balanced(data):
    """Rebuild all 471 dates from the individual rows, without the pooling code."""
    rows, tape = data
    markets = {"US":"SPX", "DE":"DAX", "UK":"FTSE", "JP":"NKY", "AU":"ASX200"}
    chosen = [f"curve.{cc}_2s10s.20d_bear_flattening.{index}.20" for cc,index in markets.items()]
    results = rows.loc[chosen]
    assert results[["pre_edge","post_edge","matched_edge"]].gt(0).all().all()
    assert results["sign"].eq(-1).all()
    group = "curve.all_2s10s.20d_bear_flattening.equity.20"
    cells = tape.loc[tape.test.isin(chosen)]
    actual = tape[tape.test.eq(group)].set_index("date").sort_index()
    day = cells.groupby("date")
    assert len(cells) == 496 and len(actual) == 471 and len(actual) == day.ngroups
    assert actual.index.equals(day.size().index)
    assert actual.legs.value_counts().to_dict() == {1:446, 2:25}
    same(actual.y, -day.y.mean())
    same(actual.cost, day.cost.mean())
    same(actual.net, day.net.mean())
    same(actual["rank"], day["rank"].mean())
    same(actual.control, -day.control.mean().where(day.control.count().eq(day.size())))
    row = rows.loc[group]
    assert int((actual.net>0).sum()) == 223
    assert np.isclose(day.y.mean().median(), -row["median"])
    assert round(-row["median"],2) == .21 and round(-row.normal,2) == 1.01


def test_summary_artifacts_and_scope(data):
    import re
    from PIL import Image
    rows, tape = data
    root = Path(__file__).resolve().parent
    record = json.loads((root/"codex_research.json").read_text())
    assert set(record) == {"topic", "headline", "n", "base_rate", "caveat", "assets",
                           "as_of", "grade", "why_rejected"}
    x=rows.loc["curve.all_2s10s.20d_bear_flattening.equity.20"]
    assert (record["grade"],record["n"]) == (x.grade, x.n)
    same(record["base_rate"], x.base_rate)
    assert round(x.q,3) == .927
    assert (rows.q > .10).all() and rows.grade.value_counts().to_dict() == {
        "B":416, "C":2510, "D":1508}
    assert len(rows) == 4434 and rows.n.eq(0).sum() == 177
    assert len(tape) == 489851 and tape.date.nunique() == 6822
    assert len((root / "verdict.md").read_text().splitlines()) <= 200
    assert len(list(root.glob("*.png"))) == 3
    for chart in root.glob("*.png"):
        with Image.open(chart) as img:
            assert img.width >= 1500 and img.height >= 900
            img.verify()
    for note in root.glob("*.md"):
        for url in re.findall(r'\]\(([^)]+)\)', note.read_text()):
            if not url.startswith(("https://", "#")):
                assert (root / url.split("#")[0]).exists(), (note.name,url)
    prior = pd.read_csv(root / "prior_research.csv")
    assert len(prior) == 14 and prior.does_our_result_agree.notna().all()
    assert not prior.does_our_result_agree.str.contains("Pending").any()
    m=pd.read_csv(BASE / "markets.csv")
    checklist=(root/"completeness.md").read_text()
    for name in [*m.loc[m.requested, "market"], *rows.loc[rows.scope.eq("single"), "market"].unique()]:
        assert f"| {name} |" in checklist
    assert m.loc[m.requested & (m.ohlc + m.supplemental_ohlc > 0)].shape[0] == 54
    assert (m.loc[m.market.isin("CAC EXV1 HO IBEX MIB RB SOX SPXEW".split())].ohlc > 0).sum() == 8


def test_reconciliation_audit():
    root=Path(__file__).resolve().parent
    audit=pd.read_csv(root / "independent_audit.csv")
    confirmed=audit[audit.reading == "clarified"]
    assert confirmed.test.nunique() == 5 and len(confirmed) == 15
    assert confirmed[confirmed.period=="full"].study_n.sum() == 439
    assert (confirmed.study_date_hash == confirmed.independent_date_hash).all()
    assert confirmed.different_windows.eq(0).all()
    assert confirmed.max_abs_difference_on_common_dates.max() < 1.e-7
    assert (confirmed.study_n == confirmed.independent_n).all()
    same(confirmed.study_median, confirmed.independent_median)
    same(confirmed.study_normal, confirmed.independent_normal)
    log = json.loads((root/"precision_audit.json").read_text())
    assert log["unchanged_date_sets"] == log["tests"] and len(log["grade_changes"]) == 5
    for item in log["grade_changes"]:
        assert (item["before"],item["after"]) == ("D","C")
        assert abs(item["old_late_gross_edge"]) < 1e-12 and item["new_late_gross_edge"] == 0


def test_calendar_stresses_and_single_rules(data):
    rows, tape = data
    d = tape.loc[tape.legs.eq(1) & tape.test.map(rows.scope).eq("single")].copy()
    d["year"] = d.date.dt.year
    with_crisis = d[~d.year.isin([2008,2020])].groupby("test").size()
    chosen = rows[rows.scope=="single"]
    assert np.array_equal(chosen.drop_crises_n, with_crisis.reindex(chosen.index, fill_value=0))
    years = d.groupby(["test","year"]).net.sum().reset_index()
    years = years.sort_values(["test","net","year"], ascending=[True,False,True])
    select = years.groupby("test").head(2).set_index("test")
    best = select.year.astype(str).groupby(level=0).agg("|".join)
    disagree = chosen.index[~chosen.best_years.fillna("").eq(best.reindex(chosen.index,fill_value=""))]
    # The ledger is written to nine significant digits, so a tied year can
    # change order at the rounding boundary. Only a numerical tie qualifies.
    for name in disagree:
        high = years.loc[years.test.eq(name)].set_index("year").net
        recorded = list(map(int, chosen.loc[name,"best_years"].split("|")))
        same(high.nlargest(len(recorded)).values, high.loc[recorded].values)
    a = pd.read_csv(BASE / "class_stress.csv")
    assert a.groupby(["family","horizon","era"]).omit.nunique().eq(8).all()
