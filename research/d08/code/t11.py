"""D08 topic 11. Run python code/t11.py after the shared market build."""
import numpy as np
import pandas as pd

from common import (BRICK, GREY, INK, NAVY, TEAL, chart, finish, fmt, price, publish,
                    record, states, table)
from sources import CODE, END
from t11_inputs import DAY, LIMIT, amount, check_awards, doc, liquidity, markets, operation_days, sources

TOPIC = '11'
TITLE = 'RBI liquidity and the short end'
FX, SWAP, BOND = ASSETS = ('USDINR', 'INR1Y OIS', 'India 10y')
LABEL = {FX: 'USDINR', SWAP: '1y MIBOR OIS', BOND: '10y G-sec par'}
WINS = ('D+5', 'D+20')
CLOCK = ('8 Apr 2022–21 Dec 2026. Positive RBI variable-rate repo awards grouped by date D, '
         'with prior calendar-day system net injection above ₹200,000 crore. Last local mark '
         'before D → fifth and twentieth observed marks strictly after D.')
DATE = '%Y-%m-%d'


def path(x, dates, fx=False):
    """Count a new mark only on an observed session. No bridging an absent auction date."""
    timeline = x.index.to_series()
    z = pd.DataFrame(dict(pre=timeline.shift(), level=x.shift(), day0=x))
    for n in (5, 20):
        z[f'exit{n}'] = timeline.shift(-n)
        end = z[f'mark{n}'] = x.shift(-n)
        for start, col in [(x.shift(), f'D+{n}'), (x, f'from_D{n}')]:
            z[col] = (100 * (end / start - 1 if fx else end - start)).round(9)
    return z.reindex(dates)


def condition(days, marks, y2, policy):
    """All filters except the explicitly retrospective policy and D-balance comparisons use D−1 data."""
    d = days.copy()
    ois = marks[SWAP]
    prior = ois.index.to_series().shift().reindex(d.index)
    d['ois_minus_repo_bp'] = (100 * (ois - policy.reindex(ois.index, method='ffill'))).shift().reindex(d.index).round(6)
    d['pre_ois_date'] = prior
    d['pre_policy_pct'] = policy.reindex(prior.dropna().values, method='ffill').set_axis(prior.dropna().index)
    policy_daily = policy.reindex(ois.index, method='ffill')
    d['realised_policy_bp'] = (100 * (policy_daily.shift(-20) - policy_daily.shift())).reindex(d.index).round(5)
    d['recent_hike'] = False
    for date in policy.index[policy.diff().gt(0)]:
        d.loc[(d.index > date) & (d.index <= date + 30 * DAY), 'recent_hike'] = True
    d['cut_date'] = pd.NaT
    cuts = policy.index[policy.diff().lt(0)]
    follow = ois.index.to_series().shift(-20).reindex(d.index)
    for dt in cuts:
        window = prior.lt(dt) & follow.ge(dt)
        d.loc[window, 'cut_date'] = dt

    # A completed path can span very few distinct shocks. Count a fresh start
    # only after the twentieth subsequent local fixing of the prior retained day.
    d['spaced'] = False
    sessions = marks[FX].index
    end = pd.Timestamp.min
    for date in d.index[d.qualifies]:
        if date > end:
            i = sessions.get_loc(date)
            d.at[date, 'spaced'] = True
            end = sessions[min(i + 20, len(sessions) - 1)]

    target, all_paths, cases, neighbours = {}, {}, {}, {}
    for name, x in marks.items():
        full = path(x, d.index, name == FX)
        all_paths[name] = full
        # Use the Indian valuation date and previous US date. The latter controls DXY.
        curve = states(name, px=x, y2=y2, kind='price' if name == FX else 'yield', local=True)
        target[name] = curve.loc[curve.index < END].iloc[-1].copy()
        signal = curve.shift().reindex(d.index).join(full.drop(columns=['pre', 'level']))
        signal = signal.join(d).loc[d.qualifies].dropna(subset=list(WINS)).copy()
        signal['event'] = signal.index
        signal['context'] = [f'₹{v / 100_000:.2f}tn' for v in signal.prior_crore]
        signal['context'] += ' prior'
        assert (signal.pre < signal.event).all() and (signal.exit20 > signal.exit5).all()
        assert (signal.ydate == signal.pre).all() and signal.net.isna().all()
        assert signal[['w', 'm', 'ma50', 'ma200', 'y5', 'y21', 'rv', 'zw', 'zm']].notna().all().all()
        for h in (5, 20):
            step = x.index.get_indexer(signal[f'exit{h}']) - x.index.get_indexer(signal.index)
            assert (step == h).all()
        unit = 'percent' if name == FX else 'bp'
        clock = (' FBIL reference (13:00 IST), positive = rupee weaker.' if name == FX else
                 ' FBIL 17:45 IST. Reference 9 Dec is stale by 12 calendar days as of 21 Dec.' if name == SWAP else
                 ' Semiannual FBIL par yield on valuation dates.')
        neighbours[name] = record(TOPIC, name, signal, target[name], WINS, CLOCK + clock +
                                  ' Local 2y. The event label gives the prior deficit in trillion rupees.',
                                  label=LABEL[name] + ' · ' + unit, k=7)
        cases[name] = signal

    assert len({tuple(x.index) for x in cases.values()}) == 1
    q = cases[SWAP]
    assert set(q.realised_policy_bp) == {-25., 0.} and q.cut_date.notna().equals(q.realised_policy_bp.lt(0))
    assert sorted(q.cut_date.dropna().unique()) == [pd.Timestamp('2025-02-07'), pd.Timestamp('2025-04-09')]
    assert d.index[d.qualifies].difference(q.index).strftime(DATE).tolist() == ['2026-12-17', '2026-12-21']
    assert d.index[d.qualifies & d.recent_hike].strftime(DATE).tolist() == ['2026-12-17', '2026-12-21']
    assert cases[FX].ma200.eq(1).all() and target[FX].ma200 == target[FX].ma50 == 0
    assert q.index[q.prior_crore.gt(300_000)].strftime(DATE).tolist() == [
        '2024-01-25', '2025-01-24', '2025-01-27', '2025-01-28']
    assert (q.max_tenor >= 28).sum() == 1
    assert set(q[q.max_tenor >= 28].results.str.split().explode()).issuperset({'59756'})
    return d, all_paths, cases, target, neighbours


def stats(days, full):
    """Supplementary medians, timing alternatives and sensitivity to overlapping paths."""
    yes = days.qualifies
    masks = {
        'All': yes,
        'Other VRR days': ~yes,
        'Spaced to +20': yes & days.spaced,
        'Published by D−1': days.known_crore.gt(LIMIT),
        'D balance, ex post': days.same_crore.gt(LIMIT),
        'Above ₹3tn': days.prior_crore.gt(300_000),
        '1y above repo': yes & days.ois_minus_repo_bp.gt(0),
        '1y at or below': yes & days.ois_minus_repo_bp.le(0),
        'Cut by +20': yes & days.realised_policy_bp.lt(0),
        'No cut by +20': yes & days.realised_policy_bp.eq(0),
        'Entry on D': yes,
        'Previous NY noon': yes,
    }
    final = []
    for sample, use in masks.items():
        for asset, data in full.items():
            if sample == 'Previous NY noon':
                if asset != FX:
                    continue
                data = path(price(FX).loc[:'2026-12-18'], days.index, True)
            row = dict(sample=sample, asset=asset)
            for n in (5, 20):
                r = data.loc[use, f'from_D{n}' if sample == 'Entry on D' else f'D+{n}'].dropna()
                row.update({f'{key}{n}': value for key, value in
                            dict(n=len(r), median=r.median(), mean=r.mean(), down=r.lt(0).sum(),
                                 flat=r.eq(0).sum(), up=r.gt(0).sum(), low=r.min(), high=r.max()).items()})
            final.append(row)
    frame = pd.DataFrame(final).set_index(['sample', 'asset'])
    frame.to_csv(CODE / 't11_comparisons.csv', float_format='%.10g')
    return frame


def maturities(src, days):
    """Gross matched principal. Do not infer the net after other RBI or government flows."""
    rows = []
    for notice, result, reversal in [(64145, 64147, '2026-12-22'), (64189, 64191, '2026-12-28'),
                                    (64200, 64203, '2026-12-30'), (64208, 64209, '2026-12-31'),
                                    (64224, 64227, '2027-01-18')]:
        offer = amount(doc(result), 'Notified Amount')
        cut = amount(doc(result), r'^.Cut off Rate')
        date = src.at[f'rbi{result}.md', 'date']
        qty = days.at[date, 'gross_crore']
        assert str(result) == days.at[date, 'results']
        assert pd.Timestamp(reversal).strftime('%B %d, %Y') in doc(notice)
        assert (pd.Timestamp(reversal) - date).days == days.at[date, 'max_tenor']
        if date < END:
            lines = [s for s in doc(64229).splitlines() if date.strftime('%d/%m/%Y') in s]
            assert any(pd.Timestamp(reversal).strftime('%d/%m/%Y') in s and
                       f'{qty:.2f}' in s.replace(',', '') for s in lines)
        rows.append([notice, date.strftime(DATE), result, offer, qty, cut, reversal])
    return pd.DataFrame(rows, columns=['notice', 'auction', 'result', 'offered', 'awarded', 'cut', 'reversal'])


def cell(r, digits=1):
    if r.empty:
        return '— (0)'
    return ' / '.join(fmt(r[k].median(), digits) for k in WINS) + f' ({len(r)})'


def comparisons(frame):
    def pair(sample, asset):
        if (sample, asset) not in frame.index:
            return '—'
        row = frame.loc[sample, asset]
        return ' / '.join(f'{fmt(row["median" + h], 2 if asset == FX else 1)} ({int(row["n" + h])})'
                          for h in ['5', '20'])
    return table(['Screen', 'USDINR %', '1y OIS bp', '10y par bp'],
                 [[s] + [pair(s, a) for a in ASSETS] for s in frame.index.unique('sample')])


def figure(q, premium):
    """Repeated coordinates use proportional marker area."""
    fig, ax = chart('Twenty auction windows shared just two RBI cuts',
                    '1y MIBOR OIS change in bp  ·  Last prior fix to the 20th fix after auction day  ·  39 completed dates',
                    height=4.65)
    ax.set_xlim(-24, 76)
    ax.set_ylim(-49, 22)
    ax.axhline(0, color=GREY, lw=.9)
    ax.axvline(0, color=GREY, lw=.8, linestyle=':')
    ax.axvspan(q.ois_minus_repo_bp.max(), 76, color='#f1f6f8', zorder=0)
    ax.axvline(premium, color=BRICK, linestyle='--', linewidth=1)
    ax.text(premium - 1, 17.2, f'9 Dec 2026  ·  {premium:+.0f} bp', ha='right', color=BRICK, weight='bold')
    ax.text(premium - 1, 11.5, 'Last available OIS, stale by 12 days', color=GREY, ha='right', fontsize=8.6)
    ax.text(33, -8.5, 'Past OIS less repo', color=INK, weight='bold')
    ax.text(33, -14.4, f'{fmt(q.ois_minus_repo_bp.min(), 0)} to {fmt(q.ois_minus_repo_bp.max(), 0)} bp',
            color=GREY)
    for when, clr, label, marker in [(None, NAVY, 'No cut', 'o'), ('2025-02-07', TEAL, '7 Feb 2025 cut', 's'),
                                     ('2025-04-09', BRICK, '9 Apr 2025 cut', 'D')]:
        part = q[q.cut_date.eq(when) if when else q.cut_date.isna()]
        points = part.groupby(['ois_minus_repo_bp', 'D+20']).size().rename('n').reset_index()
        ax.scatter(points.ois_minus_repo_bp, points['D+20'], s=39 * points.n, marker=marker,
                   label=f'{label} ({len(part)})', color=clr, edgecolor='white', linewidth=.6, alpha=.92,
                   zorder=3)
    ax.legend(loc='lower left', bbox_to_anchor=(.61, .015), fontsize=8.7, handletextpad=.4, labelspacing=.5)
    ax.set_xticks(np.arange(-20, 71, 10))
    ax.set_xlabel('Prior 1y MIBOR OIS less policy repo, bp')
    fig.subplots_adjust(bottom=.205)
    finish(fig, TOPIC, 'FBIL and RBI, 8 Apr 2022–21 Dec 2026. Prior-day deficit above ₹2tn. Marker area counts dates. '
           'Cuts are known only in hindsight.')


def link(src, i):
    url = src.loc[f'rbi{i}.md', 'url'].replace('(', '%28').replace(')', '%29')
    return f'[{i}]({url})'


def note(src, d, marks, policy, target, sample, frame, calendar, counts):
    mmo_count, laf_count, fx_count, ois_count = counts
    latest = d.loc[END]
    old_ois = target[SWAP]
    rate = policy.asof(END)
    premium = round(100 * (old_ois.level - policy.asof(old_ois.pre)))
    gross = calendar.awarded.iloc[:-1].sum()
    gap = calendar.awarded.iloc[0] - calendar.awarded.iloc[-1]
    friday = liquidity(64226)
    outstanding = d.loc[d.qualifies]
    cut = sample.loc[sample.realised_policy_bp.lt(0)]
    hold = sample.loc[sample.realised_policy_bp.eq(0)]
    last = calendar.iloc[-1]
    assert amount(doc(64227), 'Total amount of bids') == last.awarded
    roll = table(['Auction', 'Notice', 'Result', 'Offered', 'Allotted', 'Cutoff %', 'Reversal'],
                 [[r.auction, link(src, r.notice), link(src, r.result), f'{r.offered:,.0f}',
                   f'{r.awarded:,.0f}', f'{r.cut:.2f}', r.reversal] for r in calendar.itertuples()])
    spaced = sample[sample.spaced]
    spaced_dates = ', '.join(spaced.index.strftime(DATE))
    latest_cut = src.loc['rbi64116.md', 'date']
    assert END - latest_cut == 17 * DAY and END - old_ois.pre == 12 * DAY
    report = f"""# India · Auction size, funding needs and monetary policy

[Scan](../stands_out.md) · [Chart](../charts/t11.png) · [RBI dates and balances](t11_auctions.csv) · [Event windows](t11_events.csv) · [Pre-event splits and neighbours](t11_states.md) · [Source receipts](t11_sources.csv)

## Monday 21 December 2026

**The policy stance is the biggest mismatch.** On 4 December RBI [raised the repo rate 50 bp to {rate:.2f}% and retained calibrated tightening]({src.at['rbi64116.md', 'url']}). The 17 and 21 December operations are the only qualifying days in the sample within 30 calendar days after a hike. Neither has a complete +5 or +20 window. Among {len(sample)} completed days, only one included a tenor of at least 28 days, the 49-day allotment on 14 February 2025 ({link(src, 59756)}).

- **Funding.** The 20 December net injection was ₹{latest.prior_crore:,.2f} crore ({link(src, 64229)}), following ₹{friday:,.2f} crore on 18 December ({link(src, 64226)}). Both balances were reported on 21 December. The latest figure with a publication date strictly before Monday was ₹{latest.known_crore:,.2f} crore for 17 December ({link(src, 64215)}). All three clear ₹2 lakh crore.
- **Reversals.** On 21 December RBI accepted all ₹{last.awarded:,.0f} crore bid at the 28-day auction, short of the next day's maturity by ₹{gap:,.0f} crore. Total gross reversals from these operations on 22–31 December are ₹{gross / 100000:.3f}tn, including ₹{calendar.awarded.iloc[2] / 100000:.3f}tn on 30 December. Offset from future awards, deposit facilities, FX flows and government cash is unknown. Watch how much rolls and at what rate.
- **Prices.** On 21 December the FBIL USDINR reference was {marks[FX].iloc[-1]:.4f} at 13:00 IST and the 10y par yield was {marks[BOND].iloc[-1]:.2f}% for the day. The 18 December reference was below both its 50- and 200-session means. USDINR was above its 200-session mean before all {len(sample)} completed auctions, so even the closest FX setups miss the longer trend. The 1y OIS series ends on 9 December at {old_ois.level:.2f}% (stale by 12 calendar days). Its then {premium:+.0f} bp premium to repo exceeded the {fmt(sample.ois_minus_repo_bp.min(), 0)} to {fmt(sample.ois_minus_repo_bp.max(), 0)} bp range on the last fix before the {len(sample)} completed auction dates. Term and funding premia affect this spread. It cannot be read as a meeting probability.

RBI auction notices and results, ₹ crore. The [20 December balance]({src.at['rbi64229.md', 'url']}) confirms the first four principal amounts and reversal dates.

{roll}

## Why the 1y move needs a policy adjustment

{CLOCK} The table shows medians at +5 / +20 and each horizon’s n. Positive values mean USDINR or yields rose.

{comparisons(frame)}

- **Timing.** The primary measure uses RBI Money Market Operations (MMO) line F, repo + MSF + SLF − reverse repo − SDF, outstanding including that day's transactions. A positive amount is RBI's net provision of funds, used here as a measure of the system shortfall. This is distinct from the RBI's lagged durable liquidity balance, the daily flow or the gross VRR award. The threshold is strict. A crore is ₹10 million.
- **Publication.** RBI issued the prior calendar day's MMO on the auction date. The intraday release order is unknown. “Published by D−1” uses the latest MMO dated strictly before the auction, a balance from {(d.index - d.known_date).dt.days.min()}–{(d.index - d.known_date).dt.days.max()} calendar days earlier. “D balance” uses the auction day's own closing balance, released later and affected by the auction itself. Neither sensitivity changes how the market state is measured.
- **Clustering.** The first qualifying day, then the first after each retained +20 local mark, leaves {len(spaced)} completed starts ({spaced_dates}). The four completed days above ₹3tn were 25 January 2024 and 24, 27 and 28 January 2025. These are overlapping windows around just two month-ends. “Other VRR days” keeps the same date span and positive-allotment rule with prior system deficit at or below ₹2tn, including surpluses.
- **Policy overlap.** “Cut by +20” counts a policy reduction after the pre-auction fix through the twentieth post-auction fix. Of {len(cut)} overlapping windows, {int(cut.cut_date.eq('2025-02-07').sum())} included the [7 February 2025 cut]({src.at['rbi59692.md', 'url']}) and {int(cut.cut_date.eq('2025-04-09').sum())} the [9 April 2025 cut]({src.at['rbi60176.md', 'url']}). OIS fell in {int(cut['D+20'].lt(0).sum())}/{len(cut)} against {int(hold['D+20'].lt(0).sum())}/{len(hold)} without a cut. These labels use future policy only to explain the observed paths. “1y above repo” compares the last OIS before the auction with the repo rate then in force.
- **Clocks.** Use observed FBIL dates for 13:00 IST USDINR references, 17:45 IST 1y MIBOR OIS and semiannual G-sec par yields. Reference rates can differ from executable closes. The last pre-event mark always precedes the auction date. “Entry on D” instead starts on D’s mark, which could precede a later auction. “Previous NY noon” repeats the original window on the Federal Reserve H.10 calendar, requiring an observed D mark. FX is a simple spot change in percent, without carry. Rates are yield changes in bp. [Ranges and direction counts](t11_comparisons.csv)

## Coverage and checks

1. **Operations.** Start on 8 April 2022, when RBI made the SDF the corridor floor ({link(src, 53537)}). The uninterrupted balance definition matters for the ₹2tn threshold. Screen all five annual RBI press-release indexes through 21 December 2026 for variable-rate repo results, excluding reverse repos, notices and fixed-rate facilities. Require a positive accepted amount. The {int(d.auctions.sum())} result releases collapse to {len(d)} auction dates. Of those, {len(outstanding)} dates ({int(outstanding.auctions.sum())} individual awards) qualify and {len(sample)} have both outcomes. The last completed award was {sample.index[-1]:%d %B %Y}.
2. **Transcription.** The [RBI transcript archive](https://github.com/imsovikde/rbi-regulatory-archive-1991-2026/tree/6cbe73bc2837691c20b4d2bcf648e7839908bc26/data/Press-Releases) is a third-party conversion. Each used release is matched by date and checked against the indexed Git blob. The original PDF links are outside the allowlist. A separate public MMO panel matches all {mmo_count} common line-F balances. There are {laf_count} auction dates in our release sample through 7 October 2026, the end of a separate LAF workbook. Its daily totals differ on 10 March 2023 and 7 March 2024. It omits 9 December 2024. The auction results and same-date MMO tables agree on each amount. None of the three days met the deficit hurdle.
3. **Markets.** [FBIL archives and methods](t11_sources.csv) are publicly available reproductions. SovereignDesk USDINR matches India Macro Finance on all {fx_count} common dates. The OIS archive matches a second public FBIL extract on all {ois_count} common 1y observations. Government yields through 10 February 2023 convert annual effective yield to semiannual bond basis as 200 × (√(1 + annual decimal rate) − 1). All 18 common dates per tenor match the semiannual series. Use published semiannual quotes thereafter. WhiteChair snapshots extend the series after 19 October 2026. DTR's FBIL observations supply 1, 14 and 21 December. Its 10y archive matches all 330 common dates. The historical releases and prices may be revised.
4. **Setup.** Use the domestic 2y through the same prior valuation date and DXY through the previous US calendar date. Yield volatility uses bp changes. The [shared TFF archives](market_sources.csv) from 2010 through 2026 contain no direct INR contract. Rank seven complete historical responses per asset using the standard C12 blocks. The target is the 18 December pre-auction state for spot and 10y. The OIS comparison uses 9 December and is stale. The policy spread and the subsequent rate decision do not enter those distances.
"""
    (CODE / 't11_india.md').write_text(report)
    return premium, gap


def main():
    src = sources()
    days, mmo_count = operation_days(src)
    laf_count = check_awards(days)
    marks, y2, policy, fx_count, ois_count = markets(src)
    d, full, cases, target, nearby = condition(days, marks, y2, policy)
    d.to_csv(CODE / 't11_auctions.csv', date_format=DATE, float_format='%.10g')
    frame = stats(d, full)
    calendar = maturities(src, d)
    q = cases[SWAP]
    premium, gap = note(src, d, marks, policy, target, q, frame, calendar,
                        (mmo_count, laf_count, fx_count, ois_count))
    assert all(len(r) == 7 for r in nearby.values()) and len(q) == 39
    figure(q, premium)
    base = frame.loc['All', SWAP]
    cut = frame.loc['Cut by +20', SWAP]
    hold = frame.loc['No cut by +20', SWAP]
    plus = frame.loc['1y above repo', SWAP]
    matrix = []
    for key, g in cases.items():
        row = [LABEL[key] + (' %' if key == FX else ' bp')]
        for x in [g, g[g.m.gt(0)], g[g.m.lt(0)], g[g.m.eq(0)]]:
            row.append(cell(x, 2 if key == FX else 1))
        matrix.append(row)
    body = f"""**Pass on receiving 1y OIS on liquidity alone.** From the last fix before each auction to the 20th after it, {int(cut.n20)} windows shared just two 2025 rate cuts ({fmt(cut.median20, 0)} bp median). Without a cut the median was {fmt(hold.median20, 0)} bp ({int(hold.n20)}). None of the {len(q)} completed dates followed a hike within 30 calendar days, unlike 21 December.

{CLOCK} Medians at +5 / +20 (n) split by the asset’s preceding 21-mark move.

{table(['FBIL', 'All', 'Rose', 'Fell', 'Flat'], matrix)}

When 1y started above repo, its median change to +20 was {fmt(plus.median20, 1)} bp ({int(plus.n20)}). The 9 December premium of {premium:+.0f} bp is stale by 12 days. Revisit if RBI drops its tightening stance. The 21 December award leaves ₹{gap:,.0f} crore of the 22 December reversal uncovered before other flows. [Maturities, policy overlap and clocks](code/t11_india.md)"""
    headline = (f'For VRR auctions with prior deficit above ₹2tn, 1y INR OIS moved a median {fmt(base.median20, 0)} bp '
                f'from the last prior fix to the 20th after auction, but {fmt(hold.median20, 0)} bp '
                f'without a cut ({int(hold.n20)} dates).')
    caveat = (f'{int(cut.n20)} windows spanned just two 2025 cuts. No completed day followed a hike within '
              '30 days. The 9 Dec OIS mark is stale by 12 days.')
    publish(TOPIC, TITLE, body, headline, len(q), caveat, ['USDINR', 'INR 1y MIBOR OIS', 'India 10y'],
            ['RBI original releases and intraday publication stamps, FBIL source files and 1y MIBOR OIS '
             'after 9 December. Direct RBI and FBIL access is outside the allowlist.'])


if __name__ == '__main__':
    main()
