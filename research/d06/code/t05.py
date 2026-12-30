"""T05. Weekend strike headlines and nearby Brent, 2019 through 18 December 2026.

Run from research/d06 after the shared prices. Preclassify from news, then join
prices. Preserve every Friday–Monday observation even when +5 is unavailable.
"""
import json

import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, chart, finish, fmt, price,
                    publish, record, states, table)
from sources import CACHE, NY, verify
from t05_news import screen, sources

DAY = pd.Timedelta(days=1)
TITLE = 'Brent after weekend Red Sea and Gulf strikes'
WINDOW = ('Nearby Brent daily closes, %. FriMon is calendar Friday to the following Monday. '
          'Mon5 is Monday to its fifth subsequent observed close. Prior 5 and 21 sessions end '
          'on Friday. US 2y and DXY cut off on the prior US date. No leveraged-funds TFF series '
          'for this commodity. [Headline and fade audit](t05_audit.md).')


def yahoo_bars(path, symbol):
    (data,) = json.loads(path.read_bytes())['chart']['result']
    meta = data['meta']
    assert meta['symbol'] == symbol and meta['exchangeTimezoneName'] == NY
    idx = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert(NY)
    raw = pd.DataFrame(data['indicators']['quote'][0], index=idx.tz_localize(None).normalize())
    assert raw.index.is_unique and raw.index.is_monotonic_increasing
    return raw.loc[:END].round(2), meta


def contracts(files, daily, generic):
    # Generic provider metadata may later refresh. The contemporary field
    # is pinned separately from the dated OHLC history via market_sources.csv.
    stamp = pd.Timestamp('2026-12-18 16:59:30', tz=NY)
    marks = {}
    for symbol in ('BZG27.NYM', 'BZH27.NYM'):
        bars, meta = yahoo_bars(files[symbol + '.json'], symbol)
        dates = pd.bdate_range('2026-12-03', END)
        x = bars.loc[dates, 'close']
        assert x.notna().all()
        if symbol == 'BZG27.NYM':
            assert x.equals(daily.loc[dates, 'close'])
        if meta['regularMarketTime'] == int(stamp.timestamp()):
            assert meta['regularMarketPrice'] == x.iloc[-1]
        marks[symbol] = x
    x, y = marks.values()
    if generic['regularMarketTime'] == int(stamp.timestamp()):
        assert generic['regularMarketPrice'] == y.iloc[-1]
    assert (x.iloc[-6], x.iloc[-1], y.iloc[-6], y.iloc[-1]) == (84.77, 90.02, 83.04, 87.80)
    return x, y


def bars(files, p):
    bz, meta = yahoo_bars(CACHE / 'Brent.json', 'BZ=F')
    front, nxt = contracts(files, bz, meta)
    # Recover OHLC on precisely the supplementary nearby dates used in D05.
    panels = []
    for name, pattern in [('Brent05', '%m/%d/%Y'), ('Brent16', '%d/%m/%Y')]:
        data = pd.read_csv(CACHE / (name + '.csv'), parse_dates=[0], date_format=pattern, index_col=0)
        data = data.rename(columns={'Price': 'close', 'High': 'high', 'Low': 'low', 'Open': 'open'})
        data['volume'] = data['Vol.'].str.extract(r'([0-9.]+)', expand=False).astype(float)
        panels.append(data[['close', 'high', 'low', 'open', 'volume']])
    supplement = panels[0].combine_first(panels[1])
    raw = bz.reindex(p.loc['2018-12':].index)
    extra = raw.close.isna()
    raw.loc[extra] = supplement.reindex(index=raw.index[extra], columns=raw.columns).to_numpy()
    assert raw.close.equals(p.reindex(raw.index).round(2))
    raw['extra'] = extra
    raw['usable'] = ((raw.high > raw.low) & raw.close.between(raw.low, raw.high)
                     & raw.open.between(raw.low, raw.high) & raw.volume.gt(0))
    return raw, front, nxt


def ret(end, start):
    return 100 * (end / start - 1)


def passage(first, monday, close_path):
    """A zero Monday gap has no direction. Missing future marks stay censored."""
    sign = np.sign(monday - first)
    hits = sign * (close_path - first) <= 0
    if not sign or close_path.isna().any():
        return pd.NaT, np.nan
    first_day = hits.idxmax() if hits.any() else pd.NaT
    return first_day, int(hits.any()) if len(close_path) == 5 else np.nan


def weekend(fri, p, state, raw, alt):
    mon = fri + 3 * DAY
    date = p.index
    i = date.get_loc(mon)
    assert date[i - 1] == fri
    path = date[i + 1:i + 6]
    all_dates = date[i - 6:i + 6]
    assert all_dates[0] == state.w_start
    x, y = p[fri], p[mon]
    closed = len(path) == 5
    end = path[-1] if closed else pd.NaT
    fade, flag = passage(x, y, p[path])
    ranges = raw.loc[path]
    touch_path = ranges.low if y > x else ranges.high
    touch, touch_flag = passage(x, y, touch_path.where(ranges.usable))
    if flag == 1 and pd.notna(touch_flag):
        assert touch_flag == 1 and touch <= fade
    row = dict(**state.to_dict(), monday=mon, end5=end, sessions=len(path),
               FriMon=ret(y, x), Mon5=ret(p[end], y) if closed else np.nan,
               prior_calendar_pct=ret(x, p.get(fri - 7 * DAY, np.nan)),
               fade_day=fade, faded5=flag, touch_day=touch, touched5=touch_flag,
               first_retest_n=(path.get_loc(fade) + 1) if pd.notna(fade) else np.nan,
               ends_across5=int((p[end] - x) * (y - x) <= 0) if closed and y != x else np.nan,
               supplemental_dates=' '.join(d.strftime('%Y-%m-%d') for d in all_dates if raw.at[d, 'extra']),
               month_change=all_dates[0].month != all_dates[-1].month,
               month_change_post=fri.month != all_dates[-1].month)
    # A sensitivity drops whole windows that approach calendar month-end.
    # This flags possible roll exposure, not actual contract switch dates.
    row['interior'] = (not row['month_change'] and
                       all_dates[-1] < all_dates[-1] + pd.offsets.BMonthEnd(0) - 2 * pd.offsets.BDay())
    for j, day in enumerate(path, 1):
        row[f'date{j}'] = day
        row[f'vs_friday{j}'] = ret(p[day], x)
    if closed:
        assert np.isclose((1 + row['FriMon'] / 100) * (1 + row['Mon5'] / 100),
                          1 + row['vs_friday5'] / 100)
    # Hold D06 dates fixed for the alternative nearby history.
    if closed and all_dates.isin(alt.index).all():
        row['alt_w'] = ret(alt[fri], alt[all_dates[0]])
        row['alt_FriMon'] = ret(alt[mon], alt[fri])
        row['alt_Mon5'] = ret(alt[end], alt[mon])
        _, row['alt_faded5'] = passage(alt[fri], alt[mon], alt[path])
    return row


def evaluate(review, files):
    prices = price('Brent')
    s = states('Brent', px=prices)
    raw, front, nxt = bars(files, prices)
    p = prices.round(2)
    alt = price('BrentAlt').round(2)
    assert p.index[-1] == END and np.isclose(s.w.iloc[-1], ret(front.iloc[-1], front.iloc[-6]))
    eligible = []
    missing = []
    for fri in pd.date_range('2019-01-04', END - 3 * DAY, freq='W-FRI'):
        if fri not in p.index or fri + 3 * DAY not in p.index:
            if fri in review.index:
                missing.append([fri, 'Friday' if fri not in p.index else 'Monday'])
            continue
        row = weekend(fri, p, s.loc[fri], raw, alt)
        if fri in review.index:
            row.update(review.loc[fri].to_dict())
        else:
            row.update(scope='unflagged')
        eligible.append(row)
    full = pd.DataFrame(eligible)
    core = full[full.scope.eq('direct')].copy()
    core['prior_strike_7d'] = (core.pre - 7 * DAY).isin(review.index[review.scope.eq('direct')])
    core['next_strike_in_path'] = core.end5.ge(core.pre + 10 * DAY) & (
        core.pre + 7 * DAY).isin(review.index[review.scope.eq('direct')])
    assert core.pre.is_unique and core.event.notna().all()
    assert (core.event >= core.pre).all() and (core.event < core.monday).all()
    assert (core.loc[core.sessions.lt(5), 'monday'] > END - 7 * DAY).all()
    assert core.loc[core.end5.notna(), 'end5'].le(END).all()
    skipped = [(day, missing_end) for day, missing_end in missing if review.at[day, 'scope'] == 'direct']
    assert len(core) + len(skipped) == review.scope.eq('direct').sum()
    return full, core, skipped, s.iloc[-1], front, nxt


def ratio(x):
    return f'{int(x.sum())}/{x.count()}' if x.count() else '—'


def med(x):
    return f'{fmt(x.median())}% ({x.count()})' if x.count() else '—'


def day(t):
    return str(t.date()) if pd.notna(t) else '—'


def group_row(label, rows):
    return [label, med(rows.FriMon), ratio(rows.FriMon > 0), med(rows.Mon5),
            ratio(rows.faded5), ratio(rows.loc[rows.FriMon > 0, 'faded5']),
            ratio(rows.ends_across5), ratio(rows.touched5)]


HEAD = ['Prior 5 sessions to Friday', 'Fri → Mon (n)', 'Mon up', 'Mon → +5 (n)',
        'Fade', 'Up gaps faded', 'Across at +5', 'Touch']


def windows(q, cutoff):
    return [
        ('All', q), ('Fell', q[q.w < 0]), ('Rose', q[q.w > 0]),
        ('↳ Rose less than ' + fmt(cutoff) + '%', q[(q.w > 0) & (q.w < cutoff)]),
        ('↳ Rose ≥ ' + fmt(cutoff) + '%', q[q.w >= cutoff])
    ]


def audit(review, full, core, skipped, target, front, nxt):
    cap = target.w
    strong = core[core.w >= cap]
    with_clocks = core[core.timing.eq('clock')]
    rest = full[full.scope.ne('direct')]
    broad = full[full.scope.isin(['direct', 'other', 'unclear'])]
    extra = full[full.scope.isin(['other', 'unclear'])]
    complete = core[core.sessions.eq(5)]
    common = core[core.alt_w.notna()]
    compare = common.copy()
    for col in ['w', 'FriMon', 'Mon5', 'faded5']:
        compare[col] = common['alt_' + col]
    compare[['ends_across5', 'touched5']] = np.nan
    sections = [
        '# 05 · Brent after Red Sea and Gulf strike headlines',
        '[Scan](../stands_out.md) · [Complete pre-event splits and nearest seven](t05_states.md) · '
        '[Event paths](t05_events.csv) · [Headline decisions](t05_review.csv) · '
        '[Dates, clocks and source keys](t05_evidence.csv)',
        '## Mark the same contract on Monday 21 December',
        f'The 18 December 2026 reference is the BZ=F **daily close**. '
        f'All {len(front)} daily closes from 3 to 18 December match February 2027. '
        f'The generic **quote** at 16:59:30 New York that Friday was {nxt.iloc[-1]:.2f}, '
        'matching March at that timestamp. That coincidence does not establish the vendor’s roll rule.',
        table(['Yahoo contract', '11 Dec close, $/bbl', '18 Dec close, $/bbl',
               '11 → 18 Dec', '21 Dec like-for-like comparison'],
              [[label, f'{x.iloc[-6]:.2f}', f'{x.iloc[-1]:.2f}', fmt(ret(x.iloc[-1], x.iloc[-6])) + '%',
                f'{month} close ÷ {x.iloc[-1]:.2f} − 1'] for label, month, x in [
                  ('BZG27.NYM · Feb 2027', 'Feb', front), ('BZH27.NYM · Mar 2027', 'Mar', nxt)]]),
        f'If both contracts were unchanged from Friday, a switch from Friday February to Monday '
        f'March would print **{fmt(ret(nxt.iloc[-1], front.iloc[-1]))}%** '
        f'({fmt(nxt.iloc[-1] - front.iloc[-1])} $/bbl). This hypothetical splice says nothing about the timing '
        'of an actual switch. The scan stops at the Friday 18 December close.',
        '## How to read the counts',
        'The weekend move runs from the actual Friday close through the following calendar Monday close, '
        'including Monday trading. +5 is the fifth subsequent observed session, '
        'normally the next Monday. Returns are simple percentages. The pre-state ends Friday. The prior week '
        'uses five observations, with a literal Friday-to-Friday check below. Medians show n in parentheses.',
        'A **fade** is the first +1 through +5 close on or across Friday, down after a positive Monday gap '
        'and up after a negative one. **Across at +5** checks the endpoint alone. **Touch** uses a low at or '
        'below Friday after an up gap, or a high at or above Friday after a down gap. The touch check requires '
        'five positive-volume daily bars with a nonzero range containing both open and close. Monday highs and '
        'lows never count. Ratios require a nonzero Monday move and a complete path. A partial path may already '
        'show an observed crossing in the ledger.',
        table(HEAD, [group_row(label, q) for label, q in windows(core, cap)]),
        f'The threshold is the unrounded 11–18 December 2026 change ({fmt(cap, 4)}%). '
        f'Among {len(strong)} such weekends, {ratio(strong.FriMon > 0)} ended higher on Monday. '
        f'Of those **up gaps**, {ratio(strong.loc[strong.FriMon > 0, "touched5"])} touched Friday '
        f'intraday, {ratio(strong.loc[strong.FriMon > 0, "faded5"])} closed back through it at least once, '
        f'and {ratio(strong.loc[strong.FriMon > 0, "ends_across5"])} still ended across it on +5. '
        f'The Mon → +5 median for those up gaps alone was {med(strong.loc[strong.FriMon > 0, "Mon5"])}.',
        '## How timing, repeat headlines and rolls change the comparison',
        'The remaining weekends are a context sample, potentially containing uncaptured news. '
        'A screen for the first weekend of a run drops observations with another direct headline the '
        'previous weekend. The no-repeat check drops cases with another direct weekend before the +5 close. '
        'The latter is retrospective, unavailable at entry. The 2026 rows concentrate in one conflict. '
        'There is no adjustment for simultaneous news, OPEC decisions or macro shocks.',
    ]
    scenarios = [
        ('Direct', core),
        ('Through 2025 · day-only sources', core[core.pre.dt.year < 2026]),
        ('Timestamped · 2026', with_clocks),
        ('Timestamp or Saturday date', core[core.timing.eq('clock') | core.event.dt.weekday.eq(5)]),
        ('Maritime alert in log · 2026', core[core.evidence.str.contains(r'\bU[0-9]')]),
        ('Omit date-only quarantined wires', core[core.timing.ne('day-Q')]),
        ('Energy/ports involved', core[core.target.isin(['energy', 'both'])]),
        ('Maritime only', core[core.target.eq('ship')]),
        ('First of a run', core[~core.prior_strike_7d]),
        ('No further direct weekend through +5', complete[~complete.next_strike_in_path]),
        ('Friday through +5 in one month', complete[~complete.month_change_post]),
        ('Prior week through +5 in one month', complete[~complete.month_change]),
        ('Same plus omit last three weekdays', complete[complete.interior]),
        ('No supplementary daily marks', core[core.supplemental_dates.eq('')]),
        ('Add other and unclear examples', broad),
        ('Remaining weekends', rest)
    ]
    sections.extend([
        table(['Scope · all prior moves', *HEAD[1:]],
              [group_row(label, z) for label, z in scenarios]),
        table([f'Scope · prior ≥ {fmt(cap)}%', *HEAD[1:]],
              [group_row(label, z[z.w >= cap]) for label, z in scenarios] +
              [group_row('Prior Friday to Friday ≥ same', core[core.prior_calendar_pct >= cap]),
               group_row(f'Prior ≥ March’s {fmt(ret(nxt.iloc[-1], nxt.iloc[-6]))}%',
                         core[core.w >= ret(nxt.iloc[-1], nxt.iloc[-6])])]),
        'Calendar filters are proxies. A nearby contract can switch inside a month. The first filter '
        'keeps Friday through the fifth close after Monday in a single month. The second also includes the '
        'five-session lead-in. The third ends before the last three weekdays in that month. '
        'The March row applies its 11–18 December weekly threshold to historical nearby moves.',
        'A second nearby history (D05 BrentAlt) covers matched windows through 10 July 2026. '
        'It shares holiday observations with the D06 chain. Both series must have all 12 dates '
        'from the five-session lead-in to the fifth close after Monday. '
        f'Fri → Mon signs differed in {ratio(np.sign(common.FriMon) != np.sign(compare.FriMon))}, '
        f'Mon → +5 signs in {ratio(np.sign(common.Mon5) != np.sign(compare.Mon5))} and '
        f'close-fade flags in {ratio(common.faded5 != compare.faded5)}. '
        'Neither history holds one verified delivery month throughout every window.',
        table(HEAD[:6], [group_row(label, z)[:6] for label, z in [
            ('Matched D06', common), ('Matched alternative', compare),
            ('D06 prior ≥ threshold', common[common.w >= cap]),
            ('Alternative prior ≥ threshold', compare[compare.w >= cap])]]),
        '## Weekend ledger',
        'All dates are 2019–2026. The headline day is the earliest item cited here, using the '
        'publisher date or the New York date when a clock exists. “Clock” means one or more items can be '
        'placed inside the window. “Day” means only a weekend publication date is available. '
        '“Day-Q” means all cited headlines come from metadata marked quarantined by the archive. '
        'The incident calendar alone cannot qualify a row. A star marks a calendar-month change '
        'from Friday through the last observed post-close. The first fade column reports the crossing '
        'date even if later reversed. A dash in the touch column means insufficient bars.',
    ])
    def ledger(x):
        rows = []
        for a in x.itertuples():
            fade = day(a.fade_day) if pd.notna(a.fade_day) else ('No' if pd.notna(a.faded5) else '—')
            touch = day(a.touch_day) if pd.notna(a.touch_day) else ('No' if pd.notna(a.touched5) else '—')
            lead = day(a.pre) + ('✱' if a.month_change_post else '')
            rows.append([lead, f'{day(a.event)} · {a.timing}', a.context, fmt(a.w),
                         day(a.monday), fmt(a.FriMon), day(a.end5), fmt(a.Mon5), fade, touch])
        return table(['Friday', 'Headline', 'Reported event', 'Prior 5 %', 'Monday',
                      'Fri→Mon %', '+5', 'Mon→+5 %', 'First close fade', 'First touch'], rows)
    sections.extend([
        ledger(core),
        'The 11 December 2026 bulletin at 19:22 NY concerned a 10:35 NY incident. A separate 12 December '
        'Jeddah port claim also qualifies that weekend. Only four closes follow Monday 14 December by '
        'the cutoff. The first crossing is shown, while the +5 return and five-session ratios exclude it.',
        f'**{len(skipped)} omitted direct weekends** lacked the named endpoint in the available chain. '
        'A Thursday or Tuesday never substitutes for a missing Friday or Monday.',
        table(['Scheduled Friday', 'Missing mark', 'Reason for inclusion in news review'],
              [[day(d), why, review.at[d, 'context']]
               for d, why in skipped]),
        '### Other and unclear examples',
        'These illustrate how a wider interpretation changes the results. Examples include non-energy '
        'military targets, ship seizures without explicit strikes, uncertain coasts and possible Friday '
        'repeats. They do not form an exhaustive regional chronology. They are outside the direct sample.',
        ledger(extra),
        '## Selection and provenance',
        f'From January 2019 through 18 December 2026 the screen found {len(core)+len(skipped)} '
        f'direct weekend groups, of which {len(core)} had both closes. '
        f'{len(with_clocks)} have clocks and {len(core) - len(with_clocks)} use publisher dates. '
        '“Direct” covers physical strikes, armed attacks, mine reports, attempted attacks and interceptions '
        'in the Red Sea, Bab el-Mandeb, Gulf of Aden, Hormuz, Gulf of Oman and Persian Gulf, plus strikes '
        'on ports there and on Gulf producers’ oil or gas infrastructure. This includes Saudi processing '
        'sites inland. Unconfirmed claims are news events. Threats alone, clearly identified piracy, '
        'routine boardings, accidents, stale reports and Friday recaps are excluded.',
        'Search both geography and action terms in [the screen](t05_news.py). Review includes adjacent '
        'Friday headlines for duplicates, plus incident-date checks. A weekend with several items counts '
        'once. For timed sources the screen uses Friday 17:00 inclusive to Sunday 18:00 exclusive in New York. '
        'This deliberately misses late Friday news between the settlement proxy and 17:00. The separate '
        'date-only screen uses Saturday and Sunday as published, dropping material already seen Friday. '
        'Archive dates can lag and Sunday items may postdate the reopen. These are located reports, '
        'not proof of first dissemination or independent confirmation. The sample changes with coverage.',
        'The [manual review](t05_review.csv) lists source keys and selected exclusions. '
        'Crosscheck items give context and never start the clock. '
        '[Evidence](t05_evidence.csv) maps each key to its observed day and time where available. '
        'Public inputs use [T02 receipts](t02_sources.csv) and [T05 receipts](t05_sources.csv).',
        table(['Key', 'How to recover the cited record'], [
            ('W', 'v7 archive in wires.zip · first ten article_id characters. Provider and exact metadata class in evidence.'),
            ('B', 'BBCNewsRSSFeeds sample · numeric ID. Use publication date only because the clock lacks a zone.'),
            ('C', 'Chokepoint study headlines_clean.csv · one-based CSV record with header as 1. Date is a study label.'),
            ('U', 'Hormuz incident log · 2026 UKMTO number and reported_utc. This public compilation includes updates.'),
            ('F', 'FinancialJuice archive · guid and ts, converted from UTC.'),
            ('T', 'Public presidential account archive · post id and created_at.'),
            ('Q', 'War Quants chart · event_date as YYYYMMDD. Corroboration only.'),
            ('E', 'EIA Today in Energy article 41413 · Saudi incident date only.')]),
        'Prices use [D06 market receipts](market_sources.csv) for BZ=F unadjusted daily closes plus '
        'D05 observed nearby marks on missing dates. Retest comparisons use cents, and the C12 pre-state '
        'uses the shared stored series. The ledger flags supplementary dates from the lead-in through +5. '
        'An observed close can differ from a final exchange settlement. Holiday coverage differs by venue. '
        'The generic quote and daily fields are recorded separately in the contract check. '
        'Replay with `python code/t05.py` after building the shared prices.'
    ])
    (CODE / 't05_audit.md').write_text('\n\n'.join(sections) + '\n')


def draw(big, cap):
    n = len(big)
    undid = big.faded5.sum()
    ended = big.ends_across5.sum()
    fig, base = chart(
        f'Brent reversed {undid:.0f} of {n} Monday gaps. Only {ended:.0f} reversal lasted to +5.',
        f'Red Sea or Gulf strikes after a five-session rise ≥ {fmt(cap)}% to Friday. '
        'A fade requires a close back through Friday’s mark.',
        height=4.55)
    base.remove()
    # Table and bar fields share exactly one row per weekend. The two bars
    # use identical axes. Color shows return sign, not the fade outcome.
    bounds = [.035, .175, .275, .552, .829, .96]
    plot = [fig.add_axes([bounds[j], .185, bounds[j+1]-bounds[j]-.009, .545]) for j in range(5)]
    headings = ['Prior Friday', 'Prior 5', 'Friday → Monday', 'Monday → +5', 'First fade']
    y = np.arange(n)
    for i, (ax, title) in enumerate(zip(plot, headings)):
        ax.set_ylim(n - .5, -.5)
        ax.set_yticks([])
        ax.set_frame_on(False)
        ax.set_xticks([])
        ax.set_title(title, fontsize=9.3, loc='center', pad=9)
        for j in y:
            if j % 2 == 0:
                ax.axhspan(j - .5, j + .5, color='#f1f5f6', zorder=0)
        if i in (0, 1, 4):
            ax.set_xlim(0, 1)
    for idx, feat in [(2, 'FriMon'), (3, 'Mon5')]:
        ax = plot[idx]
        ax.set_xlim(-15.65, 12.65)
        ax.axvline(0, lw=.75, color=GREY)
        for j, value in enumerate(big[feat]):
            ax.barh(j, value, height=.43, color=TEAL if value > 0 else BRICK)
            ax.text(value + (.4 if value > 0 else -.4), j, fmt(value) + '%',
                    va='center', ha='left' if value > 0 else 'right', fontsize=8.5)
    for j, x in enumerate(big.itertuples()):
        plot[0].text(.5, j, day(x.pre) + (' *' if x.month_change_post else ''),
                     ha='center', va='center', fontsize=8.75)
        plot[1].text(.5, j, fmt(x.w) + '%', ha='center', va='center', fontsize=8.75)
        label = 'No' if pd.isna(x.first_retest_n) else f'+{int(x.first_retest_n)}'
        if x.ends_across5 == 1:
            label += ' · held'
        plot[4].text(.5, j, label, ha='center', va='center', fontsize=8.75,
                     weight='bold' if label != 'No' else 'normal',
                     color=GREY if label == 'No' else NAVY)
    finish(fig, '05', 'Sources · D06 nearby Brent and dated news register, 2019–18 Dec 2026. '
           '* Friday to +5 crosses months. +1…+5 count closes after Monday. Held means still across the Friday close at +5.')


def main():
    verify()
    files = sources()
    review = screen(files)
    full, core, skipped, target, front, nxt = evaluate(review, files)
    cap = target.w
    big = core[core.w >= cap]
    higher = big[big.FriMon > 0]
    stable = big[~big.month_change_post & big.sessions.eq(5)]
    timed = big[big.timing.eq('clock')]
    audit(review, full, core, skipped, target, front, nxt)
    record('05', 'Brent', core, target, ['FriMon', 'Mon5'], WINDOW)
    draw(big, cap)
    gap = ret(nxt.iloc[-1], front.iloc[-1])
    intro = (f'**Brent closed higher on {ratio(big.FriMon > 0)} Mondays** after five-session gains at least '
             f'as large as 11–18 Dec 2026 ({fmt(cap)}%). Over the next five sessions, '
             f'{ratio(higher.touched5)} up gaps retested Friday intraday, {ratio(higher.faded5)} '
             f'closed back through it and {ratio(higher.ends_across5)} stayed reversed at +5.')
    tab = table(['Prior 5 to Fri', 'Fri → Mon (n)', 'Mon up', 'Mon → +5 (n)', 'Full fade', 'Across at +5'],
                [group_row(label, part)[:5] + [ratio(part.ends_across5)]
                 for label, part in windows(core, cap)])
    assert timed.prior_strike_7d.all()
    scope = ('Median close returns after reported maritime or energy attacks and interceptions, '
             '2019–18 Dec 2026. A full fade reaches or crosses Friday on any +1…+5 close after Monday. '
             f'Of the {len(big)} largest prior gains, {len(timed)} had timestamped reports, all on repeat '
             f'strike weekends in 2026 ({fmt(timed.FriMon.median())}% Fri → Mon median). '
             f'Keeping Friday through +5 in one month flips the {len(big)}-case Fri → Mon median '
             f'from {fmt(big.FriMon.median())}% to {med(stable.FriMon)}.')
    mark = (f'**21 Dec** · Compare Monday’s Feb 2027 close with Friday’s {front.iloc[-1]:.2f} '
            f'(BZ=F daily close), or Mar 2027 with {nxt.iloc[-1]:.2f} (also the 16:59:30 NY generic quote). '
            f'If both were unchanged, switching from Feb to Mar would show {fmt(gap)}%. '
            'The cutoff excludes 19–20 Dec news. '
            '[Dated fades, contract checks and exclusions](code/t05_audit.md)')
    headline = (f'After Brent rose at least {fmt(cap, signed=False)}% in five sessions to Friday, {ratio(big.FriMon > 0)} '
                'strike weekends ended higher Monday. '
                f'{ratio(big.faded5)} gaps faded on a +1…+5 close. Only '
                f'{ratio(big.ends_across5)} stayed reversed at +5.')
    caveat = (f'{len(timed)}/{len(big)} in 2026. Keeping Friday through +5 in one month flips the '
              f'Fri→Mon median from {fmt(big.FriMon.median())}% to {med(stable.FriMon)}. '
              'Older headlines lack clocks.')
    publish('05', title=TITLE, body='\n\n'.join([intro, tab, scope, mark]), headline=headline,
            n=len(big), caveat=caveat, assets=['Brent'], wanted=[
                'T05 · Direct maritime and military bulletin archives plus timestamped wire histories '
                'for 2019–26 are outside the allowlist. Older date-only reports can be late or incomplete.',
                'T05 · Exchange delivery-month tapes and roll records for full fixed-contract checks. '
                'Yahoo BZK26.NYM returned HTTP 404. FRED’s optional DCOILBRENTEU spot check returned HTTP 503.'
            ])


if __name__ == '__main__':
    main()
