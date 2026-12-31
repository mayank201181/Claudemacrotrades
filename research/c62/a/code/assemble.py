"""Run in a scratch directory with the four prepared source groups. Argument is the target panel directory."""
import pandas as pd, numpy as np, exchange_calendars as xc
import sys, hashlib, datetime, gzip
from pathlib import Path
from functools import lru_cache
# Mappings adapted from technicals.data. Calendars only for coverage diagnostics.
calendars=dict(SPX='XNYS',NDX='XNYS',RTY='XNYS',ASX200='XASX',HSI='XHKG',N225='XTKS',TAIEX='XTAI',STI='XSES',FTSE='XLON',DAX='XETR',NIFTY='XBOM',KOSPI='XKRX')
@lru_cache(None)
def dates(key):
    return xc.get_calendar(key,start='2000-01-01',end='2026-12-31').sessions
def assemble(target,trial=False):
    parts=['indices','rates','commodities']+([] if trial else ['fx'])
    bars=pd.concat([pd.read_csv(k+'.csv') for k in parts],ignore_index=True).sort_values(['market','date'])
    meta=pd.concat([pd.read_csv(k+'meta.csv',keep_default_na=False) for k in parts]).set_index('market')
    assert set(meta.index)==set(bars.market) and (trial or len(meta)==53)
    assert not bars.duplicated(['market','date']).any()
    assert not bars.isna().any().any()
    assert bars.date.between('2000-01-01','2026-12-31').all()
    assert bars.basis.isin(['close','high_low']).all()
    assert (bars.low<=bars[['open','close']].min(axis=1)).all() and (bars.high>=bars[['open','close']].max(axis=1)).all()
    assert (bars[bars.basis=='close'].eval('high==low')).all()
    report=[]
    for m,g in bars.groupby('market'):
        d=pd.DatetimeIndex(g.date)
        b=pd.bdate_range(d[0],d[-1])
        cal=calendars.get(m,'weekdays')
        try:
            exp=dates(cal) if cal!='weekdays' else b
            exp=exp[(exp>=d[0])&(exp<=d[-1])]
        except (KeyError,ValueError):
            cal='weekdays';exp=b
        gap=d.to_series().diff().dt.days
        warn=meta.at[m,'warnings']
        if cal=='weekdays': warn+=' Missing count includes weekday holidays.'
        report.append([m,g['class'].iloc[0],meta.at[m,'source'],g.date.iloc[0],g.date.iloc[-1],len(g),len(exp.difference(d)),cal,len(b.difference(d)),int(gap.max()),sum(g.basis=='high_low'),sum(g.basis=='close'),' | '.join(g.clock.unique()),warn])
    report=pd.DataFrame(report,columns='market class source first last sessions sessions_missing calendar weekday_gaps max_gap_days high_low close_only clock warnings'.split())
    print(report.drop(columns=['warnings','source','clock']).to_string(index=False),flush=True)
    target.mkdir(parents=True,exist_ok=True)
    f=target/'bars.csv.gz';meta=target/'coverage.csv'
    with gzip.GzipFile(filename='',mode='wb',fileobj=f.open('wb'),mtime=0,compresslevel=7) as gz:
        bars.to_csv(gz,index=False,float_format='%.10g')
    report.to_csv(meta,index=False)
    r=pd.read_csv(f)
    assert len(r)==len(bars) and np.allclose(r.close,bars.close,rtol=1e-9)
    receipt=f"""C62 panel | 31 Dec 2026, 08:44 UTC cut | {len(report)} markets | {len(bars)} sessions
Observed dates, variable publication lag and source tails. Inspect coverage.csv and row clocks.
FX as quoted, yields in PERCENT (multiply differences by 100 for bp), index points, physical cash/spot commodities.
basis=close repeats the fixing as OHLC. No forward fills. Restart on gaps over 30 calendar days.
W-FRI. Use last closed Friday week including Friday at its close. Short weeks enter by next week.
sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}  bars.csv.gz
sha256 {hashlib.sha256(meta.read_bytes()).hexdigest()}  coverage.csv
"""
    size=f.stat().st_size+meta.stat().st_size+len(receipt.encode())
    print(receipt,size)
    assert size<7000000
    if not trial:(target/'READY.txt').write_text(receipt)
if __name__=='__main__':assemble(Path(sys.argv[1]),'--trial' in sys.argv)
