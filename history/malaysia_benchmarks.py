"""Bank Negara Malaysia traded benchmark closes, distinct from indicative MGS tenors."""
import csv
from datetime import date
import math

from . import curves


URL = "https://data.bnm.gov.my/dataset/benchmark_yields_daily.csv"
TENORS = {"MY5Y": "5y", "MY10Y": "10y", "MY30Y": "30y"}


def route(key):
    tenor = TENORS.get(key)
    if not tenor:
        return None
    _, symbol, url, note = curves._publisher("MY", int(tenor[:-1]), "GOV")
    return dict(
        feed="malaysia_benchmarks", source="Bank Negara Malaysia · traded MGS",
        symbol=f"mgs {tenor}", source_url=URL, bar_type="close",
        source_note=f"Filter instrument=mgs, tenure={tenor}. Benchmark closing yield in %, "
                    "converted to bp. Positive volume only. BNM does not publish an open.",
        second="Bank Negara Malaysia · indicative MGS", second_feed="curve",
        second_symbol=symbol, second_source_url=url, second_source_note=f"{symbol} · {note}",
        convention="Same publisher. Traded benchmark close vs indicative tenor yield. "
                   "Quote timing and the benchmark issue can differ.",
    )


def _panel(raw, *, nontrading=None):
    rows = csv.DictReader(raw.decode("utf-8-sig").splitlines())
    if not {"instrument", "tenure", "date", "volume", "close"} <= set(rows.fieldnames or ()):
        raise ValueError("Unexpected BNM benchmark yield columns")
    panel = {t: {} for t in TENORS.values()}
    for row in rows:
        tenor = row["tenure"]
        if row["instrument"] != "mgs" or tenor not in panel:
            continue
        day = date.fromisoformat(row["date"]).isoformat()
        if day in panel[tenor]:
            raise ValueError("Duplicate MGS benchmark observation")
        # There are days without a trade, especially at the long end.
        volume = float(row["volume"] or 0)
        close = float(row["close"]) if row["close"] else None
        if not math.isfinite(volume) or (close is not None and not math.isfinite(close)):
            raise ValueError("Invalid MGS benchmark observation")
        if nontrading is not None and row["volume"] and volume == 0:
            nontrading[tenor].add(day)
        panel[tenor][day] = close if volume > 0 else None
    return panel


def _closes(points, start, end):
    return [[day, None, None, None, float(value) * 100]
            for day, value in sorted(points.items()) if start <= day <= end and value is not None]


def fetch(ctx, spec, start, end):
    key = spec["id"]
    expected = route(key)
    if (not expected or spec.get("unit", "bp") != "bp" or
            any(spec[k] != expected[k] for k in ("symbol", "second_symbol", "source_url", "second_source_url"))):
        raise ValueError("Unrecognised MGS benchmark")
    def published():
        idle = {tenor: set() for tenor in TENORS.values()}
        return _panel(curves._get(ctx, URL), nontrading=idle), idle

    panel, idle = ctx.once(("bnm-traded-mgs",), published)
    values = panel[TENORS[key]]
    primary = _closes(values, start, end)
    if not primary:
        raise ValueError("No dated traded MGS closes")
    warnings = []
    missing = sum(value is None for day, value in values.items() if start <= day <= end)
    if missing:
        warnings.append(f"mgs_no_traded_close_{missing}")
    other = []
    try:
        # Share the indicative panel with CRV_MY_GOV_* and never fill untraded dates.
        check = dict(symbol=spec["second_symbol"], source_url=spec["second_source_url"])
        points = curves._read(ctx, check, "Bank Negara Malaysia", check["symbol"], "MY",
                              int(TENORS[key][:-1]), start, end)
        other = _closes(points, primary[0][0], end)
        if not other:
            warnings.append("no_second_observations")
    except Exception:
        warnings.append("second_unavailable")
    thin = sorted(d for d in idle[TENORS[key]] if start <= d <= end)
    return dict(primary=primary, secondary=other, prefix=[], rolls=[], warnings=warnings, thin_sessions=thin)
