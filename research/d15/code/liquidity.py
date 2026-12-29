"""Dated liquidity reports after the frozen credit roster. No inferred injection on silent days."""
from __future__ import annotations
import json
import re
import pandas as pd
from common import D, END
from wire_archive import headlines

W = D / ".cache/t08"
SEARCH = r"(?i)(china|pboc).*(injects|rolls over).*(reverse repo|MLF|medium.term|short.term liquidity|via OMO)"
# Include concrete reports of executed operations only. The archive is thin and
# gross rollovers say nothing about the net change in reserves.
EXCLUDE = r"(?i)\b(?:in (?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sep|Oct|Nov|Dec)|for (?:the )?week)|\bnet\b"
TAIL = [
    (22, 247, -149, "798db16eb572770379fa", "633d1e2351577987b4f7"),
    (23, 117, -130, "bfe547e974d3bf67ec76", "bfe547e974d3bf67ec76"),
    (24, 58.5, -58.5, "eca14d63de9a83367d6e", "eca14d63de9a83367d6e"),
    (25, 18, -40.5, "9ef38a6ae6776361d41b", "9ef38a6ae6776361d41b"),
    (28, 56, 38, "8de29abcee1b6b2a269c", "279a7f45238d72e3ddbd")]


def operations():
    early = headlines(SEARCH, "2015-01-01", "2021-07-31")
    early = early[~early.headline.str.contains(EXCLUDE)].sort_values(["publication_day","article_id"])
    rec = []
    for r in early.itertuples():
        if r.provider != "reuters":
            continue
        day = pd.Timestamp(r.publication_day)
        if day.weekday() >= 5:
            continue
        amt = re.search(r"([0-9.]+) (bln|billion) yuan",r.headline,re.I)
        facility = ("repo" if "repo" in r.headline.lower() else
                    "short" if "short-term liquidity" in r.headline.lower() else
                    "mixed" if "psl" in r.headline.lower() or "short- and" in r.headline.lower() else "MLF")
        rec.append(dict(reported=day, gross_bn=float(amt[1]) if amt else None, facility=facility,
                        ref=r.article_id, source="wire_source.csv / Reuters",precision="publication day"))
    log = pd.DataFrame(rec).sort_values(["reported","gross_bn","ref"])
    log = log.drop_duplicates(["reported","facility"])
    # Cash calendar in the T08 source register. Include every positive O/N and 7d tender
    # in the observation period beginning with the earliest 2026 credit report.
    cash = pd.read_csv(W/"cash",parse_dates=["date"])
    late = []
    for r in cash[cash.date.between("2026-11-04","2026-12-21")].itertuples():
        for typ, val in [("7d",r.omo_7d_ops_amount_yi),("overnight",r.omo_overnight_ops_amount_yi)]:
            if val>0:
                late.append(dict(reported=r.date,gross_bn=val/10,facility=typ,
                                 ref=f"cash {r.date.date()}",source="MacroFactors",precision="operation day"))
    current = {a["id"]:a for a in json.loads((W/"current").read_bytes())}
    for day, gross, net, ref, aux in TAIL:
        d = pd.Timestamp(2026,12,day)
        time = pd.Timestamp(current[ref]["time"]).tz_convert("Asia/Shanghai")
        assert time.date()==d.date() and time.hour==9
        assert f"{10*gross:g}亿" in current[ref]["content"].replace(",","")
        assert f"{abs(10*net):g}" in current[aux]["content"].replace(",","")
        assert ("净投放" if net>0 else "净回笼") in current[aux]["content"]
        late.append(dict(reported=d,gross_bn=gross,net_bn=net,facility="overnight",ref=ref,
                         net_ref=aux,source="Perps-news",precision=time.strftime("%H:%M Beijing")))
    x = pd.concat([log,pd.DataFrame(late)], ignore_index=True).sort_values("reported")
    assert x.reported.max() <= END
    return x


def run():
    op = operations()
    op.to_csv(D/"market_operations.csv",index=False)
    e = pd.read_csv(D/"t08_events.csv",parse_dates=["asia_day","date"])
    rows = []
    for r in e.itertuples():
        k = (op.reported-r.asia_day).dt.days
        hits = op[k.between(0,20)]
        z = dict(id=r.id, date=r.date, asia_day=r.asia_day)
        if not len(hits):
            z.update(comment="unknown within 20 calendar days or through cutoff")
        else:
            first = hits.iloc[0]
            t = first.reported
            year = pd.Timestamp(r.asia_day.year,12,31)
            cross = year < t
            z.update(reported=t,lag_calendar=(t-r.asia_day).days if not cross else None,
                     gross_bn=first.gross_bn,facility=first.facility,ref=first.ref,
                     comment=("preceded report" if r.id=="CN130" else
                              "gross rollover possible / timing inside day unknown" if first.facility not in ("overnight","7d")
                              else "gross OMO / see net and time where available"),
                     net_bn=first.get("net_bn"),to_dec31_days=(year-r.asia_day).days if cross else None,
                     from_dec31_days=(t-year).days if cross else None)
        rows.append(z)
    f = pd.DataFrame(rows)
    cols = ["id","date","asia_day","reported","lag_calendar","gross_bn","facility","ref","comment",
            "net_bn","to_dec31_days","from_dec31_days"]
    f[cols].to_csv(D/"market_liquidity.csv",index=False)
    print("Coverage by year",f.groupby(f.date.dt.year).reported.agg(["count","size"]))
    print(f[cols[:7]].tail(7).to_string(index=False))


if __name__=="__main__":
    run()
