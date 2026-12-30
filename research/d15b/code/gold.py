"""Confirm fixed gold rule on D15 and public delivery-specific histories.

Run after the freeze, from a checkout with the D15 and codex-inputs objects.
Shared permutation and BH results are produced separately.
"""
from ast import literal_eval, parse, Assign
from io import BytesIO
import json
import os
import subprocess
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pandas_market_calendars as mc

from gold_inputs import CACHE, CUTOFF, OUT, ROOT, inputs, original, scan_csv

os.environ.setdefault('MPLCONFIGDIR', str(CACHE / 'mpl'))
COST = 2.0                    # price bp for both sides together
TV = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
NY = 'America/New_York'
START = '1997-12-01'


def save(frame, name):
    frame.to_csv(OUT / f'{name}.csv', index=False, float_format='%.6f', date_format='%Y-%m-%d')


def early_events():
    """Public dated median and separately an unconfirmed forecast archive.

    Philly first-print month is the release month, not the payroll reference month.
    Do not redistribute survey levels or vendor observations in the ledger.
    """
    vintage = pd.read_csv(CACHE / 'jobs_vintage.csv', index_col='philly_month')
    bn = pd.read_csv(CACHE / 'bn.csv', low_memory=False)
    bn = bn[bn.TICKER.eq('NFP TCH Index')].copy()
    bn['date'] = pd.to_datetime(bn.RELEASE_DATE).dt.normalize()
    bn = bn.set_index('date').sort_index().loc['2000-02':'2006-12']
    assert bn.index.is_unique
    fml = pd.read_csv(CACHE / 'fml.csv', usecols=['releasedate_nfp','actual_nfp','forecast_nfp'])
    fml['date'] = pd.to_datetime(fml.releasedate_nfp, format='%d.%m.%Y', errors='coerce')
    fml = fml.dropna(subset=['date']).set_index('date').sort_index().loc['1998-01':'2000-01']
    # Pandas can cache the unsliced archive's non-uniqueness on this date slice.
    assert not fml.index.duplicated().any()
    assert not fml.index.hasnans and len(set(fml.index)) == len(fml)
    early = []
    for label,frame,actual,forecast in [('proxy',fml,'actual_nfp','forecast_nfp'),
                                        ('median',bn,'ACTUAL_RELEASE','BN_SURVEY_MEDIAN')]:
        z = pd.DataFrame(index=frame.index)
        z['source'] = label
        z['period'] = (frame.index.to_period('M')-1).astype(str)
        first = pd.to_numeric(vintage.philly_first.reindex(frame.index.strftime('%Y-%m')),errors='coerce')
        first.index = frame.index
        reported = pd.to_numeric(frame[actual],errors='coerce')
        z['first_agrees'] = first.eq(reported).where(first.notna() & reported.notna())
        z['jobs'] = first - pd.to_numeric(frame[forecast],errors='coerce')
        z['group'] = np.select([z.jobs.le(-50),z.jobs.ge(50),z.jobs.abs().lt(50)],
                               ['miss','beat','ordinary'],'unknown')
        early.append(z)
    e = pd.concat(early)
    assert not e.index.to_period('M').duplicated().any()
    return e


def cpi_events():
    raw = pd.read_csv(CACHE / 'ff.csv', header=None,
                      names=['time','ccy','impact','name','actual','survey','previous'])
    q = raw.loc[raw.ccy.eq('USD') & raw.name.eq('CPI m/m'), ['time','actual','survey']].copy()
    for key in ['actual','survey']:
        q[key] = pd.to_numeric(q[key].str.rstrip('%'), errors='coerce')
    q['source'] = 'Forex Factory'
    tv = pd.read_csv(BytesIO(subprocess.check_output([
        'git', 'show', TV+':us_surveys/us_calendar_tradingview_20261226.csv'], cwd=ROOT)))
    dec = tv[tv.title.eq('Inflation Rate MoM') & tv.date.str.startswith('2026-12-')]
    if not q.time.str.startswith('2026-12-').any():
        assert len(dec) == 1
        q.loc[len(raw)] = [dec.iloc[0].date, dec.iloc[0].actual, dec.iloc[0].forecast, 'TradingView']
    ny = pd.to_datetime(q.time, utc=True, format='mixed').dt.tz_convert(NY)
    q['date'] = ny.dt.tz_localize(None).dt.normalize()
    q = q.set_index('date').sort_index().loc['2007':CUTOFF].copy()
    assert q.index.is_unique
    q['surprise_pp'] = (q.actual-q.survey).round(4)
    q['group'] = np.select([q.surprise_pp.lt(0), q.surprise_pp.eq(0), q.surprise_pp.gt(0)],
                           ['miss','ordinary','beat'], 'unknown')
    return q


def roster():
    e = scan_csv('events', index_col='date', parse_dates=['date'])
    assert e.index.is_unique and e.index.is_monotonic_increasing and len(e) == 239
    assert (e.jobs_actual - e.jobs_survey).equals(e.jobs)
    assert e.group.eq('miss').equals(e.jobs.le(-50))
    assert e.group.eq('ordinary').equals(e.jobs.abs().lt(50))
    assert e.group.eq('beat').equals(e.jobs.ge(50))
    g = scan_csv('paths', index_col='date', parse_dates=['date','d1','d2']).query("asset == 'Gold'")
    assert g.index.equals(e.index) and g.jobs.equals(e.jobs)
    check = scan_csv('gold_check', index_col='date', parse_dates=['date'])
    np.testing.assert_allclose(check.c2, g.c2, equal_nan=True)
    t = scan_csv('splits')
    full = t.query("asset == 'Gold' and split == 'sample' and leg == 'c2'").iloc[0]
    for label in ['miss','ordinary','beat','all']:
        r = g if label == 'all' else g[g.group.eq(label)]
        assert r.c2.count() == full[label+'_n'] and r.c2.gt(0).sum() == full[label+'_up']
    assert not (g.c2.notna() & g.c1.isna()).any()
    assert not (g.c2.notna() & g.d2.dt.year.ne(g.index.year)).any()
    fields = ['release_utc','jobs_actual','jobs_survey','jobs','group','jobless','fed','pre','ma200',
              'h1','daily','clock','mark','d1','c1_clock','c1_source','d2','c2_clock','c2_source','c1','c2']
    return g[fields].join(check[['gc_daily_c2','spot_only']])


def yahoo(ticker, width=0):
    rec, = json.loads((CACHE / (ticker+'.json')).read_text())['chart']['result']
    ts = pd.to_datetime(rec['timestamp'], unit='s', utc=True).tz_convert(NY).tz_localize(None)
    f = pd.DataFrame(rec['indicators']['quote'][0], index=ts)
    if width:
        f = f[(ts.second == 0) & (ts.minute % width == 0)].copy()
        f.index += pd.Timedelta(minutes=width)
        return f.loc[:CUTOFF+pd.Timedelta(hours=17)]
    if 'adjclose' in rec['indicators']:
        f['adj'] = rec['indicators']['adjclose'][0]['adjclose']
    f = f[(ts.hour < 17) & (ts.second == 0)].copy()
    f.index = f.index.normalize()
    assert f.index.is_unique
    return f.loc[:CUTOFF]


def relative(value, start):
    return (value/start - 1.)*1e4


def closes(price):
    one, two = price.shift(-1), price.shift(-2)
    dt = price.index.to_series()
    ok = one.notna() & price.notna() & two.notna()
    z = pd.DataFrame({'d1':dt.shift(-1), 'd2':dt.shift(-2), 'c1':relative(one,price),
                      'c2':relative(two,price).where(ok)})
    return z


def with_drift(z):
    same = z.d2.dt.year.eq(z.index.year)
    valid = z.c2.where(same)
    z['annual_mean_bp'] = valid.groupby(z.index.year).transform('mean')
    z['annual_n'] = valid.groupby(z.index.year).transform('count')
    z['excess_bp'] = valid-z.annual_mean_bp
    return z


def etf(ticker, nyse):
    x = yahoo(ticker).reindex(nyse)
    adj = x.adj.where(x.close.gt(0) & x.volume.gt(0))
    z = with_drift(closes(adj))
    # Dividend/split scale on the respective session. Exclude C0's pre-entry high and low.
    factor = adj/x.close
    lo = (x.low*factor).rolling(2).min().shift(-2)
    hi = (x.high*factor).rolling(2).max().shift(-2)
    for name, v, clamp in [('adverse_net_bp',lo,np.minimum), ('favourable_net_bp',hi,np.maximum)]:
        z[name] = (clamp(relative(v,adj), 0)-COST).where(z.c2.notna())
    return z


def delivery(ticker, calendar):
    """Extract one labelled delivery. Do not use the back-adjusted series."""
    raw = pd.read_csv(CACHE / (ticker+'.csv'), parse_dates=['DATETIME'], low_memory=False)
    raw = raw.sort_values('DATETIME').set_index('DATETIME').loc[START:CUTOFF]
    # Final stamped record on the date, including synthetic end-of-day labels.
    end = raw.groupby(raw.index.normalize()).tail(1).copy()
    end['label'] = end.index.strftime('%H:%M:%S')
    end.index = end.index.normalize()
    end = end.reindex(calendar)
    for k in ['PRICE','CARRY','FORWARD']:
        end[k] = pd.to_numeric(end[k], errors='coerce')
        end[k+'_CONTRACT'] = (pd.to_numeric(end[k+'_CONTRACT'], errors='coerce')
                              .astype('Int64').astype('string'))
    cid = end.PRICE_CONTRACT
    active = end.PRICE.where(cid.notna() & end.PRICE.gt(0))
    z = closes(active).rename(columns={'c2':'strip_bp'}).drop(columns='c1')
    z['entry_contract'] = cid
    z['exit_active'] = cid.shift(-2)
    z['entry_label'] = end.label
    z['exit_label'] = end.label.shift(-2)
    complete = z.strip_bp.notna()
    z['switched'] = (cid.ne(cid.shift(-1)) | cid.ne(cid.shift(-2))).where(complete)
    for step in (1,2):
        quote = pd.Series(np.nan, index=calendar)
        for col in ['PRICE','CARRY','FORWARD']:
            overlap = end[col+'_CONTRACT'].shift(-step).eq(cid).fillna(False)
            value = end[col].shift(-step)
            quote = quote.fillna(value.where(overlap & value.gt(0)))
        z['c'+str(step)] = relative(quote, active)
    z['c2'] = z.c2.where(z.c1.notna() & complete)
    z['roll_bp'] = z.strip_bp - z.c2
    z['fixed_roll_bp'] = np.where(z.c2.notna(),0.,np.nan)
    assert z.loc[z.switched.eq(False),'roll_bp'].dropna().abs().lt(1e-8).all()
    # The observed close grid gives lower bounds on the size of intraday excursions.
    valid = z.c2.notna()
    z['adverse_net_bp'] = (np.minimum(0, np.minimum(z.c1,z.c2)) - COST).where(valid)
    z['favourable_net_bp'] = (np.maximum(0, np.maximum(z.c1,z.c2)) - COST).where(valid)
    return with_drift(z), active


def late_contracts(calendar, generic):
    """Check recent delivery symbols on dates for which Yahoo retains daily candles."""
    frames = {symbol:yahoo(symbol).reindex(calendar) for symbol in ['GCZ26.CMX','GCG27.CMX']}
    x = pd.DataFrame(index=calendar)
    # Identify the vendor's front only by a unique match on the entry date.
    for symbol,f in frames.items():
        same = f.volume.gt(0)
        for field in ['open','high','low','close']:
            same &= (f[field]-generic[field]).abs().lt(.005)
        x[symbol] = same
    result = pd.DataFrame(index=calendar, columns=['contract','c2','strip_minus_fixed_bp','fixed_roll_bp'])
    for symbol,f in frames.items():
        mask = x.sum(axis=1).eq(1) & x[symbol]
        fixed = closes(f.close.where(f.volume.gt(0))).c2
        take = mask & fixed.notna()
        result.loc[take,'contract'] = symbol
        result.loc[take,'c2'] = fixed[take]
        result.loc[take,'strip_minus_fixed_bp'] = closes(generic.close).c2[take]-fixed[take]
        result.loc[take,'fixed_roll_bp'] = 0.
    return result


def minute_tape(g):
    """Replay the pinned D15 wall-clock rules. Retain all 13:30 marks plus full event paths."""
    syntax = parse(original('code/t01_marks.py'))
    clock, = [literal_eval(n.value) for n in syntax.body if isinstance(n, Assign)
              and getattr(n.targets[0], 'id', '') == 'GOLD_CLOCK']
    wanted = set()
    for d,r in g[g.c2.notna() & g.spot_only].iterrows():
        wanted.update(pd.date_range(d-pd.Timedelta(days=1), r.d2+pd.Timedelta(days=1)).strftime('%F'))
    needed = pd.DatetimeIndex(pd.to_datetime(sorted(wanted)))
    pieces = []
    for path in sorted(CACHE.glob('20*.zip')):
        with ZipFile(path) as z:
            keys = [k for k in z.namelist() if k.endswith('.csv') and k[-14:-4] >= '2007-01-01']
            for i in range(0,len(keys),120):
                data = b'\n'.join(z.read(k).partition(b'\n')[2] for k in keys[i:i+120])
                raw = pd.read_csv(BytesIO(data), header=None, usecols=[0,3,4,5,6],
                                  names=['t','high','low','close','v'])
                raw = raw[raw.v.gt(0) & raw.close.between(raw.low,raw.high)]
                d = pd.DatetimeIndex(pd.to_datetime(raw.t, unit='ms'))
                for a,b,zone in clock:
                    idx = (d>=a) & (d<b)
                    if not idx.any():
                        continue
                    frame = raw.loc[idx,['high','low','close']].copy()
                    ts = d[idx].tz_localize(zone, ambiguous='NaT', nonexistent='NaT')
                    frame.index = ts.tz_convert(NY).tz_localize(None)+pd.Timedelta(minutes=1)
                    keep = ((frame.index.hour == 13) & (frame.index.minute == 30)) | frame.index.normalize().isin(needed)
                    pieces.append(frame.loc[keep])
    full = pd.concat(pieces).sort_index()
    return full[full.index.notna() & ~full.index.duplicated(keep=False)]


def excursions(g, xau):
    five = yahoo('GC5m', 5)
    rows = []
    for d,row in g.iterrows():
        record = dict(date=d, path='unavailable')
        if pd.isna(row.c2):
            rows.append(record)
            continue
        label = 'C1/C2 bound'
        low, high = min(0.,row.c1,row.c2), max(0.,row.c1,row.c2)
        tape = xau if row.spot_only else five if row.mark == row.c1_source == row.c2_source == 'Yahoo M5' else None
        if tape is not None:
            checkpoints = pd.DatetimeIndex([d,row.d1,row.d2]) + pd.Timedelta('13h30min')
            close = tape.close.reindex(checkpoints).to_numpy()
            actual = relative(close[1:],close[0])
            if np.allclose(actual,[row.c1,row.c2],rtol=0,atol=.0001):
                bars = tape.loc[checkpoints[0]:checkpoints[-1]].iloc[1:]
                # Include out-of-hours trading but nothing before the entry close.
                bars = bars[bars.low.gt(0) & bars.close.between(bars.low,bars.high)]
                if not bars.empty:
                    low = min(low,relative(bars.low.min(),close[0]))
                    high = max(high,relative(bars.high.max(),close[0]))
                    record.update(bars=len(bars), max_gap_min=bars.index.to_series().diff().max().total_seconds()/60)
                    label = 'observed XAU M1' if row.spot_only else 'observed GC M5'
        record.update(path=label, adverse_net_bp=low-COST, favourable_net_bp=high-COST,
                      exit_net_bp=row.c2-COST)
        rows.append(record)
    check = pd.DataFrame(rows).set_index('date')
    ok = check.dropna(subset=['exit_net_bp'])
    assert len(ok) == g.c2.count() and ok.adverse_net_bp.le(ok.exit_net_bp).all()
    assert ok.favourable_net_bp.ge(ok.exit_net_bp).all()
    return check


def matched(g):
    rows = []
    valid = g.dropna(subset=['c2','ma200','fed'])
    ordinary = valid[valid.group.eq('ordinary')]
    for d,r in g[g.group.eq('miss')].iterrows():
        rec = dict(date=d, miss_c2=r.c2, fed=r.fed, ma200=r.ma200)
        key = 'h1' if pd.notna(r.h1) else 'daily'
        rec.update(basis=key, miss_first_bp=r[key])
        if d not in valid.index or pd.isna(r[key]):
            rec['status'] = 'missing outcome or state'
        else:
            pool = ordinary[ordinary.fed.eq(r.fed) & ordinary.ma200.gt(0).eq(r.ma200>0)].dropna(subset=[key])
            distance = (pool[key]-r[key]).abs()
            if not len(pool) or distance.min()>50:
                rec['status'] = 'outside support'
            else:
                control = distance.idxmin()  # roster sorted chronologically, tie to earliest
                chosen = pool.loc[control]
                rec.update(status='matched', control=control, control_first_bp=chosen[key],
                           distance_bp=distance[control], control_ma200=chosen.ma200,
                           control_c2=chosen.c2, paired_diff_bp=r.c2-chosen.c2)
        rows.append(rec)
    return pd.DataFrame(rows)


def fragility(g):
    yy = g.index.year
    for k in [50,25,75,100]:
        yield f'Miss ≥{k}k', g, k
    for title, keep in [('Since 2015', yy>=2015),('Since 2019', yy>=2019),
                        ('Ex 2021–24', ~yy.isin(range(2021,2025))),
                        ('Unemployment below survey', g.jobless.lt(0)),
                        ('Unemployment above survey', g.jobless.gt(0)),
                        ('Unemployment in line', g.jobless.eq(0)),
                        ('Latest hike', g.fed.eq('hike')),('Latest hold', g.fed.eq('hold')),
                        ('Latest cut', g.fed.eq('cut'))]:
        yield title, g[keep], 50
    # The final Dec 2018 hike is still the last action in early January 2019.
    hikes = g[g.fed.eq('hike')]
    dates = hikes.index
    campaign = np.select([dates.to_series().between('2015-12-16','2019-01-30'),
                          dates.to_series().between('2022-03-16','2023-09-20')],
                         ['2015–18','2022–23'], dates.strftime('%Y').to_numpy())
    for key,group in hikes.groupby(campaign):
        yield f'Hike campaign {key}', group, 50
    # Includes pauses. Determine the stage from last nonzero action as of release morning.
    pricing = pd.read_csv(BytesIO(original('t04_pricing.csv')),parse_dates=['meeting'])
    moves = pricing[['meeting','delivered']].dropna().drop_duplicates().sort_values('meeting')
    assert moves.meeting.is_unique
    changes = moves[moves.delivered.ne(0)].set_index('meeting').delivered
    for start in changes[changes.gt(0) & changes.shift().lt(0)].index:
        finish = changes[(changes.index>start) & changes.lt(0)].first_valid_index()
        keep = g.index > start
        if finish is not None:
            keep &= g.index <= finish
        yield f'{start.year} tightening incl. holds', g[keep], 50


def stats(values):
    v = values.dropna()
    return dict(n=len(v),up=int(v.gt(0).sum()),down=int(v.lt(0).sum()),
                median_bp=v.median() if len(v) else np.nan,mean_bp=v.mean(),
                up_rate=v.gt(0).mean())


def summary(frame, key, name):
    for group in ['miss','ordinary','beat','all']:
        selected = frame[frame.group.eq(group)] if group!='all' else frame[frame.group.ne('unknown')]
        yield dict(test=name, group=group, **stats(selected[key]))


def describe(g, cpi, matches):
    rows = []
    for label, view, k in fragility(g):
        temp = view.copy()
        temp['group'] = np.select([temp.jobs.le(-k),temp.jobs.ge(k)],['miss','beat'],'ordinary')
        rows.extend(summary(temp, 'c2', label))
    for key,name in [('gc_c2','GC fixed'), ('si_c2','SI fixed'), ('GLD_c2','GLD'),
                     ('GDX_c2','GDX'), ('SLV_c2','SLV'), ('gc_daily_c2','D15 GC strip'),
                     ('exit_net_bp','D15 after cost'), ('adverse_net_bp','D15 adverse'),
                     ('favourable_net_bp','D15 favourable'), ('recent_c2','GC recent identified')]:
        rows.extend(summary(g,key,name))
    for key,name in [('gc_c2','GC fixed'), ('GLD_c2','GLD'), ('c2','D15')]:
        excess = {'gc_c2':'gc_excess_bp','GLD_c2':'GLD_excess_bp','c2':'vs_gc_strip_bp'}[key]
        for era,select in [('all years',g), ('2019–26',g[g.index.year>=2019]),
                           ('2007–18',g[g.index.year<2019])]:
            rows.extend(summary(select,key,name+' '+era))
            rows.extend(summary(select,excess,name+' excess '+era))
    for era, select in [('all years',g), ('2019–26',g[g.index.year>=2019])]:
        rows.extend(summary(select,'spot_excess_bp','XAU excess '+era))
    for key in ['gc_c2','GLD_c2']:
        rows.extend(summary(cpi,key,'CPI '+key))
    for k in ['miss','control']:
        good = matches[matches.status.eq('matched')]
        rows.append(dict(test='matched', group=k, **stats(good[k+'_c2'])))
    return pd.DataFrame(rows)


def plot(s):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter
    labels = [('Miss ≥50k','Gold · original closes'),('matched','Gold · matched pairs'),
              ('GC fixed','Gold · one delivery'),('GLD','Gold ETF'),('SI fixed','Silver · one delivery'),
              ('SLV','Silver ETF'),('GDX','Gold miners ETF')]
    fig,ax = plt.subplots(figsize=(10.6,5.7), dpi=160)
    fig.subplots_adjust(left=.25,right=.96,bottom=.20,top=.79)
    navy,teal,gray = '#142D46','#006E65','#6C7580'
    for i,(key,name) in enumerate(labels):
        vals = s.set_index(['test','group'])
        a = vals.loc[(key,'miss'),:]
        b = vals.loc[(key,'control' if key=='matched' else 'ordinary'),:]
        if not a.n or not b.n:
            continue
        ax.plot([a.up_rate,b.up_rate],[i,i],color='#B5C2CA',lw=2,zorder=2)
        for point,color in [(a,teal),(b,gray)]:
            ax.scatter(point.up_rate,i,s=76,color=color,zorder=3)
            side = 1 if (point.up_rate==max(a.up_rate,b.up_rate)) else -1
            if a.up_rate==b.up_rate and color==gray:
                side = -1
            ax.annotate(f'{int(point.up)}/{int(point.n)}',(point.up_rate,i),
                        xytext=(side*10,0),textcoords='offset points',ha='left' if side>0 else 'right',
                        va='center',fontsize=10,color=color,fontweight='bold')
    ax.set_yticks(range(len(labels)),[name for key,name in labels])
    ax.set_ylim(len(labels)-.55,-.55)
    ax.set_xlim(0,1)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.tick_params(axis='both',labelsize=10,length=0,pad=8,colors=navy)
    ax.grid(axis='x',color='#E3E9EC')
    ax.spines[:].set_visible(False)
    fig.text(.045,.915,'Gold and peers after a payroll shortfall',fontsize=18,weight='bold',color=navy)
    fig.text(.045,.858,'Share higher from the release close through the second following close',fontsize=11,color=navy)
    fig.text(.045,.074,'●  Miss of at least 50k',fontsize=10,color=teal,weight='bold')
    fig.text(.31,.074,'●  Ordinary release, absolute surprise below 50k',fontsize=10,color=gray,weight='bold')
    fig.text(.045,.026,'Counts show rises / eligible releases. Overlapping dates, different clocks. D15, pysystemtrade and Yahoo, 2007–26 where available.',fontsize=8.5,color=navy)
    fig.savefig(OUT/'gold.png')
    plt.close(fig)


def current(generic, nyse):
    price = generic.close.reindex(nyse)
    target = scan_csv('targets').query("asset == 'Gold'").iloc[0]
    row = dict(date=nyse[-1], symbol='GC=F', close=price.iloc[-1])
    assert price.index[-1] == CUTOFF
    if pd.isna(price.iloc[-1]):
        # Same 13:30 patch as D15 only if the terminal daily mark is absent.
        intraday = yahoo('GC5m', 5)
        price.iloc[-1] = intraday.close.get(CUTOFF + pd.Timedelta('13h30min'), np.nan)
        row.update(close=price.iloc[-1], symbol='GC=F 13:30 M5')
    assert price.iloc[-200:].notna().all()
    # Only a completed, timestamped session can enter the as-of comparison.
    five = yahoo('GC5m',5)
    cutoff_bar = CUTOFF + pd.Timedelta('13h30min')
    row['session_end_bar_ny'] = str(cutoff_bar) if cutoff_bar in five.index else ''
    # Compare the unpatched daily observation with the bar, never the bar with itself.
    dated = yahoo('GCG27.CMX').reindex([CUTOFF]).iloc[0]
    bar = five.close.get(cutoff_bar,np.nan)
    row['generic_daily_close'] = generic.close.get(CUTOFF,np.nan)
    row['daily_vs_1330_bp'] = relative(row['generic_daily_close'],bar)
    row['bar_volume'] = five.volume.get(cutoff_bar,np.nan)
    row['GCG27_daily_close'] = dated.close
    row['GCG27_daily_volume'] = dated.volume
    row['GCG27_vs_1330_bp'] = relative(dated.close,bar)
    assert pd.notna(row['generic_daily_close']) or (row['bar_volume']>0 and pd.notna(bar))
    for n in [50,200]:
        m = price.iloc[-n:].mean()
        row[f'mean{n}'] = m
        row[f'gap{n}_pct'] = 100*(price.iloc[-1]/m-1)
        row[f'd15_gap{n}_pct'] = target[f'ma{n}']
    tv = pd.read_csv(BytesIO(subprocess.check_output([
        'git', 'show', TV+':us_surveys/us_calendar_tradingview_20261226.csv'], cwd=ROOT)))
    release = tv[tv.title.eq('Non Farm Payrolls') & tv.date.str.startswith('2027-01-08')]
    assert len(release)==1 and release.iloc[0].scale=='K'
    row['release_sgt'] = pd.Timestamp(release.iloc[0].date).tz_convert('Asia/Singapore').isoformat()
    row['survey_k'] = release.iloc[0].forecast
    row['miss_boundary_k'] = row['survey_k'] - 50
    return pd.DataFrame([row])


def run():
    OUT.mkdir(exist_ok=True)
    receipts = inputs()
    save(receipts, 'sources')
    g, cpi, early = roster(), cpi_events(), early_events()
    nyse = mc.get_calendar('NYSE').schedule(START,CUTOFF).index
    metal = mc.get_calendar('CMEGlobex_PreciousMetals').schedule(START,CUTOFF).index
    generic = yahoo('GC=F')
    # D15 union grid for the generic clock. Keep the delivery-specific calendar
    # separate from the vendor front so missing dated values cannot shift dates.
    grid = metal.union(generic.close.dropna().index).sort_values()
    grid = grid[grid.weekday < 5]
    strip = with_drift(closes(generic.close.reindex(grid)))
    g['strip_year_mean_bp'] = strip.annual_mean_bp.reindex(g.index)
    g['vs_gc_strip_bp'] = g.c2 - g.strip_year_mean_bp
    gc, active = delivery('GOLD',metal)
    si, _ = delivery('SILVER',metal)
    frames = dict(gc=gc,si=si,GLD=etf('GLD',nyse),SLV=etf('SLV',nyse),GDX=etf('GDX',nyse))
    for key, frame in frames.items():
        g = g.join(frame.add_prefix(key+'_'))
        if key in ['gc','GLD']:
            cpi = cpi.join(frame.add_prefix(key+'_'))
    early = early.join(gc.add_prefix('gc_'))
    recent = late_contracts(grid, generic.reindex(grid))
    tape = minute_tape(g)
    g = g.join(recent.add_prefix('recent_')).join(excursions(g,tape))
    spot = tape.close.between_time('13:30','13:30')
    spot.index = spot.index.normalize()
    spot = spot[~spot.index.year.isin([2012,2013])]
    xau = with_drift(closes(spot.reindex(grid)))
    g['spot_year_mean_bp'] = xau.annual_mean_bp.reindex(g.index).where(g.spot_only)
    g['spot_excess_bp'] = g.c2 - g.spot_year_mean_bp
    # A different delivery or time can make the "front" a poor proxy for the
    # archive's chosen contract. Classify marks without discarding discrepancies.
    same_quote = (active-generic.close.reindex(metal)).abs().lt(.005)
    three_same = same_quote & same_quote.shift(-1,fill_value=False) & same_quote.shift(-2,fill_value=False)
    g['daily_front_reproduced'] = three_same.reindex(g.index).where(g.gc_c2.notna())
    g['same_calendar'] = (g.d1.eq(g.gc_d1) & g.d2.eq(g.gc_d2)).where(g.gc_c2.notna())
    g['gc_minus_d15_strip_bp'] = (g.gc_c2-g.gc_daily_c2).where(g.same_calendar.eq(True))
    # The change sign at the two clocks is interpretable only over the same dates.
    # Validate the absence of turn-spanning event windows explicitly, including proxies.
    for f in [g,cpi,early]:
        for field in [c for c in f if c.endswith('_d2')]:
            stop = f[field]
            assert not (stop.notna() & stop.dt.year.ne(f.index.year)).any()
    g['on_both'] = g.c2.notna() & g.gc_c2.notna() & g.same_calendar.eq(True)
    g['sign_agrees'] = np.sign(g.c2).eq(np.sign(g.gc_c2)).where(g.on_both)
    g['d15_minus_fixed_bp'] = (g.c2 - g.gc_c2).where(g.on_both)
    g['delivery_minus_strip_price_bp'] = relative(active, generic.close).reindex(g.index)
    m = matched(g)
    s = describe(g,cpi,m)
    extra = [row for label,frame in early.groupby('source')
             for row in summary(frame, 'gc_c2', 'Early GC '+label)]
    s = pd.concat([s,pd.DataFrame(extra)],ignore_index=True)
    annual = []
    for key, frame in [('gc',gc),('GLD',frames['GLD']),('GC=F',strip),('XAU',xau)]:
        for year,block in frame[frame.index.year>=(1998 if key=='gc' else 2007)].groupby(lambda t:t.year):
            usable = block.loc[block.d2.dt.year.eq(year),'c2'].dropna()
            annual.append(dict(source=key,year=year,n=len(usable),mean_bp=usable.mean(),
                               last_C0=usable.index.max()))
    save(pd.DataFrame(annual),'annual_drift')
    save(g.reset_index(names='date'),'payrolls')
    save(cpi.reset_index(names='date'),'cpi')
    save(early.reset_index(names='date'),'earlier_payrolls')
    save(m,'matches')
    save(s,'summary')
    save(current(generic,nyse),'current')
    plot(s)
    print(s[s.test.isin(['Miss ≥50k','GC fixed','matched'])].to_string(index=False))


if __name__ == '__main__':
    run()
