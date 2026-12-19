"""CFTC attention from one matching table and chart edition, with no extra fetch.

Keep the tab's 3y anchor across groups. The 1y and 5y ranks give context without
selecting whichever window looks most unusual. Report one group per contract.
"""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

from attention.score import percentile, report, score, write_report
from . import legs
from .schedule import WIN, expected_report, release_utc, week

LABEL = {"lev": "Leveraged funds", "am": "Asset managers", "dealer": "Dealers",
         "mm": "Managed money", "pm": "Producers", "sd": "Swap dealers",
         "nc": "Legacy non-commercial", "cm": "Legacy commercial"}
MARKET = {**{k: k + "USD" for k in ("EUR", "GBP", "AUD", "NZD")},
          **{k: "USD" + k for k in ("JPY", "CAD", "CHF", "MXN", "BRL", "ZAR")},
          "UST2": "UST2Y", "UST5": "UST5Y", "UST10": "UST10Y",
          "RTY": "RUT", "NKY": "N225", "NKY_JPY": "N225"}
N = WIN["3y"]


def _complete(dates, values, n):
    """Require consecutive weeks. Sparse series can have years of extra span."""
    return (len(dates) == len(values) >= n
            and all(v is not None and math.isfinite(v) for v in values[-n:])
            and all(week(b) == week(a) + 1 for a, b in zip(dates[-n:], dates[1-n:])))


def _crowd(p):
    return "top decile" if p >= 90 else "bottom decile" if p <= 10 else "middle"


def _prior(m, h, group, g):
    # The table has the true 1w net even when the chart has replaced a
    # Monday. Older Monday comparators for 2–4w moves come from the same build.
    prior = legs.week_slots(h["d"], h[group], extra=h.get("same_weekday", {}).get(group))[:-1]
    delta = g["chg"]
    prior[-1] = (g["net"] - delta if legs.matched(m["d"], m["wk_ago"])
                 and delta is not None and math.isfinite(delta) else None)
    return prior


def _flip(m, previous, dates, nets, rank):
    if previous is None:
        return None, None
    if previous * nets[-1] < 0:
        return ("short to long" if nets[-1] > 0 else "long to short"), m["wk_ago"]
    if _complete(dates, nets, N + 1):
        before = _crowd(percentile(nets[-N-1:-2], previous))
        if before != _crowd(rank):
            return f"{before} to {_crowd(rank)}", m["wk_ago"]
    return None, None


def net_change(m, h, group, g):
    """C14 sign change or largest 1–3w change, before any winner or score filter."""
    dates, values = h["d"], h.get(group, [])
    day, net = m["d"], g["net"]
    if not _complete(dates, values, N) or dates[-1] != day or net != values[-1]:
        return None
    move = legs.classify(net, _prior(m, h, group, g))
    if move:
        signal, side, weeks, size = move
        text = "flip" if signal == "FLIP" else f"{weeks}w {size:+.1f}σ"
        return signal, side, f"CFTC {text} · {legs.label(day)}"
    return None


def _candidate(m, h, group, g, as_of, expected, *, include_quiet=False):
    dates, nets = h["d"], h.get(group, [])
    net, obs, key = g["net"], m["d"], m["key"]
    if not _complete(dates, nets, N) or dates[-1] != obs or net != nets[-1]:
        return None
    # N including the newest report in the tab = midrank against N-1 strictly prior.
    ranks = {"p" + k: round(percentile(nets[-n:-1], net), 1) if _complete(dates, nets, n) else None
             for k, n in WIN.items()}
    if g["p3y"] != ranks["p3y"]:
        return None

    prior = _prior(m, h, group, g)
    flip, flip_from = _flip(m, prior[-1], dates, nets, ranks["p3y"])
    row = score(net, zip(dates[-N:-1], nets[-N:-1]), tab="cftc", item_id=key,
                label=f"{key} · {LABEL[group]}", obs_date=obs, as_of=as_of,
                stale=obs < expected, flip=bool(flip), lags=(1, 4),
                change_slots=prior, lookback="3y",
                x=dict(instrument=MARKET.get(key, key), group=group, flip=flip,
                       flip_from=flip_from, week_from=legs.baseline(dates, prior, 1),
                       month_from=legs.baseline(dates, prior, 4),
                       flow_leg=legs.label(obs), **ranks))
    if not row or (not row["signal"] and not include_quiet):
        return None
    side = "long" if net > 0 else "short" if net < 0 else "flat"
    parts = [f"3y net p{ranks['p3y']:g} (net {side})", legs.label(obs)]
    if flip:
        parts.append(f"{flip} vs {flip_from}")
    for tag, field in (("1w", "chg_1w_sd"), ("4w", "chg_1m_sd")):
        if row[field] is not None:
            move = f"{row[field]:+.1f}" if abs(row[field]) >= .05 else "0.0"
            parts.append(f"{tag} {move} sd")
    row["reason"] = " · ".join(parts)
    return row


def build(table, history):
    meta = table["meta"]
    built = dt.datetime.fromisoformat(meta["generated"])
    as_of = built.astimezone(ZoneInfo("Asia/Singapore")).date().isoformat()
    expected, _ = expected_report(built)
    rows = []
    for m in table["rows"]:
        # The position date precedes its release. A recent build alone cannot
        # establish freshness or make an unreleased observation eligible.
        release = release_utc(dt.date.fromisoformat(m["d"]))
        if not expected or not release or release > built or m["d"] > expected:
            continue
        h = history.get(m["key"])
        if h:
            for k, g in m["g"].items():
                rows.append(_candidate(m, h, k, g, as_of, expected))
    doc = report(rows, as_of, built_at=meta["generated"], report_date=meta["report_date"],
                 next_release_utc=meta.get("next_release_utc"))
    try:
        from attention.squeeze import positioning
        doc["positioning"] = positioning(table, history)
    except Exception as exc:  # An optional desk comparison must not cost the tab edition.
        print("CFTC positioning comparison skipped:", type(exc).__name__)
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="output file, default attention.json beside cftc.json")
    args = parser.parse_args()
    table = json.loads((args.source / "cftc.json").read_text())
    history = json.loads((args.source / "hist.json").read_text())
    write_report(args.out or args.source / "attention.json", build(table, history))
