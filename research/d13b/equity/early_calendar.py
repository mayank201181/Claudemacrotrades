"""One additional check on pre-1995 *available* closes, independent of grading.

Keep D13's twenty index names, six-name floor, seven-day formation ages and
maximum gaps. Replace the Nikkei months by full publisher records, then take
reported closes, without interpolation or using outcomes to select members.
"""
import json
import re
import numpy as np
import pandas as pd

from baskets import make, basket, counts
from calendar_recheck import audit
from sources import CACHE, ROOT, EQUITY, URLS, acquire
import panel


def nikkei(raw):
    # Even perfect coverage leaves at most five instruments before 1988.
    # For 1988–94 we need two prior Decembers and Jan/Feb outcomes. Include
    # Nov 1990 to provide bar 20 where December 1990 had only 19 sessions.
    keys = ([(y,12) for y in range(1986,1994)] +
            [(y,m) for y in range(1988,1995) for m in (1,2)] + [(1990,11)])
    parts, receipts = [], []
    for y,m in keys:
        key = f'nikkei_{y}_{m}.html'
        URLS[key] = f'https://indexes.nikkei.co.jp/en/nkave/statistics/dataload?list=daily&year={y}&month={m}'
        p = acquire(key)
        assert p
        cells = re.findall(r'<td>([^<]+)</td>',p.read_text())
        assert len(cells)%5==0 and len(cells)>=90
        z = pd.DataFrame(np.array(cells).reshape(-1,5),columns=['day','open','high','low','close'])
        z.index = pd.to_datetime(z.pop('day'),format='%b/%d/%Y')
        assert (z.index.month==m).all() and (z.index.year==y).all()
        z = z[['high','low','close']].replace(',','',regex=True).astype(float)
        valid = (z.low>0) & (z.high>z.low) & (z.low<=z.close) & (z.high>=z.close)
        z.loc[~valid,['high','low']] = np.nan
        parts.append(z)
        receipts.append(json.loads((CACHE/(key+'.metadata')).read_text()))
    panel.export(pd.DataFrame(receipts),'early_sources')
    keep = ~raw.index.strftime('%Y-%m').isin([f'{y}-{m:02d}' for y,m in keys])
    return pd.concat([raw.loc[keep]]+parts,verify_integrity=True).sort_index()


def blanks(row, original):
    s = original[row.asset].close
    a = s.loc[row.start:pd.Timestamp(row.year-2,12,31)]
    b = s.loc[row.last_dec:(row.end20 if pd.notna(row.end20) else pd.Timestamp(row.year,2,28))]
    revised = pd.concat([a,b])
    return ' / '.join(revised[revised.isna()].index.strftime('%Y-%m-%d'))


def contested(group, asset, date, raw, label):
    # Hold all other legs fixed. Treating the disputed blank as an additional
    # session can change the twentieth close. Never manufacture a price.
    y = group.year.iloc[0]
    other = group[(group.side!='middle') & (group.asset!=asset)]
    leg = group[group.asset==asset].iloc[0]
    rec = dict(sample=label,year=y,asset=asset,side=leg.side,date=date)
    if leg.side=='middle':
        return rec
    assert leg.side=='best' and np.isfinite(other.ret20).all()
    k = len(group)//3
    required = other[other.side=='worst'].ret20.sum()-other[other.side=='best'].ret20.sum()
    s = raw[asset].close.loc[leg.last_dec:].iloc[:22]
    assert s.loc[date:date].isna().sum()==1 and s.isna().sum()==1
    rec.update(critical_close_for_tie=s.iloc[0]*(1+required/100),
               if_closed_exit=s.index[21], if_closed_close=s.iloc[21],
               if_closed_pp=(100*(s.iloc[21]/s.iloc[0]-1)-required)/k,
               if_open_exit=s.index[20], if_open_close=s.iloc[20],
               if_open_pp=(100*(s.iloc[20]/s.iloc[0]-1)-required)/k)
    return rec


def run():
    hol = panel.calendars()
    raw = {a:panel.tape(s,c,hol) for a,(s,c) in EQUITY.items()}
    feed = raw.copy()
    feed['Nikkei 225'] = nikkei(feed['Nikkei 225'])
    x = {a:t.dropna(subset=['close']) for a,t in feed.items()}
    old = pd.read_csv(ROOT/'members.csv',parse_dates=['start','last_dec','end20'])
    old = old[(old.test=='local') & (old.year<1995)]
    rows = make(x,range(1972,1995),'early available')
    rows = rows[rows.universe>=6].copy()
    assert rows.year.min()>=1988
    rows['empty_dates_on_primary_tape'] = [blanks(r,raw) for r in rows.itertuples()]
    panel.export(rows,'early_members')
    # All years reaching six names already have D13-style DXY marks.
    dollar = pd.read_csv(ROOT/'dollar.csv',index_col='year').gap50
    dxy = panel.tape('DX-Y.NYB','XNYS',hol).close.dropna()
    sample = basket(rows).join(dollar)
    paths = []
    for year, item in sample.iterrows():
        prior = dxy.loc[:f'{year-1}-12-31'].tail(50)
        assert len(prior)==50 and np.isclose(prior.iloc[-1]-prior.mean(),item.gap50,atol=1e-6)
        obj = audit(year,rows[rows.year==year],x)
        if np.isfinite(item.spread):
            assert np.isclose(obj['path20'],item.spread,atol=1e-6)
        paths.append(obj)
    events = sample.join(pd.DataFrame(paths,index=sample.index))
    panel.export(events.reset_index(),'early_events')
    checks = []
    for label, panel_rows in [('original',old),('available',rows)]:
        for y,asset,date in [(1990,'Straits Times','1990-01-29'),(1994,'Jakarta','1994-01-10')]:
            checks.append(contested(panel_rows[panel_rows.year==y],asset,date,raw,label))
    panel.export(pd.DataFrame(checks),'early_disputed')
    report = pd.DataFrame([dict(version='original',**counts(basket(old).join(dollar))),
                           dict(version='available',**counts(sample))])
    panel.export(report,'early_counts')
    print(report.to_string(index=False))
    print(events[['universe','spread','gap50','last_exit']].to_string())
    print(pd.DataFrame(checks).to_string(index=False))


if __name__ == '__main__':
    run()
