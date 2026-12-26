"""Fetch public market inputs via immutable, reviewed C24 / C23 / C18 readers.

Run from the repository root. Private copies of the readers, responses, bars
and positions all live outside the checkout. No event inputs are used here.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/c33"
WORK = Path(os.environ.get("C33_WORK", ROOT.parent / "scratch/c33_cache")).resolve()
if WORK.is_relative_to(ROOT):
    raise ValueError("Set C33_WORK to a path outside the checkout")
WORK.mkdir(parents=True, exist_ok=True)
C24 = "9565b1ed99593c02856414964d0bfcf63778697b"
C23 = "b4c4555ac7683de6496729f564091696234231bc"
C18 = "5ebdd803ee0c5f39d6aea6764f5180e471320acc"
DATA = WORK / "public/research/c24"
READERS = DATA / "code"
HOSTS = set("data-api.ecb.europa.eu freeserv.dukascopy.com home.treasury.gov "
            "query1.finance.yahoo.com raw.githubusercontent.com www.bankofengland.co.uk "
            "www.eia.gov www.federalreserve.gov www.mof.go.jp www.rba.gov.au".split())


def git_file(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)


def stage():
    for commit in (C18, C23, C24):
        subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], cwd=ROOT, check=True)
    os.environ["C24_WORK"] = str(WORK)
    READERS.mkdir(parents=True, exist_ok=True)
    for name in ("design", "markets_io", "markets_cash", "markets_fx", "markets_futures",
                 "markets_rolls", "markets_verify", "markets", "options_cot", "options_fetch"):
        f = READERS / (name + ".py")
        src = git_file(C24, f"research/c24/code/{name}.py")
        if not f.exists() or src != f.read_bytes():
            f.write_bytes(src)
    sys.path[:0] = [str(READERS), str(ROOT)]
    import markets_io
    import options_fetch
    # The copied code derives its git directory from __file__.
    markets_io.REPO = options_fetch.REPO = ROOT
    return markets_io, options_fetch


def prefetch():
    io, _ = stage()
    fetch, _ = io.pinned_loaders()
    sources = csv.DictReader(StringIO(git_file(C24, "research/c24/market_receipts.csv").decode()))
    urls = [x["url"] for x in sources if "dukascopy.com" not in x["url"]]
    for url in urls:
        parts = urlparse(url)
        if parts.scheme != "https" or parts.hostname not in HOSTS or parts.username:
            raise ValueError("Unexpected market source")

    def get(url):
        try:
            fetch.get(url, timeout=150)
        except Exception as err:
            print("Retry through source reader", url, err, flush=True)

    # Preserve C23's per-host throttling even with a concurrent warm cache.
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(get, sorted(urls, key=lambda u: u[::-1])))
    print("Cached", len(fetch.RECEIPTS), "of", len(urls))


def build_fx():
    """NY17 only. Use OANDA, then the last complete NY session on Yahoo H1.
    C24's dealer chart endpoint was rate limited at collection.
    Never substitute a shifted Yahoo daily, ECB afternoon or H.10 noon quote.
    """
    import markets_fx as fx
    from research.c13.technical_prices import _ny_closes
    from markets_io import check, finish, write
    scope = []
    supplements = []
    for symbol, country in fx.FX.items():
        if symbol in fx.PROXY or symbol in fx.OTHER:
            ref = fx.fixing(symbol)
            if symbol in fx.PROXY:
                out = fx.last_print(symbol, ref)
                tape = fx.triangulate(symbol)
                fx.AUX[-1]['tape_sha256'] = finish(
                    symbol, 'FX', country, tape, 'NY17 corroborated', alt=True)
                # Replace stale hours only with cross-checked simultaneous closing marks.
                new = out.index.intersection(tape.index)
                out.loc[new, 'close'] = tape.loc[new, 'close']
                out.loc[new, 'age_hours'] = 0
                out['fx_ny'] = out.age_hours.eq(0).astype(int)
                out['source'] = 'Yahoo as of NY17, direct or corroborated'
            else:
                out = fx.triangulate(symbol) if symbol == 'USDBRL' else fx.yahoo_hourly(symbol)
                check(symbol, 'Yahoo NY17', ref.source.iat[0], out.close, ref.close,
                      min_n=100, limit=100)
        else:
            # C25 also rejects pre-2005 daily placeholders. The linked C18
            # minute archives cover genuine earlier New York closes.
            broker = fx.oanda(symbol).loc['2005':]
            broker = broker.loc[broker.high.notna()]
            ref = broker
            frames = []
            if symbol in fx.EARLY:
                early = fx.early(symbol)
                if len(early) and early.index[0] < broker.index[0]:
                    early = early.loc[:'2005-01-31']
                    if len(early):
                        frames.append(early)
            high = fx.yahoo_hourly(symbol)
            check(symbol, 'Yahoo hourly NY17', 'OANDA NY17', high.close, broker.close,
                  min_n=100, limit=80)
            frames.extend([broker, high.loc['2026-10-01':]])
            out = fx.combine(symbol, frames, verify=False)
        if symbol in fx.OTHER | fx.PROXY:
            # Same active-hour groups as C25, no bounds for an inferred terminal
            # mark, and no synthetic ticks to bridge the gaps inside an illiquid day.
            hours = fx.yahoo_rows(symbol)
            labels = (hours.index.tz_convert(fx.NY).tz_localize(None) + pd.Timedelta(hours=7)).normalize()
            a = hours.groupby(labels).agg(open=('open','first'), high=('high','max'),
                                           low=('low','min'), close=('close','last'), n=('close','size'))
            a = a.reindex(out.index)
            extend = out.high.isna() & a.n.ge(6) & a.close.eq(out.close)
            out.loc[extend, ['open','high','low']] = a.loc[extend, ['open','high','low']]
            supplements.append(dict(market=symbol, extra_candles=extend.sum(), n_obs=len(out),
                                    n_ohlc=out.high.notna().sum(), meaning='at least 6 active NY hours'))
        # Compare two NY session assignments on the identical Yahoo feed.
        # This is distinct from the independent vendor date check below.
        terminal = _ny_closes(fx.yahoo_rows(symbol))
        direct = fx.yahoo_hourly(symbol).close
        if len(direct):
            check(symbol, 'C24 NY17 terminal H1', 'main C13 NY17 terminal H1',
                  direct, terminal, min_n=1, limit=0.1)
        fx.clock_audit(symbol, ref)
        if not (out.zone.eq(fx.NY) & out.cut.eq('17:00')).all():
            raise ValueError('Non-NY17 quote: ' + symbol)
        scope.append(dict(market=symbol, primary_first=out.index[0].date(),
                          primary_last=out.index[-1].date(), n_primary=len(out),
                          n_strict_ny=out.fx_ny.sum(), n_asof=out.fx_ny.eq(0).sum(),
                          n_auxiliary_fix=0, n_total=len(out)))
        finish(symbol, 'FX', country, out, ' / '.join(out.source.drop_duplicates()))
    write('partial_ranges', pd.DataFrame(supplements))
    write('fx_scope', pd.DataFrame(scope))
    write('fx_clock', pd.DataFrame(fx.CLOCK))
    write('fx_asof', pd.DataFrame(fx.ASOF))
    write('fx_ny_coverage', pd.DataFrame(fx.AUX))


def daily(offline=False):
    stage()
    import markets
    markets.fx = build_fx
    from unittest.mock import patch
    if offline:
        with patch("requests.sessions.Session.request", side_effect=RuntimeError("Missing cached body")):
            markets.main()
    else:
        markets.main()


def cot(offline=False):
    _, fetch = stage()
    import options_cot
    src = fetch.Inputs(offline=offline)
    summaries = options_cot.positioning(src)
    pd.DataFrame(summaries).to_csv(DATA / "cot_coverage.csv", index=False)
    src.save()
    print(f"Loaded {len(summaries)} CFTC series")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["prefetch", "daily", "cot"])
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    if args.mode == "prefetch":
        if args.offline:
            p.error("prefetch needs network access")
        prefetch()
    elif args.mode == "daily":
        daily(args.offline)
    else:
        cot(args.offline)
