"""Supporting survey inputs, release clocks and labour disruptions.

Separate frozen predictors, dated external-event proxies and retrospectively
reconstructed surveys. No values in these diagnostics set an operational call.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
import pandas as pd
import numpy as np
from design import NY,LIVE,ASOF
from events import NAMES,prior_month,survey
from sources import D,T,CACHE,save


def current():
    e=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    tv=pd.read_csv(CACHE/'tv.csv')
    t=pd.DataFrame(json.loads((CACHE/'turk.json').read_text()))
    t['time_utc']=pd.to_datetime(t.tarih+' '+t.saat).dt.tz_localize('Europe/Istanbul').dt.tz_convert('UTC')
    sched=json.loads((CACHE/'macro.json').read_text())['events']
    fxs=json.loads((CACHE/'fxs.json').read_text())
    rows=[]
    for r in e[e.actual.isna()&e.period.eq(e.release.map(LIVE))].itertuples():
        title=NAMES[r.release][1]
        a=t[(t.ulke=='US')&(t.olay==title)&(t.time_utc==r.time_utc)]
        assert len(a)==1 and a.tahmin.item()==r.consensus and a.onceki.item()==r.previous
        c=tv.iloc[r.row-2]
        assert c.title==title and pd.Timestamp(c.date)==r.time_utc
        check=[s['kind'] for s in sched if pd.Timestamp(s['start'])==r.time_utc]
        if r.release=='JOLTS':
            assert any(k['name']=='JOLTS Job Openings' and pd.Timestamp(k['date_utc'])==r.time_utc for k in fxs)
            check=['FXStreet JOLTS']
        if r.release in ['NFP','U3','AHE']:
            assert 'nfp' in check
        rows.append(dict(release=r.release,period=r.period,unit=r.unit,utc=r.time_utc,
            sgt=r.time_utc.tz_convert('Asia/Singapore'),ny=r.time_utc.tz_convert(NY),
            poll=r.consensus,previous=r.previous,prior_archive=r.prior_first,TV_id=c.id,TV_row=r.row,
            TV_snapshot_approx=ASOF,other='borsa-raporlari / TradingView mirror',
            other_snapshot='2026-12-25T07:46:51Z',other_poll=a.tahmin.item(),other_previous=a.onceki.item(),
            other_utc=a.time_utc.item(),additional_schedule='|'.join(check)))
    assert len(rows)==5
    save(pd.DataFrame(rows).sort_values('utc'),'calendar')
    clocks=[]
    for label,kind in [('Manufacturing','ism_manufacturing'),('Services','ism_services')]:
        g=tv[(tv.title=='ISM '+label+' PMI')&tv.date.str.startswith('2027-01-0')]
        for r in g.itertuples():
            is_true=any(p['kind']==kind and pd.Timestamp(p['start'])==pd.Timestamp(r.date) for p in sched)
            clocks.append(dict(title=r.title,date=r.date,forecast=r.forecast,tv_id=r.id,
                            official_mirror_match=is_true,sgt=pd.Timestamp(r.date).tz_convert('Asia/Singapore')))
            assert is_true==pd.notna(r.forecast)
    save(pd.DataFrame(clocks),'ism_dates')


def retrospective():
    # An original clock is necessary but cannot turn a later snapshot into
    # a first release. Keep series out of features.csv and label explicitly.
    first=pd.read_csv(CACHE/'ff.csv',header=None,names=['date','cc','imp','event','actual','poll','previous'])
    first=first[first.cc=='USD'].copy()
    times={}
    for code,heading in [('gap','CB Consumer Confidence'),('hiring','NFIB Small Business Index')]:
        s=first[first.event==heading]
        for d in s.date:
            k=d[:7] if code=='gap' else prior_month(d[:7])
            times[code,k]=d
    raw=(CACHE/'powell20180406a1.html').read_text()
    assert 'believing jobs are plentiful minus the proportion believing jobs are hard to get' in raw
    part=raw.split('>Jobs plentiful</th>')[1].split('</table>')[0]
    vals=re.findall('scope="row">([^<]+)</th>\\s*<td class="data">([^<]+)</td>',part)
    series=[('gap',pd.to_datetime(m,format='%B %Y').strftime('%Y-%m'),float(v),'Fed Fig 5 2018-04-06') for m,v in vals]
    assert len(series)==458 and series[-1][1]=='2018-02'
    nf=pd.read_excel(CACHE/'nfib.xlsx',sheet_name='sboihire',skiprows=3)
    for day,val in nf.values:
        series.append(('hiring',day.strftime('%Y-%m'),val,'SBOIHIRE 2020-06 snapshot'))
    # A public layout extract interleaves headings in the original PDF.
    # The two final values (32 and 11) equal the jobs pair on its front
    # page. Do not label these pay data. Treat this as a separate check.
    doc=(CACHE/'nfib_sbet_june_2026_real_layout.txt').read_text()
    seg=doc.split('SMALL BUSINESS COMPENSATION')[1].split('SMALL BUSINESS CREDIT CONDITIONS')[0]
    seq=seg.split('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec')
    assert seq[1].split()[-1]=='32' and seq[2].split()[-1]=='11'
    assert re.search(r'Plans to Increase Employment .net.\s+11%',doc) and re.search(r'Current Job Openings\s+32%',doc)
    for line in seq[2].strip().splitlines():
        values=line.split()
        for i,value in enumerate(values[1:],1):
            series.append(('hiring',f'{values[0]}-{i:02}',float(value),'SBET layout check 2026-06, uncertain'))
    rows=[]
    for code,p,v,source in series:
        if (code,p) in times:
            rows.append(dict(series=code,period=p,ff_clock=times[code,p],value=v,source=source,
                             vintage='revised, diagnostic only'))
    df=pd.DataFrame(rows)
    assert not df.duplicated(['series','period']).any()
    save(df,'retrospective_surveys',D)


def exposures():
    weather=pd.read_parquet(CACHE/'fema_declarations.parquet')
    weather=weather[~weather.incident_type.isin(['Earthquake','Fire','Mud/Landslide'])].copy()
    state=pd.read_parquet(CACHE/'state_comments.parquet')
    state['date']=pd.to_datetime(state.release_date)
    state['week']=pd.to_datetime(state.week_ending)
    # Some old comments include unrelated table text in the same field.
    state['txt']=state.comment.str.split('Seasonally Adjusted|INITIAL CLAIMS|Initial Claims Filed').str[0].str[:380]
    state['layoff']=(state.change>0)&state.txt.str.contains(r'public administration|government|federal',case=False)
    event=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    out=[]
    for r in event[(event.release=='NFP')&(event.time_utc.dt.year>=2010)].itertuples():
        d=min(pd.Timestamp(ASOF),r.time_utc).tz_convert(NY).tz_localize(None).normalize()
        en=survey(r.period)
        be=en-pd.Timedelta(days=6)
        # Declarations are dated to local day only. No same-day inclusions.
        w=weather[weather.incident_begin.between(be,en)&(weather.declaration_date<d)]
        s=state[(state.week==en)&(state.date<d)&(state.date>en)]
        m=s[s.layoff]
        weather_covered=(be>=pd.Timestamp('2010-01-01'))&(d<=pd.Timestamp('2026-12-04'))
        out.append(dict(period=r.period,target=r.time_utc,week_end=en,weather_n=len(w) if weather_covered else np.nan,
            weather_known=w.declaration_date.max(),weather_states='|'.join(sorted(w.state.unique())),
            disaster_ids='|'.join(map(str,w.disaster_number)),comment_rows=len(s),comments_known=s.date.max(),
            gov_mentions=len(m) if len(s) else np.nan,gov_states='|'.join(sorted(m.state.unique())),
            comments=' | '.join(m.txt.str[:180])))
    df=pd.DataFrame(out)
    save(df,'external_events',D)
    print(df[['weather_n','gov_mentions']].describe())


if __name__=='__main__':
    current()
    retrospective()
    exposures()
