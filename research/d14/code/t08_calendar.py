"""Audit and freeze release dates, decision types and vote counts before reading prices."""
import io
import re
import numpy as np
import pandas as pd
from t08_inputs import FED, W, D, CUT, NY, save, source, original, press, receipt
from common import get, gitfile, C12

FF='https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv'
SECOND={'20070530','20080408','20080826','20120711','20140108'}
# Only the names on the focal directive vote. Formal dissent can concern the guidance.
VOTERS=('Olson Lacker Hoenig Rosengren Fisher Plosser Kocherlakota Evans '
        'George Bullard Mester Kashkari Kaplan Bowman Hammack Waller Miran Schmid Goolsbee Logan Cook').split()

def count(p):
    page=source(p.vote_url)
    if p.scheduled_only:
        assert '12-0 vote' in page and 'raise the target range' in page
        return ''
    lines=list(re.finditer(r'\b(?:Votes?|Voting) against this action\s*:\s*',page,re.I))
    if not lines:
        assert p.meeting==pd.Timestamp('2022-05-04') and 'all participants agreed that it was appropriate to raise' in page
        return ''
    if len(lines)>1:
        assert p.meeting.strftime('%Y%m%d') in ['20080130','20081029','20111213']
    line=page[lines[0].end():lines[0].end()+500]
    if re.match(r'none\b',line,re.I):
        assert not p.dissent
        return ''
    part=re.split(r'(?<!Mr)(?<!Ms)(?<!Mrs)(?<!Messrs)(?<![A-Z])\. | (?=Mr\. |President |Messrs\. |Absent and)',line)[0]
    names=re.findall(r'\b(?:'+'|'.join(VOTERS)+r')\b',part)
    assert p.dissent and names and len(names)==len(set(names)),(p.meeting,part)
    return ' '.join(names)

def scan():
    x=original()
    x=x.rename(columns={'release':'date'})
    # Rebuild unique publication/meeting pairs from the source pages using D12's date convention.
    found=set()
    pres=set()
    for url in x.calendar_url.unique():
        source(url)
        s=' '.join((W/url.split('/')[-1]).read_text().split())
        pres.update(re.findall(r'fomcpresconf(\d{8})\.htm',s,re.I))
        for m in re.finditer(r'\(Released ([a-zA-Z]+ \d{1,2}, ?\d{4})\)',s,re.I):
            body=s[m.start()-130:m.end()+95]
            link=re.search(r'href="(/(?:fomc/minutes/|monetarypolicy/fomc(?:minutes)?)(\d{8})\.htm)(?:#[^"]*)?"',body,re.I)
            if link and pd.Timestamp('2005-01-01')<=pd.Timestamp(m[1])<=CUT:
                found.add((pd.Timestamp(m[1]),pd.Timestamp(link[2])))
    assert found==set(zip(x.date[:-1],x.meeting[:-1]))
    assert x.date.is_unique and x.date.diff().dt.days.max()<=60
    assert x[x.meeting.dt.year>=2005].groupby(x.meeting.dt.year).size().eq(8).all()
    assert '2:00 p.m. FOMC Minutes Meeting of December 8-9 30' in source(x.calendar_url.iloc[-1])
    decisions=pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/events.csv')),low_memory=False)
    decisions=decisions[(decisions.bank=='Fed')&(decisions.kind=='decision')].set_index('date').delivered_bp.to_dict()
    decisions['2020-03-15']=-100
    assert x.meeting.dt.strftime('%Y-%m-%d').map(decisions).eq(x.action_bp).all()
    x['dissenters']=[count(p) for p in x.itertuples()]
    x['n_dissent']=x.dissenters.str.split().str.len()
    assert x.n_dissent.gt(0).equals(x.dissent)
    x['december']=x.meeting.dt.month.eq(12)
    x['hike']=x.action_bp.gt(0)
    x['two_plus']=x.n_dissent.ge(2)
    x['holiday']=x.date.dt.month.eq(12)&x.date.dt.day.ge(26)
    x['presser_url']=[press(t) if t.strftime('%Y%m%d') in pres else '' for t in x.meeting]
    f=pd.read_csv(io.BytesIO(get(FF,'08_ff.csv')),names=['utc','ccy','impact','event','actual','cons','prior'],low_memory=False)
    times=pd.to_datetime(f.loc[f.event.eq('FOMC Meeting Minutes')&f.ccy.eq('USD'),'utc'],utc=True).dt.tz_convert(NY)
    fx=dict(zip(times.dt.tz_localize(None).dt.normalize(),times.dt.strftime('%H:%M')))
    assert set(fx)==set(x.date[x.date.dt.year.ge(2007)&~x.scheduled_only])
    x['ff_et']=x.date.map(fx)
    clock=[]
    extra=[]
    for p in x.itertuples():
        stamp=p.date.strftime('%Y%m%d')
        if p.scheduled_only:
            clock.append((p.calendar_url,'14:00','scheduled'))
            continue
        if p.date.year==2005:
            clock.append(('',None,'unverified, nominal 14:00 only'))
            continue
        u=FED+'/newsevents/pressreleases/monetary'+stamp+('b' if stamp in SECOND else 'a')+'.htm'
        if stamp in SECOND:extra.append(receipt(u))
        page=source(u)
        assert 'minutes' in page.lower(),stamp
        r=re.search(r'For release at (\d+):(\d+) ([ap])\.m\.',page,re.I)
        tm='%02d:%s'%(int(r[1])%12+12*(r[3].lower()=='p'),r[2])
        status='official' if pd.isna(p.ff_et) or p.ff_et==tm else 'clock conflict'
        clock.append((u,tm,status))
    save(pd.DataFrame(extra,columns=['url','status','size','sha256']),'clocks_extra')
    x[['clock_url','fed_et','status']]=clock
    x['gap_days']=x.date.diff().dt.days
    x['selected']=x.december|x.hike|x.two_plus
    x=x.drop(columns=['confirmed_NY','dissent','hiking'])
    save(x,'calendar')
    rows=[]
    for p in x[~x.scheduled_only].itertuples():
        groups=[]
        if p.december:groups.append('December')
        if p.hike:groups.append('hike')
        if p.two_plus:groups.append('two or more dissents')
        if p.december and p.hike:groups.append('December hike')
        if p.december and p.hike and not p.n_dissent:groups.append('unanimous December hike')
        for group in groups or ['ordinary']:
            rows.append((p.date,group))
    out=pd.DataFrame(rows,columns=['date','group'])
    if (D/'08_events.csv').exists():
        assert out.equals(pd.read_csv(D/'08_events.csv',parse_dates=['date']))
    save(out,'events')
    print(out.group.value_counts(),x.status.value_counts(),x.n_dissent.value_counts())
    print(x.loc[x.hike&x.december,['date','meeting','action_bp','n_dissent','status']].to_string(index=False))
    print('presser count',x.presser_url.ne('').sum())
    return x

if __name__=='__main__':scan()
