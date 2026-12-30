"""02. Leveraged e-mini positions, reported spreading and three event clocks."""
import csv
from hashlib import sha256
from io import TextIOWrapper
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish,
                    record, states, table)
from sources import CACHE, CODE, END, OUTPUT, verify
import tff  # C12 parser loaded via common

TITLE = 'S&P e-mini positioning and open interest'
HORIZONS = (5, 20, 60)
CLOCKS = {'P': 'position date', 'R': 'public close', 'T': 'next close'}
LABELS = ['SPX up · OI fell', 'SPX up · OI rose', 'SPX down · OI fell', 'SPX down · OI rose']
SERIES = '13874A'
EARLY = pd.Timestamp('2026-12-14')
FINAL = pd.Timestamp('2026-12-16')
PREV = pd.Timestamp('2026-12-08')


def save(x, key):
    x.to_csv(CODE / f't02_{key}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def contracts():
    """Rebuild OI from each side, counting each reported spread once."""
    receipts = pd.read_csv(CODE / 'market_sources.csv').set_index('file')
    fields = {'dealer': 'Dealer', 'am': 'Asset_Mgr', 'lf': 'Lev_Money', 'other': 'Other_Rept',
              'non': 'NonRept'}
    rows = {}
    for path in [CACHE / 'back.zip', *sorted(CACHE.glob('tff*.zip'))]:
        assert sha256(path.read_bytes()).hexdigest() == receipts.at[path.name, 'sha256']
        with ZipFile(path) as zipf:
            member, = zipf.namelist()
            with TextIOWrapper(zipf.open(member), encoding='latin1') as f:
                for r in csv.DictReader(f):
                    if r['CFTC_Contract_Market_Code'].strip() != SERIES:
                        continue
                    date = pd.to_datetime(r['As_of_Date_In_Form_YYMMDD'].strip(), format='%y%m%d')
                    if (path.name == 'back.zip') != (date < pd.Timestamp(tff.FIRST)):
                        continue
                    assert r['FutOnly_or_Combined'].strip() == 'FutOnly' and date not in rows
                    row = {'oi': tff.integer(r['Open_Interest_All'])}
                    for who, prefix in fields.items():
                        for side in ('Long', 'Short', 'Spread'):
                            if who != 'non' or side != 'Spread':
                                col = f'{prefix}_Positions_{side}_All'
                                row[f'{who}_{side.lower()}'] = tff.integer(r[col])
                    rows[date] = row
    a = pd.DataFrame.from_dict(rows, orient='index').sort_index()
    a.index.name = 'position'
    assert len(a) == 1072 and a.index.max() == FINAL
    a['spread'] = a.filter(regex='_spread$').sum(axis=1)
    a['residual'] = a.oi - a.spread
    for key in ('long', 'short'):
        assert (a.filter(regex=f'_{key}$').sum(axis=1) == a.residual).all()
    a['es_net'] = a.lf_long - a.lf_short
    # Check all 14 TFF fields in the latest weekly text against the annual archive.
    report = CACHE / 'financial_lf121626.htm'
    assert sha256(report.read_bytes()).hexdigest() == receipts.at[report.name, 'sha256']
    segment = report.read_text(encoding='latin1').split('CFTC Code #' + SERIES, 1)[1]
    fields = [int(v.replace(',', '')) for v in re.findall(r'[0-9,]+', segment.split('Changes from:')[0])]
    assert fields == a.loc[FINAL].iloc[:15].tolist()
    save(a.loc[[PREV, EARLY, FINAL]].reset_index(), 'legs')
    return a


def screens(a, spx):
    p = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'],
                    dtype={'contract': str})
    p = p[p.asset.eq('SPX')].set_index('report').sort_index()
    assert p.contract.eq(SERIES).all() and p.index.is_unique
    p = p.rename(columns={'released': 'disclosed', 'rank_n': 'n3', 'pctile': 'rank3'})
    assert (p.index < p.disclosed).all() and p.disclosed.is_monotonic_increasing
    for field, key in [('long', 'lf_long'), ('short', 'lf_short'), ('net', 'es_net'), ('oi', 'oi')]:
        assert p[field].equals(a.loc[p.index, key])
    # Use the official C12 pluggable release calendar and effective dates for ranking.
    # The 14 Dec release stays visible until 16 Dec positions are published on the 18th.
    d = a.join(p[['disclosed', 'n3', 'rank3', 'z3']])
    assert d.z3.count() == 839 and d.loc[d.z3.notna(), 'n3'].eq(157).all()
    assert d.index[d.z3.notna()][0] == pd.Timestamp('2010-11-30')
    d['spx'] = spx
    d['es'] = price('ES')
    d['net_oi'] = d.es_net / d.oi
    d['net_residual'] = d.es_net / d.residual
    weekly = d.drop(index=EARLY)
    out = []
    for date, r in d[d.z3 > 2].iterrows():
        panel = d if date == EARLY else weekly
        i = panel.index.get_loc(date)
        prior, month = panel.iloc[i-1], panel.iloc[i-4]
        z = panel[(panel.index > date - pd.DateOffset(years=3)) & (panel.index <= date)]
        assert len(z) == r.n3 and (z.disclosed.dropna() <= r.disclosed).all()
        def score(k):
            return (r[k] - z[k].mean()) / z[k].std()
        assert np.isclose(score('es_net'), r.z3)
        assert r.es_net - prior.es_net == p.at[date, 'change']
        if date in (EARLY, FINAL):
            assert prior.name == PREV
        assert prior.spx != r.spx and r.oi != prior.oi
        assert (date - prior.name).days in (6, 7, 8)
        new = dict(position=date, disclosed=r.disclosed, age_days=(r.disclosed-date).days,
                   previous=prior.name, fourth_prior=month.name, z3=r.z3, n3=int(r.n3),
                   rank3=r.rank3, net_oi_z=score('net_oi'), net_residual_z=score('net_residual'),
                   long_z=score('lf_long'), short_z=score('lf_short'),
                   mean_net=z.es_net.mean(), sd_net=z.es_net.std(), es_net=r.es_net,
                   initial=not (prior.z3 > 2), live=date in (EARLY, FINAL),
                   quarterly=(date.month % 3 == 0 and 8 <= date.day <= 21),
                   group=LABELS[2*int(r.spx < prior.spx) + int(r.oi > prior.oi)],
                   spx=r.spx, prior_spx=prior.spx, spx_move=100*(r.spx/prior.spx-1),
                   es_move=100*(r.es/prior.es-1), oi_move=100*(r.oi/prior.oi-1),
                   month_spx=100*(r.spx/month.spx-1), month_oi=100*(r.oi/month.oi-1))
        for k in ('oi', 'lf_long', 'lf_short', 'es_net', 'spread', 'residual', 'lf_spread'):
            new[k] = r[k]
            new['chg_' + k] = r[k] - prior[k]
        out.append(new)
    f = pd.DataFrame(out).set_index('position')
    assert len(f) == 34 and f.live.sum() == 2
    assert f[f.live].group.eq(LABELS[-1]).all() and f.fourth_prior.at[FINAL] == pd.Timestamp('2026-11-17')
    assert f.loc[~f.live, 'initial'].sum() == 15
    assert f.loc[[EARLY, FINAL]].previous.eq(PREV).all()
    assert f.loc[[EARLY, FINAL]].disclosed.tolist() == [FINAL, pd.Timestamp('2026-12-18')]
    assert f.index.difference(spx.index).empty
    # Good Friday 2018 has no US cash close. The first close accepting the release is Monday.
    idx = spx.index.searchsorted(f.disclosed)
    f['R'] = spx.index[idx]
    f['T'] = spx.index[idx+1]
    f['P'] = f.index
    assert f.R.is_unique and f.R.iloc[-1] == pd.Timestamp('2026-12-18') and f['T'].iloc[-1] == END
    assert f.index[f.R.ne(f.disclosed)].tolist() == [pd.Timestamp('2018-03-27')]
    f['spx_to_public'] = 100*(spx.values[idx]/f.spx-1)
    f['spx_to_next'] = 100*(spx.values[idx+1]/f.spx-1)
    for h in [20, 60]:
        last, kept = -h, []
        for i in idx:
            eligible = i - last >= h
            kept.append(eligible)
            if eligible:
                last = i
        f[f'spaced{h}'] = kept
    return f, p


def windows(f, spx, vix):
    """Three different entry clocks. Don't pair an old position date with a new pre-state."""
    state = {a: states(a, px=x) for a, x in [('SPX', spx), ('VIX', vix)]}
    joint = f.copy()
    for clock in CLOCKS:
        days = pd.DatetimeIndex(f[clock])
        i = spx.index.get_indexer(days)
        assert i.min() > 0 and (i[:-2] + 60 < len(spx)).all() and i[-1] + 5 >= len(spx)
        joint[f'{clock}_pre'] = spx.index[i-1]
        for h in HORIZONS:
            joint[f'{clock}_exit{h}'] = spx.index.to_series().shift(-h).iloc[i].to_numpy()
        for asset, x in [('SPX', spx), ('VIX', vix)]:
            st = state[asset].iloc[i-1].copy()
            st.index = f.index
            st = st.join(f[['disclosed', 'group', 'spx_move', 'oi_move', 'es_net', 'z3']])
            st['position'] = st.index
            st['entry'] = st['event'] = days
            st['entry_level'] = x.values[i]
            st['context'] = [f'{date:%d %b %y} position · {seg}' for date, seg in zip(f.index, f.group)]
            assert (st.pre < st.entry).all()
            if clock == 'R':
                assert (st.released.isna() | (st.released < st.disclosed)).all()
                assert (st.entry >= st.disclosed).all()
            if clock == 'T':
                assert (st.released.isna() | (st.released <= st.pre)).all()
            is_spx = asset == 'SPX'
            scale = '%' if is_spx else 'points'
            code = f'{asset}_{clock}'
            joint[code] = st.entry_level
            joint[f'{code}_y5'] = st.y5
            joint[f'{code}_w'] = st.w
            joint[f'{code}_ma200'] = st.ma200
            joint[f'{code}_ma50'] = st.ma50
            labels = []
            for h in HORIZONS:
                result = 100*(x.shift(-h)/x-1) if is_spx else x.shift(-h)-x
                name = f'+{h}'
                labels.append(name)
                st[f'exit{h}'] = joint[f'{clock}_exit{h}']
                st[name] = result.iloc[i].to_numpy()
                joint[f'{code}_{h}'] = st[name]
            joint[f'{code}_adverse20'] = [
                (min(0, 100 * (x.iloc[j+1:j+21].min()/x.iloc[j]-1)) if is_spx
                 else max(0, x.iloc[j+1:j+21].max()-x.iloc[j])) if j+20 < len(x) else np.nan
                for j in i]
            # The superseded Monday position has one completed P+5 outcome.
            assert st.loc[f.live, labels].notna().sum().sum() == int(clock == "P")
            assert st.loc[~f.live, labels].notna().all().all()
            anchor = {'P': 'CFTC position date close, historical only. The figure was still private then.',
                      'R': 'First cash close on or after CFTC publication, assuming release before the close.',
                      'T': 'First cash close strictly after the public session R.'}[clock]
            window = (f'{anchor} {asset} in {scale} from that close to 5, 20 and 60 SPX sessions later. '
                      f'State ends one common session before entry. The reference is the 16 Dec 2026 '
                      f'report released 18 Dec. OI and SPX direction compare the two weekly position dates.')
            record('02', asset, st.loc[~f.live], st.loc[FINAL], labels, window,
                   label=f'{asset} · {clock} · {CLOCKS[clock]}', k=7)
    historical = joint[~joint.live]
    both = historical[(historical.SPX_R_ma50 == 0) & (historical.SPX_R_ma200 == 0)]
    assert len(both) == 4 and both.SPX_R_w.lt(0).all()
    assert joint.at[FINAL, 'SPX_R_w'] > 0 and not joint.loc[FINAL, ['SPX_R_ma50', 'SPX_R_ma200']].any()
    compare = historical[(historical.group == LABELS[-1]) &
                         (historical.spx_to_public >= joint.at[FINAL, 'spx_to_public'])]
    assert compare.index.tolist() == [pd.Timestamp('2014-12-16')]
    assert joint.loc[[EARLY, FINAL], 'SPX_R_y5'].tolist() == [-16, 3]
    save(joint.reset_index(), 'reports')
    return joint, state


def groups(d):
    """Masks refer to distinct questions and can overlap."""
    same = d.group.eq(LABELS[-1])
    rise = d.spx_move > 0
    signals = [
        ('All', pd.Series(True, index=d.index)), ('First in run', d.initial),
        ('Spaced 20', d.spaced20), ('Spaced 60', d.spaced60),
        ('Lag ≤7 days', d.age_days <= 7), ('Net short', d.es_net < 0), ('Net long', d.es_net > 0),
        ('OI fell', d.oi_move < 0), ('OI rose', d.oi_move > 0),
        *[(label, d.group == label) for label in LABELS],
        ('SPX up · residual fell', rise & (d.chg_residual < 0)),
        ('SPX up · residual rose', rise & (d.chg_residual > 0)),
        ('SPX up · LF shorts fell', rise & (d.chg_lf_short < 0)),
        ('SPX up · LF longs rose', rise & (d.chg_lf_long > 0)),
        ('SPX up · covering led', rise & (d.chg_es_net > 0) & (-d.chg_lf_short > d.chg_lf_long)),
        ('SPX up · buying led', rise & (d.chg_es_net > 0) & (-d.chg_lf_short < d.chg_lf_long)),
        ('SPX up · net fell', rise & (d.chg_es_net < 0)),
        ('ES up · OI fell', (d.es_move > 0) & (d.oi_move < 0)),
        ('ES up · OI rose', (d.es_move > 0) & (d.oi_move > 0)),
        ('Month SPX up · OI fell', (d.month_spx > 0) & (d.month_oi < 0)),
        ('Month SPX up · OI rose', (d.month_spx > 0) & (d.month_oi > 0)),
        ('Same · net short', same & (d.es_net < 0)), ('Same · net long', same & (d.es_net > 0)),
        ('Same · rebounded to R', same & (d.spx_to_public > 0)),
        ('Same · pre-quarterly', same & d.quarterly),
        ('Same · other dates', same & ~d.quarterly), ('Same · first in run', same & d.initial),
        ('Same · rising residual', same & (d.chg_residual > 0))]
    for prefix, valid in [('All', pd.Series(True, index=d.index)), ('First', d.initial),
                           ('Spaced', d.spaced20)]:
        for key, rate in [('2y up', d.SPX_R_y5 > 0), ('2y flat/down', d.SPX_R_y5 <= 0)]:
            signals.append((f'{prefix} · {key}', valid & rate))
    return signals


def aggregate(z):
    d = z[~z.live]
    out = []
    for name, select in groups(d):
        data = d.loc[select]
        for clock in CLOCKS:
            row = dict(group=name, origin=clock, n=len(data), oi_up=(data.chg_oi > 0).sum(),
                       residual_up=(data.chg_residual > 0).sum(), long_up=(data.chg_lf_long > 0).sum(),
                       shorts_down=(data.chg_lf_short < 0).sum(), net_up=(data.chg_es_net > 0).sum())
            for a in ('SPX', 'VIX'):
                for h in HORIZONS:
                    values = data[f'{a}_{clock}_{h}']
                    assert len(values) == values.count()
                    k = f'{a}_{h}'
                    row[k] = values.median()
                    row[k+'_up'] = (values > 0).sum()
                    row[k+'_down'] = (values < 0).sum()
                    row[k+'_min'] = values.min()
                    row[k+'_max'] = values.max()
                row[f'{a}_excursion20'] = data[f'{a}_{clock}_adverse20'].median()
            out.append(row)
    summary = pd.DataFrame(out)
    save(summary, 'summary')
    return summary.set_index(['group', 'origin'], verify_integrity=True)

def comparison(p, d, state):
    """Ordinary weekly releases between the first and last completed high observations."""
    eligible = p.disclosed.between(d.R.min(), d.R.max()) & p.z3.le(2)
    z = p[eligible]
    spx, vix = state['SPX'], state['VIX']
    i = spx.index.searchsorted(z.disclosed)
    assert len(i) == len(set(i)) and set(spx.index[i]).isdisjoint(d.R)
    out = pd.DataFrame(dict(position=z.index, disclosed=z.disclosed.values, z3=z.z3.values,
                            pre=spx.index[i-1], y5=spx.y5.values[i-1],
                            start=spx.index[i], exit20=spx.index[i+20],
                            SPX_20=100*(spx.level.values[i+20]/spx.level.values[i]-1),
                            VIX_20=vix.level.values[i+20]-vix.level.values[i]))
    assert out.notna().all().all() and len(out) == 449
    save(out, 'ordinary')
    return out


def graph(q, raw, g):
    last = q.loc[FINAL]
    fig, ax = chart('Reported spreads explain most of the e-mini OI increase',
                    f'8–16 Dec 2026   ·   SPX fell {abs(last.spx_move):.2f}% into the report date, then rose {last.spx_to_next:.2f}% by 21 Dec',
                    height=4.95)
    ax.set_position([.112, .204, .327, .488])
    b = fig.add_axes([.598, .204, .343, .488])
    ax.grid(False)
    ax.grid(axis='x')
    segments = raw.loc[[PREV, EARLY, FINAL], ['spread', 'residual']].diff().iloc[1:] / 1000
    segments.loc['all'] = [last.chg_spread/1000, last.chg_residual/1000]
    for j, (_, a) in enumerate(segments.iterrows()):
        y = [2, 1, 0][j]
        ax.barh(y, a.spread, height=.52, color=TEAL)
        ax.barh(y, a.residual, height=.52, left=a.spread, color=NAVY)
        ax.text(a.spread/2, y, f'{a.spread:.0f}', ha='center', va='center',
                color='white', size=9, weight='bold')
        if a.residual > 50:
            ax.text(a.spread+a.residual/2, y, f'{a.residual:.0f}', ha='center', va='center',
                    color='white', size=9, weight='bold')
        else:
            ax.text(a.sum()+8, y, f'{a.residual:.0f}', ha='left', va='center',
                    color=NAVY, size=9, weight='bold')
    ax.set(yticks=[2, 1, 0], yticklabels=['8–14 Dec', '14–16 Dec', '8–16 Dec'],
           xlim=(-3, 515), xticks=[0, 100, 200, 300, 400, 500], ylim=(-.55, 2.5))
    ax.axhline(.5, color='#ccd8db', lw=1)
    ax.set_title('Change in OI, thousands', pad=33, fontsize=11)
    ax.text(0, 1.073, '■  Reported spreads', transform=ax.transAxes, fontsize=9, color=TEAL)
    ax.text(.61, 1.073, '■  Residual', transform=ax.transAxes, fontsize=9, color=NAVY)
    b.set_title('SPX return over 20 closes', pad=33, fontsize=11)
    b.text(0, 1.073, 'From the public close   ·   Bars mark medians', transform=b.transAxes,
           color=GREY, fontsize=8.7)
    b.grid(axis='x')
    b.axvline(0, color='#8a9cad', linewidth=1)
    d = q[~q.live]
    rows = [('SPX up\nOI fell', LABELS[0], d.group == LABELS[0]),
            ('SPX up\nOI rose', LABELS[1], d.group == LABELS[1]),
            ('SPX down\nOI fell', LABELS[2], d.group == LABELS[2]),
            ('SPX down\nOI rose', LABELS[3], d.group == LABELS[3])]
    names = []
    for j, (label, key, mask) in enumerate(rows):
        y = 3-j
        x = d.loc[mask, 'SPX_R_20'].sort_values()
        m = g.loc[(key, 'R'), 'SPX_20']
        # Row offsets only separate neighboring dots.
        yy = y + np.array([0, .18, -.18, .09, -.09] * 4)[:len(x)]
        if j == 3:
            b.axhspan(-.48, .48, color='#edf4f3', zorder=-2)
        b.scatter(x, yy, color=TEAL if j == 3 else GREY, s=25, edgecolor='white', lw=.6, zorder=3)
        b.plot([m, m], [y-.32, y+.32], lw=2.4, color=NAVY, zorder=2)
        b.text(1.01, y, fmt(m), transform=b.get_yaxis_transform(), fontsize=9,
               va='center', color=NAVY, weight='bold')
        names.append(label + f' ({len(x)})')
    b.set(yticks=[3, 2, 1, 0], yticklabels=names, xlim=(-8, 10), xticks=[-8, -4, 0, 4, 8],
          xticklabels=['−8%', '−4%', '0%', '+4%', '+8%'], ylim=(-.55, 3.5))
    b.tick_params(axis='y', labelsize=8.5)
    finish(fig, '02', 'CFTC futures-only 13874A and Yahoo SPX. Each dot is one z > 2 report, 2012–22. '
           'SPX and OI signs compare weekly position dates. Shaded row matches 16 Dec. '
           'Spreads include all four reporting groups. Windows can overlap.')


def line(g, name, clock='R', label=None):
    a = g.loc[(name, clock)]
    return [label or name, int(a.n)] + [
        ' / '.join(fmt(a[f'{asset}_{h}']) for h in HORIZONS) for asset in ('SPX', 'VIX')
    ] + [f'{int(a.SPX_20_up)}/{int(a.n)}']


def matrix(g, labels, clock='R'):
    return table(['Price and OI or filter', 'n', 'SPX %', 'VIX points', 'SPX up at +20'],
                 [line(g, k, clock) for k in labels])


def note(q, st, g, raw, ordinary):
    f, old = q.loc[FINAL], q.loc[EARLY]
    today, fear = st['SPX'].loc[END], st['VIX'].loc[END]
    a = raw.loc[[PREV, EARLY, FINAL]]
    header = ['Date', 'LF longs', 'LF shorts', 'LF net', 'OI', 'Spreading', 'Residual', 'SPX']
    rows = []
    for k, v in a.iterrows():
        rows.append([k.strftime('%d %b'), *[f'{v[key]:,}' for key in
                     ['lf_long', 'lf_short', 'es_net', 'oi', 'spread', 'residual']],
                     f'{st["SPX"].at[k,"level"]:,.2f}'])
    share = 100*f.chg_spread/f.chg_oi
    another = a.loc[FINAL]-a.loc[EARLY]
    body = [
        '# 02 · E-mini positioning and the timing of the rally',
        '[Scan](../stands_out.md) · [Position legs](t02_legs.csv) · [All reports and endpoints](t02_reports.csv) · '
        '[Split counts and ranges](t02_summary.csv) · [Pre-event states and nearest setups](t02_states.md) · '
        '[Common receipts](market_sources.csv)',
        '## Which positions were observable by Monday',
        f'**The rebound is newer than the CFTC positions.** On 21 Dec 2026 SPX closed at {today.level:,.2f} '
        f'and VIX at {fear.level:.2f}. From 8 to 16 Dec SPX moved {fmt(f.spx_move)}% and the ES nearby '
        f'{fmt(f.es_move)}%. SPX rose {f.spx_to_public:.2f}% from the 16 Dec close to the 18 Dec '
        f'publication close and {f.spx_to_next:.2f}% through 21 Dec. The report cannot tell us who '
        'bought that move.',
        'December 2026 closes and CFTC futures-only counts. LF means leveraged funds. '
        'Spreading sums the dealer, asset manager, leveraged and other reportable columns.',
        table(header, rows),
        f'- **Weekly comparison.** From 8 to 16 Dec, longs rose {f.chg_lf_long:,}, shorts rose '
        f'{f.chg_lf_short:,} and net rose {f.chg_es_net:,}. The 16 Dec net of {f.es_net:,} '
        f'was {f.z3:+.2f} sample SD above its three-year mean ({f.mean_net:,.0f} contracts, '
        f'SD {f.sd_net:,.0f}, n={int(f.n3)}). Outright longs were {f.long_z:+.2f} SD and '
        f'shorts {f.short_z:+.2f}. Net as a share of OI also screened high ({f.net_oi_z:+.2f} SD).\n'
        f'- **Two releases.** Monday 14 Dec positions were published on Wednesday 16 Dec '
        f'(z {old.z3:+.2f}). For the new weekly rank, Wednesday 16 Dec supersedes Monday only '
        'upon Friday publication. The [weekly statement](https://www.cftc.gov/sites/default/files/files/'
        f'dea/cotarchives/2026/futures/financial_lf121626.htm) compares 14 to 16 Dec. Over those two days '
        f'longs rose {another.lf_long:,} but shorts rose {another.lf_short:,}. Net fell '
        f'{abs(another.es_net):,}. From the Monday position close to its fifth subsequent cash close on '
        f'21 Dec SPX moved {fmt(old.SPX_P_5)}% and VIX {fmt(old.VIX_P_5)} points. This partial '
        'observation stays outside the completed comparisons.\n'
        f'- **Quarterly roll.** From 8 to 16 Dec, reported spreads rose {f.chg_spread:,}, equivalent to '
        f'{share:.1f}% of the {f.chg_oi:,} rise in OI. Leveraged spreading accounted for '
        f'{f.chg_lf_spread:,} of that. The residual rose {f.chg_residual:,}. OI less reported spreads '
        'equals reported outright longs plus nonreportable longs, and independently the analogous short '
        'sum. Both identities hold for 1,072 reports from 13 Jun 2006. This isolates reported offsets, '
        'but gives no contract-month pairing or trade motive. Rolls can temporarily lift both sides.',
        '## What followed the high readings',
        'Take a rally as SPX rising close to close between consecutive weekly position dates. Measure '
        'all-month e-mini OI over exactly those dates. The cash index avoids the front-month price jump '
        'at a roll. The unadjusted ES alternative below classifies one marginal rally differently. '
        'A four-report change is a separate horizon. The screen includes all readings with leveraged net '
        'z strictly above +2. A high reading need not be a net long.',
        '**R is the first SPX close on or after publication.** Medians from R to 5 / 20 / 60 common '
        'SPX and VIX sessions later. VIX is in index points. The 32 completed observations span '
        '14 Dec 2012 through 25 Feb 2022 by R. No subsequent report crossed the threshold until '
        'the current December pair. “Same” means SPX down and OI up over the weekly position dates.',
        matrix(g, ['All', 'OI fell', 'OI rose', *LABELS, 'First in run', 'Spaced 20', 'Spaced 60',
                   'Lag ≤7 days', 'Net short', 'Net long', 'Same · net short', 'Same · net long',
                   'Same · rebounded to R', 'Same · pre-quarterly', 'Same · other dates',
                   'Same · first in run', 'Same · rising residual']),
        'A run starts after a weekly z at or below +2. Spaced rows take the first report and then '
        'the next R at least 20 or 60 cash sessions after the last retained R. Only horizons at or '
        'below the spacing avoid overlap. Pre-quarterly flags position dates on days 8–21 in March, '
        'June, September and December, a calendar proxy for roll activity. A rebound to R means '
        'SPX rose from the position close to R. The 2014 episode was the only one of the nine rebounds '
        'at least as large as the current +4.69% to publication.',
        '## Do the legs confirm the OI interpretation',
        'Same R to +5 / +20 / +60 medians. Except for the ES and month alternatives, these rows '
        'require SPX to rise between weekly reports. LF long additions and reductions in shorts '
        'can coexist. When net rises, the larger positive contribution determines which led.',
        matrix(g, ['SPX up · residual fell', 'SPX up · residual rose', 'SPX up · LF shorts fell',
                   'SPX up · LF longs rose', 'SPX up · covering led', 'SPX up · buying led',
                   'SPX up · net fell', 'ES up · OI fell', 'ES up · OI rose',
                   'Month SPX up · OI fell', 'Month SPX up · OI rose']),
        'Of four rising markets with OI down, three saw LF shorts fall. Only one saw short '
        'covering contribute more than added longs to a higher net. Of seven with OI up, four saw LF '
        'longs rise. Changes in aggregate OI are an unreliable way to infer changes in this group. '
        'The current four-report move from 17 Nov to 16 Dec was '
        f'{fmt(f.month_spx)}% SPX and {fmt(f.month_oi)}% OI.',
        '## Position date versus public entry',
        'P is the position-date close. Its returns include the publication lag and are unavailable '
        'as an entry based on these data. T is the first close strictly after R, matching Monday '
        '21 December for this update. For each start, measure 5 / 20 / 60 **additional** cash '
        'sessions. Medians below. Sign splits still use the prior and current weekly position dates.',
        table(['Clock and filter', 'n', 'SPX %', 'VIX points', 'SPX up at +20'],
              [line(g, name, clock, clock+' · '+name) for clock in ['P', 'R', 'T'] for name in
               ['All', *LABELS, 'Same · rebounded to R']]),
        '## Rates going into the release',
        'CMT changes over five observations through the cash close before R. From R to R+20, '
        'the excursion is the median of the worst SPX decline or largest VIX rise vs entry across '
        'those closes, floored at zero adverse movement. The two assets need not peak on the same day.',
    ]
    rows = []
    for which in ['All', 'First', 'Spaced']:
        for key in ['2y up', '2y flat/down']:
            name = which + ' · ' + key
            z = g.loc[(name, 'R')]
            rows.append([name, f'{int(z.SPX_20_up)}/{int(z.n)}', fmt(z.SPX_20), fmt(z.VIX_20),
                         fmt(z.SPX_excursion20), fmt(z.VIX_excursion20)])
    for up, key in [(True, '2y up'), (False, '2y flat/down')]:
        b = ordinary[ordinary.y5.gt(0) == up]
        rows.append(['z ≤2 · ' + key, f'{(b.SPX_20 > 0).sum()}/{len(b)}', fmt(b.SPX_20.median()),
                     fmt(b.VIX_20.median()), '—', '—'])
    body.extend([
        table(['Sample', 'SPX up', 'SPX %', 'VIX pts', 'SPX low %', 'VIX high pts'], rows),
        'First is the first report per run. Spaced uses 20 sessions. The [ordinary releases]'
        '(t02_ordinary.csv) also fall between 14 Dec 2012 and 25 Feb 2022. The two-year move '
        'already mattered in those weeks. Both groups include overlapping observations. The '
        'rate contrast can reflect the market regime.',
        'The distinction changed during the live week. For positions dated 14 Dec, the five CMT '
        f'intervals to 15 Dec gave {old.SPX_R_y5:+.0f} bp. For 16 Dec they gave {f.SPX_R_y5:+.0f} bp '
        f'through 17 Dec. The five intervals to 21 Dec gave {today.y5:+.0f} bp. On 17 Dec SPX was below '
        'both averages despite a positive prior week. None of the four completed releases below both '
        'averages had a positive week. The current mix has no close precedent on that joint filter.',
        '## Rebuild and limitations',
        '- CFTC TFF futures only, market 13874A, leveraged money long less short. Use the three '
        'calendar years ending at the observation, dropping the left boundary and including the '
        'current reading. The C12 release gate and historical backfill yield 839 scores with 157 '
        'reports each from positions dated 30 Nov 2010 to 16 Dec 2026, including both December '
        'updates. The [shared receipts](market_sources.csv) identify back.zip, tff2010.zip '
        'through tff2026.zip, the 16 Dec statement and the market panels.\n'
        '- R assumes a report dated on a trading day is usable by that close. A release with '
        'insufficient lead time is better assessed using T. The 30 Mar 2018 publication maps '
        'to 2 Apr. Delays exceeding seven days were 22 Oct 2013 → 1 Nov and 24 Dec 2018 → '
        '1 Feb 2019. P and R have separate pre-event states. Use the prior public ES position '
        'for SPX and VIX futures for VIX. The much later report that defines P cannot enter '
        'that pre-state.\n'
        '- SPX and VIX use paired daily observations. Remove three extra VIX dates without SPX '
        'in 2026. No historical high-screen outcome changes. VIX is a spot index. Returns exclude '
        'dividends, execution and option premiums. These are overlapping descriptions, with '
        'concentration in 2013, 2018 and 2021–22.'
    ])
    (CODE/'t02_tape.md').write_text('\n\n'.join(body)+'\n')


def report(q, st, g):
    f = q.loc[FINAL]
    today = st['SPX'].loc[END]
    up, flat = g.loc[('All · 2y up', 'R')], g.loc[('All · 2y flat/down', 'R')]
    live = g.loc[(LABELS[-1], 'R')]
    assert (live.n, live.SPX_20_up) == (16, 12)
    assert (g.at[(LABELS[0], 'R'), 'shorts_down'], g.at[(LABELS[1], 'R'), 'long_up']) == (3, 4)
    rebound = g.loc[('Same · rebounded to R', 'T')]
    oi_pct = 100*f.chg_spread/f.chg_oi
    summary = matrix(g, ['All', *LABELS])
    body = f"""**Keep January protection. Pass on an outright SPX short.** Leveraged funds were still short {abs(f.es_net):,} e-minis net on 16 Dec (z {f.z3:+.2f}, released 18 Dec). From 8 to 16 Dec SPX **fell {abs(f.spx_move):.2f}%** as OI rose {f.oi_move:.2f}%. Reported spreads explain {oi_pct:.0f}% of the increase. Funds added {f.chg_lf_long:,} longs and {f.chg_lf_short:,} shorts. The report misses the rebound from 16 Dec, already +{f.spx_to_public:.2f}% by publication and +{f.spx_to_next:.2f}% by 21 Dec.

Medians from the first cash close on or after disclosure to **+5 / +20 / +60** SPX sessions. Weekly changes compare position dates. The 32 completed z > 2 readings in 2012–22 span just 15 runs. During rallies, shorts fell in 3/4 cases with falling OI and longs rose in 4/7 with rising OI.

{summary}

When the US 2y rose over five marks to the pre-release close, SPX gained in {int(up.SPX_20_up)}/{int(up.n)} by +20 (median {fmt(up.SPX_20)}%) vs {int(flat.SPX_20_up)}/{int(flat.n)} ({fmt(flat.SPX_20)}%) otherwise. The five-mark move was −16 bp to 15 Dec for the first signal and +3 bp to 17 Dec for the update. On a close below 18 Dec’s {f.SPX_R:,.2f}, price an 8 Jan put spread at ≤⅓ width. Maximum net gain is ≥2× the debit at risk. Drop on a reclaim of the 21 Dec 200-day mean ({today.mean200:,.2f}). [Entry clocks and roll checks](code/t02_tape.md)"""
    headline = (f'SPX fell {abs(f.spx_move):.2f}% from 8 to 16 Dec as e-mini OI rose. Across {int(live.n)} '
                f'similar z > 2 reports, SPX rose {int(live.SPX_20_up)} times from publication close to '
                f'+20 sessions (median {fmt(live.SPX_20)}%).')
    caveat = (f'Reported spreads accounted for {oi_pct:.0f}% of OI growth. The rebound came after 16 Dec. '
              f'After rebounds to publication, entering one close later for 20 sessions cuts the median '
              f'to {fmt(rebound.SPX_20)}% (n={int(rebound.n)}).')
    publish('02', TITLE, body, headline, int(live.n), caveat, ['ES', 'SPX', 'VIX'])


def main():
    verify()
    spx, vix = price('SPX'), price('VIX')
    extra = vix.index.difference(spx.index)
    assert len(extra) == 3 and (extra.year == 2026).all()
    vix = vix[vix.index.isin(spx.index)]
    spx = spx.loc[vix.index.min():]
    assert spx.index.equals(vix.index)
    raw = contracts()
    f, p = screens(raw, spx)
    q, st = windows(f, spx, vix)
    g = aggregate(q)
    ordinary = comparison(p, q[~q.live], st)
    note(q, st, g, raw, ordinary)
    graph(q, raw, g)
    report(q, st, g)
    print('E-mini TFF · 32 complete reports in 15 runs, 2 live updates, 449 ordinary releases')


if __name__ == '__main__':
    main()
