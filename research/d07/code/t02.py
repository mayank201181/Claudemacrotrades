"""D07 topic 2. Run python code/t02.py from research/d07 after sources.py and markets.py."""
from itertools import product

import numpy as np
import pandas as pd

import common as c
from sources import CODE, END, NY
from t02_sources import check_position_coverage, taiwan, timeline

ASSETS = ('TAIEX', 'KOSPI', 'SOX', 'USDTWD', 'USDKRW')
INDICES = ASSETS[:3]
HORIZONS = {'D0': 0, '+5': 5, '+20': 20}
SCANNER = ['December %', '+20 %', '+20 log %']
EARLIER = ['First %', 'December %', '+20 %', 'Fixed exit %']
TITLE = 'US chip controls and Asian tech'
CLASS = {
    'All': 'All policy dates', 'Tighter': 'Tightening', 'List': 'Of which, listing',
    'Other': 'Of which, no listing', 'Easier': 'Easing', 'Bill': 'Chamber votes',
    'Technical': 'Technical changes', 'Mixed': 'Mixed',
}
CLOCK = ('Prior observed mark to the first mark strictly after the US news or filing (D0), '
         'then 5 and 20 more marks after D0. Simple %, 2018 through 18 Dec 2026. '
         'The 18 Dec setup is the reference only. See [date and timing notes](t02_tape.md).')
LOCAL = {
    'TAIEX': 'Taipei 13:30, TWSE sessions.', 'KOSPI': 'Seoul 15:30, local sessions.',
    'SOX': 'US equity close.',
    'USDKRW': 'H.10 noon NY to 30 Nov 2026, then Yahoo 17:00 NY. Up means won weaker.',
    'USDTWD': 'H.10 noon NY to 30 Nov 2026, then Yahoo 17:00 NY. Up means TWD weaker.',
}


def marks(name, index):
    if name in ('TAIEX', 'KOSPI'):
        tz, minute = ('Asia/Taipei', 810) if name == 'TAIEX' else ('Asia/Seoul', 930)
    elif name == 'SOX':
        tz, minute = NY, 16 * 60
        # No timed US afternoon announcement coincides with a cash half day in this sample.
    else:
        tz, minute = NY, np.where(index < pd.Timestamp('2026-12-01'), 12, 17) * 60
    return (index + pd.to_timedelta(minute, unit='min')).tz_localize(tz).tz_convert(NY)


def measure(events, panels, features, variant='base'):
    """An observation exists only when the asset has printed. No market-calendar interpolation."""
    result = {}
    for name in ASSETS:
        px, z = panels[name], features[name]
        clock = marks(name, px.index)
        rows = []
        for r in events.itertuples():
            # Day-only alternative changes 10:00 to 18:00 without assigning a verified hour to it.
            t = pd.Timestamp(r.day + ' ' + (r.time_et or '10:00')).tz_localize(NY)
            if variant == 'late' and r.clock == 'Day':
                t = pd.Timestamp(r.day + ' 18:00').tz_localize(NY)
            if variant == 'early' and r.clock == 'FR' and t.hour >= 12:
                t = pd.Timestamp(r.day + ' 10:00').tz_localize(NY)
            if variant == 'filed' and r.docs and r.filed_et:
                t = pd.Timestamp(r.filed_et.split(' / ')[0]).tz_localize(NY)
            assert t not in clock
            j = int(clock.searchsorted(t))
            assert j > 0 and clock[j-1] < t and (j == len(px) or t < clock[j])
            row = z.iloc[j-1].to_dict()
            row.update(event=pd.Timestamp(r.day), kind=r.kind, bias=r.bias, context=r.description,
                       late_december=r.late_december)
            for field, offset in HORIZONS.items():
                k = j + offset
                row['end_' + field] = px.index[k] if k < len(px) else pd.NaT
                row[field] = (100 * (px.iloc[k] / px.iloc[j-1] - 1)
                              if k < len(px) else np.nan)
            rows.append(row)
        df = pd.DataFrame(rows)
        assert (df.pre.lt(df.end_D0) | df.end_D0.isna()).all()
        assert ((df.event - df.pre).dt.days <= 14).all()
        assert df.event.iat[-1] == END
        result[name] = df
    return result


def seasonal(scanner, twse):
    """Replicate scripts/scanner/scanner.py::seasonal on the specified fifteen entry years."""
    z = c.states('TAIEX', px=scanner, local=True)
    rows, early = [], []
    for year in range(2011, 2026):
        anchor = pd.Timestamp(year=year, month=12, day=21)
        i = scanner.index.searchsorted(anchor)
        last = scanner.index.searchsorted(pd.Timestamp(year + 1, 1, 1)) - 1
        assert 0 <= (scanner.index[i] - anchor).days <= 5 and i < last < i + 20
        row = z.iloc[i].to_dict()
        ratio = scanner.iat[i+20] / scanner.iat[i]
        row.update(event=anchor, context='Scanner', through_dec=scanner.index[last],
                   marks_to_dec=last-i, end_20=scanner.index[i+20])
        row[SCANNER[0]] = 100 * (scanner.iat[last] / scanner.iat[i] - 1)
        row[SCANNER[1]] = 100 * (ratio - 1)
        row[SCANNER[2]] = 100 * np.log(ratio)
        # Keep the venue cross-check separate. An extra Saturday can change the endpoint.
        if twse.index[0] <= anchor:
            h = twse.index.searchsorted(anchor)
            row.update(twse_entry=twse.index[h], twse_end_20=twse.index[h + 20],
                       twse_20_pct=100*(twse.iat[h+20] / twse.iat[h] - 1))
        rows.append(row)
        previous = z.iloc[i-1].to_dict()
        previous.update(event=anchor, context='Before 21 Dec', first=scanner.index[i],
                        through_dec=scanner.index[last], marks_to_dec=last-i+1,
                        end_20=scanner.index[i+19], fixed_exit=scanner.index[i+20])
        for key, j in zip(EARLIER, [i, last, i+19, i+20], strict=True):
            previous[key] = 100*(scanner.iat[j]/scanner.iat[i-1]-1)
        early.append(previous)
    d, e = pd.DataFrame(rows), pd.DataFrame(early)
    assert (e['first'] == d['pre']).all() and (e['fixed_exit'] == d.end_20).all()
    for a, b in [('December %', 'December %'), ('+20 %', 'Fixed exit %')]:
        check = 100 * ((1+e['First %']/100)*(1+d[a]/100)-1)
        np.testing.assert_allclose(check, e[b], atol=1e-10)
    assert (d[SCANNER[1]] > 0).sum() == 13 and len(d) == 15
    return d, e, z.iloc[-1]


def choose(x, group):
    if group == 'All':
        return x
    if group in ('List', 'Other'):
        return x[x.bias.eq('Tighter') & (x.kind.str.contains('List') == (group == 'List'))]
    return x[x.bias.eq(group)]


def slices(frames):
    """Keep each return on its own clock, then condition on each index's last pre-news mark."""
    records = []
    for asset, group in product(ASSETS, CLASS):
        d = choose(frames[asset].iloc[:-1], group)
        def add(field, bucket, idx, mask):
            a = d.loc[mask]
            row = dict(asset=asset, group=group, index=idx, feature=field, bucket=bucket)
            for k in HORIZONS:
                y = a[k].dropna()
                row.update({k + '_n': len(y), k + '_median': y.median() if len(y) else np.nan,
                            k + '_up': int(y.gt(0).sum()), k + '_down': int(y.lt(0).sum()),
                            k + '_flat': int(y.eq(0).sum())})
            records.append(row)
        add('all', 'all', '', d.index)
        for late in [True, False]:
            add('month_day', '18–31 Dec' if late else 'rest', '', d.late_december.eq(late))
        if group not in ('All', 'Tighter', 'List'):
            continue
        for idx in INDICES:
            q = frames[idx].loc[d.index]
            assert (q.event == d.event).all()
            assert q[['ma50', 'ma200', 'm']].notna().all().all()
            for key in ['m', 'ma50', 'ma200']:
                for label, mask in [('>0', q[key].gt(0)), ('<=0', q[key].le(0))]:
                    add(key, label, idx, mask)
            below = q.ma50.eq(0) & q.ma200.eq(0)
            add('at or below both', 'yes', idx, below)
            add('at or below both', 'no', idx, ~below)
            current = q.m.gt(0) & below
            add('m+ and below both', 'yes', idx, current)
            add('m+ and below both', 'no', idx, ~current)
    pd.DataFrame(records).to_csv(CODE / 't02_by_index.csv', index=False, float_format='%.9g')


def test_clocks(events, panels, states, base):
    """Date-level timing bounds and public filing alternatives. Never select a clock by its return."""
    rows = []
    for key in ('late', 'early', 'filed'):
        alt = measure(events, panels, states, key)
        for asset in ASSETS:
            d, f = base[asset], alt[asset]
            changed = d.pre.ne(f.pre)
            for i in d.index[changed]:
                a = d.loc[i]
                b = f.loc[i]
                rows.append(dict(alternative=key, asset=asset, event=a.event, primary_pre=a.pre,
                                 primary_d0=a.end_D0, alternative_pre=b.pre,
                                 alternative_d0=b.end_D0, **{k: b[k] for k in HORIZONS},
                                 end_5=b['end_+5'], end_20=b['end_+20']))
    pd.DataFrame(rows).to_csv(CODE / 't02_clock_checks.csv', index=False, float_format='%.9g',
                              date_format='%Y-%m-%d')


def run():
    check_position_coverage()
    twse, scanner = taiwan()
    events = timeline()
    panels = {a: (twse if a == 'TAIEX' else c.price(a)) for a in ASSETS}
    states = {a: c.states(a, px=px, local=True if a == 'TAIEX' else None)
              for a, px in panels.items()}
    base = measure(events, panels, states)
    seasons, early, ref = seasonal(scanner, twse)
    for name in ASSETS:
        t = base[name].iloc[-1]
        assert t.pre == (END if name in INDICES[:2] else END - pd.Timedelta(days=1))
        assert pd.isna(t['D0']) == (name in INDICES[:2])
        if name in INDICES:
            assert t.m > 0 and t.ma50 == t.ma200 == 0
    slices(base)
    test_clocks(events, panels, states, base)
    # Check the barely positive 21-session result independently. Keep day-count sensitivity
    # out of the conditioning features, which follow C12 exactly.
    tests = []
    for source, series in [('TWSE', twse), ('Yahoo', scanner)]:
        for marks_back in (20, 21, 22):
            i = -1-marks_back
            tests.append(dict(source=source, sessions=marks_back, start=series.index[i],
                              end=series.index[-1], start_close=series.iat[i],
                              end_close=series.iat[-1],
                              change_pct=100*(series.iat[-1]/series.iat[i]-1)))
    checks = pd.DataFrame(tests)
    official = checks.loc[checks.source.eq('TWSE')].set_index('sessions')
    cross = checks.loc[checks.source.eq('Yahoo')].set_index('sessions')
    assert official.start.equals(cross.start)
    assert (official.change_pct - cross.change_pct).abs().max() < .0001
    assert official.at[21, 'start'] == pd.Timestamp('2026-11-19')
    assert 0 < official.at[21, 'change_pct'] < .03
    checks.to_csv(CODE / 't02_momentum.csv', index=False, float_format='%.12g')
    return base, seasons, early, ref, checks


def _pct(value, decimals=2):
    return c.fmt(value, decimals) + '%' if pd.notna(value) else '—'


def _num(x, name, count=True):
    places = 3 if name.startswith('USD') else 2
    return c.fmt(x.median(), places) + (f' ({x.count()})' if count else '') if x.count() else '— (0)'


def _paths(df, name):
    return ' / '.join(_num(df[k], name, False) for k in HORIZONS)


def _tally(q):
    return f'{q.gt(0).sum()}/{q.count()}'


def _counts(d):
    return '/'.join(str(d[k].count()) for k in HORIZONS)


def _median_and_wins(x):
    return _pct(x.median()) + ' · ' + _tally(x)


def plot(base, seasons, early):
    """Independent strips. The release and scanner windows have different starts and horizons."""
    import matplotlib.pyplot as plt
    z = choose(base['TAIEX'].iloc[:-1], 'Tighter')
    below = z[z.ma200.eq(0)]
    left = [('Above 200', z.loc[z.ma200.eq(1), 'D0']),
            ('Below 200', below.D0),
            ('Below 200, list¹', below.loc[below.kind.str.contains('List'), 'D0'])]
    right = [('Prior → Dec end', early['December %']), ('21st → Dec end', seasons['December %']),
             ('21st → +20', seasons['+20 %'])]
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.15))
    fig.subplots_adjust(left=.153, right=.973, top=.65, bottom=.235, wspace=.65)
    fig.text(.035, .962, 'Taiwan’s first reaction and the year-end window', fontsize=14, weight='bold', va='top')
    fig.text(.035, .865, 'TAIEX simple returns, %     ·     Each dot is one observation. The bar marks the median. Counts show gains / total.',
             fontsize=9.2, color=c.GREY)
    for i, (ax, groups) in enumerate(zip(axes, [left, right])):
        x0 = .035 if i == 0 else .542
        fig.text(x0, .765, ['First close after tighter US controls', 'December entries, 2011–25'][i],
                 weight='bold', fontsize=10.6)
        fig.text(x0, .711, ['Prior close to D0, 2018–14 Dec 2026', 'Entry close to year-end or 20 more closes'][i],
                 color=c.GREY, fontsize=8.7)
        ax.axvline(0, color=c.GREY, lw=.9, zorder=1)
        ax.set(xlim=(-6.4, 12.3), xticks=[-6, -3, 0, 3, 6, 9, 12], ylim=(-.49, 2.49), yticks=[])
        ax.grid(axis='x', lw=.6)
        for j, (tag, values) in enumerate(groups):
            y = 2 - j
            a = np.sort(values.dropna().to_numpy())
            med = np.median(a)
            color = c.BRICK if med < 0 else c.TEAL
            # Spread close points into deterministic, evenly spaced vertical tiers.
            placed = []
            for value in a:
                occupied = {rank for xp, rank in placed if value - xp < .57}
                rank = next(n for n in (0, 1, -1, 2, -2, 3, -3, 4, -4) if n not in occupied)
                placed.append((value, rank))
            ax.scatter(a, [y + .112*r for _, r in placed], s=22, color=color, alpha=.69,
                       edgecolors='white', linewidth=.5, zorder=2)
            ax.plot([med, med], [y-.285, y+.285], color=c.NAVY, lw=2.3, zorder=3,
                    solid_capstyle='round')
            ax.text(-.045, y+.137, tag, ha='right', va='center', transform=ax.get_yaxis_transform(),
                    fontsize=8.7, weight='bold')
            ax.text(-.045, y-.166, _median_and_wins(values), ha='right', va='center',
                    transform=ax.get_yaxis_transform(), fontsize=8, color=color)
            if j != 2:
                ax.axhline(y-.5, color='#e2e7eb', lw=.7, xmin=0, xmax=1, zorder=0)
        ax.tick_params(axis='x', labelsize=8)
    c.finish(fig, '02', '¹ Only the listing actions below the 200-session mean. Prior = last close before 21 Dec. '
             '21st = first close on or after 21 Dec. The +20 endpoint falls in January. TWSE events and Yahoo ^TWII seasonals.')


def history(base, seasons, early, ref):
    # One reference, outside all historical medians. Store its partial outcomes separately.
    snap = []
    for group in ('Tighter', 'All'):
        for name in ASSETS:
            df = base[name]
            now = df.iloc[-1]
            if group == 'Tighter':
                snap.append({'asset': name, **now.to_dict()})
            target = now.drop([*HORIZONS, 'end_D0', 'end_+5', 'end_+20'])
            d = choose(df.iloc[:-1], group)
            c.record(2, name, d, target, HORIZONS, CLOCK + ' ' + LOCAL[name],
                     label=f'{name} · {CLASS[group]}')
    pd.DataFrame(snap).to_csv(CODE / 't02_live.csv', index=False, float_format='%.10g',
                              date_format='%Y-%m-%d')
    rule = ('Yahoo ^TWII, 2011–25, one observation per December. Simple % unless labelled log. '
            'States at entry. The 18 Dec 2026 close is the latest comparison. '
            'Story unknown. [All entry and exit dates](t02_tape.md#december-entry-dates).')
    c.record(2, 'TAIEX', seasons, ref, SCANNER,
             'First close on or after 21 Dec to the last close in December and to the 20th later '
             'Yahoo mark in January. ' + rule, label='TAIEX · Scanner')
    c.record(2, 'TAIEX', early, ref, EARLIER,
             'Last close before 21 Dec to the first close on or after 21 Dec, the final December '
             'close and 20 marks after entry. Fixed exit is 20 marks after the first close on or '
             'after 21 Dec, hence 21 after this earlier entry. ' + rule,
             label='TAIEX · Before 21 Dec')


def _cohorts(base):
    rows = []
    for key, label in CLASS.items():
        subset = {n: choose(x.iloc[:-1], key) for n, x in base.items()}
        assert len({_counts(x) for x in subset.values()}) == 1
        rows.append([label, _counts(subset['TAIEX']), *[_paths(df, n) for n, df in subset.items()]])
    return c.table(['US action', 'n', *ASSETS], rows)


def _month_split(base):
    rows = []
    for kind, late in product(('All', 'Tighter'), (True, False)):
        sub = {}
        for name, x in base.items():
            d = choose(x.iloc[:-1], kind)
            sub[name] = d[d.late_december.eq(late)]
        assert len({_counts(x) for x in sub.values()}) == 1
        label = CLASS[kind] + (' · 18–31 Dec' if late else ' · other dates')
        rows.append([label, _counts(sub['TAIEX']), *[_paths(x, k) for k, x in sub.items()]])
    return c.table(['US calendar date', 'n', *ASSETS], rows)


def _cross_index(base):
    rows = []
    for idx in INDICES:
        z = choose(base[idx].iloc[:-1], 'Tighter')
        for key, description in [('ma50', '50'), ('ma200', '200'), ('m', '21 marks')]:
            for test in (True, False):
                positions = z.loc[z[key].gt(0).eq(test)].index
                path = [base[name].loc[positions] for name in ASSETS]
                sign = ('up' if test else 'down or flat') if key == 'm' else (
                    'above' if test else 'at/below')
                assert len({_counts(x) for x in path}) == 1
                rows.append([f'{idx} · {description} {sign}', _counts(path[0]),
                             *[_paths(x, k) for k, x in zip(ASSETS, path)]])
    return c.table(['Index state', 'n', *ASSETS], rows)


def _season_table(seasons, early):
    rows = []
    for (_, a), (_, b) in zip(early.iterrows(), seasons.iterrows(), strict=True):
        rows.append([a.pre.date(), b.pre.date(), a.through_dec.date(), c.fmt(a['First %']),
                     c.fmt(a['December %']), c.fmt(b['December %']),
                     f"{a.end_20.date()} · {c.fmt(a['+20 %'])}",
                     f"{b.end_20.date()} · {c.fmt(b['+20 %'])}"])
    return c.table(['Prior', 'Scanner', 'Dec end', 'Prior → scanner', 'Prior → Dec end',
                    'Scanner → Dec end', 'Prior +20', 'Scanner +20'], rows)


def _clock_summary(base):
    changes = pd.read_csv(CODE / 't02_clock_checks.csv', parse_dates=['event'])
    rows = []
    for variant, label in [('base', 'Main'), ('late', 'Later'), ('early', 'Earlier'),
                           ('filed', 'Filing')]:
        bundle, counts = [], []
        for name, x in base.items():
            y = choose(x.iloc[:-1], 'Tighter').set_index('event')[list(HORIZONS)].copy()
            alt = changes[changes.asset.eq(name) & changes.alternative.eq(variant)].set_index('event')
            dates = alt.index.intersection(y.index)
            y.loc[dates] = alt.loc[dates, list(HORIZONS)]
            counts.append(_counts(y))
            bundle.append(_paths(y, name))
        assert len(set(counts)) == 1
        rows.append([label, counts[0], *bundle])
    return c.table(['Clock', 'n', *ASSETS], rows)


def details(base, seasons, early, checks):
    x, y = checks[checks.source.eq('TWSE')].set_index('sessions'), checks[
        checks.source.eq('Yahoo')].set_index('sessions')
    t = base['TAIEX'].iloc[-1]
    previous = choose(base['TAIEX'].iloc[:-1], 'Tighter')
    subgroup = previous[previous.ma50.eq(0) & previous.ma200.eq(0)]
    exact = subgroup[subgroup.m.gt(0)]
    dated = pd.read_csv(CODE / 't02_actions.csv', keep_default_na=False)
    assert exact.empty and subgroup.m.max() < -4.9
    below_scan = seasons[seasons.ma50.eq(0) & seasons.ma200.eq(0)]
    below_prior = early[early.ma50.eq(0) & early.ma200.eq(0)]
    assert below_scan.pre.dt.year.equals(below_prior.pre.dt.year)
    assert below_scan.m.lt(0).all() and below_prior.m.lt(0).all()
    losses = seasons.loc[seasons['+20 %'].lt(0)].set_index(seasons.pre[seasons['+20 %'].lt(0)].dt.year)
    assert list(losses.index) == [2015, 2019]
    last = dated.iloc[-1]
    assert last.news_times_et.endswith('2026-12-18T12:49:29')
    assert len(dated[dated.day.str.startswith('2026-12-18')]) == 1
    active = []
    for k, d in base.items():
        r = d.iloc[-1]
        ma = ''.join('A' if r[key] else 'B' for key in ('ma50', 'ma200'))
        active.append([k, r.pre.date(), _pct(r.w), _pct(r.m, 3), ma, c.fmt(r.rv, 2, False),
                       r.end_D0.date() if pd.notna(r.end_D0) else 'Pending',
                       _pct(r.D0, 3 if k.startswith('USD') else 2)])
    live_table = c.table(['Asset', 'Pre', '5 marks', '21 marks', '50/200', 'RV×', 'D0 mark', 'D0'], active)
    day_count = dated.clock.eq('Day').sum()
    archive_check = seasons.dropna(subset=['twse_20_pct'])
    assert archive_check.twse_20_pct.gt(0).equals(archive_check['+20 %'].gt(0))
    shifted = archive_check.loc[archive_check.end_20.ne(archive_check.twse_end_20)]
    assert shifted.pre.dt.year.tolist() == [2014, 2018]
    pre_pair = _median_and_wins(early['Fixed exit %'])
    overlap = previous[previous.late_december].iloc[0]
    concurrent = seasons[seasons.pre.eq(overlap.end_D0)].iloc[0]
    assert concurrent.end_20 == overlap['end_+20']
    assert overlap.event == pd.Timestamp('2020-12-18')
    other_years = seasons[seasons.pre.dt.year.ge(2018) & seasons.pre.dt.year.ne(2020)]
    assert len(other_years) == 7
    last_list = choose(previous, 'List').iloc[-1]
    assert last_list.event == pd.Timestamp('2026-11-23')
    meta = f"""# Policy dates, market clocks and the December comparison

[Scan](../stands_out.md) · [Policy calendar with sources](t02_actions.csv) · [Register filings and issues](t02_register.csv) · [Live reference](t02_live.csv) · [All states and neighbours](t02_states.md) · [Source receipts](t02_sources.csv)

## Friday’s reference

The FinancialJuice archive on 18 Dec 2026 has a 12:42 ET report of a planned US list expansion and a 12:49 ET report naming Megaspeed International Indonesia. Both give the same observation dates. The 23 Nov filing already named related firms in Malaysia, Singapore and Thailand. The November action coincided with a TAIEX D0 of {_pct(last_list.D0)} from 23 to 24 Nov 2026 (n=1). The current event relies on Friday news. A Register filing for that date was unavailable.

{live_table}

A/B means above or at/below each mean. The return runs from the last prior close or fixing to the first after the release. The 18 Dec NY data stop precedes both Asian D0 closes. Later horizons are still open everywhere. US dollar pairs rise when the local currency weakens.

### The Taiwan sign is fragile

- TWSE TAIEX rose from {x.at[21, 'start_close']:,.2f} on 19 Nov to {x.at[21, 'end_close']:,.2f} on 18 Dec 2026, or {_pct(t.m, 5)} over 21 sessions. Yahoo agrees at {_pct(y.at[21, 'change_pct'], 5)}. The respective 50- and 200-session means on 18 Dec were {t.mean50:,.2f} and {t.mean200:,.2f}.
- Holding 18 Dec fixed, starting on 20 Nov gives {_pct(x.at[20, 'change_pct'])} over 20 sessions. Starting on 18 Nov gives {_pct(x.at[22, 'change_pct'])} over 22. The [cross-check](t02_momentum.csv) preserves the 21-session C12 cut.
- Of {len(previous)} earlier tightening dates, {len(subgroup)} were below both TAIEX means and {len(exact)} of those had a positive prior 21-session return. Their prior returns ranged from {_pct(subgroup.m.min())} to {_pct(subgroup.m.max())}. TAIEX median % from the prior close to D0 / +5 / +20 was {_paths(subgroup, 'TAIEX')} (n={_counts(subgroup)}). Even a small switch in Friday’s sign would leave a large gap in the size of the move.
- Both December entry rules put TAIEX below both means in {len(below_scan)}/{len(seasons)} years. All had negative prior 21-session returns at entry. From the scanner close in those years to the last December close, TAIEX gained in {_tally(below_scan['December %'])} (median {_pct(below_scan['December %'].median())}) and to 20 marks later it gained in {_tally(below_scan['+20 %'])} (median {_pct(below_scan['+20 %'].median())}).

## Returns after earlier actions

All reaction tables below use **D0 / +5 / +20**. Entries are median simple % from each asset’s last observed pre-release close or fixing to the first subsequent mark, then to 5 and 20 additional marks after D0. The three n apply across assets in each row. The sample runs from 16 Apr 2018 through 14 Dec 2026, with marks through 18 Dec 2026. Every prior close and endpoint appears in the [event ledger](t02_events.csv).

{_cohorts(base)}

The listing and no-listing rows partition the tightening sample. Counts are dates. Same-package notices share one trigger. Distinct dates can share a news cycle and overlap in returns, including the successive July 2022 votes. The current action is separate from every historical count.

### Last two weeks of December

{_month_split(base)}

SMIC on 18 Dec 2020 is the single earlier late-December tightening. The other observation, 26 Dec 2024, was a technical amendment. YMTC hit the wires and was filed on 15 Dec 2022, four days before its 19 Dec Register issue. Using the issue date would move it across the 18 Dec boundary and include the first response in the conditioning window.

### Equity state before tightening

Each row conditions **every asset** on the named index immediately before the US action. Returns still use each market’s own clock. The [machine-readable splits](t02_by_index.csv) include pooled and listing cases plus counts by direction. The [full state tables](t02_states.md) use each instrument’s own pre-event features.

{_cross_index(base)}

The Taiwan split changes with the trend measure. At or below the 200-session mean the D0 median was {_num(previous.loc[previous.ma200.eq(0), 'D0'], 'TAIEX')} versus {_num(previous.loc[previous.ma200.eq(1), 'D0'], 'TAIEX')} above it. For the 50-session mean the same comparison was {_num(previous.loc[previous.ma50.eq(0), 'D0'], 'TAIEX')} versus {_num(previous.loc[previous.ma50.eq(1), 'D0'], 'TAIEX')}. These are percentages with n in parentheses.

## December entry dates

2011–25, n=15 for each comparison. Prior means the last ^TWII mark before 21 Dec. Scanner means the first close on or after 21 Dec. The last two columns give the date and simple return 20 Yahoo marks from their respective entries. All figures in this table are percentages.

{_season_table(seasons, early)}

- Prior to scanner gave {_median_and_wins(early['First %'])}, shown as median and positive count. Prior to the last December print gave {_median_and_wins(early['December %'])} versus {_median_and_wins(seasons['December %'])} starting at the scanner close.
- Twenty marks from each entry gave {_median_and_wins(early['+20 %'])} from prior versus {_median_and_wins(seasons['+20 %'])} from scanner. Exiting on the **same January date** as the scanner, the earlier entry gave {pre_pair} over 21 marks.
- In the only earlier late-December tightening, the 21 Dec 2020 TAIEX reaction close was also the scanner entry. Both exits fell on 19 Jan 2021. The event move from 18 Dec 2020 was {_pct(overlap['+20'])} and the scanner move was {_pct(concurrent['+20 %'])}. That is one overlapping observation. In the other seven 2018–25 entry years, the scanner gained in {_tally(other_years['+20 %'])} over the 20 following marks (median {_pct(other_years['+20 %'].median())}).
- The extremes scanner uses log returns. Its 20-mark median is {_pct(seasons['+20 log %'].median())} log, with {_tally(seasons['+20 log %'])} positive. This replays 21 Dec as the run date in the requested years. The two simple losses over 20 marks were {_pct(losses.at[2015, '+20 %'])} from 21 Dec 2015 and {_pct(losses.at[2019, '+20 %'])} from 23 Dec 2019. **Story unknown.**
- TWSE sessions are used for policy dates. In Dec 2014–Dec 2026, Yahoo and TWSE agree within 0.001 bp across 2,928 common dates. TWSE has some additional sessions including Saturday 22 Dec 2018. Comparing 20 marks after the first close on or after 21 Dec in the {len(archive_check)} overlapping entry years (2014–25), the exits differ in 2014 and 2018. All signs agree. Both sets of dates sit in the scanner rows of the ledger.

## Selection and timing

- This is a hand-screened sample of US chip controls, licensing changes, Entity List actions and successful chamber votes. Coverage favours measures affecting the Asian supply chain. The listing sample includes chip makers, technology and equipment suppliers, supercomputing entities and intermediaries implicated in chip diversion. Some were part of wider actions. Exclusions include Russia-only listings, generic tariff and sanctions changes, repeat extensions of the same temporary licence, procedural votes, proposals and allegations alone. The vote screen requires a recorded division. The mixed row combines Huawei additions and temporary relief. The 15 May 2020 rule is classified by the new Huawei restriction despite same-day rollover of the temporary licence.
- The [curated inputs](t02_calendar.csv) key directly to the [source receipts](t02_sources.csv). The Register text comes from the Lexifina public GovInfo archive. **FR** uses the lead document’s *Filed* stamp as an Eastern-time public inspection proxy. The archived GovInfo issue date is reported separately. The 14 Dec 2026 news connects to a 15 Dec Register excerpt in RegQA. The official links in the register file identify provenance only.
- **FJ** uses FinancialJuice IDs in a public archive, converted from offset-stamped time. The 16 and 23 Nov 2026 wires preceded the filings, with a prospective report on the 23rd. A **Disclosure** uses the after-close clock in Nico Piazzi’s secondary chronology. The vote records use the partycohesion roll-call compilation, with a Congress-wide identifier in the audit file. Votes include subsidy and supply legislation, so the main comparison isolates tightening actions.
- The public v7 Reuters and Bloomberg archive supplies dated headline metadata, including rows labelled quarantined. These can corroborate or trail a filing. Their dates do not establish the exact first tradable minute. The {day_count} **Day** cases lack an intraday clock. The main case assumes a US daytime release after Asia and before both NY marks. Prior leaks, overnight reports, other macro news and concurrent earnings can dominate any measured move.
- TAIEX and KOSPI use local cash closes. SOX uses US cash closes. USDTWD and USDKRW use H.10 noon NY through 30 Nov 2026 and the Yahoo hour ending 17:00 NY from 1 Dec. Some November paths span both conventions. No direct contract appeared in the 2011–26 CFTC TFF market names for these five instruments. Positioning is blank.

### How timing affects the tightening sample

The same prior-to-D0 / +5 / +20 median % and n conventions apply. Later places day-only cases after both US marks. Earlier moves afternoon filings before both US marks to illustrate possible earlier publicity. Filing substitutes the lead FR filing where an earlier press item was used and the filing time is available. [Changed windows](t02_clock_checks.csv) give both origins and the alternative endpoints.

{_clock_summary(base)}
"""
    (CODE / 't02_tape.md').write_text(meta)


def publish(base, seasons, early):
    rows = []
    for name in ASSETS:
        d = base[name]
        prior = choose(d.iloc[:-1], 'Tighter')
        by_trend = ' / '.join(_num(prior.loc[prior.ma200.eq(v), 'D0'], name) for v in [0, 1])
        live = d.D0.iat[-1]
        current = 'Pending' if pd.isna(live) else c.fmt(live, 3 if name.startswith('USD') else 2)
        assert _counts(prior) == '39/38/37'
        rows.append([name, current, *[_num(prior[k], name, False) for k in HORIZONS], by_trend])
    board = c.table(['Asset', '18 Dec D0', 'D0 (39)', '+5 (38)', '+20 (37)',
                     'D0 at/below vs above 200 (n)'], rows)
    q = base['TAIEX']
    old = choose(q.iloc[:-1], 'Tighter')
    listed = choose(old, 'List')
    below = listed[listed.ma200.eq(0)]
    late = old[old.late_december]
    assert len(late) == 1 and len(below) == 4
    text = f"""
**The scanner starts at Monday’s close, after Taiwan’s first reaction.** In 2011–25, TAIEX rose in {_tally(seasons['+20 %'])} years from the first close on or after 21 Dec to 20 marks later in January (median {_pct(seasons['+20 %'].median())}). To the last December close, that entry gave {_tally(seasons['December %'])} gains ({_pct(seasons['December %'].median())}), versus {_tally(early['December %'])} ({_pct(early['December %'].median())}) from the last close before 21 Dec. The intervening session rose {_tally(early['First %'])} times ({_pct(early['First %'].median())}). Story unknown.

The [18 Dec report](code/t02_tape.md) named Megaspeed Indonesia at 12:49 ET, after both Asian closes. The table shows earlier US tightenings, 16 Apr 2018–14 Dec 2026. Medians are simple % from the prior mark to the first after news (D0) and to 5 and 20 further marks. FX uses NY noon through November and 17:00 in December 2026.

{board}

TAIEX closed below its 50- and 200-session means with a 21-session return of {_pct(q.m.iat[-1], 3)} (19 Nov–18 Dec). **No prior tightening matched all three signs.** Below the 200-day mean, list actions alone gave {_pct(below.D0.median())} on D0 (n={len(below)}). The sole earlier 18–31 Dec tightening was SMIC on 18 Dec 2020 (TAIEX D0 {_pct(late.D0.iat[0])}, n=1). [Bills, rules, calendar splits and clocks](code/t02_tape.md#returns-after-earlier-actions) · [Sources](code/t02_sources.csv)
"""
    headline = (f"TAIEX rose in {_tally(early['December %'])} years from the last close before 21 Dec to "
                f"December’s last close (median {_pct(early['December %'].median())}, 2011–25). "
                f"From the first close on or after 21 Dec to 20 marks later in January, it rose in {_tally(seasons['+20 %'])} (median {_pct(seasons['+20 %'].median())}).")
    caveat = ('No prior tightening matched a positive 21-session TAIEX move below both means. '
              'Only one earlier tightening fell in 18–31 Dec. Event windows overlap.')
    c.publish(2, TITLE, text, headline, len(early), caveat, list(ASSETS), wanted=[
        'Direct Federal Register, Commerce BIS and Congress records are outside the allowlist. '
        'Public archives supply filing times, issue dates, votes and news. The 18 Dec report '
        'still needs its official filing and 15 dates lack an exact intraday clock.',
        'The TWSE archive returned HTTP 403 at Nov 2014. Exchange history from Dec 2014 covers '
        'every policy window. The 2011–25 scanner replay uses its own Yahoo ^TWII source.'
    ])


def main():
    base, seasons, early, ref, checks = run()
    history(base, seasons, early, ref)
    details(base, seasons, early, checks)
    plot(base, seasons, early)
    publish(base, seasons, early)


if __name__ == '__main__':
    main()
