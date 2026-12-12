"""Free Cboe daily option-strip volatility series, joined only to their exact underlier."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import csv
import gzip
import io
import math
import os
from pathlib import Path
import tempfile
from urllib.error import URLError
from hybrid import transport

HISTORY = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
TERMS = "https://cdn.cboe.com/api/global/us_indices/governance/Volatility_Index_Methodology_Selected_SPX_Target_Expected_Volatility_Term_Indices.pdf"
BROAD = "https://cdn.cboe.com/resources/indices/governance/Volatility_Index_Methodology_Selected_Broad_Based_Index_Equity_and_ETF_Volatility_Indices.pdf"
MAX_BYTES = 4_000_000


@dataclass(frozen=True)
class Index:
    ticker: str
    symbol: str
    name: str
    days: int
    sessions: int | None


INDICES = (
    Index("VIX", "SPX", "S&P 500 Index", 30, 21),
    Index("VIX9D", "SPX", "S&P 500 Index", 9, None),
    Index("VIX3M", "SPX", "S&P 500 Index", 93, 63),
    Index("VIX6M", "SPX", "S&P 500 Index", 184, 126),
    Index("VIX1Y", "SPX", "S&P 500 Index", 366, 252),
    Index("VXN", "NDX", "Nasdaq-100 Index", 30, 21),
    Index("RVX", "RTY", "Russell 2000 Index", 30, 21),
    Index("VXD", "DJI", "Dow Jones Industrial Average", 30, 21),
    Index("VXEEM", "EEM", "iShares MSCI Emerging Markets ETF", 30, 21),
    Index("VXEWZ", "EWZ", "iShares MSCI Brazil ETF", 30, 21),
    Index("VXFXI", "FXI", "iShares China Large-Cap ETF", 30, 21),
    Index("GVZ", "GLD", "SPDR Gold Shares", 30, 21),
    Index("OVX", "USO", "United States Oil Fund", 30, 21),
    Index("VXTLT", "TLT", "iShares 20+ Year Treasury Bond ETF", 30, 21),
)


def parse(raw, ticker):
    """Return dated annual volatility fractions. The publisher uses percentage points."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    names = {name.strip().upper(): name for name in (reader.fieldnames or ())}
    if "DATE" not in names or ("CLOSE" not in names and ticker not in names):
        raise ValueError("Invalid Cboe columns")
    value_col = names.get("CLOSE") or names[ticker]
    result = {}
    for row in reader:
        stamp = (row.get(names["DATE"]) or "").strip()
        value = (row.get(value_col) or "").strip()
        if not stamp or value.lower() in ("", ".", "na", "n/a", "nan"):
            continue
        day = datetime.strptime(stamp, "%m/%d/%Y").date().isoformat()
        level = float(value)
        # Some historical index CSVs contain a zero when the index had no fixing.
        if not math.isfinite(level) or level <= 0:
            continue
        if day in result and result[day] != level / 100:
            raise ValueError("Conflicting Cboe records")
        result[day] = level / 100
    if not result:
        raise ValueError("No positive Cboe closes")
    return dict(sorted(result.items()))


def _download(url):
    raw = transport.get_bytes(url, headers={"Accept": "text/csv"}, timeout=20)
    if len(raw) > MAX_BYTES:
        raise ValueError("Cboe response too large")
    return raw


def _save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(gzip.compress(raw, compresslevel=4, mtime=0))
            stream.flush()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def _anniversary(day, years):
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def _ranks(rows, day):
    value = rows[day]
    d = date.fromisoformat(day)
    windows = {"full": None, **{f"{y}Y": _anniversary(d,y).isoformat() for y in (10,5,2,1)}}
    ranks = {}
    for window, start in windows.items():
        # Midrank against preceding observed closes; the mark itself is held out.
        history = [v for stamp,v in rows.items() if stamp < day and (start is None or stamp >= start)]
        ranks[window] = (round(100*(sum(v<value for v in history) + .5*sum(v==value for v in history)) / len(history), 4)
                         if history else None)
    return ranks


def overdue(mark, as_of):
    """Use the same completed XNYS session as the daily freshness ledger."""
    from scripts.freshness import prior_close

    tomorrow = date.fromisoformat(as_of) + timedelta(days=1)
    return not mark or mark < prior_close(tomorrow, "XNYS", "daily").isoformat()


def _one(cache, spec, as_of, refresh):
    path = cache / "vol" / "iv" / "cboe" / (spec.ticker + ".csv.gz")
    url = HISTORY.format(spec.ticker)
    old = {}
    if path.exists():
        try:
            old = parse(gzip.decompress(path.read_bytes()), spec.ticker)
        except (OSError, EOFError, UnicodeError, ValueError):
            pass
    values = old
    refresh_status = "cache" if old else "empty"
    if refresh:
        try:
            raw = _download(url)
            fresh = parse(raw, spec.ticker)
            # Protect the warm cache from partial archives and regressing last dates.
            if old and (next(reversed(fresh)) < next(reversed(old)) or len(fresh) < .9*len(old)):
                raise ValueError("Incomplete Cboe history")
            _save(path, raw)
            values, refresh_status = fresh, "fetched"
        except (OSError, URLError, ValueError, UnicodeError, EOFError, RuntimeError):
            refresh_status = "refresh_failed"
    values = {d:v for d,v in values.items() if d <= as_of}
    last = max(values, default=None)
    age = (date.fromisoformat(as_of) - date.fromisoformat(last)).days if last else None
    status = "missing" if last is None else "stale" if overdue(last, as_of) else "current"
    ranks = _ranks(values, last) if last else dict.fromkeys(("full","10Y","5Y","2Y","1Y"))
    coverage = dict(index=spec.ticker, symbol=spec.symbol, name=spec.name,
                    calendar_days=spec.days, session_tenor=spec.sessions,
                    first_date=min(values,default=None), last_date=last, last_iv=values.get(last),
                    n=len(values), status=status, age_days=age, refresh_status=refresh_status,
                    last_percentile=ranks["full"], percentiles=ranks, source=url,
                    methodology=TERMS if spec.ticker in {"VIX9D","VIX3M","VIX6M","VIX1Y"} else
                    "https://www.cboe.com/tradable-products/vix/" if spec.ticker=="VIX" else BROAD)
    return spec, values, coverage


def fetch(cache, as_of, refresh=True, workers=6, budget=75):
    """Return ((symbol, tenor) -> ISO date -> annual IV fraction, coverage rows).

    Matching uses standard calendar-tenor buckets. The nine-calendar-day SPX mark
    has a native context row and is never mapped to five or ten market sessions.
    On a source outage a complete cached archive can still be read. Do not forward
    fill absent dates when computing historical entry-versus-expiry comparisons.
    """
    cutoff = date.fromisoformat(str(as_of)[:10]).isoformat()
    def collect(spec):
        return _one(Path(cache), spec, cutoff, refresh)
    # The job runs feed stages sequentially. Restore the enclosing deadline when
    # this stage finishes so DTCC can use its independent remaining budget.
    previous_deadline = transport.SHARED.deadline
    if refresh:
        deadline = transport.SHARED.clock() + max(0, budget)
        transport.SHARED.deadline = min(previous_deadline, deadline) if previous_deadline is not None else deadline
    try:
        with ThreadPoolExecutor(max_workers=max(1,min(workers,len(INDICES)))) as executor:
            collected = list(executor.map(collect, INDICES))
    finally:
        if refresh:
            transport.SHARED.deadline = previous_deadline
    marks = {(s.symbol,s.sessions): values for s,values,_ in collected if s.sessions is not None and values}
    return marks, [row for _,_,row in collected]
