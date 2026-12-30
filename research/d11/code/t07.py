"""D11 §7. Diesel and crude. One observation per qualifying NYMEX date."""
import json
import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, record, report_states, states, table
from sources import CODE, END, WORK
from t07_inputs import INSTRUMENTS, panel

T = '07'
DIESEL, JOINT, CRUDE, ALL = 'Diesel led', 'Both fell', 'Crude only', 'All dates'
GROUPS = [ALL, DIESEL, JOINT, CRUDE]
ASSETS = ['Brent', 'WTI', 'Crack']
H = [0, 1, 2, 5]
RESPONSE = ['D0', '+1', '+2', '+5']
SPAN = '4 Jan 2000–24 Dec 2026'
CLOCK = ('D0 is previous close → signal close. +1, +2 and +5 run from signal close to the '
         'indicated NYMEX close. +5 is background, not caused by the event.')
FLAGS = dict(zip(INSTRUMENTS, 'HWB'))


def screen(x):
    """Use integer ticks. Half the HO move is a strict cut. Exclude spliced D0 moves."""
    oil = x.copy()
    ho = (x.HO*10000).round()
    b = (x.Brent*100).round()
    oil['large_ho'] = 1000*ho <= 965*ho.shift()
    half = 2*b*ho.shift() > (ho + ho.shift())*b.shift()
    cut = (1000*b <= 965*b.shift()) & ho.ge(ho.shift())
    both = b.notna() & b.shift().notna()
    oil['group'] = np.select([oil.large_ho & half & both, oil.large_ho & ~half & both, cut],
                             [DIESEL, JOINT, CRUDE], default='')
    oil['curve'] = np.select([x.spread.gt(0), x.spread.le(0)], ['Back', 'Flat/contango'], default='')
    changed = x[[a+'_switch' for a in INSTRUMENTS]].any(axis=1)
    oil['reason'] = np.select([~both, ~x.synchronous, changed],
                              ['Missing Brent endpoint', 'Different prior close', 'Changed delivery'], default='')
    oil['eligible'] = oil.reason.eq('') & (oil.index.year >= 2000)
    assert oil.at[END,'group'] == DIESEL and oil.at[END,'eligible']
    oil['pre'] = x.index.to_series().shift()
    oil['event'] = x.index
    oil['context'] = oil.curve + ' · ' + (x.Brent_delivery.astype(str))
    oil['ho_move'] = (x.HO/x.HO.shift()-1)*100
    oil['brent_move'] = (x.Brent/x.Brent.shift()-1)*100
    return oil


def measured(asset, pnl, level):
    """One barrel held through the roll. Divide by the starting prompt only if positive."""
    return pnl.round(4) if asset == 'Crack' else 100*pnl.round(4)/level.where(level.gt(0))


def outcomes(oil):
    z = oil.copy()
    dates = oil.index.to_series()
    for h in H:
        z[f'end_{h}'] = dates.shift(-h)
        for a in ASSETS:
            daily = oil[a+'_move']
            if h == 0:
                v = measured(a, daily, oil[a].shift())
            else:
                # Require all the intervening daily changes. Cannot jump over an absent mark.
                v = measured(a, daily.rolling(h).sum().shift(-h), oil[a])
            z[f'{a}_{h}'] = v.where(oil.eligible)
        switches = []
        for a in INSTRUMENTS:
            rolled = oil[a+'_switch']
            observed = oil[a+'_delivery'].notna()
            if h:
                rolled = rolled.where(observed & observed.shift(fill_value=False)).astype(float)
                rolled = rolled.rolling(h).max().shift(-h)
            switches.append(pd.Series(np.select([rolled.eq(1), rolled.isna()], [FLAGS[a], '?'], default=''),
                                      index=oil.index))
        z[f'roll_{h}'] = (switches[0]+switches[1]+switches[2]).replace('', '–')
    expiry = pd.concat([pd.Series(np.where(oil[a+'_expiry'].eq(True), FLAGS[a], ''), index=oil.index)
                        for a in INSTRUMENTS], axis=1)
    z['expires'] = expiry.iloc[:,0] + expiry.iloc[:,1] + expiry.iloc[:,2]
    z['expires'] = z.expires.replace('', '–')
    return z.loc['2000':]


def cuts(q):
    for name in GROUPS:
        sample = q if name == ALL else q[q.group.eq(name)]
        for curve in ['All', 'Back', 'Flat/contango']:
            yield name, curve, sample if curve == 'All' else sample[sample.curve.eq(curve)]


def marked(q, a, h):
    return q[f'{a}_{h}'].dropna()


def count(v):
    v = v.dropna()
    return f'{int(v.lt(0).sum()):,}/{len(v):,}' if len(v) else '—'


def summary(q):
    rows = []
    for name, curve, sample in cuts(q):
        pool = q if curve == 'All' else q[q.curve.eq(curve)]
        for h in H:
            for a in ASSETS:
                v = marked(sample, a, h)
                ordinary = marked(pool, a, h)
                rows.append(dict(group=name, curve=curve, asset=a, horizon=h, n=len(v),
                                 median=v.median(), down=int(v.lt(0).sum()), base_n=len(ordinary),
                                 base_median=ordinary.median(), base_down=int(ordinary.lt(0).sum())))
    return pd.DataFrame(rows)


def show_cells(values):
    s = values.dropna()
    return f'{fmt(s.median())} ({len(s)})' if len(s) else '—'


def turns(q, oil):
    """Rebase each turn leg at its own start, keeping any missing oil mark missing."""
    records, rows = [], []
    last = oil.index.to_series().groupby(oil.index.year).last()
    for h in H:
        start = q.event if h else q.pre
        end = q[f'end_{h}']
        crossed = q[start.dt.year < end.dt.year]
        for row in crossed.itertuples():
            left = row.event if h else row.pre
            right = getattr(row, f'end_{h}')
            turn = last.at[left.year]
            assert left <= turn < right
            r = dict(group=row.group or 'Other', curve=row.curve, event=row.event, horizon=h,
                     start=left, dec31=turn, end=right, rolls=getattr(row, f'roll_{h}'))
            for asset in ASSETS:
                first = oil.loc[left:turn,asset+'_move'].iloc[1:].sum(skipna=False)
                after = oil.loc[turn:right,asset+'_move'].iloc[1:].sum(skipna=False)
                total = getattr(row, f'{asset}_{h}')
                initial, interim = oil.at[left,asset], oil.at[turn,asset]
                v1 = first if asset == 'Crack' else 100*first/initial
                v2 = after if asset == 'Crack' else 100*after/interim
                if pd.notna(total):
                    check = v1+v2 if asset == 'Crack' else v1+v2*interim/initial
                    assert np.isclose(check, total, atol=1e-8)
                r[asset+'_to_dec31'], r[asset+'_from_dec31'] = v1, v2
            records.append(r)
    t = pd.DataFrame(records)
    assert not q.pre.dt.year.lt(q.event.dt.year).any()
    t.to_csv(CODE/'t07_turn.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')
    for h, block in t.groupby('horizon'):
        for name in GROUPS:
            sample = block if name == ALL else block[block.group.eq(name)]
            if sample.empty:
                continue
            cells = [' / '.join(show_cells(sample[a+'_'+leg]) for leg in ['to_dec31','from_dec31'])
                     for a in ASSETS]
            rows.append([f'+{h}', name, *cells])
    return table(['End', 'Turn dates', 'Brent %', 'WTI %', 'Crack $/bbl'], rows)


def condition(q, oil, co):
    """Own-price state, plus HO prior state for the question about Brent following diesel."""
    preparatory = {}
    for a in ['Brent', 'HO', 'WTI', 'Crack']:
        state = states(a, px=co.Brent if a=='Brent' else oil[a], local=True,
                       kind='spread' if a in ['WTI','Crack'] else 'price')
        state = state.reindex(oil.index).shift().reindex(q.index)
        assert state.pre.eq(q.pre).all() and state.pre.lt(q.event).all()
        target = state.loc[END].copy()
        target['event'] = END
        outcome = 'Brent' if a == 'HO' else a
        units = '$/bbl' if outcome == 'Crack' else '%'
        state_unit = '$/bbl changes and volatility' if a in ['WTI','Crack'] else 'returns in %'
        align = ['event','group','curve','context','spread','expires',
                 *[f'end_{h}' for h in H[1:]], *[f'roll_{h}' for h in H[1:]]]
        z = state.join(q[align]).copy()
        for label,h in zip(RESPONSE,H):
            z[label] = q[outcome+'_'+str(h)]
        preparatory[a] = z
        for name in GROUPS[1:]:
            facts = z[z.group.eq(name)]
            label = f'{name} · {a} state → {outcome}'
            w = (f'{SPAN}. Prior {a} close, {state_unit}. {outcome} outcomes in {units}. {CLOCK} '
                 'Each comparison uses all eligible oil dates. [Clocks and 31 Dec legs](t07_windows.md).')
            nearest = record(T, a, facts, target, RESPONSE, w, label=label, base=z)
            assert len(nearest) == 5
    report_states(T, 'Diesel, crude and the prompt heating-oil crack')
    return preparatory


def save_screen(oil):
    p = oil.loc['2000':]
    # Include all candidate D0 moves, including masked observations and their rejection reason.
    x = p[p.large_ho | p.group.ne('') | p.reason.eq('Missing Brent endpoint')].copy()
    for a in INSTRUMENTS:
        x[a+'_delivery'] = x[a+'_delivery'].astype('string')
    columns = ['pre','event','group','reason','eligible','curve','spread','HO','WTI','Brent','Brent2',
               'ho_move','brent_move','HO_delivery','WTI_delivery','Brent_delivery','expires',
               *[f'roll_{h}' for h in H], *[f'end_{h}' for h in H[1:]],
               *[f'{a}_{h}' for h in H for a in ASSETS]]
    x[columns].to_csv(CODE/'t07_screen.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def audit(x, q, co):
    """Reprice selected paths from consecutive contracts, independently of cumulative fields."""
    check = q[q.group.ne('')]
    for row in check.itertuples():
        ho = (x.at[row.event,'HO'] / x.at[row.pre,'HO'] - 1)*100
        brent = (x.at[row.event,'Brent'] / x.at[row.pre,'Brent'] - 1)*100
        assert row.group == (DIESEL if ho <= -3.5 and brent > ho/2 else
                             JOINT if ho <= -3.5 else CRUDE if ho >= 0 and brent <= -3.5 else '')
        for h in H:
            end = getattr(row,f'end_{h}')
            if pd.isna(end):
                continue
            start = row.pre if h == 0 else row.event
            pnl = {}
            for a in INSTRUMENTS:
                v = co if a == 'Brent' else x
                path = v.loc[start:end]
                if a == 'Brent' and x.loc[start:end,'Brent'].isna().any():
                    assert pd.isna(getattr(row,f'Brent_{h}'))
                    continue
                delta = path[a].iloc[-1] - path[a].iloc[0]
                rolls = path.iloc[:-1].loc[path[a+'_expiry']]
                delta += (rolls[a] - rolls[a+'2']).sum()
                pnl[a] = delta
                if a != 'HO':
                    y = getattr(row,f'{a}_{h}')
                    if path[a].iloc[0] <= 0:
                        assert pd.isna(y)
                    else:
                        assert np.isclose(y,100*delta/path[a].iloc[0], atol=1e-8)
            assert np.isclose(getattr(row,f'Crack_{h}'), 42*pnl['HO']-pnl['WTI'], atol=1e-8)


def fraction(row, base=False, thousands=True):
    hits, n = (row.base_down,row.base_n) if base else (row.down,row.n)
    hits, n = int(hits), int(n)
    return f'{hits:,}/{n:,}' if thousands else f'{hits}/{n}'


def figure(stats):
    """Matched bars share the same scale and carry their own denominators."""
    fig, left = chart('How often did Brent follow diesel lower?',
                      '2000–24 Dec 2026  ·  Share below the D0 close at the next one and two NYMEX closes, after rolls',
                      height=4.7)
    panels = [left, fig.add_axes([.605,.20,.36,.52])]
    left.set_position([.225,.20,.36,.52])
    groups = [(DIESEL,'All','Diesel led'), (DIESEL,'Back','  In backwardation'),
              (DIESEL,'Flat/contango','  Flat / contango'), (JOINT,'All','Both fell'), (CRUDE,'All','Crude only')]
    for panel, h in zip(panels,[1,2]):
        panel.set_xlim(0,110)
        panel.set_ylim(-.65,4.65)
        panel.grid(False)
        panel.set_xticks([0,20,40,60],labels=['0%','20%','40%','60%'])
        panel.set_yticks([])
        panel.spines['bottom'].set_visible(False)
        panel.set_title(f'D0 to +{h}',fontsize=11,pad=10)
        panel.text(65,4.95,'Group',fontsize=8.5,color=TEAL,weight='bold')
        panel.text(108,4.95,'All dates',fontsize=8.5,color=GREY,weight='bold',ha='right')
        for line in [0,20,40,60]:
            panel.vlines(line,-.45,4.45,color='#dbe3e6',lw=.7,zorder=-1)
        for y,(group,curve,label) in zip(range(4,-1,-1),groups):
            r = stats.loc[group,curve,'Brent',h]
            obs, base = 100*r.down/r.n, 100*r.base_down/r.base_n
            if h==1:
                panel.text(-5,y,label,ha='right',va='center',color=GREY if curve!='All' else NAVY,
                           fontsize=9.5,weight='normal' if curve!='All' else 'bold',clip_on=False)
            panel.hlines(y,min(obs,base),max(obs,base),color='#8599a4',lw=2.6)
            panel.scatter([base],[y],color=GREY,s=38,marker='D',zorder=3)
            panel.scatter([obs],[y],color=TEAL,s=65,zorder=4,edgecolor='white',linewidth=.8)
            panel.text(65,y,fraction(r,thousands=False),color=TEAL,weight='bold',va='center',fontsize=9)
            panel.text(108,y,fraction(r,base=True,thousands=False),color=GREY,va='center',ha='right',fontsize=9)
        panel.axhline(1.5,color='#cbd7da',lw=.7)
    finish(fig,T,'Circle = group, diamond = comparable dates. Counts are Brent declines / available observations. '
           'The two rows under diesel split it by the sign of the D0 Brent front spread. '
           'The 24 Dec signal has no forward closes yet.')


def short_table(q):
    rows = []
    for name, curve, sample in cuts(q):
        if curve != 'All':
            continue
        cells = []
        for asset in ASSETS:
            vs = [marked(sample,asset,h) for h in H]
            values = ' / '.join(fmt(v.median()) for v in vs)
            ns = ' / '.join(str(len(v)) for v in vs)
            cells.append(values + '<br>n ' + ns)
        rows.append([name, *cells])
    return table(['D0 / +1 / +2 / +5', 'Brent %', 'WTI %', 'Crack $/bbl'], rows)


def details(z, q, stats, legs):
    rows = []
    for name, curve, _ in cuts(q):
        if name == ALL:
            continue
        for h, label in zip(H,RESPONSE):
            cells = []
            for asset in ASSETS:
                r = stats.loc[name,curve,asset,h]
                v = f"{fmt(r['median'])} · {fraction(r)}"
                base = f"{fmt(r.base_median)} · {fraction(r,base=True)}"
                cells.append(v+'<br>'+base)
            rows.append([name,curve,label,*cells])
    grid = table(['Group','Brent M1−M2','End','Brent %','WTI %','Crack $/bbl'],rows)
    holidays = z.Brent.isna().sum()
    stale = z.reason.value_counts()
    latest = []
    for d,r in z.loc['2026-12-22':].iterrows():
        latest.append([str(d.date()),f'{r.HO:.4f}',f'{r.Brent:.2f}',f'{r.Brent2:.2f}',
                       f'{r.spread:+.2f}',f'{r.WTI:.2f}',f'{r.Crack:.4f}'])
    marks = table(['NY date','HOF27','BZG27','BZH27','BZ G−H','CLG27','Crack'], latest)
    eligible = q[q.group.eq(DIESEL)]
    prompt = int(eligible.expires.ne('–').sum())
    missing = int((eligible.Brent_2.isna() & eligible.end_2.notna()).sum())
    text = f"""# 07 · Heating oil and crude, {SPAN}

[Scan](../stands_out.md) · [Daily signals, exclusions and rolls](t07_screen.csv) · [Summary extract](t07_summary.csv) · [Prior states](t07_states.md) · [Source receipts](t07_sources.csv)

{CLOCK} Levels use exchange dates. D0 requires the prior NYMEX close to coincide with the prior Brent date. The next marks are counted on the NYMEX calendar. If Brent has no mark on one of them, its path stays unknown through that horizon.

## Prompt prices · NYMEX closes through 24 Dec 2026

{marks}

HO in dollars per gallon, other columns in dollars per barrel. The last row uses the same named deliveries as the preceding two dates, including the 24 December early close. Brent G−H means February minus March. Crack = 42 × January heating oil less February WTI. The generic 24 December Brent bar was already on the second contract.

## Signals

- **Diesel led.** Front HO return ≤ −3.50% and Brent return strictly greater than half the signed HO return. Flat or rising Brent qualifies.
- **Both fell.** Same HO cut and Brent at or below half the signed HO return.
- **Crude only.** Brent return ≤ −3.50% and HO flat or higher.
- **Back** means D0 Brent M1−M2 strictly above zero. Flat and contango form the complement.
- Of {len(z):,} NYMEX dates in 2000–24 Dec 2026, {stale['Missing Brent endpoint']:,} lack one of the two required Brent endpoints ({holidays} missing closes), {stale['Different prior close']:,} have different prior dates and {stale['Changed delivery']:,} more change delivery. That leaves {len(q):,} comparable D0 dates. Thresholds use integer price ticks.
- The screen includes every raw candidate before these exclusions and every missing Brent endpoint. A row contributes only if eligible. H, W and B denote heating oil, WTI and Brent. “Expires” flags D0 final marks. “Roll” flags switches from D0 to that horizon. Roll 0 flags switches into D0. A question mark denotes an unavailable interval. The first mark of a new contract is excluded from D0. Of {len(eligible)} eligible diesel-led dates, {prompt} coincide with a last trade proxy. For Brent +2, {missing} historical path lacks a required mark (30 Dec 2004 → 4 Jan 2005). The 24 Dec 2026 path remains open.

## Returns by Brent curve

**{SPAN}. {CLOCK}** In each cell the top line is the group median · number lower/n. The second line is the equivalent for all comparable dates in that D0 curve state. The all-date comparison includes events and keeps the same horizon and missing-mark rules. Observations can overlap.

{grid}

## Both sides of 31 December

**{SPAN}. Signal close → 31 December close / 31 December close → stated NYMEX close.** Use the final NYMEX mark on or before 31 December. A signal already on that mark has a zero first leg. Crude returns rebase at each leg start. Medians (n) on crossing dates only, including all eligible dates for comparison. A blank affects only its own leg. All D0 spans are within one year after roll exclusions. +5 is background, not caused by the event. [Every paired path and endpoint](t07_turn.csv)

{legs}

## Roll and data conventions

- Hold one barrel through each interval, switching at the outgoing close. At a switch subtract the incoming contract’s prior quote from today’s prompt. Sum those same-contract dollar moves, then scale by entry prompt for crude percentages. WTI returns starting at a nonpositive price stay blank. The crack is the dollar change in 42 × HO less WTI with each leg rolled separately. The two prompts need not share a delivery month.
- HO uses the final NYMEX date of the month. The CL proxy counts back three NYMEX sessions from the 25th or the preceding session when shut. Brent uses [D08’s archived roll calendar and dated CO strip](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t05_inputs.py). Historical dates are proxies, including July 2023–December 2025 month-end marks, penultimate in December. Unadjusted front closes feed the prior state. WTI and crack momentum and volatility use dollar changes to accommodate signed levels. CFTC disaggregated managed money is available for each future, with NYMEX Brent as the positioning proxy. No dedicated crack series is used.
- 1998–2004 NYMEX uses EIA’s archived May 2026 workbook. All 249 HO and WTI closes in 2000 are present. The 1998–2006 panel matches all 2,246 EIA dates. The 13 remaining raw Yahoo blanks on SPX-open dates fall outside that NYMEX calendar. HO has three decimals unless a named front confirms the EIA value within rounding and gives a fourth decimal. Through 2004 Brent uses the calendar-matched archive in D08. From Jan 2005 to 8 Sep 2026 use the paired daily generic archive. A dated HO close fills 2 Jan 2007, corroborated by same-delivery volume. Trading range and volume corroborate the repeated Brent close on 26 Sep 2014. From 9 Sep use D11 prompt prices and dated contracts for the calendar spreads and switches. [Shared receipts](market_sources.csv) · [Construction and assertions](t07_inputs.py)
"""
    (CODE/'t07_windows.md').write_text(text)


def materials(q, stats, prior):
    d = q.loc[END]
    r = stats.loc[DIESEL,'All','Brent',2]
    r1 = stats.loc[DIESEL,'All','Brent',1]
    back = stats.loc[DIESEL,'Back','Brent',2]
    rest = stats.loc[DIESEL,'Flat/contango','Brent',2]
    state = prior['Brent']
    state_line = []
    for word, mask in [('gain',state.w.gt(0)),('loss',state.w.lt(0))]:
        v = state.loc[mask,'+2']
        state_line.append(f"{count(v[state.group.eq(DIESEL)])} vs {count(v)} after a {word}")
    compare = ' and '.join(state_line)
    md = f"""## 7. Heating oil fell while Brent rose

**23 → 24 Dec 2026, named prompt closes.** Heating oil {fmt(d.ho_move)}%, Brent {fmt(d.Brent_0)}%, WTI {fmt(d.WTI_0)}% and the crack {fmt(d.Crack_0)} USD/bbl. Brent M1−M2 was +${d.spread:.2f}/bbl. In backwardation, Brent finished below the signal close two NYMEX sessions later in **{fraction(back)}** cases vs {fraction(back,base=True)} comparable dates. Its median was {fmt(back['median'])}% vs {fmt(back.base_median)}%. In flat markets or contango it fell in {fraction(rest)} vs {fraction(rest,base=True)}.

**{SPAN} · medians and n.** {CLOCK} Diesel led when HO fell ≥3.5% and Brent fell less than half as much, stayed flat or rose. The joint group uses the same HO cut with Brent down at least half as much. Crude only means Brent down ≥3.5% with HO flat or higher. Crack = 42 × HO less WTI. First marks after switches are excluded at D0 and later rolls use same-contract changes.

{short_table(q)}

**Prior five Brent sessions through D−1.** Brent rose {fmt(state.at[END,'w'],signed=False)}% through 23 Dec. From a diesel-led close to +2, Brent fell in {compare}. Consecutive signals can overlap. The 24 Dec signal has no forward closes yet.

[Curve splits and 31 Dec legs](code/t07_windows.md) · [Prior states and five nearest](code/t07_states.md) · [Signal and roll ledger](code/t07_screen.csv)

![Brent declines from the shock close to the next one and two NYMEX closes](charts/t07.png)
"""
    (WORK/'t07.md').write_text(md)
    item = dict(topic='Diesel leading crude down',
                headline=(f"Brent fell in {fraction(r1)} by the first NYMEX close after a diesel-led decline "
                          f"and {fraction(r)} by the second, measured from the signal close. 24 Dec qualified."),
                n=int(r.n), base_rate=(f"{SPAN}. Brent lower from D0 close to +1 in {fraction(r1,True)} "
                                      f"and to +2 in {fraction(r,True)} comparable dates."),
                caveat=(f"In D0 backwardation as on 24 Dec, median Brent to +2 was {fmt(back['median'])}% "
                        f"({int(back.n)}) vs {fmt(back.base_median)}% ({int(back.base_n):,}). "
                        "Dates overlap and older expiry dates are proxies."),
                assets=['HO','Brent','WTI','HO crack'], as_of=str(END.date()),
                why_rejected=(f"Heating oil fell {-d.ho_move:.2f}% while Brent rose {d.Brent_0:.2f}% on 24 Dec. Brent fell by the second close "
                              f"in {fraction(back)} backwardated cases vs {fraction(back,True)} overall in backwardation."))
    (WORK/'t07.json').write_text(json.dumps(item,indent=2,ensure_ascii=False)+'\n')
    bullet = (f"**Diesel led on 24 Dec.** From a diesel-led close to +2 NYMEX sessions in backwardation, "
              f"Brent fell in {fraction(back)} vs {fraction(back,True)} same-curve dates. "
              "The 24 Dec path is still open.")
    (WORK/'t07.bullet').write_text(bullet+'\n')


def main():
    x, co = panel()
    oil = screen(x)
    z = outcomes(oil)
    q = z[z.eligible]
    audit(oil,q,co)
    save_screen(z)
    summary_frame = summary(q)
    summary_frame.to_csv(CODE/'t07_summary.csv', index=False, float_format='%.10g')
    stats = summary_frame.set_index(['group','curve','asset','horizon'])
    prior = condition(q,oil,co)
    details(z,q,stats,turns(q,oil))
    materials(q,stats,prior)
    figure(stats)
    print(len(q), 'eligible sessions', q.group.value_counts().to_dict())


if __name__ == '__main__':
    main()
