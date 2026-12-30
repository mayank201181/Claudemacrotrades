"""Extract dated forecasts without using realised values or pseudo-real-time fits."""
from datetime import datetime
import gzip
import json

import numpy as np
import openpyxl
import pandas as pd

from calendar_data import ASOF, C, U, NY, save
from transforms import movement


def endofday(d):
    # Only a bound, not an assertion of a release minute.
    return pd.Timestamp(str(d)[:10]+' 23:59:59',tz=NY).tz_convert("UTC")


def day26(p):
    return pd.Timestamp(p+'-26 15:52:51',tz='UTC')


def cleveland():
    out=[]
    realised={}
    for f,axis in [('m','month'),('y','year')]:
        records=json.load(gzip.open(U/('cleveland_nowcast_'+axis+'.json.gz')))
        for chart in records:
            p=pd.Period(chart['chart']['subcaption'],freq="M")
            labels=[q['label'] for q in chart['categories'][0]['category'] if 'vline' not in q]
            data=chart["dataset"]
            for i,key in [(0,'headline'),(1,'core'),(3,'pce')]:
                release=f'{key}_{f}'
                for actual in (False,True):
                    item=data[i+4*actual]
                    assert item['seriesname']==('Actual ' if actual else '')+["CPI Inflation","Core CPI Inflation",
                            "PCE Inflation","Core PCE Inflation"][i]
                    assert labels==[d['tooltext'].split('{br}')[1] for d in item['data']]
                    for label,v in zip(labels,item["data"]):
                        if v["value"]=="":
                            continue
                        # Categories do not carry a year. Resolve against the *target month*.
                        m,day=map(int,label.split('/'))
                        delta=(m-p.month+6)%12-6
                        assert -2<=delta<=5,(p,m)
                        d=datetime((p+delta).year,m,day).date()
                        value=float(v["value"])
                        if actual:
                            assert (release,str(p)) not in realised
                            realised[release,str(p)]=(str(d),value)
                        else:
                            out.append((release,str(p),str(d),value))
    x=pd.DataFrame(out,columns=['release','period','vintage','nowcast'])
    assert not x.duplicated(['release','period','vintage']).any()
    return x,realised


def gdp():
    rows,track=[],{}
    atl=openpyxl.load_workbook(U/'gdpnow_history.xlsx',read_only=True,data_only=True)
    for r in list(atl['TrackRecord'].values)[1:]:
        if isinstance(r[0],datetime):
            track[str(r[0])[:7]]=(r[1],r[2],str(r[3])[:10])
    for tab in ('TrackingArchives','TrackingDeepArchives'):
        sheet=iter(atl[tab].values)
        assert next(sheet)[27]=="GDP Nowcast"
        for r in sheet:
            if not isinstance(r[0],datetime):
                continue
            rows.append(('atlanta',str(r[1])[:7],str(r[0])[:10],float(r[27]),tab,
                         tab=='TrackingArchives' and r[0]>=datetime(2014,7,1)))
    h=list(atl['TrackingHistory'].values)
    assert h[30][1]=='GDP Nowcast' and '2026q4' in h[1][0].lower()
    for d,v in zip(h[0][2:],h[30][2:]):
        if isinstance(d,datetime) and isinstance(v,(int,float)):
            rows.append(('atlanta','2026-12',str(d)[:10],float(v),'TrackingHistory',True))
    ny=openpyxl.load_workbook(U/'nyfed_nowcast.xlsx',read_only=True,data_only=True)
    h=list(ny['Forecasts By Quarter'].values)
    assert h[5][0]=='Forecast Date' or h[5][1]=='Forecast Date'
    col=h[5].index("Forecast Date")
    for r in h[6:]:
        if not isinstance(r[col],datetime):
            continue
        for name,v in zip(h[5][col+1:],r[col+1:]):
            if not name or not isinstance(v,(int,float)):
                continue
            p=str(pd.Period(name,freq="Q").asfreq("M","end"))
            d=str(r[col])[:10]
            # Omit model backfill before the relaunch and the vintage marked corrected.
            rows.append(('new_york',p,d,float(v),'Forecasts By Quarter',
                         d>='2023-09-08' and d!='2024-03-01'))
    book=pd.DataFrame(rows,columns=['series','period','vintage','nowcast','sheet','public'])
    book=book[book.vintage<='2026-12-26'].copy()
    book=book.drop_duplicates()
    return book,track


def first_print_checks(t,first,realised):
    ids=dict(core_m='CPILFESL',headline_m='CPIAUCSL',headline_y='CPIAUCNS',core_y='CPILFENS',
             pce_m='PCEPILFE',pce_y='PCEPILFE')
    audit=[]
    t=t.copy()
    for i,r in t[(t.release!='gdp') & t.actual.notna()].iterrows():
        c=ids[r.release]
        release_day=str(r.time_utc.date())
        den=str(pd.Period(r.period,'M')-(12 if r.release.endswith('_y') else 1))
        a,b=[first.get((c,release_day,p),np.nan) for p in (r.period,den)]
        val=movement(a,b)
        cle_day,cle=realised.get((r.release,r.period),(None,np.nan))
        same_day=cle if cle_day==release_day else np.nan
        confirmed=np.isfinite(val) and np.isfinite(same_day) and abs(same_day-val)<.0001
        act=r.actual
        decision='keep calendar'
        if abs(val-act)>.050001 and confirmed:
            act=round(val,1)
            t.loc[i,'actual']=act
            t.loc[i,'source']="ALFRED issue + Cleveland actual / "+r.source+" poll"
            decision="correct calendar from two matching issue records"
        elif abs(val-act)>.050001:
            decision="flag, no matching second issue record"
        if abs(val-act)>.050001:
            val=np.nan
        audit.append(dict(release=r.release,period=r.period,time_utc=r.time_utc,source=r.source,
                          calendar_print=r.actual,actual=act,consensus=r.consensus,index_code=c,
                          numerator=a,denominator=b,unrounded=val,cle_day=cle_day,cle_actual=cle,
                          cle_match=confirmed,decision=decision))
    f=pd.DataFrame(audit)
    save(f,"release_precision")
    save(t,"targets")
    return t,f


def cast_inputs(t,cle,book,track):
    selection,qa=[],[]
    for r in t.itertuples():
        p=r.period
        live=pd.isna(r.actual)
        end=min(ASOF,r.time_utc-pd.Timedelta(seconds=1))
        gdp_target=r.release=="gdp"
        for name in (['atlanta','new_york'] if gdp_target else ['cle_'+r.release]):
            if gdp_target:
                g=book[(book.series==name) & (book.period==p) & book.public]
            else:
                g=cle[(cle.release==r.release) & (cle.period==p)]
            g=g.sort_values("vintage")
            for stage in ("final","day26"):
                cutoff=min(day26(p),end) if stage=="day26" else end
                limit=str(cutoff.tz_convert(NY).date())
                a=g[g.vintage<limit]
                if a.empty:
                    continue
                v=a.iloc[-1]
                age=(pd.Timestamp(limit)-pd.Timestamp(v.vintage)).days
                if not gdp_target and age>7:
                    continue
                stamp=endofday(v.vintage)
                assert stamp<=cutoff and stamp<r.time_utc
                rec=dict(release=r.release,period=p,series=name,stage=stage,vintage=v.vintage,
                         age_days=age,nowcast=v.nowcast,time_utc=stamp,target_utc=r.time_utc,
                         cutoff_utc=cutoff,live=live,source=v.sheet if gdp_target else "Cleveland dated chart")
                selection.append(rec)
                if name=='atlanta' and stage=='final' and not live:
                    fc,first,d=track.get(p,(np.nan,np.nan,None))
                    qa.append(dict(period=p,time_utc=r.time_utc,actual=r.actual,consensus=r.consensus,
                                   archive=v.nowcast,archive_day=v.vintage,track_forecast=fc,
                                   track_first=first,track_release_field=d,
                                   clock_agrees=d==str(r.time_utc.date()),actual_agrees=abs(first-r.actual)<.050001))
    x=pd.DataFrame(selection)
    save(x,'dated_nowcasts')
    save(pd.DataFrame(qa),'gdp_clock_audit')
    return x


if __name__=='__main__':
    from calendar_data import targets
    from vintages import indices
    t,_=targets()
    c,realised=cleveland()
    b,track=gdp()
    t,precision=first_print_checks(t,indices()[0],realised)
    x=cast_inputs(t,c,b,track)
    print(x.groupby(['series','stage']).nowcast.count().to_string())
    print(x[x.live & x.stage.eq('final')][['series','nowcast','vintage']].to_string(index=False))
    print(precision.decision.value_counts())
