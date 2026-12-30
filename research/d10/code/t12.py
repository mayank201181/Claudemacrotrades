"""Korea CPI. One day-23 rule, scored against the same calendar prints.

Actual, consensus and publication times come from the pinned C03 calendar.
Only released months are evaluated. The fixed day-23 rule failed to beat
consensus for both December and the full set, so the scan stops there.
"""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pandas as pd
import requests

from common import chart, finish, fmt, price, table, NAVY, BRICK
from seoul import build as seoul
from sources import CODE, END, WORK, read_git


HOME = WORK / 't12'
C03 = '9d8052a742960f610468e3fbab950ae261984177'
CPI = 'AsiaDecoded/Asia-vitals/60389a4548176349e8964300da1a9eab3feba6e4/data/kr/cpi/'
PUBLIC = {
    'kr_cpi.csv': CPI + 'kr_cpi.csv',
    'kr_cpi_series_weights.csv': CPI + 'kr_cpi_series_weights.csv',
    'release.json': CPI + 'release.json',
    'baebong3_data_prices.csv': 'baebong3/fruitbasket/d8f55542ba6ca23936abbed3ebce729382445dab/data/prices.csv',
    'sean1027lee-hub_public_data_korea.json': 'sean1027lee-hub/DE_Gas_Find/5783ad304b0fd302b7c6fdba6801afb596943bde/public/data/korea.json',
    'te_2026-12-23.json': 'hayhahen-ui/Trade.2026/eee3c9067f29d5424b567ba5313d32f2fb4a5854/data/economic_calendar_data.json',
    'tv2026-12-23-22.json': 'worrawoot-git/economic-calendar/1bc58f70137e62a86799001ba83fb2a1632ab2f3/data.json',
}
PARTS = ['petroleum', 'div_A', 'utilities', 'public']
LAST = END.replace(day=1)
HISTORY = LAST - pd.offsets.MonthBegin(1)


def inputs():
    HOME.mkdir(exist_ok=True, parents=True)
    receipts = []
    for name, suffix in PUBLIC.items():
        url = 'https://raw.githubusercontent.com/' + suffix
        path = HOME / name
        if not path.exists():
            r = requests.get(url, allow_redirects=False, timeout=45,
                             headers={'User-Agent':'D10-public-research/1.0'})
            assert r.status_code == 200, (name, r.status_code)
            path.write_bytes(r.content)
        stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        receipts.append(dict(file=name,url=url,sha256=sha256(path.read_bytes()).hexdigest(),
                             retrieved_utc=stamp.isoformat(timespec='seconds')))
    path = 'research/c03/events.csv'
    data = read_git(C03, path)
    receipts.append(dict(file=path, url=f'git:{C03}:{path}',sha256=sha256(data).hexdigest(),
                         retrieved_utc=datetime.now(timezone.utc).isoformat(timespec='seconds')))
    manifest = CODE / 't12_sources.csv'
    if manifest.exists():
        assert pd.read_csv(manifest).sha256.tolist() == [s['sha256'] for s in receipts]
    else:
        pd.DataFrame(receipts).to_csv(manifest, index=False)

    required = ['event','release_local_date','actual','consensus','timing','quote_source','quote_locator']
    panel = pd.read_csv(BytesIO(data), usecols=required, parse_dates=['release_local_date'])
    panel = panel.loc[panel.event=='KR_CPI'].drop(columns='event').copy()
    # Year-end releases cover December itself, even when the calendar also
    # includes an early-December release for November.
    r = panel.pop('release_local_date')
    current = (r.dt.month == 12) & (r.dt.day > 23)
    panel.index = pd.DatetimeIndex((r.dt.to_period('M') - (~current).astype(int)).dt.to_timestamp(), name='month')
    panel['release'] = r.to_numpy()
    assert panel.index.equals(pd.date_range('2010-12-01', HISTORY, freq='MS'))
    assert panel[['actual','consensus']].notna().all().all()
    assert (panel.release > panel.index + pd.Timedelta(days=22)).all() and panel.release.max() <= END

    meta = json.loads((HOME / 'release.json').read_bytes())
    assert meta['latest_month'] == str(HISTORY.date()) and '2022 weights' in meta['table']
    cpi = pd.read_csv(HOME / 'kr_cpi.csv', parse_dates=['date'])
    assert cpi.area.eq('national').all() and cpi.date.max() == HISTORY
    cpi = cpi.pivot(index='date',columns='series',values='index').loc['2010-01':,['all',*PARTS]]
    assert cpi.index.equals(pd.date_range('2010-01-01',HISTORY,freq='MS'))
    assert cpi.gt(0).all().all()
    weight = pd.read_csv(HOME / 'kr_cpi_series_weights.csv',index_col='series').weight
    weight = weight.loc[PARTS] / weight.at['all']
    return panel, cpi, weight


def market():
    # Use the common dated marks only. Last common date varies around local holidays.
    krw, _ = seoul()
    cost = (price('Brent') * krw).dropna()
    cost = cost.loc[cost.index.day <= 23]
    assert set(pd.date_range('2026-12-21',END)) <= set(cost.index)
    oil = cost.resample('MS').agg(['mean','size'])
    oil['first'] = cost.index.to_series().resample('MS').min()
    oil['last'] = cost.index.to_series().resample('MS').max()
    oil['mom'] = oil['mean'].pct_change(fill_method=None) * 100
    oil['prev'] = oil.mom.shift()
    assert oil['size'].min() >= 10 and (oil['last'].dt.day<=23).all()
    assert oil.index.max() == LAST
    return oil


def one(t, cpi, weight, oil):
    # Cut all monthly CPI information before t. Historical ECOS levels are
    # back-series at the December 2026 vintage, not original monthly vintages.
    hist = cpi.loc[cpi.index < t]
    assert hist.index.max() == t - pd.offsets.MonthBegin(1)
    prior = hist.iloc[-1]
    growth = 100 * hist.pct_change(fill_method=None)
    contrib = hist[PARTS].diff().mul(weight).div(hist['all'].shift(), axis=0) * 100
    rest = growth['all'] - contrib.sum(axis=1,min_count=len(PARTS))
    season = pd.DatetimeIndex([t - pd.DateOffset(years=i) for i in range(1,6)])
    x = oil.loc[:t,['mom','prev']].copy()
    x.insert(0,'constant',1.)
    x = x.tail(61)
    train = growth.loc[x.index[:-1],'petroleum']
    assert len(train) == 60 and train.index.max() < t and x.notna().all().all()
    assert rest.loc[season].notna().all()
    coeff = np.linalg.lstsq(x.iloc[:-1].to_numpy(), train.to_numpy(), rcond=None)[0]
    fuel = float(x.iloc[-1].to_numpy() @ coeff)
    food = growth.loc[season,'div_A'].mean()
    delta = pd.Series({'petroleum':fuel,'div_A':food,'utilities':0.,'public':0.})
    # MoM pp contribution per category. Other includes historical chain-link
    # and weighting residuals from reapplying the current weights.
    pp = delta.mul(prior[PARTS]).mul(weight) / prior['all']
    other = rest.loc[season].mean()
    last_year = hist.at[t - pd.DateOffset(years=1),'all']
    headline = 100 * (prior['all'] * (1 + (pp.sum()+other)/100) / last_year - 1)
    return dict(month=t,cut=t+pd.Timedelta(days=22),input_cpi_through=hist.index[-1],
                oil_start=oil.at[t,'first'],oil_end=oil.at[t,'last'],n_marks=oil.at[t,'size'],
                oil_krw_mom=oil.at[t,'mom'],oil_lag_mom=oil.at[t,'prev'],
                fuel_mom=fuel,food_mom=food,fuel_pp=pp.petroleum,food_pp=pp.div_A,
                administered_pp=pp.utilities+pp.public,other_pp=other,
                all_previous=prior['all'],all_year_ago=last_year,nowcast_yoy=round(headline,1))


def score(panel,cpi,weight,oil):
    # First valid month has 60 preceding paired petrol/oil observations
    # including the lag. All eligible monthly releases enter the same score.
    start = oil[['mom','prev']].dropna().index[60]
    months = panel.loc[start:].index
    frame = pd.DataFrame([one(t,cpi,weight,oil) for t in months]).set_index('month')
    frame = frame.join(panel,how='left',validate='1:1')
    for name, field in [('rule','nowcast_yoy'),('poll','consensus')]:
        frame[name+'_error'] = (frame[field]-frame.actual).round(8)
    assert frame.notna().all().all()
    assert (frame.cut<frame.release).all() and (frame.oil_end<=frame.cut).all()
    cols=['rule_error','poll_error']
    dec = frame.loc[frame.index.month==12]
    mae = pd.DataFrame([v[cols].abs().mean() for v in [dec,frame]],index=['Decembers','All months'])
    frame.to_csv(CODE/'t12_errors.csv',float_format='%.10g',date_format='%Y-%m-%d')
    assert (mae.rule_error > mae.poll_error).all()
    return frame,dec,mae


def observed(cpi):
    """Direct, short histories. Only descriptive observations, no extra fitted inputs."""
    te = json.loads((HOME/'te_2026-12-23.json').read_bytes())
    assert pd.Timestamp(te['generatedAt']) < pd.Timestamp('2026-12-23 22:00Z')
    entries = [e for e in te['sheets']['Next Week'] if e.get('CountryCode')=='KR'
               and e.get('Event')=='Inflation Rate YoY' and e.get('Date')=='2026-12-30']
    assert len(entries)==1 and entries[0]['Consensus']=='' and entries[0]['Forecast']=='3.1%'
    tv = json.loads((HOME/'tv2026-12-23-22.json').read_bytes())
    assert pd.Timestamp(tv['fetched'],unit='s',tz='UTC') < pd.Timestamp('2026-12-23 22:00Z')
    entry, = [e for e in tv['events'] if e.get('country')=='KR' and
              e.get('title')=='Inflation Rate YoY' and e.get('referencePeriod')=='Dec 2026']
    assert entry['forecast'] is None and pd.Timestamp(entry['date'])==pd.Timestamp('2026-12-30 23:00Z')
    op = json.loads((HOME/'sean1027lee-hub_public_data_korea.json').read_bytes())
    assert pd.Timestamp(op['generatedAt']) < pd.Timestamp('2026-12-23 22:00Z')
    fuel = pd.DataFrame(op['history']).set_index('date')[['gasoline','diesel']]
    fuel.index = pd.to_datetime(fuel.index)
    assert fuel.index.equals(pd.date_range('2026-12-05',END))
    oil_move = (fuel.iloc[-1] / fuel.iloc[0] - 1) * 100

    k = pd.read_csv(HOME/'baebong3_data_prices.csv',parse_dates=['date'])
    k = k.loc[k.cls_code.eq(1) & k.date.between(HISTORY,END) & k.date.dt.day.le(23)]
    assert k.date.max()==END and k.price.gt(0).all()
    panel = k.pivot(index='date',columns=['cat_code','item_code','kind_code','rank_code','unit'],
                    values='price').dropna(axis=1)
    dates = panel.groupby(panel.index.month).size().to_dict()
    assert dates == {11:15,12:14}
    avg = panel.groupby(panel.index.month).mean()
    rel = 100*(avg.loc[12]/avg.loc[11]-1)
    veg, fruit = rel.loc[200],rel.loc[400]
    yr = 100*(cpi.loc[HISTORY]/cpi.loc[HISTORY-pd.DateOffset(years=1)]-1)
    return (f'**Current data.** Opinet national petrol and diesel, 5–23 Dec 2026, moved '
            f'{fmt(oil_move.gasoline,1)}% and {fmt(oil_move.diesel,1)}% (19 daily quotes each). '
            f'KAMIS retail vegetables rose {fmt(veg.mean(),1,False)}% ({len(veg)} lines) and fruit '
            f'{fmt(fruit.mean(),1,False)}% ({len(fruit)} lines). Equal-weight price relatives compare '
            '1–23 Dec (14 survey days) with 1–23 Nov (15), holding product, variety, grade and unit constant. '
            f'Utilities and public services ran at {fmt(yr.utilities,1)}% and {fmt(yr.public,1)}% YoY in Nov. '
            'December tariffs are unverified. The retail histories are too short to score.')


def plot(frame, dec, mae):
    f, ax = chart('Korea CPI · December consensus errors were smaller on average',
                  'Last common close by 23 Dec → reported December YoY CPI   ·   Absolute error, percentage points   ·   2015–25',
                  height=4.3)
    ix = np.arange(len(dec))
    for dx, col, color, name in [(-.18,'rule_error', BRICK,'Component rule'),
                                 (.18,'poll_error',NAVY,'Consensus')]:
        y = dec[col].abs().to_numpy()
        ax.bar(ix+dx, y, color=color, width=.31,
               label=f'{name}   {mae.at["Decembers",col]:.3f} pp mean absolute error')
        for i,value in zip(ix+dx,y):
            if value==0.:
                ax.text(i,.007,'0',color=color,ha='center',va='bottom',fontsize=8.1)
    ax.set_xticks(ix,dec.index.year.astype(str))
    ax.set_yticks([0,.1,.2,.3,.4],labels=['0','0.1','0.2','0.3','0.4'])
    ax.set_ylim(0,.495)
    ax.set_xlim(-.65,len(dec)-.35)
    ax.legend(loc='upper center',ncol=2,fontsize=9)
    finish(f,12,f'All {len(frame)} reference months, Mar 2015–Nov 2026, same cut and endpoint. Mean absolute error '
           f'{mae.at["All months","rule_error"]:.3f} pp vs {mae.at["All months","poll_error"]:.3f} pp. '
           f'All {len(dec)} December surveys are retrospective calendar records. Sources include C03 calendars, ECOS and market closes.')


def publish(frame, dec, mae, observation):
    rows=[]
    for name, x in zip(mae.index,[dec,frame]):
        stat=mae.loc[name]
        label = 'December 2015–25' if name=='Decembers' else 'All months · Mar 2015–Nov 2026'
        rows.append([label, len(x), f'{stat.rule_error:.3f}', f'{stat.poll_error:.3f}',
                     fmt(x.rule_error.mean(),3),fmt(x.poll_error.mean(),3)])
    grid=table(['Reference month','n','Rule MAE','Consensus MAE','Rule bias','Consensus bias'],rows)
    body = [
        '## 12. Korea CPI · Thu 31 Dec, 07:00 SGT',
        '**No December 2026 estimate.** The rule lost to consensus in both comparisons. '
        'The 23 Dec Trading Economics calendar puts 3.1% in '
        'its forecast field and leaves consensus blank. TradingView also shows no survey.',
        '**Last common Seoul FX and Brent close by day 23 → reported YoY CPI for that month.** Errors in pp. '
        'MAE is mean absolute error. Bias is mean signed error (estimate less print). Polls can be later.',
        grid, observation,
        '**Rule.** Fit monthly petroleum inflation to changes in mean Brent in KRW over days 1–23 '
        'of this month and the last, using the prior 60 months. Average the previous five same-month moves '
        'for food and the residual basket. Hold utilities and public services flat. Apply 2022 weights to revised '
        'ECOS history and round headline YoY to 0.1 pp. Seasonal story unknown.',
        '![Paired December absolute errors in Korean headline CPI](charts/t12.png)',
        f'[Paired errors](code/t12_errors.csv) · [Dated inputs](code/t12_sources.csv) · '
        '[Seoul FX](code/seoul_sources.csv) · [Brent](code/market_sources.csv). '
        f'{int(frame.timing.eq("retrospective").sum())}/{len(frame)} C03 calendar records are retrospective, '
        f'including all {len(dec)} Decembers. C03 combines Investing.com, Trading Economics, reported surveys and FinancialJuice. '
        '**Sources wanted** — a dated December poll, longer Opinet and KAMIS histories and December tariff notices. '
        'Direct Korean agency sites are outside the allowlist.'
    ]
    m, b = mae.loc['Decembers'], mae.loc['All months']
    item = dict(topic='Korea December CPI nowcast',
                headline=f'From the last common Seoul FX and Brent close by 23 Dec to reported December YoY CPI, 2015–25, '
                         f'mean absolute error was {m.rule_error:.3f} pp vs {m.poll_error:.3f} pp for consensus.',
                n=len(dec),base_rate=f'Across all {len(frame)} reference months Mar 2015–Nov 2026, '
                                     f'{b.rule_error:.3f} pp vs {b.poll_error:.3f} pp at the same horizon.',
                caveat=f'All {len(dec)} December surveys are retrospective. Revised CPI inputs and fixed 2022 weights. '
                       'No dated December 2026 poll verified by 23 Dec.',
                assets=['Korea headline CPI YoY','Petroleum','Food','Utilities','Public services'],
                as_of=str(END.date()),why_rejected='Falling pump prices and rising produce prices pointed in opposite directions. The '
                f'component rule missed December by {m.rule_error:.3f} pp on average in absolute terms, compared '
                f'with {m.poll_error:.3f} pp for consensus. Stopped without a December 2026 estimate.')
    (WORK/'t12.md').write_text('\n\n'.join(body)+'\n')
    (WORK/'t12.json').write_text(json.dumps(item,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    panel, cpi, weight = inputs()
    observation = observed(cpi)
    oil = market()
    frame, dec, mae = score(panel,cpi,weight,oil)
    plot(frame,dec,mae)
    publish(frame,dec,mae,observation)
