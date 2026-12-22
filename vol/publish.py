"""Construct a compact, price-free inventory and morning briefing."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

from hybrid.audit_output import public_bridge_sources
from .cboe import overdue
from .dtcc import SOURCE as DTCC_FX_SOURCE
from .engine import TENORS, dump
from .quality import problem

MATURITY = dict(zip(TENORS, ('1W','2W','1M','2M','3M','6M','1Y')))
META = ('symbol name unit asset_class provider source fixing first_date last_date stale status '
        'fx_history fx_coverage bridge_dates bridge_sources bridge_status range_source range_first range_last ohlc_rows latest_local_closed_date provisional_as_of range_first_date range_last_date highlow_source highlow_first_date highlow_last_date '
        'range_status range_reason reason aliases chips groups rows hl_rows range_rows expected_lag_days').split()
TRAVEL = ('symbol tenor cohort full recent delta change_pct lo hi sig n neff end unit reading').split()


def brief_and_coverage(out, metadata, result, as_of, previous=None, *, samples=None):
    by_symbol = {m['symbol']: m for m in metadata}
    prior = {}
    if previous and (previous/'vol.json').is_file():
        prior = {m['symbol']: m for m in json.loads((previous/'vol.json').read_text())['universe']}
    coverage = Counter(universe=len(metadata), series_tenors=0, with_outcome=0, with_range=0,
                       with_iv=0, with_both=0, with_neither=0, provisional=0, provisional_ranges=0,
                       entry_priced_ranges=0, variance_pnl=0)
    universe, extremes = [], {'iv': [], 'iv_rv': []}
    first, last = None, None
    for asset in result['assets']:
        symbol = asset['symbol']
        detail = json.loads((out/'assets'/(symbol+'.json')).read_text())
        meta = by_symbol[symbol]
        row = {k:v for k,v in meta.items() if k in META and k not in ('bridge_dates', 'bridge_sources')}
        if asset['status'] == 'carried' and not meta.get('fx_history'):
            older = prior.get(symbol, {})
            row.update({k: older[k] for k in ('bridge_dates', 'bridge_sources') if k in older})
        elif not meta.get('fx_history'):
            row.update(public_bridge_sources(meta))
        row.update(symbol=symbol, unit=asset['unit'], stale=asset['stale'], status=asset['status'],
                   last_date=asset['date'])
        universe.append(row)
        date0 = row.get('first_date')
        if date0: first = min(first or date0, date0)
        if asset['date']: last = max(last or asset['date'],asset['date'])
        for tenor, d in detail['tenors'].items():
            t=int(tenor)
            iv_info = d.get('iv_info') or {}
            if iv_info.get('provider') == DTCC_FX_SOURCE:
                last_print = iv_info.get('history_end') or iv_info.get('date')
                if last_print:
                    row.setdefault('dtcc_last_print', {})[tenor] = last_print
            cur=d['current']
            if samples and row.get('asset_class') == 'fx':
                row.setdefault('dtcc_samples', {})[tenor] = samples.cell(symbol, t, iv_info, cur, asset['stale'])
            realised=cur.get('terminal_abs') is not None
            iv=cur.get('iv') is not None
            coverage.update(series_tenors=1, with_outcome=int(realised), with_range=int(cur['range'] is not None),
                            with_iv=int(iv),with_both=int(realised and iv), with_neither=int(not realised and not iv),
                            provisional=int(d.get('provisional') is not None),
                            provisional_ranges=int((d.get('provisional') or {}).get('range') is not None),
                            entry_priced_ranges=int(cur.get('ratio') is not None), variance_pnl=int(d['swap']['n']>0))
            if asset['stale'] or not iv: continue
            # Even when spot is fresh, neither IV nor IV/RV is current if the
            # daily fixing is late. Leave report-based last prints unchanged.
            provider = cur.get('iv_source') or iv_info.get('provider') or ''
            if provider.startswith('Cboe ') and overdue(cur.get('iv_date'), as_of):
                continue
            if problem(detail, t):  # too few prints, or its own curve contradicts it: shown on the tab, never ranked
                continue
            for field in extremes:
                info=d['percentiles'][field]['full']
                p,n=info['p'],info['n']
                if cur.get(field) is None or p is None or n<1: continue
                # Ranking IV/RV combines two marks. Preserve their dates in the reading.
                label=f"{cur['iv']:.2f}% IV" if field=='iv' else f"{cur['iv_rv']:.2f}× IV / close-to-close RV"
                close_date=cur['iv_date'] if field=='iv' else cur['end']
                base=f"{symbol} {MATURITY[t]} {label} ranks at the {p:.1f} percentile over {n:,} prior observations."
                if field=='iv_rv' and cur['iv_date']!=close_date:
                    base+=f" IV {cur['iv_date']}, realised through {close_date}."
                extremes[field].append(dict(symbol=symbol,tenor=t,metric=field,value=cur[field],p=p,n=n,
                                            date=close_date,iv_date=cur['iv_date'],reading=base))
    brief=dict(as_of=as_of)
    if samples: brief["dtcc_compare"] = samples.brief(universe)
    for field,rows in extremes.items():
        # Wide historical support breaks percentile ties; symbol then tenor keeps the feed stable.
        for side,sign in [('high',-1),('low',1)]:
            brief[field+'_'+side]=sorted(rows,key=lambda r:(sign*r['p'],-r['n'],r['symbol'],r['tenor']))[:10]
    changes=[r for r in result['evolving'] if (r['metric'],r['tenor'],r['cohort'])==('range',21,'1Y')]
    for label,more in [('travelling_more',True),('travelling_less',False)]:
        subset=[r for r in changes if r['delta']>0] if more else [r for r in changes if r['delta']<0]
        subset.sort(key=lambda r:((-1 if more else 1)*r['change_pct'],r['symbol']))
        brief[label]=[{k:r[k] for k in TRAVEL} for r in subset[:10]]
    return universe,{**coverage,'first_date':first,'last_date':last},brief


def cboe_rows(marks, coverage):
    source={(r['symbol'],r['session_tenor']):r for r in coverage if r['session_tenor']}
    return [dict(symbol=key[0],tenor=key[1],iv=iv*100.,date=day,n=None,
                 available_date=(date.fromisoformat(day)+timedelta(days=1)).isoformat(),
                 provider='Cboe '+source[key]['index'],timing='Published daily option-strip index')
            for key, days in marks.items() for day,iv in sorted(days.items())]


def public_cboe(rows):
    # The native volatility figure is a single current derived option-strip volatility (%).
    return [{**r,'last_iv':None if r['last_iv'] is None else r['last_iv']*100} for r in rows]
