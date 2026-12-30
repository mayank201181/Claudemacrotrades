"""D08 12 · USDIDR record marks. Run from research/d08 after the shared market build."""
import numpy as np
import pandas as pd
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, publish, record, states, table
from sources import CODE, END
from t12_inputs import HIGH, START, inputs, policy, prices, save, y2
from t12_news import NAMED, COUNTRY, reports

H = (5, 20, 60)
FIELDS = [f'+{i}' for i in H]
WINDOW = ('USDIDR % from record close D to the exact 5th, 20th and 60th subsequent {clock}. '
          'State through last observed mark strictly before D. US 2y through prior US date.')
CLOCKS = {'Jakarta': 'BI fixing dates, 15:00–16:00 WIB IDR=X bar close. A missing exit is left blank',
          'BI': 'JISDOR fixes', 'ECB': 'ECB reference crosses', 'RBA': 'RBA daily crosses'}
LABELS = {'Jakarta': '16:00 Jakarta', 'BI': 'BI JISDOR', 'ECB': 'ECB reference', 'RBA': 'RBA AUD cross'}


def iso(date):
    return str(date.date())


def run(x, label, cap, hikes, active, curve):
    """The prior watermark is point-in-time. Missing bars never create returns."""
    series = x.dropna()
    prior = series.cummax().shift().clip(lower=cap)
    dates = series.index[series.gt(prior)]
    idx = series.index.searchsorted(dates)
    d = states('USDIDR', px=series, local=True).iloc[idx - 1].copy()
    d.index = dates
    d['event'] = dates
    d['D'] = x.loc[dates]
    d['record_before'] = prior.loc[dates]
    d['prior_session'] = x.index.to_series().shift().reindex(dates)
    d['missed_prior'] = d.pre.ne(d.prior_session)
    # Before the start of the modern BI regime the lookback is unclassified.
    d['last_hike'] = [hikes[hikes < day].max() for day in dates]
    d['month_start'] = dates - pd.DateOffset(months=1)
    d['hike'] = np.where(d.month_start.lt(START), 'Unknown',
                         np.where(d.last_hike.ge(d.month_start), 'Yes', 'No'))
    d['active_report'] = d.index.isin(active) if label == 'Jakarta' else np.nan
    d['context'] = ['BI ' + (iso(day) if flag == 'Yes' else 'no hike' if flag == 'No' else 'unclassified')
                    for day, flag in zip(d.last_hike, d.hike)]
    if label == 'Jakarta':
        local = states('USDIDR', px=series, y2=curve, local=True).iloc[idx - 1].copy()
        for field in ['ydate', 'y5', 'y21']:
            d['id2_' + field] = local[field].to_numpy()
        assert d.id2_ydate.le(d.pre).all()
    for h in H:
        # The exit date is defined by the venue calendar even if its price is absent.
        d[f'exit{h}'] = x.index.to_series().shift(-h).reindex(dates)
        d[f'price{h}'] = x.shift(-h).reindex(dates)
        d[f'+{h}'] = 100 * (d[f'price{h}'] / d.D - 1)
        d[f'next_hikes{h}'] = [len(hikes[(hikes > s) & (hikes <= t)]) if pd.notna(t) else np.nan
                                for s, t in zip(dates, d[f'exit{h}'])]
        if label == 'Jakarta':
            d[f'reports{h}'] = [len(active[(active > s) & (active <= t)]) if pd.notna(t) else np.nan
                                  for s, t in zip(dates, d[f'exit{h}'])]
    d['immediate'] = (100 * (x / x.shift() - 1)).reindex(dates)
    if label == 'Jakarta':
        d['start2'] = x.index.to_series().shift(-2).reindex(dates)
        d['level2'] = x.shift(-2).reindex(dates)
        d['move2'] = 100 * (d.level2 / d.D - 1)
        for h in (5, 10, 20):
            d[f'exit{h}'] = x.index.to_series().shift(-h).reindex(dates)
            d[f'from2_{h}'] = 100 * (x.shift(-h).reindex(dates) / d.level2 - 1)
        assert d.at[HIGH, 'start2'] == END
        assert d.hike.eq('Yes').equals((d.event - d.last_hike).dt.days.le(30))
    assert d.pre.lt(d.event).all() and d.D.gt(d.record_before).all()
    return d


def register(frames):
    for k, d in frames.items():
        suffix = ' At each reference fix a high is specific to that clock.' if k != 'Jakarta' else ''
        sample = d[d.hike.ne('Unknown')]
        assert HIGH == sample.index.max()
        record(12, 'USDIDR', sample, sample.loc[HIGH], FIELDS, WINDOW.format(clock=CLOCKS[k]) + suffix,
               label=LABELS[k])
    j = frames['Jakarta']
    after = j.loc[j.hike.eq('Yes')].copy()
    for col in ['ydate', 'y5', 'y21']:
        after[col] = after['id2_' + col]
    nearest = record(12, 'USDIDR', after, after.loc[HIGH], ['+5'],
                     'USDIDR % from 16:00 Jakarta on D to the fifth subsequent BI fixing date at 16:00. '
                     'Only records with a hike in the prior calendar month. Last observed prior close, '
                     'including PHEI Indonesia 2y through that local date.',
                     label='16:00 Jakarta · recent hike · domestic 2y')
    record(12, 'USDIDR', j, j.loc[HIGH], ['from2_5', 'from2_10', 'from2_20'],
           'USDIDR % at 16:00 Jakarta, second BI fixing date after record D to the 5th, 10th and 20th '
           'after D. Three, eight and eighteen sessions held. States end at the last observed mark before D.',
           label='16:00 Jakarta · two sessions later')
    # The older indicative cross is a regime comparison, never pooled into the policy split.
    old = frames['RBA'].query("hike == 'Unknown'")
    record(12, 'USDIDR', old, frames['RBA'].loc[HIGH], FIELDS,
           WINDOW.format(clock=CLOCKS['RBA']) + ' Pre-BI-rate era, foreign exchange regimes differ. '
           'Comparison against the 16 Dec 2026 state.',
           label='RBA · before the BI Rate record')
    return nearest


def samples(panels, quotes, news):
    rows = []
    for k, d in panels.items():
        for tag in ('All modern', 'Yes', 'No', 'Unknown'):
            u = d[d.hike.ne('Unknown') if tag == 'All modern' else d.hike.eq(tag)]
            if u.empty:
                continue
            for h in H:
                rows.append(describe(u, k, tag, h))
    z = quotes['Jakarta']
    j = quotes['BI']
    d = panels['Jakarta']
    stricter = z.fillna(j).cummax().shift()
    for name, select in [
        ('Above 17,000', d.D.gt(17000)),
        ('Check missing bars with JISDOR', d.D.gt(stricter.reindex(d.index))),
        ('Prior BI day observed', ~d.missed_prior),
        ('BI record on same day', d.index.isin(panels['BI'].index)),
        ('BI named in active report', d.index.isin(news[news.rule == NAMED].date)),
        ('BI or country report', d.index.isin(news[news.rule.isin([NAMED, COUNTRY])].date)),
        ('Pre 5 rose', d.w.gt(0)), ('Pre 5 fell', d.w.lt(0)), ('Pre 5 flat', d.w.eq(0)),
        ('Pre 21 rose', d.m.gt(0)), ('Pre 21 fell', d.m.lt(0)), ('Pre 21 flat', d.m.eq(0)),
        ('Local 2y up in 5', d.id2_y5.gt(0)), ('Local 2y flat or down in 5', d.id2_y5.le(0)),
    ]:
        u = d.loc[select]
        for h in H:
            for tag, group in [('All', u), ('Yes', u[u.hike == 'Yes']), ('No', u[u.hike == 'No'])]:
                rows.append(describe(group, name, tag, h))
    for h in H:
        for g, u in d.groupby('hike'):
            # Select first available signal, then block fresh entries until its
            # scheduled exit. A missing exit still consumes the whole window.
            keep = []
            for date, row in u.iterrows():
                if not keep or date > u.at[keep[-1], f'exit{h}']:
                    keep.append(date)
            rows.append(describe(u.loc[keep], 'Spaced within hike group', g, h))
    return pd.DataFrame(rows)


def describe(d, name, tag, h):
    x = d[f'+{h}'].dropna()
    return dict(rule=name, prior_hike=tag, sessions=h, n=len(x), signals=len(d), median_pct=x.median(),
                up=x.gt(0).sum(), down=x.lt(0).sum(), flat=x.eq(0).sum(), min_pct=x.min(), max_pct=x.max(),
                missing_exit_quote=int((d[f'+{h}'].isna() & d[f'exit{h}'].notna()).sum()),
                unfinished=int(d[f'exit{h}'].isna().sum()))


def build():
    receipts = inputs()
    quotes, caps, diagnostics = prices(receipts)
    hikes, ownership = policy()
    news = reports(receipts)
    active = pd.DatetimeIndex(news[news.rule.eq(NAMED)].date)
    curve = y2()
    guard = dict(Jakarta=caps[2024], BI=caps[2012], ECB=caps[1998], RBA=0)
    panels = {k: run(s, k, guard[k], hikes, active, curve) for k, s in quotes.items()}
    news['jakarta_record'] = news.date.isin(panels['Jakarta'].index)
    news['jisdor_record'] = news.date.isin(panels['BI'].index)
    save(news, 'reports')
    summaries = samples(panels, quotes, news)
    save(summaries, 'summary')
    nearest = register(panels)
    return quotes, panels, caps, diagnostics, ownership, curve, news, summaries, nearest


def drawing(quotes, panels):
    local = panels['Jakarta']
    events = local[local.hike.eq('Yes')]
    other = local[(local.hike == 'No') & (local.event.dt.year == END.year)]
    assert len(events) == 14 and events['+60'].notna().sum() == 5 and events['+60'].dropna().lt(0).all()
    assert events.loc[events['+60'].notna(), 'last_hike'].nunique() == 1
    fig, ax = chart('All five post-hike declines at +60 followed one decision',
                    'USDIDR at 16:00 Jakarta   ·   Strict new highs in 2026   ·   D close to the 5th, 20th and 60th subsequent BI fixing dates, %',
                    height=5.55)
    ax.set_position([.087, .185, .428, .59])
    s = quotes['Jakarta'].loc['2026':]
    t = s.dropna()
    ax.plot(t.index, t, lw=1.45, color=NAVY, zorder=2)
    for items, c, name in [(other, TEAL, 'No recent hike'), (events, BRICK, 'Hike in prior month')]:
        ax.scatter(items.event, items.D, marker='o', s=22, zorder=3, fc=c, ec='white', lw=.45,
                   label=f'{name} ({len(items)})')
    ax.set_ylim(16450, 18720)
    ax.set_xlim(pd.Timestamp('2025-12-29'), pd.Timestamp('2026-12-30'))
    ax.yaxis.set_major_formatter('{x:,.0f}')
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 3, 5, 7, 9, 11]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))
    ax.legend(loc='lower left', bbox_to_anchor=(-.066, 1.01), ncol=2,
              fontsize=8.4, handletextpad=.25, columnspacing=.6)
    ax.annotate('20 May hike', xy=(pd.Timestamp('2026-05-20'), t.at[pd.Timestamp('2026-05-20')]),
                xytext=(pd.Timestamp('2026-01-23'), 18235), fontsize=8.5, color=BRICK,
                arrowprops={'arrowstyle': '->', 'color': BRICK, 'lw': 1,
                            'connectionstyle': 'arc3,rad=-.24'})
    ax.annotate(f'{t.iat[-1]:,.0f} on 21 Dec', xy=(END, t.iat[-1]),
                xytext=(pd.Timestamp('2026-08-26'), 17180), fontsize=8.5, color=NAVY,
                arrowprops={'arrowstyle': '->', 'color': NAVY, 'lw': 1,
                            'connectionstyle': 'arc3,rad=.31'})
    m = fig.add_axes([.55, .171, .435, .63])
    m.set_xlim(0, 5)
    m.set_ylim(len(events) - .5, -1.32)
    m.set_axis_off()
    for x, txt in zip([.44, 1.5, 2.5, 3.5, 4.5], ['BI hike', 'Record D', '+5', '+20', '+60']):
        m.text(x, -.91, txt, color=NAVY, weight='bold', ha='center', va='center', fontsize=8.75)
    for i, (_, row) in enumerate(events.iterrows()):
        if i == 0 or row.last_hike != events.last_hike.iat[i-1]:
            m.text(.44, i, row.last_hike.strftime('%d %b'), ha='center', va='center',
                   color=BRICK, weight='bold', fontsize=8.5)
            m.plot([.02, 4.98], [i-.5] * 2, color='#c4d5da', lw=.75, zorder=2)
        m.text(1.5, i, row.event.strftime('%d %b'), ha='center', va='center', fontsize=8.4)
        for j, col in enumerate(FIELDS):
            n = row[col]
            colr, fill = (GREY, '#f2f5f6') if pd.isna(n) else (
                (TEAL, '#ddf0ed') if n > 0 else (BRICK, '#fae8e3') if n < 0 else (GREY, '#f2f5f6'))
            m.add_patch(Rectangle((j+2, i-.48), .98, .95, lw=0, fc=fill))
            m.text(j+2.5, i, fmt(n), ha='center', va='center', color=colr, fontsize=8.4)
    finish(fig, 12, 'Table shows only records after a hike in the prior calendar month. Dashes indicate missing or future closes. '
           'The five +60 windows also include two more hikes. IDR=X 15:00–16:00 WIB bar, JISDOR calendar, BIS and BI decisions.')


def move(d, field, count=False):
    y = d[field].dropna()
    if not len(y):
        return '— (0)'
    return f'{fmt(y.median())} ({int((y > 0).sum())}/{len(y)})' if count else f'{fmt(y.median())} ({len(y)})'


def row(title, d, count=True):
    return [title] + [move(d, field, count) for field in FIELDS]


def table_summary(summary, names, tags):
    rows = []
    for name in names:
        for tag in tags:
            a = summary[(summary.rule == name) & (summary.prior_hike == tag)]
            assert a.sessions.tolist() == list(H)
            cells = [f'{fmt(r.median_pct)} ({r.up}/{r.n})' if r.n else '— (0)' for r in a.itertuples()]
            rows.append([name, tag, int(a.signals.iloc[0]), *cells])
    return table(['Filter', 'Prior hike', 'Signals', '+5', '+20', '+60'], rows)


def audit(quotes, panels, caps, diag, ownership, curve, news, summaries, nearest):
    z = quotes['Jakarta']
    j = quotes['BI']
    d = panels['Jakarta']
    target = d.loc[HIGH]
    hike = d[d.hike == 'Yes']
    no = d[d.hike == 'No']
    active = news[news.rule == NAMED]
    broad = news[news.rule == COUNTRY]
    misses = d[d.missed_prior].event.dt.strftime('%d %b %Y').tolist()
    assert len(active) == 7 and active.jakarta_record.sum() == 3
    assert len(broad) == 2 and broad.jakarta_record.all()
    assert active.status.str.contains('quarantined').sum() == 2
    assert hike.loc[hike['+60'].notna(), 'next_hikes60'].eq(2).all()
    assert len(d) == 35 and d.m.gt(0).all()
    assert len(nearest) == 7
    alt = []
    for k, p in panels.items():
        hist = p[p.hike.ne('Unknown')]
        a = hist[hist.hike == 'Yes']
        b = hist[hist.hike == 'No']
        alt.append([LABELS[k], iso(hist.index.min()), len(hist), *[move(q, f, True) for f in FIELDS for q in (a, b)]])
    delayed = ['from2_5', 'from2_10', 'from2_20']
    later = [('Hike', hike), ('No hike', no), ('Hike and below D at D+2', hike[hike.move2 < 0])]
    dates = pd.DataFrame([dict(clock=LABELS[k], first=x.dropna().index[0], end=x.index[-1],
                               n=x.count(), high_date=x.idxmax(), high=x.max(), current=x.iloc[-1])
                          for k, x in quotes.items()])
    save(dates, 'marks')
    lines = [
        '# Indonesia · Price clocks, hikes and intervention',
        '[Scan](../stands_out.md) · [Prior states and nearest records](t12_states.md) · '
        '[Events](t12_events.csv) · [Counts and missing exits](t12_summary.csv) · '
        '[Topic receipts](t12_sources.csv) · [Shared receipts](market_sources.csv)',
        '## The record preceded Monday',
        'The 17 Dec high is common to all four clocks. The rows below use separate marks. The 16:00 Jakarta proxy '
        'is the closing quote of the 15:00–16:00 WIB IDR=X hour on a JISDOR publication day. '
        'These are indicative prices. The fix and spot can differ substantially. [Clock ledger](t12_marks.csv)',
        table(['USDIDR series', 'Start', 'Marks', '17 Dec 2026 high', '21 Dec 2026', 'From high, %'],
              [[s.clock, iso(s.first), f'{s.n:,}', f'{s.high:,.2f}', f'{s.current:,.2f}',
                fmt(100 * (s.current / s.high - 1))] for s in dates.itertuples()]),
        '- **Decision.** On 16 Dec BI raised 25 bp to 6.25%. The FXStreet calendar captured at 01:57 UTC '
        'had a 6.00% hold. The 17 Dec account of the Bisnis Indonesia Group poll had four of seven on hold, '
        'three on +25 bp. Same-day Sina summaries disagreed on whether it was expected. '
        'A Jin10 report at 15:22 SGT described spot, offshore NDF and domestic NDF plans. '
        'See FXStreet decision 69736a30, BIG section 5 and news IDs b5j67u, 2luf6h and 20261216152228965800 in the dated receipts.',
        f'- **Positioning.** A Reuters headline on 26 Nov described rising rupiah shorts '
        f'([archive](t12_sources.csv), w_archive, 26 Nov wire line 148). This reading is stale. '
        f'DJPPR shows non-resident SBN holdings down from Rp{ownership.loc["2026-12-11"].foreign:,.2f}tn on 11 Dec '
        f'to Rp{ownership.iloc[-1].foreign:,.2f}tn on 16 Dec, {ownership.iloc[-1].foreign_share:.2f}% of outstanding. '
        'Holdings do not reveal the FX hedge. No IDR row was found in the CFTC financial futures archives.',
        f'- **State before D.** On 16 Dec the local close was above both averages. Its last 5 and 21 observed changes were '
        f'{fmt(target.w)}% and {fmt(target.m)}%. RV was {target.rv:.2f}× its trailing median. The Indonesian '
        f'2y rose {target.id2_y5:.1f} bp over five local marks through {iso(target.id2_ydate)}. '
        f'US 2y fell {abs(target.y5):.0f} bp over five through {iso(target.ydate)}. '
        f'The seven closest post-hike records by local state had a median {fmt(nearest["+5"].median())}% to +5 '
        f'({int((nearest["+5"] > 0).sum())}/7 higher).',
        '## What remains after two sessions',
        'USDIDR % from the second BI fixing date after each record to the 5th, 10th and 20th after the same D, '
        'all at 16:00 WIB. Three, eight and eighteen sessions held. Median (number up / priced). '
        'Both endpoint bars are required. The 17 Dec observation has reached only D+2 on 21 Dec.',
        table(['State', 'D+2 → +5', 'D+2 → +10', 'D+2 → +20'],
              [[label] + [move(sample, f, True) for f in delayed] for label, sample in later]),
        f'The D+2 to D+10 range after hikes was {fmt(hike.from2_10.min())}% to {fmt(hike.from2_10.max())}% '
        f'(n={hike.from2_10.count()}). Just {int(hike[hike.move2 < 0].from2_10.count())} earlier cases were already '
        'below the high at D+2 and had the full return. Entry on the record close itself assumes immediate execution.',
        f'**Watch for a fresh break.** Only consider a one-month USDIDR 18,450/18,650 call spread if both the '
        f'local close and JISDOR exceed their 17 Dec records. Limit the debit to one third of the width for at '
        f'least 2× maximum net upside relative to premium. These are proposed terms without a live option quote. '
        f'Exit if JISDOR falls back below the 16 Dec fix of {j.at[target.pre]:,.0f}.',
        '## Definition and sensitivity',
        'A record D must strictly exceed all earlier observed marks on its own clock and the applicable historical '
        'threshold. Each return runs from D to the 5th, 20th or 60th subsequent session, at a constant clock. '
        'The Jakarta calendar counts BI publication dates even when an endpoint quote is missing. Others count '
        'their own observation dates. Positive returns mean a weaker rupiah. Count hikes from one calendar '
        'month before D through the day before D, using announcement dates. A 30-day rule gives the same local groups. '
        'Each pair below shows **hike / no-hike** columns, with median % (up / observed) in each cell.',
        table(['Series', 'First modern D', 'Days', '+5 hike', '+5 other', '+20 hike', '+20 other', '+60 hike', '+60 other'], alt),
        f'- **Historical threshold.** [Earlier peaks](t12_history.csv) include the 1998 crisis. On 17 Jun 1998 the RBA '
        f'AUDIDR/AUDUSD cross reached {caps[1998]:,.2f} compared with 15,250 on the BIS clock. '
        'The RBA daily history begins 13 Dec 1983. The earlier BIS monthly series since Jan 1967 gives context '
        'but cannot rule out intraday peaks. BI JISDOR starts in May 2013 and the ECB cross in 1999. '
        f'The maximum of prior series through their respective prior year-ends was {caps[2012]:,.2f} in both cases. '
        'BIS and ECB agreed within 0.000001 rupiah on '
        f'{diag["gap_n"]:,} common dates through 15 Dec 2026. They likely share data.',
        f'- **Jakarta cutoff.** The highest retrieved daily mark through 2024 was the 2 Apr 2020 JISDOR of '
        f'{caps[2024]:,.0f}. Only that threshold carries forward. The 2025–26 intraday file contains '
        f'{z.count()} usable 16:00 quotes for {len(z)} BI sessions, which leaves {z.isna().sum()} unknown. '
        'The pre-event state ends at the previous observed bar. The immediately preceding session was missing on the '
        'following signal dates, ' + ', '.join(misses) + '. The 16:00 and BI absolute differences had median '
        f'{diag["median_gap"]:.1f} bp and maximum {diag["max_gap"]:.1f} bp. '
        f'The separate Yahoo daily field fell outside its own high–low range on {diag["bad"]}/{diag["src_n"]} '
        '2026 rows through 21 Dec and was rejected. These gaps prevent certification of every onshore record.',
        'As a stricter historical screen use records above 17,000, the record level in the 1 Apr 2026 Reuters metadata '
        '(ID 57a98db10, flagged by archive). Alternatively, insert prior JISDORs only when checking for missed historical '
        'highs. Returns always use the original two 16:00 bars. Each sensitivity starts from the 35 local record candidates. '
        'The spaced sample takes the first record within each hike group and waits until strictly after its planned exit '
        'before the next, even when an exit quote is absent. Groups can still overlap each other.',
        table_summary(summaries, ['Above 17,000', 'Check missing bars with JISDOR', 'Prior BI day observed',
                                 'BI record on same day', 'Spaced within hike group'], ['Yes', 'No']),
        'Local records after the 20 May hike shared the 9 Jun and 18 Jun hikes before +60. '
        'Five of the six dates had exact +60 exits. Only one spaced date did. '
        'USDIDR rose over the 21 observed marks before every local record (35). Two records lack 200 previous '
        'marks and eight lack a full RV history. The two pre-event controls below use '
        'market changes through the last available pre-D close. Medians (up / observed).',
        table_summary(summaries, ['Pre 5 rose', 'Pre 5 fell', 'Pre 5 flat',
                                 'Local 2y up in 5', 'Local 2y flat or down in 5'], ['All']),
        f'The standard 2y control is US Treasury, lagged for Jakarta. The local comparison and post-hike +5 '
        'neighbours use Indonesia PHEI sovereign 2y through the pre-D date, with a five-day maximum lag. '
        'The PHEI archive starts on 23 Oct 2023. The missing 2 Dec 2026 rate is the prior-day cell in the '
        f'3 Dec document. The 21 Dec 2026 level was {curve.iat[-1]:.4f}%.',
        '## Intervention coverage',
        f'[Coded reports](t12_reports.csv) count dates in 1 Jan 2025–21 Dec 2026 explicitly describing BI in '
        f'the FX market. There are {len(active)} distinct dates, {len(active[active.date.dt.year.eq(2026)])} in 2026, '
        f'and {active.jakarta_record.sum()} on Jakarta record days. Two archive entries have quarantine flags. '
        'Excluding them leaves five, still three on record days. Adding two looser country-level reports in May 2026 '
        'would give nine dates and five coincidences. Recommendations, bond-market-only activity and retrospective '
        'comments with no action date are excluded. Press dates do not establish execution times or amounts.',
        table(['Press date', 'Source', 'Evidence', 'Local record', 'BI fix record'],
              [[iso(v.date), v.source.title() if v.source.islower() else v.source, v.reading, 'Yes' if v.jakarta_record else '—', 'Yes' if v.jisdor_record else '—']
               for v in active.itertuples()]),
        'Caveats include duplicated stories, missing coverage and two reports of ongoing operations on 15–16 Oct. '
        'An unreported day is unknown. The v7 archive has rupiah-related Reuters and Bloomberg title metadata '
        'through 19 Aug 2026. The Sina monthly files cover Jan–Aug 2026 unevenly. Wallstreetcn and Sina records '
        'span 23 Sep–21 Dec. The watch and news-aggregator archives add reports from 5 and 22 Nov. '
        'No continuous coverage for 20 Aug–22 Sep. Report counts after D include all published calendar dates '
        'through the named exit inclusive. The 26 Nov report appears twice in the following five sessions of '
        'recent-hike records, for both 20 and 25 Nov. Neither reports nor future hikes enter the pre-D distance.',
        '## Earlier regimes',
        'The [decision ledger](t12_hikes.csv) uses the IDN decision archive from July 2005, checked against BIS, '
        'then Capital history for November and December 2026. Before 2015, a combined 2005 move and a repeat '
        '2014 move in the BIS chronology do not affect any classified record. The definition change in 2016 is '
        'not a hike. The RBA daily cross provides an earlier reference-only comparison from the second available '
        'quote in December 1983. '
        'Earlier currency regimes and AUD-leg rounding create many small repeated records. No hike classification '
        'is assigned before the modern rate series. Returns are USDIDR % from record D through the listed subsequent '
        'RBA observation, median (up / observed).',
        table(['RBA cross', '+5', '+20', '+60'],
              [row('Before BI Rate', panels['RBA'][panels['RBA'].hike == 'Unknown'])]),
    ]
    (CODE / 't12_evidence.md').write_text('\n\n'.join(lines) + '\n')


def report(quotes, panels, news):
    d = panels['Jakarta']
    after = d[d.hike == 'Yes']
    other = d[d.hike == 'No']
    z = quotes['Jakarta']
    j = quotes['BI']
    active = news[news.rule.eq(NAMED)]
    n = int(after['+20'].count())
    assert n == 6 and other['+20'].count() == 20
    summary = table(['Before the record', '+5', '+20', '+60'],
                    [row('BI hiked in prior month', after), row('No hike', other),
                     row('ID 2y up over 5 marks', d[d.id2_y5.gt(0)]),
                     row('ID 2y flat or down', d[d.id2_y5.le(0)])])
    body = (
        '**Skip the breakout trade.** BI raised 25 bp on 16 Dec. Four of seven polled expected a hold. The Jakarta '
        f'close proxy eased from {z.at[HIGH]:,.0f} on 17 Dec to {z.at[END]:,.0f} on 21 Dec, two sessions later. '
        f'From D+2 to D+10 after post-hike records, median USDIDR was {fmt(after.from2_10.median())}% '
        f'(n={after.from2_10.count()}).\n\n'
        'Jan 2025–21 Dec 2026. D is the 15:00–16:00 WIB bar close setting a record above the earlier reference peak of 16,741. '
        'Exit at the same hour on the 5th, 20th and 60th subsequent BI fixing dates. Median % (up / priced). Hikes '
        'from one calendar month before D through D−1. Groups overlap. Missing 39/471 bars and one 2y move.\n\n' + summary + '\n\n'
        'All five post-hike declines at +60 followed the same 20 May hike and included two further hikes. '
        f'Incomplete news coverage gives a floor of {len(active)} reported BI intervention dates, {active.jakarta_record.sum()} on records. Five remain excluding flagged metadata. '
        f'Consider a USD call spread only above both {z.at[HIGH]:,.0f} locally and {j.at[HIGH]:,.0f} on JISDOR. '
        '[Historical thresholds, other clocks and reports](code/t12_evidence.md)'
    )
    headline = ('From USDIDR record closes to the 20th subsequent BI fixing day at 16:00 Jakarta, median '
                f'{fmt(after["+20"].median())}% with a prior-month hike (3/6 up) vs '
                f'{fmt(other["+20"].median())}% without (17/20 up).')
    caveat = ('Indicative Jakarta hourly closes, Jan 2025–21 Dec 2026. Missing 39/471 bars. '
              'All five post-hike +60 declines shared one May 2026 decision and two further hikes.')
    wanted = ['A continuous executable Jakarta or WM close through the 1998 crisis, a complete dated BI '
              'intervention tape and unflagged news records. Direct BI and PHEI sites are outside the '
              'allowlist. Stooq USDIDR requested browser verification.']
    publish(12, 'USDIDR records and BI intervention', body, headline, n, caveat, ['USDIDR'], wanted)


def main():
    values = build()
    quotes, panels, caps, diag, ownership, curve, news, summaries, nearest = values
    drawing(quotes, panels)
    audit(*values)
    report(quotes, panels, news)
    print('USDIDR ·', len(panels['Jakarta']), 'Jakarta highs and', news.rule.eq(NAMED).sum(),
          'distinct named BI reports')


if __name__ == '__main__':
    main()
