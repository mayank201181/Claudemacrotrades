"""Public mainland futures and producer equities. Use trading dates, not night-bar starts."""
from functools import lru_cache
from pathlib import Path
import json
import re
import urllib.request
import zipfile

import pandas as pd

from clocks import csi, nyclose
from common import ROOT, CUT, audit, yahoo

WORK = ROOT / '.cache' / 't02'
OLD = 'https://raw.githubusercontent.com/bukame/db_future_day_web/845952ec9e952ebf3637d3435ee2ec6b53b9cefd/origin.zip'
MAIN = 'https://raw.githubusercontent.com/liuyan122/cn-market-history/b5b1076d96ead1634c3290612aba16ff29a6dfed/futures/'
FUT = {
    'Rebar': ('SHFE_rb', 'S'), 'Aluminium': ('SHFE_al', 'A'),
    'Thermal coal': ('CZCE_ZC', 'C'), 'Coking coal': ('DCE_jm', 'C'),
    'Polysilicon': ('GFEX_ps', 'P'), 'Lithium carbonate': ('GFEX_lc', 'L')
}
EQUITY = {
    'Baoshan': ('600019.SS', 'S'), 'Chalco': ('601600.SS', 'A'),
    'Shenhua': ('601088.SS', 'C'), 'Tongwei': ('600438.SS', 'P'),
    'LONGi': ('601012.SS', 'P'), 'Ganfeng': ('002460.SZ', 'L'),
    'CATL': ('300750.SZ', 'B')
}


def source(name, url):
    WORK.mkdir(parents=True, exist_ok=True)
    p = WORK / name
    if not p.exists():
        with urllib.request.urlopen(url, timeout=110) as r:
            p.write_bytes(r.read())
    return p


@lru_cache(None)
def historical():
    """Pre-2016 backfill, liquid outright with highest closing OI per product/date."""
    rows = []
    with zipfile.ZipFile(source('oldf.zip', OLD)) as z:
        for n in z.namelist():
            if not n.endswith('.csv'):
                continue
            key = Path(n).stem
            if re.fullmatch('czc201[2-6]', key):
                for line in z.read(n).decode('gb18030').replace(',', '').splitlines():
                    f = [v.strip() for v in line.split('|')]
                    if len(f)>11 and re.fullmatch(r'(ZC|TC)\d{3}', f[1]):
                        rows.append(('CZCE_ZC',f[0].replace('-',''),f[1],f[6],f[10],f[11]))
            elif re.fullmatch(r'(dce|shf)_201[2-6]\d{4}',key):
                text = z.read(n).decode('gb18030')
                date = key[-8:]
                if key.startswith('dce'):
                    for line in text.replace(',', '').splitlines():
                        f = line.split()
                        if len(f)>11 and f[0] in ('焦煤','铁矿石') and f[1].isdigit():
                            rows.append(('DCE_jm' if f[0]=='焦煤' else 'DCE_i',date,f[1],f[5],f[10],f[11]))
                else:
                    for f in json.loads(text)['o_curinstrument']:
                        product = f['PRODUCTID'].strip().split('_')[0]
                        month = str(f['DELIVERYMONTH']).strip()
                        if product in ('al','rb','cu') and month.isdigit():
                            rows.append(('SHFE_'+product,date,month,f['CLOSEPRICE'],f['VOLUME'],f['OPENINTEREST']))
    q = pd.DataFrame(rows,columns=['product','date','month','close','volume','oi'])
    q.date = pd.to_datetime(q.date,format='%Y%m%d')
    for c in ['close','oi','volume']:
        q[c] = pd.to_numeric(q[c],errors='coerce')
    q = q.loc[(q.volume>0)&(q.close>0)&(q.oi>0)].sort_values(['oi','volume','month'])
    return q.drop_duplicates(['product','date'],keep='last').pivot(index='date',columns='product',values='close')


def futures(asset, code):
    f = 'KQ_m_'+code+'.86400.csv'
    url = MAIN + f
    x = pd.read_csv(source('cn-market-history-'+f, url))
    x = x.loc[x.datetime>0]
    x.index = pd.to_datetime(x.datetime.astype('int64'), unit='ns', utc=True).dt.tz_convert('Asia/Shanghai').dt.tz_localize(None)
    assert (x.index.normalize()==x.index).all() and x.index.is_unique
    s = x.close.where((x.volume>0) & (x.close>0)).loc[:CUT]
    note = 'KQ.m main contract close, zero-volume marks suppressed'
    src = url
    if not code.startswith('GFEX'):
        b = historical()[code]
        delta = (b-s).dropna()
        note += f'. Old exchange archive to 2016-01-04 by highest open interest. 2016 overlap {len(delta)}, identical {int((delta.abs()<1e-6).sum())}.'
        s = pd.concat([b.loc[b.index<s.index[0]],s],verify_integrity=True)
        src = OLD+' then '+url
    s = s.reindex(csi().loc[s.first_valid_index():].index)
    audit(asset,s,src,'China exchange trading date close','t02_'+code,note)
    return s


def assets():
    yield 'CSI 300', '*', csi()
    yield 'AUDUSD', '*', nyclose('AUDUSD')
    for asset, (code,sector) in FUT.items():
        yield asset,sector,futures(asset, code)
    for asset, (ticker,sector) in EQUITY.items():
        bars = yahoo(ticker)
        s = bars.close.where((bars.volume>0)&(bars.close>0))
        s = s.reindex(csi().loc[max(pd.Timestamp('2013-01-01'),s.first_valid_index()):].index)
        audit(asset,s,bars.attrs['url'],'China session close','t02_'+ticker,'Yahoo close, positive volume only')
        yield asset,sector,s


if __name__=='__main__':
    for k,sector,s in assets():
        print(k,sector,s.first_valid_index(),s.last_valid_index(),s.isna().sum(),s.loc['2026-12-22':].tolist(),flush=True)
