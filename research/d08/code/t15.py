"""January Asian price returns, by market's own prior December and by same-year rank."""
from hashlib import sha256

import numpy as np
import pandas as pd

from common import BRICK, GREY, INK, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CODE, END, OUTPUT, WORK, verify

ASSETS = ['Nifty', 'KOSPI', 'TAIEX', 'Nikkei', 'HSI', 'STI', 'JCI']
YEARS = range(2000, 2027)
BUCKET = ['Low', 'Mid', 'High']
TITLE = 'Asian equities in the first January sessions'


def save(d, label):
    d.to_csv(CODE / f't15_{label}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def up(x):
    return int(x.gt(0).sum())


def move(a, b):
    return (b / a - 1) * 100


def assets():
    coverage = pd.read_csv(CODE / 'market_coverage.csv').set_index('asset')
    prices = {}
    for name in ASSETS:
        assert sha256((OUTPUT / (name + '.csv')).read_bytes()).hexdigest() == coverage.at[name, 'sha256']
        x = price(name)
        assert x.index[-1] == END and x.index[0] <= pd.Timestamp('1999-01-04')
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
        prices[name] = x
    return prices


def local(prices):
    frames, snapshots = [], []
    for name, x in prices.items():
        st = states(name, px=x, local=True)
        events = []
        for y in YEARS:
            nov = x.loc[f'{y-1}-11']
            dec = x.loc[f'{y-1}-12']
            early = dec.loc[:f'{y-1}-12-21']
            jan = x.loc[f'{y}-01']
            assert len(jan) >= 10 and len(dec) >= 13
            p = dec.index[-1]
            i = x.index.get_loc(p)
            assert x.index[i+1:i+11].equals(jan.index[:10])
            h8 = jan.loc[:f'{y}-01-08']
            assert len(h8) > 0
            r = st.loc[p].to_dict()
            r.update(year=y, nov_end=nov.index[-1], nov_level=nov.iat[-1],
                     interim=early.index[-1], interim_pct=move(nov.iat[-1], early.iat[-1]),
                     dec_sessions=len(dec), dec_pct=move(nov.iat[-1], dec.iat[-1]),
                     start=p, event=jan.index[0], first_level=jan.iat[0],
                     J1=move(x.at[p], jan.iat[0]), by8=h8.index[-1], count8=len(h8),
                     jan8=move(x.at[p], h8.iat[-1]))
            for h in [5, 10]:
                r[f'exit{h}'] = jan.index[h-1]
                r[f'mark{h}'] = jan.iat[h-1]
                r[f'J{h}'] = move(x.at[p], jan.iat[h-1])
                r[f'late{h}'] = move(jan.iat[0], jan.iat[h-1])
            events.append(r)
        q = pd.DataFrame(events)
        cuts = q.dec_pct.quantile([1/3, 2/3]).values
        assert q.dec_pct.nunique() == len(YEARS)

        def classify(v):
            return np.take(BUCKET, np.searchsorted(cuts, v, side='left'))

        q['tercile'] = classify(q.dec_pct)
        q['interim_group'] = classify(q.interim_pct)
        assert q.groupby('tercile').size().eq(9).all()
        assert q.ydate.lt(q.pre).all() and (q.released.isna() | q.released.lt(q.pre)).all()
        assert q.net.notna().any() == (name == 'Nikkei')
        q['asset'] = name
        q['context'] = [f'{k} Dec {fmt(v)}%' for k, v in zip(q.tercile, q.dec_pct)]
        frames.append(q)
        final_nov = x.loc['2026-11']
        now = st.iloc[-1]
        start = final_nov.iat[-1]
        mtd = move(start, now.level)
        levels = start * (1+cuts/100)
        snapshots.append(dict(asset=name, base=final_nov.index[-1], base_level=start,
                              as_of=END, mark=now.level, mtd_pct=mtd, provisional=classify(mtd),
                              dec_min=q.dec_pct.min(), dec_max=q.dec_pct.max(),
                              low_cut=cuts[0], high_cut=cuts[1], low_level=levels[0], high_level=levels[1],
                              to_low=move(now.level, levels[0]), to_high=move(now.level, levels[1]),
                              changed=int(q.tercile.ne(q.interim_group).sum()),
                              early_low=int(q.interim_group.eq('Low').sum()),
                              stayed_low=int((q.tercile.eq('Low') & q.interim_group.eq('Low')).sum())))
        window = ('Jan 2000–26, local price index %. December ranks use last November → last December '
                  'close, within index. J5 / J10 from that last December close to fifth / tenth observed '
                  'local January close. Late5 / Late10 start at first January close, same exits. '
                  'Pre-state through December end, US 2y and US controls strictly earlier. '
                  'Reference on 21 Dec 2026 remains provisional.')
        record('15', name, q, now, ['J5', 'J10', 'late5', 'late10'], window)
    f = pd.concat(frames, ignore_index=True)
    for h in (5, 10):
        f[f'excess{h}'] = f[f'J{h}'] - f.groupby('year')[f'J{h}'].transform('mean')
    s = pd.DataFrame(snapshots).set_index('asset')
    save(s.reset_index(), 'live')
    return f, s


def by_group(f):
    rows = []
    for name in ASSETS + ['Pooled']:
        d = f if name == 'Pooled' else f[f.asset == name]
        for key in ['All', *BUCKET]:
            x = d if key == 'All' else d[d.tercile == key]
            r = dict(asset=name, tercile=key, n=len(x), years=x.year.nunique())
            for k in ['J1', 'J5', 'J10', 'late5', 'late10', 'jan8', 'excess5', 'excess10']:
                v = x[k]
                r.update({k: v.median(), k+'_up': up(v), k+'_avg': v.mean(),
                          k+'_lo': v.min(), k+'_hi': v.max()})
            rows.append(r)
    d = pd.DataFrame(rows)
    save(d, 'summary')
    return d.set_index(['asset', 'tercile'])


def basket(x, returns, key, score):
    """Price differentials after all prior months are final. Never use a final rank to enter early."""
    t = x.iloc[0].name
    y = t.year
    common = x.index
    by8 = x.loc[:f'{y}-01-08']
    assert len(by8) > 1 and len(x) >= 10
    if key == 'Own terciles':
        longs = list(score.index[score == 'Low'])
        shorts = list(score.index[score == 'High'])
    else:
        ranked = score.sort_values()
        assert ranked.nunique() == len(ranked)
        longs = ranked.index[:2].tolist()
        shorts = ranked.index[-2:].tolist()
    d = dict(year=y, rule=key, long=' '.join(longs), short=' '.join(shorts),
             n_long=len(longs), n_short=len(shorts), open=t,
             exit_by8=by8.index[-1], shared_by8=len(by8), exit5=common[4], exit10=common[9])
    g = returns.set_index('asset')
    assert g.pre.max() < t
    for nm, day in [('cal', by8.index[-1]), ('s5', common[4]), ('s10', common[9])]:
        v = move(x.iloc[0], x.loc[day])
        d['long_'+nm] = v[longs].mean()
        d['short_'+nm] = v[shorts].mean()
        d[nm] = d['long_'+nm] - d['short_'+nm]
    for field in ('J5', 'J10', 'late5', 'late10', 'jan8'):
        d[field] = g.loc[longs, field].mean() - g.loc[shorts, field].mean()
    return d


def comparisons(prices, f):
    """Separate rank within a market from cross-sectional ranks and a selected fixed basket."""
    allpx = pd.concat(prices, axis=1)
    panel = allpx.dropna()
    # Market selection is deliberately explicit. The seven series share the same 27 Januaries.
    counts = f.groupby('asset').excess5.apply(up)
    selected = -counts
    assert selected.nsmallest(2).index.tolist() == ['STI', 'HSI']
    assert selected.nlargest(2).index.tolist() == ['Nikkei', 'Nifty']
    names = selected.nsmallest(2).index.tolist() + selected.nlargest(2).index.tolist()
    shared4 = allpx[names].dropna()
    rows = []
    for y in YEARS:
        q = f.loc[f.year.eq(y)]
        z = q.set_index('asset')
        jan = panel.loc[f'{y}-01']
        nov = panel.loc[f'{y-1}-11'].iloc[-1]
        dec = panel.loc[f'{y-1}-12'].iloc[-1]
        for rule, score in [('Local rank', z.dec_pct), ('Joint rank', move(nov, dec)),
                            ('Own terciles', z.tercile)]:
            d = basket(jan, q, rule, score)
            if rule == 'Joint rank':
                d.update(rank_start=nov.name, rank_end=dec.name)
            rows.append(d)
        j4 = shared4.loc[f'{y}-01']
        fixed = basket(j4, q[q.asset.isin(names)], 'Selected four', selected.loc[names])
        pre = shared4.loc[f'{y-1}-12'].iloc[-1]
        v = move(pre, j4.iloc[4])
        fixed.update(shared_dec=pre.name, shared_dec_to_5=v[names[:2]].mean()-v[names[2:]].mean())
        rows.append(fixed)
    z = pd.DataFrame(rows)
    save(z, 'baskets')
    return z


def month_baseline(prices, b):
    """Compare January to the other starts, local ranking, common holding dates."""
    px = pd.concat(prices, axis=1)
    local_end = px.groupby(px.index.to_period('M')).last()
    joint = px.dropna()
    prior = local_end.pct_change(fill_method=None).shift()
    common_end = joint.groupby(joint.index.to_period('M')).last()
    prior_joint = common_end.pct_change(fill_method=None).shift()
    rows = []
    for month, x in joint.loc['2000':].groupby(lambda d: d.to_period('M')):
        rank = prior.loc[month].sort_values()
        rank2 = prior_joint.loc[month].sort_values()
        assert rank.nunique() == rank2.nunique() == 7 and len(x) >= 5
        legs = rank.index[:2], rank.index[-2:]
        agreed = (set(legs[0]) == set(rank2.index[:2]) and set(legs[1]) == set(rank2.index[-2:]))
        # Estimate market sensitivity only from observed joint daily returns through prior month.
        tail = joint.loc[:x.index[0]].iloc[-62:-1]
        assert len(tail) == 61 and tail.index[-1].to_period('M') == month - 1
        hist = tail.pct_change().iloc[1:]
        market = hist.mean(axis=1)
        sp = hist[legs[0]].mean(axis=1) - hist[legs[1]].mean(axis=1)
        beta = sp.cov(market)/market.var()
        d = dict(month=str(month), year=month.year, jan=(month.month == 1),
                 long=' '.join(legs[0]), short=' '.join(legs[1]), agreed=agreed,
                 beta_from=tail.index[0], beta_through=tail.index[-1], beta=beta, start=x.index[0])
        cutoff = x.index[x.index.day <= 8]
        for label, date in [('s5', x.index[4]), ('s10', x.index[9] if len(x) >= 10 else None),
                            ('cal', cutoff[-1] if len(cutoff) > 1 else None)]:
            if date is None:
                continue
            r = move(x.iloc[0], x.loc[date])
            d['exit_'+label] = date
            d[label] = r[legs[0]].mean() - r[legs[1]].mean()
            d['region_'+label] = r.mean()
            d['hedged_'+label] = d[label] - beta*r.mean()
        rows.append(d)
    m = pd.DataFrame(rows)
    assert len(m) == 324 and m.jan.sum() == 27
    a = m[m.jan].set_index('year')
    z = b[b.rule.eq('Local rank')].set_index('year')
    assert a.long.equals(z.long) and a.short.equals(z.short)
    np.testing.assert_allclose(a[['cal','s5','s10']], z[['cal','s5','s10']])
    save(m, 'months')
    return m


def baseline_table(m):
    rows = []
    for label, x, stem in [('January', m[m.jan], ''), ('February to December', m[~m.jan], ''),
                           ('January, same four legs under both sorts', m[m.jan & m.agreed], ''),
                           ('January, beta hedge', m[m.jan], 'hedged_'),
                           ('February to December, beta hedge', m[~m.jan], 'hedged_')]:
        rows.append([label] + [outcome(x[stem+k]) for k in ['cal','s5','s10']] + [fmt(x[stem+'s10'].min())])
    tbl = table(['Local rank', 'By eighth day', 'Fifth close', 'Tenth close', 'Worst to tenth'], rows)
    omitted = m.cal.isna().sum()
    assert m.loc[m.s10.isna(), 'month'].tolist() == ['2023-04']
    return f"""## Other month starts and regional risk

Use the prior calendar month’s local close-to-close returns to rank all seven. Buy the weakest two vs the strongest two, equal weights per side. Enter at the first shared close of each month in 2000–26. Exit on the last shared date by calendar day eight, or the fifth or tenth shared close in that month. Omit {omitted} non-January observations from the calendar cutoff because there were fewer than two prints by that date. April 2023 lacked a tenth shared close. Medians in percentage points (positive/n), plus worst tenth-close spread.

{tbl}

Agreement means the local and shared month-end sorts select the same long and short pairs. The beta adjustment subtracts the estimated spread beta times the seven-market equal-weight price return over each holding window. Beta is the covariance of the chosen spread and that equal-weight return divided by the latter’s variance over the last 60 joint close-to-close changes through the prior month. The hedge is hypothetical and can still leave country and sector exposure. [Monthly entry, exit and hedge inputs](t15_months.csv)"""


def flows(prices):
    """Already fetched KRX cash data in t03_sources.csv. Confirm the file and units."""
    src = pd.read_csv(CODE / 't03_sources.csv').set_index('file')
    folder = WORK / 't03'
    krx = 'flow_kr_investors_krx.csv'
    for fn in [krx, 'method.txt']:
        assert sha256((folder / fn).read_bytes()).hexdigest() == src.at[fn, 'sha256']
    assert '1e8, 2' in (folder / 'method.txt').read_text()
    raw = pd.read_csv(folder / krx, parse_dates=['date'], index_col='date').sort_index()
    foreign = raw[raw.market.eq('kospi')].foreign / 10000
    k = prices['KOSPI']
    assert k.loc[foreign.index.min():].index.equals(foreign.index) and foreign.notna().all()
    rows = []
    for period, q in foreign.groupby(foreign.index.to_period('M')):
        assert len(q) >= 10
        rows.append(dict(ref_month=str(period), jan=period.month == 1, year=period.year,
                         start=q.index[0], end=q.index[4], net_krw_tn=q.iloc[:5].sum(),
                         prior=k.index[k.index.get_loc(q.index[0])-1],
                         sixth=q.index[5], tenth=q.index[9],
                         post=move(k.at[q.index[5]], k.at[q.index[9]]),
                         index_return=move(k.shift().at[q.index[0]], k.at[q.index[4]])))
    x = pd.DataFrame(rows)
    assert len(x) == 264 and x.jan.sum() == 22 and x.end.max() <= END
    save(x, 'krx')
    return x


def graph(g, b):
    fig, ax = chart('December leaders had the better start to January',
                    'Seven Asian indices, January 2000–26. Local price returns at left. Same-year spreads at right.',
                    height=4.55)
    ax.set_position([.075, .22, .393, .465])
    right = fig.add_axes([.567, .22, .405, .465])
    fig.text(.043, .767, 'Median return by own December tercile, %', weight='bold', fontsize=10.5)
    fig.text(.533, .767, 'Buy two laggards vs two leaders, pp', weight='bold', fontsize=10.5)
    fig.text(.533, .714, 'First shared Jan close to last shared close by 8 Jan', fontsize=9, color=GREY)
    fields = ['J1', 'J5', 'J10', 'late5', 'late10']
    x = np.arange(len(fields))
    for j, key, color in [(-1, 'Low', TEAL), (1, 'High', NAVY)]:
        row = g.loc[('Pooled', key)]
        bars = ax.bar(x+j*.19, row[fields].values, width=.35, color=color,
                      label=f'{key} ({int(row.n)} observations)')
        ax.bar_label(bars, labels=[fmt(row[k], 2, False) for k in fields],
                     color=color, fontsize=7.9, padding=2)
    ax.legend(ncol=2, loc='lower left', bbox_to_anchor=(-.085, 1.015), borderaxespad=0,
              columnspacing=1.7, handlelength=1.1, handletextpad=.5, fontsize=8.8)
    ax.set_xticks(x, ['Dec→J1', 'Dec→J5', 'Dec→J10', 'J1→J5', 'J1→J10'], fontsize=9)
    ax.set_ylim(0, 2)
    ax.set_yticks(np.arange(0, 2.01, .5))
    ax.axvline(2.5, color='#c0ccd3', lw=1, ls='--')
    localrank = b.loc[b.rule.eq('Local rank')].set_index('year').cal
    right.grid(axis='y')
    right.bar(localrank.index, localrank, width=.78, color=np.where(localrank > 0, TEAL, BRICK))
    right.axhline(0, color=INK, lw=.85)
    right.set_xticks(np.arange(2000, 2027, 5))
    right.set_xlim(1999, 2027)
    right.set_yticks(range(-3, 5))
    right.set_ylim(-3, 4)
    right.text(.98, .95, f'Median {fmt(localrank.median())} pp\n{up(localrank)}/{len(localrank)} positive',
               color=INK, weight='bold', fontsize=9, va='top', ha='right', transform=right.transAxes)
    finish(fig, '15', 'Dec = last local December close. J counts local January closes. Sort each December by the move from the last November close. '
           'Left uses each index’s own history. Right ranks all seven that year and equally weights each side. Local closing times differ.')


def summary_cells(g, live):
    rows = []
    for name in ASSETS:
        s = live.loc[name]
        row = [name, f'{fmt(s.mtd_pct)} {s.provisional}']
        for key in BUCKET:
            r = g.loc[(name, key)]
            cell = f'{fmt(r.J5)} / {fmt(r.J10)}'
            row.append(f'**{cell}**' if key == s.provisional else cell)
        rows.append(row)
    return table(['Market', 'Dec to 21st, %', 'Low', 'Mid', 'High'], rows)


def outcome(x):
    x = x.dropna()
    return f'{fmt(x.median())} ({up(x)}/{len(x)})'


def spread_notes(b):
    t = b[b.rule.ne('Selected four')].copy()
    rows = []
    for k, q in t.groupby('rule', sort=False):
        rows.append([k] + [outcome(q[n]) for n in ['J5', 'J10', 'late5', 'late10', 'cal', 's5', 's10']])
    comp = table(['Rank', 'Dec–5', 'Dec–10', '1–5', '1–10', 'Joint 1–by 8 Jan',
                  'Joint 1–5', 'Joint 1–10'], rows)
    rows = []
    for k, q in t.groupby('rule', sort=False):
        for n, label in [('cal', 'Last by 8 Jan'), ('s5', 'Fifth'), ('s10', 'Tenth')]:
            v = q.set_index('year')[n].dropna()
            rows.append([k, label, len(v), fmt(v.quantile(.25)), fmt(v.median()), fmt(v.quantile(.75)),
                         f'{fmt(v.min())} ({v.idxmin()})', f'{fmt(v.max())} ({v.idxmax()})'])
    risk = table(['Rank', 'Exit', 'n', '25%', 'Median', '75%', 'Worst', 'Best'], rows)
    a = t[t.rule.eq('Local rank')].set_index('year')
    j = t[t.rule.eq('Joint rank')].set_index('year')
    changes = (a.long.map(set_of_legs) != j.long.map(set_of_legs)) | (a.short.map(set_of_legs) != j.short.map(set_of_legs))
    return f"""## Same-year comparisons

One spread per January, 2000–26. Each side is an equal-weighted mean of local simple returns. Long minus short removes a common additive January move. Sector, beta and local closing-time differences remain.

- **Local rank** buys the two weakest December returns among seven and sells the two strongest. Each market uses its own last November and December close.
- **Joint rank** repeats the sort using the final dates in November and December on which all seven reported. At least one leg changes in {changes.sum()}/{len(changes)} years.
- **Own terciles** buys every Low and sells every High using the full-history cuts above. Skip a January with either side empty. This leaves {t[t.rule.eq('Own terciles')].cal.count()}/27 years. The provisional screen has no High leg.

Cells give median percentage points (positive/available). First four columns use local closes as above. The local Dec entries show attribution only, since the final ranks arrive at different times. **Joint** columns start at the first January close on a date observed in all seven markets, after all December closes. Exit at the last such close by 8 January, or the fifth or tenth such close of January. These are matching dates with different intraday marks.

{comp}

Only {a.shared_by8.ge(5).sum()}/27 years reached a fifth joint close by 8 January. There were {a.shared_by8.min()}–{a.shared_by8.max()} joint observations through that cutoff, including entry. The tenth came on {a.exit10.dt.day.min()}–{a.exit10.dt.day.max()} January. The size of the apparent rebound depends on holding beyond the briefing horizon.

Joint first January close to the listed joint exit. All returns in percentage points. Extremes include the year.

{risk}"""


def set_of_legs(value):
    return frozenset(value.split())


def selected_notes(f, b):
    counts = f.groupby('asset').excess5.apply(up).sort_values(ascending=False)
    c = ', '.join(f'{k} {v}' for k, v in counts.items())
    x = b[b.rule.eq('Selected four')].set_index('year')
    rows = []
    for nm, label in [('J5', 'Local Dec → fifth'), ('shared_dec_to_5', 'Joint Dec → fifth'),
                      ('cal', 'Joint first → last by 8 Jan'), ('s5', 'Joint first → fifth'),
                      ('s10', 'Joint first → tenth')]:
        v = x[nm]
        rows.append([label, outcome(v), f'{fmt(v.min())} ({v.idxmin()})'])
    tbl = table(['Cash closes', 'Median pp (positive/n)', 'Worst pp'], rows)
    return f"""## Country selection after seeing the outcomes

Count years each market beat the seven-market arithmetic mean from its own last December close to fifth local January close, 2000–26. Out of 27 years each, the counts were {c}.

Selecting on that result gives long STI and HSI against short Nikkei and Nifty. The choice uses the same outcomes reported here. It provides no independent evidence for a December sort. Equal weights on each side, January 2000–26. Joint dates here use these four markets only. Dec is the last December close. First, fifth and tenth are January closes.

{tbl}"""


def flow_notes(kr, f):
    j = kr[kr.jan].copy()
    other = kr[~kr.jan]
    weak = f[f.asset.eq('KOSPI') & f.tercile.eq('Low')].year
    sub = j[j.year.isin(weak)]
    assert j.net_krw_tn.ne(0).all()
    rows = []
    for key, x in [('January', j), ('January after a Low December', sub), ('February to December', other),
                   ('January, foreigners bought', j[j.net_krw_tn > 0]),
                   ('January, foreigners sold', j[j.net_krw_tn < 0])]:
        rows.append([key, outcome(x.net_krw_tn), outcome(x.index_return), outcome(x.post)])
    tbl = table(['KRX cash', 'Foreign net, KRW tn', 'KOSPI to fifth, %', 'KOSPI sixth → tenth, %'], rows)
    line = (f'Foreigners bought net KOSPI cash in the first five sessions of '
            f'{up(j.net_krw_tn)}/{len(j)} Januarys vs {up(other.net_krw_tn)}/{len(other)} other months '
            f'(2005–26), but only {up(sub.net_krw_tn)}/{len(sub)} after Low Decembers.')
    return line, f"""## Foreign buying in Korea

{line} The large same-window return difference narrows after the flows are known. Regional tax-loss reversal story unknown.

[KRX cash archive and methodology](t03_sources.csv) · [Monthly observations](t15_krx.csv)

January 2005 to December 2026, KRX venue only. Sum foreign net purchases from the first through the fifth cash session of each month. Compare KOSPI from the previous month’s last close to close five, then from close six to close ten to allow one session for publication. Exact KRX release times are unverified. Cells give medians (positive/n). Conditioning on net buying mechanically fixes the sign in the first column.

{tbl}"""


def live_table(live):
    assert live.base.eq(pd.Timestamp('2026-11-30')).all()
    rows = []
    for name, z in live.iterrows():
        rows.append([name, f'{z.base_level:,.2f}', f'{z.mark:,.2f}', f'{fmt(z.mtd_pct)} {z.provisional}',
                     f'{fmt(z.low_cut)} / {fmt(z.high_cut)}', f'{fmt(z.to_low)} / {fmt(z.to_high)}',
                     f'{int(z.changed)}/27'])
    return table(['Market', '30 Nov', '21 Dec', 'MTD %', 'Low / high cut %',
                  'To each cut %', 'Changed'], rows)


def local_table(g):
    rows = []
    for name in ASSETS + ['Pooled']:
        for key in BUCKET:
            x = g.loc[(name, key)]
            cells = [f'{fmt(x[v])} ({int(x[v+"_up"])})' for v in ['J1', 'J5', 'J10', 'late5', 'late10', 'jan8']]
            rows.append([name, key, int(x.n), int(x.years)] + cells)
    return table(['Index', 'Dec', 'n', 'Years', 'Dec→1', 'Dec→5', 'Dec→10',
                  '1→5', '1→10', 'Dec→by 8 Jan'], rows)


def notes(f, live, g, b, kr, nk, m):
    mechanism, flowtext = flow_notes(kr, f)
    switched = int(live.changed.sum())
    early, stayed = int(live.early_low.sum()), int(live.stayed_low.sum())
    moves = live.mtd_pct.sort_values()
    assert list(moves.index)[:3] == ['STI', 'TAIEX', 'JCI']
    assert list(moves.index)[-2:] == ['KOSPI', 'Nikkei']
    change = move(100+moves.TAIEX, 100+moves.JCI)
    assert live.provisional.value_counts().to_dict() == {'Low': 5, 'Mid': 2}
    assert set(live.index[live.mtd_pct.lt(live.dec_min)]) == {'STI', 'JCI'}
    nkref = f[f.asset.eq('Nikkei')]
    early5 = int(f.count8.ge(5).sum())
    text = f"""# Asian January returns and entry timing

[Scan](../stands_out.md) · [Dated closes and states](t15_events.csv) · [Pre-event splits and closest years](t15_states.md) · [Live thresholds](t15_live.csv) · [Market receipts](market_sources.csv) · [Yearly spreads](t15_baskets.csv)

## December 2026 is still open

Terciles use each index’s own 27 moves from the final November close to final December close in 1999–2025. Cutoffs are interpolated 33⅓ and 66⅔ percentiles. A boundary belongs to the lower group. These cuts use all completed years and are descriptive. The final column counts years that switched groups between the last local close on or before 21 December and the final one. A move to a cut measures the return needed from the 21 December 2026 close to that boundary.

{live_table(live)}

Of {len(f)} market-years, {switched} switched after the December checkpoint. Only {stayed}/{early} provisionally Low stayed there. STI and JCI have already fallen more since 30 November than in any complete December here. Their worst full months were {fmt(live.at['STI','dec_min'])}% and {fmt(live.at['JCI','dec_min'])}% respectively (27 each).

The provisional two weakest are STI and TAIEX. A {fmt(change, signed=False)}% rise in TAIEX by month-end with JCI flat would tie them for second weakest. The two strongest are Nikkei and KOSPI. For a reversal from the first to tenth shared January close, only consider buying the two laggards against the two leaders if both final sorts select the same pairs. Drop this combination if a leg changes. The tables below show each ranking separately and the subset where they agree.

Nikkei was {fmt(move(nk.mean50, nk.level), signed=False)}% above its 50-session mean on {nk.pre:%d %b}. Last December close to fifth January close, median Nikkei return when above that mean was {outcome(nkref.loc[nkref.ma50.eq(1), 'J5'])} vs {outcome(nkref.loc[nkref.ma50.eq(0), 'J5'])} when at or below it, in % (positive/n). The short leg thus carries trend risk. CFTC leveraged funds were net {int(nk.net):+,} Nikkei contracts on {nk.report:%d %b}, released {nk.released:%d %b}, with a three-year percentile rank of {nk.pctile:.1f}%. No equivalent direct TFF series for the other six here. Broad positioning and option pricing unknown.

## Local January returns

January 2000–26. **Dec** means the last local December close. **1, 5, 10** count local January closes from the first print. **By 8 Jan** means the last local close through that date. Cells give median price return in % (number positive). Only {early5}/{len(f)} observations reached local close five by 8 January. The pooled rows share the same shocks and contain different mixes of years. [Grouped outcomes](t15_summary.csv) include means, medians, extremes and differences from the seven-market simple mean in each January.

{local_table(g)}

The US 2y and US publication cutoffs strictly precede the local pre-event date. Nearest years compare 21 December 2026 with prior final December closes. Local price returns exclude FX translation, dividends, futures basis and trading costs. A local session is an observed cash mark, including exchange Saturdays where reported. [Coverage](market_coverage.csv) uses TWSE from August 2019 and Yahoo before that for TAIEX. Missing special sessions in older series can shift the numbered closes.

{spread_notes(b)}

{baseline_table(m)}

{selected_notes(f,b)}

{flowtext}
"""
    (CODE / 't15_turns.md').write_text(text)
    return mechanism


def main():
    verify()
    p = assets()
    f, live = local(p)
    g = by_group(f)
    b = comparisons(p, f)
    kr = flows(p)
    nk = states('Nikkei', px=p['Nikkei'], local=True).iloc[-1]
    m = month_baseline(p, b)
    mechanism = notes(f, live, g, b, kr, nk, m)
    graph(g, b)
    lo, hi = g.loc[('Pooled', 'Low')], g.loc[('Pooled', 'High')]
    x = b[b.rule.eq('Local rank')]
    y = b[b.rule.eq('Joint rank')]
    assert len(x) == len(y) == len(YEARS) and x.cal.count() == y.cal.count() == len(x)
    headline = ('From the first shared January close to the last by 8 Jan, December’s two weakest '
                f'Asian indices beat the top two by a median {fmt(x.cal.median())} pp '
                f'({up(x.cal)}/{len(x)} positive, equal weights per side).')
    caveat = (f'Seven markets, 2000–26. Ranking by shared instead of local November and December '
              f'month-ends changes the median to {fmt(y.cal.median())} pp ({up(y.cal)}/{len(y)} positive). '
              'December 2026 is incomplete.')
    body = f"""**Pass on a broad rebound through 8 January.** Five of seven are in the bottom third so far. STI and JCI have fallen more than in any full December since 1999. In prior years {int(live.changed.sum())}/{len(f)} observations changed terciles between the last close by 21 Dec and month-end.

Jan 2000–26. Rank each market’s return between the last November and December closes against its own history. Cells show median % from that December close to the **fifth / tenth local January close** (9 per cell). Bold uses provisional ranks through 21 Dec 2026.

{summary_cells(g, live)}

From December-end to close five, Low returned {fmt(lo.J5)}% vs High {fmt(hi.J5)}% pooled. From close one to five, Low led {fmt(lo.late5)}% vs {fmt(hi.late5)}% ({int(lo.n)} each, overlapping years). The Nikkei, a potential short leg, gained a median 1.31% from December-end to close five when above its 50-day mean (n=19) vs −1.62% otherwise (n=8).

{headline} Ranking on shared November and December month-ends gives {fmt(y.cal.median())} pp ({up(y.cal)}/{len(y)}). From the first to tenth shared January close, local month-end ranks gave {fmt(x.s10.median())} pp ({up(x.s10)}/{len(x)}), worst {fmt(x.s10.min())} pp. Watch long STI/TAIEX vs short Nikkei/KOSPI for that later exit only if both final rankings agree on those legs.

**[Mechanism and timing](code/t15_turns.md)** · {mechanism} Regional story unknown."""
    publish('15', TITLE, body, headline, len(x), caveat, ASSETS)


if __name__ == '__main__':
    main()
