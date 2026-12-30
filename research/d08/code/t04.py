"""D08 §4. Descriptive semiconductor-control event paths. Run from research/d08."""
import re
from zipfile import ZipFile

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

import common as c
from sources import CACHE, CODE, END, NY
from t04_sources import timeline

ASSETS = ['USDCNH', 'USDKRW', 'USDTWD', 'SOX', 'TAIEX']
OUT = ['+20', '+60', '20→60']
GROUPS = ['Statute', 'Rule', 'Listing']
TITLE = 'Chip export controls · statutes vs agency rules'
WINDOW = ('1 Jan 2018–21 Dec 2026. Simple % from the last pre-action mark to 20 / 60 sessions '
          'after the first subsequent mark, then +20 to +60.')
MARKS = {'USDCNH': '17:00 New York.',
         'USDKRW': 'Noon H.10 through Nov 2026, then 17:00 New York.',
         'USDTWD': 'Noon H.10 through Nov 2026, then 17:00 New York.',
         'SOX': 'US cash close.', 'TAIEX': 'Taipei 13:30 cash close.'}


def stamps(asset, days):
    """Compare local closes to the US timestamp. Never attach the US date to the Asia reaction."""
    if asset == 'TAIEX':
        return (days + pd.Timedelta(hours=13, minutes=30)).tz_localize('Asia/Taipei').tz_convert(NY)
    if asset == 'SOX':
        # No same-day anchor in this calendar falls on a US equity early close.
        hour = 16
    elif asset in ('USDKRW', 'USDTWD'):
        hour = np.where(days < pd.Timestamp('2026-12-01'), 12, 17)
    else:
        assert asset == 'USDCNH'
        hour = 17
    return (days + pd.to_timedelta(hour, unit='h')).tz_localize(NY)


def on_clock(asset, px, features, events, spx):
    marks = stamps(asset, px.index)
    assert marks.is_monotonic_increasing and marks.is_unique
    rows, paths = [], []
    for r in events.itertuples():
        stamp = pd.Timestamp(r.anchor_et).tz_localize(NY)
        i = int(marks.searchsorted(stamp, side='left')) - 1
        j = int(marks.searchsorted(stamp, side='right'))
        assert i >= 0 and marks[i] < stamp and (j == len(px) or stamp < marks[j])
        assert stamp - marks[i] < pd.Timedelta(days=12)
        row = features.iloc[i].to_dict()
        assert row['pre'] == px.index[i]
        row.update(asset=asset, event=stamp.tz_localize(None).normalize(),
                   stamp_et=stamp.isoformat(), context=r.context, group=r.group,
                   documents=r.documents, clock=r.clock)
        for h in (0, 20, 60):
            pos = j+h
            field = f'+{h}' if h else 'D0'
            row[f'end_{h}'] = px.index[pos] if pos < len(px) else pd.NaT
            row[field] = 100*(px.iat[pos]/px.iat[i]-1) if pos < len(px) else np.nan
            if asset == 'SOX' and pos < len(px):
                row[f'SOX_vs_SPX_{h}'] = (row[field] -
                    100*(spx.at[px.index[pos]]/spx.at[px.index[i]] - 1))
        k = j+60
        row['20→60'] = 100*(px.iat[k]/px.iat[j+20]-1) if k < len(px) else np.nan
        if k < len(px):
            assert np.isclose(1 + row['+60']/100, (1 + row['+20']/100)*(1 + row['20→60']/100))
            path = np.r_[0., 100*(px.iloc[j:k+1].values / px.iat[i] - 1)]
            assert np.isclose(path[21], row['+20']) and np.isclose(path[61], row['+60'])
            paths.append([asset, r.group, r.documents, *path])
            if asset == 'SOX':
                broad = spx.loc[px.index[j:k+1]]
                relative = path - np.r_[0., 100*(broad.values/spx.at[px.index[i]]-1)]
                assert np.isclose(relative[-1], row['SOX_vs_SPX_60'])
                paths.append(['SOX − SPX', r.group, r.documents, *relative])
        rows.append(row)
    return pd.DataFrame(rows), paths


def data(calendar):
    samples, checks, targets, curves = {}, [], {}, []
    spx = c.price('SPX')
    votes = calendar.loc[calendar.passage_et.notna()].copy()
    votes['anchor_et'] = votes.passage_et
    votes['clock'] = ['Final vote, Senate roll', 'Final vote, day only at 10 ET']
    late = votes[votes.documents.eq('116-92')].copy()
    late['anchor_et'] += pd.Timedelta(hours=8)
    late['clock'] = 'Final vote, day only at 18 ET'
    alt = calendar.loc[calendar.alternative_et.notna()].copy()
    alt['anchor_et'] = alt.alternative_et
    alt['clock'] = ['After signature post', 'Biren filing', 'FJ9853859', 'FJ9864964']
    changed = pd.concat([votes, late, alt], ignore_index=True)
    for asset in ASSETS:
        px = c.price(asset)
        assert px.index[-1] == END
        features = c.states(asset, px=px)
        f, p = on_clock(asset, px, features, calendar, spx)
        curves.extend(p)
        target = f.iloc[-1]
        assert target.group == 'Pending' and target.event == END
        assert target.pre == pd.Timestamp('2026-12-18' if asset.startswith('USD') else '2026-12-21')
        targets[asset] = target
        samples[asset] = f.loc[f.group.isin(GROUPS)].copy()
        # Preserve all timing and inclusion comparisons apart from the primary rows.
        checks.extend([f.loc[~f.group.isin(GROUPS)], on_clock(asset, px, features, changed, spx)[0]])
    audit = pd.concat(checks, ignore_index=True)
    path = pd.DataFrame(curves, columns=['asset', 'group', 'documents', *range(-1,61)])
    return samples, targets, path, audit


def summarise(frames):
    rows = []
    for asset in ASSETS:
        f = frames[asset]
        for name, d in (
                ('Statute', f[f.group.eq('Statute')]),
                ('Rule', f[f.group.eq('Rule')]),
                ('Paired rules', f[f.group.eq('Rule') & f['+60'].notna()]),
                ('Listing', f[f.group.eq('Listing')]),
                ('Rules + lists', f[f.group.isin(['Rule','Listing'])])):
            for h in OUT:
                x = d[h].dropna()
                rows.append(dict(asset=asset, group=name, horizon=h, n=len(x),
                                 median=x.median(), mean=x.mean(), down=x.lt(0).sum(),
                                 up=x.gt(0).sum(), lo=x.min(), hi=x.max()))
    return pd.DataFrame(rows)


def register(frames, targets):
    for group in GROUPS:
        for asset in ASSETS:
            df = frames[asset].query('group == @group').copy()
            t = targets[asset].drop(labels=['D0', *OUT, 'end_0', 'end_20', 'end_60',
                                            'SOX_vs_SPX_0', 'SOX_vs_SPX_20', 'SOX_vs_SPX_60'],
                                    errors='ignore')
            c.record('04', asset, df, t, OUT, WINDOW + ' ' + MARKS[asset] +
                     ' [21 Dec 16:34 ET vote](t04_evidence.md).', label=f'{asset} · {group}')


def position_check(frames):
    names = set()
    for year in range(2018, 2027):
        with ZipFile(CACHE/f'tff{year}.zip') as z:
            name, = z.namelist()
            names.update(line.split(',')[0] for line in z.read(name).decode('latin1').splitlines()[1:])
    pattern = r'(?i)Taiwan|TAIEX|TWD\b|Korea|KRW\b|\bWON\b|KOSPI|SOX\b|semiconductor|PHLX'
    assert not any(re.search(pattern, item) for item in names)
    assert any('RENMINBI' in item for item in names)
    assert frames['USDCNH'].net.notna().sum() == 1
    assert all(f.pctile.isna().all() for f in frames.values())


def expanded(frames, audit):
    """Sensitivity to counting general US-person authority and the Iran law."""
    return {a: pd.concat([f[f.group.eq('Statute')],
                          audit[audit.asset.eq(a) & audit.documents.isin(['117-263', '118-50'])]])
            for a, f in frames.items()}


def sox_context(f):
    """Descriptive reference, same 61 marks and same SPX dates."""
    x = c.price('SOX')
    spx = c.price('SPX').reindex(x.index)
    back = x.rolling(200).mean()
    ref = pd.DataFrame({'pre': x.index, 'ma200': x > back,
                        '+60': 100*(x.shift(-61)/x-1),
                        'end_60': x.index.to_series().shift(-61)})
    ref['SOX_vs_SPX_60'] = ref['+60'] - 100*(spx.shift(-61)/spx-1)
    ref = ref.loc['2018-01-01':].dropna()
    panels = {'Statute': f[f.group.eq('Statute')], 'Rule': f[f.group.eq('Rule')],
              'Listing': f[f.group.eq('Listing')], 'All SOX starts': ref}
    rows = []
    for name, g in panels.items():
        for above in [0, 1]:
            selected = g[g.ma200.eq(above)].dropna(subset=['+60']).sort_values('pre')
            xrel = selected.SOX_vs_SPX_60
            # Connected components of intersecting pre→+60 windows. These
            # are counts of overlapping runs, never independent sample sizes.
            starts = selected.pre.gt(selected.end_60.cummax().shift(fill_value=pd.Timestamp('1900-01-01')))
            rows.append(dict(group=name, above200=above, n=len(selected),
                             first=selected.pre.min(), last=selected.pre.max(),
                             runs=int(starts.sum()), price_med=selected['+60'].median(),
                             price_up=int(selected['+60'].gt(0).sum()),
                             rel_med=xrel.median(), lag=int(xrel.lt(0).sum())))
    return pd.DataFrame(rows).set_index(['group','above200'])


def figure(paths):
    # The agency median uses the same complete rule sample at every session.
    fig, axes = plt.subplots(2, 3, figsize=(10.7, 6.45))
    fig.subplots_adjust(left=.066, right=.978, top=.767, bottom=.157, hspace=.5, wspace=.29)
    fig.text(.032, .956, 'By +60, SOX and SPX had fallen after both laws.',
             fontsize=14.7, weight='bold')
    fig.text(.032, .915,
             'From the last pre-action mark to each session after D0, the first subsequent mark  ·  2018–21 Dec 2026',
             fontsize=9.9, color=c.GREY)
    hs = list(range(-1,61))
    series = [('115-232', c.NAVY, '2018 ECRA mandate  ·  1'),
              ('116-92', c.BRICK, '2019 Huawei clause  ·  1'),
              ('Rule', c.TEAL, 'BIS rule median  ·  15 complete paths')]
    for ax, asset in zip(axes.ravel(), ASSETS + ['SOX − SPX'], strict=True):
        d = paths[paths.asset.eq(asset)]
        ax.set_title(asset + ('  ·  pp' if asset == 'SOX − SPX' else '  ·  %'), fontsize=10.6, pad=8)
        ax.set_xlim(-1,61)
        ax.set_xticks([0,20,40,60], ['D0','+20','+40','+60'])
        ax.tick_params(labelsize=8.3)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1,2,2.5,5,10]))
        ax.spines['bottom'].set_visible(False)
        ax.grid(axis='y')
        ax.axhline(0, color='#9baebc', linewidth=.8)
        ax.axvline(20, color='#9baebc', linestyle=':', linewidth=.85)
        for item, col, label in series:
            sub = d[d.group.eq(item) if item == 'Rule' else d.documents.eq(item)]
            assert len(sub) == (15 if item == 'Rule' else 1)
            y = sub[hs].median(axis=0).to_numpy()
            ax.plot(hs, y, color=col, linewidth=1.7, label=label)
            ax.scatter([20,60], [y[21],y[61]], s=18, edgecolors='white', linewidth=.4,
                       zorder=4, color=col, clip_on=False)
    fig.legend(*axes[0,0].get_legend_handles_labels(), loc='upper left', ncol=3,
               bbox_to_anchor=(.024, .9), handlelength=2.4, columnspacing=2.5, fontsize=9.5)
    c.finish(fig, '04', 'US public law archive, BIS filings and D08 market panels. SOX minus SPX is a '
             'same-date difference in price returns. The 2019 SOX path ends 20 Mar 2020. '
             'Rule dates can overlap. Each panel uses its own scale.')


def fmt(x):
    return c.fmt(x, 3 if 0 < abs(x) < .005 else 2)


def pair(d):
    return ' / '.join(fmt(d[h].median()) for h in OUT[:2])


def table_main(frames, wider):
    rows = []
    for label, key in [('ECRA · 13 Aug 2018 (1)', '115-232'), ('Huawei · 20 Dec 2019 (1)', '116-92')]:
        rows.append([label] + [pair(f[f.documents.eq(key)]) for f in frames.values()])
    rules = [f[f.group.eq('Rule')] for f in frames.values()]
    assert all(r[OUT].count().tolist() == [16,15,15] for r in rules)
    rows.append(['BIS rules (16 / 15)'] + [pair(d) for d in rules])
    rows.append(['Wider law sample (4)'] + [pair(d) for d in wider.values()])
    return c.table(['US action (n)', *ASSETS], rows)


def approval_quote(targets):
    """The last full NY minute before each 21 Dec wire, through the final NY bar."""
    from markets import quote
    rows = []
    for asset in ASSETS[:3]:
        j = quote(asset, '_last')
        assert j['meta']['dataGranularity'] == '1m'
        t = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert(NY).tz_localize(None)
        x = pd.Series(j['indicators']['quote'][0]['close'], index=t).dropna()
        x = x.loc['2026-12-21 16:28':'2026-12-21 16:59']
        p, q, r = [x.at[END+pd.Timedelta(hours=16, minutes=m)] for m in [28,33,59]]
        assert np.isclose(r, targets[asset].level * (1+targets[asset].D0/100))
        rows.append([asset, f'{p:.5f}', f'{q:.5f}', f'{r:.5f}', fmt(1e4*(r/p-1)), fmt(1e4*(r/q-1))])
    return c.table(['Pair','16:28','16:33','16:59','From 16:28 bp','From 16:33 bp'], rows)


def detail(frames, targets, audit, summary, context, coverage, wider):
    scanned, reviewed, cutoff, touched = coverage
    target = targets['SOX']
    q = frames['SOX']
    compare = q[q.group.eq('Statute')]
    alt = audit[audit.asset.eq('SOX')]
    alt_launch = alt[alt.documents.eq('2026-23529')].iloc[0]
    nov = q[q.documents.eq('2026-23529')].iloc[0]
    rows = []
    for name, tick in targets.items():
        tag = ''.join('A' if tick[f'ma{m}'] else 'B' for m in (50,200))
        frame = frames[name]
        same = ((frame.w.gt(0) == (tick.w>0)) & (frame.m.gt(0) == (tick.m>0))
                & frame.ma50.eq(tick.ma50) & frame.ma200.eq(tick.ma200)
                & (frame.rv.gt(1) == (tick.rv>1)))
        rows.append([name, str(tick.pre.date()), fmt(tick.w), fmt(tick.m), tag,
                     f'{tick.rv:.2f}', fmt(tick.D0), f'{same.sum()}/{len(frame)}'])
    now = c.table(['Asset', 'Pre', '5 %', '21 %', '50 / 200', 'RV×', 'D0 %', 'Same signs'], rows)
    rows = []
    for k in ['Statute','Rule','Paired rules','Listing','Rules + lists']:
        data = summary.loc[summary.group.eq(k)].set_index(['asset','horizon'])
        def cell(a):
            r = data.loc[a]
            n = r.loc[OUT].n.astype(int).tolist()
            count = str(n[0]) if len(set(n)) == 1 else '/'.join(map(str, n))
            return ' / '.join(fmt(r.loc[h,'median']) for h in OUT) + f' ({count})'
        rows.append([k] + [cell(a) for a in ASSETS])
    by_group = c.table(['Screen', *ASSETS], rows)
    rows = []
    for (name, state), r in context.iterrows():
        if not r.n:
            continue
        rows.append([name, 'Above' if state else 'At or below', str(r['first'].date()),
                     str(r['last'].date()), int(r.n), int(r.runs) if name != 'All SOX starts' else '—',
                     fmt(r.price_med), fmt(r.rel_med), f'{r.lag}/{r.n}'])
    trend = c.table(['Sample', '200d', 'First start', 'Last start', 'n', 'Runs',
                     'SOX %', 'SOX−SPX pp', 'Lagged'], rows)
    rows = []
    for _, r in pd.concat([compare, alt[~alt.group.eq('Pending')]]).sort_values('stamp_et').iterrows():
        rows.append([r.documents, r.stamp_et[:16].replace('T',' '),r.clock,str(r.pre.date()),
                     str(r.end_20.date()) if pd.notna(r.end_20) else '—',
                     str(r.end_60.date()) if pd.notna(r.end_60) else '—',
                     *[fmt(r[h]) for h in OUT], fmt(r.get('SOX_vs_SPX_60'))])
    clocks = c.table(['Document', 'NY proxy', 'Clock', 'Pre', '+20 end', '+60 end', '+20 %',
                      '+60 %', 'Late %', '+60 vs SPX pp'], rows)
    qrel = compare.SOX_vs_SPX_60.tolist()
    geography = pd.concat([q[q.group.eq('Rule')], alt[alt.group.eq('Outside Asia rule')]])
    geography = geography.dropna(subset=['+60'])
    law_gap = compare['20→60'].median()
    rule_gap = q[q.group.eq('Rule')]['20→60'].median()
    delayed = wider['SOX']['20→60'].median()
    timing = alt[alt.documents.eq('115-232') & alt.clock.eq('After signature post')].iloc[0]
    other = wider['SOX']['+60'].median()
    strong = context.loc[('Rule',1)]
    weak = context.loc[('Rule',0)]
    today = target.w
    text = f"""# Chip export controls · when the market knew

[Scan](../stands_out.md) · [Source receipts](t04_sources.csv) · [Market inputs](market_sources.csv) · [Dates and documents](t04_calendar.csv) · [Pre-state tables and nearest paths](t04_states.md)

## The current event is a House vote

[FinancialJuice](t04_alerts.csv) flagged the vote at 10:14 ET on 21 Dec, reported passage was likely at 16:29 and reported House approval at **16:34:16 ET** (05:34:16 SGT on 22 Dec, ID 9903689). That puts the approval alert after both cash closes and before the 17:00 NY FX cut. The archive establishes neither a signature nor the definitive bill terms. No live outcome enters the history.

The 5- and 21-observation moves end at the last mark before that approval report. A/B means above / at or below the two averages, in order. D0 is pre to the first mark after the alert. FX D0 is Friday 18 to Monday 21 Dec, so most of that close-to-close window preceded the news. Both indices await D0. The last column counts earlier policy dates matching both return directions, both trends and high/low RV, without filtering by what came next.

{now}

SOX rallied {fmt(today)}% over five cash sessions from 14 to 21 Dec versus a maximum {fmt(q.w.max())}% across {len(q)} earlier pre-action weeks. Its 21 Dec close was {target.level:,.2f}, above its 50-session mean of {target.mean50:,.2f} and below its 200-session mean of {target.mean200:,.2f}. Both enacted examples started above their 200-session SOX means. No direct positioning split captures this rebound.

**FX into the close.** Yahoo minute closes on 21 Dec ET, from the last full bar before the 16:29 expectation and the last full bar before the 16:34 approval to the 16:59 bar (n=1 vote). These are indicative quotes outside Asian cash hours. Flat or stale marks, especially TWD, are possible. Most of the daily KRW and TWD appreciation preceded the vote report.

{approval_quote(targets)}

## How much of the late move belongs to chips?

{WINDOW} The [summary](t04_summary.csv) reports medians and n. Each cell gives **+20 / +60 / +20 to +60** and n in the same order. A single n applies throughout a cell. Paired rules keep identical observations for all three. Listings are separate Entity List actions. Rules plus lists counts their union once.

{by_group}

**The path matters.** From +20 to +60, SOX lost a median {fmt(abs(law_gap)).lstrip('+')}% after the two core laws versus {fmt(rule_gap)}% after the 15 rules with both exits. The earlier gain depends on when the 2018 law was public. Taking the 18:36 ET confirmation instead of the 15:37 ceremony proxy moves the ECRA +20 from {fmt(compare.iloc[0]['+20'])}% to {fmt(timing['+20'])}% (one law, last pre-mark through D0+20).

At +60 SOX minus same-date SPX was {fmt(qrel[0])} and {fmt(qrel[1])} percentage points. The second path ends on **20 March 2020**. The coincident market drawdown explains most of its absolute loss mechanically. The FX signs are sensitive to start dates. The [vote and approval windows](t04_alternatives.csv) show how USDKRW and USDTWD both changed sign at +60 in the 2018 comparison.

Adding the Dec 2022 expansion of US-person controls and the Apr 2024 Iran law moves median SOX from {fmt(compare['+60'].median())}% to {fmt(other)}% at +60 (n=2 to 4). The median +20 to +60 leg shrinks to {fmt(delayed)}%. Including the three Iran-related filings in the agency sample gives {fmt(geography['+60'].median())}% from pre to D0+60 and {fmt(geography['20→60'].median())}% from +20 to +60 (n={len(geography)}). One implements that very statute. Legal form and scope are hard to separate.

### The prior 200-session trend

Each row gives median SOX price return and median difference from the SPX price return on identical dates, pre to D0+60. The all-starts benchmark uses every SOX close from 1 Jan 2018 with 61 subsequent marks by 21 Dec 2026. Its windows overlap. Runs count groups of overlapping pre-to-+60 intervals within a row. They can include several public actions.

{trend}

SOX lagged SPX after {int(weak.lag)}/{int(weak.n)} below-trend product or access rules versus {int(strong.lag)}/{int(strong.n)} above. Those five weak starts overlap in just two groups, Aug–Oct 2022 and Dec 2024–Jan 2025. The three below-trend listing windows all went the other way. The median SOX spread move on those three listing dates was {fmt(context.loc[('Listing',0)].rel_med)} pp over the same window, larger than the median downside after the five product rules. That is the pain case for an equal-dollar sector short if buyers retain access.

## Dates and scope

- **Acts.** The [search log](t04_laws.csv) records {reviewed} text matches in {scanned:,} dated public laws from 1 Jan 2018 through {cutoff} in the Lexifina public archive. The keywords are in [the source reader](t04_sources.py). The two principal analogues impose a control mandate subsequently applied to semiconductor technology (PL 115-232 §1758, see BIS 2022-17125) or constrain removal of a chip customer from the Entity List (PL 116-92 §1260I, checked against the GovInfo XML). Neither set an AI chip quota. There is no like-for-like statutory cap in the screen.
- **Boundaries.** PL 117-263 separately adds foreign security services to US-person controls. PL 118-50 division N expands Iran foreign direct product controls, implemented by BIS 2024-16566. The wider sample includes both. CHIPS grant conditions, procurement restrictions and licensing transparency alone stay outside. The archive has gaps at PL 115-141, 115-285, 115-439, 117-159, 118-53, 118-63, 119-60 and 119-77. The enrolled FY26 S1071 §8521 concerns investment. Its text is a scope check only.
- **BIS.** The 2018–1 Dec 2026 Register archive has {touched} files mentioning the Bureau of Industry and Security in their first 3,000 characters. This hand-screened sample extends the [D07 chronology](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t02_calendar.csv). It covers technology, tools, advanced computing, chip customers and access restrictions affecting the Asian supply chain. List changes tied to chips, equipment, computing or diversion are kept separate unless part of a rule package. The screen excludes single-licence news, technical corrections, mixed revisions, relaxations and generic sanctions. The AI diffusion rule enters as announced. Coverage is incomplete.
- **Timing.** Use the lead rule’s Eastern filing stamp. A filing may follow publicity and precede the effective date. The Oct 2023 package also has a listing filing one day earlier. The 16 Nov 2026 remote access rule demonstrates the timing problem. From last SOX close before filing to D0+20 it gave {fmt(nov['+20'])}% ({nov.pre.date()} to {nov.end_20.date()}). From last close before the earlier wire it gave {fmt(alt_launch['+20'])}% ({alt_launch.pre.date()} to {alt_launch.end_20.date()}). Each is n=1. The 14 Dec announcement is confirmed by the 15 Dec RegQA Register excerpt. The 18 Dec Megaspeed headline lacks a confirming filing here and stays outside.
- **Legislative clocks.** The law files establish approval dates. For 13 Aug 2018, public posts at 14:19 ET (arrival), 15:37 (at Fort Drum) and 18:36 (already signed) bracket the session. Use the on-site post as a proxy and also show the late confirmation. For 20 Dec 2019 the live ceremony post is at 20:19 ET. The Senate conference votes are earlier alternative starts on the same bills. The 2018 roll has a timestamp. The 2019 roll is date-only, shown with 10:00 and 18:00 ET assumptions. Additional laws use 10:00 ET date proxies. None of these markers guarantees the first tradable surprise.
- **Markets.** USDCNH uses the NY close. USDKRW and USDTWD use H.10 noon through Nov 2026 then the 16:00–17:00 New York bar. USDCNH uses that bar from 2 Dec 2026. All three FX series end at the 16:59 minute close on 21 Dec. SOX uses the US cash close and TAIEX the local cash close, with ^TWII before Aug 2019 and TWSE thereafter. Earlier Saturday sessions may be absent. TAIEX spans the holiday from 17 to 30 Jan 2023 around one D0. The 2y control is US CMT. The 2018–26 CFTC financial futures files contain no direct SOX, TAIEX, KRW or TWD series. Only the 9 May 2024 listing has a fresh CNH observation, with no 52-report rank.

### SOX timing and classification checks

Each row is one date. Pre to +20 and +60 sessions after D0, then the +20 to +60 leg. Rows for the same document change the clock on a single action. See the [calendar](t04_calendar.csv) for the legal scope and the [other four assets](t04_alternatives.csv) for the same alternatives.

{clocks}
"""
    (CODE/'t04_evidence.md').write_text(text)


def report(calendar, coverage):
    frames, targets, paths, audit = data(calendar)
    position_check(frames)
    summary = summarise(frames)
    context = sox_context(frames['SOX'])
    wider = expanded(frames, audit)
    register(frames, targets)
    for name, df in [('alternatives', audit), ('summary', summary),
                     ('trend', context.reset_index())]:
        df.to_csv(CODE/f't04_{name}.csv', index=False, float_format='%.10g',
                  date_format='%Y-%m-%d')
    figure(paths)
    detail(frames, targets, audit, summary, context, coverage, wider)
    weak = context.loc[('Rule',0)]
    strong = context.loc[('Rule',1)]
    assert weak.lag == weak.n == 5 and weak.runs == 2
    assert strong.n == 10 and strong.lag == 1
    s = frames['SOX']
    laws = s.loc[s.group.eq('Statute')]
    assert laws['+20'].gt(0).all() and laws['+60'].lt(0).all()
    assert targets['SOX'].w > s.w.max() and targets['SOX'].ma200 == 0
    assert wider['SOX']['+60'].median() > 0
    short = f"""**Do not price a separate statute premium.** The [21 Dec House approval alert](code/t04_alerts.csv) came at 16:34 ET, after SOX closed. A signature is unverified. SOX was up at +20 and down at +60 after both laws on the main clock, but the Huawei window ended on 20 Mar 2020. Adding the 2022 US-person amendment and 2024 Iran law flips the +60 median positive.

Median % from the last mark before the signing proxy or BIS action to 20 / 60 sessions after the first subsequent mark, 1 Jan 2018–21 Dec 2026. A positive FX return means local weakness.

{table_main(frames, wider)}

**Watch SOX versus SPX.** When SOX started below its 200-day mean, it lagged SPX by a median {abs(weak.rel_med):.2f} pp from pre-rule close to D0+60 (5/5, two clusters). Above the mean, it beat SPX by {strong.rel_med:.2f} pp (9/10). SOX is below, but its {fmt(targets['SOX'].w)}% rebound from 14 to 21 Dec exceeded all {len(s)} earlier pre-action weeks. Short SOX against SPX only if access tightens and SOX closes below its 50-day mean. Exit on a reclaim. [Timing, listing actions and alternative laws](code/t04_evidence.md)"""
    headline = ('SOX was up at +20 and down at +60 after both laws, from the last pre-ceremony close '
                'to 20 and 60 sessions after the next close. Adding two broader laws turns the +60 median positive.')
    caveat = ('Two indirect analogues. The 2018 +20 depends on the signing clock. '
              'The Huawei horizon ends 20 Mar 2020. Monday’s House vote does not establish enactment.')
    wanted = ['Chip controls — direct Congress.gov, GovInfo and Federal Register records for gaps in the '
              'public archives, including the 21 Dec enrolled text, signature status and exact announcement '
              'times. Those official hosts are outside the allowlist.']
    c.publish('04', TITLE, short, headline, len(laws), caveat, ASSETS, wanted)


if __name__ == '__main__':
    report(*timeline())
