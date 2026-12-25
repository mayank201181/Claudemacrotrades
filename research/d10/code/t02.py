"""D10 §2. Run from research/d10 after common market generation. All times New York."""
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import price, states, record, report_states, table, fmt, NAVY, TEAL, GREY
from sources import WORK, CODE, END, CHARTS, NY
from t02_inputs import inputs, forecast_history, calendars, DIR, CAP, HOME, MIX, TICKERS

TITLE = 'US core capital-goods orders and new home sales'
ASSETS = {'US2Y': '2y', 'US10Y': '10y', 'DXY': 'DXY', 'SPX': 'SPX'}
NAMES = {CAP: 'Core orders', HOME: 'Home sales', MIX: 'Joint morning'}
WINDOW = 'Prior close → release-day close (D0) / next trading close (+1), both cumulative.'


def export(frame, name):
    frame.to_csv(CODE / ('t02_' + name + '.csv'), index=False, float_format='%.10g',
                 date_format='%Y-%m-%d', lineterminator='\n')


def move(asset, start, end):
    return (100 * (end - start) if asset.startswith('US') else 100 * (end / start - 1))


def daily(series):
    full, lookups = {}, {}
    for asset in ASSETS:
        mark = price(asset)
        assert mark.index[-1] == END and mark.index[-2] == END - pd.Timedelta(days=1)
        marks = mark.index.to_series()
        local = mark.index < pd.Timestamp('2026-12-16') if asset == 'DXY' else None
        setup = states(asset, kind='yield' if asset.startswith('US') else 'price', local=local)
        features = setup.shift()
        features['event'] = marks
        features['next_close'] = marks.shift(-1)
        for key, close in [('D0', mark), ('+1', mark.shift(-1))]:
            features[key] = move(asset, mark.shift(), close).round(8)
        for key, d in series.items():
            joined = d.join(features)
            assert joined.pre.notna().all() and (joined.pre < joined.event).all()
            assert (joined.event - joined.pre).dt.days.max() <= 5
            assert (joined.next_close - joined.event).dt.days.max() <= 5
            full[key, asset] = joined
            base = joined.loc[joined.index < END]
            assert base[['D0', '+1']].notna().all().all()
            unit = 'bp' if asset.startswith('US') else '%'
            rule = ('At least 1.5 SD below consensus.' if key != MIX else
                    'Either growth series missed and no same-morning inflation print missed.')
            suffix = ('CMT near 15:30.' if unit == 'bp' else
                      'Cash index.' if asset == 'SPX' else 'Vendor date mark, 17:00 from 16 Dec 2026.')
            window = (f'{rule} {base.index[0]:%d %b %Y}–{base.index[-1]:%d %b %Y}. {WINDOW} '
                      f'{unit}, NY. {suffix} All surveyed comparable dates include the selected events. '
                      'Target from 22 Dec 2026 closes. The 23 Dec releases are shown separately.')
            lookups[key, asset] = record('02', asset, base[base.signal], setup.iloc[-2], ['D0', '+1'],
                                          window, f'{NAMES[key]} · {ASSETS[asset]}', base=base)
    return full, lookups


def extract(series):
    """Only record a mark observed before the announcement and +30 to +60 minutes after.
    08:30 SPX is closed. The TNX 09:20/10:20 hourly grid cannot bracket a 10:00 print
    within +30 to +60. Avoid manufacturing a 10:00 mark from an overlapping bar.
    """
    raw = {}
    for asset, sym in TICKERS.items():
        for tf in ['5m', '1h']:
            path = DIR / f'{sym}_{tf}.json'
            if not path.exists():
                return pd.read_csv(CODE / 't02_bars.csv', parse_dates=['event'])
            q, = json.loads(path.read_text())['chart']['result']
            assert q['meta']['symbol'] == sym
            ix = pd.to_datetime(q['timestamp'], unit='s', utc=True).tz_convert(NY)
            assert ix.is_unique and ix.is_monotonic_increasing
            bar = pd.DataFrame(q['indicators']['quote'][0], index=ix)
            raw[asset, tf] = bar.loc[:END.tz_localize(NY) + pd.Timedelta(hours=17)]
    clocks = set((day, t) for d in series.values() for day, t in d.time.items()
                 if day >= pd.Timestamp('2024-12-24'))
    observed = []
    spx_close = price("SPX")
    for day, tm in sorted(clocks):
        for asset in TICKERS:
            if asset == 'SPX' and tm < '09:30':
                continue
            for tf in ['5m', '1h']:
                bars = raw[asset, tf]
                day_ny = day.tz_localize(NY)
                when = pd.Timestamp(f'{day:%F} {tm}', tz=NY)
                if when <= bars.index.min():
                    continue
                cut = {'SPX': '16:00', 'US10Y': '15:00', 'DXY': '17:00'}[asset]
                last = pd.Timestamp(f'{day:%F} {cut}', tz=NY)
                if tf == '5m':
                    step = pd.Timedelta(minutes=5)
                    if when.minute % 5:
                        continue
                    start, end = when, when + pd.Timedelta(hours=1)
                    begin = bars.close.get(start - step)
                    shortly = bars.close.get(end - step)
                    final = bars.close.get(last - step)
                else:
                    # Coarser windows include at most 30 minutes before the scheduled print.
                    if tm not in ['08:30', '10:00'] or (asset == 'US10Y' and tm == '10:00'):
                        continue
                    if asset == 'DXY':
                        end = when.floor('h') + pd.Timedelta(hours=1)
                        start = end - pd.Timedelta(hours=1)
                        begin = bars.close.get(start - pd.Timedelta(hours=1))
                        shortly = bars.close.get(start)
                        final = bars.close.get(last - pd.Timedelta(hours=1))
                    else:
                        start = day_ny + pd.Timedelta(minutes=500 if asset == 'US10Y' else 570)
                        end = start + pd.Timedelta(hours=1)
                        begin, shortly = bars.open.get(start), bars.close.get(start)
                        final = bars.close.get(start + pd.Timedelta(hours=6))
                if asset == "SPX":
                    final = spx_close.get(day)  # Official cash close supersedes the last intraday tick.
                if any(pd.isna(x) for x in [begin, shortly, final]):
                    continue
                assert day_ny <= start <= when < end <= last and 30 <= (end-when).seconds/60 <= 60
                observed.append(dict(asset=asset, event=day, time=tm, bars=tf,
                                     start=start.strftime('%H:%M'), early=end.strftime('%H:%M'),
                                     close=cut, before=round(begin, 4), first=round(shortly, 4),
                                     final=round(final, 4)))
                break
    marks = pd.DataFrame(observed)
    assert not marks.duplicated(['asset', 'event', 'time']).any()
    export(marks, 'bars')
    return marks


def intraday(series):
    marks = extract(series)
    frames = []
    for key, d in series.items():
        x = marks.merge(d.reset_index()[['event', 'time', 'signal']], on=['event', 'time'],
                        how='inner', validate='many_to_one')
        x['sample'] = NAMES[key]
        for asset in TICKERS:
            filt = x.asset.eq(asset)
            for col, name in [('first', 'early_move'), ('final', 'close_move')]:
                x.loc[filt, name] = move(asset, x.loc[filt, 'before'], x.loc[filt, col]).round(8)
        frames.append(x)
    result = pd.concat(frames, ignore_index=True)
    return result



def intraday_states(intra, full):
    """Give each sampled intraday clock its own base. Do not pool mismatched hours."""
    keys={v:k for k,v in NAMES.items()}
    clocks=['sample','asset','time','start','early','close']
    for (name,asset,release,start,early,close),g in intra.loc[intra.event<END].groupby(clocks):
        if not g.signal.any():
            continue
        f=full[keys[name],asset]
        subset=g.set_index('event')[['early_move','close_move']]
        b=f.loc[subset.index].join(subset)
        assert (b.signal.sum()==g.signal.sum()) and b.pre.lt(b.event).all()
        u='TNX in bp' if asset=='US10Y' else 'index return in %'
        window=(f'{name} at {release} NY. {start} to {early} and {close} on the release date, {u}. '
                f'{b.event.min():%d %b %Y}–{b.event.max():%d %b %Y}. Base uses the same bar times. '
                'State at the preceding close. Sparse windows can leave too few varying features to rank.')
        b['context']=release+' NY'
        label=f'{name} · {ASSETS[asset]} · {release} NY, {start} → {early} / {close}'
        record('02',asset,b[b.signal],f.loc[END],['early_move','close_move'],window,label,base=b)
    report_states('02', TITLE)


def kept(x):
    """Share of original absolute bp left on the same side, capped at 100% per event."""
    amt = (np.sign(x.D0) * x['+1']).clip(lower=0, upper=x.D0.abs())
    return int(amt.sum()), int(x.D0.abs().sum())


def buckets(frame):
    return [frame[frame.signal], frame[~frame.signal], frame]


def label(x, digits=1):
    return fmt(x, digits, signed=True)


def windows(intra, full, data):
    """Clock- and sample-matched comparisons, with the current day isolated."""
    rows = []
    groups = ['sample', 'asset', 'time', 'start', 'early', 'close']
    for (name, asset, time, start, early, close), grp in intra.groupby(groups, sort=False):
        g, now = grp[grp.event < END], grp[grp.event == END]
        if g.empty:
            continue
        digs = 1 if asset == 'US10Y' else 2

        def describe(sub):
            if sub.empty:
                return '— (0)'
            parts = []
            for col in ['early_move', 'close_move']:
                x = sub[col]
                parts.append(f'{label(x.median(), digs)} · {(x<0).sum()}/{len(x)} · '
                             f'{fmt(x.abs().median(), digs, False)}')
            return '<br>'.join(parts)

        rows.append([f'{name} · {ASSETS[asset]}<br>{g.event.min():%d %b %Y}–{g.event.max():%d %b %Y}',
                     f'{time}<br>{start} → {early} / {close}', *[describe(z) for z in buckets(g)], describe(now)])
    bars = table(['Release · asset / history', 'Print / NY marks', 'Selected', 'Ordinary', 'All', '23 Dec 2026'], rows)
    detail = []
    for key in NAMES:
        for asset in ASSETS:
            d = full[key, asset]
            digits = 1 if asset.startswith('US') else 2
            groups = buckets(d[d.index < END])
            for h in ('D0', '+1'):
                stats = []
                for sub in groups:
                    x = sub[h]
                    stats.append(f'{label(x.median(), digits)} · {(x<0).sum()}/{len(x)} · '
                                 f'{fmt(x.abs().median(), digits, False)}')
                detail.append([NAMES[key], ASSETS[asset] + ' ' + h, *stats])
    daily_table = table(['Release', 'Mark', 'Selected', 'Ordinary', 'All'], detail)
    years = []
    for key in NAMES:
        d = full[key, 'US10Y']
        base = d[d.index < END]
        cells = []
        for sub in buckets(base):
            left, total = kept(sub)
            cells.append(f'{left}/{total} bp = {left/total:.0%} (n={len(sub)})')
        years.append([NAMES[key], f'{base.index.min():%d %b %Y}–{base.index.max():%d %b %Y}', *cells])
    retain = table(['Release', 'History', 'Selected', 'Ordinary', 'All'], years)
    survey = data.loc[data.event == END]
    forecast = table(['23 Dec NY', 'Series', 'Actual', 'Consensus', 'Difference', 'Prior SD (n)', 'Difference / SD'],
                     [[a.time, a.series, f'{a.actual:g}', f'{a.survey:g}', label(a.surprise) + ' ' + a.unit,
                       f'{a.sd:.3f} ({int(a.prior_n)})', label(a.z, 2)] for a in survey.itertuples()])
    sample = data[data.series.eq(CAP)]
    no_survey = int(sample.source.str.contains('ics').sum())
    orders = data.loc[data.series.eq(CAP) & data.event.lt(END) & data.z.le(-1.5), 'event']
    sales = data.loc[data.series.eq(HOME) & data.event.lt(END) & data.z.le(-1.5), 'event']
    assert not set(orders).intersection(sales)
    note = f"""# 02 · US orders and home sales

[Scan](../stands_out.md) · [Pre-event splits and neighbours](t02_states.md) · [Inputs and retrieval timestamps](t02_sources.csv) · [Survey ledger](t02_surprises.csv) · [Sampled bars](t02_bars.csv) · [Daily windows](t02_daily.csv)

## Which surprise

{forecast}

- Orders mean nondefence capital goods excluding aircraft, m/m. The [ForexFactoryScraper calendar](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) has core durables excluding transport, a different series. Use its USD new home sales (thousand SAAR) and inflation figures from 2007 through the November 2026 releases.
- For orders use the Investing.com calendar archived by XAUUSD-Calendar-Agent from October 2013 to June 2026. Keep only 08:30 New York advance prints with a forecast, checked against Forex Factory durable goods dates. Fill {no_survey} missing forecasts from pre-release obeya economic calendars. Use TradingView’s exact series from July 2026. For 23 December, the 07:15 UTC TradingView capture precedes orders and the 21 December QuarkFX Forex Factory capture precedes housing and inflation. Actuals come from the 23 December 20:41 UTC TradingView snapshot. Earlier retrospective surveys may include revisions.
- Divide actual less consensus by the sample SD of that series’ survey errors over the preceding three calendar years, excluding the current release. Require 12 previous monthly or eight quarterly observations. Select orders and home sales separately at or below −1.5 SD. No earlier date met both tests.
- A joint morning requires at least one eligible growth release and at least one inflation release before noon NY. Either growth release must miss by any amount and every available inflation release must meet or beat consensus. Include monthly CPI and PPI (headline and core), core PCE and the quarterly GDP price index, by vintage. Count a date once, using the first growth miss and last inflation reading, whichever came later. Other joint dates use the first growth miss if there was one, else the first growth report, and the last inflation reading. These groups can overlap the single-series samples.
- Ordinary means other eligible releases of the same type. All includes the selected dates. Keep 23 December separate throughout. Every reaction is descriptive. Simultaneous GDP, claims and inflation releases can dominate the 08:30 move.

## Intraday

Each line gives **signed median · down count/n · median absolute move** in bp (10y) or % (indices), first to the early mark and then to the close, both from the printed start. NY dates and clocks match within rows. The single 23 December print uses its own observed path. A dash means no qualifying path.

{bars}

Yahoo Finance 5-minute data uses the bar ending immediately before the print through +60 minutes. Older hourly data starts up to 30 minutes early and ends 30–60 minutes afterwards. TNX uses the last bar through 15:00, DXY the 17:00 mark and SPX the 16:00 cash close. A 10:00 release cannot be aligned to the hourly TNX grid at +30 to +60. At 08:30 the cash equity market is closed. No intraday 2y yield was verified. Incomplete paths are omitted from this table only. The frozen bar extract allows replay after Yahoo’s lookback expires.

## Daily comparison

**Prior close → release-day (D0) / next trading close (+1)**, both cumulative. Keep dates with an intraday measurement in the daily comparison. Cells give signed median · down count/n · median absolute move in bp for Treasury CMTs near 15:30 and % for indices. DXY uses the vendor daily mark through 15 Dec 2026 and 17:00 NY from 16 Dec. SPX uses the cash close. Dates are the release spans in the retention table below.

{daily_table}

## How much of the 10y move remained

For each date keep only the portion of the D0 move still present in its original direction at +1, capped at the original magnitude. Divide the sum retained by the sum of absolute D0 bp. An extension counts as fully retained, a reversal as zero, and a flat day adds no bp. Same prior-close anchor for both endpoints.

{retain}
"""
    (CODE / 't02_windows.md').write_text(note)


def plot(full):
    fig, ax = plt.subplots(figsize=(9.8, 4.4))
    fig.subplots_adjust(left=.265, right=.763, top=.79, bottom=.19)
    fig.text(.035, .94, 'How much of the US 10y move survived the next close?', fontsize=15, weight='bold')
    fig.text(.035, .87, 'Prior close → release close (D0) and next close (+1)  ·  Aggregate share of absolute D0 bp retained',
             fontsize=9.6, color=GREY)
    captions = ['Selected', 'Ordinary', 'All releases']
    colors = [TEAL, '#92acbc', NAVY]
    for i, key in enumerate(NAMES):
        d = full[key, 'US10Y']
        hist = d[d.index < END]
        y = 6 - 3*i
        fig.text(.035, .704 - i*.198, NAMES[key], fontsize=11, weight='bold')
        fig.text(.035, .655 - i*.198, f'{hist.index[0]:%d %b %Y}–{hist.index[-1]:%d %b %Y}',
                 fontsize=8.4, color=GREY)
        for j, sub in enumerate(buckets(hist)):
            left, total = kept(sub)
            fraction = 100*left/total
            mark = y + .72*(1-j)
            ax.barh(mark, fraction, color=colors[j], height=.54)
            ax.text(103, mark, f'{captions[j]}   {fraction:.0f}%   (n={len(sub)})',
                    fontsize=8.8, va='center', color=colors[j] if j != 1 else GREY)
    ax.set(xlim=(0, 100), ylim=(-1.56, 7.56), yticks=[], xticks=[0, 25, 50, 75, 100],
           xticklabels=['0%', '25%', '50%', '75%', '100%'])
    ax.grid(axis='x')
    ax.spines['bottom'].set_visible(False)
    fig.text(.035, .064, 'Reversals retain zero. Extensions retain 100%. Single-series misses ≥1.5 SD. Joint = either miss of any size with inflation at or above consensus.',
             fontsize=8.15, color=GREY)
    fig.text(.035, .025, 'US CMT marks, Forex Factory, Investing.com, obeya and TradingView  ·  23 Dec 2026 excluded pending the next close.',
             fontsize=8.15, color=GREY)
    fig.savefig(CHARTS / 't02.png', dpi=170, bbox_inches='tight', pad_inches=.13, facecolor='white')
    plt.close(fig)


def summary(data, series, full, lookups, intra):
    rows = []
    for key in NAMES:
        sample = full[key, 'US10Y']
        pool = sample[sample.index < END]
        for i, sub in enumerate(buckets(pool)):
            cells = []
            for asset in ASSETS:
                x = full[key, asset].loc[sub.index]
                digs = 1 if asset.startswith('US') else 2
                cells.append(' / '.join(label(x[h].median(), digs) for h in ['D0', '+1']))
            left, total = kept(sub)
            name = f'**{NAMES[key]}**' if i == 0 else ['','Ordinary','All'][i]
            rows.append([name, len(sub), *cells, f'{(sub.D0<0).sum()} / {(sub["+1"]<0).sum()}', f'{left/total:.0%}'])
    box = table(['Release','n','2y bp','10y bp','DXY %','SPX %','10y ↓ count','10y retained'], rows)
    homes = full[HOME, 'US10Y']
    hs = homes[(homes.index < END) & homes.signal]
    up, down = hs[hs.w > 0], hs[hs.w < 0]
    nearest = lookups[HOME, 'US10Y'].iloc[0]
    cap = series[CAP].loc[END]
    sales = series[HOME].loc[END]
    today = intra[intra.event.eq(END)].set_index(['sample', 'asset'])
    def path(name, asset):
        r = today.loc[(NAMES[name], asset), :]
        digs = 1 if asset == 'US10Y' else 2
        return f'{label(r.early_move, digs)}/{label(r.close_move, digs)}' + ('bp' if asset == 'US10Y' else '%')
    assert len(hs) == 15 and len(homes)-1 == 223 and (hs.D0 < 0).sum() == 10
    assert (homes.loc[homes.index < END, 'D0'] < 0).sum() == 104
    assert (len(up),len(down)) == (8,7)
    assert (hs.D0.median(), hs['+1'].median()) == (-1, -3)
    assert (homes.loc[homes.index < END, ['D0','+1']].median() == 0).all()
    headline = ('US 10y fell on 10/15 large home-sales misses from the prior close to D0. '
                'The cumulative median was −1bp at D0 and −3bp at the next close.')
    base_rate = ('104/223 declines on all comparable home-sales releases, median 0bp at both closes '
                 '(28 Jan 2008–25 Nov 2026).')
    caveat = 'Only two earlier core-orders misses of this size. No earlier date had both misses this large. Other data shared the morning.'
    body = f"""## 2. US core capital-goods orders and new home sales

**The 10y fell on 10/15 large housing misses vs 104/223 releases. When inflation held up, it fell on 5/15 growth misses vs 24/61 joint mornings.** No prior morning had both misses this large. On 23 Dec, nondefence capital orders ex aircraft printed {label(cap.actual)}% vs {label(cap.survey)}% ({label(cap.z,2)} SD) and new home sales {int(sales.actual)}k vs {int(sales.survey)}k ({label(sales.z,2)} SD). Core PCE matched and the GDP price index beat.

**23 Dec NY, just before print → +60 minutes / close.** At 08:30, TNX {path(CAP,'US10Y')} and DXY {path(CAP,'DXY')}. At 10:00, TNX {path(HOME,'US10Y')}, DXY {path(HOME,'DXY')} and SPX {path(HOME,'SPX')}. Closes at 15:00, 17:00 and 16:00 respectively. Both CMT yields rose 1bp from 22 to 23 Dec. The 24 Dec close is pending. [Intraday comparisons, ordinary days and absolute moves](code/t02_windows.md)

**Prior close → D0 / next close**, cumulative medians and 10y decline counts. Orders from 28 Oct 2014, housing from 28 Jan 2008, joint from 26 Nov 2008, all through 25 Nov 2026. Single-series misses ≥1.5 own trailing three-year SD. Joint means either growth series missed by any amount and all same-morning CPI, PPI, core PCE or GDP price readings met or beat. Ordinary excludes the selected dates. Retained is the share of absolute D0 bp still present at +1. Reversals count as zero, extensions as 100% and flat D0s add no bp.

{box}

**Pre-release split.** The 10y rose over five sessions into 22 Dec. After comparable rises, housing misses saw a {label(up.D0.median())}bp D0 median (n={len(up)}) vs {label(down.D0.median())}bp after declines (n={len(down)}) and 0bp across all 223 releases. The closest setup on {nearest.event:%d %b %Y} went {label(nearest.D0,0)}/{label(nearest['+1'],0)}bp. [All pre-event splits and five nearest where available](code/t02_states.md)

ForexFactoryScraper supplies housing and inflation since 2007. Its core durables exclude transport. The exact capital-goods series uses Investing.com, obeya and TradingView. Most earlier surveys are retrospective. [Dated sources](code/t02_sources.csv)

![Share of absolute release-day 10y change retained at the following close](charts/t02.png)
"""
    (WORK / 't02.md').write_text(body)
    digest = dict(topic=TITLE, headline=headline, n=len(hs), base_rate=base_rate, caveat=caveat,
                  assets=list(ASSETS), as_of='2026-12-23',
                  why_rejected=('A housing miss often coincided with a rally, but on growth-miss mornings with '
                                'inflation at or above consensus, the 10y fell only 5/15 times vs 24/61 '
                                'on all such co-release dates. Both D0 medians were 0bp.'))
    (WORK / 't02.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False) + '\n')
    (WORK / 't02.bullet').write_text('**US 10y** fell on 10/15 large home-sales misses vs 104/223 releases '
        '(28 Jan 2008–25 Nov 2026, prior close → D0). No earlier date also had a ≥1.5 SD core-orders miss.\n')


if __name__ == '__main__':
    inputs()
    data = forecast_history()
    series = calendars(data)
    full, lookups = daily(series)
    intra = intraday(series)
    intraday_states(intra,full)
    relevant = data.series.isin([CAP, HOME]) | data.event.isin(series[MIX].index)
    export(data[relevant], 'surprises')
    ledger = []
    for key in NAMES:
        f = series[key][['time', 'signal']].copy()
        f['sample'] = NAMES[key]
        for asset in ASSETS:
            for c in ['pre', 'next_close', 'D0', '+1']:
                f[asset + '_' + c] = full[key, asset][c]
        ledger.append(f.reset_index())
    export(pd.concat(ledger, ignore_index=True), 'daily')
    windows(intra, full, data)
    plot(full)
    summary(data, series, full, lookups, intra)
