"""C11 alerts on the completed Vol snapshot. Only ranked statistics leave the job."""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
import json
import math
from zoneinfo import ZoneInfo

from attention.score import report, score
from scripts.freshness import is_session, lag
from . import engine
from .publish import MATURITY

LINK = "?view=vol&sub=attention"
KIND = {"iv": "Vega", "ratio": "Gamma"}
NY = ZoneInfo("America/New_York")
DAY = timedelta(days=1)


@lru_cache(maxsize=32768)
def _session(day, calendar):
    return is_session(calendar, day)


def _expiry(day, calendar):
    day += DAY
    while not _session(day, calendar):
        day += DAY
    close = datetime.combine(day, time(16 if calendar == "XNYS" else 17), NY)
    return close.astimezone(UTC).isoformat(timespec="seconds")


def _history(dates, values, cut, calendar):
    # Keep the engine's actual observations (including exceptional dates).
    # Missing sessions must occupy slots: five DTCC prints can span months.
    history = {int(d): float(v) for d, v in zip(dates, values) if d < cut and math.isfinite(v)}
    if not history:
        return {}
    start = min(history)
    day = date.fromisoformat(engine.iso(start))
    for d in range(start, cut):
        if d not in history and _session(day, calendar):
            history[d] = None
        day += DAY
    return history


def _reason(r):
    x = r["x"]
    term = MATURITY[x["tenor"]]
    window = "" if x["lookback"] == "full" else " within " + x["lookback"]
    p = Decimal(str(r["pctl"])).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    rank = f"p{p} vs {x['n']:,} prior observations{window}"
    if x["metric"] == "ratio":
        period = "week" if x["tenor"] == 5 else "month"
        text = f"{term} straddle {x['value']:.2f}× last {period}’s range · {rank} · ~0.5 fair"
        if x["iv_date"] != r["obs_date"]:
            text += " · IV " + x["iv_date"]
    else:
        text = f"{term} IV {x['value']:.2f}{x['unit']} · {rank}"
        for period in ("1w", "1m"):
            delta = r[f"chg_{period}_sd"]
            if delta is not None:
                text += f" · {delta:+.1f} sd in {period}"
    if x["iv_status"] != "current":
        text += " · " + x["iv_status"] + " IV"
    return text


def _stamp(asset, d, obs, as_of):
    info = d["iv_info"]
    calendar = "XNYS" if (info.get("provider") or "").startswith("Cboe ") else "FX"
    iv = date.fromisoformat(d["current"]["iv_date"])
    oldest = min(obs, iv)
    if asset["stale"] and asset.get("date"):
        oldest = min(oldest, date.fromisoformat(asset["date"]))
    status = info["status"]
    if status == "current" and lag(calendar, iv, as_of):
        status = "stale"
    age = lag(calendar, oldest, as_of)
    stale = bool(asset["stale"] or status != "current" or age)
    return calendar, age, stale, status, _expiry(oldest, calendar)


# A single premium-implied print can sit far off its own curve (USDJPY 1Y read 4.9% beside 6M 10.0% on
# 17 Dec 2026). Such a print is a data artefact, not an IV extreme: skip a vega row that is outside
# [OUTLIER_LO, OUTLIER_HI] x the median of the adjacent tenors' current IVs (prints within 7 days).
OUTLIER_LO, OUTLIER_HI = 0.6, 1.67


def _term_outlier(asset, tenor, value):
    keys = sorted(int(t) for t in asset["tenors"])
    if tenor not in keys:
        return False
    i = keys.index(tenor)
    near = []
    for t in keys[max(0, i - 1):i] + keys[i + 1:i + 2]:
        cur = asset["tenors"][str(t)]["current"]
        iv, when, mine = cur.get("iv"), cur.get("iv_date"), asset["tenors"][str(tenor)]["current"].get("iv_date")
        if iv and iv > 0 and when and mine and abs((date.fromisoformat(when) - date.fromisoformat(mine)).days) <= 7:
            near.append(float(iv))
    if not near:
        return False
    near.sort()
    mid = near[len(near) // 2] if len(near) % 2 else (near[0] + near[1]) / 2
    return not (OUTLIER_LO * mid <= value <= OUTLIER_HI * mid)


def rows(asset, tenor, metric, sample, as_of):
    """Use the exact unrounded input arrays of engine._snapshot and check every rank."""
    d = asset["tenors"][str(tenor)]
    cur = d["current"]
    value, dates, values, cut = sample
    obs = date.fromisoformat(engine.iso(cut))
    if (not math.isfinite(value) or value <= 0 or obs > as_of or not cur.get("iv_date")
            or cur["iv_date"] > as_of.isoformat() or engine.num(value) != cur[metric]
            or engine.iso(cut) != cur["iv_date" if metric == "iv" else "end"]):
        return
    if metric == "iv" and _term_outlier(asset, tenor, value):
        return
    calendar, age, stale, status, expiry = _stamp(asset, d, obs, as_of)
    symbol = asset["symbol"]
    x = dict(instrument=symbol, tenor=tenor, metric=metric, kind=KIND[metric], unit=asset["unit"],
             value=cur[metric], iv_date=cur["iv_date"], iv_status=status, stale_after=expiry)
    if metric == "ratio":
        hits = d["hits"]
        if (tenor not in (5, 21) or hits["basis"] != "IV" or not hits["breakeven"]
                or not cur["range"] or cur["range"] <= 0):
            return
        x.update(straddle=hits["breakeven"], range=cur["range"], range_start=cur["start"])
    history = _history(dates, values, cut, calendar)
    if not history:
        return
    for look, lo in zip(engine.LOOKBACKS, engine.boundaries(cut, engine.LOOKBACKS)):
        rank = d["percentiles"][metric][look]
        if rank["p"] is None or rank["n"] < 20:
            continue
        prior = ((obs - (cut - day) * DAY, reading) for day, reading in history.items() if day >= lo)
        r = score(value, prior, tab="vol", item_id=f"{symbol}:{tenor}:{metric}",
                  label=f"{symbol} {MATURITY[tenor]} {KIND[metric]}", link=LINK, obs_date=obs,
                  as_of=as_of, x=dict(x, lookback=look, first=rank["first"]), stale=stale, age=age)
        if not r or r["x"]["n"] != rank["n"] or abs(r["pctl"] - rank["p"]) > .005001:
            raise ValueError("Vol history differs from published percentile")
        if r["signal"]:
            # Avoid a second rounding from C11's two decimals to the one
            # decimal displayed by Vol. The score is already final.
            r["pctl"] = rank["p"]
            r["reason"] = _reason(r)
            yield look, r


def _carried(previous, assets, as_of):
    """A carried asset has no new tape. Retain only an exact previous alert, as stale."""
    if not previous or not assets or not (previous / "attention.json").is_file():
        return
    from .audit import attention_report
    try:
        index = json.loads((previous / "vol.json").read_bytes())
        last = attention_report(previous / "attention.json", index)
    except (KeyError, TypeError, ValueError, OSError):
        return
    for look, edition in {"full": last, **last["lookbacks"]}.items():
        for row in edition["rows"]:
            x = row["x"]
            asset = assets.get(x["instrument"])
            if not asset:
                continue
            d = asset["tenors"][str(x["tenor"])]
            cur = d["current"]
            if (cur.get(x["metric"]) != x["value"] or cur["iv_date"] != x["iv_date"]
                    or d["iv_info"]["status"] != "carried" or row["obs_date"] !=
                    cur["iv_date" if x["metric"] == "iv" else "end"]):
                continue
            _, age, _, _, expiry = _stamp(asset, d, date.fromisoformat(row["obs_date"]), as_of)
            row.update(age=age, stale=True)
            x.update(iv_status="carried", stale_after=expiry)
            row["reason"] = _reason(row)
            yield look, row


def build(stage, samples, previous=None, now=None):
    index = json.loads((stage / "vol.json").read_bytes())
    day = date.fromisoformat(index["as_of"])
    buckets = {look: [] for look in engine.LOOKBACKS}
    carried = {}
    for meta in index["universe"]:
        symbol = meta["symbol"]
        if symbol not in samples and meta["status"] != "carried":
            continue
        asset = json.loads((stage / "assets" / (symbol + ".json")).read_bytes())
        if asset["build_id"] != index["build_id"] or asset["as_of"] != index["as_of"]:
            raise ValueError("Mixed Vol editions")
        if asset["status"] == "carried":
            carried[symbol] = asset
            continue
        for tenor, inputs in samples[symbol].items():
            for metric, sample in inputs.items():
                for look, row in rows(asset, tenor, metric, sample, day):
                    buckets[look].append(row)
    for look, row in _carried(previous, carried, day):
        buckets[look].append(row)
    # The desk reads the standard C11 full-history envelope. Each selectable
    # lookback has its own ranking and cap, not a re-sort of the full top 50.
    editions = {look: report(items, day) for look, items in buckets.items()}
    doc = editions.pop("full")
    doc.update(v=1, build_id=index["build_id"], built_at=(now or datetime.now(UTC)).isoformat(timespec="seconds"),
               lookbacks=editions)
    return doc
