"""Separate, non-exchange one-minute quotes. No splicing into futures settlement returns."""
import datetime as dt
import io
import zipfile

import numpy as np
import pandas as pd
from common import ROOT, get, audit
from event_stats import save, splits
from t01 import MON, DAY, OUT, NY, SYMS

PACKAGE='https://codeload.github.com/parshant65-lang/'
HIST={
    'Brent-Crude-Oil-1m-2005-2015-Historical-Data':'660119dc05ab86a13709e51b5449304895e78f3a',
    'Brent-Crude-Oil-1m-2016-2025-Historical-Data':'5f8094dfc6bdf1f77556eceaaeb1a081db4de3a2',
    'WTI-Crude-Oil-1m-2005-2015-Historical-Data':'1335b55f0888fca875886b6885edf5e5815967c0',
    'WTI-Crude-Oil-1m-2016-2025-Historical-Data':'3eefa72af8e6a0241f25447d72df626b9fa1454e',
    'Gold-XAUUSD-1m-2004-2009-Historical-Data':'32b5ac79774680797215267ac807d3884b05deb8',
    'Gold-XAUUSD-1m-2010-2014-Historical-Data':'627b3b5adef8d8aa70d876c046b7bcc03ea60841',
    'Gold-XAUUSD-1m-2015-2019-Historical-Data':'654002e81dc1ada541d1f20d4964d831d08843ee',
    'Gold-XAUUSD-1m-2020-2025-Historical-Data':'b2cfdc571ffac9eff9f2132ea6946da559d29af2',
}
WINDOWS={'open_pct':'Fri 14:30 NY to first available Sun 18:00–22:00 NY quote (%)',
         'h1_pct':'Fri 14:30 NY to opening time +60 minutes (%)',
         'mon_pct':'Fri 14:30 NY to Mon 14:30 NY, with opening and H1 (%)',
         'tue_pct':'Fri 14:30 NY to Tue 14:30 NY, with opening, H1 and Monday (%)',
         'kept_h1':'100 × movement to opening +60 min / opening gap from Fri 14:30 NY',
         'kept_mon':'100 × movement to Mon 14:30 / opening gap from Fri 14:30 NY',
         'kept_tue':'100 × movement to Tue 14:30 / opening gap from Fri 14:30 NY',
         'wait':'signed extension to opening +60 minutes exceeds positive reversal by Mon 14:30 NY',
         'half_tue_quote':'at least half the signed opening gap left by Tue 14:30 NY'}
MW={'asia':'Fri 15:00 SG to Mon 15:00 SG (%)','first_hour':'Mon 08:00 to 09:00 SG (%)','later_hour':'Mon 09:05 to 10:05 SG (%)'}
WORK=ROOT/'.cache/quotes'
WORK.mkdir(exist_ok=True,parents=True)


def minutes_by_day(asset):
    """Yield UTC daily arrays. Raw dates need no inferred vendor shift."""
    for repo,sha in HIST.items():
        if not repo.startswith(asset):
            continue
        raw=get(PACKAGE+repo+'/zip/'+sha,'proxy_'+repo+'.zip',retries=0,timeout=145)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for file in sorted(z.namelist()):
                if not file.endswith('.csv'):
                    continue
                date=dt.date.fromisoformat(file[-14:-4])
                # Use actual archive endpoints, excluding weekend/out-of-clock labels.
                if date.weekday() not in ({0,4} if asset=='Gold' else {0,1,4,6}):
                    continue
                if date.year<2005 or date.year>2025:
                    continue
                if asset=='WTI' and date==dt.date(2019,9,15):
                    # The individual historical day file was unavailable at initial audit.
                    continue
                raw=z.read(file)
                assert raw.startswith(b'timestamp,datetime_utc,open,high,low,close,volume')
                yield date,raw


def get_grid(asset):
    """Only a few hours per UTC date are used. Do not interpolate an unquoted minute."""
    grid=WORK/(asset+'_v2.csv')
    if grid.exists():
        return pd.read_csv(grid,parse_dates=['monday']).set_index('monday')
    # Use UTC integer minutes. Select relevant windows before decoding prices.
    marks={}
    for d,raw in minutes_by_day(asset):
        dmin=(d-dt.date(1970,1,1)).days*1440
        for row in raw.splitlines()[1:]:
            if not row:continue
            tm=int(row[:13])//60000
            minute=tm-dmin
            assert 0<=minute<1440
            if asset=='Gold':
                use=minute in range(416,420) or (d.weekday()==0 and minute in range(0,126))
            else:
                use=(1105<=minute<=1110 or 1165<=minute<=1170) if d.weekday() in (0,1,4) else minute>=21*60
                use=use or (d.weekday()==0 and minute<5*60)
            if not use:continue
            _,stamp,op,hi,lo,cl,vol=row.split(b',')
            op,hi,lo,cl,vol=map(float,[op,hi,lo,cl,vol])
            if lo>0 and lo<=min(op,cl)<=max(op,cl)<=hi and vol>0:
                marks[tm]=(op,cl)
    def utc(m):
        return dt.datetime.fromtimestamp(m*60,tz=dt.timezone.utc).isoformat()
    def close(m):
        for k in (1,2,3):
            if m-k in marks:
                return marks[m-k][1]
        return np.nan
    records=[]
    for mon in MON[MON.year<=2025]:
        fri=mon-DAY*3
        if fri.year!=mon.year or (mon+DAY).year!=mon.year:
            continue
        def minute(d,h=0,m=0):
            return int((d+pd.Timedelta(hours=h,minutes=m)).tz_localize(NY).timestamp()//60)
        rec={'monday':mon}
        if asset=='Gold':
            # Exact Asia hour open. No previous Thursday substitution on a Friday holiday.
            t=int(mon.tz_localize('UTC').timestamp()//60)
            rec.update(fri=close(t-3*1440+420),mon=close(t+420),start=marks.get(t,[np.nan])[0],end=close(t+60))
            if sum(t+k in marks for k in range(60))<48:
                rec['end']=np.nan
            rec['start_later']=marks.get(t+65,[np.nan])[0]
            rec['end_later']=close(t+125) if sum(t+k in marks for k in range(65,125))>=48 else np.nan
        else:
            t=minute(mon-DAY,18)
            after=next((m for m in range(t,t+241) if m in marks),None)
            rec.update(fri=close(minute(fri,14,30)),mon=close(minute(mon,14,30)),tue=close(minute(mon+DAY,14,30)))
            if asset=='WTI' and mon==pd.Timestamp('2019-09-16'):
                after=None
            if after is not None:
                n=sum(after+k in marks for k in range(60))
                rec.update(first_utc=utc(after),delay_min=after-t,first=marks[after][0],
                           quotes_m1=n,h1=close(after+60) if n>=48 else np.nan)
        records.append(rec)
    q=pd.DataFrame(records).set_index('monday')
    q.to_csv(grid)
    return q


def run(asset,events):
    q=get_grid(asset)
    sources=' '.join(PACKAGE+repo+'/zip/'+sha for repo,sha in HIST.items() if repo.startswith(asset))
    audit(asset+' Monday quote',q.mon,sources,'15:00 SG' if asset=='Gold' else '14:30 NY',
          'proxy_'+asset,'alternate calendar, complete years through 2025 only')
    def pct(b,a):
        return 100*(b/a-1)
    cols=['week','month','ma50','ma200','rv','y2w','y2m','net','change','pctile']
    if asset=='Gold':
        w=MW
        state=pd.read_csv(OUT/'t01_asia.csv',parse_dates=['monday']).query("asset=='Gold'").set_index('monday')
        q['asia']=pct(q.mon,q.fri)
        q['first_hour']=pct(q.end,q.start)
        q['later_hour']=pct(q.end_later,q.start_later)
        extra={}
    else:
        w=WINDOWS
        state=pd.read_csv(OUT/'t01_oil.csv',parse_dates=['monday']).query("asset==@asset").set_index('monday')
        q['open_pct']=pct(q['first'],q.fri)
        q['h1_pct']=pct(q.h1,q.fri).where(q.open_pct.notna())
        q['mon_pct']=pct(q.mon,q.fri).where(q.h1_pct.notna())
        q['tue_pct']=pct(q.tue,q.fri).where(q.mon_pct.notna())
        for t in ('h1','mon','tue'):
            q['kept_'+t]=100*q[t+'_pct']/q.open_pct.replace(0,np.nan)
        sign=np.sign(q.open_pct)
        diff=sign*(q.h1-q['first'])
        give=(sign*(q['first']-q.mon)).clip(lower=0)
        q['wait']=(diff>give+1e-9).astype(float).where(q.kept_mon.notna())
        q['half_tue_quote']=q.kept_tue.ge(50-1e-8).astype(float).where(q.kept_tue.notna())
        cols+=['confirmed','cut','ovx','dec']
        extra={'within 5 min of Sun 18 NY':q.delay_min.le(5),'later start':q.delay_min.gt(5),
               'OVX high':state.ovx.gt(1),'OVX low':state.ovx.le(1),'Dec 18–31':state.dec}
        for key in ('confirmed','cut'):
            for v in ('yes','no','unknown'):
                extra[key+' '+v]=state[key].eq(v)
    q=q.join(state[cols])
    q['asset']=asset+' quotes'
    ev=q[q.index.isin(events.index)].copy()
    extra={k:v.reindex(ev.index).fillna(False) for k,v in extra.items()}
    st=splits(ev,q,w,asset+' quotes',extra)
    print(asset,st[st.split=='all'][['metric','n','above','median','base_n','base_above','base_median']].round(3).to_string(index=False),flush=True)
    return ev,st



def note(s):
    f=s.set_index(['asset','metric','split'])
    def display(a,k,hits=False,key='all'):
        r=f.loc[(a+' quotes',k,key)]
        if not r.n:return '—'
        if hits:return f'{r.above:,}/{r.n:,} · {r.base_above:,}/{r.base_n:,}'
        return f"{r['median']:+.2f} ({r.n}) · {r.base_median:+.2f} ({r.base_n})"
    lines=['# Weekend quote check | a second clock for oil and gold','',
           'The 2005–25 archive supplies one-minute screen quotes. Exchange, contract and roll history are unverified. Keep this comparison separate from the futures [settlement study](t01_tables.md). A first quote can be much later than the actual first trade. The coverage split matters especially for Brent.','',
           '## Oil','',
           'All changes are from Friday 14:30 New York. The open is the first quote in the Sunday 18:00–22:00 NY range. H1 is exactly 60 minutes after that quote. Monday and Tuesday use 14:30 NY. Each path needs the intermediate endpoints. Nonzero gaps use the same signed retention and waiting definitions as the hourly study. A cost is recorded when the extension over the opening hour exceeds the positive amount given back by Monday 14:30.','',
           'Median % (n) on report weekends · same figure for all usable weekends. The second table gives medians of signed gap retention and counts for waiting.','',
           '| Market | Open | H1 | Monday | Tuesday |','|---|---:|---:|---:|---:|']
    for a in SYMS:
        lines.append('| '+a+' | '+' | '.join(display(a,k) for k in ['open_pct','h1_pct','mon_pct','tue_pct'])+' |')
    lines+=['','| Market | % left H1 | % left Mon | % left Tue | Waiting cost more | At least half left Tue |',
            '|---|---:|---:|---:|---:|---:|']
    for a in SYMS:
        lines.append('| '+a+' | '+' | '.join(display(a,k) for k in ['kept_h1','kept_mon','kept_tue'])+' | '+
                     ' | '.join(display(a,k,True) for k in ['wait','half_tue_quote'])+' |')
    lines+=['',
            'The 16 Sep 2019 Brent quote series starts Monday 00:00 UTC, two hours after Sunday 18:00 NY. Its first quote is $68.776. EIA reports an ICE opening print of $71.57 and a fall to $67 within 23 minutes. This is why a delayed series cannot reconstruct the actual auction. The individual 15 Sep WTI minute file returned HTTP 503 during source checks. Its whole weekend opening comparison is excluded.',
            '', '## Gold','',
            'XAUUSD quote check on the archive’s UTC clock. Before 2025 the archive frequently starts at 01:05 UTC on Monday, after 08:00–09:00 Singapore. The later interval is a separate hour. THIN for n ≤ 10.','',
            '| Window in Singapore time | Higher · all | Median % (n) · all |','|---|---:|---:|']
    for k,desc in [('asia','Fri 15:00 to Mon 15:00'),('first_hour','Mon 08:00 to 09:00'),('later_hour','Mon 09:05 to 10:05')]:
        lines.append('| '+desc+' | '+display('Gold',k,True)+' | '+display('Gold',k)+' |')
    lines+=['','## Evidence and clocks','',
            '- [Event marks](t01_quote_marks.csv) include the first UTC quote, delay versus 18:00 NY and number of observed minutes for oil. No quote more than two minutes old at an endpoint. A quoted hour requires at least 48 minute bars with positive tick counts and open and close inside the range. No missing calendar day is rolled forward. Paths stay within one calendar year.',
            '- [Splits and directional chances](t01_quote_splits.csv) attach the corresponding pre-event futures state and separate reported confirmation and flow. Their broad base uses all observed quote weekends, including weekends with no report. The dedicated futures [settlement study](t01_tables.md) has the comparable large-gap bases.',
            '- Every extraction ends by December 2025 to keep the check historical. [Observed end dates](../data/market_dates.csv) and [file hashes](../data/source_receipts.csv).','']
    for repo,sha in HIST.items():
        lines+=['- ['+repo+'](https://github.com/parshant65-lang/'+repo+'/tree/'+sha+')']
    (OUT/'t01_quotes.md').write_text('\n'.join(lines)+'\n')


def main():
    events=pd.read_csv(ROOT/'data/oil_events.csv',parse_dates=['monday']).set_index('monday')
    ev,stats=zip(*(run(a,events) for a in ['Brent','WTI','Gold']))
    save(pd.concat(ev),OUT/'t01_quote_marks.csv',True)
    save(pd.concat(stats),OUT/'t01_quote_splits.csv')
    note(pd.concat(stats))


if __name__=='__main__':
    main()
