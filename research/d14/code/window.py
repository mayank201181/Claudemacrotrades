"""Calendar cross-checks on the frozen announcements and 26 December public snapshot."""
import csv
import hashlib
import io
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from common import gitfile,INPUTS,ROOT

D=ROOT/'tables'
SG=ZoneInfo('Asia/Singapore')
NY=ZoneInfo('America/New_York')
FIRST='2026-12-28'
LAST='2027-01-29'


def table(key):
    with (D/(key+'.csv')).open(newline='') as src:
        return list(csv.DictReader(src))


def slots():
    raw=gitfile(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')
    rec=next(x for x in table('01_sources') if x['file']=='tv.csv')
    assert hashlib.sha256(raw).hexdigest()==rec['sha256']
    names={'Initial Jobless Claims','Continuing Jobless Claims','USDA Soybean Net Export Sales',
           'USDA Corn Net Export Sales','Balance of Trade','PPI MoM','Philadelphia Fed Manufacturing Index',
           'Non Farm Payrolls','Inflation Rate MoM'}
    schedule=[]
    def add(dt,title,source,record):
        stamp=lambda z:dt.astimezone(z).strftime('%Y-%m-%d %H:%M')
        schedule.append(dict(ny=stamp(NY),sgt=stamp(SG),event=title,source=source,id=record))
    for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        if FIRST<=r['date'][:10]<=LAST and r['title'] in names:
            add(datetime.fromisoformat(r['date']),r['title'],'01_sources tv.csv',r['id'])
    for x in table('09_schedule'):
        if not x['cut_et']:
            continue
        dt=datetime.fromisoformat(x['date']+' '+x['cut_et']).replace(tzinfo=NY)
        assert dt.astimezone(SG).strftime('%Y-%m-%d %H:%M')==x['cut_sgt']
        add(dt,x['asset']+' competitive cutoff','09_schedule',x['notice'])
    for x in table('08_calendar'):
        if FIRST<=x['date']<=LAST and x['scheduled_only']=='True':
            dt=datetime.fromisoformat(x['date']+' '+x['fed_et']).replace(tzinfo=NY)
            add(dt,'FOMC minutes','08_calendar',x['clock_url'])
    claim_dates=[x['ny'][:10] for x in schedule if x['event']=='Initial Jobless Claims']
    assert claim_dates==['2026-12-31','2027-01-07','2027-01-14','2027-01-21']
    return sorted(schedule,key=lambda x:x['ny'])


def closes():
    off={x['date'] for x in table('05_closures')}
    out=[]
    for start,horizons in [('2026-12-23',[5,10]),('2026-12-24',[5,10,20]),
                           ('2026-12-31',[1,2,3,5,19,20])]:
        d=date.fromisoformat(start)
        dec=0
        for h in range(1,max(horizons)+1):
            d+=timedelta(days=1)
            while d.weekday()>=5 or d.isoformat() in off:
                d+=timedelta(days=1)
            if d.year==2026:
                dec=h
            if h in horizons:
                out.append(dict(start=start,us_sessions=h,dec_sessions=dec,
                                dec_end='2026-12-31',jan_or_later_sessions=h-dec,end=d,
                                through_jan29=d.isoformat()<=LAST))
    assert out[-1]['end']==date(2027,2,1)
    return out


if __name__=='__main__':
    for label,rows in [('window_clocks',slots()),('window_us_closes',closes())]:
        with (D/(label+'.csv')).open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
