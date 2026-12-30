"""D04/1. Scheduled holds with at least 15bp (60% of a 25bp step) priced.

python research/d04/code/t01_holds.py renders offline from t01_events.csv.
Add --refresh to rebuild the ledger from public histories using the staged
C12 tree at research/d04/work/c12, its Python packages and pdftotext.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work' / 't01'
PIN = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
CUT = pd.Timestamp('2026-12-17')
DAY = pd.Timedelta(days=1)
WORK.mkdir(parents=True, exist_ok=True)
(ROOT / 'charts').mkdir(exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(WORK / 'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

H = (0, 1, 5, 10)
FX = [f'fx_{h}_pct' for h in H]
Y2 = [f'y_{h}_bp' for h in H]
SCREENS = ['BoE', 'ECB', 'Fed', 'RBA', 'BoC', 'RBNZ', 'BoJ']
SERIES = {
    'BoE gilt zero': 'gilt', 'MoF JGB': 'jp2', 'BoC benchmark': 'ca2', 'Treasury CMT': 'ust2',
    'ECB AAA zero': 'eu2', 'Bundesbank WT3401': 'bund', 'RBA F2': 'au2',
    'NZGB GNZGB2': 'nzgb', 'RBNZ B2': 'nz2',
}
LINK = f'https://github.com/mayank201181/Claudemacrotrades/blob/{PIN}/research/c12'
CHART = 't01_holds.png'
LEDGER = ROOT / 'code' / 't01_events.csv'
GBP_PRE, GBP_D0 = 1.2757, 1.2791  # 16 and 17 Dec Yahoo hourly closes, checked below.


def outcomes(series, start, day, prefix):
    """One pre close to D0 + h observed prints. No shorter window or interpolation."""
    assert start in series.index and 0 < (day - start).days <= 8
    if day not in series.index:
        assert day == CUT and prefix == 'y' and series.index[-1] == CUT - DAY
        return {}
    i = series.index.get_loc(day)
    result = {}
    for h in H:
        if i + h >= len(series):
            continue
        end = series.index[i + h]
        assert end <= CUT and end <= day + (13 if h <= 5 else 21) * DAY
        a, b = series.at[start], series.at[end]
        result[f'{prefix}_{h}_date'] = str(end.date())
        if prefix == 'fx':
            result[f'fx_{h}_pct'] = 100 * (b / a - 1)
        else:
            result[f'y_{h}_bp'] = 100 * (b - a)
    return result


def build():
    from t01_sources import (
        C12, fx, fx_panels, gilt_basket, gilt_snapshot, pricing, public_positions,
        public_votes, tff, vote_reference,
    )
    import neighbours

    inventory, data = pricing()
    # No information on votes, outcome paths or subsequent pricing enters the screen.
    eligible = inventory.delivered_bp.eq(0) & inventory.priced_bp.ge(.60 * 25)
    matched = inventory[eligible].copy()
    assert matched.id.is_unique and len(matched[matched.date == CUT]) == 1
    votes = public_votes(matched)
    prices, lags = fx_panels()
    features = {bank: fx.state(x) for bank, x in prices.items()}
    history = public_positions()
    formed = []
    for r in matched.itertuples(index=False):
        x, clock = prices[r.bank], fx.roll(r.release_utc)
        pre = fx.previous(x, clock.pre)
        assert pre == r.pre_date and r.price_date <= pre and r.y2_date <= pre
        usd_day = fx.previous(prices['Fed'], pre)
        record = dict(r._asdict(), **features[r.bank].loc[pre].to_dict(),
                      **tff.state(r.bank, pre.date(), history),
                      dxy_5d_pct=features['Fed'].at[usd_day, 'fx_5d_pct'],
                      fx_pre_date=str(pre.date()), action='hold', surprise_bp=-r.priced_bp,
                      surprise_sign=-1, fx_mark='DXY daily' if r.bank == 'Fed' else '17 NY')
        record['vote_url'] = vote_reference(r.bank, r.date)
        record['fx_asset'] = {'BoJ': 'JPYUSD', 'BoC': 'CADUSD'}.get(r.bank, fx.BANKS[r.bank])
        if r.bank != 'Fed':
            record['fx_mark'] = ('M1 last in 16–17 NY' if r.date.year < 2005 else
                                 'Hourly ending 17 NY' if r.date == CUT else 'Daily ending 17 NY')
        if (r.bank, r.date) in votes:
            a, b, c = votes[r.bank, r.date]
            side = 'tighter' if b else 'easier' if c else 'unanimous'
            record.update(vote=f'{a}–{b+c}', dissent=side, margin=a - b - c)
        else:
            record.update(vote='—', dissent='unavailable', margin=np.nan)
        # The RBNZ can announce on a different New York date. Apply C12's local
        # date rule to government yields and the strict NY roll to currency.
        record.update(outcomes(x, pre, clock.day0, 'fx'))
        if r.bank == 'BoE':
            eur = prices['ECB']
            record['gbpeur_0_pct'] = 100 * ((x.at[clock.day0] / eur.at[clock.day0])
                                             / (x.at[pre] / eur.at[pre]) - 1)
        gov = data[SERIES[r.y2_source]]
        record.update(outcomes(gov, r.y2_date, r.date, 'y'))
        if r.bank in lags:
            dates = [pre, *[pd.Timestamp(record[f'fx_{h}_date']) for h in H
                            if f'fx_{h}_date' in record]]
            record['max_lag'] = lags[r.bank].reindex(dates).max()
        formed.append(record)
    panel = pd.DataFrame(formed)
    panel['fx_day0_to_5_pct'] = 100 * ((100 + panel.fx_5_pct) / (100 + panel.fx_0_pct) - 1)
    panel['same'] = panel.price_date.eq(panel.pre_date)
    panel['ois'] = panel.price_method.str.contains('OIS')
    panel['jump'] = panel.price_note.str.contains('overnight vs preceding', na=False)
    panel['narrow'] = panel.same & panel.ois & ~panel.jump & panel.priced_bp.le(25)
    past = panel[panel.date < CUT].copy()
    now = panel[panel.date == CUT].iloc[0]
    assert past[FX + Y2].notna().all().all()
    assert now.bank == 'BoE' and now.narrow and now.vote == '5–4' and now.dissent == 'tighter'
    assert now[FX[1:] + Y2].isna().all() and np.isfinite(now.fx_0_pct)
    assert round(now.fx_pre, 4) == GBP_PRE
    assert round(now.fx_pre * (1 + now.fx_0_pct / 100), 4) == GBP_D0
    assert now.tff_release == now.pre_date.date()
    assert past.loc[past.tff_release.notna(), 'tff_release'].le(past.loc[past.tff_release.notna(), 'pre_date'].dt.date).all()
    # C12 uses ISO dates for all comparisons in its same-bank ranking.
    formatted = panel.copy()
    for col in ('date', 'pre_date'):
        formatted[col] = formatted[col].dt.strftime('%Y-%m-%d')
    nearest = neighbours.ranked(formatted.iloc[:-1], formatted.iloc[-1], sign=None)
    assert len(nearest) == 10 and nearest.distance.is_monotonic_increasing
    nearby = past.set_index('id').loc[nearest.id].assign(distance=nearest.distance.to_numpy())
    # Independently compare against C12 where the underlying clocks are identical.
    old = pd.read_csv(C12 / 'events.csv', usecols=['id', *FX[:3], 'tff_net', 'rv_ratio',
                                                 'fx_5d_pct', 'fx_21d_pct'])
    shared = past[past.date >= '2007'].set_index('id')
    for key in old.columns[1:]:
        assert np.allclose(old.set_index('id').loc[shared.index, key], shared[key],
                           atol=1e-7, rtol=0, equal_nan=True), key
    inventory.to_csv(WORK / 'inventory.csv', index=False)
    panel.to_csv(WORK / 'hits.csv', index=False)
    nearby.to_csv(WORK / 'nearest.csv')
    basket = gilt_basket()
    panel.loc[panel.date == CUT, 'gilt_snapshot_bp'] = gilt_snapshot()
    panel.loc[panel.date == CUT, 'gilt_cash_0_bp'] = round(basket.median(), 6)
    panel.loc[panel.date == CUT, 'gilt_cash_low_bp'] = basket.min()
    panel.loc[panel.date == CUT, 'gilt_cash_high_bp'] = basket.max()
    panel.loc[panel.date == CUT, 'gilt_cash_n'] = len(basket)
    panel['distance'] = panel.id.map(nearby.distance)
    panel['screen_n'] = len(inventory)
    panel['past_hold_n'] = inventory.loc[inventory.date < CUT, 'delivered_bp'].eq(0).sum()
    fields = ['id', 'bank', 'date', 'release_utc', 'pre_date', 'price_date', 'price_method',
              'priced_bp', 'price_base_date', 'price_note', 'same', 'ois', 'jump', 'narrow',
              'price_week_date', 'repricing_bp', 'delivered_bp', 'vote', 'dissent', 'margin',
              'fx_asset', 'fx_mark', 'max_lag', 'fx_5d_start', 'fx_5d_pct', 'z_5d',
              'fx_21d_start', 'fx_21d_pct', 'z_21d', 'fx_63d_start', 'fx_63d_pct', 'z_63d',
              'above_50', 'above_200', 'mom_20_sign', 'from_high_pct', 'from_low_pct',
              'rv_20_pct', 'rv_median_pct', 'rv_ratio', 'dxy_5d_pct', 'y2_source', 'y2_date',
              'y2_5_date', 'y2_5_bp', 'y2_21_date', 'y2_21_bp', 'tff_code', 'tff_date',
              'tff_release', 'tff_change_from', 'tff_net', 'tff_pctile', 'tff_n', 'tff_change',
              'distance', *[f'fx_{h}_date' for h in H], *FX, *[f'y_{h}_date' for h in H], *Y2,
              'fx_day0_to_5_pct', 'gbpeur_0_pct', 'gilt_cash_0_bp', 'gilt_cash_low_bp',
              'gilt_cash_high_bp', 'gilt_cash_n', 'gilt_snapshot_bp', 'vote_url', 'screen_n', 'past_hold_n']
    panel[fields].to_csv(LEDGER, index=False, float_format='%.12g', date_format='%Y-%m-%d')


def signed(value, dp=2):
    if pd.isna(value):
        return '—'
    value = round(float(value), dp)
    return f'{value:+.{dp}f}'.replace('-', '−') if value else f'{0:.{dp}f}'


def figures(past, today):
    navy, teal, amber, muted = '#142D48', '#007971', '#B75D09', '#456077'
    uk = past[past.bank == 'BoE']
    fig = plt.figure(figsize=(13.6, 7.25), facecolor='white')
    fig.text(.048, .924, 'The pre-vote slide in sterling had no UK precedent in this screen',
             color=navy, fontsize=21, weight='bold')
    fig.text(.049, .868, 'Scheduled holds with at least 15 bp priced, 2000–17 Dec 2026'
             '   /   FX at 17:00 New York   /   Positive means home currency stronger',
             color=muted, fontsize=12)
    fig.text(.052, .78, 'GBP/USD around BoE holds', color=navy, weight='bold', fontsize=15)
    fig.text(.555, .78, 'Where the currency fell', color=navy, weight='bold', fontsize=15)
    a = fig.add_axes([.078, .274, .405, .423])
    b = fig.add_axes([.556, .267, .384, .45])
    a.set_axisbelow(True)
    a.set_xlim(-2.65, 2.35)
    a.set_ylim(-.60, 2.10)
    a.spines[:].set_visible(False)
    a.grid(axis='y', color='#E0E7ED', lw=.75)
    a.tick_params(colors=muted, labelsize=10, length=0, pad=7)
    a.axvspan(-2.65, uk.fx_5d_pct.min(), color='#F1F6FA', zorder=-1)
    a.axvline(0, color='#BCC9D5', lw=.85)
    a.axhline(0, color='#91A7B8', lw=1)
    a.set_xlabel('Five NY sessions through pre-close (%)', color=muted, fontsize=11, labelpad=7)
    a.set_ylabel('Pre-close to D0 (%)', color=muted, fontsize=11, labelpad=7)
    for kind, color, symbol, label in [('tighter', teal, '^', 'Hike votes'),
                                       ('easier', amber, 'v', 'Cut votes'),
                                       ('unanimous', muted, 'o', 'Unanimous')]:
        group = uk[uk.dissent == kind]
        a.scatter(group.fx_5d_pct, group.fx_0_pct, c=color, s=81, marker=symbol, edgecolor='white',
                  linewidth=.8, label=f'{label} ({len(group)})', zorder=3)
    a.scatter(today.fx_5d_pct, today.fx_0_pct, c=navy, edgecolor='white', marker='*', s=420,
              lw=.9, zorder=4)
    a.text(-2.51, .77, f'17 Dec 2026\n{signed(today.fx_5d_pct)}% in, {signed(today.fx_0_pct)}% D0',
           color=navy, weight='bold', fontsize=11, linespacing=1.35)
    a.text(-2.51, 1.85, f'Weakest prior week\n{signed(uk.fx_5d_pct.min())}% in {len(uk)} UK holds',
           fontsize=10.5, color=muted, va='top', linespacing=1.35)
    a.legend(loc='upper center', bbox_to_anchor=(.5, 1.19), ncol=3, frameon=False, fontsize=10.2,
             labelcolor=muted, borderaxespad=.25, columnspacing=1.0, handletextpad=.25)
    b.set_xlim(0, 115)
    b.set_ylim(-.38, 5.9)
    b.axis('off')
    for i, (title, grp) in enumerate([('OIS subset', past[past.narrow]), ('BoE', uk),
                                      ('All seven banks', past)]):
        high = 4.89 - 2.12 * i
        b.text(0, high + .51, title, fontsize=11.5, weight='bold', color=navy)
        for j, (col, legend, color) in enumerate([('fx_0_pct', 'Pre-close to D0', teal),
                                                   ('fx_day0_to_5_pct', 'D0 to +5', amber)]):
            y = high - .60 * j
            n = len(grp)
            count = grp[col].lt(0).sum()
            share = count / n * 100
            b.barh(y, 100, color='#EDF2F6', height=.48)
            b.barh(y, share, color=color, height=.48)
            b.text(2, y, legend, color='white', fontsize=10, va='center', weight='bold')
            b.text(share + 2, y, f'{count}/{n}  ·  {share:.0f}%', fontsize=10.5,
                   color=navy, va='center', weight='bold')
    fig.text(.049, .13, 'D0 is the first close after the decision. +5 is five further FX sessions.'
             ' The current BoE marker is excluded from all historical counts.',
             fontsize=10.6, color=muted)
    fig.text(.049, .085, 'OIS subset uses 15–25 bp on the pre-close date, excluding ≥25 bp fixing jumps.'
             ' The Fed uses daily DXY. Fixed tenors can span meetings.',
             color=muted, fontsize=10.6)
    fig.text(.049, .036, 'Sources   C12 calendars and pricing methods, BoE MPC, FXCM, Pepperstone,'
             ' OANDA and Yahoo Finance   /   D04 · 18 Dec 2026',
             fontsize=9.2, color=muted)
    fig.savefig(ROOT / 'charts' / CHART, dpi=120)
    plt.close(fig)


def path(row, keys):
    return ' / '.join(signed(row[k]) for k in keys)


def table(groups, first, *, extra=None):
    """Each row uses the same observations for all eight outcomes."""
    head = [first, 'n']
    if extra:
        head.append(extra)
    head += ['FX % · 0 / +1 / +5 / +10', '2y bp · 0 / +1 / +5 / +10', 'FX down D0→+5']
    rows = [head, ['---'] + ['---:'] * (len(head) - 1)]
    for label, part, *mid in groups:
        assert len(mid) == int(extra is not None)
        med = part[FX + Y2].median()
        down = int(part.fx_day0_to_5_pct.lt(0).sum())
        rows.append([label, str(len(part)), *mid, path(med, FX), path(med, Y2),
                     f'{down}/{len(part)}' if len(part) else '—'])
    return '\n'.join('| ' + ' | '.join(line) + ' |' for line in rows)


def splits(x):
    """C12 sign, trend, vol and positioning thresholds plus explicit prior move bins."""
    for days in (5, 21):
        ret, z = f'fx_{days}d_pct', f'z_{days}d'
        for label, mask in [('rose', x[ret] > 0), ('flat or fell', x[ret] <= 0),
                            ('z ≥ 1', x[z] >= 1), ('−1 < z < 1', x[z].abs() < 1),
                            ('z ≤ −1', x[z] <= -1)]:
            g = x[mask]
            yield f'FX {days}d {label}', g, signed(g[ret].median()) + '%' if len(g) else '—'
    for ma in (50, 200):
        for state, name in [(1, 'above'), (0, 'at/below')]:
            yield f'FX {name} MA{ma}', x[x[f'above_{ma}'] == state], '—'
    for key, value, labels, unit in [
        ('y2_5_bp', 0, ('2y 5d up', '2y 5d flat/down'), ' bp'),
        ('y2_21_bp', 0, ('2y 21d up', '2y 21d flat/down'), ' bp'),
        ('rv_ratio', 1, ('RV above median', 'RV at/below'), '×'),
        ('tff_net', 0, ('LF net long', 'LF flat/short'), ''),
        ('tff_change', 0, ('LF net rose', 'LF net flat/fell'), ''),
        ('tff_pctile', 50, ('LF rank >50', 'LF rank ≤50'), '/100'),
    ]:
        for mask, name in zip((x[key] > value, x[key] <= value), labels):
            g = x[mask]
            number = g[key].median()
            s = signed(number)
            if key == 'rv_ratio' or key == 'tff_pctile':
                s = f'{number:.2f}'
            if key in ('tff_net', 'tff_change'):
                s = f'{number:+,g}'.replace('-', '−')
            yield name, g, s + unit if len(g) else '—'
    yield 'LF net and change missing', x[x.tff_net.isna()], '—'
    yield 'LF rank missing', x[x.tff_pctile.isna()], '—'


def votes(x):
    for key, name in [('tighter', 'Hike dissent'), ('easier', 'Easing dissent'),
                      ('unanimous', 'Unanimous'), ('unavailable', 'No count')]:
        yield name, x[x.dissent == key]
    yield 'One-vote margin', x[x.margin == 1]
    yield 'Larger margin', x[x.margin > 1]
    for (margin, vote), g in x.groupby(['margin', 'vote']):
        yield f'{vote} (margin {int(margin)})', g
    for key, name in [('tighter', 'Hike'), ('easier', 'Cut')]:
        yield f'UK 5–4 · {name}', x[(x.vote == '5–4') & (x.dissent == key)]
    for bank in SCREENS:
        yield bank, x[x.bank == bank]


def nearest(x):
    out = ['| BoE date | Distance | Vote | Priced bp | Pre FX % · 5 / 21 | FX % · 0 / +1 / +5 / +10 | 2y bp · 0 / +1 / +5 / +10 |',
           '| --- | ---: | --- | ---: | ---: | ---: | ---: |']
    for _, r in x.nsmallest(10, 'distance').iterrows():
        side = {'tighter': 'hike', 'easier': 'cut', 'unanimous': ''}[r.dissent]
        vote = f'{r.vote} {side}'.rstrip()
        pre = path(r, ['fx_5d_pct', 'fx_21d_pct'])
        out.append(f'| {r.date} | {r.distance:.2f} | {vote} | {signed(r.priced_bp)} | {pre} | '
                   f'{path(r, FX)} | {path(r, Y2)} |')
    return '\n'.join(out)


def validate(x, now):
    assert len(x) == 45 and x.id.is_unique and x.date.lt(now.date).all()
    assert x.delivered_bp.eq(0).all() and x.priced_bp.ge(15).all()
    assert (x.price_date <= x.pre_date).all() and (x.y2_date <= x.pre_date).all()
    assert x.same.sum() == 44 and x.ois.sum() == 33
    assert x.jump.sum() == 11 and x.priced_bp.gt(25).sum() == 19
    assert x.narrow.equals(x.same & x.ois & ~x.jump & x.priced_bp.le(25))
    assert x.vote.ne('—').sum() == 29 and x.vote.eq('5–4').sum() == 3
    assert x.loc[x.vote.eq('5–4'), 'dissent'].eq('tighter').sum() == 1
    assert x[FX + Y2].notna().all().all()
    assert np.allclose(x.fx_day0_to_5_pct, 100 * ((100 + x.fx_5_pct) / (100 + x.fx_0_pct) - 1))
    for asset in ('fx', 'y'):
        cols = [f'{asset}_{h}_date' for h in H]
        assert x[cols].notna().all().all() and x[cols[-1]].le(now.date).all()
        assert all(x[a].lt(x[b]).all() for a, b in zip(['pre_date', *cols], cols))
    assert x.tff_net.isna().equals(x.tff_change.isna())
    assert x.distance.count() == 10 and x.loc[x.distance.notna(), 'bank'].eq('BoE').all()
    assert now.bank == 'BoE' and now.date == CUT.date().isoformat()
    assert now.narrow and now.vote == '5–4' and now.dissent == 'tighter'
    assert now[FX[1:] + Y2].isna().all()
    assert now.tff_release == now.pre_date and now.above_50 == now.above_200 == 0
    assert now.gilt_snapshot_bp == 6
    assert now.gilt_cash_n == 4 and now.gilt_cash_low_bp < 0 < now.gilt_cash_high_bp


def render():
    panel = pd.read_csv(LEDGER, dtype={'tff_code': str})
    x, now = panel.iloc[:-1], panel.iloc[-1]
    validate(x, now)
    uk = x[x.bank == 'BoE']
    ois, clean_uk = x[x.narrow], uk[uk.narrow]
    up = ois[ois.fx_0_pct > 0]
    top = x.nsmallest(1, 'distance').iloc[0]
    assert len(uk) == 18 and len(clean_uk) == 5 and not clean_uk.vote.eq('5–4').any()
    assert len(ois) == 16 and len(up) == 3 and list(up[up.bank == 'BoE'].date) == [top.date]
    assert top.date == '2005-10-06' and top.vote == '9–0'
    tight = x[x.dissent == 'tighter']
    one = tight[tight.vote == '5–4'].iloc[0]
    kiwi = tight[tight.vote == '4–3'].iloc[0]
    assert one.date == '2003-10-09' and kiwi.date == '2026-10-28'
    first = [('All seven banks', x), ('Quote on prior NY date', x[x.same]), ('OIS subset', ois),
             ('OIS · FX fell 5d', ois[ois.fx_5d_pct < 0]), ('BoE', uk),
             ('BoE · OIS subset', clean_uk), ('BoE · GBP up 5d', uk[uk.fx_5d_pct > 0]),
             ('BoE · GBP down 5d', uk[uk.fx_5d_pct < 0])]
    before = int(ois.fx_0_pct.lt(0).sum())
    after = int(ois.fx_day0_to_5_pct.lt(0).sum())
    all_after = int(x.fx_day0_to_5_pct.lt(0).sum())
    yahoo = 'https://query1.finance.yahoo.com/v8/finance/chart/{}=X?period1=1796169600&period2=1797552000&interval=1h'
    g = 'https://github.com/jackroyd7/gilt-monitor/blob/d4e9284224399a90b10b0fad9b7b4fbce4e9bfc4/data'
    gilts2 = ('https://github.com/AdityaGupta-08/bermuda-market-intel/blob/'
              '5b8ee9d4c27afce041b5c90c65a3a8301354f835/data/gilt.json')
    brief = '../../astra_tasks/D04_daily_2026-12-18.md'
    boe = 'https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026'
    ecb = 'https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV?startPeriod=2026-09-01&format=csvdata'
    pos = 'https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip'
    ois_uk = 'https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip'
    polls = ('https://github.com/bruce851117/mh-archive-pipeline/blob/'
             'a9054695563b509da7f9989c20b2b9d936f43d61/data/archive/2026/12/2026-12-')
    text = f"""## 1. Hawkish-priced holds

**I’d skip a fresh GBP/USD short.** With ≥15 bp of tightening priced, home FX fell in {all_after}/{len(x)} holds from the first post-decision NY close (D0) to +5. For one-month OIS at 15–25 bp on the prior NY date without a ≥25 bp fixing jump, FX fell in {before}/{len(ois)} from the prior close to D0 but only **{after}/{len(ois)} from D0 to +5** (median {signed(ois.fx_day0_to_5_pct.median())}%). Only three rallied on D0 as GBP did. The lone UK rally, after a unanimous hold on 6 Oct 2005, reversed {abs(top.fx_day0_to_5_pct):.2f}% by +5.

**17 Dec.** The [BoE]({boe}) held at 4% by 5–4. Four wanted +25 bp. [February pricing]({polls}17.json#L3309) reached 21 bp by 12:04 UTC. The [brief]({brief}) puts hike pricing near 75%. The [16 Dec one-month zero]({ois_uk}) less 15 Dec SONIA gave {signed(now.priced_bp, 1)} bp ({now.priced_bp * 4:.1f}% of 25). [GBP/USD]({yahoo.format('GBPUSD')}) fell {abs(now.fx_5d_pct):.2f}% over 9–16 Dec against a worst week of {signed(uk.fx_5d_pct.min())}% in {len(uk)} earlier UK cases. It rose {now.fx_0_pct:.2f}% on 16–17 Dec to {GBP_D0:.4f} while [GBP/EUR]({yahoo.format('EURUSD')}) fell {abs(now.gbpeur_0_pct):.2f}% alongside an [ECB hike]({ecb}). [Leveraged funds]({pos}) flipped short, raising squeeze risk. I’d revisit downside only below the 16 Dec NY close of {GBP_PRE:.4f}.

Medians from the prior 17:00 NY close to D0 and +1, +5 and +10 observed closes per market. Home FX versus USD, positive for appreciation. For 2y use the last domestic mark by that NY date and local decision day as D0. Each n covers both legs throughout. The final column resets at D0.

{table(first, 'Sample')}

![Sterling before and after BoE holds and the frequency of FX weakness before and after D0](charts/{CHART})

<details>
<summary>Votes, other banks and the 17 Dec gilt check</summary>

**Hike versus cut votes.** Only one of three earlier UK 5–4 holds had four hike votes. On 9 Oct 2003 the proxy was {signed(one.priced_bp, 0)} bp, outside the OIS subset. From the prior close to +5, GBP moved {signed(one.fx_5_pct)}% and the 2y {signed(one.y_5_bp)} bp. The 28 Oct 2026 RBNZ hold with three hike votes went the other way at {signed(kiwi.fx_5_pct)}% and {signed(kiwi.y_5_bp)} bp.

**17 Dec UK rates.** The BoE 2y fitted gilt zero ends on 16 Dec, stale by one day. An indicative [2y snapshot]({gilts2}) rose from 4.66% on 16 Dec to 4.72% on 17 Dec ({signed(now.gilt_snapshot_bp, 0)} bp, mixed feeds). A separate [cash check]({g}/gilt-history.json) over the 16–17 Dec publisher closes gives {signed(now.gilt_cash_0_bp, 1)} bp median across four [conventional gilts]({g}/gilts.json) maturing in 18–30 months. Range {signed(now.gilt_cash_low_bp, 1)} bp (TR28) to {signed(now.gilt_cash_high_bp, 1)} bp. [The archive]({g}/status.json) gives 17:00 without a zone. Neither proxy enters the fitted history.

[Decision ledger and vote sources](code/t01_events.csv) cover all 45 prior holds plus 17 Dec, which is excluded from every historical count. Counts verified for {x.vote.ne('—').sum()}/{len(x)} historical votes using the UK voting record, BoJ minutes, Fed statement and a dated First Squawk recap for the 2026 RBNZ. Margin equals votes to hold less dissents. Two BoJ dissents favoured quantitative easing. A missing count carries no assumption of unanimity. Same windows as above.

{table(votes(x), 'Dissent, vote or bank')}

</details>

<details>
<summary>Pre-close splits, ten closest BoE holds and data coverage</summary>

**Through 16 Dec.** GBP/USD fell {abs(now.fx_21d_pct):.2f}% from 17 Nov (21 closes) and sat below both means. Its 5 / 21 session z-scores were {signed(now.z_5d)} / {signed(now.z_21d)}. The gilt zero moved {signed(now.y2_5_bp, 1)} / {signed(now.y2_21_bp, 1)} bp over 5 / 21 prints. RV20 was {now.rv_20_pct:.2f}% versus a {now.rv_median_pct:.2f}% median. The UK [survey]({boe}) closed 4 Dec with a +25 bp median. In the [10 Dec poll]({polls}10.json#L534-L564), 30/56 economists expected a hold while 8/15 gilt market makers expected a hike. Leveraged funds moved from {now.tff_net - now.tff_change:+,.0f} GBP contracts on 8 Dec to −{abs(now.tff_net):,.0f} on 14 Dec, released 16 Dec. The net ranked {now.tff_pctile:.1f}/100 over {int(now.tff_n)} reports in three years. A close back above {GBP_D0:.4f} would invalidate a downside break of {GBP_PRE:.4f}.

**Pooled history.** Positive versus nonpositive 5 / 21 session returns or yield moves through the prior close. [C12]({LINK}/code/fx.py) standardises each FX move against 252 preceding same-horizon returns. Means include the last close. Compare annualised 20-return log volatility with the preceding 252 RV observations. [CFTC]({LINK}/code/tff_sources.md) leveraged fund (LF) nets use the latest public futures-only report, the change from the prior report 4–10 days earlier and the three-year midrank with ≥52 releases. Contract sizes differ. No historical UK case has a public LF mark. Outcomes use the same prior-close and D0 windows as above.

{table(splits(x), 'State at pre-close', extra='Pre median')}

**Closest UK cases.** [C12 distance]({LINK}/code/neighbours.py) weights five active blocks equally across the {len(uk)} eligible BoE dates in 2001–07. Run-up, trend, rates, risk and pricing use standardised differences. Votes and reactions do not enter the ranking. None of the five UK dates in the OIS subset had a 5–4 vote. Pre FX ends at the prior 17:00 NY close. Both outcome paths start there.

{nearest(uk)}

**Coverage.** The [C12 calendar]({LINK}/events.csv) plus the two 17 Dec decisions gives {int(now.screen_n):,} scheduled decisions since 2000, with {int(now.past_hold_n):,} comparable holds before 17 Dec. Exclude [117 BoJ decisions]({LINK}/code/asia_sources.md) without comparable bp. We require ≥15 bp on [C12 pricing proxies]({LINK}/code/rates_sources.md), 60% of a 25 bp step. The last eligible quote through the prior close can lag by four calendar days. Only the 5 Oct 2010 RBA match used a stale price and 2y mark (1 Oct vs 4 Oct). Of {len(x)} matches, {x.ois.sum()} use OIS, nine JPY LIBOR, two NZ bills and one a US Treasury yield for the Fed. No stripped Fed futures qualified. Fixed tenors can span meetings and include basis. {x.priced_bp.gt(25).sum()} spreads exceeded 25 bp and {x.jump.sum()} overnight rates differed by ≥25 bp from the preceding five-fixing median, with overlap. Treat these as pricing proxies.

**Clocks.** [Early bars]({LINK}/code/early_sources.md) use the last minute available in 16:00–17:00 NY through 2004, checked against H.10 noon. Two events have a return endpoint more than five minutes early (maximum {int(x.max_lag.max())}). [Later FX]({LINK}/code/fx_sources.md) uses NY daily bars and the hourly tail. Invert USDJPY and USDCAD. The Fed uses daily DXY. The 2003 and 2006 RBNZ releases precede the NY close on the prior calendar date. Government quotes are local marks, with possible publication lag. Windows overlap and include other news.

</details>"""
    (WORK / 'section.md').write_text(text + '\n')
    digest = {
        'topic': 'Hawkish-priced holds',
        'headline': (f'With 15–25 bp in one-month OIS and no ≥25 bp fixing jump, home FX fell in '
                     f'{before}/{len(ois)} holds from the prior 17:00 NY close to D0 but only '
                     f'{after}/{len(ois)} from D0 to +5 NY sessions.'),
        'n': len(ois),
        'caveat': (f'Only {len(clean_uk)} UK cases, none 5–4. GBP/USD fell {abs(now.fx_5d_pct):.2f}% '
                   f'over 9–16 Dec, more than in any of the {len(uk)} UK holds in the broader screen.'),
        'assets': ['GBPUSD', 'GBPEUR', 'EURUSD', 'USDJPY', 'AUDUSD', 'USDCAD', 'NZDUSD', 'DXY', '2y government yields'],
        'as_of': now.date,
    }
    (WORK / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')
    (WORK / 'wanted.md').write_text(
        '- **Hawkish-priced holds** · Meeting-specific OIS or futures with quote times, 17:00 NY 2y '
        'and DXY marks, the 17 Dec BoE fitted 2y (last 16 Dec, Stooq 2UKY.B returned 404), '
        'and published vote counts where missing, especially the August 2021 RBNZ (issuer outside the allowlist).\n')
    figures(x, now)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Rebuild the public event ledger')
    if parser.parse_args().refresh:
        build()
    render()
