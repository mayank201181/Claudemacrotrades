"""D12.5 · Matched Nifty dates, reference FX, report-date equity flows and December Brent."""
from datetime import date
from dateutil.easter import easter
from io import BytesIO
import json
import exchange_calendars as xc
import numpy as np
import pandas as pd

from common import CHECK, US_END, us, yahoo
from sources import CODE, TABLES, fetch, previous
from t6_inputs import github

RECEIPTS = pd.read_csv(CODE/'t5_sources.csv').set_index('file')


def source(name):
    name = 't5_' + name
    r = RECEIPTS.loc[name]
    pin = r.sha256 if r.url.startswith('https://raw.githubusercontent.com/') else None
    return fetch(name, r.url, pin)


def save(data, name):
    data.to_csv(TABLES/f't5_{name}.csv', index=False, float_format='%.7f', date_format='%Y-%m-%d')


def nifty():
    """NSE mirror includes weekend sessions. Check every available Yahoo close, not just the tail."""
    old = pd.read_csv(source('nse_official.csv'), index_col='Date', parse_dates=['Date'])
    info = json.loads(source('manifest.json').read_text())
    assert old['Index Name'].eq('NIFTY 50').all() and info['consolidated_duplicate_date_count'] == 0
    assert old.index.max() == pd.Timestamp(info['final_last_date']) == pd.Timestamp('2026-10-30')
    old = old.Close.loc['1999':]
    tape = pd.read_csv(source('latest.csv'), index_col='date', parse_dates=['date'])
    new = tape[tape.key.eq('Nifty 50')].close
    common = old.loc['2026':]
    # Keep the 1 February budget session. The second archive omits it.
    assert common.index.difference(new.index).tolist()==[pd.Timestamp('2026-02-01')]
    overlap = new.loc[:common.index.max()]
    assert overlap.equals(common.loc[overlap.index])
    data = pd.concat([old, new.loc['2026-11':]]).rename('Nifty')
    assert data.index.is_unique and data.index.is_monotonic_increasing and data.notna().all()
    assert data.index.max() == US_END and data.at['2026-11-08'] == 24986.40
    assert data.at['2024-01-20'] == 21571.80
    # Yahoo labels the exchange date. Its seven residual empty dates are absent from the NSE tape.
    compare = yahoo('^NSEI').close.round(2)
    observed = compare[compare.notna()]
    assert observed.index.isin(data.index).all() and observed.eq(data.loc[observed.index]).all()
    assert compare.reindex(CHECK[:3]).notna().all() and CHECK[3] not in compare.index
    grid = data.loc[compare.index.min():].index.union(compare.index)
    extra = grid.difference(observed.index)
    review = pd.DataFrame({'date':extra, 'NSE_close':data.reindex(extra).values,
                           'Yahoo':np.where(extra.isin(compare.index),'blank','absent')})
    review['used'] = np.where(review.NSE_close.notna(), 'NSE mirror', 'no NSE session')
    assert len(review) == 54 and review.NSE_close.notna().sum() == 47
    assert (review.Yahoo.eq('blank') & review.NSE_close.notna()).sum() == 24
    # Independent Mumbai venue cross-check only. Do not replace actual NSE dates,
    # including special weekend sessions, with a calendar template.
    xbom = xc.get_calendar('XBOM', start='2001-01-01', end=US_END)
    review['XBOM_session'] = review.date.isin(xbom.sessions)
    assert not review.loc[review.NSE_close.isna(),'XBOM_session'].any()
    for y in range(2002,2027):
        january=xbom.sessions[(xbom.sessions.year==y) & (xbom.sessions.month==1)]
        assert january.difference(data.index).empty
    save(review, 'sessions')
    return data


def reference():
    """One fixing convention throughout. Test all expected TARGET publishing dates."""
    f = pd.read_csv(source('ecb.csv'), parse_dates=['TIME_PERIOD'])
    assert set(f.OBS_STATUS) == {'H','A'} and f.OBS_STATUS.eq('H').equals(f.OBS_VALUE.isna())
    assert f.TITLE_COMPL.str.contains('2.15 pm').all()
    q = f.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE').loc['2000-01-13':]
    assert q.USD.isna().equals(q.INR.isna())
    closed = [pd.Timestamp('2001-12-31')]
    for yr in range(2000,2027):
        sun = pd.Timestamp(easter(yr))
        closed += [pd.Timestamp(date(yr,m,d)) for m,d in ((1,1),(5,1),(12,25),(12,26))]
        closed += [sun-pd.Timedelta(days=2), sun+pd.Timedelta(days=1)]
    expected = pd.bdate_range('2000-01-13',CHECK[-1]).difference(closed)
    assert expected.equals(q.index[q.USD.notna()])
    q = q.reindex(expected)
    return q.assign(USDINR=q.INR/q.USD).rename(columns={'INR':'EURINR','USD':'EURUSD'})


def brent():
    """No mixed history inside any single December return."""
    early = pd.read_csv(previous('early.csv','t07_sources'),parse_dates=['Date'],
                        index_col='Date', date_format='%m/%d/%Y').Price.sort_index()
    archive = pd.read_csv(BytesIO(github('curve', 'data/raw/Brent(CO).csv')), usecols=[0,1],
                          parse_dates=['Date'],date_format='%d/%m/%Y',index_col='Date').CO1
    current = yahoo('BZ=F').close.round(2)
    all_px = pd.concat([early.loc['2001':'2004'], archive[(archive.index.year >= 2005) & (archive.index.year <= 2025)],
                        current.loc['2026-11':]])
    assert all_px.index.is_unique and all_px.index.is_monotonic_increasing
    assert current.index.max() == US_END
    out = []
    for yr in range(2001,2027):
        nov = all_px.loc[f'{yr}-11']
        dec = all_px.loc[f'{yr}-12']
        assert nov.notna().all() and dec.notna().all()
        assert nov.index[-1] == pd.bdate_range(f'{yr}-11-01',f'{yr}-11-30')[-1]
        cutoff = pd.bdate_range(f'{yr}-12-01',f'{yr}-12-31')[-1] if yr < 2026 else US_END
        assert dec.index[-1] == cutoff
        out.append([yr,nov.index[-1],nov.iloc[-1],dec.index[-1],dec.iloc[-1],
                    100*(dec.iloc[-1]/nov.iloc[-1]-1)])
    df = pd.DataFrame(out, columns=['dec_year','brent_start','brent_start_px','brent_end',
                                     'brent_end_px','brent_pct']).set_index('dec_year')
    return df, current


def flows():
    """Preserve and reconcile conflicts instead of filling earlier unknowns with zeros."""
    monthly = json.loads(source('fpi_yearly_monthly.json').read_text())
    assert monthly['source'] == 'NSDL Yearwise.aspx (Calendar Year)'
    m = pd.Series({int(y):row['equity'] for y,tab in monthly['years'].items()
                   for row in tab['months'] if row['month']=='December'}, name='monthly_mirror_cr')
    assert list(m.index)==list(range(2005,2026))
    assert 'NSDL' in source('daily.md').read_text()
    day = pd.read_csv(source('daily.csv'), index_col='report_date', parse_dates=['report_date'])
    assert np.allclose(day.buy_cr-day.sell_cr,day.net_cr,atol=1e-6,rtol=0)
    assert day.index.is_unique and day.index.is_monotonic_increasing and day.index.max()==US_END
    # Check the actual last report date, not just the timestamp of the export.
    other = pd.read_csv(source('nsdl_actual.csv'),index_col='date',parse_dates=['date'])
    other = other[(other.category=='Equity') & (other.route=='Sub-total')]
    last = other.index.max()
    assert last==pd.Timestamp('2026-12-22') and len(other)==1382
    assert other.net_rs_crore.equals(day.net_cr.loc[other.index.min():last])
    mo = pd.read_csv(source('nsdl_month_totals.csv'))
    mo = mo[(mo.category=='Equity') & (mo.route=='Sub-total')].set_index('month')
    monthly_check = day.net_cr.loc[:last].groupby(lambda d:d.strftime('%Y-%m')).sum().round(2)
    assert len(mo)==69 and mo.net_rs_crore.equals(monthly_check.loc[mo.index])
    dec = day[day.index.month==12]
    annual = dec.groupby(dec.index.year)
    t = pd.DataFrame(index=pd.Index(range(2001,2027),name='dec_year'))
    t['monthly_mirror_cr'] = m
    t['daily_sum_cr'] = annual.net_cr.sum().round(2)
    t['exchange_only_cr'] = annual.net_exchange_cr.sum().round(2)
    t['report_count'] = annual.size().astype('Int64')
    t['last_report'] = annual.apply(lambda x:x.index.max())
    confirm = mo[mo.index.str.endswith('-12')].net_rs_crore
    confirm.index = confirm.index.str[:4].astype(int)
    t['second_export_cr'] = confirm
    t['second_export_end'] = t.last_report.where(t.second_export_cr.notna())
    t.loc[2026,'second_export_end'] = last
    t['used_cr'] = t.daily_sum_cr.combine_first(m)
    t['basis'] = np.select([t.index<2005,t.index<2017,t.index<2026],
                           ['unknown','monthly mirror','reported daily sum'],'partial daily sum')
    diff = (t.monthly_mirror_cr - t.daily_sum_cr).abs().gt(.5)
    assert list(t.index[diff])==[2021,2024]
    t['conflict_gt_half_cr'] = diff.where(t.monthly_mirror_cr.notna() & t.daily_sum_cr.notna())
    # Cash figures only explain the current premise and never set a historical bucket.
    cash = pd.DataFrame(json.loads(source('history.json').read_text()))
    cash.index = pd.to_datetime(cash.date,format='%d-%b-%Y')
    cash = cash.sort_index().loc['2026-12']
    assert cash.fii_net.notna().all()
    assert list(cash.index[cash.fii_buy.isna()])==[pd.Timestamp('2026-12-08')]
    assert (cash.fii_buy-cash.fii_sell-cash.fii_net).abs().max()<1e-6
    cash = cash.fii_net
    cross = pd.read_csv(source('provisional.csv'),index_col='date',parse_dates=['date'])
    cross = cross[cross.investor.eq('FII')].net_rs_crore
    assert len(cross)==2 and cash.reindex(cross.index).equals(cross)
    assert cash.index.equals(day.loc['2026-12'].index) and len(cash)==18
    assert t.at[2026,'used_cr']==31958.37 and round(cash.sum(),2)==-4664.71
    t.loc[2026,'provisional_cash_cr'] = round(cash.sum(),2)
    save(t.reset_index(),'flows')
    return t.used_cr, day.net_cr, cash


def inputs():
    px = nifty()
    rates = reference()
    b, live = brent()
    flow, daily, cash = flows()
    assert px.loc['2026-12'].index.equals(cash.index)
    q = pd.DataFrame({'Nifty':px,'USDINR':rates.USDINR,'EURINR':rates.EURINR,
                      'EURUSD':rates.EURUSD,'US2y_pct':us()['2y'],'Brent':live,
                      'NSDL_net_equity_cr':daily,'FII_provisional_cash_cr':cash}).reindex(CHECK)
    assert q.iloc[:3].notna().all().all() and q.iloc[3].isna().all()
    q['status'] = ['observed']*3 + ['closed or no report']
    save(q.rename_axis('date').reset_index(),'tail')
    return {'Nifty':px,'USDINR':rates.USDINR},b,flow
