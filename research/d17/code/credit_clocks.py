"""Check the last six margin balance observations against independently dated archives.

A publication bound is sufficient to order two releases. It does not establish
FINRA's precise publication stamp. This script never edits the tested panels.
"""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from zipfile import ZipFile
from pathlib import Path
import json
import re

import exchange_calendars as xc
from lxml import html
import numpy as np
import pandas as pd

from common import CACHE, D, END, NY, READ, daily, fetch

C = D/'cases'
RAW = 'https://raw.githubusercontent.com/'
API = 'https://api.github.com/repos/'
REPOS = [('Moopheus1/US-Market-Shock-Monitor','data/margin.json'),
         ('sgdividends/finra-margin-tracker','data/finra_margin/margin_debt_history.csv')]
EXTRA = 'henrypeng2025/us-market-monitor'
EXTRA_ID = 'e30442ca2d461e05a906a0d03075178ae26e0b1f'


def inventory(k):
    repo,path = REPOS[k]
    url = API+repo+'/commits?'+urlencode(dict(path=path,per_page=100,until='2026-12-30T23:59:59Z'))
    commits = json.loads(fetch(f'finra_changes{k}.json',url).read_bytes())
    return [(k,r['sha'],r['commit']['committer']['date']) for r in commits]


def snapshot(args):
    k,sha,stamp = args
    repo,path = REPOS[k]
    url = RAW+repo+'/'+sha+'/'+path
    key = ('t03_nov_early.json' if sha.startswith('8205f8ce') else
           'credit_'+sha[:8]+Path(path).suffix)
    file = fetch(key,url)
    if k==0:
        a = pd.DataFrame(json.loads(file.read_bytes())['observations'])
        x = a.set_index('date').value
    else:
        a = pd.read_csv(file)
        x = a.set_index(a.columns[0]).debit_balances_musd
    x.index = x.index.str[:7]
    assert x.index.is_unique
    month = x.index.max()
    ref = pd.read_csv(C/'t03_inputs.csv',index_col='month').debit_usd_mn
    assert x.index.isin(ref.index).all() and month in ref.index
    diff = x-ref.reindex(x.index)
    assert diff.loc[month]==0 and diff.notna().all()
    return dict(month=month,repo=repo,archive_time_utc=stamp,debit_usd_mn=x.loc[month],
                comparable_months=len(x),different_months=(diff!=0).sum(),
                commit=sha,source=url)


def schedule(day):
    d = pd.Timestamp(day)
    url = 'https://www.federalreserve.gov/newsevents/'+d.strftime('%Y-%B').lower()+'.htm'
    name = 'debt_gov_'+d.strftime('%b').lower()+'.html'
    h = ' '.join(html.fromstring(fetch(name,url).read_bytes()).text_content().split())
    assert f'1:00 p.m. H.6 - Money Stock Measures {d.day}' in h
    return (d+pd.Timedelta(hours=13)).tz_localize(NY).tz_convert('UTC'),url


def manual():
    d = json.loads(fetch('cr_proof_57.json',API+EXTRA+'/commits/'+EXTRA_ID).read_bytes())
    f = fetch('t03_nov_commit.csv',RAW+EXTRA+'/'+EXTRA_ID+'/data/manual/finra_margin.csv')
    manual = pd.read_csv(f,index_col='month').loc['2026-11']
    assert d['commit']['verification']['verified']
    recorded = d['commit']['verification']['verified_at']
    assert manual.debit_musd==1360714 and pd.Timestamp(recorded)<pd.Timestamp('2026-12-16T00:00Z')
    assert manual.entered_utc==d['commit']['committer']['date']
    path = 'data/finra_margin/raw/margin-statistics_2026-12-21.xlsx'
    key = '95f8ad151d11198037f014b56220197c4dcfc9e0'
    wb = fetch('t03_nov_wb.xlsx',RAW+REPOS[1][0]+'/'+key+'/'+path)
    x = pd.read_excel(wb,index_col=0).iloc[:,0].sort_index()
    ref = pd.read_csv(C/'t03_inputs.csv',index_col='month').debit_usd_mn
    assert ref.equals(x)
    with ZipFile(wb) as z:
        stamp, = re.findall(r'<dcterms:modified.*?>([0-9TZ:-]+)<',z.read('docProps/core.xml').decode())
    pd.DataFrame([dict(month='2026-11',manual_entry_utc=manual.entered_utc,verified_at_utc=recorded,
                       manual_commit=EXTRA_ID,debit_usd_mn=manual.debit_musd,workbook_modified_utc=stamp,
                       matches=len(x),first=x.index.min(),last=x.index.max())]).to_csv(
                           C/'credit_latest_check.csv',index=False)


def main():
    manual()
    with ThreadPoolExecutor(4) as pool:
        a = pd.DataFrame(pool.map(snapshot,inventory(0)+inventory(1))).sort_values(['month','archive_time_utc'])
    assert len(a)==12
    a.to_csv(C/'credit_snapshots.csv',index=False)
    q = pd.read_csv(C/'t03_monthly.csv').query("mode_id=='archive_21d' and month>='2026-06'")
    output = []
    for row in q.itertuples():
        times = pd.to_datetime(a.loc[a.month==row.month,'archive_time_utc'],utc=True)
        release,url = schedule(row.h6_release)
        assert len(times)==2 and times.max()<release and row.h6_release==row.entry
        period_end = pd.Period(row.month,freq='M').end_time.normalize()
        output.append(dict(month=row.month,first_snapshot_utc=times.min().isoformat(),
            later_snapshot_utc=times.max().isoformat(),h6_scheduled_utc=release.isoformat(),h6_source=url,
            first_snapshot_lag_days=(times.min().tz_convert(NY).tz_localize(None).normalize()-period_end).days,
            h6_lag_days=(pd.Timestamp(row.h6_release)-period_end).days,entry_at_close=row.entry,
            spx_entry=row.entry_spx,ratio_dd_pct=row.ratio_dd_pct,cross10=row.ratio_10))
    table = pd.DataFrame(output)
    table.to_csv(C/'credit_release_bounds.csv',index=False)
    px = daily('^GSPC').close
    start = pd.Timestamp(table.entry_at_close.iloc[-1])
    cal = xc.get_calendar('XNYS',start='2026-12-01',end='2028-01-31').sessions
    assert px.loc[start:END].notna().all() and np.isclose(px[start],table.spx_entry.iloc[-1])
    turn = pd.Timestamp('2026-12-31')
    n = cal.get_loc(turn)-cal.get_loc(start)
    paths = []
    for h in [5,21,63,126,252]:
        date = cal[cal.get_loc(start)+h]
        steps = [(start,turn),(turn,date)] if h>n else [(start,date)]
        for leg,(t,u) in enumerate(steps,1):
            known = u<=END
            paths.append(dict(signal=start,h=h,leg=leg,start=t,end=u,sessions=cal.get_loc(u)-cal.get_loc(t),
                status='known' if known else 'pending',spx_start=px.get(t),spx_end=px.get(u),
                gross_pct=100*(px[u]/px[t]-1) if known else None))
    pd.DataFrame(paths).to_csv(C/'credit_live_clock.csv',index=False,float_format='%.8f')
    sources = [json.loads((CACHE/(k+'.meta')).read_text()) for k in sorted(READ)
               if k.startswith(('finra_changes','cr_proof','credit_','t03_nov_', 'debt_gov_'))]
    pd.DataFrame(sources).to_csv(C/'credit_clock_sources.csv',index=False)
    print(table.drop(columns='h6_source').to_string(index=False))
    print('Snapshot differences',a.different_months.sum(),'Scheduled sessions through year-end',n)
    print(pd.DataFrame(paths).to_string(index=False))


if __name__=='__main__':
    main()
