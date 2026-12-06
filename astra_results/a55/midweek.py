"""Replay a Singapore morning using only Fed releases issued before that instant."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from unittest.mock import patch
from datetime import date, datetime, time, timedelta
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from hybrid import collect, fx_bridge, fx_sources
from hybrid.daily import completed_date
from hybrid.transport import get_bytes
from vol import sources as vol


@contextmanager
def replay_inputs(folder, offline):
    """Archive exact HTTP response bytes privately; an offline replay never queries a provider."""
    if not folder:
        if offline:
            raise ValueError("--offline requires --private-inputs")
        yield
        return
    folder = folder.resolve()
    repo = Path(__file__).resolve().parents[2]
    if folder.is_relative_to(repo):
        raise ValueError("Store private HTTP inputs outside the repository")
    folder.mkdir(parents=True, exist_ok=True)
    original = get_bytes
    def capture(url, **options):
        path = folder / sha256(url.encode()).hexdigest()
        if path.exists():
            return path.read_bytes()
        if offline:
            raise ValueError("Missing private replay input")
        body = original(url, **options)
        path.write_bytes(body)
        return body
    with patch.object(fx_bridge, 'get_bytes', capture), patch(__name__ + '.get_bytes', capture):
        yield


def releases(as_of, count=5):
    if as_of.tzinfo is None:
        raise ValueError("Supply the exact ISO time including its Singapore offset")
    now = as_of.astimezone(fx_bridge.NY)
    monday = now.date() - timedelta(days=now.weekday())
    dates = []
    while len(dates) < count:
        day = monday
        while day in fx_bridge.holidays(day.year):
            day += timedelta(days=1)
        if datetime.combine(day, time(16,15), fx_bridge.NY) <= now:
            dates.append(day)
        monday -= timedelta(weeks=1)
    return sorted(dates)


def historical_fed(as_of):
    observed = {}
    published = releases(as_of)
    through = None
    for issue in published:
        url = f'https://www.federalreserve.gov/releases/h10/{issue:%Y%m%d}/'
        page = get_bytes(url).decode()
        match = re.search(r'Release Date:\s*([A-Za-z]+ \d+, \d{4})', page)
        if not match or datetime.strptime(match[1], '%B %d, %Y').date() != issue:
            raise ValueError(f'Expected the dated H.10 release of {issue}')
        rates, through = fx_sources.board_release(page)
        if through >= issue.isoformat():
            raise ValueError('Official coverage is dated after the release')
        for country, rows in rates.items():
            observed.setdefault(country, {}).update(rows)
    return observed, through, published


def summary(symbol, day, metadata):
    bridge = metadata.get('bridge_dates') or []
    yahoo = metadata.get('bridge_yahoo_dates') or []
    last = metadata.get('last_date')
    if day in yahoo:
        source = 'bridge-yahoo'
    elif day in bridge:
        source = 'bridge-dukascopy'
    elif last == day:
        source = 'H.10'
    else:
        source = metadata.get('bridge_status') or 'missing'
    return dict(symbol=symbol, last_date=last, previous_close=day, source=source,
                bridge_dates=bridge, bridge_yahoo_dates=yahoo)


def run(as_of):
    day = completed_date(as_of)
    end = date.fromisoformat(day)
    historical, cutoff, published = historical_fed(as_of)
    tickers = fx_sources.H10 | fx_sources.H10_EXTRA
    with TemporaryDirectory() as vault:
        folder = Path(vault)
        def fx(symbol):
            history = historical[fx_sources.COUNTRIES[symbol]]
            def fetch(start, stop):
                return history, {'official_through':cutoff}
            info = fx_sources.meta(symbol, 'Federal Reserve H.10', tickers[symbol], fx_sources.BOARD, fx_bridge.NOON)
            return fx_sources.refresh_h10(folder, symbol, end, fetch, info)
        with ThreadPoolExecutor(4) as pool:
            base = list(pool.map(fx, tickers))
        bases = [summary(r['symbol'],day,r) for r in base]
        for row in bases:
            if row['last_date'] == day:
                continue
            symbol = row['symbol']
            try:
                if day not in fx_bridge.yahoo(symbol,end,end):
                    reason = 'Yahoo noon hour missing or flat'
                elif day not in fx_bridge.yahoo(symbol,end,end,minute=True):
                    reason = 'Yahoo 12:00 minute missing'
                else:
                    reason = 'Quote failed source or history checks'
            except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError) as exc:
                reason = 'Independent Yahoo diagnostics unavailable (' + type(exc).__name__ + ')'
            row['detail'] = 'No accepted Dukascopy quote. ' + reason
        crosses = fx_sources.build_crosses(folder, end, base)
        catalog = collect.inventory()
        hybrid_rows = [summary(r['symbol'],day,r) for r in base + crosses if r['symbol'] in catalog]
        vol_rows = []
        for sym in sorted(vol.SYNTH_FX):
            bars, metadata = vol.noon_cross(sym,folder,vol.b.START,end)
            vol_rows.append(summary(sym, day, dict(metadata, last_date=max(bars, default=None))))
    return dict(as_of=as_of.isoformat(), previous_close=day, official_through=cutoff,
                issued=[str(d) for d in published], usd_legs=bases,
                hybrid_h10=hybrid_rows, vol_synthetic_h10=vol_rows)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--as-of',type=datetime.fromisoformat,default=datetime.fromisoformat('2026-12-02T07:45:00+08:00'))
    cli.add_argument('--output',type=Path,required=True,help='Date and provider metadata only')
    cli.add_argument('--private-inputs',type=Path,help='Optional immutable HTTP archive outside Git')
    cli.add_argument('--offline',action='store_true',help='Disallow all network requests when replaying a captured archive')
    args=cli.parse_args()
    with replay_inputs(args.private_inputs,args.offline):
        result=run(args.as_of)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
