"""Pair the survey calendar with issuer-derived dates and local clocks."""
import json
from datetime import timedelta

import pandas as pd
from design import ASOF,C,I,T,ZONE,ROOT,save
from cascade import read

VERIFY={
    "es":"Project day estimated. FXStreet national CPI and Myfxbook national and harmonised rows at this minute. Myfxbook gives EUR, country inferred from the pair and priors.",
    "kr":"TV and FXStreet agree. Seoul release crosses the prior UTC date.",
    "nbs":"NBS calendar and both TV cuts agree. Independent FXStreet and Myfxbook poll 49.4.",
    "cn":"RatingDog private monthly series. TV and FXStreet agree, no current private flash.",
    "id":"Project Jan 4 after the holiday. FXStreet shows Jan 1. IMF calendar channel with usual local minute, no independent issuer minute.",
    "ph":"Project IMF calendar channel and usual local minute only. No independent publisher clock recovered.",
    "th":"Jan 5 FXStreet, TV and project primary. Jan 7 IMF member calendar and project alternate. Project uses the polled calendar first. Keep the date open.",
    "ch":"Swiss monthly change, not annual. IMF day, FXStreet minute.",
    "fr":"National flash YoY. Exclude separate HICP, monthly and final fields.",
    "de":"National flash YoY. Seven state rows 09:00 UTC on TV, same time, four hours earlier.",
    "au":"ABS November monthly CPI. Ignore conflicting ancillary TV quarter labels on the same day.",
    "ea":"Headline flash HICP. Same release as core, one market window.",
    "ec":"Core flash HICP. TV only, same release as headline.",
    "jp":"November total cash YoY. IMF day, TV minute. October first differs from later TV prior.",
    "ca":"StatCan day, TV minute. BLS December payrolls at exactly the same time.",
    "nfp":"BLS calendar and US TV poll 70k. Simultaneous US report is attribution only."
}
OFFICIAL={"nbs":("China","pmi"),"au":("Australia","cpi_yoy"),"th":("Thailand","cpi_yoy"),
          "jp":("Japan","wages"),"ca":("Canada","employment"),"ch":("Switzerland","cpi_mom"),
          "nfp":("United States","employment")}


def build():
    pub=pd.read_csv(ROOT.parents[1]/"countries"/"calendar.csv",keep_default_na=False)
    t=read("calendar")
    us=next(x for x in json.loads((C/"tvall.json").read_text())["events"] if x["id"]=="1001696953206")
    assert us["forecast"]==70
    z={**ZONE,"nbs":"Asia/Shanghai","nfp":"America/New_York"}
    by=pd.read_csv(T/"calendar_checks.csv")
    rows=[]
    for k in list(t.release)+["nfp"]:
        if k=="nfp":
            chosen=pd.Timestamp(us["date"])
            sources="tvall.json"
        else:
            chosen=t.loc[t.release==k,"time_utc"].iat[0]
            sources=" | ".join(by.loc[(by.release==k)&pd.to_datetime(by.time_utc,utc=True).eq(chosen),"file"])
        info={}
        if k in OFFICIAL:
            country,field=OFFICIAL[k]
            query=pub[(pub.country==country)&(pub.indicator==field)&pub.release_date.between("2026-12-28","2027-01-08")]
            assert len(query)==1
            x=query.iloc[0]
            info=dict(issuer_date=x.release_date,issuer_local_time=x.release_time_local,
                      issuer_zone=x.tz,issuer_reference=x.period_covered,issuer_url=x.source_url,
                      issuer_day_agrees=str(chosen.tz_convert(x.tz).date())==x.release_date,
                      evidence=x.evidence)
            if x.release_time_local:
                assert pd.Timestamp(x.release_date+" "+x.release_time_local,tz=x.tz)==chosen
        rows.append(dict(release=k,selected_utc=chosen,local=chosen.tz_convert(z[k]).isoformat(),zone=z[k],
                         selected_sgt=chosen.tz_convert("Asia/Singapore"),sources=sources,**info,note=VERIFY[k]))
    save(pd.DataFrame(rows),T/"schedule_audit.csv")


if __name__=="__main__":
    build()
