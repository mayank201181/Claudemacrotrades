"""Read issuer histories in memory and release only aggregate descriptive statistics."""
import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from drivers_live.build import completed_day
from hybrid.ny_fx import _canonical_rows, DUKA, YAHOO
from scripts.freshness import prior_close
from .engine import PAIRS, CLOCKS, aggregate, deadline
from .matched import matched
from . import expansion, diagnostics as diag
from .desk_clock import completed_dxy, ice_weekly_close

START = pd.Timestamp('2016-07-11')
SCOPE = 'Japan and Irish UCITS. Dedicated US mandates include hedges in coverage. Global funds are separate.'
FINDING = 'DXY +1w study · 96% of shuffles and 82% of lag placebos beat flow on 46 matched weeks. No validated lead.'
LABEL = 'DESCRIPTIVE ONLY'


def scope(excluded):
    names = {'amone': 'AM One', 'amova': 'Amova', 'smdam': 'Sumitomo Mitsui DS'}
    if not excluded:
        return SCOPE
    return 'Incomplete coverage. Unavailable publishers include ' + ', '.join(
        names[k] for k in excluded) + '. ' + SCOPE


def markets(root, now, *, gbp=False):
    """Reuse trusted session bars only. No daily FX snapshots or H.10 fallback."""
    with diag.stage('fx_metadata'):
        with (root / 'coverage.csv').open(encoding='utf-8-sig', newline='') as fh:
            rows = {}
            for row in csv.DictReader(fh):
                key = row['asset']
                if key in rows:
                    raise diag.Fault('fx_metadata')
                rows[key] = row
    series = {}
    for sym in (('USDJPY','EURUSD','DXY','GBPUSD') if gbp else ('USDJPY','EURUSD','DXY')):
        file = root / 'bars' / (sym + '.csv')
        with diag.stage('fx_metadata'):
            row = rows[sym]
            source = row['source']
            count = int(row['rows'])
            if not count or not row['first'] or not row['last'] or not file.is_file():
                raise diag.Fault('fx_metadata')
        with diag.stage('fx_calendar'):
            cutoff = completed_day(sym, now)
        if sym == 'DXY':
            if not source.startswith('Yahoo chart | DX-Y.NYB '):
                raise diag.Fault('fx_index_source')
            with diag.stage('fx_index_bars'):
                q = pd.read_csv(file, index_col='date', parse_dates=True).close
                if (not isinstance(q.index, pd.DatetimeIndex) or not q.index.is_unique
                        or not q.index.is_monotonic_increasing or not np.isfinite(q).all()
                        or not q.gt(0).all()):
                    raise diag.Fault('fx_index_bars')
                if (count!=len(q) or row['first']!=str(q.index[0].date())
                        or row['last']!=str(q.index[-1].date())):
                    raise diag.Fault('fx_metadata')
            with diag.stage('fx_calendar'):
                series[sym] = completed_dxy(q, now)
        else:
            if not source.startswith(('Dukascopy BID hourly -> 17:00', 'Yahoo chart 60m -> 17:00')):
                raise diag.Fault('fx_source')
            with diag.stage('fx_bars'):
                bars = _canonical_rows(file, cutoff.isoformat(), row)
                # The shared reader assigns NATIVE when the sidecar disagrees.
                if any(v.source not in (DUKA, YAHOO) for v in bars.values()):
                    raise diag.Fault('fx_metadata')
                series[sym] = pd.Series({pd.Timestamp(k): v.close for k, v in bars.items()},
                                        dtype=float).sort_index()
        # The sealed vault can hold less than the study's 2016 panel (capped hourly
        # sources). Publish from the shared FX start instead of failing, but never
        # with under ~13 months of history.
        if not len(series[sym]) or series[sym].index[0] > pd.Timestamp(now.date()) - pd.Timedelta(days=400):
            raise diag.Fault('fx_history_short')
    return series


def calendar_start(quotes):
    """START, or the first Monday on which every FX quote exists, whichever is later."""
    first = max([START] + [q.index[0] for q in quotes.values() if len(q)])
    return first if first.weekday()==0 else first + pd.offsets.Week(weekday=0)


def carry(panel, rows):
    """Prepend previously published values dated before this panel's first row."""
    if panel.empty:
        return panel
    old = {pd.Timestamp(r['date']): {k: v['value'] for k, v in r['series'].items()}
           for r in rows if pd.Timestamp(r['date']) < panel.index[0]}
    if not old:
        return panel
    prefix = pd.DataFrame.from_dict(old, orient='index').reindex(columns=panel.columns).astype(float)
    return pd.concat([prefix.sort_index(), panel])


def distribution(v):
    return pd.DataFrame({'value':v,'pct':v.rank(pct=True)*100,
                         'z':(v-v.mean())/v.std(ddof=1) if v.count()>1 and v.std()>0 else np.nan})


def finite(v):
    return round(float(v), 9) if pd.notna(v) and np.isfinite(v) else None


def weekly_close(prices, is_fx):
    """Use Friday, or a holiday's prior close. Do not bridge an unexpected missing Friday."""
    if not is_fx:
        return ice_weekly_close(prices)
    out = {}
    for stamp, value in prices.items():
        f = stamp + pd.offsets.Week(weekday=4) if stamp.weekday()!=4 else stamp
        # A holiday Friday requires the immediately preceding session.
        # A missing Thursday does not authorise a Wednesday close.
        if stamp.date() == prior_close((f + pd.Timedelta(days=1)).date(), 'FX', 'daily'):
            out[f] = value
    return pd.Series(out, dtype=float)


def statistics(df, markets=None, previous=()):
    rows = {d:dict(date=d.date().isoformat(), series={}) for d in df.index}
    for key, v in df.items():
        stats = distribution(v)
        if markets is not None:
            a = distribution(v.rolling(4, min_periods=4).mean())
            stats[['avg4','pct4','z4']] = a
            pair = PAIRS.get(key)
            if pair in markets:
                closes = weekly_close(markets[pair], True).reindex(v.index)
                m = closes.pct_change(fill_method=None)*100
                start = markets[pair].index[0]
                if previous and start > v.index[0]:
                    # Carry published returns whose base rolled out of the
                    # source. Keep new gaps inside its coverage missing.
                    old = pd.Series({pd.Timestamp(r['date']): r['series'][key]['fx_pct']
                                     for r in previous}, dtype=float)
                    rolled = (v.index - pd.Timedelta(weeks=1) < start)
                    m = m.mask(m.isna() & rolled & ((v.index < start) | closes.notna()), old)
                stats['fx_pct'], stats['fx_rank'] = m, m.rank(pct=True)*100
        for d, vals in zip(v.index, stats.to_numpy()):
            rows[d]['series'][key] = dict(zip(stats.columns, map(finite, vals)))
    if markets is not None:
        px = weekly_close(markets['DXY'], False).reindex(df.index)
        index = px/px.dropna().iloc[0]*100
        start = markets['DXY'].index[0]
        if previous and start > df.index[0]:
            old = pd.Series({pd.Timestamp(r['date']): r['dxy'] for r in previous}, dtype=float).reindex(df.index)
            # Join only at a common observation, on the existing index base.
            anchor = index.where(old.notna()).first_valid_index()
            if anchor is None:
                raise diag.Fault('history_lost')
            index = (index * (old.at[anchor] / index.at[anchor])).mask(df.index < start, old)
        for d, v in index.items():
            rows[d]['dxy'] = finite(v)
    return list(rows.values())


def document(funds, frames, quotes, now, previous=None, *, optional=None, booked=None, ready=False, excluded=()):
    # Common cutoff for the daily table. The effective as-of for each origin is independent.
    rates = dict(JPY=quotes['USDJPY'], EUR=1 / quotes['EURUSD'])
    if 'GBPUSD' in quotes:
        rates['GBP'] = 1 / quotes['GBPUSD']
    origins = {}
    cutoff = pd.Timestamp(completed_day('USDJPY', now))
    for origin, pair in PAIRS.items():
        members = [f for f in funds if f['origin']==origin]
        if not members:
            origins[origin] = dict(as_of=None, due=None, next_due_utc=None, stale_days=None,
                                   status='unavailable', pair=pair)
            continue
        last = min(min(frames[f['id']].index[-1] for f in members), cutoff)
        for currency in {f['currency'] for f in members} - {'USD'}:
            last = min(last, rates[currency].index[-1])
        origins[origin] = dict(**deadline(*CLOCKS[origin],last.date(),now), pair=pair)
    start = calendar_start(quotes)
    daily, weekly, events, frame = aggregate(funds,frames,rates,cutoff,start)
    # Later-inception Japanese coverage can leave long Europe-only prefixes.
    # They are not valid observations for the two-origin rank or z-score.
    for panel in (daily, weekly):
        panel['total'] = panel.total.where(panel[['Japan','Europe']].notna().all(axis=1))
    # Missing tail stays missing. Never update last observation on the strength of a run alone.
    daily = daily.loc[:daily.total.last_valid_index()]
    weekly = weekly.loc[:weekly.total.last_valid_index()]
    if previous:
        # A rolling FX window (Yahoo hourly keeps 730 days) can move the start
        # forward. Keep every published observation before it, verbatim.
        daily, weekly = carry(daily, previous['daily']), carry(weekly, previous['weekly'])
    if (daily.empty or weekly.empty or daily.total.count() < 250 or weekly.total.count() < 52
            or weekly.total.tail(13).isna().sum() > 2):
        raise diag.Fault('aggregate_coverage')
    cov = expansion.coverage(funds, frames, rates, daily.index[-1], optional, booked, ready)
    doc = dict(version=1, coverage=cov, generated_utc=now.astimezone(timezone.utc).isoformat(timespec='seconds'),
               as_of=str(daily.index[-1].date()), week_end=str(weekly.index[-1].date()),
               verdict=LABEL, scope=scope(excluded), finding=FINDING, origins=origins,
               issuer_http=diag.counts, excluded_issuers=list(excluded),
               matched_4w=matched(funds, frames, rates, events, frame, weekly),
               thresholds={'low':None,'high':None}, daily=statistics(daily),
               weekly=statistics(weekly, quotes, (previous or {}).get('weekly', ())))
    if previous:
        old_mu = previous['coverage']['mufg']
        mu = cov['mufg']
        # MUFG joining for the first time revises Japan history once (coverage gained).
        joined = old_mu['registered'] and old_mu['failed'] == old_mu['registered'] and mu['failed'] == 0
        # A publisher newly unavailable leaves with all its classes and is named
        # in excluded_issuers and the scope line. Any other class loss fails.
        dropped = set(excluded) - set(previous.get('excluded_issuers', []))
        if (old_mu['registered'] - old_mu['failed'] > mu['registered'] - mu['failed']
                or (previous['coverage']['classes'] > cov['classes'] and not dropped)):
            raise diag.Fault('coverage_lost')
        for name in ([] if joined else ['daily','weekly']):
            rows = {r['date']: r for r in doc[name]}
            for old in previous[name]:
                row = rows.get(old['date'])
                if not row or any(v['value'] is not None and row['series'][key]['value'] is None
                                  for key,v in old['series'].items()):
                    raise diag.Fault('history_lost')
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--previous', type=Path)
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    diag.counts = diag.empty()
    from .sources import robots
    robots.cache_clear()
    try:
        with diag.stage('fx_metadata'):
            quotes = markets(Path(os.environ['NY17_TECHNICALS_ROOT']), now, gbp=True)
    except diag.Fault:
        if args.previous is None and os.environ.get('FLOWS_SAFE'):
            expansion.check_first_mufg()
        raise
    with diag.stage('previous_receipt'):
        prior = json.loads(args.previous.read_text()) if args.previous else None
    with diag.stage('source_required'):
        funds, frames, optional, excluded = expansion.history(previous=prior)
    with diag.stage('private_store'):
        booked, ready = expansion.private_capture(funds, frames, now, prior)
    with diag.stage('aggregate'):
        doc = document(funds, frames, quotes, now, prior, optional=optional,
                       booked=booked, ready=ready, excluded=excluded)
    with diag.stage('audit_schema'):
        from .audit import validate
        validate(doc)
    with diag.stage('output'):
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / 'flows.json').write_text(json.dumps(doc, allow_nan=False,separators=(',',':'))+'\n')


if __name__ == '__main__':
    diag.guarded(main, 'startup')
