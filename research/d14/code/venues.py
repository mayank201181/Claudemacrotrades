"""Audit blank rows against the venue calendars before making monthly panels.

No calendars are used to replace prices or erase positive observations.
The US cash calendar is a limited session proxy for US-settled futures.
"""
from pathlib import Path
import json
import pandas as pd
import exchange_calendars as exchange
from common import ROOT, yahoo, CUT

EQUITY = {'^GSPC':'XNYS','^IXIC':'XNYS','^NDX':'XNYS','^DJI':'XNYS','^RUT':'XNYS',
          '^GSPTSE':'XTSE','^BVSP':'BVMF','^FTSE':'XLON','^GDAXI':'XETR','^FCHI':'XPAR',
          '^STOXX50E':'XPAR','^SSMI':'XSWX','^N225':'XTKS','^HSI':'XHKG','000001.SS':'XSHG',
          '^KS11':'XKRX','^TWII':'XTAI','^NSEI':'XBOM','^AXJO':'XASX','^STI':'XSES','^JKSE':'XIDX'}
FUTURES = 'CL=F BZ=F NG=F HO=F GC=F SI=F HG=F PL=F ZC=F ZS=F ZM=F ZW=F KC=F SB=F CT=F ZT=F ZF=F ZN=F ZB=F'.split()


def run():
    calendars={}
    rows=[]
    for symbol,venue in {**EQUITY,**{k:'XNYS' for k in FUTURES},'DX-Y.NYB':'XNYS'}.items():
        if venue not in calendars:
            for y in [1989,1990,1993,1997,2000,2005,2010]:
                try:
                    start=f'{y}-01-01'
                    cal=exchange.get_calendar(venue,start=start,end='2026-12-25')
                    grid=pd.bdate_range(start,CUT)
                    calendars[venue]=grid.difference(cal.sessions)
                    break
                except ValueError:
                    continue
        if venue not in calendars:
            print(venue,'no calendar used',flush=True)
            continue
        try:
            x=yahoo(symbol).close
        except (ValueError,KeyError):
            print('no history',symbol)
            continue
        for d in x.index[x.isna() & x.index.isin(calendars[venue])]:
            rows.append(dict(ticker=symbol,date=d.date(),calendar=venue,
                             version=exchange.__version__,proxy=symbol not in EQUITY))
    t=pd.DataFrame(rows)
    t.to_csv(ROOT/'tables'/'12_closures.csv',index=False)
    print(t.groupby('ticker').size().to_dict())


if __name__=='__main__':
    run()
