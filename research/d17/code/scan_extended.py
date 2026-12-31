"""Supplementary histories for the Europe scan, separate from the main clocks."""
from functools import lru_cache
from pathlib import Path
import json
import re
from zipfile import ZipFile
import numpy as np
import pandas as pd
from common import AUDIT, CACHE, D, END, calendar, fetch
from scan_inputs import europe, fx, source

OMX = 'https://raw.githubusercontent.com/albhen/Various/80e2d9ad46de92d0b235ba9dedf78d529f0f2eb7/'
MAN = 'https://raw.githubusercontent.com/mdsunivie/HARNet/3b2832f163ec52cab2435163e82f2e816ae348c9/data/MAN_data.csv'


@lru_cache(None)
def noon(pair):
    # Dated mid-day prices as return marks only. The data release comes later.
    key = {'USDSEK':'RXI_N.B.SD','EURUSD':'RXI$US_N.B.EU'}[pair]
    xml = ZipFile(source('h10.zip')).read('H10_data.xml').decode()
    body = xml.split('SERIES_NAME="'+key+'"')[1].split('SERIES_NAME=')[0]
    obs = re.findall(r'OBS_STATUS="([^"]+)" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',body)
    y = pd.Series({pd.Timestamp(d):float(v) if status=='A' and float(v)>0 else np.nan
                   for status,v,d in obs if d>='1999-01-01'}).sort_index()
    return y.reindex(pd.bdate_range('1999-01-04',END)).rename(pair+'_noon').rename_axis('date')


def sek():
    return pd.concat([noon('USDSEK').loc[:'2004'], fx('USDSEK')]).rename('USDSEK')


@lru_cache(None)
def earlier(sym):
    if sym=='^OMX':
        p = fetch('omxs30_history.xlsx',OMX+'OMXS30data.xlsx')
        doc = fetch('omxs30_readme.txt',OMX+'README.md')
        assert 'SE0000337842' in doc.read_text()
        data = pd.read_excel(p,index_col=0,parse_dates=True).iloc[:,:3].sort_index()
        data.columns = ['high','low','close']
        data = data[['close']].copy()
    elif sym=='^STOXX50E':
        data = pd.read_csv(fetch('oxford_man.csv',MAN))
        data = data[data.Symbol.eq('.STOXX50E')].copy()
        data.index = pd.to_datetime(data.date.str[:10])
        data = data.loc[data.nobs>10,['open_price','close_price']]
        data.columns = ['open','close']
    else:
        raise KeyError(sym)
    assert data.index.is_unique and data.index.is_monotonic_increasing
    return data.where(data.gt(0)).rename_axis('date')


@lru_cache(None)
def extended(sym):
    x = europe(sym).copy()
    if sym not in {'^OMX','^STOXX50E'}:
        return x
    prior = earlier(sym)
    grid = calendar('XSTO' if sym=='^OMX' else 'XSWX')
    hist = prior.index[prior.index<x.index[0]]
    days = grid[(grid>=hist.min()) & (grid<x.index[0])].union(hist).union(x.index)
    out = x.reindex(days)
    take = out.close.isna() & prior.close.reindex(days).notna()
    out.loc[take,prior.columns] = prior.reindex(days).loc[take,prior.columns]
    pd.testing.assert_series_equal(out.close.reindex(x.dropna(subset=['close']).index),
        x.close.dropna(),check_names=False,check_freq=False,check_exact=True)
    return out.rename_axis('date')


def audit():
    spans,patches,obs = [],[],[]
    for sym in ['^OMX','^STOXX50E']:
        x = europe(sym)
        alt = earlier(sym)
        gap = (alt.close/x.close-1).abs().dropna()*10000
        out = extended(sym)
        fill = x.close.isna() & alt.close.reindex(x.index).notna()
        for day in x.index[fill]:
            patches.append(dict(symbol=sym,date=day,check='supplement gap fill',abs_bp=np.nan))
        for day in gap[gap>50].index:
            patches.append(dict(symbol=sym,date=day,check='overlap difference >50 bp, primary retained',abs_bp=gap.loc[day]))
        spans.append(dict(symbol=sym,first=out.close.first_valid_index(),last=out.close.last_valid_index(),
                          n=out.close.count(),primary_first=x.close.first_valid_index(),from_secondary=(out.index<x.index[0]).sum(),
                          missing=out.close.isna().sum(),secondary_first=alt.index[0],secondary_last=alt.index[-1],
                          overlap=len(gap),abs_bp_p50=gap.median(),abs_bp_p95=gap.quantile(.95),max_abs_bp=gap.max(),
                          primary_gaps_filled=fill.sum()))
        for day in AUDIT:
            obs.append(dict(series=sym,date=day,status='primary at cut' if day in x.index else 'closed'))
    for pair in ['USDSEK','EURUSD']:
        y = noon(pair)
        spans.append(dict(symbol=y.name,first=y.first_valid_index(),last=y.last_valid_index(),
                          n=y.count(),missing=y.isna().sum()))
        for day in AUDIT:
            status = 'observed' if pd.notna(y.get(day)) else (
                'weekend' if day.weekday()>4 else 'no print or publication pending')
            obs.append(dict(series=y.name,date=day,status=status))
    paths = ['h10.zip','omxs30_history.xlsx','omxs30_readme.txt','oxford_man.csv','qhs_USDSEK.qhs4']
    q = fetch('qhs_USDSEK.qhs4','https://raw.githubusercontent.com/LimiNode/fxcm_history_quotes/'
              'b9664f7fa5ca3c2918efd5cb0fbc8edaf6e12f67/storage/USDSEK.qhs4')
    out = D/'cases'
    pd.DataFrame([json.loads((CACHE/(p+'.meta')).read_text()) for p in paths]).to_csv(
        out/'europe_sources.csv',index=False)
    pd.DataFrame(spans).to_csv(out/'europe_history.csv',index=False,float_format='%.7f')
    pd.DataFrame(patches).to_csv(out/'europe_exceptions.csv',index=False,float_format='%.6f')
    pd.DataFrame(obs).to_csv(out/'europe_audit.csv',index=False)
    print(pd.DataFrame(spans).to_string(index=False))


if __name__=='__main__':
    audit()
