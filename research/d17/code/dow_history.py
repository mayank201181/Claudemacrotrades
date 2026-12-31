"""Earlier daily Dow closes for the frozen transfer. No proxies for historical highs."""
import json
import pandas as pd
from common import D, CACHE, daily, fetch

R = 'https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/'


def dow_close(raw):
    p = fetch('history_DJIA.csv', R+'csv/stevedata/DJIA.csv')
    ref = fetch('history_DJIA.html', R+'doc/stevedata/DJIA.html')
    assert 'Pinnacle Systems' in ref.read_text()
    x = pd.read_csv(p,parse_dates=['date']).set_index('date').value
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    same = (x-raw.close).dropna().abs()
    assert len(same)==8033 and same.max()<.00001
    early = x.loc['1927-12-30':'1991-12-31']
    cal = daily('^GSPC').loc[early.index[0]:'1991-12-31'].index
    assert cal.isin(early.index).all()
    extra = early.index.difference(cal)
    assert (extra.weekday==5).all()
    return pd.concat([early.to_frame('close'),raw]).reindex(columns=raw.columns)


def evidence():
    raw = daily('^DJI')
    full = dow_close(raw)
    x = pd.read_csv(CACHE/'history_DJIA.csv',parse_dates=['date']).set_index('date').value
    diff = (x-raw.close).dropna().abs()
    result = [dict(series='Dow date overlap',first=diff.index[0],last=diff.index[-1],
                   n=len(diff),max_gap_points=diff.max(),non_flat=None)]
    sat = full.index[full.index.weekday==5]
    result.append(dict(series='Dow historical Saturdays',first=sat[0],last=sat[-1],n=len(sat)))
    files = ['history_DJIA.csv','history_DJIA.html']
    for data in ['gt/sp500.csv','openintro/sp500_1950_2018.csv']:
        name = 'history_'+data.split('/')[-1]
        files.append(name)
        path = fetch(name,R+'csv/'+data)
        a = pd.read_csv(path,index_col=1,parse_dates=True).sort_index().loc['1950':'1961']
        a.columns = a.columns.str.lower()
        assert not (a.high>a.low).any()
        result.append(dict(series=data+' high/low check',first=a.index[0],last=a.index[-1],
                           n=len(a),non_flat=int((a.high>a.low).sum())))
    pd.DataFrame(result).to_csv(D/'cases/dow_history.csv',index=False)
    pd.DataFrame([json.loads((CACHE/(f+'.meta')).read_text()) for f in files]).to_csv(
        D/'cases/dow_sources.csv',index=False)


if __name__=='__main__':
    evidence()
