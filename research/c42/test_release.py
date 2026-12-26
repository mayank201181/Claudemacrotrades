"""Check derived tables without network access or private market files."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from inference import bh
from name_day import CLASS, NAMES, name_day

pytestmark = pytest.mark.skipif(not (HERE/"tests.csv").is_file(),reason="requires exported study")


def table(fn):
    return pd.read_csv(HERE/fn)


def test_clocks_coverage_and_rolls():
    markets = table("markets.csv").set_index("market")
    assert set(markets.index)==set(CLASS)|{"REAL10"}
    assert (markets.n_z>0).sum()>=55
    fx = markets[markets.group=="FX"]
    assert len(fx)==21 and (fx.local=="17:00").all()
    assert (fx.jan_utc=="22:00").all() and (fx.jul_utc=="21:00").all()
    assert (markets.round_trip>0).all() and (markets["floor"]>0).all()
    assert markets.loc[markets.role=="delayed target",["early_inputs","late_inputs"]].sum().sum()==0
    rolls = table("roll_days.csv")
    assert rolls[["market","date"]].duplicated().sum()==0
    assert set(rolls.market)=={m for m in CLASS if CLASS[m] in {"energy","metals"}}
    assert (rolls["date"]>rolls.prior).all()
    assert rolls.paired_as_of.isna().equals(rolls.method.eq("omitted bridge"))
    receipts = table("receipts.csv")
    assert receipts.url.is_unique and receipts.sha256.str.fullmatch("[a-f0-9]{64}").all()
    assert table("fx_dates.csv").market.nunique()==21


def test_release_cards():
    pack = json.loads((HERE/"day_types.json").read_text())
    today = json.loads((HERE/"today.json").read_text())
    days = table("days.csv").set_index("date")
    assert len(pack["days"])==60 and pack["days"][-1]==today["day"]
    assert pack["as_of"]==pack["days"][-1]["date"]=="2026-12-24"
    assert [r["date"] for r in pack["days"]]==days.tail(60).index.tolist()
    z = table("z.csv.gz").set_index("date")
    for c in pack["days"]:
        r = name_day(z.loc[c["date"]],standardized=True)
        assert r["name"]==c["name"]==days.loc[c["date"],"name"]
        assert c["runner_up"]==r["runner_up"] and c["leader"]==r["leader"]
        assert c["sentence"].count(".")==1 and c["prices"] and c["confidence"]
        for price in c["prices"]:
            assert price["market"] in CLASS and np.isfinite(price["move_bp"])
            assert price["z"]==pytest.approx(z.at[c["date"],price["market"]],abs=1.e-5)
        for h in ["5","20"]:
            a = c["following"][h]
            assert a["like"]["n"]<=c["like_days"] and a["like"]["n"]<=a["normal"]["n"]
            for x in a.values():
                if x["n"]:
                    assert x["net_z"]==pytest.approx(x["mean_z"]-x["round_trip_z"],abs=2.e-6)


def test_masks_and_multiple_testing():
    t = table("tests.csv")
    assert set(t.family)==set(range(1,7)) and t.test.is_unique
    for p in ("early","late","all"):
        assert (t[p+"_n"]<=t[p+"_raw_n"]).all()
        np.testing.assert_allclose(bh(t[p+"_p"]),t[p+"_q"],atol=1.e-7)
        np.testing.assert_allclose(t[p+"_value"]-t[p+"_match"],t[p+"_edge"],atol=1.e-7)
        assert (t[p+"_p"] >= 1/2001-1.e-10).all()
    assert (t.early_n+t.late_n==t.all_n).all()
    assert (t.early_raw_n+t.late_raw_n==t.all_raw_n).all()
    assert t.loc[t.grade.isin(["C","D"]),["what_looked_good","what_broke","what_remains"]].notna().all().all()
    a = t[t.grade=="A"]
    assert (a.early_q<=.10).all() and (a.early_edge>0).all() and (a.late_edge>0).all()
    assert (a[["early_n","late_n"]]>=10).all().all()
    assert table("shifts.csv").shape==(2000,2)
    assert (table("year_drops.csv.gz").groupby("test").size()==4).all()
    group = table("class_drops.csv.gz")
    assert set(group.omit)==set(CLASS.values()) and (group.groupby("test").size()==6).all()


def test_cases_rebuild_paired_statistics_and_thin():
    t = table("tests.csv").set_index("test")
    a = table("cases.csv.gz")
    m = a.dropna(subset=["control"])
    assert (m.control<m.date).all()
    assert (m.control_observed_by<m.date).all()
    assert (m.control_observed_by>=m.control).all()
    for prefix in ("","control_"):
        for key,out in (("gross","net"),("delayed","delayed_net"),("opened","opened_net")):
            np.testing.assert_allclose(m[prefix+key]-m[prefix+"cost"],m[prefix+out],atol=1.e-6)

    assert ((m.control<"2019") == (m.date<"2019")).all()
    assert (m.control_z*m.z>0).all()
    assert ((m.control_z-m.z).abs() <= np.maximum(.30,.10*m.z.abs())+1.e-6).all()
    assert (a.observed_by >= a.date).all() and (a.observed_by <= "2026-12-24").all()
    assert not a.duplicated(["test","date","market"]).any()
    for cut,case in (("early", m[m.date<"2019"]),("late",m[m.date>="2019"]),("all",m)):
        one = case.groupby(["test","date"])[["value","control_value"]].mean()
        n = one.groupby(level=0).size().reindex(t.index,fill_value=0)
        np.testing.assert_array_equal(n,t[cut+"_n"])
        avg = one.groupby(level=0).mean().reindex(t.index)
        np.testing.assert_allclose(avg.value-avg.control_value,t[cut+"_edge"],atol=1.e-6)
    small = table("thin.csv")
    assert small.n.between(3,9).all() and small.chance_p.between(0,1).all()
    for cut in ("early","late","all"):
        ids = t.index[t[cut+"_raw_n"].between(3,9) | t[cut+"_n"].between(3,9)]
        subset = small[small.period==cut]
        assert set(ids)==set(subset.test)
        by = subset.groupby("test")
        assert by.date.nunique().equals(by.n.first())


def test_event_counts_and_non_overlap():
    e = table("event_days.csv")
    assert e.date.is_unique
    f = table("methods.csv").query("period=='all'").set_index("method")
    for method in ("rule","cluster"):
        assert f.at[method,"event_hits"] == e[method+"_hit"].sum()
        assert f.at[method,"n"]==f.at[method,"named"]+f.at[method,"unnamed"]
    pred = table("agreement.csv").query("period=='all' and method=='rule'").set_index("family")
    assert set(NAMES).issubset(pred.index)
    trained = json.loads((HERE/"centroids.json").read_text())
    assert trained["last_training_date"]<"2019"
    assert len(trained["centers"])==18


def test_all_labels_from_exported_moves_only():
    z = table("z.csv.gz").set_index("date")
    d = table("days.csv").set_index("date")
    assert z.index.equals(d.index)
    assert set(z.columns) == set(CLASS) | {"real10_split_z"}
    active = z[list(CLASS)].notna().sum(axis=1) >= 12
    assert (active == (d.name != "warmup")).all()
    rows = [name_day(v, standardized=True) for v in z.loc[active,list(CLASS)].to_dict("records")]
    for k in ("name", "polarity", "leader", "confidence", "runner_up"):
        assert [r[k] for r in rows] == d.loc[active,k].tolist()
    today = json.loads((HERE / "today.json").read_text())
    assert set(today["coverage"]) == set(CLASS)
    for symbol, status in today["coverage"].items():
        assert status["eligible"] == pd.notna(z[symbol].iloc[-1])
        assert status["last_z"] <= status["last"] <= today["as_of"]
        age = (pd.Timestamp(today["as_of"])-pd.Timestamp(status["last_z"])).days
        assert status["z_stale_calendar_days"] == age
    for day in json.loads((HERE / "day_types.json").read_text())["days"]:
        votes = day["signed_support"]
        assert len(votes["anchors"]) == 2 and len(votes["confirmations"]) == 3
        if day["name"] != "unnamed":
            assert min(votes["anchors"].values()) >= .35 and max(votes["anchors"].values()) >= 1
            assert sum(v is not None and v >= .10 for v in votes["confirmations"].values()) >= 2


def test_pooled_random_baseline_uses_event_era():
    a = table("agreement.csv").set_index(["method","family","period"])
    sums = a.xs("early",level=2) + a.xs("late",level=2)
    for k in ("dates","hits","expected_hits","unclassified"):
        np.testing.assert_allclose(sums[k], a.xs("all",level=2)[k], atol=1.e-6)
    np.testing.assert_allclose(a.hits/a.dates,a.agreement,atol=1.e-7)
    np.testing.assert_allclose(a.expected_hits/a.dates,a.random_share,atol=1.e-7)


@pytest.mark.parametrize("period", ["early","late","all"])
def test_independent_reconciliation(period):
    b = json.loads((HERE/"blind.json").read_text())
    original, prior = b[period], b["previous_spx_evening"][period]
    a = table("methods.csv").query("method == 'rule'").set_index("period").loc[period]
    assert original["spx"] == {"active":a.n,"unnamed":a.unnamed}
    run = table("run_lengths.csv").query("day == 3 and name == 'pooled'").set_index("period").loc[period]
    assert original["day_three"]["runs"] == run.reached
    assert original["day_three"]["same_family"] == run.continued
    assert original["day_three"]["same_polarity_too"] == run.same_polarity
    t = table("tests.csv").set_index("test")
    def field(test, metric):
        return t.at[test,period+"_"+metric]
    fed = prior["fed"]
    assert fed["matched_n"] == field("2/rule/fed","n")
    for k,f in (("hits","value"), ("control_hits","match")):
        assert fed[k] == round(fed["matched_n"] * field("2/rule/fed",f))
    de = prior["risk_aversion_DE10Y_1"]
    for k,f in (("matched_n","n"), ("net","net"), ("control_net","match"), ("excess","edge"),
                ("delayed_net","delayed_net"), ("delayed_control_net","delayed_ctrl_net")):
        assert de[k] == pytest.approx(field("3/risk_aversion/DE10Y/1",f),abs=1.e-8)
    rev = prior["unnamed_reversal_5"]
    for k,f in (("matched_dates","n"), ("pairs","legs"), ("unnamed","value"), ("named","match")):
        assert rev[k] == pytest.approx(field("6/pooled/reversal/5",f),abs=1.e-8)
    split = table("splits.csv").query("rate == 'US10Y' and winner != 'missing'")
    if period != "all":
        split = split[split.date.lt("2019") == (period == "early")]
    for key,value in (("yield_only","US10Y"),("spx_only","SPX"),("both","both"),("neither","neither")):
        assert original["split_SPX_US10Y_5"][key] == (split.winner==value).sum()


def test_costs_and_omissions():
    for filename in ("tests.csv", "year_drops.csv.gz", "class_drops.csv.gz"):
        frame = table(filename)
        for period in ("early","late","all"):
            for prefix in ("", "ctrl_", "raw_", "delayed_", "delayed_ctrl_", "opened_", "opened_ctrl_"):
                col = period + "_" + prefix
                if col + "gross" not in frame:
                    continue
                g, f, n = [frame[col + k] for k in ("gross", "cost", "net")]
                assert (f[g.notna()] > 0).all()
                np.testing.assert_allclose(g-f,n,atol=1.e-6)
        if "grade" in frame:
            assert frame.loc[frame.grade.isin(["C","D"]),
                             ["what_looked_good","what_broke","what_remains"]].notna().all().all()


def test_delivery_table_uses_the_locked_rows():
    from tables import build
    assert (HERE / "by_name.md").read_text() == build(table("tests.csv"))


def test_native_clock_ledger():
    frames = table("native_clocks.csv.gz")
    ref = table("markets.csv").set_index("market")
    assert not frames.duplicated(["market","date"]).any()
    assert frames.measured_utc.le(frames.public_bound_utc).all()
    assert frames.public_bound_utc.le("2026-12-24T23:30Z").all()
    assert not set(frames.columns) & {"open","high","low","close","move","normal","level"}
    grouped = frames.groupby("market")
    totals = grouped.agg(n_strict=("date","size"), n_z=("z","count"),
                         n_ohlc=("ohlc","sum"), n_floor=("floor_used","sum"))
    pd.testing.assert_frame_equal(totals,ref.loc[totals.index,totals.columns])
    z = table("z.csv.gz").set_index("date")
    public = frames[frames.role=="same evening"].pivot(index="date",columns="market",values="z")
    np.testing.assert_allclose(public.reindex(z.index), z[public.columns], rtol=2.e-7,equal_nan=True)
    fx = frames.market.isin(ref[ref.group=="FX"].index)
    closing = pd.to_datetime(frames.loc[fx,"measured_utc"], utc=True).dt.tz_convert("America/New_York")
    assert ((closing.dt.hour==17) & (closing.dt.minute==0)).all()
    rolls = table("roll_days.csv")
    omitted = rolls[rolls.method=="omitted bridge"].merge(frames,on=["market","date"],validate="1:1")
    assert omitted.z.isna().all() and len(omitted)==(rolls.method=="omitted bridge").sum()


def test_fed_rotations_replay_without_native_code():
    # Independently check the probability used by the public headline.
    d = table("days.csv")
    cases = pd.read_csv(HERE/"cases.csv.gz", usecols=["test","date","control"])
    fed = cases[(cases.test=="2/rule/fed") & cases.control.notna()]
    t = table("tests.csv").set_index("test").loc["2/rule/fed"]
    shifts = table("shifts.csv")
    for p,era in [("early",d.date<"2019"),("late",d.date>="2019")]:
        dates = pd.Index(d.date[era])
        predicted = d.loc[era,"name"].eq("central_bank").astype(int).to_numpy()
        sample = fed[fed.date.isin(dates)]
        i,j = dates.get_indexer(sample.date),dates.get_indexer(sample.control)
        assert (i>=0).all() and (j>=0).all()
        offset = shifts[p].to_numpy()[:,None]
        null = (predicted[(i+offset)%len(dates)]-predicted[(j+offset)%len(dates)]).sum(axis=1)
        gap = (predicted[i]-predicted[j]).sum()
        p_value = (1 + (abs(null)>=abs(gap)).sum()) / (len(shifts)+1)
        assert p_value == pytest.approx(t[p+"_p"],abs=1.e-9)


def test_codex_record_and_reports():
    item = json.loads((HERE/"codex_research.json").read_text())
    assert set(item) == set("topic headline n base_rate caveat assets as_of grade why_rejected".split())
    fed = table("tests.csv").set_index("test").loc["2/rule/fed"]
    assert (item["as_of"],item["grade"],item["n"]) == ("2026-12-24",fed.grade,fed.all_n)
    assert set(item["assets"]).issubset(CLASS)
    assert item["base_rate"] == pytest.approx(fed.all_match,abs=1.e-9)
    assert 1 <= item["headline"].count(".") <= 2
    verdict = (HERE/"verdict.md").read_text().splitlines()
    assert len(verdict) <= 200 and all(verdict[:5]) and not verdict[5]
    assert len(list(HERE.glob("*.png")))==3
    assert not table("prior_research.csv").does_our_result_agree.eq("Pending").any()
