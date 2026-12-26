"""Calendar-gated TFF, adapted from D11 markets.positions and C12 tff.py."""
import sys
from datetime import date
import pandas as pd
from sources import C12, CACHE, OUTPUT, prepare
prepare()
sys.path.insert(0,str(C12))
import tff

CONTRACTS={'2y':'042601','10y':'043602','DXY':'098662','SPX':'13874A','USDCNH':'082744'}
EXTRA={date(2026,12,16):date(2026,12,18),date(2026,12,21):date(2026,12,23)}


def build():
    tff.CACHE=CACHE
    panel=tff.archives(True)
    tff.publication_dates(panel,True,False)
    tff.LAST=max(EXTRA)
    tff.MARKETS.update(CONTRACTS)
    all_reports={}
    for f in sorted(CACHE.glob('tff20*.zip')):
        all_reports.update(tff.annual(f))
    all_reports.update({k:v for k,v in tff.annual(CACHE/'back.zip').items() if k[0]<tff.FIRST})
    assert all(all_reports[k]==v for k,v in panel.items())
    del tff.MARKETS['USDCNH']
    for d,release in EXTRA.items():
        assert tff.weekly(CACHE/f'financial_lf{d:%m%d%y}.htm',d,all_reports)==release
    clock=pd.read_csv(C12/'tff_calendar.csv',index_col=0)
    out=[]
    for asset,code in CONTRACTS.items():
        tape=[]
        for (d,c),(long,short,_) in sorted(all_reports.items()):
            if code!=c:
                continue
            if d<tff.FIRST:
                release=tff.BACKFILL
            elif d in EXTRA:
                release=EXTRA[d]
            else:
                field='usable_dxy_ny' if asset=='DXY' else 'usable_ny'
                if d==date(2019,3,26) and asset in ('10y','SPX'):
                    field='updated'  # revised April 3
                release=date.fromisoformat(clock.at[d.isoformat(),field])
            tape.append((pd.Timestamp(d),pd.Timestamp(release),long-short))
        data=pd.DataFrame(tape,columns=['report','released','net']).set_index('report')
        for r in sorted(data.released.unique()):
            public=data[data.released<=r]
            d=public.index[-1]
            if public.released.iloc[-1]!=r or d.date()<tff.FIRST:
                continue
            pool=public[public.index>d-pd.DateOffset(years=3)]
            if d.date()>=date(2026,12,16):
                pool=pool[pool.index!=pd.Timestamp('2026-12-14')]
            nets=pool.net.tolist()
            delta=nets[-1]-nets[-2] if len(nets)>1 and 4<=(d-pool.index[-2]).days<=10 else None
            out.append(dict(asset=asset,code=code,report=d,released=r,lev=nets[-1],
                levpct=tff.percentile(nets),levchg=delta))
    x=pd.DataFrame(out)
    assert x.report.lt(x.released).all() and not x.duplicated(['asset','released']).any()
    x.to_csv(OUTPUT/'positions.csv',index=False)
    print(x.groupby('asset').agg({'released':['min','max','size']}))
    print(x.groupby('asset').tail(1))


if __name__=='__main__':
    build()
