"""Turn touches. Run from research/d10 after sources.py and the common market build.
Uses the D06 t07 session convention and C12 fx.state with D10 shared controls.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from common import (BRICK, GREY, NAVY, TEAL, finish, fx, record, report_states,
                    states, table)
from sources import CACHE, CODE, END, NY, WORK, fetch

PAIR = 'EURUSD USDJPY USDCHF EURCHF AUDUSD USDCNH USDKRW USDINR USDIDR USDMYR USDTHB USDMXN'.split()
PINS = dict(EURUSD='9cf33603df4a6c66573fca4ffbeee03e5557c64c',
            USDJPY='4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5',
            USDCHF='406ce0b11ef2cc83d2b7b5ebd7e422b9212867c7',
            EURCHF='ad40faa0c60f1776950ccb3eb792908744f5397f',
            AUDUSD='50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba',
            USDCNH='28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae',
            USDTHB='e651ca492ce3018aadcf40d65d816e34d710720d',
            USDMXN='bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c')
THIN = [p for p in PAIR if p not in PINS]
YEARS = range(2005, 2026)
LEVELS = [.5, 1., 1.5, 2.]
BIS = 'https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress'
ECB = ('https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+MYR+KRW+INR.EUR.SP00.A'
       '?startPeriod=2003-01-01&endPeriod=2026-12-23&format=csvdata')
URL = 'https://query1.finance.yahoo.com/v8/finance/chart/'
ROOT = WORK / 't06'
BROKER_CLOSED = pd.to_datetime(['2016-12-26', '2017-01-02', '2022-12-26'])
WINDOW = ('23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. '
          'Exclude entry day. Use the highest high and lowest low of subsequent sessions, '
          'in % of entry (signed). Compare all other starts of equal session count in each '
          'usable year. US 2y, futures on the non-USD currency where available.')


def download():
    ROOT.mkdir(exist_ok=True)
    src = CODE / 't06_sources.csv'
    saved = pd.read_csv(src).set_index('file') if src.exists() else None
    receipts = []
    for p, pin in PINS.items():
        name = f'OANDA_{p}_{p}'
        for decade in range(2010 if p == 'USDCNH' else 2000, 2030, 10):
            file = f'{name}_D_{decade}-01-01_to_{decade+9}-12-31.parquet'
            url = f'https://raw.githubusercontent.com/bunqii/{name}/{pin}/D/{file}'
            path = ROOT / file
            if not path.exists():
                if (CACHE / file).exists():
                    meta = json.loads((CACHE / (file + '.meta')).read_text())
                    assert meta['url'] == url
                    path.write_bytes((CACHE / file).read_bytes())
                else:
                    r = requests.get(url, headers={'User-Agent': 'D10-public-research/1.0'},
                                     allow_redirects=False, timeout=90)
                    r.raise_for_status()
                    path.write_bytes(r.content)
            digest = sha256(path.read_bytes()).hexdigest()
            if saved is not None:
                assert saved.at[file, 'sha256'] == digest
            stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            receipts.append(dict(file=file, url=url, sha256=digest,
                                 fetched_utc=stamp.isoformat(timespec='seconds')))
        for tail in ('.json', '_last.json'):
            file = p + tail
            meta = json.loads((CACHE / (file + '.meta')).read_text())
            assert meta['url'].startswith(URL)
            assert sha256((CACHE / file).read_bytes()).hexdigest() == meta['sha256']
            receipts.append(meta)
    for p in THIN:
        file = f't06_{p}.json'
        url = f'{URL}{p[3:]}=X?period1=1072915200&period2=1798070400&interval=1d'
        new = not (CACHE / file).exists()
        receipts.append(fetch((file, url, None)))
        if new:
            time.sleep(5)
    for file, url in [('t06_ECB.csv', ECB), ('t06_bis.html', BIS)]:
        receipts.append(fetch((file, url, None)))
    assert b'year-end inventory balances' in (CACHE / 't06_bis.html').read_bytes()
    if saved is None:
        pd.DataFrame(receipts).sort_values('file').to_csv(src, index=False)
    else:
        for row in receipts:
            assert saved.at[row['file'], 'url'] == row['url']
        pd.DataFrame(receipts).to_csv(ROOT / 'source_replay.csv', index=False)


def clock(d):
    return d - pd.offsets.BDay() if d.weekday() >= 5 else d


def calendar(ny):
    cal = pd.bdate_range('2004-01-01', END)
    cal = cal[~cal.strftime('%m-%d').isin(['01-01', '12-25'])]
    return cal.difference(BROKER_CLOSED) if ny else cal


def yahoo(file, pair, zone):
    obj, = json.loads((CACHE / file).read_text())['chart']['result']
    assert obj['meta']['symbol'] in {pair + '=X', pair[3:] + '=X'}
    idx = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert(zone).tz_localize(None)
    bars = pd.DataFrame(obj['indicators']['quote'][0], index=idx)
    return bars.loc[:END.strftime('%Y-%m-%d')]


def oanda(p):
    """OANDA intraday range assigned to the local day on which the 17:00 bar ends."""
    bars = pd.concat([pd.read_parquet(f) for f in sorted(ROOT.glob(f'OANDA_{p}_*.parquet'))])
    dt = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(NY)
    assert ((dt.dt.hour == 17) & (dt.dt.minute == 0)).all()
    bars.index = dt.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    assert bars.index.is_unique
    cal = calendar(True)
    assert bars.index.intersection(BROKER_CLOSED).empty
    x = bars.reindex(cal)
    if p != 'USDCNH':
        assert x.close.loc['2005':'2026-01-31'].notna().all()
    ok = ((x.high > x.low) & (x.low > 0) & (x.volume > 0)
          & (x.high >= x[['open', 'close']].max(axis=1))
          & (x.low <= x[['open', 'close']].min(axis=1)) & x.close.notna() & x.open.notna())
    x['reason'] = np.where(ok, '', 'missing or invalid range')
    # Replace all of December in the target state. The frozen historical sample ends in January.
    hours = yahoo(p + '.json', p, NY).close
    tail = hours[(hours.index.hour == 16) & (hours.index.minute == 0)]
    tail.index = tail.index.normalize()
    tail = tail.reindex(pd.bdate_range('2026-12-01', END))
    minutes = yahoo(p + '_last.json', p, NY).close
    last = minutes[(minutes.index.normalize() == END) & (minutes.index.hour == 16)].dropna()
    assert last.index[-1].minute >= 58
    tail.at[END] = last.iloc[-1]
    assert tail.notna().all() and ({pd.Timestamp('2026-12-22'), END} <= set(tail.index))
    overlap = x.close.reindex(tail.index).dropna()
    assert len(overlap) >= 7
    gap = 10000 * abs(overlap / tail.reindex(overlap.index) - 1).max()
    assert gap < 50, (p, gap)
    x.loc[tail.index, 'close'] = tail
    # Missing CNH sessions disqualify paths, and are kept as holes in rolling RV/state.
    return x, x.close.dropna(), last.index[-1].strftime('%H:%M NY'), gap


def proxies(p, fixes):
    """Use both legs from the same dated ECB reference. Never synthesize high/low crosses."""
    y = yahoo(f't06_{p}.json', p, 'Europe/London')
    assert y.index.equals(y.index.normalize()) and y.index.is_unique
    x = y.reindex(calendar(False))
    s = (fixes[p[3:]] / fixes.USD)
    # TARGET holidays are non-fix days. Never move the price boundary to another date.
    px = s.dropna()
    assert px.index[-1] == END and pd.Timestamp('2026-12-22') in px.index
    raw_missing = x.close.isna()
    x['close'] = px.reindex(x.index)
    # Quality screen only. Last published fixing anchors the range test on a TARGET holiday.
    # A missing fixing is never used for entry or for a return.
    current = x.close
    previous = current.ffill(limit=4).shift()
    band = pd.concat([previous, current], axis=1)
    extreme = (x.high > 1.03 * band.max(axis=1)) | (x.low < .97 * band.min(axis=1))
    stale = (x.high <= x.low) | (x.low <= 0)
    missing = raw_missing | x.high.isna() | x.low.isna() | previous.isna()
    x['reason'] = np.select([missing, stale, extreme],
                            ['missing range', 'flat or inverted', 'outside ECB band by >3%'], '')
    return x, px, 'ECB reference', np.nan


def paths(x, h):
    # An h-row trailing window at t+h contains precisely t+1,...,t+h.
    ok = x.reason.eq('')
    hi = x.high.where(ok).rolling(h).max().shift(-h)
    lo = x.low.where(ok).rolling(h).min().shift(-h)
    return pd.DataFrame({'pre': x.index, 'event': x.index.to_series().shift(-1),
                         'end': x.index.to_series().shift(-h), 'sessions': h,
                         'high_pct': (hi / x.close - 1) * 100,
                         'low_pct': (lo / x.close - 1) * 100}, index=x.index)


def scan(p, x, px, stamp, gap):
    ny = p in PINS
    z = states(p, px=px, local=not ny)
    z['rv20'] = fx.state(px).rv_20_pct
    if ny:
        # A calendar gap cannot shorten a feature's lookback.
        good = x.close.notna().astype(int)
        for length, columns in [(6, ['w']), (22, ['m']), (50, ['ma50', 'mean50']),
                                (200, ['ma200', 'mean200']),
                                (258, ['zw']), (274, ['zm']), (21, ['rv20']), (273, ['rv'])]:
            valid = good.rolling(length).sum().eq(length)
            z.loc[~valid.reindex(z.index), columns] = np.nan
    target = z.loc[END].copy()
    assert target.rv20 > 0
    target['clock'] = stamp
    target['overlap_max_bp'] = gap
    candidates, controls, audit, by_length = [], [], [], {}
    for year in YEARS:
        a = clock(pd.Timestamp(year, 12, 23))
        b = clock(pd.Timestamp(year+1, 1, 8))
        w = x.loc[a:b]
        assert w.index[0] == a and w.index[-1] == b
        h = len(w) - 1
        if h not in by_length:
            by_length[h] = paths(x, h)
        universe = by_length[h]
        problems = [d.date().isoformat() + ' ' + v for d, v in w.reason.iloc[1:].items() if v]
        if p == 'USDCNH' and year < 2011:
            problems = ['before observed CNH history']
        elif pd.isna(w.close.iloc[0]):
            problems.insert(0, 'missing entry')
        if pd.isna(w.close.iloc[-1]) and w.close.notna().any():
            problems.append('missing endpoint')
        ordinary = universe.loc[(universe.index.year == year) & (universe.index != a)].dropna()
        ordinary = ordinary[x.loc[ordinary.end, 'close'].notna().to_numpy()]
        audit.append(dict(asset=p, year=year, entry=a, end=b, sessions=h,
                          base_n=len(ordinary) if not problems else 0, eligible=not problems,
                          exclusion=' / '.join(problems)))
        if problems:
            continue
        event = universe.loc[a]
        assert event.end == b and event.event == w.index[1] and event.notna().all()
        assert np.isclose(event.high_pct, 100 * (w.high.iloc[1:].max() / w.close.iat[0] - 1))
        assert np.isclose(event.low_pct, 100 * (w.low.iloc[1:].min() / w.close.iat[0] - 1))
        candidates.append(event)
        controls.append(ordinary)
    events = pd.DataFrame(candidates).reset_index(drop=True).join(z.drop(columns='pre'), on='pre')
    base = pd.concat(controls)
    assert len(events) >= 5 and not set(events.pre) & set(base.pre)
    assert base.pre.is_unique and events.pre.is_unique
    assert set(base.pre.dt.year) == set(events.pre.dt.year)
    assert (events.end < END).all() and (base.end < END).all()
    events['log_rv_gap'] = abs(np.log(events.rv20 / target.rv20))
    events['rv_rank'] = events.log_rv_gap.rank(method='first')
    events['vol_match'] = events.rv_rank.le(5)
    matched = events.loc[events.vol_match]
    assert len(matched) == 5 and matched.rv20.min() > 0
    events['context'] = events.sessions.map(lambda h: f'{h} sessions to ') + events.end.dt.strftime('%Y-%m-%d')
    window = WINDOW + (' OANDA NY sessions.' if ny else ' ECB reference proxy, Yahoo daily highs and lows.')
    record('06', p, events, target, ['high_pct', 'low_pct'], window, base=base)
    if p == 'USDCNH':
        # The headline's pre-turn RV split uses the same cutoff in ordinary dates.
        split = []
        for key, test in [('low', lambda rv: rv <= 1), ('high', lambda rv: rv > 1)]:
            for name, d in [('turn', events), ('other', base)]:
                valid = test(d.pre.map(z.rv))
                hits = (d.loc[valid, 'low_pct'] <= -.5 + 1e-10)
                split.append(dict(rv=key, sample=name, n=len(hits), hits=int(hits.sum()),
                                  pct=100*hits.mean(), window=window))
        pd.DataFrame(split).to_csv(CODE / 't06_cnh_rv.csv', index=False, float_format='%.8g')
    rows = []
    for side in (1, -1):
        column = 'high_pct' if side == 1 else 'low_pct'
        for level in LEVELS:
            row = dict(asset=p, direction='up' if side > 0 else 'down', barrier_pct=level,
                       rv20_target=target.rv20, rv_min=matched.rv20.min(), rv_max=matched.rv20.max(),
                       window=window)
            for key, frame in [('turn', events), ('other', base), ('rv5', matched)]:
                # Tiny epsilon protects equality at a barrier after dividing floating-point prices.
                hits = (side * frame[column] >= level - 1e-10)
                row[key + '_n'] = len(frame)
                row[key + '_hits'] = int(hits.sum())
                row[key + '_pct'] = hits.mean() * 100
            rows.append(row)
    return rows, audit


def run():
    download()
    fixes = pd.read_csv(CACHE / 't06_ECB.csv', usecols=['CURRENCY', 'OBS_VALUE', 'TIME_PERIOD'],
                        parse_dates=['TIME_PERIOD']).pivot(index='TIME_PERIOD', columns='CURRENCY',
                                                           values='OBS_VALUE').sort_index()
    assert fixes.isna().nunique(axis=1).eq(1).all()
    out, checks = [], []
    for p in PAIR:
        rows, audit = scan(p, *(oanda(p) if p in PINS else proxies(p, fixes)))
        out.extend(rows)
        checks.extend(audit)
    df = pd.DataFrame(out)
    audit = pd.DataFrame(checks)
    assert len(df) == 12 * 2 * 4 and len(audit) == 12 * 21
    assert df.groupby(['asset', 'direction']).apply(
        lambda g: g[['turn_pct', 'other_pct', 'rv5_pct']].diff().iloc[1:].le(0).all().all(),
        include_groups=False).all()
    df.to_csv(CODE / 't06_touches.csv', index=False, float_format='%.9g')
    audit.to_csv(CODE / 't06_coverage.csv', index=False)
    report_states('06', 'FX touch windows over the turn')
    return df, audit


def chart6(df):
    from matplotlib.lines import Line2D
    fig, axes = plt.subplots(1, 2, figsize=(10.7, 5.85))
    fig.subplots_adjust(left=.238, right=.969, top=.732, bottom=.185, wspace=.11)
    fig.text(.033, .953, 'USDCNH touched −0.5% in 11 of 15 turns and +0.5% in two',
             fontsize=14.5, weight='bold', color=NAVY)
    fig.text(.033, .898, '23 Dec close to 8 Jan close  ·  2005–25 starts  ·  weekends roll back to Friday  ·  8–11 following sessions',
             fontsize=10, color=GREY)
    markers = [
        Line2D([], [], marker='o', color=TEAL, lw=0, markersize=7, label='Turn'),
        Line2D([], [], marker='o', color=GREY, lw=0, markerfacecolor='white', markersize=6, label='Other starts, same year and session count'),
        Line2D([], [], marker='D', color=BRICK, lw=0, markersize=5, label='Five turns nearest current 20-day RV')]
    fig.legend(handles=markers, loc='upper left', bbox_to_anchor=(.024, .873),
               ncol=3, handletextpad=.35, columnspacing=2.2, frameon=False, fontsize=9.8)
    y = np.arange(len(PAIR))
    for ax, direction, label in zip(axes, ['down', 'up'], ['Low touched −0.5%', 'High touched +0.5%']):
        q = df[(df.direction == direction) & (df.barrier_pct == .5)].set_index('asset').loc[PAIR]
        ax.set_xlim(-4,104)
        ax.set_ylim(len(PAIR)-.5,-.5)
        ax.set_yticks([])
        ax.set_xticks([0,25,50,75,100], ['0%', '25%', '50%', '75%', '100%'])
        ax.tick_params(axis='x', labelsize=9)
        ax.set_title(label, fontsize=11, color=NAVY, pad=9)
        ax.axhspan(4.55, 5.45, color='#e2f4ef', zorder=-1)
        ax.set_axisbelow(True)
        ax.grid(axis='x', color='#e2e8eb', lw=.7)
        ax.hlines(y, q.other_pct, q.turn_pct, color='#9eb8bd', lw=2, zorder=1)
        ax.scatter(q.other_pct, y, s=42, facecolor='white', edgecolor=GREY, linewidth=1.2, zorder=3)
        ax.scatter(q.turn_pct, y, s=55, edgecolor='white', lw=.7, color=TEAL, zorder=4)
        ax.scatter(q.rv5_pct, y+.20, s=23, marker='D', color=BRICK, edgecolor='white', lw=.5, zorder=5)
        ax.spines[['left','right','top']].set_visible(False)
        if direction == 'down':
            tr = ax.get_yaxis_transform()
            ax.text(-.575, -1.13, 'Pair', transform=tr, va='center', weight='bold', color=NAVY)
            ax.text(-.055, -1.13, 'n turn / other', transform=tr, va='center', ha='right', weight='bold', color=NAVY)
            for i, (a, r) in enumerate(q.iterrows()):
                ax.text(-.575, i, a + ('*' if a in THIN else ''), transform=tr, va='center', fontsize=9.3,
                        weight='bold' if a=='USDCNH' else 'normal', color=TEAL if a=='USDCNH' else NAVY)
                ax.text(-.055, i, f'{r.turn_n} / {r.other_n:,}', transform=tr, va='center', ha='right',
                        fontsize=9, color=GREY)
    finish(fig, 6, 'OANDA 17:00 NY sessions. *ECB fix proxy with Yahoo daily highs and lows. Entry bar excluded. '
           'Both sides may touch. Other starts overlap. RV match uses 23 Dec 2026 and five historical entry dates per pair.')


def direction_table(df, direction):
    sign = '+' if direction == 'up' else '−'
    data = df.loc[df.direction.eq(direction)]
    rows = []
    for p in PAIR:
        g = data[data.asset == p].set_index('barrier_pct')
        a = g.iloc[0]
        row = [p + ('†' if p in THIN else ''), f'{a.turn_n} / {a.other_n:,} / {a.rv5_n}',
               f'{a.rv20_target:.2f}']
        for level in LEVELS:
            v = g.loc[level]
            row.append(f'**{v.turn_pct:.1f}** / {v.other_pct:.1f} / {v.rv5_pct:.0f}')
        rows.append(row)
    return table(['Pair', 'n T / B / V', 'RV20 %'] + [f'{sign}{h:g}%' for h in LEVELS], rows)


def publish(df, audit):
    c = df[df.asset.eq('USDCNH') & df.barrier_pct.eq(.5)].set_index('direction')
    up, dn = c.loc['up'], c.loc['down']
    assert (dn.turn_n, dn.turn_hits, up.turn_hits, dn.rv5_hits, up.rv5_hits) == (15, 11, 2, 3, 0)
    assert (dn.other_n, dn.other_hits, up.other_hits) == (3779, 1532, 1475)
    assert tuple(audit.groupby('asset').eligible.sum().loc[PAIR]) == (21,21,21,21,21,15,18,20,16,18,20,21)
    assert audit.loc[audit.eligible, 'sessions'].agg(['min','max']).tolist() == [8,11]
    split = pd.read_csv(CODE / 't06_cnh_rv.csv').set_index(['rv','sample'])
    def rate(group):
        a, b = split.loc[(group, 'turn')], split.loc[(group, 'other')]
        return f'{a.hits}/{a.n} vs {b.pct:.1f}% of {b.n:,}'
    headline = ('USDCNH touched −0.5% in 11/15 turns and +0.5% in 2/15, measured from the 23 Dec close '
                'through the 8 Jan close, 2011–25 starts, weekends rolled to Friday, 8–11 sessions.')
    base = f'{dn.other_pct:.1f}% down and {up.other_pct:.1f}% up across {dn.other_n:,} other starts with the same year and session count.'
    caution = (f'The five closest RV20 turns had 3/5 lower and 0/5 upper touches. Entry RV spanned '
               f'{dn.rv_min:.2f}–{dn.rv_max:.2f}% vs {dn.rv20_target:.2f}% on 23 Dec 2026. Controls overlap.')
    a = df[df.asset.eq('AUDUSD') & df.direction.eq('up') & df.barrier_pct.eq(1)].iloc[0]
    assert (a.turn_hits,a.turn_n,a.other_hits,a.other_n,a.rv5_hits)==(17,21,3309,5425,3)
    aud = (f'AUDUSD touched +1% in {a.turn_hits}/{a.turn_n} turns vs {a.other_pct:.1f}% of '
           f'{a.other_n:,} other starts. The five closest RV20 turns had {a.rv5_hits}/{a.rv5_n} touches.')
    targets = pd.read_csv(CODE / 't06_targets.csv').set_index('asset')
    ratio = targets.loc['USDCNH', 'rv']
    text = [
        '## 6. FX touches over the turn',
        f'**USDCNH reached −0.5% in 11/15 turns and +0.5% in 2/15** against {dn.other_pct:.1f}% and '
        f'{up.other_pct:.1f}% on {dn.other_n:,} other starts. {caution} {aud}',
        '**Both tables** use the 23 Dec close through the 8 Jan close. Roll either weekend back to Friday. '
        'Count touches from the first subsequent session through the last inclusive, 8–11 sessions for '
        '2005–25 starts (CNH from 2011). Exclude 25 Dec, 1 Jan and unquoted broker holidays. '
        'Each side counts independently. The upcoming window runs from 23 Dec 2026 close through 8 Jan 2027 close, 10 sessions.',
        'Each cell shows **turn / base / RV match** (T / B / V) in %. B includes every other complete start '
        'in each usable year over that year’s exact session count. V uses the five closest turns by absolute log ratio '
        'of annualised 20-return RV at entry to RV on 23 Dec 2026. The RV20 column gives that current value.',
        '**Upper touches · subsequent daily high ≥ entry × (1 + barrier)**',
        direction_table(df, 'up'),
        '**Lower touches · subsequent daily low ≤ entry × (1 − barrier)**',
        direction_table(df, 'down'),
        f'**[USDCNH pre-turn split](code/t06_cnh_rv.csv).** Entry RV20 is {ratio:.2f}× its preceding 252-day median. '
        f'At or below that median, −0.5% touched in {rate("low")} '
        f'ordinary starts in the same state. Above it, {rate("high")}. Two turns lack the full lookback. '
        '[All pre-turn splits and five nearest setups per pair](code/t06_states.md) use high and low excursions.',
        'OANDA bars end at 17:00 New York. December 2026 uses Yahoo hourly closes and the last minute through '
        '17:00 on 23 Dec (16:58 for AUDUSD, 16:59 elsewhere). '
        '† KRW, INR, IDR and MYR use ECB reference crosses as close proxies with Yahoo daily ranges. '
        'These cuts differ and indicative quotes can overstate executable touches. We exclude paths with missing or flat '
        'ranges, or a proxy extreme more than 3% outside the previous/current ECB band. This can also remove genuine jumps. '
        '[Dates and exclusions](code/t06_coverage.csv) · [Touch counts and RV bands](code/t06_touches.csv) · '
        '[23 Dec entry marks](code/t06_targets.csv) · [Dated sources](code/t06_sources.csv).',
        f'**Mechanism.** [BIS, 5 Mar 2019]({BIS}) links thinner year-end liquidity to dealer balance-sheet reporting. '
        'That could amplify excursions in either direction. The CNH asymmetry remains unexplained.',
        '**Sources wanted.** Synchronous spot closes and ranges for the four proxy pairs. Dukascopy returned HTTP 429 '
        'and Stooq returned 404 on those daily requests.',
        '![Turn and ordinary 0.5% touches from the 23 Dec close through the 8 Jan close](charts/t06.png)'
    ]
    (WORK / 't06.md').write_text('\n\n'.join(text) + '\n')
    summary = dict(topic='FX touch rates over the turn', headline=headline, n=15, base_rate=base,
                   caveat=caution, assets=PAIR, as_of=str(END.date()), why_rejected=aud)
    (WORK / 't06.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    (WORK / 't06.bullet').write_text(
        f'- **USDCNH, 23 Dec close → 8 Jan close** (weekends back to Friday, 8–11 sessions) touched −0.5% in 11/15 turns '
        f'vs {dn.other_pct:.1f}% of {dn.other_n:,} comparable starts, +0.5% in 2/15 vs {up.other_pct:.1f}%. '
        f'Only five RV matches, spanning {dn.rv_min:.2f}–{dn.rv_max:.2f}% vs {dn.rv20_target:.2f}% now.\n')


if __name__ == '__main__':
    data, coverage = run()
    chart6(data)
    publish(data, coverage)
