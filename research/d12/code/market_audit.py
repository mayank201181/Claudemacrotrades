"""Cross-check the shared marks. The per-topic ledgers retain instrument-specific clocks."""
from hashlib import file_digest
import json
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from common import CHECK, us
from sources import CACHE, OUTPUT, TABLES, verify


def write_receipts():
    purposes = {
        'h15.zip': 'Fed H.15 constant maturity history',
        'tsy2026.csv': 'Treasury par yields, 2026',
        'back.zip': 'CFTC TFF pre-release-history file, subject to backfill date',
        'dxy_ref0.csv': 'DXY missing 2016 dates',
        'dxy_ref4.csv': 'DXY independent 2016 check',
        'AFRP_DXY_1h.csv': 'Yahoo DX-Y.NYB hourly, archived 2024 prefix',
        'CSI300.parquet': 'CSI 300 Baostock daily through 24 Dec',
        'wires.zip': 'Dated public headline metadata, T1 and T2',
        'ff.csv': 'ForexFactoryScraper survey history, T7',
        'tv.json': 'Pre-release survey snapshot, T3',
        'tv_current.json': 'Dated calendars, T3 and T7',
    }
    for p in CACHE.glob('*.meta'):
        name=p.name[:-5]
        if name.startswith('OANDA_'):
            purposes[name]='17:00 NY FX candles, stamp at open'
        elif name.startswith(('tff20','financial_lf')):
            purposes[name]='CFTC financial futures, futures only'
        elif name.startswith('t8_') and name!='t8_SPX_1h.csv':
            purposes[name]='T7 and T8 intraday data or source description'
        elif name.endswith('.json') and '_1d_1996-' in name:
            purposes[name]='Yahoo exchange-date bar, historical control or final price'
        elif name.startswith(('USDCNH=X_', 'THB=X_', 'DX-Y.NYB_', '^GSPC_5m_', '^TNX_5m_')):
            purposes[name]='Yahoo timestamped bar, date in named market clock'
    rows=[]
    for name, purpose in sorted(purposes.items()):
        r=json.loads((CACHE/(name+'.meta')).read_text())
        assert r['file']==name
        u=urlsplit(r['url'])
        assert u.scheme=='https' and not u.username and not u.password
        with (CACHE/name).open('rb') as src:
            assert r['sha256']==file_digest(src,'sha256').hexdigest()
        rows.append(dict(**r,purpose=purpose))
    pd.DataFrame(rows).to_csv(TABLES/'market_sources.csv',index=False)


def marks():
    # Each file below was built only after its local holiday, blank and endpoint checks.
    rows=[]
    days=[d.date().isoformat() for d in CHECK]
    def add(key, values, last, attribution, clock, note=''):
        assert len(values)==4 and all(pd.notna(x) and np.isfinite(float(x)) for x in values[:3]),key
        assert last in days[2:]
        assert (last==days[-1])==pd.notna(pd.to_numeric(values[-1],errors='coerce')),key
        rows.append(dict(series=key,through=last,clock=clock,**dict(zip(days,values)),
                         note=note,source_table=attribution))
    def read(path):
        q=pd.read_csv(TABLES/path,index_col=0,dtype=str,keep_default_na=False)
        assert list(q.index)==days
        return q
    a,b,c,d,e=[read(f) for f in ['t1_tail.csv','t2_marks.csv','t3_tail.csv','t4_tail.csv','t5_tail.csv']]
    assert np.allclose(a.CSI300.astype(float),d.CSI300.astype(float))
    for k in ['CGB2','CGB10','CGB30','CSI300','USDCNH']:
        last=days[-2] if k=='USDCNH' else days[-1]
        add(k,a[k].tolist(),last,'t1_tail.csv','17:00 New York' if k=='USDCNH' else
            'ChinaBond daily, %' if k.startswith('CGB') else 'Shanghai 15:00',
            '25 Dec has no completed 17:00 bar' if k=='USDCNH' else '')
    for k in b:
        add('JGB '+k,b[k].tolist(),days[2],'t2_marks.csv','Tokyo 15:00, % or pp',
            '25 Dec curve unpublished, latest mark stale by 1 Tokyo trading day')
    # The last daily candle is a non-trading indication, not an observed closing reaction.
    h=c.USDTHB_17NY.tolist()
    add('USDTHB',h[:3]+['frozen'],'2026-12-24','t3_tail.csv','17:00 New York',
        '25 Dec 34.02 unchanged since 05:10 NY. First hour valid, 17:00 withheld')
    for k,values in us().items():
        s=values.reindex(CHECK)
        for check in ({'2y':[c.US2Y_pct,d['US 2y (%)'],e.US2y_pct],'DXY':[c.DXY_daily]}.get(k,[])):
            assert np.allclose(check.iloc[:3].astype(float),s.iloc[:3])
        for event in [7,8]:
            obs=pd.read_csv(TABLES/f't{event}_check.csv')
            obs=obs[(obs.asset==k)&(obs.source=='daily')].set_index('day')
            assert list(obs.index)==days and np.allclose(obs.close,s,equal_nan=True)
        add('US '+k if k.endswith('y') else k,s.iloc[:3].tolist()+['closed'],days[2],
            't8_check.csv','Treasury CMT, %' if k.endswith('y') else 'Yahoo daily close')
    for k in ['HSCEI close','HSCEI open','FXI','KWEB','SOX','USDCNH 16 HKT']:
        last=days[-1] if k.endswith('HKT') else days[-2]
        add(k,d[k].tolist(),last,'t4_tail.csv','Hong Kong local' if k.startswith(('HSCEI','USD')) else
            'US cash close','Mid-session indication, separate from 17 NY' if k.endswith('HKT') else '')
    for k in ['Nifty','USDINR','EURINR','EURUSD','NSDL_net_equity_cr','FII_provisional_cash_cr']:
        clock='ECB reference' if k.startswith(('EUR','USD')) else 'NSE close' if k=='Nifty' else 'Indian report date, INR crore'
        add(k,e[k].tolist()[:3]+['closed or no report'],days[2],'t5_tail.csv',clock)
    f=pd.read_csv(TABLES/'t6_tail.csv',index_col=0,dtype=str)
    assert np.allclose(f.loc['BZ=F',days[:3]].astype(float),e.Brent.iloc[:3].astype(float))
    for name,r in f.iterrows():
        add(name,r[days].tolist(),r['end'],'t6_tail.csv','Yahoo exchange-date close')
    result=pd.DataFrame(rows)
    assert result.series.is_unique
    result.to_csv(TABLES/'market_checks.csv',index=False)
    print('22–25 December',len(result),'series')

    tape=pd.read_csv(OUTPUT/'positions.csv', dtype={'code':str})
    tail=tape.groupby('asset',sort=False).tail(1).copy()
    current=tail.asset.ne('USDCNH')
    assert tail.loc[current,'released'].eq('2026-12-23').all() and current.sum()==4
    tail['status']=np.where(current,'available 23 Dec 2026','stale, excluded')
    tail.to_csv(TABLES/'tff_latest.csv',index=False,float_format='%.6f')


if __name__=='__main__':
    verify()
    write_receipts()
    marks()
