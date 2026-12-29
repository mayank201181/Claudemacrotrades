"""Read missing decision outcomes for the unchanged T07 anchors. Never modify the FX sample."""
from hashlib import sha256
from io import BytesIO
import csv
import pandas as pd
from common import D, END, blob
from market import CACHE, get, bis

PIN = "ae0ec72cdc79430b0e806a719496c33c7fded4a3"
C03 = "9d8052a742960f610468e3fbab950ae261984177"
ROOT = "https://raw.githubusercontent.com/yiyousiow000814/XAUUSD-Calendar-Agent/"+PIN+"/data/Economic_Calendar/"


def calendar_outcomes():
    receipts = pd.read_csv(BytesIO(blob(C03,"research/c03/code/asia_xau.csv"))).set_index("file")
    results=[]
    for year in range(2009,2027):
        if year==2023:
            continue  # Unavailable at this revision. No interpolation.
        f=get(f"inv_{year}.csv",ROOT+f"{year}/{year}_calendar.csv")
        k=f"calendar-{year}.csv"
        if k in receipts.index:
            assert receipts.loc[k,"sha256"] == sha256(f.read_bytes()).hexdigest()
        with f.open(encoding="utf-8-sig",newline="") as source:
            for i,row in enumerate(csv.DictReader(source),2):
                code=row["Cur."]
                if not ((code=="TWD" and row["Event"].startswith("Interest Rate")) or
                        (code=="TRY" and row["Event"].startswith("One-Week Repo Rate"))):
                    continue
                if not row["Previous"] or not row["Actual"]:
                    continue
                previous,actual=(float(row[k].strip("%")) for k in ("Previous","Actual"))
                results.append(dict(code=code,when=pd.Timestamp(row["Date"]),actual=actual,previous=previous,
                                    where=f"{f.name} record {i}"))
    x=pd.DataFrame(results)
    assert not x.duplicated(["code","when"]).any() and x.when.max()<=END
    return x.sort_values("when")


def read_decision(q,anchor):
    a=anchor.date
    if anchor.direction!="unknown":
        return None
    if anchor.code=="BRL":
        # Adjacent, numbered, unique meetings in an otherwise incomplete era.
        dates=pd.read_csv(CACHE/"bcb_dates.csv",parse_dates=["end_date"]).set_index("minute")
        rates=pd.read_csv(CACHE/"copom.csv").set_index("meeting")
        if not dates.loc[31,"end_date"]<=a<dates.loc[32,"end_date"]:
            return None
        when=dates.loc[32,"end_date"]
        prev,actual=[rates.loc[[i],"selic_rate_target"].item() for i in [31,32]]
        ref="bcb_dates.csv + copom.csv, meetings 31 and 32"
    elif anchor.code in ("TWD","TRY"):
        dates=q[q.code==anchor.code]
        past=dates[dates.when<=a]
        following=dates[dates.when>a]
        if past.empty or following.empty:
            return None
        outcome=following.iloc[0]
        when=outcome.when
        if anchor.code=="TWD":
            if pd.isna(anchor.meeting) or anchor.meeting!=when:
                return None
        else:
            # Sparse gaps in an earlier CBRT calendar remain ineligible.
            if a<pd.Timestamp("2024-08-20") or (when-past.when.iloc[-1]).days>90:
                return None
        prev,actual=outcome.previous,outcome.actual
        if past.actual.iloc[-1]!=prev:
            return None
        ref=outcome["where"]
    else:
        return None
    if anchor.code in ("BRL","TRY"):
        rate=bis("CBPOL")[anchor.code]
        if rate.get(when)!=prev or rate.get(when+pd.Timedelta(days=1))!=actual:
            return None
        ref+=" + BIS level on day and D+1"
    return dict(checked_date=when,checked_before=prev,checked_after=actual,check_source=ref,
                checked_direction="raise" if actual>prev else "cut" if actual<prev else "hold")


def run():
    q=calendar_outcomes()
    base=pd.read_csv(D/"t07_months.csv",parse_dates=["date","meeting"])
    base=base.loc[base.qualifies.ne("unknown") & ~base.live,
                  ["code","date","year_end","qualifies","meeting","direction"]].copy()
    rows=[]
    for row in base.itertuples(index=False):
        facts=read_decision(q,row)
        rows.append({**row._asdict(),**(facts or {"checked_direction":row.direction,"checked_date":row.meeting})})
    evidence=pd.DataFrame(rows)
    assert len(evidence)==len(base) and evidence.loc[evidence.year_end & evidence.qualifies.eq("yes")].shape[0]==21
    evidence.to_csv(D/"t07_policy_check.csv",index=False)
    from t07_scan import groups
    rows=[]
    for name, panel in groups(evidence):
        for term, dec in [("Dec",True),("other",False)]:
            for scope in ("qualifying","all"):
                x=panel.loc[panel.year_end.eq(dec)]
                if scope=="qualifying":
                    x=x[x.qualifies.eq("yes")]
                counts=x.checked_direction.value_counts()
                rows.append(dict(group=name,sample=f"{scope} {term}",n=len(x),
                                 **{k:counts.get(k,0) for k in ["raise","hold","cut","unknown"]}))
    summary=pd.DataFrame(rows)
    summary.to_csv(D/"t07_policy_reviewed.csv", index=False)
    print(summary.head(4).to_string(index=False))
    return evidence


if __name__=="__main__":
    run()
