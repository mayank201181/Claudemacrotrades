"""Fetch the public, dated inputs for the volatility scan. No raw series are committed."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from functools import lru_cache
import re

import exchange_calendars as xc
import holidays
import numpy as np
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import build_opener, Request, HTTPRedirectHandler

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
WORK = BASE / '.cache' / 't03'
WORK.mkdir(parents=True, exist_ok=True)
CUT = '2026-12-28'
RAW = "https://raw.githubusercontent.com/"
PULSE = "DarshitSarda/Global_Macro_Pulse/72e82880e2f2bcba8a46f4c1befe9dff2f46251a/volatility/"
BRIEF = "max19890121/chris-investment-brief/bd5c7e795309f22d92e4b12a04d037cea90c66a2/data/history/"
OAS_OLD = ("IE7374-MachineLearningOperations/StockPricePrediction/4958892d15f66a3e020ba15cb464de12079b69f1/"
           "pipeline/airflow/dags/data/FRED_Variables/BAMLH0A0HYM2.csv")
OAS_NEW = "bpdulog/econ-dashboard/6d3008856ecbd8d8095f2dab55e3b1843b7f49fd/data/fred-snapshot.json"
TICKERS = dict(SPX="^GSPC", NKY="^N225", KOSPI="^KS11", VIX="^VIX", MOVE="^MOVE", DXY="DX-Y.NYB")
START = int(pd.Timestamp('1988-01-01',tz='UTC').timestamp())
STOP = int(pd.Timestamp(CUT,tz='UTC').timestamp()) + 86400
URL = {k: 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(t, safe='') +
       f'?interval=1d&period1={START}&period2={STOP}' for k,t in TICKERS.items()}
URL.update({f"{k}_named": RAW + PULSE + k + "_Index.xlsx" for k in ['MOVE','VIX']})
URL.update({d: RAW + BRIEF + d + '.json' for d in ['2026-10-09','2026-11-06','2026-11-13','2026-12-14']})
URL.update(HY_old=RAW+OAS_OLD, HY_recent=RAW+OAS_NEW,
           NKY_daily='https://indexes.nikkei.co.jp/en/nkave/archives/data?list=daily')


KR_DAILY = RAW + "FinanceData/fdr_krx_data_cache/8c32e4e852faca06e4247bc88b684e002ac6b162/data/index/krx_index_1001/"
URL.update({day: KR_DAILY+day+".csv" for day in ("2026-06-29", "2026-07-17")})


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(key):
    url=URL[key]
    path=WORK/key
    meta=WORK/(key+'.receipt')
    if path.exists() and meta.exists():
        receipt=json.loads(meta.read_bytes())
        if receipt['url']==url:
            assert receipt['sha256']==sha256(path.read_bytes()).hexdigest()
            return path.read_bytes()
    req=Request(url, headers={'User-Agent':'Mozilla/5.0', 'Accept':'*/*'})
    with build_opener(NoRedirect).open(req, timeout=45) as r:
        assert r.status == 200
        raw=r.read()
    path.write_bytes(raw)
    meta.write_text(json.dumps(dict(url=url, fetched_utc=datetime.now(timezone.utc).isoformat(),
                                    sha256=sha256(raw).hexdigest())))
    return raw


def fetch(key):
    try:
        b=get(key)
        print(key,len(b),flush=True)
    except Exception as exc:
        print(key,exc,flush=True)


@lru_cache(None)
def yahoo(k):
    j=json.loads(get(k))['chart']['result'][0]
    assert j['meta']['symbol']==TICKERS[k]
    tz=j['meta']['exchangeTimezoneName']
    ts=pd.to_datetime(j['timestamp'],unit='s',utc=True).tz_convert(tz)
    x=pd.DataFrame(j['indicators']['quote'][0],index=ts.tz_localize(None).normalize())
    x=x.loc[:CUT]
    assert x.index.is_unique
    return x


@lru_cache(None)
def named(k):
    raw=get(k+'_named')
    src=pd.read_excel(BytesIO(raw),header=None)
    assert src.iat[0,1]==k+' Index'
    start=src.index[src[0].eq('Date')][0]
    assert src.iat[start,1]=='PX_LAST'
    z=src.iloc[start+1:,:2].infer_objects().set_index(0)[1]
    z.index=pd.to_datetime(z.index)
    assert z.index.is_unique
    return pd.to_numeric(z).sort_index().loc[:CUT]


@lru_cache(None)
def grid(code):
    begin = '1997-01-01' if code == 'XTKS' else '1990-01-01'
    cal = xc.get_calendar(code, start=begin, end='2027-01-31')
    days=cal.sessions[cal.sessions <= CUT]
    if code=="XKRX":
        closure=pd.Timestamp("2026-07-17")
        assert holidays.KR(years=[2026]).get(closure.date())=="제헌절"
        assert pd.read_csv(BytesIO(get("2026-07-17"))).empty
        days=days.difference(pd.DatetimeIndex([closure]))
    return days


def checked_panel():
    """Check identities against named workbooks and independent recent MOVE observations."""
    dates=grid('XNYS')
    panel=pd.DataFrame({k:yahoo(k).close.reindex(dates) for k in ['VIX','MOVE','SPX','DXY']})
    assert not panel[['VIX','SPX']].isna().any().any()
    checks=[]
    for k in ['VIX','MOVE']:
        z=named(k).reindex(dates)
        diff=(z-panel[k]).abs().dropna()
        good=diff.le(.05).sum()
        assert len(diff)>5000 and good/len(diff)>.99
        checks.append(f"{k} workbook {good:,}/{len(diff):,} within 0.05 points ({diff.index[0].date()} to {diff.index[-1].date()})")
    fresh={}
    for key in URL:
        if URL[key].startswith(RAW+BRIEF):
            row=json.loads(get(key))['move_history']
            assert row['status']=='VERIFIED' and 'ICE BofAML MOVE' in row['source']
            for d,v in zip(row['dates'],row['values'],strict=True):
                assert d<=key and fresh.setdefault(d,v)==v
    fresh=pd.Series(fresh).sort_index()
    fresh.index=pd.to_datetime(fresh.index)
    diff=(panel.MOVE-fresh).abs().dropna()
    assert len(diff)>=50 and diff.max()<=.05
    checks.append(f"Recent named MOVE {len(diff)}/{len(diff)} within 0.05 ({diff.index[0].date()} to {diff.index[-1].date()})")
    through=named('MOVE').last_valid_index()
    panel.loc[:through,'MOVE']=named('MOVE').reindex(dates).loc[:through]
    # A historical MOVE "flat bar" is frequently a valid published level, not an OHLC candle.
    panel['VIX']=panel.VIX.round(2)
    panel['MOVE']=panel.MOVE.round(4)
    return panel,checks


def regional():
    """Calendarize before computing any change. Supplement blanks only from an identified observation."""
    out={}
    for k,code in [('NKY','XTKS'),('KOSPI','XKRX')]:
        x=yahoo(k)
        grid_k=grid(code)
        valid=x.close.mask(x.high.eq(x.low) & x.volume.eq(0))
        z=valid.reindex(grid_k[grid_k>=x.index.min()]).round(2)
        if k=="KOSPI":
            alt=pd.read_csv(BytesIO(get("2026-06-29")),parse_dates=["Date"]).set_index("Date").Close
            assert len(alt)==1 and alt.at[pd.Timestamp("2026-06-29")]==8394.65
            z=z.fillna(alt)
        if pd.isna(z.loc[CUT]):
            if k=='NKY':
                html=get('NKY_daily').decode('utf-8')
                fields=re.sub(r'<[^>]+>', ' ',html).split()
                if 'Dec/28/2026' in fields:
                    i=fields.index('Dec/28/2026')
                    z.loc[CUT]=float(fields[i+4].replace(',',''))
            if k=='KOSPI':
                meta=json.loads(get(k))['chart']['result'][0]['meta']
                t=pd.to_datetime(meta['regularMarketTime'],unit='s',utc=True).tz_convert('Asia/Seoul')
                if str(t.date())==CUT and (t.hour,t.minute)>=(15,30):
                    z.loc[CUT]=meta['regularMarketPrice']
        out[k]=z
    return out


def credit():
    old=pd.read_csv(BytesIO(get('HY_old')),na_values='.',index_col='DATE')['BAMLH0A0HYM2']
    new=json.loads(get('HY_recent'))
    assert 'FRED' in new['source']
    new=pd.DataFrame(new['series']['BAMLH0A0HYM2']).set_index('d').v
    diff=(old-new).abs().dropna()
    assert len(diff)>100 and diff.max()<=.01
    hy=pd.concat([old[old.index<new.index.min()],new],verify_integrity=True).sort_index()
    hy.index=pd.to_datetime(hy.index)
    return (100*hy.reindex(grid('XNYS'))).round(3)


def screen(panel):
    """Freeze all definitions and date lists WITHOUT forward data. No post hoc additions."""
    # Require both a full 63-session low window for today and yesterday and six bond marks.
    # Treat absence anywhere in the ten-session de-duplication history as unknown.
    v,m=panel.VIX,panel.MOVE
    low=v.le(v.rolling(63).min())
    jump=m.ge(1.05*m.shift(1))
    week=m.ge(1.05*m.shift(5))
    eligible=v.rolling(64).count().eq(64) & m.rolling(6).count().eq(6)
    eligible=eligible.rolling(11).sum().eq(11)
    filters={'Low':low, 'M1':jump, 'M5':week, 'Both1':low & jump, 'Both5':low & week,
             'Prior1':low.shift(1,fill_value=False) & jump}
    starts=pd.DataFrame(index=panel.index)
    for tag,flag in filters.items():
        starts[tag]=flag & eligible & flag.shift().rolling(10).sum().eq(0)
    years=panel.index.year
    audit=pd.DataFrame({'US_days':panel.SPX.groupby(years).size(),
                        'VIX_missing':v.isna().groupby(years).sum(),
                        'MOVE_missing':m.isna().groupby(years).sum(),
                        'eligible':eligible.groupby(years).sum()})
    raw=pd.DataFrame(filters)
    for k in filters:
        audit[k+'_raw']=(raw[k]&eligible).groupby(years).sum()
        audit[k+'_starts']=starts[k].groupby(years).sum()
    audit.index.name='calendar_year'
    assert (audit.eligible>150).all()
    for k in starts:
        assert (np.diff(np.flatnonzero(starts[k]))>10).all()
    return eligible,starts,audit


def inventory():
    panel,checks=checked_panel()
    eligible,starts,audit=screen(panel)
    audit.to_csv(BASE/'t03_inventory.csv')
    cases=starts[starts.any(axis=1)].astype('int8')
    cases.index.name='US_anchor'
    cases.to_csv(BASE/'t03_dates.csv')
    return panel,eligible,starts,checks


if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,URL))
    panel,eligible,starts,checks=inventory()
    print(checks, starts.sum())
    print('Calendar gaps, by year and series')
    print(pd.read_csv(BASE/'t03_inventory.csv').to_string(index=False))
    print(starts.loc[starts[['Both1','Both5','Prior1']].any(axis=1)].to_string())
    for k,s in {**regional(),'HY':credit()}.items():
        print(k,s.loc['2026-12-22':CUT])
