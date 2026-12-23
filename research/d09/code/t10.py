"""Weak-currency communications. Run from research/d09 after the shared market build."""
import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CACHE, CODE, END
from t10_sources import acquire, remarks

BANKS = {
    'NZ': ('RBNZ', 'NZDUSD', 'AUDUSD'), 'AU': ('RBA', 'AUDUSD', 'NZDUSD'),
    'NO': ('Norges Bank', 'USDNOK', 'USDSEK'), 'SE': ('Riksbank', 'USDSEK', 'USDNOK'),
    'CA': ('BoC', 'USDCAD', 'AUDUSD'), 'KR': ('BoK', 'USDKRW', 'USDTWD'),
    'ID': ('BI', 'USDIDR', 'USDMYR')}
H = (5, 20, 60)
KEYS = [f'{s}+{h}' for s in ('USD', 'peer') for h in H]
WINDOW = ('Home currency appreciation (%) from first common mark on/after report D to the 5th, '
          '20th and 60th subsequent common marks versus USD then peer. Prior state in USD per home '
          'currency through the last common mark strictly before D. Base covers all Jan 2008–22 Dec 2026 '
          'starts preceded by a USD value within 2% of its trailing 504-mark low.')


def home(name):
    x = price(name)
    return 1 / x if name.startswith('USD') else x


def panel(cc, rates):
    bank, asset, peer = BANKS[cc]
    a = pd.concat([home(asset).rename('usd'), home(peer).rename('other')], axis=1).dropna()
    a['peer'] = a.usd / a.other
    z = states(asset, px=a.usd)
    z['distance_low_pct'] = (a.usd / a.usd.rolling(504).min() - 1) * 100
    z['low'] = a.usd.rolling(504).min()
    z['cc'] = cc
    z['bank'] = bank
    z['counter'] = peer.replace('USD','')
    z['fx'] = asset.replace('USD','')
    p = rates.loc[rates.REF_AREA == cc].set_index('TIME_PERIOD').OBS_VALUE.dropna().sort_index()
    assert p.index.is_unique and p.index[-1] <= END
    changes = p.diff().dropna()
    changes = changes.loc[changes.abs().ge(.01)]  # Discard sub-bp AU reporting noise.
    z['rate_date'] = p.index.to_series().reindex(a.index, method='ffill')
    z['last_change'] = changes.index.to_series().reindex(a.index, method='ffill')
    z['last_bp'] = 100 * changes.reindex(a.index, method='ffill')
    z['hiking'] = z.last_bp.gt(0) & z.last_change.ge(z.pre - pd.DateOffset(months=6))
    # The effective policy history ends shortly before the FX cutoff. Keep and disclose the age.
    z['policy_age'] = (z.pre - z.rate_date).dt.days
    tape = z.shift()
    tape['entry'] = a.index
    tape['open_usd'] = a.usd
    tape['open_peer'] = a.peer
    for h in H:
        tape[f'exit{h}'] = a.index.to_series().shift(-h)
        for side in ['usd', 'peer']:
            tape[f'end_{side}{h}'] = a[side].shift(-h)
            tape[f'{side if side == "peer" else "USD"}+{h}'] = (a[side].shift(-h) / a[side] - 1) * 100
    return tape.loc['2008':].copy(), z.iloc[-1]


def save(x, key):
    x.to_csv(CODE / f't10_{key}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def build(candidates):
    p = pd.read_csv(CACHE / 't10_policy.csv', parse_dates=['TIME_PERIOD'])
    all_days, screened, groups = [], [], []
    for cc, (bank, _, _) in BANKS.items():
        tape, target = panel(cc, p)
        events = candidates.loc[candidates.cc.eq(cc)].copy()
        dates = tape.index.searchsorted(events.event)
        events['entry'] = tape.index[dates]
        events = events.merge(tape.reset_index(drop=True), on=['cc','entry'], validate='many_to_one')
        assert (events.pre < events.event).all() and (events.entry >= events.event).all()
        assert events.entry.is_unique
        events['qualifies'] = events.distance_low_pct <= 2
        screened.append(events)
        events = events[events.qualifies].copy()
        base = tape[tape.distance_low_pct.le(2)].copy()
        assert base.policy_age.max() <= 14
        all_days.append(base)
        if len(events):
            events['context'] = bank + ' · ' + events.hiking.map({True:'hiking',False:'other'})
            groups.append((events,base,target,bank))
    dated = pd.concat(screened, ignore_index=True).sort_values(['event','bank'])
    save(dated[['bank','event','source','locator','published','reason','pre','level','low',
                'distance_low_pct','qualifies','entry','rate_date','last_change','last_bp','hiking']], 'remarks')
    base = pd.concat(all_days, ignore_index=True)
    events = pd.concat([e for e,*_ in groups], ignore_index=True).sort_values(['event','bank'])
    reference, = [row for _,row in events.iterrows() if row.locator.endswith('16awhx4')]
    # The remark on 21 December anchors the question. Compare ranks across
    # contracts, never raw contract counts of different size across currencies.
    reference = reference.copy()
    reference[['net','change']] = np.nan
    assert events.loc[events['peer+60'].notna(), 'exit60'].max() <= reference.pre
    record('10','Home FX',events,reference,KEYS,WINDOW + ' Reference is Breman’s 21 Dec 2026 '
           'remark. The pooled distance uses the position percentile only. See the bank rows for '
           'net contracts and weekly changes.', label='All banks · NZD reference',base=base)
    for e,b,target,bank in groups:
        record('10',target.fx+'USD',e,target,KEYS,WINDOW + f' Peer is {target.counter}. '
               'Reference is the last available close.', label=f'{bank} · {target.fx}',base=b)
    return events,base


def summaries(e,b):
    rows = []
    for label, attr, val in [('All','cc',None),('Hiking','hiking',True),('Other','hiking',False),
                             ('5d up','w','up'),('5d down','w','down'),
                             *((v[0],'cc',k) for k,v in BANKS.items())]:
        def select(x):
            if val is None:
                return x
            if attr == 'w':
                return x[x.w.gt(0) if val == 'up' else x.w.lt(0)]
            return x[x[attr] == val]
        for k in KEYS:
            y = select(e)[k].dropna()
            z = select(b)[k].dropna()
            rows.append(dict(sample=label,outcome=k,median=y.median(),n=len(y),base_median=z.median(),
                             base_n=len(z),window=WINDOW + ' Same row filter applies to both columns.'))
    s = pd.DataFrame(rows)
    save(s,'summary')
    return s.set_index(['sample','outcome'])


def render(s):
    fig, ax = chart('Weak currency remarks and subsequent FX moves',
                    'Median home appreciation (%) from report mark D to +5, +20 and +60 common marks. Labels give n.', 4.25)
    xx = np.arange(6, dtype=float)
    xx[3:] += .5
    ax.axhline(0, color=GREY, lw=.9)
    values = []
    for i, (label, base, colour) in enumerate([
            ('Hiking', False, TEAL), ('Hiking', True, '#a4cdca'),
            ('Other', False, BRICK), ('Other', True, '#e0bbb1')]):
        ys = [s.loc[(label,k),'base_median' if base else 'median'] for k in KEYS]
        ns = [s.loc[(label,k),'base_n' if base else 'n'] for k in KEYS]
        values.extend(ys)
        bars = ax.bar(xx+(i-1.5)*.21, ys, .195, color=colour,
                      label=label + (' · all near-low days' if base else ' · remarks'))
        ax.bar_label(bars, labels=[str(int(n)) for n in ns], padding=3, color=NAVY, fontsize=7.4)
    ax.set_xticks(xx, [k.replace('+',' +') for k in KEYS])
    ax.set_ylabel('%')
    spread = max(values)-min(values)
    ax.set_ylim(min(values)-.19*spread,max(values)+.34*spread)
    ax.legend(ncol=4, loc='upper center', fontsize=8.6)
    finish(fig,'10','D is the first common mark on or after the report. Base uses all matching bank-days within 2% of a 504-mark low before D. '
           '2008–22 Dec 2026. Hiking means the last effective change in six months was up. Overlaps remain.')


def paired(r):
    return f"{fmt(r['median'])} ({int(r.n)}) / {fmt(r.base_median)} ({int(r.base_n)})"


def compare(s):
    rows = []
    for key in ['All','Hiking','Other','5d up','5d down']:
        rows.append([key] + [paired(s.loc[(key,k)]) for k in KEYS])
    return table(['Setup','USD +5','USD +20','USD +60','Peer +5','Peer +20','Peer +60'],rows)


def report(e,s):
    render(s)
    r = s.loc[('Hiking','peer+20')]
    y = s.loc[('Other','peer+20')]
    all_peers = s.loc[('All','peer+20')]
    ref = e.loc[e.locator.str.endswith('16awhx4')].iloc[0]
    n_id = int(s.loc[('BI','peer+20'),'n'])
    counts = ', '.join(f"{bank} {int(s.loc[(bank,'USD+20'),'n'])}" for bank,_,_ in BANKS.values())
    title = 'Central banks flagging currency weakness near a two-year low'
    headline = (f"When the last rate move in six months was up, median home FX vs peers was {fmt(r['median'])}% from the "
                "first common mark on/after the report to 20 shared marks later.")
    caveat = (f"BI contributed {n_id} of {int(all_peers.n)} completed +20 windows. Comments overlap and "
              "often accompany decisions or intervention.")
    body = f"""**{headline}** That covers {int(r.n)} remarks against {fmt(r.base_median)}% for all comparable dates (n={int(r.base_n)}). In the other policy group the median was {fmt(y['median'])}% (n={int(y.n)}) vs {fmt(y.base_median)}% (n={int(y.base_n)}). {caveat}

Median home gain in %, remark (n) / all near-low bank-days in that row (n). D is the first common mark on or after the statement, speech or dated news report, then +5, +20 and +60 shared marks. The preceding common close must be within 2% of the trailing 504-close low in USD per unit of home FX. Hiking means the last effective move in six months through that pre-close was up. The 5d split measures home FX vs USD through that pre-close.

{compare(s)}

Breman’s 22 Dec NZ comment reached the archive on 21 Dec at 15:50 NY. NZD closed {ref.distance_low_pct:.2f}% above its low on 18 Dec. Leveraged funds were at the {ref.pctile:.0f}th percentile of their three-year NZD net on the report available then. That report’s +5 outcome is pending. The +20 counts were {counts}. Peers were NZD↔AUD, NOK↔SEK, CAD vs AUD, KRW vs TWD and IDR vs MYR.

[Remarks and price screen](code/t10_remarks.csv) · [By bank and horizon](code/t10_summary.csv) · [Sources](code/t10_sources.csv). This hand-coded sample since 2008 includes adverse price pressure, policy constraints and explicit FX defence. Some dates lack intraday times. Quotes use NY closes for AUD, NZD and CAD, ECB fixes for IDR, and H.10 noon or NY closes for the other pairs. The latest BIS policy observation before the NZ remark was {ref.rate_date:%d %b}, {int(ref.policy_age)} days behind the pre-close."""
    base = (f"{fmt(r.base_median)}% median vs peer on all near-low days while hiking "
            f"(n={int(r.base_n)}), same D to +20.")
    reject = (f"The peer rebound during hiking cycles disappears when all remarks are pooled. "
              f"Median home FX vs peers from the first common mark on or after the report to +20 was "
              f"{fmt(all_peers['median'])}% (n={int(all_peers.n)}) against {fmt(all_peers.base_median)}% "
              f"on all near-low days (n={int(all_peers.base_n)}).")
    publish('10',title,body,headline,int(r.n),caveat,['NZD','AUD','NOK','SEK','CAD','KRW','IDR','USD','TWD','MYR'],
            wanted=['A complete time-stamped transcript archive for all seven banks, including unscheduled comments.'],
            base_rate=base,why_rejected=reject)


if __name__ == '__main__':
    acquire()
    events, base = build(remarks())
    report(events,summaries(events,base))
