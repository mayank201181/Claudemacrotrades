"""Targeted recovery of rejected offshore candles. No generated prices.

Use only a complete BI5 day whose terminal BID agrees with another publisher,
or an observed Yahoo 60m day corroborated by two other instrument triangles.
Never treat these two same-publisher checks as two independent publishers.
"""
from datetime import date, datetime, time, timedelta, timezone
import calendar
import gzip
from functools import lru_cache
import json
import lzma
import struct
from pathlib import Path
from urllib.parse import quote

from . import duka_guard as guard
from .market_sources import YAHOO
from .transport import get_bytes, SHARED

UTC = timezone.utc
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
SYMBOLS = {"USDCNH", "AUDCNH"}
# Two same-provider, independently quoted crosses. Allow one extra 5 bp
# spread for the AUD/USD leg. Neither input uses an onshore or noon fixing.
LIMIT_BP = {"USDCNH": 10, "AUDCNH": 15}
RECORD = struct.Struct(">5If")


def _hourly(symbol, raw):
    result, = json.loads(raw)["chart"]["result"]
    ticker = "CNH=X" if symbol == "USDCNH" else symbol + "=X"
    meta = result["meta"]
    names = {meta.get("longName"), meta.get("shortName")}
    if (meta.get("symbol") != ticker or meta.get("dataGranularity") not in {"1h", "60m"}
            or symbol[:3]+"/"+symbol[3:] not in names
            or meta.get("currency") not in (None, "", symbol[3:])):
        raise ValueError("Wrong offshore quote or interval")
    q = result["indicators"]["quote"][0]
    rows = {}
    for i, stamp in enumerate(result["timestamp"]):
        if stamp % 3600:
            continue
        t = datetime.fromtimestamp(stamp, UTC)
        if t in rows:
            raise ValueError("Duplicate observation hour")
        values = tuple(q[field][i] for field in ("open", "high", "low", "close"))
        if not guard.reason(symbol, *values):
            rows[t] = values
    return rows


def _binary(symbol, month, raw, *, requested=None):
    data = lzma.decompress(raw)
    if len(data) != calendar.monthrange(month.year, month.month)[1]*24*RECORD.size:
        raise ValueError("Incomplete monthly offshore feed")
    start = datetime.combine(month, time(), UTC)
    rows = {}
    for i, (offset, op, cl, lo, hi, volume) in enumerate(RECORD.iter_unpack(data)):
        if offset != 3600*i:
            raise ValueError("Unexpected offshore archive offset")
        if not volume > 0:
            continue
        t = start + timedelta(seconds=offset)
        values = tuple(v/100000 for v in (op, hi, lo, cl))
        problem = guard.reason(symbol, *values)
        if problem:
            if requested is None or guard.session(t) in requested:
                guard.note(symbol, guard.session(t), problem, "bi5")
        else:
            rows[t] = values
    return rows


def _session(symbol, hourly, end, *, close_only):
    last = hourly.get(end-HOUR)
    if not last:
        return None
    rows = [hourly.get(end-i*HOUR) for i in range(24, 0, -1)]
    if not all(rows):
        return (None, None, None, last[-1]) if close_only else None
    bar = (rows[0][0], max(r[1] for r in rows), min(r[2] for r in rows), last[-1])
    if not guard.reason(symbol, *bar):
        return bar


def _near(x, y, bp):
    return abs(x/y - 1)*10000 <= bp + 1e-9


def _corroborated(symbol, close, end, yahoo):
    def last(key):
        return yahoo(key).get(end-HOUR, (None,))[-1]
    scale = last("AUDUSD") if symbol == "AUDCNH" else 1
    if not scale:
        return False
    for currency in ("EUR", "GBP"):
        cross, dollar = last(currency+"CNH"), last(currency+"USD")
        if not cross or not dollar or not _near(close, cross/dollar*scale, LIMIT_BP[symbol]):
            return False
    return True


def _peer(symbol):
    return "AUDCNH" if symbol == "USDCNH" else "USDCNH"


def _peer_cuts(root, symbol, days):
    """Only a distinct, observed terminal BID hour can supply a third check.

    Read the sibling sealed input, never the derived panel or a close-only
    interpolation. Concurrent refreshes use atomic renames. Rereads are
    optional and do not mutate the sibling's raw files or quarantine ledger.
    """
    stamps = {}
    for day in days:
        end = datetime.combine(date.fromisoformat(day), time(17), guard.NY)
        stamps[int((end-HOUR).timestamp())*1000] = day
    result = {}
    peer = _peer(symbol)
    for path in sorted((Path(root) / "raw" / "duka" / peer).glob("*.json.gz")):
        try:
            raw = gzip.decompress(path.read_bytes()).strip()
            if not raw.startswith(b"a45(") or not raw.endswith(b");"):
                continue
            rows = json.loads(raw[4:-2])
        except (OSError, EOFError, ValueError):
            continue
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, list) or len(row) != 6 or not isinstance(row[0], (int,float)):
                continue
            day = stamps.get(row[0])
            if not day:
                continue
            if (not isinstance(row[5], (int, float)) or not row[5] > 0
                    or guard.reason(peer, *row[1:5])):
                result.pop(day, None)
            else:
                result[day] = row[4]
    return result


def verified(symbol, days, *, allow_close_only=False, peer_cut=None):
    """Return observed candles only for nominated dates. Missing checks mean no bar."""
    if symbol not in SYMBOLS or not days:
        return {}

    days = set(days)

    @lru_cache(maxsize=6)
    def yahoo(key):
        ticker = "CNH=X" if key == "USDCNH" else key+"=X"
        url = YAHOO + quote(ticker, safe="") + "?interval=60m&range=730d"
        try:
            return _hourly(key, get_bytes(url, timeout=15))
        except (ValueError, TypeError, OSError, KeyError, IndexError, RuntimeError, OverflowError):
            return {}

    blocked = False

    def skip_retry(_, reason):
        if reason is not None:
            raise OSError("Offshore archive temporarily unavailable")

    @lru_cache(maxsize=12)
    def archive(month):
        nonlocal blocked
        if blocked:
            return {}
        url = (f"https://datafeed.dukascopy.com/datafeed/{symbol}/{month.year}/"
               f"{month.month-1:02}/BID_candles_hour_1.bi5")
        try:
            with SHARED.on_backoff(skip_retry):
                data = get_bytes(url, timeout=6)
            return _binary(symbol, month, data, requested=days)
        except (OSError, RuntimeError) as exc:
            blocked = getattr(exc, "code", None) != 404
            return {}
        except (ValueError, EOFError, lzma.LZMAError):
            return {}

    now = datetime.now(UTC)
    answer = {}
    for key in sorted(days):
        day = date.fromisoformat(key)
        end = datetime.combine(day, time(17), guard.NY).astimezone(UTC)
        if end > now or day.weekday() >= 5:
            continue
        # The terminal hour is required even if a replacement is close-only.
        direct = _session(symbol, yahoo(symbol), end, close_only=True)
        if not direct:
            continue
        monthly = archive(day.replace(day=1))
        if monthly and day.day == 1:
            monthly = {**archive((day-DAY).replace(day=1)), **monthly}
        native = _session(symbol, monthly, end, close_only=False)
        if native and _near(native[-1], direct[-1], 10):
            answer[key] = native
            action = "verified_bi5"
        elif (direct[0] is not None or allow_close_only) and _corroborated(symbol, direct[-1], end, yahoo):
            action = "verified_cross"
            if peer_cut and key in peer_cut:
                peer = peer_cut[key]
                usd = yahoo("AUDUSD").get(end-HOUR)
                if guard.reason(_peer(symbol), *([peer]*4)) or not usd:
                    continue
                implied = peer / usd[-1] if symbol == "USDCNH" else peer * usd[-1]
                if not _near(direct[-1], implied, 15):
                    continue
                action = "verified_yahoo"
            answer[key] = direct
        else:
            continue
        guard.note(symbol, key, "level", "chart", action)
    return answer


def load(root, symbol, events, *, refresh, alternate=None):
    """Reuse independently verified bars in the sealed archive, including offline replay.

    Only previously rejected dates qualify. Consult the Technicals archive
    first, so Hybrid reuses the exact same observation rather than a revision.
    """
    from .cache import atomic_text

    wanted = {e["date"] for e in events if e["id"] == symbol}
    if symbol not in SYMBOLS or not wanted:
        return {}
    path = Path(root) / "duka_verified" / (symbol + ".json")
    rows = {}
    for base in (root, alternate):
        if base is None:
            continue
        file = Path(base) / "duka_verified" / path.name
        if not file.is_file():
            continue
        for day, row in json.loads(file.read_text()).items():
            if day not in wanted or row["action"] not in {"verified_bi5", "verified_cross", "verified_yahoo"}:
                continue
            if guard.stored(symbol, day, row["bar"]):
                rows[day] = row
    if refresh and wanted - rows.keys():
        with guard.capture() as decisions:
            missing = wanted - rows.keys()
            peer = _peer_cuts(alternate or root, symbol, missing)
            extra = verified(symbol, missing, allow_close_only=True, peer_cut=peer)
        actions = {e["date"]: e["action"] for e in decisions if e["id"] == symbol}
        for day, values in extra.items():
            rows[day] = dict(bar=values, action=actions[day])
    for event in events:
        if event["id"] == symbol and event["date"] not in rows:
            event["action"] = "quarantine"
    for day, row in rows.items():
        guard.note(symbol, day, "level", "chart", row["action"])
    if rows:
        atomic_text(path, lambda f: json.dump(rows, f, sort_keys=True, allow_nan=False))
    return {day: tuple(row["bar"]) for day, row in rows.items()}
