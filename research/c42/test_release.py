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
