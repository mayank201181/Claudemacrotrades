"""Post-run reconciliations only. Neither these checks nor the blind script feeds the study."""
from __future__ import annotations

import argparse
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd

from . import blind
from ..conversion import obtain
from ..observations import KR
from ..verify_inputs import HERE, STATE, WORK
from ..validate import output, load
from asiaflows import build

AUDIT = Path(__file__).parent


def compare(work, save):
    """The independent program was delivered first. Compare the printed estimates and exact pair set."""
    checked = load(AUDIT/"blind.json")
    files = {k:work/v for k,v in blind.RAW.items()}
    for k,path in files.items():
        assert checked["sha256"][k] == hashlib.sha256(path.read_bytes()).hexdigest()
    k = checked["kospi_sell_decile_5d_then_5d"]
    beta = checked["h10_krw_on_kospi_foreign"]
    t = pd.read_csv(HERE/"tests.csv", low_memory=False).set_index("test_id").loc["T00641"]
    assert (t.line,t.window,t.screen,t.side,t.h,t.market)==(KR,5,"p10","sell",5,"KOSPI")
    c = pd.read_csv(HERE/"currency.csv", dtype={"period":str})
    c = c.loc[(c.line==KR)&(c.clock=="Fed H10")].set_index("period")
    results = []
    def check(label,actual,external):
        assert float(actual) == float(format(external,".9g")), (label,actual,external)
        results.append(dict(measure=label,exported=actual,independent=external,
                            exported_minus_independent=actual-external,same_at_export_precision=True))
    check("paired_dates",t.n,k["all"]["n"])
    check("kospi_after_pct",t["mean"],k["all"]["event_pct"])
    check("kospi_control_pct",t.normal,k["all"]["control_pct"])
    check("h10_krw_pct_per_bn_early",c.loc["through2018","beta"],beta["through_2018"]["pct_per_usd_bn"])
    check("h10_krw_pct_per_bn_late",c.loc["2019on","beta"],beta["2019_to_2026"]["pct_per_usd_bn"])
    check("distinct_controls",t.controls,k["all"]["distinct_controls"])
    check("gap_pct",t.excess,k["all"]["gap_pct"])
    check("up_fraction",t.up,k["all"]["event_share_up"])
    check("control_up_fraction",t.normal_up,k["all"]["control_share_up"])
    check("placebo_probability",t.p,k["placebo"]["p"])
    for period,prefix in [("through_2018","pre"),("2019_to_2026","late")]:
        check(prefix+"_gap_pct",t[prefix+"_excess"],k[period]["gap_pct"])
        check(prefix+"_n",t[prefix+"_n"],k[period]["n"])
    output(pd.DataFrame(results),AUDIT/"comparison.csv",save)
    # Compare every matched date against the exported history, without using any return to rematch.
    flow = blind.korean_sessions(files)
    index = blind.Index({stamp.date():x for stamp,x in blind.yahoo(files["kospi"],"Asia/Seoul","close")
                         if stamp.date() <= blind.LAST})
    pairs = blind.match(flow,index)
    fields = "line window date known match usable_rank ref_z matched_z eq_entry eq_exit_5 eq_5 eq_cost".split()
    h = pd.read_csv(HERE/"history.csv.gz",usecols=fields)
    h = h.loc[(h.line==KR)&(h.window==5)].set_index("date")
    x = h.loc[(h.usable_rank<=10)&h.match.notna()&h.eq_5.notna()].copy()
    x = x.loc[(x.known<"2019")== (x.eq_exit_5<"2019")]
    x["ordinary_return"] = x.match.map(h.eq_5)
    x["ordinary_exit"] = x.match.map(h.eq_exit_5)
    x = x.loc[x.ordinary_return.notna()&(x.ordinary_exit<x.known)]
    assert x.match.to_dict()=={str(d):str(v) for d,v in pairs.items()}
    assert len(x)==t.n
    output(x.reset_index(),AUDIT/"matched_dates.csv",save)
    print(f"{len(results)} printed comparisons reproduced. {len(x)} exact date pairs.")


def buckets(work,save):
    """Compare the state residual with the KRX-only four-way breakdown at the same dates.

    No P&L, estimates of corporate trades on Nextrade, or new conditional filters.
    """
    source = work/blind.RAW["exchange"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==load(AUDIT/"blind.json")["sha256"]["exchange"]
    df = pd.read_parquet(source)
    state = load(work/STATE)
    fx = obtain(state,work)["KRW"]
    tail = pd.read_csv(HERE/"other_side.csv")
    rows = []
    for src in ("kospi","kosdaq"):
        line = "kr_foreign_"+src
        krx = df[df.market==src.upper()].pivot(index="date",columns="investor",values="net_value")
        krx.index = krx.index.strftime("%Y-%m-%d")
        krx = krx.rename(columns={"개인":"krx_retail","외국인합계":"krx_foreign",
                                  "기관합계":"krx_institution","기타법인":"krx_other_corporations"})/1e8
        raw = pd.DataFrame(state["raw"][src]).T.sort_index()
        data = raw[["foreign","personal","institutional","foreign_nxt"]].join(krx)
        assert data.index.is_unique and data.notna().all(axis=None)
        assert data.filter(regex="^krx_").sum(axis=1).abs().max() < 1e-5
        scale = pd.Series({d:100/build.fx_at(fx,d) for d in data.index})
        money = data.mul(scale,axis=0).round(2)
        money["residual"] = -(money.foreign+money.personal+money.institutional)
        post = raw.index >= "2025-03-04"
        gap = (data.foreign - data.foreign_nxt - data.krx_foreign)
        print(src, "state excluding NXT vs KRX after launch",sum(post),"dates,",
              (gap[post].abs()>.010001).sum(),"differ by over KRW 1mn")
        for w in (1,5,20,60):
            m = money.rolling(w,min_periods=w).sum().round(2)
            use = tail[(tail.line==line)&(tail.window==w)].set_index("date")
            use = use.loc[use.index.isin(m.index[w-1:])]  # require a whole state window
            np.testing.assert_allclose(use.usd_mn,m.loc[use.index,"foreign"],atol=.02)
            np.testing.assert_allclose(use.other,m.loc[use.index,"residual"],atol=.02)
            # Include all state-period tail endpoints and the latest observation.
            x = m.loc[use.index.union([m.index[-1]])].copy()
            x["date"],x["board"],x["window"] = x.index,src.upper(),w
            x["component_discrepancy"] = x.foreign-x.foreign_nxt-x.krx_foreign
            rows.append(x)
    a = pd.concat(rows)
    order = "board date window foreign personal institutional residual foreign_nxt krx_foreign krx_retail krx_institution krx_other_corporations component_discrepancy".split()
    output(a[order].round(2),AUDIT/"korean_accounts.csv",save)


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path,default=WORK)
    cli.add_argument("--publish",action="store_true")
    p=cli.parse_args()
    compare(p.work,p.publish)
    buckets(p.work,p.publish)
