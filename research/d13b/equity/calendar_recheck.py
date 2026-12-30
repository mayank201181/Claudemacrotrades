"""Sensitivity only. Reconstruct selected missing sessions without changing the frozen sample.

Use verified additional sources for the omitted years or unresolved month-ends.
Every other D13 mark stays fixed. Compare SHA receipts in calendar_sources.csv.
"""
from itertools import product
import json
import re
import numpy as np
import pandas as pd

import panel
from baskets import one, basket, counts
from sources import CACHE, ROOT, URLS, acquire, EQUITY
from range_support import EXTRA

INPUTS = {
    'bov1.csv': 'https://raw.githubusercontent.com/kowaalczyk/quant-invest/ccec5928155e12d298f10455ef0ce8f43f0903c8/input/indices/^bvp.csv',
    'smi2.csv': 'https://raw.githubusercontent.com/MAZ-CAS-DDJ/kurs_19_20/143b90f2295cb790615564408595ba16c9ae05de/11%20Pandas%20Teil%203/dataprojects/SMI/smi_new.csv',
    'smi1.csv': 'https://raw.githubusercontent.com/kowaalczyk/quant-invest/ccec5928155e12d298f10455ef0ce8f43f0903c8/input/indices/^smi.csv',
    'jci1.csv': 'https://raw.githubusercontent.com/kowaalczyk/quant-invest/ccec5928155e12d298f10455ef0ce8f43f0903c8/input/indices/^jci.csv',
    'jci2.csv': 'https://raw.githubusercontent.com/jimtalksdata/lppl/1e59d5bd6e2af823467a5eae2d29d8a345478648/BubbleIndex-1.0b/BubbleIndex-JAR/ProgramData/Indices/JKSE/JKSEdailydata.csv',
    'cac2.csv': 'https://raw.githubusercontent.com/kowaalczyk/quant-invest/ccec5928155e12d298f10455ef0ce8f43f0903c8/input/indices/^cac.csv',
    'cac3.csv': 'https://raw.githubusercontent.com/nndjoli/IndexesDownloader/5b94398d71343e55948b94aa923d66215551384b/index_histories/CAC_40_Price_Return.csv',
    'cac5.csv': 'https://raw.githubusercontent.com/Donaldshen27/xtrend-vanilla/737793d678a6b4447a8658132b11b2c5d4551ef6/data/bloomberg/future_data/original_individual_csvs/CAC_Index.csv',
    'sgsi.json': 'https://raw.githubusercontent.com/jeickmeier/finstack-quant/24490be1cb2188fbc2b57212ef710a95d83fbc16/finstack-quant/core/data/calendars/sgsi.json',
    'sh_b.csv': 'https://raw.githubusercontent.com/cystanford/Data_Analysis_with_Python/a33b965d98612031a0effe17a9c6da3a1eaefb5e/L2/show/shanghai_index_1990_12_19_to_2020_03_12.csv',
    **{s: EXTRA[s] for s in ('stoxx_b.csv', 'stoxx_e.csv', 'sh_d.csv')},
    **{f'jp96_{m}.html': 'https://indexes.nikkei.co.jp/en/nkave/statistics/dataload?list=daily&year=1996&month='+str(m) for m in (1,2)},
}
for year in (1999, 2002, 2005, 2009, 2010, 2012, 2013, 2016, 2021, 2022, 2023, 2024, 2025, 2026):
    for mo in ([1,2] if year in {2009,2012,2022,2023,2025} else [1]):
        key = ('jan_' if mo==1 else 'feb_') + str(year) + '.json'
        INPUTS[key] = f'https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={year}{mo:02d}01&response=json'


def acquire_all():
    URLS.update(INPUTS)
    rec = []
    for key in INPUTS:
        assert acquire(key)
        rec.append(json.loads((CACHE/(key+'.metadata')).read_text()))
    panel.export(pd.DataFrame(rec),'calendar_sources')


def replace_month(table, other, tolerance):
    """Full monthly session list is authoritative. No interpolated observation."""
    tag = other.index[0].strftime('%Y-%m')
    assert other.index[-1].strftime('%Y-%m') == tag
    subset = table.loc[tag]
    assert not len(subset.dropna(subset=['close']).index.difference(other.index)), tag
    assert (subset.close - other).abs().max() <= tolerance
    revised = subset.reindex(other.index)
    revised['close'] = other
    return pd.concat([table.drop(index=subset.index),revised]).sort_index()


# For disputed closures, also count these blanks in every possible way.
# These are the only four instruments with uncertain empty dates in this check.
UNCERTAIN = {
    1995: {'CAC 40': ['1995-01-02']},
    1997: {'Straits Times': ['1997-01-02']},
    2000: {'SMI': ['2000-01-03'], 'Jakarta': ['2000-01-03','2000-01-07','2000-01-10']},
}


def changes(tapes, holidays):
    # Validate the blank Jan 2 CAC by comparing both bracketing dates, the
    # full January date sequence and one-decimal rounding of published marks.
    fr = tapes['CAC 40']
    refs = [pd.read_csv(CACHE/'cac3.csv',skiprows=4,index_col=0,parse_dates=[0]).Close,
            pd.read_csv(CACHE/'cac5.csv',index_col=0,parse_dates=[0]).price]
    days = pd.DatetimeIndex(UNCERTAIN[1995]['CAC 40'])
    assert fr.loc[days,'close'].isna().all()
    targets = fr.close.loc['1994-12-30':'1995-01-31'].dropna()
    for ref in refs:
        assert targets.index.equals(ref.loc['1994-12-30':'1995-01-31'].index)
        assert (targets-ref.loc[targets.index]).abs().max() < .055
    yield 1995,'CAC 40',fr.drop(days),'Two public date lists, Jan 2 treated as closed',False

    # Jan 2 2012 was an actual session in both markets. A transaction volume
    # is reported. The supplements are index records to round-off precision.
    for asset, key, prior, tol in [('Bovespa','bov1.csv','2011-12-29',1.01),
                                    ('CAC 40','cac2.csv','2011-12-30',.01)]:
        x = tapes[asset].copy()
        d = pd.Timestamp('2012-01-02')
        ref = pd.read_csv(CACHE/key,index_col=0,parse_dates=[0])
        assert np.isnan(x.loc[d,'close']) and ref.loc[d,'Wolumen']>0
        assert ref.loc[d,'Najnizszy'] <= ref.loc[d,'Zamkniecie'] <= ref.loc[d,'Najwyzszy']
        for neighbor in (prior,'2012-01-03'):
            assert abs(x.loc[neighbor,'close']-ref.loc[neighbor,'Zamkniecie']) <= tol
        if asset=='CAC 40':
            assert all(abs(t.loc[d]-ref.loc[d,'Zamkniecie']) < .01 for t in refs)
        x.loc[d,['close','high','low']] = ref.loc[d,['Zamkniecie','Najwyzszy','Najnizszy']].to_numpy()
        yield 2012,asset,x,'Jan 2 actual session per archived OHLCV',False

    sg = tapes['Straits Times']
    exceptions = json.loads((CACHE/'sgsi.json').read_text())['exceptions']
    days = pd.DatetimeIndex(UNCERTAIN[1997]['Straits Times'])
    assert sg.loc[days,'close'].isna().all()
    assert any(r['date']=='1997-01-02' and r['status']=='closed' and
               'General Election' in r['reason'] for r in exceptions)
    yield 1997,'Straits Times',sg.drop(days),'Polling day per Singapore holiday calendar',False

    # For 2000, two date lists per market support the same session count.
    # Archives may share upstream data. These are not exchange certifications.
    smi = pd.read_csv(CACHE/'smi2.csv',index_col=0).Close
    smi.index = pd.to_datetime(smi.index,format='%d.%m.%Y')
    jci = pd.read_csv(CACHE/'jci2.csv',header=None,sep='\t',index_col=0,parse_dates=[0])[1]
    for name, key, long_history in [('SMI','smi1.csv',smi.sort_index()),('Jakarta','jci1.csv',jci)]:
        x = tapes[name]
        days = pd.DatetimeIndex(UNCERTAIN[2000][name])
        assert x.loc[days,'close'].isna().all()
        cleaned = x.drop(days)
        dates = slice('1999-12-30','2000-02-09')
        marks = cleaned.close.loc[dates]
        assert marks.index.equals(long_history.loc[dates].index) and marks.notna().all()
        assert (marks-long_history.loc[dates]).iloc[:4].abs().max() < .01
        # In the Swiss teaching archive Jan 18 conflicts, but the session
        # exists in both lists. The primary tape agrees with this second set.
        other = pd.read_csv(CACHE/key,index_col=0,parse_dates=[0]).Zamkniecie
        assert marks.index[1:].equals(other.loc[dates].index)
        assert (marks.iloc[1:]-other.loc[dates]).abs().max() < .01
        yield 2000,name,cleaned,'Public session lists, test alternative closures separately',False

    # Nikkei's publisher record distinguishes non-trading days from blanks.
    jp = tapes['Nikkei 225'].copy()
    for month in (1,2):
        body = (CACHE/f'jp96_{month}.html').read_text()
        cells = re.findall(r'<td>([^<]+)</td>',body)
        assert len(cells)%5==0
        obs = pd.Series({pd.to_datetime(cells[i],format='%b/%d/%Y'):float(cells[i+4].replace(',',''))
                         for i in range(0,len(cells),5)})
        assert min(obs.index.year)==1996 and len(obs)>=18
        jp = replace_month(jp,obs,.01)
    yield 1996, 'Nikkei 225', jp, 'Nikkei daily records, Jan and Feb 1996', False

    # TWSE includes special Saturday sessions. The end of an official monthly
    # table is a session even if the close predates the 7-day freshness rule.
    tw = tapes['TAIEX'].copy()
    for key in sorted(INPUTS):
        if not key.startswith(('jan_','feb_')):
            continue
        j = json.loads((CACHE/key).read_bytes())
        assert j['stat']=='OK' and j['fields'][4]=='TAIEX'
        obs = pd.Series({pd.Timestamp(r[0]):float(r[4].replace(',','')) for r in j['data']})
        tw = replace_month(tw,obs,.02)
    for y in (2009,2012,2016,2025):
        yield y,'TAIEX',tw,'TWSE FMTQIK actual sessions including Saturdays',True

    # Shanghai Lunar New Year: verify the long closures against XSHG and a
    # second session tape. Override the scan's gap guard only after agreement.
    sh = tapes['Shanghai']
    archives = [pd.read_csv(CACHE/'sh_b.csv',index_col=0,parse_dates=[0]).Price,
                pd.read_csv(CACHE/'sh_d.csv',index_col=0,parse_dates=[0]).close]
    for y in (2000,2001,2009):
        period = slice(f'{y}-01-01',f'{y}-02-28')
        source = sh.close.loc[period]
        required = pd.bdate_range(period.start,period.stop).difference(holidays['XSHG'])
        assert required.equals(source.index) and source.notna().all()
        for other in archives[:1 if y==2000 else 2]:
            ref = other.loc[period]
            assert source.index.equals(ref.index) and (source-ref).iloc[:20].abs().max() < .01
        yield y,'Shanghai',sh,'XSHG and Shanghai archive confirm holiday gap',True

    # Missing Jan 2 and 6 and two stale December legs. Two archives have the
    # same closes. Require the expected January sessions to match as well.
    eu = tapes['Euro Stoxx 50'].copy()
    a = pd.read_csv(CACHE/'stoxx_b.csv',index_col='Index',parse_dates=['Index']).SX5E
    b = pd.read_csv(CACHE/'stoxx_e.csv',skipinitialspace=True,index_col=0)
    b.index = pd.to_datetime(b.index,format='%m/%d/%y')
    b = b.sort_index()
    jan = a.loc['2015-01']
    assert jan.index.equals(pd.bdate_range('2015-01-01','2015-01-31').difference(holidays['XPAR']))
    dates = pd.DatetimeIndex(['2013-12-31','2014-12-31']).append(jan.index)
    assert np.allclose(a.loc[dates],b.loc[dates,'Close'],atol=.005,rtol=0)
    eu = replace_month(eu,jan,.01)
    for day in dates:
        eu.loc[day,['close','high','low']] = b.loc[day,['Close','High','Low']].to_numpy()
    eu.sort_index(inplace=True)
    yield 2015,'Euro Stoxx 50',eu,'Two archives, both Dec 31 marks plus Jan 2 and Jan 6',False


def audit(y, group, revised):
    """All complete supplemented cases get signed extremes and a range or floor."""
    moves, ranges = [], []
    for leg in group[group.side.isin(['best','worst'])].itertuples():
        tape = revised[leg.asset]
        i = tape.index.get_loc(leg.last_dec)
        z = tape.iloc[i:i+21].close
        if len(z)<21 or z.isna().any() or pd.isna(leg.ret20):
            return {}
        assert z.index[-1] == pd.Timestamp(leg.end20)
        sign = 1 if leg.side == 'worst' else -1
        moves.append(sign*100*(z.to_numpy()/z.iloc[0]-1))
        past = tape.iloc[i-19:i+1]
        ranges.append(100*(past.high-past.low).to_numpy()/z.iloc[0])
    k = len(moves)//2
    path = np.sum(moves,axis=0)/k
    floor = np.nansum(ranges)/(20*k)
    assert floor > 0
    return dict(adverse_pp=path.min(),favourable_pp=path.max(),
                range_status='lower bound' if np.isnan(ranges).any() else 'complete',
                range_or_floor_pp=floor,adverse_abs_x_or_ceiling=abs(path.min())/floor,
                favourable_x_or_ceiling=path.max()/floor,path20=-path[-1])


def scenarios(rows, situations, revised):
    """Every ambiguous early blank can be open or shut. All possible +20
    endpoints have observed prices. No invented intraperiod prices or paths."""
    result = []
    for year, specs in UNCERTAIN.items():
        mask = (rows.year==year) & (rows.side!='middle')
        g = rows[mask].set_index('asset')
        k = len(g)//2
        flags = [(asset,d) for asset,dates in specs.items() for d in dates]
        for bits in product([0,1],repeat=len(flags)):
            effect = revised.loc[year,'spread']
            assert np.isfinite(effect)
            rec = dict(year=year, treated_as_open=' / '.join(
                a+' '+d for (a,d),b in zip(flags,bits) if b) or 'none')
            for name in specs:
                extra = sum(b for (a,d),b in zip(flags,bits) if a==name)
                leg = g.loc[name]
                assert leg.side in ['best','worst']
                tape = situations[year][name].close.loc[leg.last_dec:]
                # Each unknown session predates every possible exit.
                assert tape.index[20-extra] > pd.Timestamp(max(specs[name]))
                value = 100*(tape.iloc[20-extra]/tape.iloc[0]-1)
                effect += (value-leg.ret20)*(1 if leg.side=='best' else -1)/k
                rec[name+'_exit'] = tape.index[20-extra]
            if not any(bits):
                assert np.isclose(effect,revised.loc[year,'spread'],atol=1e-6)
            assert np.isfinite(effect)
            rec.update(spread20=effect, hit=int(effect<0))
            result.append(rec)
    frame = pd.DataFrame(result)
    panel.export(frame,'calendar_scenarios')
    print(frame.groupby('year').spread20.agg(['size','min','max']).to_string())


def run():
    acquire_all()
    hol = panel.calendars()
    tapes = {name: panel.tape(sym,cal,hol) for name,(sym,cal) in EQUITY.items()}
    rows = pd.read_csv(ROOT/'members.csv',parse_dates=['start','last_dec','end5','end10','end15','end20','endjan'])
    rows = rows[(rows.test=='local') & (rows.year>=1995)].copy()
    dxy = pd.read_csv(ROOT/'dollar.csv',index_col='year').gap50
    frozen = {h:basket(rows,h).join(dxy) for h in ('20','jan')}
    notes, situations = {}, {}
    for y,asset,tape,source,holiday in changes(tapes,hol):
        g = (rows.year==y)&(rows.asset==asset)
        assert g.sum()==1
        update = one(tape,y)
        if holiday:
            s = tape.close.loc[update['last_dec']:]
            jan = s.loc[f'{y}-01']
            assert s.iloc[:21].notna().all() and jan.notna().all()
            update.update(retjan=100*(jan.iloc[-1]/s.iloc[0]-1),endjan=jan.index[-1],
                          ret20=100*(s.iloc[20]/s.iloc[0]-1),end20=s.index[20])
        for k,v in update.items():
            rows.loc[g,k] = v
        notes.setdefault(y,[]).append(asset+' / '+source)
        situations.setdefault(y,tapes.copy())[asset] = tape
    # Re-rank using only refreshed prior-year data in the secondary reconstruction.
    rows = rows.sort_values(['year','asset'])
    rows['rank'] = rows.groupby('year').formation.rank(method='first',ascending=False)
    k = rows.universe // 3
    rows['side'] = np.select([rows['rank']<=k,rows['rank']>rows.universe-k],['best','worst'],'middle')
    rows = rows.sort_values(['year','rank'])
    revised = {h:basket(rows,h).join(dxy) for h in ('20','jan')}
    scenarios(rows,situations,revised['20'])
    checks, results = [], []
    for h in ('20','jan'):
        for label, table in [('D13',frozen[h]),
                             ('source checks, original 25',revised[h].loc[frozen['20'].spread.notna()]),
                             ('source checks, omit 2000',revised[h].drop(2000)),
                             ('source checks, all',revised[h])]:
            c = counts(table)
            n = int((table.gap50>0).sum())
            checks.append(dict(horizon=h,version=label,**c,missing_high=n-c['high_n'],
                               lower_rate=c['high_hits']/n,upper_rate=(c['high_hits']+n-c['high_n'])/n))
    for y in frozen['20'].index:
        a, b = frozen['20'].loc[y], revised['20'].loc[y]
        rec = dict(year=y, gap50=a.gap50, prior_spread_pp=b.formation_pp,
                   fixed20=a.spread, alternate20=b.spread, fixed_january=frozen['jan'].loc[y,'spread'],
                   alternate_january=revised['jan'].loc[y,'spread'],last_exit=b.last_exit,
                   remaining_missing=b.missing,check=' + '.join(notes.get(y,[])))
        if y in notes:
            rec.update(audit(y,rows[rows.year==y],situations[y]))
            if np.isfinite(b.spread):
                assert np.isclose(rec['path20'],b.spread,atol=1e-6)
        results.append(rec)
    panel.export(pd.DataFrame(checks),'calendar_counts')
    panel.export(pd.DataFrame(results),'calendar_audit')
    panel.export(rows.loc[rows.year.isin(notes)],'calendar_members')
    print(pd.DataFrame(checks).to_string(index=False))
    print(pd.DataFrame(results).query("check!=''").to_string(index=False))


if __name__ == '__main__':
    run()
