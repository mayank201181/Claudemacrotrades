"""Mexico divergences. Run python code/t09.py after sources.py and markets.py."""
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import (BRICK, CODE, END, GREY, TEAL, WORK, chart, finish, fmt,
                    nearest, price, publish, record, states, table)
from markets import h10, ohlc, yahoo
from sources import CACHE, NY, PINS, verify

ROOT = WORK / 't09'
PRE = pd.Timestamp('2026-12-17')
SWITCH = pd.Timestamp('2026-12-02')
HIGH = pd.Timestamp('2026-11-25')
EARLY = pd.Timestamp('2003-11-12')
H = (5, 20)
COLUMNS = ['MXN', 'USDMXN', 'MEXBOL']


def minutes():
    """Pin the intraday clock checks separately from the shared daily inputs."""
    ROOT.mkdir(exist_ok=True, parents=True)
    blocks = []
    for r in pd.read_csv(CODE / 't09_sources.csv').itertuples():
        url = urlsplit(r.url)
        assert url.scheme == 'https' and url.hostname == 'raw.githubusercontent.com'
        assert re.fullmatch(r'[a-f0-9]{40}', url.path.split('/')[3])
        f = ROOT / r.file
        assert f.name == r.file
        if not f.is_file():
            response = requests.get(r.url, timeout=60, allow_redirects=False)
            if response.status_code != 200 or sha256(response.content).hexdigest() != r.sha256:
                raise ValueError(f'Unavailable or changed input {r.file}')
            f.write_bytes(response.content)
        assert sha256(f.read_bytes()).hexdigest() == r.sha256
        if f.suffix == '.parquet':
            blocks.append(pd.read_parquet(f, columns=['time', 'close']))
        else:
            first = json.loads(f.read_text())['usdmxn']['startMonthForHourlyCandles']
            assert first.startswith('2007-03-13')
    x = pd.concat(blocks).sort_values('time')
    x.index = pd.to_datetime(x.time, unit='s', utc=True).dt.tz_convert(NY)
    assert len(blocks) == 14 and x.index.is_unique and x.close.gt(0).all()
    return x.close


def noon():
    """Include warm-up for the first 52-week H.10 check. Keep it out of NY 17 history."""
    with ZipFile(CACHE / 'h10.zip') as z:
        xml = z.read('H10_data.xml').decode()
    mx = xml.split('SERIES_NAME="RXI_N.B.MX"', 1)[1].split('</kf:Series>', 1)[0]
    rows = re.findall(r'OBS_STATUS="A" OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', mx)
    h = pd.Series({pd.Timestamp(d): float(v) for v, d in rows}).sort_index().loc['1996':END]
    assert h.loc['1998':].equals(h10('MX')) and h.index[-1] == pd.Timestamp('2026-12-11')
    return h


def events(q, ipc, clock):
    """Take returns on the original calendars first. Do not bridge a missed holiday."""
    grid = pd.DataFrame({'pre': q.index.to_series().shift(), 'eq_pre': ipc.index.to_series().shift(),
                         'MXN': (1/q).pct_change(fill_method=None)*100,
                         'USDMXN': q.pct_change(fill_method=None)*100,
                         'MEXBOL': ipc.pct_change(fill_method=None)*100})
    matched = grid.pre.eq(grid.eq_pre) & grid.pre.notna()
    threshold = grid.MEXBOL.ge(2) & grid.MXN.le(-.8)
    alt = grid.MEXBOL.ge(2) & grid.USDMXN.ge(.8)
    # All observed candidates happen to have matching prior dates.
    assert not ((threshold | alt) & ~matched).any()
    z = grid.loc[matched & threshold].drop(columns='eq_pre').copy()
    z.index.name = 'event'
    z.insert(0, 'clock', clock)
    z['fx_pre'] = q.shift()
    z['fx_close'] = q
    z['ipc_pre'] = ipc.shift()
    z['ipc_close'] = ipc
    old = q.rolling('364D', closed='left').max().where((q.index-q.index[0]).days >= 364)
    z['prior_52w_max'] = old
    z['prior_252_max'] = q.shift().rolling(252).max()
    for key, col in [('high52', 'prior_52w_max'), ('high252', 'prior_252_max')]:
        z[key] = np.where(z[col].isna(), 'unknown', np.where(z.fx_close > z[col], 'yes', 'no'))
    assert z.high52.equals(z.high252)
    z['fx_week'] = 100*q.pct_change(5).shift()
    z['ipc_week'] = 100*ipc.pct_change(5).shift()
    for k in [1, 5, 6, 20, 21]:
        for label, p in [('fx', q), ('ipc', ipc)]:
            z[f'{label}_end{k}'] = p.index.to_series().shift(-k)
    for a, p in zip(COLUMNS, (1/q, q, ipc), strict=True):
        for n in H:
            z[f'{a}_{n}'] = (p.shift(-n)/p-1)*100
            z[f'{a}_delayed_{n}'] = (p.shift(-n-1)/p.shift(-1)-1)*100
    for n in H:
        assert z[f'MXN_{n}'].isna().equals(z[f'MEXBOL_{n}'].isna())
        cross = (1+z[f'MXN_{n}']/100)*(1+z[f'USDMXN_{n}']/100)
        assert np.allclose(cross.dropna(), 1)
    assert z.pre.lt(z.index.to_series()).all()
    return z, int(matched.sum()), int((matched & grid.MEXBOL.ge(2)).sum()), grid.index[alt & ~threshold]


def clock_check(z, q):
    """Check *all* positive daily signals before using clock-qualified observations."""
    tape = minutes()
    daily = ohlc('USDMXN')
    y = yahoo('USDMXN')
    assert q.loc[SWITCH:].index.equals(y.loc[SWITCH:].index)
    assert np.allclose(q.loc[SWITCH:], y.loc[SWITCH:], rtol=0, atol=1e-8)
    rows = []
    for d, r in z.iterrows():
        tests = [(k, r[f'fx_end{k}']) for k in [1, 5, 6, 20, 21]]
        for step, t in [(-1, r.pre), (0, d), *tests]:
            if pd.isna(t):
                continue
            stop = t.tz_localize(NY)+pd.Timedelta(hours=17)
            bars = tape.loc[stop-pd.Timedelta(hours=24):stop-pd.Timedelta(minutes=1)]
            if len(bars):
                assert np.isclose(bars.iloc[-1], daily.at[t, 'close'], rtol=0, atol=1e-8)
            if t < SWITCH:
                stamp = bars.index[-1]
                assert np.isclose(q[t], bars.iloc[-1], rtol=0, atol=1e-8)
                src = 'OANDA minute'
            else:
                stamp = stop-pd.Timedelta(hours=1)
                assert np.isclose(q[t], y[t], rtol=0, atol=1e-8)
                src = 'Yahoo hour'
            rows.append(dict(event=d, step=step, date=t, source=src,
                             last_bar_start_NY=stamp.strftime('%H:%M'),
                             final_hour=stamp.hour == 16, minute_bars=len(bars),
                             oanda_gap_bp=round(1e4*(bars.iloc[-1]/q[t]-1), 6) if len(bars) else np.nan,
                             yahoo_gap_bp=round(1e4*(y.get(t, np.nan)/q[t]-1), 6)))
    checks = pd.DataFrame(rows)
    checks.to_csv(CODE / 't09_clocks.csv', index=False, float_format='%.10g')
    pair = checks[checks.step.isin([-1, 0])].groupby('event')
    assert pair.size().eq(2).all()
    z['in_hour'] = pair.final_hour.all()
    z['single_mark'] = pair.minute_bars.max().eq(1)
    assert z.index[~z.in_hour].tolist() == [EARLY]
    assert checks.loc[~checks.final_hour & checks.step.isin([0, -1]), 'last_bar_start_NY'].eq('15:59').all()
    # Check outcomes separately. Never use them to select events.
    assert checks.loc[checks.event.ne(EARLY), 'final_hour'].all()
    t5 = z.at[HIGH, 'fx_end5']
    same = [100*(p[HIGH]/p[t5]-1) for p in [daily.close, y]]
    return same


def conditioning(z, q, ipc, hist):
    """Both reference states end on 17 Dec, before either move on Friday."""
    closings = z.loc[z.in_hour & z.index.to_series().lt(END)]
    rankings = {}
    references = {}
    for label, a in [('USDMXN', q), ('MEXBOL', ipc)]:
        main = states(label, px=a, local=label == 'MEXBOL')
        target = main.loc[PRE]
        references[label] = target
        for kind, subset in [('NY 17', closings), ('H.10 noon check', hist)]:
            noon_panel = kind != 'NY 17'
            panel = (states(label, px=noon(), local=True)
                     if noon_panel and label == 'USDMXN' else main)
            df = panel.loc[subset.pre].copy()
            df.index = subset.index
            df['event'] = subset.index
            df['context'] = 'USDMXN closing high · ' + subset.high52
            df['high52'] = subset.high52
            df['USDMXN_signal'] = subset.USDMXN
            df['MEXBOL_signal'] = subset.MEXBOL
            k = 'fx' if label == 'USDMXN' else 'ipc'
            for n in H:
                df[f'end{n}'] = subset[f'{k}_end{n}']
                df[f'plus{n}'] = subset[f'{label}_{n}']
            assert df.pre.lt(df.event).all()
            venue = ('Mexico local cash' if label == 'MEXBOL' else
                     'H.10 noon NY' if noon_panel else 'last hour ending 17:00 NY')
            basis = ('H.10 noon proxy for the trigger. ' if noon_panel else 'NY 17:00 FX trigger. ')
            description = (f'{basis}{label}, {venue}. Signal-day close to +5 and +20 own-market '
                           'closes, simple %. Pre-state at prior close. Reference is 17 Dec 2026 '
                           'before the 18 Dec signal. Positive USDMXN means peso weakness. '
                           '[Clocks, sources and +5 ranking](t09_audit.md)')
            record('09', label, df, target, ['plus5', 'plus20'], description,
                   label=f'{label} · {kind}')
            if not noon_panel:
                rankings[label] = nearest(df, target, ['plus5'], k=7)
    return rankings, references


def moves(frame, key):
    return ' / '.join(fmt(frame[f'{key}_{h}']) for h in H)


def summary(label, frame, delayed=False):
    ext = '_delayed' if delayed else ''
    counts = ' / '.join(str(frame[f'MXN{ext}_{h}'].count()) for h in H)
    med = frame.median(numeric_only=True)
    return [label, counts, *(moves(med, key+ext) for key in COLUMNS)]


HEAD = ['Filter', 'n', 'MXN %', 'USDMXN %', 'MEXBOL %']


def dated_rows(z, proxy):
    rows = []
    for d, r in z.iterrows():
        if proxy:
            read = 'Noon'
        elif not r.in_hour:
            read = '15:59, excluded'
        elif r.single_mark:
            read = 'Single print'
        else:
            read = 'NY 17'
        rows.append([str(d.date()), read, r.high52, fmt(r.MXN), fmt(r.MEXBOL),
                     moves(r, 'MXN'), moves(r, 'USDMXN'), moves(r, 'MEXBOL')])
    return table(['D0', 'FX', '52w high', 'MXN D0', 'IPC D0', 'MXN +5 / +20',
                  'USDMXN +5 / +20', 'IPC +5 / +20'], rows)


def plot(z):
    fig, left = chart('Just one verified 52-week closing high in six prior divergences',
                      'Cumulative % from signal to +5 and +20 own-market closes   ·   FX at 17:00 NY, MEXBOL at local close',
                      height=4.85)
    left.set_position([.19, .22, .345, .56])
    right = fig.add_axes([.595, .22, .37, .56])
    dates = [d.strftime('%d %b %Y') for d in z.index]
    dates[-1] += '  *'
    for ax, field, name, limits, ticks in [
            (left, 'MXN', 'Peso return in USD', (-5, 4.5), [-4, -2, 0, 2, 4]),
            (right, 'MEXBOL', 'MEXBOL in MXN', (-22.5, 11), [-20, -15, -10, -5, 0, 5, 10])]:
        ax.grid(False)
        ax.grid(axis='x')
        ax.set_xlim(*limits)
        ax.set_xticks(ticks)
        ax.set_ylim(len(z)-.45, -.65)
        ax.set_yticks(np.arange(len(z)))
        if ax is left:
            ax.set_yticklabels(dates)
            ax.get_yticklabels()[-1].set_weight('bold')
        else:
            ax.set_yticklabels([])
        ax.set_title(name, fontsize=10.5, pad=10)
        ax.axvline(0, color='#7690a2', linewidth=1)
        ax.axhspan(len(z)-1.45, len(z)-.53, color='#edf4f5', zorder=-1)
        for i, (_, r) in enumerate(z.iterrows()):
            first, last = r[f'{field}_5'], r[f'{field}_20']
            if pd.notna(last):
                ax.plot([first, last], [i, i], color='#a8b8c4', linewidth=1.45, zorder=1)
            for k, v, marker, col in [(5, first, 'o', TEAL), (20, last, 'D', BRICK)]:
                if pd.isna(v):
                    continue
                ax.scatter(v, i, color=col, s=44 if k == 5 else 34, marker=marker,
                           edgecolor='white', linewidth=.7, zorder=3, label=f'+{k}' if i == 0 else None)
                # Put the values on the two outside ends of the pair.
                low = (k == 5 and (pd.isna(last) or first < last)) or (k == 20 and last <= first)
                ax.annotate(fmt(v, 1), (v, i), xytext=(-6 if low else 6, 0), va='center',
                            ha='right' if low else 'left', textcoords='offset points',
                            fontsize=8.5, color=col,
                            bbox=dict(facecolor='white' if i < len(z)-1 else '#edf4f5',
                                      edgecolor='none', pad=.1))
            if pd.isna(last):
                ax.text(first+.075*(limits[1]-limits[0]), i, '+20 pending',
                        fontsize=8.5, color=GREY, va='center')
        ax.tick_params(axis='y', pad=10)
        ax.tick_params(axis='x', labelsize=8.5)
    fig.legend(*left.get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(.025, .852),
               ncols=2, fontsize=9.0, handletextpad=.25, columnspacing=.7, borderaxespad=0)
    finish(fig, '09', '* USDMXN at 52-week high. Insufficient history in Sep 2002. Two early single-print FX bars. '
           'OANDA and Yahoo to 18 Dec 2026.')


def detail(daily, hist, core, ranks, targets, same):
    tagged = daily.loc[daily.index < END]
    hi = core[core.high52.eq('yes')]
    check = hist[hist.high52.eq('yes')]
    fixed = core.loc[~core.single_mark]
    ups = [f"{(core[f'{a}_{h}']>0).sum()}/{core[f'{a}_{h}'].count()}" for a in COLUMNS for h in H]
    sensitivity = table(HEAD, [
        summary('NY 17 · all', core),
        summary('NY 17 · 52w closing high', hi),
        summary('NY 17 · multi-print signals since 2005', fixed),
        summary('NY 17 · delayed entry', core, True),
        summary('Daily labels incl. Nov 2003', tagged),
        summary('H.10 noon · all', hist),
        summary('H.10 noon · 52w high', check),
    ])
    ranked = []
    for i in range(len(core)):
        row = [i+1]
        for key in ['USDMXN', 'MEXBOL']:
            r = ranks[key].iloc[i]
            row.extend([str(r.event.date()), fmt(r.distance, 2, False), fmt(r.plus5), fmt(r.plus20)])
        ranked.append(row)
    ranking = table(['#', 'FX signal', 'Distance', 'USDMXN +5', '+20',
                     'IPC signal', 'Distance', 'IPC +5', '+20'], ranked)
    fx, equity = targets['USDMXN'], targets['MEXBOL']
    description = f"""# Mexico · Separate the joint move from the closing high

[Scan](../stands_out.md) · [Dates and outcomes](t09_dates.csv) · [FX clocks](t09_clocks.csv) · [Intraday sources](t09_sources.csv) · [Market sources](market_sources.csv) · [C12 splits](t09_states.md)

## What was observable on 18 December

USDMXN closed at {daily.at[END, 'fx_close']:.4f} at 17:00 NY, above the prior 52-week closing maximum of {daily.at[END, 'prior_52w_max']:.4f}. It rose {fmt(daily.at[END, 'USDMXN'], signed=False)}% from 17 Dec, equivalent to {fmt(daily.at[END, 'MXN'])}% for MXN in USD. The S&P/BMV IPC rose {fmt(daily.at[END, 'MEXBOL'], signed=False)}% in local currency to {daily.at[END, 'ipc_close']:,.2f}. The equity close precedes the FX cut.

**Both reference dates are 17 Dec.** Over the last 5 / 21 closes, USDMXN moved {fmt(fx.w)}% / {fmt(fx.m)}% and stocks moved {fmt(equity.w)}% / {fmt(equity.m)}%. USDMXN was above both its 50- and 200-session means. The IPC was below its 50 and above its 200. USDMXN 20-day RV was {fx.rv:.2f}× its trailing median. The only other case with a falling USDMXN week and rising month was 20 Oct 2008. Its {core.at[pd.Timestamp('2008-10-20'), 'fx_rv']:.2f}× RV makes it a poor match.

CFTC leveraged funds (CME code 095741) held a net long of {int(fx.net):,} MXN futures as of Monday 14 Dec, published 16 Dec. The 16 Dec observation released Friday 18 Dec was +13,509 contracts. Only the earlier report was available at Thursday’s close. There is no matching equity-index TFF series. For the US 2y control, use the last available CMT mark by the NY 17:00 pre-close. Lag US controls one US calendar day for noon and Mexican cash marks to avoid uncertainty over same-day publication.

## How much the clock matters

Medians in %, each cell **+5 / +20**, from the signal-day close to each market’s own fifth and twentieth subsequent closes. In the delayed row enter at the first subsequent close and hold for another five or twenty sessions, ending at +6 or +21. No carry, dividends, bid/ask or financing. In the NY 17 sample MXN rose in {ups[0]} at +5 and {ups[1]} at +20. IPC rose in {ups[4]} and {ups[5]}. Small samples and opposite signs on either side of the central observations make the +5 FX median unstable.

{sensitivity}

For the 25 Nov 2026 signal, the fifth close fell on 2 Dec for both markets. The common FX history changes source on that date. The peso gained {fmt(hi.MXN_5.iloc[0], signed=False)}% on the combined series, {fmt(same[0], signed=False)}% using OANDA throughout and {fmt(same[1], signed=False)}% using Yahoo throughout. Only {int((price('USDMXN').index > HIGH).sum())} FX and {int((price('MEXBOL').index > HIGH).sum())} IPC closes followed by the cutoff.

## NY close candidates

Require IPC up at least 2% and MXN in USD down at least 0.8%, both from the same previous trading date. Test the exact reciprocal FX move, 100 × (prior USDMXN / current USDMXN − 1). Taking USDMXN up at least 0.8% instead produces the same NY dates here. Both markets are observed on the same date at different times. A closing high requires a USDMXN close above every available close in the preceding 364 calendar days, with a full year of history. Using the prior 252 marks gives identical labels on the candidates. Intraday spikes do not enter this test.

From 7 May 2002 through 18 Dec 2026, 5,995 sessions had matching previous dates and 206 cleared the equity hurdle. Eight daily labels cleared both hurdles, including 18 Dec. All eight had matching prior dates. Applying the [C12 last-hour rule](https://github.com/mayank201181/Claudemacrotrades/blob/{PINS['c12']}/research/c12/code/early_sources.md) to both sides of the FX signal removes one date. The last available one-minute quote starts at 15:59 NY on both 11 and 12 Nov 2003. The 20 Sep 2002 and 4 Jun 2003 quotes started at 16:48 and 16:58 respectively, each the only print in its daily bar. The earliest date qualified as a high at H.10 noon but has less than a year of NY 17 history. The full signal comes after the equity close. D0 IPC exposure assumes a fill before FX confirmation.

D0 changes start at the prior close. All other changes start at D0 and end five or twenty subsequent observed closes later, in %. Every endpoint date is in the ledger. For example, the fifth FX close after 24 Apr 2009 fell on 1 May and the fifth local equity close on 4 May. An em dash denotes an unfinished horizon.

{dated_rows(daily, False)}

The [clock ledger](t09_clocks.csv) checks the OANDA daily close against the last archived minute before 17:00 NY. It reports the bar start and the difference between each provider and the selected quote in return bp. Yahoo’s 16:00 hourly bar ends at 17:00. Early single prints verify the last available mark only. USDMXN RV and trend use the shared daily history, which includes earlier winter approximations. The published Dukascopy metadata dates its first hourly MXN quote to March 2007.

## Nearest pre-states with five closes available

Separate C12 rankings by asset, with the 17 Dec 2026 state as reference. Outcomes in % run from signal close through the fifth or twentieth subsequent close. These ranks include the recent high because only +5 is required. The [full-window ranking](t09_states.md) requires both outcomes. The FX ranking has only two earlier TFF observations, so the positioning scale is particularly fragile.

{ranking}

## Independent H.10 noon screen

The Federal Reserve H.10 series runs through 11 Dec, stale by 7 days. Screen 2 Jan 1998 through that date, using 1996–97 only for the FX warm-up. Of 6,568 observations with matching previous dates, 316 cleared the IPC hurdle. Seventeen cleared both. The quote-direction shortcut would add 28 Aug 1998. Four of the six historical NY 17 signals also pass at noon. Noon FX is known before the cash close and holiday schedules differ. These windows describe a separate set of events and cannot fill 18 Dec. The C12 reference remains the 17 Dec NY close.

D0 compares each market’s prior mark to its mark on the event date. Changes in % run from then through the fifth and twentieth subsequent H.10 noon fixes and IPC cash closes respectively.

{dated_rows(hist, True)}
"""
    (CODE / 't09_audit.md').write_text(description)


def main():
    verify()
    q, ipc = price('USDMXN'), price('MEXBOL')
    assert q.index[-1] == ipc.index[-1] == END
    daily, n, spikes, extras = events(q, ipc, 'NY daily label')
    hist, m, noon_spikes, noon_extras = events(noon(), ipc, 'H.10 noon')
    assert (n, spikes, len(daily), len(extras)) == (5995, 206, 8, 0)
    assert (m, noon_spikes, len(hist)) == (6568, 316, 17)
    assert noon_extras.tolist() == [pd.Timestamp('1998-08-28')]
    same = clock_check(daily, q)
    assert daily.loc[END, 'pre'] == PRE and daily.loc[END, 'in_hour']
    assert daily.index[daily.high52.eq('yes')].tolist() == [HIGH, END]
    assert daily.index[daily.high52.eq('unknown')].tolist() == [pd.Timestamp('2002-09-20')]
    assert hist.high52.eq('yes').sum() == 4 and hist.high52.ne('unknown').all()
    assert hist.loc[pd.Timestamp('2002-09-20'), 'high52'] == 'yes'
    active = (daily.index < END) & daily.in_hour
    daily['included'] = active
    hist['included'] = True
    core = daily.loc[active].copy()
    assert len(core) == 6 and core.MXN_20.count() == 5 and core.MXN_5.count() == 6
    assert (~core.single_mark).sum() == 4 and len(core.index.intersection(hist.index)) == 4
    assert core.index[core.fx_week.lt(0)].tolist() == [pd.Timestamp('2008-10-20')]
    assert core.fx_week.gt(0).sum() == 5
    assert core.at[HIGH, 'fx_end5'] == core.at[HIGH, 'ipc_end5'] == SWITCH
    assert core.MXN_5.lt(0).sum() == 3
    assert core.MXN_5.median() < 0 < core.MXN_delayed_5.median()
    pd.concat([daily, hist]).to_csv(CODE / 't09_dates.csv', float_format='%.10g')
    ranks, targets = conditioning(daily, q, ipc, hist)
    assert all(len(x) == 6 for x in ranks.values())
    px = states('USDMXN')
    core['fx_rv'] = px.rv.shift().reindex(core.index)
    assert len(core[core.fx_week.lt(0) & px.m.shift().reindex(core.index).gt(0)]) == 1
    assert (px.loc[PRE, 'net'], px.loc[END, 'net']) == (52756, 13509)
    assert px.loc[END, 'released'] == END and px.loc[PRE, 'released'] == END-pd.Timedelta(days=2)
    assert px.loc[PRE, 'report'] == END-pd.Timedelta(days=4)
    assert px.loc[END, 'report'] == END-pd.Timedelta(days=2)
    assert px.loc[PRE, 'w'] < 0 < px.loc[PRE, 'm']
    assert px.loc[PRE, 'w_start'] == pd.Timestamp('2026-12-10')
    assert fmt(px.loc[PRE, 'rv'], signed=False) == '1.22'
    assert fmt(core.loc[pd.Timestamp('2008-10-20'), 'fx_rv'], signed=False) == '8.83'
    assert (px.loc[PRE, ['ma50', 'ma200']].astype(float) == 1).all()
    assert (targets['MEXBOL'].ma50, targets['MEXBOL'].ma200) == (0, 1)
    plot(core)
    detail(daily, hist, core, ranks, targets, same)
    grid = table(HEAD, [
        summary('Also a 52w high', core[core.high52.eq('yes')]),
        summary('All divergences', core),
        summary('↳ Prior USDMXN week down', core[core.fx_week.lt(0)]),
        summary('↳ Prior USDMXN week up', core[core.fx_week.gt(0)]),
    ])
    live = daily.loc[END]
    body = f"""**Only one confirmed prior closing high.** On 18 Dec, MEXBOL rose {fmt(live.MEXBOL, signed=False)}% from 17 Dec while MXN fell {fmt(-live.MXN, signed=False)}%. USDMXN closed at {live.fx_close:.4f}, above the prior 52 weeks of closes. On 25 Nov, the only verified precedent, both the peso and stocks gained through 2 Dec. Its +20 is still open.

MEXBOL up ≥2% and MXN down ≥0.8% on the same date. Medians from signal close through **+5 / +20** own-market closes, May 2002–18 Dec 2026. FX uses the last hour ending 17:00 NY, stocks the earlier local close. The prior week spans five sessions ending at the close before the signal.

{grid}

USDMXN fell {fmt(-targets['USDMXN'].w, signed=False)}% from 10 to 17 Dec. Only 20 Oct 2008 followed a down week, with FX RV at 8.83× its prior median versus 1.22× on 17 Dec. Leveraged MXN longs fell from 52.8k to 13.5k net between the 14 and 16 Dec reports, the latter published Friday.

MXN weakened in 3/6 by +5. Waiting for the next close and holding five sessions flips its median to {fmt(core.MXN_delayed_5.median())}%. Two early signals rely on single prints. A seventh candidate ended at 15:59 NY and is excluded. [Dates, noon check and positioning](code/t09_audit.md)"""
    publish('09', title='Mexico · Peso weakness alongside a stock rally', body=body,
            headline='Only 25 Nov 2026 previously combined a verified USDMXN 52-week closing high, '
                     'MEXBOL up ≥2% and MXN down ≥0.8%. From that close through +5 on 2 Dec, MXN gained '
                     '0.38% and MEXBOL gained 0.99%.',
            n=1, caveat='No +20 yet for the one high. Six prior divergences, two with single-print FX '
                        'marks and one with an incomplete 52-week history.',
            assets=['USDMXN', 'MEXBOL'],
            wanted=['Mexico · Earlier liquid USDMXN final-hour quotes and a synchronous IPC mark. '
                    'Dukascopy USDMXN hourly bids for Oct 2008 returned HTTP 429.'])


if __name__ == '__main__':
    main()
