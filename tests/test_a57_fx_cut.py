"""A57-011: a 17:00 New York FX session whose quotes stopped early is not stamped with the cut (marketpack and scanner)."""
import sys, datetime as dt
import os
R = os.path.join(os.path.dirname(__file__), "..", "scripts")
sys.path.insert(0, os.path.join(R, "marketpack")); sys.path.insert(0, os.path.join(R, "scanner"))
import marketpack as mp, scanner as sc
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
def hours(day, last_hour):  # session dated `day` (weekday): bars from prior 17:00 NY to last_hour NY
    start=dt.datetime(day.year,day.month,day.day,17,tzinfo=NY)-dt.timedelta(days=1)
    out=[]; t=start
    while t.hour!=last_hour or t.date()!=day:
        out.append(t.timestamp()); t+=dt.timedelta(hours=1)
    out.append(t.timestamp()); return out
days=[dt.date(2026,12,d) for d in (1,2,3,4,7,8,9,10,11)]
rows=[]
for d in days: rows+= [(t,1,1,1,1.0,0) for t in hours(d, 16 if d.day!=11 else 8)]
def test_a57_011_partial_session():
    now=dt.datetime(2026,12,12,3,tzinfo=dt.timezone.utc).timestamp()
    done,_,_=mp.fx_ny_sessions(rows,now); assert done[-1]==dt.date(2026,12,10), done[-1]
    s=sc.fx_ny_sessions([r[:5] for r in rows],now); assert s[-1][0]=='2026-12-10', s[-1]
    rows2=[r for r in rows]; rows2+= [(t,1,1,1,1.0,0) for t in hours(dt.date(2026,12,11),16)[-8:]]
    done,_,_=mp.fx_ny_sessions(sorted(rows2),now); assert done[-1]==dt.date(2026,12,11)
    # onshore pair that always stops at 02:00 NY keeps its close
    rows3=[]
    for d in days: rows3+= [(t,1,1,1,1.0,0) for t in hours(d, 2)]
    done,_,_=mp.fx_ny_sessions(rows3,now); assert done[-1]==dt.date(2026,12,11)
    
