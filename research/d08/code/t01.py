"""Core PCE, leveraged USD positioning and the next scheduled FOMC. Run after markets.py."""
import numpy as np
import pandas as pd

from common import (CODE, END, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record,
                    split, states, table)
from sources import NY
from t01_pricing import DIR, DUE, forecast, inputs, live_step
from t01_releases import panel

ASSETS = ('DXY', 'EURUSD', 'USDJPY', 'AUDUSD', 'US2Y')
EVENT = DUE.tz_convert(NY).tz_localize(None).normalize()
SIGNS = ('Soft', 'In line', 'Hot')
HORIZONS = ['D0', 'D5']
LABELS = ['DXY', 'EURUSD', 'USDJPY', 'AUDUSD', 'US 2y bp']
RANKS = {'g10_rank': 'IMM G10', 'ice_rank': 'ICE DXY', 'ten_rank': 'IMM ten'}


def save(x, name):
    x.to_csv(CODE / f't01_{name}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def observations(asset, p):
    """Replay C12 on each observed market calendar. Quotes are in the direction requested."""
    x = price(asset)
    rate = asset == 'US2Y'
    features = states(asset, kind='yield' if rate else 'price')
    j = x.index.searchsorted(p.index)
    assert j.min() > 0 and j.max() + 5 < len(x) and x.index[-1] == END
    pre = x.index[j - 1]
    assert (pre < p.index).all() and (x.index[j] >= p.index).all()
    assert (p.index-pre).days.max() <= 7 and (x.index[j+5]-x.index[j]).days.max() <= 13
    a = features.loc[pre].set_axis(p.index)
    if asset in ('EURUSD', 'USDJPY', 'AUDUSD'):
        assert a.pre.eq(p.fx_cut).all()
    if rate:
        assert a.pre.eq(p.y5_end).all() and np.allclose(a.y5, p.y5_bp)
    a = a.join(p[['release_utc', 'surprise', 'timing', 'sign', 'g10_rank', 'ice_rank', 'ten_rank',
                  'meeting', 'quote_date', 'priced_bp', 'hike_pct', 'over70']])
    a['event'] = a.index
    a['context'] = [f'{fmt(r.surprise, 1)} pp · p{r.g10_rank:.1f} · {r.hike_pct:.1f}%'
                    for r in p.itertuples()]
    for n in [0, 5]:
        a[f'end{n}'] = x.index[j+n]
        start, end = x.values[j-1], x.values[j+n]
        a[f'D{n}'] = (100 * (end - start)).round(8) if rate else 100 * (end / start - 1)
    clock = 'CMT, about 15:30 NY' if rate else 'vendor daily proxy' if asset == 'DXY' else '17:00 NY'
    units = 'bp changes' if rate else 'simple % returns in quoted direction'
    window = (f'Core PCE m/m, {clock}. Last mark before the announcement to first after (D0) and '
              f'fifth following mark (D5), both from that same start. Outcomes are {units}. '
              'Event labels show the realized surprise, IMM G10 dollar rank and next-meeting hike pricing.')
    nearest = record('01', asset, a, features.iloc[-1], HORIZONS, window)
    assert len(nearest) == 7
    return a


def tape(p, eur):
    """Exact EURUSD minute bars around every negative core PCE surprise."""
    out = []
    for event, r in p.loc[p.surprise.lt(0)].iterrows():
        x = pd.read_parquet(DIR / f'EURUSD-{event:%Y-%m}.parquet')
        x.index = pd.to_datetime(x.time, unit='s', utc=True)
        assert x.index.is_unique
        t = pd.Timestamp(r.release_utc)
        close = event.tz_localize(NY) + pd.Timedelta(hours=17)
        minute = pd.Timedelta(minutes=1)
        before, early, later = (x.close.at[t+(n-1)*minute] for n in (0, 5, 30))
        marks = x.close[(x.index < close) & (x.index >= close - 5*minute)].sort_index()
        assert len(marks) and t + 30*minute < marks.index[-1]
        lag = (close - minute - marks.index[-1]) / minute
        assert lag in (0, 1, 2)
        origin = eur.at[event, 'level']
        end = marks.iloc[-1]
        assert np.isclose(100 * (end/origin - 1), eur.at[event, 'D0'], atol=1e-7)
        assert event == eur.at[event, 'end0']
        out.append(dict(event=event, pre=eur.at[event, 'pre'], release_utc=r.release_utc,
                        pre_bar_utc=(t-minute).isoformat(), bar30_utc=(t+29*minute).isoformat(),
                        last_bar_utc=marks.index[-1].isoformat(), early_minutes=lag,
                        D0=eur.at[event, 'D0'],
                        prev_to_print=100*(before/origin-1), first5=100*(early/before-1),
                        first30=100*(later/before-1), print_to_close=100*(end/before-1),
                        after30=100*(end/later-1)))
    m = pd.DataFrame(out).set_index('event')
    assert np.allclose((1+m.prev_to_print/100)*(1+m.first30/100)*(1+m.after30/100), 1+m.D0/100)
    return m.join(p[['surprise', 'timing', *RANKS, 'hike_pct', 'payroll', 'payroll_print', 'payroll_expected',
                     'gdp', 'gdp_print', 'gdp_expected', 'durables', 'durables_print', 'durables_expected']])


def groups(p):
    all_dates = pd.Series(True, index=p.index)
    yield 'All', all_dates
    yield 'Pre-release archive', p.timing.eq('pre_release')
    yield 'GDP + durables', p.gdp_durables
    yield 'Hike >70%', p.over70
    yield 'Hike ≤70%', ~p.over70
    for key, name in RANKS.items():
        for bucket, take in [('>90', p[key].gt(90)), ('≤90', p[key].le(90))]:
            yield f'{name} {bucket}', take
            yield f'{name} {bucket} · hike >70%', take & p.over70
            yield f'{name} {bucket} · hike ≤70%', take & ~p.over70
            yield f'{name} {bucket} · pre-release archive', take & p.timing.eq('pre_release')


def strata(p, markets):
    records, extra = [], []
    for asset, series in markets.items():
        soft = split(series.loc[p.sign.eq('Soft')], HORIZONS)
        extra.append(soft.assign(asset=asset))
    save(pd.concat(extra), 'soft_splits')
    for name, take in groups(p):
        for sign in ('Any', *SIGNS):
            use = take if sign == 'Any' else take & p.sign.eq(sign)
            for asset, a in markets.items():
                for h in HORIZONS:
                    y = a.loc[use, h].dropna()
                    records.append(dict(group=name, sign=sign, asset=asset, outcome=h,
                                        n=len(y), pre_captured=p.loc[y.index, 'timing'].eq('pre_release').sum(),
                                        median=y.median(), mean=y.mean(), up=(y>0).sum(), down=(y<0).sum(),
                                        flat=(y==0).sum(), low=y.min(), high=y.max()))
    df = pd.DataFrame(records)
    save(df, 'strata')
    return df.set_index(['group', 'sign', 'asset', 'outcome']).sort_index()


def grid(cells, requests):
    rows = []
    for name, sign in requests:
        group = cells.loc[(name, sign)]
        assert group.n.nunique() == 1
        row = [sign, name, int(group.n.iat[0])]
        for asset in ASSETS:
            row.append(' / '.join(fmt(group.at[(asset, h), 'median'], 1 if asset == 'US2Y' else 2)
                                  for h in HORIZONS))
        rows.append(row)
    return table(['Print', 'Pre-release group', 'n', *LABELS], rows)


def headline_chart(soft):
    """A paired chart keeps calendar returns and a delayed entry tied to the same dates."""
    selected = soft.loc[soft.g10_rank.gt(90)]
    other = soft.loc[soft.g10_rank.le(90)]
    assert len(selected) == 5
    fig, ax = chart('Core PCE   ·   The two largest late EUR gains came with other misses',
                    'EURUSD % to 17:00 New York  ·  soft prints with an IMM G10 dollar rank above 90  ·  2012–26',
                    height=4.75)
    fig.subplots_adjust(left=.25, right=.967, bottom=.213, top=.735)
    rows = [*selected.iterrows(), (None, selected[['D0', 'after30']].median()),
            (None, other[['D0', 'after30']].median())]
    labels = []
    ax.grid(False)
    ax.grid(axis='x')
    ax.axvline(0, color=GREY, lw=1, alpha=.85)
    ax.axhspan(4.55, 6.5, color='#eef5f5', zorder=-2)
    for i, (d, r) in enumerate(rows):
        if d is not None:
            note = '  ·  payrolls' if pd.notna(r.payroll) else '  ·  GDP' if pd.notna(r.gdp) else ''
            labels.append(d.strftime('%d %b %Y') + note)
        else:
            labels.append(f'Crowded median  (n={len(selected)})' if i == 5 else f'Other median  (n={len(other)})')
        ax.plot([r.D0, r.after30], [i, i], c='#b3c6cd', lw=2)
        for field, color, marker in [('D0', NAVY, 'o'), ('after30', TEAL, 'D')]:
            x = r[field]
            side = -1 if x == min(r.D0, r.after30) else 1
            ax.scatter(x, i, color=color, s=41, edgecolor='white', linewidth=.65, marker=marker, zorder=3)
            ax.annotate(fmt(x), (x, i), xytext=(side * 8, 0), textcoords='offset points', va='center',
                        ha='right' if side < 0 else 'left', color=color, fontsize=9, weight='bold')
    ax.set(yticks=range(len(labels)), yticklabels=labels, ylim=(6.5, -.5), xlim=(-.79, 2.09),
           xticks=np.arange(-.5, 2.1, .5))
    fig.text(.25, .79, '●   From prior 17:00 NY', color=NAVY, weight='bold')
    fig.text(.59, .79, '◆   From 30 minutes after release', color=TEAL, weight='bold')
    finish(fig, '01', 'Co-releases at the same instant make attribution uncertain. All five crowded misses had ≤70% '
           'hike pricing. Four of five forecasts are retrospective. Sources · C03, Forex Factory, CFTC, OANDA.')


def intraday_summary(soft):
    cols = ['prev_to_print', 'first5', 'first30', 'print_to_close', 'after30', 'D0']
    rows = []
    for field, q, high, low in [('g10_rank', 90, 'IMM G10 >90', 'IMM G10 ≤90'),
                                ('ice_rank', 90, 'ICE >90', 'ICE ≤90'),
                                ('hike_pct', 70, 'Hike >70%', 'Hike ≤70%')]:
        for name, take in [(high, soft[field].gt(q)), (low, soft[field].le(q))]:
            x = soft[take]
            rows.append([name, len(x), *(fmt(x[k].median()) for k in cols), int(x.after30.gt(0).sum())])
    return table(['Soft only', 'n', 'Prior → t', 't → 5m', 't → 30m', 't → close', '30m → close',
                  'D0', 'Up after 30m'], rows)


def cases(crowded, eur, target, ref, implied):
    """Preserve all five episodes, including two with a rising 2y into the release."""
    rows = []
    for d, r in crowded.iterrows():
        state = eur.loc[d]
        stamp = pd.Timestamp(r.release_utc).tz_convert(NY).strftime('%d %b %Y %H:%M')
        rows.append([stamp, state.pre.date(), f'{fmt(state.w)} / {fmt(state.m)}', fmt(state.y5, 0),
                     f'{state.rv:.2f}', f'{state.pctile:.1f}', f'{state.g10_rank:.1f}', f'{state.hike_pct:.1f}',
                     fmt(r.prev_to_print), fmt(r.first30), fmt(r.after30), f'{fmt(r.D0)} / {fmt(state.D5)}'])
    rows.append(['Reference', target.pre.date(), f'{fmt(target.w)} / {fmt(target.m)}', fmt(target.y5, 0),
                 f'{target.rv:.2f}', f'{target.pctile:.1f}', f'{ref.g10_rank:.1f}', f'{implied:.1f}',
                 '—', '—', '—', '—'])
    return table(['Print NY', 'Pre', '5 / 21', '2y bp', 'RV×', 'EUR p', 'USD p', 'Hike %',
                  'Prior → t', 't → 30m', '30m → close', 'D0 / +5'], rows)


def report(p, ref, legs, markets, soft, cells):
    consensus, te, co = forecast()
    spread, bp, implied = live_step()
    eur = legs.loc['EURUSD']
    crowded = soft.loc[soft.g10_rank.gt(90)]
    rest = soft.loc[soft.g10_rank.le(90)]
    joint = p.loc[p.g10_rank.gt(90) & p.over70]
    assert list(joint.index.strftime('%Y-%m-%d')) == ['2018-08-30', '2026-11-25']
    assert joint.sign.eq('In line').all() and p.g10_n.eq(157).all()
    assert list(p.index[p.gdp_durables & p.sign.eq('Soft')]) == [pd.Timestamp('2026-05-28')]
    assert p.loc[p.gdp_durables].index.year.min() == 2026
    assert (markets['US2Y'].loc[crowded.index].D0 > 0).sum() == 3
    assert crowded.early_minutes.eq(0).all()
    assert (crowded.hike_pct <= 70).all() and crowded.surprise.eq(-.1).all()
    assert crowded.ice_rank.le(90).all() and (crowded.timing == 'pre_release').sum() == 1
    late = crowded.after30
    a, b = late.nlargest(2).index
    assert pd.notna(soft.at[a, 'payroll']) and pd.notna(soft.at[b, 'gdp'])
    biggest = crowded.D0.idxmax()
    assert biggest == pd.Timestamp('2012-06-29')
    d0 = cells.loc['IMM G10 >90', 'Soft', 'DXY', 'D0']
    loose = cells.loc['IMM G10 ≤90', 'Soft', 'DXY', 'D0']
    week = markets['EURUSD'].loc[soft.index]
    assert week.w.ne(0).all()
    week_down, week_up = week.loc[week.w < 0, 'D0'], week.loc[week.w > 0, 'D0']
    tenor = price('EURUSD')
    assert tenor.iloc[-1] < tenor.iloc[-6] and tenor.index[-6] == pd.Timestamp('2026-12-14')
    target = states('EURUSD').iloc[-1]
    assert target.y5 == 14 and target.w_start == pd.Timestamp('2026-12-14')
    front_up, front_other = week.loc[week.y5 > 0, 'D0'], week.loc[week.y5 <= 0, 'D0']
    assert len(front_up) + len(front_other) == len(soft)
    assert week.loc[crowded.index].y5.gt(0).eq(crowded.D0.lt(0)).all()
    prior_xmas = crowded.loc[pd.Timestamp('2014-12-23')]
    save(pd.DataFrame([dict(ref.to_dict(), scheduled_utc=DUE.isoformat(),
                            consensus_mm=consensus, te_forecast_mm=te, gdp_qq_ann=co['Final GDP q/q'],
                            durables_mm=co['Durable Goods Orders m/m'], zq_spread_bp=spread,
                            next_step_bp=bp, hike_pct=implied)]), 'snapshot')
    snapshot = (f'At 17:00 NY on 21 Dec the Jan–Feb strip implied an **{implied:.1f}%** chance of a hike '
                f'on 27 Jan 2027 assuming hold or +25 bp. Consensus for core PCE on Wed 23 Dec, 21:30 SGT, '
                f'is **+{consensus} m/m**. Leveraged funds were long USD **${ref.g10_bn:.2f}bn** against '
                f'seven IMM currencies on 16 Dec, published 18 Dec (p{ref.g10_rank:.1f} over three years, '
                f'n={int(ref.g10_n)}). EUR shorts explain {eur.usd_bn/ref.g10_bn:.0%} of that net. '
                f'The ICE dollar contract alone ranks p{ref.ice_rank:.1f}.')
    timing = ('Last mark before release → first after (D0) / fifth session after D0 (+5), both from the same '
              'start. Median % or bp, Jan 2012–Nov 2026.')
    # A compact marginal table in the main scan, including both hike-pricing buckets.
    main_grid = grid(cells, [('All', s) for s in ('Hot', 'In line', 'Soft')] +
                     [(g, 'Soft') for g in ('IMM G10 >90', 'IMM G10 ≤90', 'Hike >70%', 'Hike ≤70%')])
    headline = (f'With IMM G10 USD above p90, EURUSD rose on {int((crowded.D0 > 0).sum())}/{len(crowded)} '
                f'soft core PCE days. Median to 17:00 NY was {fmt(crowded.D0.median())}% from the prior close '
                f'vs {fmt(late.median())}% from 30 minutes after release.')
    caveat = ('Jan 2012–Nov 2026. None of these five had >70% hike pricing. Four forecasts are retrospective. '
              'The two largest late gains coincided with payrolls or GDP misses.')
    body = f"""**Pass on a pre-print USD short.** Consensus for 23 Dec, 21:30 SGT is **+{consensus} m/m**. The seven-currency IMM dollar long was USD {ref.g10_bn:.2f}bn on 16 Dec, published 18 Dec (three-year p{ref.g10_rank:.1f}, n={int(ref.g10_n)}). EUR shorts explain {eur.usd_bn/ref.g10_bn:.0%}. ICE USD alone ranks p{ref.ice_rank:.1f}. The 21 Dec 17:00 NY strip priced a January hike at {implied:.1f}% on hold/+25. **No soft print** combined IMM >p90 and >70% hike pricing.

{timing} Filters overlap.

{main_grid}

EURUSD gained more on crowded misses, with similar frequency ({int(crowded.D0.gt(0).sum())}/{len(crowded)} vs {int(rest.D0.gt(0).sum())}/{len(rest)}). With US 2y up over the prior five marks, as on 14–21 Dec, the median euro move on a miss was {fmt(front_up.median())}% to D0 (n={len(front_up)}) vs {fmt(front_other.median())}% otherwise (n={len(front_other)}).

Consider buying EURUSD at 22:00 SGT only if core prints ≤+0.1% m/m, GDP and durables miss and US 2y is below its pre-print mark. Exit at 17:00 NY or on a full reversal in 2y. Across five crowded misses, +30 minutes to close gave {fmt(late.median())}% median. Both large late gains came with payrolls or GDP misses. Four forecasts are retrospective. [Joint cells and clocks](code/t01_note.md)"""
    pages = [f"""# Core PCE · which dollar position matters?

[Scan](../stands_out.md) · [Asset states and seven nearest per asset](t01_states.md) · [21 Dec snapshot](t01_snapshot.csv) · [All market dates](t01_events.csv) · [Release and pricing ledger](t01_releases.csv) · [Survey, minute and ZQ receipts](t01_sources.csv) · [Market receipts](market_sources.csv)

{snapshot}

**The crowded position sits in the seven-currency basket.** On a miss, DXY's median move from prior close through the release-day close was {fmt(d0['median'])}% versus {fmt(loose['median'])}% elsewhere, with {int(d0.down)}/{int(d0.n)} declines versus {int(loose.down)}/{int(loose.n)}. The four soft releases with ICE above p90 fell on different dates. For these four, DXY's median reversed sign by the fifth close after D0. The 2y yield rose on three of the five crowded IMM misses. There is little support for a rates-led short dollar position ahead of the data.

**What would change the trade.** A downside core miss plus weak growth data would put euro shorts at risk. If core, GDP and durables all miss and the 2y yield is below its pre-release mark at t+30 minutes, consider buying EURUSD then until 17:00 NY or a full reversal in the 2y yield, whichever comes first. These are proposed conditions. There are **zero** soft observations with both today's high IMM rank and >70% hike pricing. The nearest joint cases on 30 Aug 2018 and 25 Nov 2026 were both in line. DXY rose {fmt(markets['DXY'].at[joint.index[0], 'D5'])}% and {fmt(markets['DXY'].at[joint.index[1], 'D5'])}% respectively from the prior close through the fifth session after D0.

**Data at the same minute.** Four public calendars agree on the monthly +{consensus}. The Trading Economics archive also shows a separate +{te} forecast. Myfxbook gives +{co['myfxbook_yy']} y/y and the TradingView calendar gives +{co['tv_yy']} y/y. Calendar vendors can share inputs. Final GDP ({co['Final GDP q/q']} q/q annualized) and durable goods orders ({co['Durable Goods Orders m/m']} m/m) coincide. In the Forex Factory history, {p.gdp_durables.sum()} releases shared their minute with both GDP and durables, all in 2026. Only one core miss, on 28 May, and durables beat then.

## Move by surprise, position and next-meeting pricing

{timing} The first panel splits by each filter separately. The next gives their intersections. Each n applies to both horizons and all five assets in that row. The [long table](t01_strata.csv) also gives means, directions, ranges, count of forecasts archived in advance and all intersections for ICE and the ten-currency check. [Conditional C12 splits within soft prints](t01_soft_splits.csv) retain exact zeros and sample sizes.

{grid(cells, [(g, s) for g in ('All', 'IMM G10 >90', 'IMM G10 ≤90', 'Hike >70%', 'Hike ≤70%') for s in SIGNS])}

### Pricing inside each G10 rank bucket

{timing} A dash with n=0 means the state was absent.

{grid(cells, [(f'IMM G10 {c} · hike {h}', s) for c in ('>90','≤90') for h in ('>70%','≤70%') for s in SIGNS])}

### Alternate position measures and survey quality

{timing} “Pre-release archive” restricts to forecasts archived before publication. The ten-currency screen begins later and has incomplete weekly coverage.

{grid(cells, [(g, s) for g in ('ICE DXY >90', 'ICE DXY ≤90', 'IMM ten >90', 'IMM ten ≤90', 'Pre-release archive') for s in SIGNS])}
"""]
    pages.append(f"""## Intraday check on the EUR position

[All {len(soft)} misses](t01_minutes.csv), Jan 2012–Nov 2026. Median EURUSD moves in %. Prior and close are the preceding and same-day 17:00 New York marks. The last minute close before release is t. The next columns end 5 or 30 minutes later, or at the NY close. “Up after 30m” counts gains from t+30 minutes to close. OANDA timestamps are bar starts. The final bar ends at 17:00 NY on {soft.early_minutes.eq(0).sum()} dates including all five crowded misses, one minute early on {soft.early_minutes.eq(1).sum()} and two minutes early on {soft.early_minutes.eq(2).sum()}. All match the daily closes without interpolation. Costs are excluded.

{intraday_summary(soft)}

In the five crowded G10 misses the average gain from t+30 minutes to 17:00 New York was {fmt(late[late>0].mean())}% across {int((late>0).sum())} winners. The average loss was {fmt(late[late<0].mean())}% in {int((late<0).sum())} losers. Two other data shocks account for most of the gains. On {a:%d %b %Y}, payrolls were {soft.at[a,'payroll_print']} vs {soft.at[a,'payroll_expected']} expected. On {b:%d %b %Y}, advance GDP was {soft.at[b,'gdp_print']} vs {soft.at[b,'gdp_expected']}. The other three had a median of {fmt(late.drop([a,b]).median())}%. On {biggest:%d %b %Y} EURUSD had already moved {fmt(crowded.at[biggest,'prev_to_print'])}% before the print on a {fmt(crowded.at[biggest,'D0'])}% day. All positioning and pricing splits use prior information.

### All five soft prints with IMM G10 above p90

EURUSD % moves. Pre is the prior 17:00 NY close. The first columns show 5- and 21-session moves to Pre, US 2y change over five marks, 20-day RV relative to its trailing one-year median, leveraged EUR and IMM G10 USD percentile ranks and next-meeting pricing. Then the three intraday intervals above and returns from Pre to release-day close and to five sessions after that close. Every miss was 0.1 pp.

{cases(crowded, markets['EURUSD'], target, ref, implied)}

Across all soft prints, when EURUSD had fallen over the prior five sessions as on 14–21 Dec, D0 was a median {fmt(week_down.median())}% (n={len(week_down)}) vs {fmt(week_up.median())}% after an up week (n={len(week_up)}). Both crowded days with rising 2y yields into the print saw losses on the day. On 23 Dec 2014 GDP beat at 08:30 NY (5.0% vs 4.3% q/q annualized) and durables missed (−0.7% vs +3.0% m/m). Core PCE followed at 10:00. EURUSD was already down {abs(prior_xmas.prev_to_print):.2f}% from the prior close and finished at {fmt(prior_xmas.D0)}%. This year all three arrive together.

## Source and clock checks

- **Historical surprise.** Use [C03's monthly observations](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv) from 30 Jan 2012 through 25 Nov 2026. All {len(p)} dates use rounded actual less consensus in percentage points. Rebuilt {int(p.actual_basis.eq('archived_ALFRED_first').sum())} initial prints from the ALFRED archive by dividing the latest new index level by the prior level in the same vintage. September–November 2026 use calendar proxies. Catch-up releases count once, using the latest new month. Forex Factory agrees on all actuals. The 29 Oct 2012 archive says 08:32 NY, C03 uses the 08:30 embargo.
- **Forecasts.** Re-read all {int(p.timing.eq('pre_release').sum())} pre-release captures, including {int(soft.timing.eq('pre_release').sum())} misses, from their pinned calendars. The other {int(p.timing.eq('retrospective').sum())} use retrospective calendars. Forex Factory differs once, on 20 Feb 2026, with +0.3% vs the pre-release +0.4% used here. One of five crowded IMM misses has a forecast archived before release. All five misses with hike pricing above 70% have retrospective surveys. Three of those were in 2022 with more than 50 bp priced.
- **Marks.** Bilaterals use 17:00 NY, DXY a vendor daily proxy and the Treasury the CMT near 15:30 NY. D0 falls after release day for DXY on 29 Oct 2012 and for both DXY and the 2y on 29 Mar 2013 and 29 Mar 2024. All three were in line. The [standard splits](t01_states.md) condition on each asset's own mark. They use a conservative earlier US cutoff for the DXY proxy and for futures positioning on the Treasury mark. The comparisons across assets above use one common dollar rank available by the preceding FX close at 17:00 NY.
- **USD position.** [Current leg contributions](t01_legs.csv) use CFTC TFF leveraged long less short, futures only. Apply minus net × verified contract size × USD per foreign unit on the position date, summed over EUR, JPY, GBP, CHF, CAD, AUD and NZD. The [IMM basket definition](https://github.com/mayank201181/Claudemacrotrades/blob/ea075065a0e4f471628242a7786d8dd97de5fce5/docs/cftc_exposures.md) excludes ICE. This historical replay uses the common 17:00 NY FX series for all seven legs. The ten-leg check adds MXN, BRL and ZAR ({fmt(ref.ten_bn)}bn USD, p{ref.ten_rank:.1f} of {int(ref.ten_n)}). BRL uses the H.10 noon mark, subject to publication lags. Require a complete latest report and ≥52 complete observations in the preceding three years through that report. This leaves {p.ten_rank.notna().sum()} releases starting {p.index[p.ten_rank.notna()][0]:%d %b %Y}. No missing leg is zeroed. C12's ICE measure is long less short dollar-index contracts, now {ref.ice_contracts:+,.0f} contracts.
- **CFTC timing.** Use public releases under the [common clock](README.md) and compare with the trailing three calendar years of observations including half the ties. The 16 Dec report replaces 14 Dec for the weekly rank from publication on 18 Dec. Three basket observations were over ten days old at the prior close, on 1 Mar 2019, 24 Feb 2023 and 5 Dec 2025.
- **Hike pricing.** Use the last Treasury session before each print to price the next scheduled FOMC. Preserve the original schedule for March 2020. [D06 method](https://github.com/mayank201181/Claudemacrotrades/blob/c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9/research/d06/code/t04_pricing.py) rebuilt from monthly ZQ closes through Aug 2023 (n=139), daily ZQ.c (n=11, one day earlier to avoid incomplete UTC bars) and delivery-month settlements or closes (n=22). July–Nov 2026 use FedWatch archive mass above the then-current range (n=5). The first two are settlement exports and the final three are US trade-day snapshots in the closing break. All five base ranges match the preceding Fed decision. Avoid interpreting futures means as unique probabilities.
- **Strip calculation.** For a decision on day d in a D-day month, take 100 less price for each rate. A meeting-free following month gives (following rate − meeting rate) × D/d. A clean preceding month gives (meeting rate − preceding rate) × D/(D−d). Prefer lower amplification with ≥4 days in the denominator. Otherwise use C12 month-to-date EFFR, or extrapolate the most recently published EFFR to the future decision. Clip step/25 bp to [0,1]. A step above 17.5 bp qualifies, even with larger hikes in play. On 21 Dec 2026 the last 16:00–17:00 NY ZQ hour gave an {spread:.1f} bp Feb-minus-Jan rate spread. The isolated 27 Jan 2027 step is {spread:.1f} × 31/27 = {bp:.2f} bp. Later overnight ticks are excluded. Refresh at the 22 Dec close.
""")
    (CODE / 't01_note.md').write_text('\n'.join(pages))
    publish('01', 'US core PCE and dollar positioning', body, headline, len(crowded), caveat, list(ASSETS),
            wanted=['Timestamped survey medians for the 145 retrospective core PCE forecasts and a continuous '
                    'next-meeting FedWatch history to replace the pre-July 2026 ZQ proxies.'])


def main():
    inputs()
    p, ref, legs = panel()
    markets = {a: observations(a, p) for a in ASSETS}
    soft = tape(p, markets['EURUSD'])
    cells = strata(p, markets)
    save(p.reset_index(), 'releases')
    save(legs.reset_index(), 'legs')
    save(soft.reset_index(), 'minutes')
    headline_chart(soft)
    report(p, ref, legs, markets, soft, cells)
    print(f'Core PCE · {len(p)} announcements, {len(soft)} soft, {p.over70.sum()} with hike pricing above 70%')


if __name__ == '__main__':
    main()
