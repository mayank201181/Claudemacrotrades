"""Holiday comparators and matched weekly publication-period sensitivity. Public derived histories only."""
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import correlation
import sys

from dateutil.easter import easter
import holidays as calendar

from access import DAY, HERE
from alt import PANELS, COVID

sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from altdata import holidays,registry

W=timedelta(weeks=1)
D=timedelta(days=1)
LAG=52*W


def anchors():
    chinese={}
    korean={}
    for year in holidays.LNY:
        sg=calendar.country_holidays("SG",years=year,language="en")
        chinese[year]=min(d for d,n in sg.items() if "Chinese New Year" in n)
        kr=calendar.country_holidays("KR",years=year,language="ko")
        korean[year]=next(d for d,n in kr.items() if n=="설날")
    assert chinese==holidays.LNY
    checks=Counter()
    for year in range(min(chinese)+1,DAY.year+1):
        for y in (year,year-1):
            assert holidays.easter(y)==easter(y)
        for name,(fn,lo,hi) in (holidays.HOLIDAYS | holidays.ASIA).items():
            if name in ("Thanksgiving","Memorial Day","Labor Day"):
                def anchor(y):
                    return next(d for d,n in calendar.country_holidays("US",years=y,observed=False).items()
                                if n.startswith(name))
            elif name=="Easter":
                anchor=easter
            elif name=="Lunar New Year":
                anchor=chinese.get
            else:
                anchor=fn
            for offset in range(lo,hi+1):
                tbl=holidays.ASIA if name in holidays.ASIA else holidays.HOLIDAYS
                d=anchor(year)+offset*D
                comp,found=holidays.comparator(d,1,tbl)
                assert found==name and comp==anchor(year-1)+offset*D
                checks[name]+=1
    return dict(anchor_days=checks,sg_lunar_anchors=len(chinese),
                korean_day_differs=[y for y in chinese if chinese[y]!=korean[y]])


def calendars():
    # Calendar arithmetic, conditional on complete data. The source-blocked daily microdata cannot be inferred.
    groups=Counter()
    out={}
    for spec in registry.SERIES:
        if spec["kind"]!="daily":
            continue
        p=PANELS[spec["id"]]
        m=p["latest"]
        table=spec.get("params",{}).get("holidays")
        name="US" if table is None else ("Lunar and Golden Week" if table else "plain")
        end=date.fromisoformat(p["as_of"])
        start=date.fromisoformat(m["pct_start"])
        label=" ".join([name,str(start),str(end)])
        groups[label]+=1
        if label in out:
            continue
        def prior(day):
            return holidays.comparator(day,1,table)[0]
        def outside(d):
            return not COVID[0]<=d<=COVID[1]
        horizon=[end-i*D for i in range((end-start).days+1)]
        old=[d for d in horizon if outside(d) and outside(d-53*W)]
        # Restrict to the post-pandemic period so calendar eligibility does not assume any 2019 warm-up.
        old=[d for d in old if d>COVID[1]]
        stats={}
        for n in (7,28,91):
            def clean(d):
                if n==91:
                    return d-LAG-(n-1)*D>COVID[1]
                return d-(n-1)*D>COVID[1] and all(prior(d-i*D)>COVID[1] for i in range(n))
            stats[n]=dict(eligible_post_exclusion=sum(clean(d) for d in horizon),
                          legacy_windows_touching_exclusion=sum(not clean(d) for d in old))
        widths=[len({prior(day-i*D) for i in range(28)}) for day in horizon if day.year==end.year]
        out[label]=dict(as_of=str(end),calendar_checks=stats,legacy_7d_published=m["pct_n"],
                        legacy_post_exclusion=len(old),windows_reusing_a_comparator=sum(x<28 for x in widths),
                        min_distinct_prior_dates=min(widths),examined=len(widths))
    return {k:dict(series=groups[k],**v) for k,v in out.items()}


def series(key,field,annual=False):
    h=PANELS[key]["hist"]
    x={date.fromisoformat(d):v for d,v in zip(h["d"],h[field]) if v is not None}
    return {d:x[d]/x[d-LAG]-1 for d in x if d-LAG in x and x[d-LAG]} if annual else x


def matched(x,y,delay=0):
    """Four weeks either side or contemporaneous. Use identical dates for each lag, four non-overlapping phases."""
    offsets=[-4,0,4]
    common=sorted(d for d in x if d-LAG-8*W>COVID[1] and all(d+delay*D+k*W in y for k in offsets))
    assert all(b-a==W for a,b in zip(common,common[1:]))
    result={}
    changes={}
    for k in offsets:
        corr=[]
        delta=[]
        for phase in range(4):
            dates=common[phase::4]
            a,b=[x[d] for d in dates],[y[d+delay*D+k*W] for d in dates]
            corr.append(round(correlation(a,b),3))
            delta.append(round(correlation([v-u for u,v in zip(a,a[1:])],[v-u for u,v in zip(b,b[1:])]),3))
        result[str(k)]=corr
        changes[str(k)]=delta
    return dict(from_x=str(min(common)),through_x=str(max(common)),matched_weeks=len(common),
                observations_per_phase=[len(common[i::4]) for i in range(4)],pearson_by_target_week_offset=result,
                first_difference_by_target_week_offset=changes)


def main():
    tsa=series("tsa","yoy28_adj")
    pairs=dict(tsa_to_jet=matched(tsa,series("jet","yoy4")),
               tsa_to_gasoline=matched(tsa,series("gasoline","yoy4")),
               us_postings_to_claims=matched(series("indeed_us","v",annual=True),series("claims","yoy4"),1),
               withheld_to_wei=matched(series("dts_withheld","yoy4"),series("wei","v"),1))
    result=dict(anchors=anchors(),daily_calendar_conditional=calendars(),paired_histories=pairs,
                limits="Observation weeks, latest vintage. Friday paired with Saturday for claims/WEI. "
                "A +4 offset pairs X with Y four weeks later. Phases overlap one another. "
                "No historical availability clock or inferential test. These are cross-checks, not predictive leads.")
    saved=json.dumps(result,indent=2,sort_keys=True)+"\n"
    (HERE/"timing.json").write_text(saved)
    print(saved)


if __name__=="__main__":
    main()
