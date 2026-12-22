"""Tokyo ex-fresh-food CPI around BoJ hikes. Run from research/d08."""
import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, GREY, INK, NAVY, TEAL, chart, finish, fmt,
                    nearest, price, publish, record, states, table)
from t08_inputs import ROOT, NY, auctions, build

TOPIC = '08'
TITLE = 'Tokyo core CPI after a BoJ hike'
ORDER = ('Hot', 'In line', 'Soft')
CLOCK = ('Last close before the 08:30 Tokyo print → that day’s close (D0) / fifth observed '
         'close after D0 (+5). Both changes start at the same prior close. ')
UNITS = {'USDJPY': 'USDJPY %, 17:00 NY. No same-day NY close on 25 Dec.',
         'JP2Y': 'JGB 2y yield change in bp at the Japanese MoF reference mark.'}


def write(d, name):
    d.to_csv(CODE / ('t08_'+name+'.csv'), index=False, float_format='%.10g', date_format='%Y-%m-%d')


def check_c12(x):
    """C12 reports the reciprocal. Compare 177 ordinary D0 and D+5 windows exactly."""
    cols = ['event', 'date', 'fx_pre_date', 'fx_0_date', 'fx_5_date', 'fx_0_pct', 'fx_5_pct',
            'actual', 'consensus']
    q = pd.read_csv(ROOT / 'c12.csv', usecols=cols, parse_dates=['date'])
    q = q[q.event.eq('JP_TOKYO_CPI')].set_index('date')
    assert len(q) == 179 and q.index.equals(x.loc['2012':].index)
    assert pd.to_datetime(q.fx_pre_date).equals(x.loc[q.index, 'pre'])
    for col in ('actual', 'consensus'):
        np.testing.assert_allclose(q[col], x.loc[q.index, col])
    v = q[~q.index.strftime('%m-%d').isin(['12-25'])]
    for h in ['0', '5']:
        assert pd.to_datetime(v['fx_'+h+'_date']).equals(x.loc[v.index, 'exit'+h])
        inv = 100 / (1+.01*v['fx_'+h+'_pct'])-100
        np.testing.assert_allclose(inv, x.loc[v.index, 'D'+h], atol=1e-9)


def reactions(cal, asset):
    """Keep genuine same-date marks apart from the first mark after a holiday."""
    px = price(asset)
    jgb = price('JP2Y')
    assert px.index[-1] == jgb.index[-1] == END
    state = states(asset, y2=jgb, kind='yield' if asset == 'JP2Y' else 'price')
    ix = px.index.searchsorted(cal.index, side='left')
    pre = px.index[ix-1]
    assert (pre < cal.index).all() and (px.index[ix+5] <= END).all()
    x = state.loc[pre].copy()
    x.index = cal.index
    x = x.join(cal[['event', 'ref_month', 'release_utc', 'actual', 'consensus', 'timing', 'surprise',
                    'sign', 'prior_hike', 'elapsed_days', 'hike28', 'same_day_boj', 'christmas']])
    same_day = px.index[ix] == cal.index
    if asset == 'USDJPY':
        assert np.array_equal(~same_day, cal.christmas.values)
        ny = pd.to_datetime(cal.release_utc, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
        assert ny.dt.hour.isin([18, 19]).all() and ny.dt.minute.eq(30).all()
        assert (pre + pd.Timedelta(hours=17) < ny).all()
        assert (px.index[ix] + pd.Timedelta(hours=17) > ny).all()
    else:
        assert same_day.all()
    for h in (0, 5):
        end = px.index[ix+h]
        val = px.to_numpy()[ix+h]
        move = (val/x.level - 1)*100 if asset == 'USDJPY' else ((val-x.level)*100).round(9)
        x[f'exit{h}'] = end.where(same_day)
        x[f'mark{h}'] = np.where(same_day, val, np.nan)
        x[f'D{h}'] = move.where(same_day)
        if asset == 'USDJPY':
            x[f'holiday_exit{h}'] = end.where(~same_day)
            x[f'holiday_D{h}'] = move.where(~same_day)
    x['context'] = x.sign + ' ' + x.surprise.map(lambda d: fmt(d, 1)) + ' pp' + np.where(
        x.hike28, ' · hike ' + x.elapsed_days.astype(str) + 'd earlier', '')
    if asset == 'USDJPY':
        check_c12(x)
    else:
        sales = auctions()
        x['auction_at_pre'] = x.pre.isin(sales)
        x['auction_at_D0'] = x.event.isin(sales)
        nearest = x.loc[x.hike28 & x.auction_at_pre]
        assert nearest.event.dt.strftime('%Y-%m-%d').tolist() == ['2025-12-26']
    for flag in (False, True):
        subset = x[x.hike28] if flag else x
        sel = ' · hike in prior 28 days' if flag else ' · all prints'
        extra = ' BoJ hike on Tokyo dates D−28 through D−1.' if flag else ''
        if flag and asset == 'JP2Y':
            extra += (' All six start above both moving averages. Only two distance blocks vary within this '
                      'subset. See [all six ranked using the full release history](t08_ledger.md).')
        record(TOPIC, asset, subset, state.iloc[-1], ['D0', 'D5'], CLOCK+UNITS[asset]+extra,
               label=asset+sel, k=7)
    return x, state.iloc[-1]


def minutes(cal, fx):
    """Exact bars only. Timestamp is the start of the minute. No stale-tick fill."""
    out = []
    for r in cal.itertuples():
        release = pd.Timestamp(r.release_utc)
        path = ROOT / (release.strftime('%Y-%m')+'.parquet')
        bars = pd.read_parquet(path, columns=['time', 'close'])
        x = pd.Series(bars.close.to_numpy(), index=pd.to_datetime(bars.time, unit='s', utc=True))
        assert x.index.is_monotonic_increasing and x.index.is_unique and x.gt(0).all()
        nyclose = (fx.at[r.event, 'pre'] + pd.Timedelta(hours=17)).tz_localize(NY)
        minute = pd.Timedelta(minutes=1)
        # Christmas Eve and other early closes can finish before the 16:59 bar.
        tape = x[(x.index >= nyclose.normalize()) & (x.index < nyclose)]
        stamp = tape.index[-1]
        assert tape.iat[-1] == fx.at[r.event, 'level'] and stamp < release
        clock = (nyclose - stamp)/minute
        row = dict(event=r.event, release_utc=r.release_utc, file=path.name, sign=r.sign, timing=r.timing,
                   consensus=r.consensus, actual=r.actual, surprise=r.surprise, hike28=r.hike28,
                   prior_bar_utc=stamp.isoformat(), minutes_before_17=clock, same_day_boj=r.same_day_boj,
                   jobs_reported=pd.notna(r.jobs), national_reported=pd.notna(r.national),
                   multiple_surveys=r.distinct_pre_values > 1 if pd.notna(r.distinct_pre_values) else None)
        for k in (-1, 0, 1, 5, 30):
            row['price_'+str(k)] = x.get(release+(k-1)*minute, np.nan)
        # USDJPY returns in bp. A hot print has the yen-positive sign.
        for key, start, end in [('before', -1, 0), ('first', 0, 1), ('to5', 0, 5), ('to30', 0, 30),
                                ('one_to_5', 1, 5), ('one_to_30', 1, 30)]:
            row[key] = 1e4*(row['price_'+str(end)]/row['price_'+str(start)]-1)
        out.append(row)
    raw = pd.DataFrame(out).set_index('event', drop=False)
    assert raw.minutes_before_17.eq(1).sum() == 198 and raw.minutes_before_17.gt(4).sum() == 2
    assert raw.index.equals(cal.index)
    return raw


def aligned(raw, fx, jgb, target):
    """Positive is JPY appreciation or higher JGB yield on hot, the reverse on soft."""
    sign = np.sign(raw.consensus - raw.actual).replace(0, np.nan)
    d = raw[['before', 'first', 'to5', 'one_to_5', 'to30', 'one_to_30']].mul(sign, axis=0)
    for h in ('0', '5'):
        d['FX'+h] = fx['D'+h]*100*sign
        d['JGB'+h] = jgb['D'+h]*-sign
    dated = raw.timing.eq('pre_release') & raw.surprise.ne(0)
    assert d[dated].notna().all().all() and dated.sum() == 25
    raw = raw.join(d.add_prefix('aligned_'))
    write(raw, 'minutes')
    sample = fx.loc[dated].join(d[['first', 'one_to_5', 'one_to_30']])
    record(TOPIC, 'USDJPY', sample, target, ['first', 'one_to_5', 'one_to_30'],
           'USDJPY bp on nonzero surprises with a captured pre-release forecast. '
           '08:29→08:30 / 08:30→08:34 / 08:30→08:59 JST minute closes, bars labelled by start. '
           'Positive for USDJPY down on hot or up on soft. Prior state at the last 17:00 NY close.',
           label='USDJPY · dated surprises, direction aligned')
    return d[dated]


def panel(fx, jgb):
    """Counts are asset-specific, including genuine zeros and no imputation on holidays."""
    out = []
    dec = fx.ref_month.str.endswith('-12')
    capture = fx.timing.eq('pre_release')
    selections = [('All', fx.event.notna()), ('BoJ hike', fx.hike28), ('No hike', ~fx.hike28),
                  ('December reference month', dec), ('Late December print', dec & fx.event.dt.month.eq(12)),
                  ('Captured forecast', capture), ('Above 200d', fx.ma200.eq(1)), ('At or below 200d', fx.ma200.eq(0))]
    for label, subset in selections:
        for sign in ORDER:
            mask = subset & fx.sign.eq(sign)
            for name, frame in [('USDJPY', fx), ('JP2Y', jgb)]:
                if label in ('Above 200d', 'At or below 200d'):
                    mask = frame.ma200.eq(int(label == 'Above 200d')) & frame.sign.eq(sign)
                g = frame[mask].dropna(subset=['D0', 'D5'])
                row = dict(group=label, sign=sign, asset=name, n=len(g))
                for h in ('D0', 'D5'):
                    y = g[h]
                    row.update({h: y.median(), h+'_mean': y.mean(), h+'_down': y.lt(0).sum(),
                                h+'_up': y.gt(0).sum(), h+'_flat': y.eq(0).sum()})
                out.append(row)
    output = pd.DataFrame(out)
    write(output, 'summary')
    return output.set_index(['group', 'sign', 'asset'])


def row(a, b, digits=2):
    return fmt(a, digits) + ' / ' + fmt(b, digits)


def grid(cells, groups):
    rows = []
    for label in groups:
        for s in ORDER:
            f = cells.loc[label, s, 'USDJPY']
            j = cells.loc[label, s, 'JP2Y']
            rows.append([label, s, int(f.n), row(f.D0, f.D5, 3), int(j.n), row(j.D0, j.D5, 2)])
    return table(['Prior state', 'Core y/y', 'FX n', 'USDJPY %', 'JGB n', 'JGB 2y bp'], rows)


def draw(d, fx):
    """One dot per nonzero print with a pre-release forecast. Stable date order."""
    fig, ax = chart('Tokyo CPI   ·   USDJPY followed 23 of 25 surprises in the first minute',
                    'USDJPY and JGB 2y   ·   25 surprises with dated forecasts, Apr 2023–Nov 2026   ·   Medians in bp',
                    height=4.94)
    fig.subplots_adjust(left=.037, right=.98, top=.81, bottom=.20)
    ax.set_axis_off()
    ax.set_xlim(-6.7, 33.2)
    ax.set_ylim(-.62, 8.35)
    labels = [('first', 'FX   first minute'), ('one_to_5', 'FX   +1 → +5 min'),
              ('one_to_30', 'FX   +1 → +30 min'), ('FX0', 'FX   D0'), ('FX5', 'FX   D0+5'),
              ('JGB0', '2y    D0'), ('JGB5', '2y    D0+5')]
    xx = np.arange(len(d))
    for year in sorted(set(d.index.year)):
        ids = xx[d.index.year == year]
        ax.text(ids.mean(), 7.95, str(year), ha='center', va='center', size=9.2, color=NAVY, weight='bold')
        if ids[0] > 0:
            ax.axvline(ids[0]-.5, .025, .93, lw=.8, color='#cbd7df')
    ax.text(-6.58, 7.95, 'Window', ha='left', va='center', size=9.2, weight='bold')
    ax.text(27.35, 7.95, 'Aligned', ha='center', va='center', size=9.2, weight='bold')
    ax.text(31.39, 7.95, 'Median', ha='center', va='center', size=9.2, weight='bold')
    ax.axhline(7.5, color='#cbd7df', lw=.8)
    for x in xx[fx.loc[d.index].hike28]:
        ax.axvspan(x-.41, x+.41, 0, .88, color='#e3ecf5', lw=0)
    for k, (key, label) in enumerate(labels):
        y = 6.84-k*1.02-(.36 if k >= 3 else 0)-(.36 if k >= 5 else 0)
        if k in (3, 5):
            ax.axhline(y+.69, color='#dce3e7', lw=.8)
        vals = d[key].to_numpy()
        ax.text(-6.58, y, label, va='center', color=INK, size=8.6)
        ax.scatter(xx, np.full_like(xx, y, dtype=float), s=40, linewidths=0,
                   c=np.select([vals>0, vals<0], [TEAL, BRICK], default=GREY))
        ax.text(27.35, y, f'{(vals > 0).sum()} / {len(vals)}', va='center', ha='center',
                color=NAVY, size=9.0, weight='bold')
        ax.text(31.39, y, fmt(np.median(vals)), va='center', ha='center', color=INK, size=9.0)
    for xpos, text, col in [(0.038, '●   JPY or yield up on hot, down on soft', TEAL),
                            (.435, '●   Opposite', BRICK), (.586, '●   Flat', GREY),
                            (.695, 'Blue band   ·   recent hike', NAVY)]:
        fig.text(xpos, .145, text, weight='bold', color=col, fontsize=8.3)
    finish(fig, TOPIC,
           'OANDA and Japan MoF. Time zero is 08:30 JST, using the close of the prior minute. D0 and D0+5 start at the prior close. '
           'Two of 25 followed hikes within 28 days. No Christmas Day releases in this subset. Quotes before costs.')


def ratios(raw, d):
    """Reconcile counts with and without known overlaps or disputed forecasts."""
    dated = raw.loc[d.index]
    surprises = raw[raw.surprise.ne(0)]
    subsets = [
        ('All surprises', surprises),
        ('Dated', dated),
        ('Dated, no coincident jobs or same-day BoJ identified',
         dated[~dated.jobs_reported & ~dated.same_day_boj]),
        ('Dated, single consensus value', dated[dated.multiple_surveys.eq(False)]),
        ('Dated, use wire forecasts for the three wire prints', dated[dated.event.ne('2026-11-27')]),
        ('Dated, after hike', dated[dated.hike28]),
    ]
    lines = []
    for title, subset in subsets:
        cells = []
        for col in ['before', 'first', 'one_to_5', 'one_to_30', 'FX0', 'FX5']:
            v = subset['aligned_'+col].dropna()
            cells.append(f'{int((v > 0).sum())}/{len(v)} · {fmt(v.median())}')
        lines.append([title, *cells])
    return table(['Nonzero prints', '−1→0', '0→1', '1→5', '1→30', 'D0', '+5'], lines)


def evidence(cal, fx, jgb, target, rate, cells, d):
    path = CODE / 't08_ledger.md'
    # No within-hike trend variation in JGBs. Use the all-print scale for a separate ordering.
    ranked = nearest(jgb, rate, ['D0', 'D5'], k=len(jgb), own_2y=True)
    ranked = ranked[ranked.hike28]
    assert len(ranked) == 6 and ranked[['ma50', 'ma200']].eq(1).all().all()
    rows = []
    for r in cal.loc[ranked.index].itertuples():
        a, b = fx.loc[r.event], jgb.loc[r.event]
        sale = 'Prior' if b.auction_at_pre else 'D0' if b.auction_at_D0 else '—'
        rows.append([str(r.event.date()), fmt(ranked.at[r.event, 'distance'], 2, False), str(r.prior_hike.date()), r.elapsed_days, sale,
                     f'{r.actual:.1f} / {r.consensus:.1f}', row(a.D0, a.D5, 3), row(b.D0, b.D5)])
    cases = table(['Release', 'Distance', 'BoJ hike', 'Days', '2y sale', 'Core / forecast %', 'USDJPY %', 'JGB 2y bp'], rows)
    xmas = []
    for r in cal[cal.christmas].itertuples():
        a, b = fx.loc[r.event], jgb.loc[r.event]
        xmas.append([str(r.event.date()), r.sign, row(a.holiday_D0, a.holiday_D5, 3), row(b.D0, b.D5)])
        assert a.pre.strftime('%m-%d') == b.pre.strftime('%m-%d') == '12-24'
        assert a.holiday_exit0.strftime('%m-%d') == '12-28'
        assert a.holiday_exit5.strftime('%m-%d') == b.exit5.strftime('%m-%d') == '01-05'
    gap = table(['Release', 'Print', 'USDJPY % · reopening proxy', 'JGB 2y bp · actual dates'], xmas)
    raw = pd.read_csv(CODE / 't08_minutes.csv', parse_dates=['event']).set_index('event', drop=False)
    dated = cal[cal.timing.eq('pre_release') & cal.surprise.ne(0)]
    assert len(dated) == 25 and dated.jobs.notna().sum() == 14 and dated.same_day_boj.sum() == 2
    assert (cal.loc[cal.surprise.ne(0), 'sign'].ne('In line')).all()
    assert jgb.auction_at_pre.sum() == 103 and jgb.auction_at_D0.sum() == 28
    assert cal.jobs.notna().sum() == 143 and cal.national.notna().sum() == 133 and cal.same_day_boj.sum() == 19
    assert cal.timing.eq('retrospective').sum() == 208 and cal.actual_basis.eq('calendar_first_proxy').sum() == 236
    assert (int(target.net), round(target.pctile, 1)) == (-27749, 64.0)
    assert rate.level == 1.871 and target.y5 == rate.y5 == 8.0
    note = f"""# Tokyo CPI · the holiday and the rate decision matter

[Scan](../stands_out.md) · [Releases](t08_releases.csv) · [BoJ hikes](t08_hikes.csv) · [Minute windows](t08_minutes.csv) · [All outcomes](t08_events.csv) · [Summary](t08_summary.csv) · [States and nearest dates](t08_states.md) · [Receipts](t08_sources.csv)

**The 25 December print has no exact analogue.** At 07:30 SGT on Friday, 25 Dec, the consensus for Tokyo CPI excluding fresh food is +3.2% y/y, up from +2.9%. A +3.0% print would be an acceleration and a 0.2 pp miss. Unemployment (2.4%), jobs per applicant (1.19) and the separate ex-food-and-energy CPI measure (2.5%) share the minute. On 24 Dec the calendars flag a Ueda speech and the [MoF’s 2-year auction](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/announcement/auct20261217e.htm) of about ¥2.8tn.

At the **21 Dec** close, USDJPY was {target.level:.3f} at 16:59 NY, above its 50 / 200-session means of {target.mean50:.3f} / {target.mean200:.3f}. JGB 2y closed at {rate.level:.3f}%, {fmt(rate.y5, 1)} bp over five observations. Leveraged funds were net short JPY {abs(int(target.net)):,} contracts on 16 Dec, released 18 Dec. The three-year net ranked at p{target.pctile:.1f} (n=157). Refresh these comparison states after the auction. The latest MoF file includes 21 Dec, fetched 22 Dec at 09:55 JST.

## Six prior prints after a hike

{CLOCK}FX uses 17:00 NY with early closes flagged in the minute ledger. JGB uses the MoF local reference. Prior means the 2y sale was on the previous JGB observation date.

Rows rank the six cases by distance to the 21 Dec JGB setup, with the scales estimated across all 239 releases. All six entered above both moving averages, with no separate positioning series. Within the six alone, only two blocks vary, below the three required for a separate C12 ranking.

{cases}

- The sole post-hike beat, on 2 Oct 2026, came with unemployment at 2.5% vs 2.4%. The yen rose while the 2y yield fell. The two post-hike misses had opposite FX signs by D0.
- A 2y auction fell on the preceding JGB session for 103 of 239 releases. The median 2y change through D0 was 0.0 bp for both beats (35) and misses (38) in those 103. Another 28 sales fell on D0. One date, **26 Dec 2025**, matched both the prior auction and recent hike. USDJPY starts on 24 Dec, JGB on 25 Dec. D0 is 26 Dec for both. The fifth later mark is 5 Jan 2026 for FX and 7 Jan for JGB.
- BoJ hikes use Tokyo announcement dates D−28 through D−1 inclusive. March 2024 uses C12’s call-rate upper bound versus the old negative rate. Excluding that transition removes one in-line observation. Eight prior announcements since 2006 map to positive BIS changes through 15 Dec 2026. The effective date can lag six days. The 18 Dec 2026 hike from 1.25% to 1.50% matched consensus and was reported at 10:53:06 SGT (FinancialJuice 9900011 and 9900024). TradingView 1001645337901 verifies the levels.

## Christmas Day and reference months

**Three Christmas Day releases.** No regular 25 Dec NY close. The FX column below starts at the last 24 Dec mark and ends on 28 Dec / the fifth session after reopening, 5 Jan. JGB starts 24 Dec and ends 25 Dec / the fifth subsequent MoF mark, 5 Jan. All three fell on Fridays, none within 28 days of a hike. Only 2009 has both exact first-minute FX bars in this feed. The 2015 pre-mark is the 13:59 NY bar.

{gap}

For 2026 use the 24 Dec marks as prior closes. Read the JGB reference on 25 Dec. The expected first subsequent regular NY FX close is 28 Dec. Treat that move as holiday exposure. Holiday liquidity is a plausible reason for the missing FX observations. The story behind any December return pattern is unknown.

**Overlapping subsets.** {CLOCK}Same-day FX only. Medians with n by instrument. December refers to the data month. Of 19 December readings, 16 arrived in December and three in January (7 Jan 2022, 10 Jan 2023 and 9 Jan 2024). Trend compares the asset to its own prior 200-session mean.

{grid(cells, ['All', 'December reference month', 'Late December print', 'Captured forecast', 'Above 200d', 'At or below 200d'])}

## How long did the FX move last?

Each cell gives **directional matches / observations · signed median bp**. USDJPY falling after a beat or rising after a miss is positive. Flats remain in the denominator. Intraday windows start and end at the indicated minute offsets from 08:30 JST. D0 and +5 use the same previous NY close. Exactly priced releases are excluded. Samples overlap.

{ratios(raw, d)}

The chart uses all 25 nonzero surprises in the 31 dated forecasts, Apr 2023–Nov 2026. The first minute went with 10/11 beats and 13/14 misses. Fourteen of those 25 had a simultaneous unemployment release and two shared a BoJ decision date. The before-release observation is a clock check. The first minute starts before the result is observed, and even the +1→+30 median is gross of spread and slippage.

## Source and clock checks

- **Current expectations.** By 21 Dec 17:00 NY, Forex Factory ff_149933, Myfxbook mfb_319417, TradingView 1001663600103 and Trading Economics all gave +3.2%. The latter’s separate forecast is +3.0%. These calendars may share survey sources. Co-release identifiers are ff_148835 and mfb_319413–16. The speech date uses ff_158544 and the auction uses the 17 Dec MoF notice.
- **Calendar.** Jan 2007–Nov 2026 reference months. Releases dated in the first ten days refer to the preceding month. The resulting sequence has exactly one observation per month. The 231 Forex Factory archive rows agree on actual and consensus for all 207 overlaps with C03. Five other calendar records and three 2026 wire prints fill the gaps. In all, 236 actuals are archive proxies for first prints. C12’s 177 ordinary USDJPY reactions since 2012 agree after inversion. The two 25 Dec releases in that overlap have no regular close under the D08 rule.
- **Surveys.** For 31 observations, verify the forecast field in a dated file captured and committed before release. The other 208 use retrospective consensus. July and September 2026 reference months have different wire forecasts at release but unchanged signs. The November print of 2.9% missed the pre-release 3.0% while matching 2.9% on the wire (9869829). Archive fields in the ledger preserve those conflicts.
- **Other news.** The ledgers flag simultaneous unemployment on 143 dates and national core CPI on 133, plus 19 same-day BoJ decisions. A missing flag only indicates no matching record in the checked calendars. Counts can overlap. Overnight and full-day moves include other news.
- **Clocks.** The release at 23:30 UTC is 18:30 EST or 19:30 EDT on the previous NY date. OANDA minute bars carry UTC start times. Use the 08:29 JST close as the last minute before, then the 08:30, 08:34 and 08:59 closes. Missing bars stay missing. Each of the 239 prior daily FX marks matches the last available minute before 17:00 NY, including 198 at 16:59. Individual dates and distances are in the ledgers.
- **Auctions.** MoF historical results, 2-year sheet through October 2026, then the November calendar for issue 491. [State definitions](README.md) use the Japanese 2y move for both assets. The JPY futures sign is long minus short JPY. No direct leveraged-fund net for JGB 2y was found.
"""
    path.write_text(note)


def main():
    cal = build()
    fx, target = reactions(cal, 'USDJPY')
    jgb, rate = reactions(cal, 'JP2Y')
    raw = minutes(cal, fx)
    d = aligned(raw, fx, jgb, target)
    cells = panel(fx, jgb)
    draw(d, fx)
    evidence(cal, fx, jgb, target, rate, cells, d)
    a = cells.loc['Above 200d', 'Hot', 'USDJPY']
    b = cells.loc['At or below 200d', 'Hot', 'USDJPY']
    assert (a.D0_down, a.n, b.D0_down, b.n) == (22, 45, 23, 36)
    assert (d[['first', 'one_to_5', 'one_to_30']].gt(0).sum().tolist() == [23, 11, 18])
    assert d[['first', 'one_to_5', 'one_to_30']].median().round(2).tolist() == [2.86, -.21, 1.19]
    body = f"""**Skip the Christmas yen chase.** Tokyo ex-fresh-food CPI is due Fri 25 Dec at 07:30 SGT. Consensus is +3.2% y/y after +2.9%. The BoJ hiked 25 bp to 1.50% on 18 Dec as expected. The ¥2.8tn 2y sale is set for 24 Dec. Only the 26 Dec 2025 miss followed both a hike within 28 days and a 2y auction the session before.

Jan 2007–Nov 2026, medians by surprise and hike on D−28 through D−1. {CLOCK}Three Christmas prints have no regular FX D0. 208 of 239 forecasts are retrospective.

{grid(cells, ['BoJ hike', 'No hike'])}

Above the 200-day mean, as on 21 Dec, USDJPY fell on 22/45 beats through D0 versus 23/36 at or below. With dated forecasts, the yen followed the surprise in 23/25 first minutes, 11/25 from +1 to +5 minutes and 18/25 from +1 to +30 (median +1.19 bp signed). None of those 25 prints was on Christmas Day. Reconsider yen calls only on a beat if the 25 Dec 2y closes higher and USDJPY closes lower on 28 Dec NY, both versus 24 Dec. [Six hike dates, auction and holiday clocks](code/t08_ledger.md)"""
    publish(TOPIC, TITLE, body,
            'On Tokyo CPI surprises with dated forecasts the yen rose on beats or fell on misses 23/25 times in the first minute, '
            'then 11/25 from +1 to +5 minutes. Only one prior beat followed a BoJ hike within 28 days.',
            len(d), 'Apr 2023–Nov 2026 dated surprises. No Christmas print in this subset. '
            'Only two followed recent hikes and 14 shared an unemployment release. The first minute starts before the news.',
            ['USDJPY', 'JGB 2y'],
            ['Tokyo CPI original release vintages, pre-release survey snapshots for 208 dates and executable '
             'Christmas FX quotes. Statistics Bureau and BoJ portals are outside the allowlist.'])
    print('Tokyo CPI', len(cal), 'prints,', len(d), 'dated surprises,', cal.hike28.sum(), 'after hikes')


if __name__ == '__main__':
    main()
