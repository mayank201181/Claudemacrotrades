"""CFTC attention from one matching table and chart edition, with no extra fetch.

Keep the tab's 3y anchor across groups. The 1y and 5y ranks give context without
selecting whichever window looks most unusual. Report one group per contract.
"""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
from statistics import stdev
from zoneinfo import ZoneInfo

from attention.score import percentile, report, score, write_report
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


def _flip(m, g, dates, nets, rank):
    # A Wednesday report replaces Monday on the chart. Its sign or decile
    # can still have changed since Monday. Compare the two prints against
    # identical prior weeks in that case, rolling back a week otherwise.
    for prior, delta in ((m["prev"], g["chg_last"]), (m["wk_ago"], g["chg"])):
        if not prior or prior >= m["d"] or delta is None or not math.isfinite(delta):
            continue
        lag = week(m["d"]) - week(prior)
        if lag > 1:
            continue
        previous = nets[-1] - delta
        if previous * nets[-1] < 0:
            return ("short to long" if nets[-1] > 0 else "long to short"), prior
        if _complete(dates, nets, N + lag):
            before = _crowd(percentile(nets[-N-lag:-1-lag], previous))
            if before != _crowd(rank):
                return f"{before} to {_crowd(rank)}", prior
    return None, None


def net_change(m, h, group, g):
    """C14 sign change or largest 1–3w change, before any winner or score filter."""
    dates, values = h["d"], h.get(group, [])
    day, net = m["d"], g["net"]
    if not _complete(dates, values, N) or dates[-1] != day or net != values[-1]:
        return None
    # Wednesday replaces Monday on the chart. A decile transition alone
    # does not qualify, and must not mask a genuine change since last week.
    for prior, delta in ((m["prev"], g["chg_last"]), (m["wk_ago"], g["chg"])):
        if (prior and prior < day and week(day) - week(prior) <= 1
                and delta is not None and math.isfinite(delta) and net * (net - delta) < 0):
            return "FLIP", 1 if net > 0 else -1, "CFTC flip"
    history, largest, weeks = values[-N:-1], 0, None
    for lag in (1, 2, 3):
        move = net - values[-lag-1]
        if lag == 1:
            if not m["wk_ago"] or week(day) - week(m["wk_ago"]) != 1 or g["chg"] is None:
                continue
            move = g["chg"]
        sd = stdev(b - a for a, b in zip(history, history[lag:]))
        if sd and math.isfinite(move) and abs(move / sd) > abs(largest):
            largest, weeks = move / sd, lag
    if abs(largest) >= 2:
        signal, side = ("SURGE", 1) if largest > 0 else ("DROP", -1)
        return signal, side, f"CFTC {weeks}w {largest:+.1f}σ"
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

    # A Monday's nearest-week baseline may be last Monday, which the weekly
    # chart has already replaced with Wednesday. Use the table's Δ wk, never
    # Δ last, over the sd of past weekly changes. Four weeks use the chart.
    prior = m["wk_ago"]
    change = g["chg"] if prior and week(prior) == week(obs) - 1 else None
    flip, flip_from = _flip(m, g, dates, nets, ranks["p3y"])

    row = score(net, zip(dates[-N:-1], nets[-N:-1]), tab="cftc", item_id=key,
                label=f"{key} · {LABEL[group]}", obs_date=obs, as_of=as_of,
                stale=obs < expected, flip=bool(flip), lags=(1, 4),
                deltas=(change, net - nets[-5]), lookback="3y",
                x=dict(instrument=MARKET.get(key, key), group=group, flip=flip,
                       flip_from=flip_from, week_from=prior, month_from=dates[-5], **ranks))
    if not row or (not row["signal"] and not include_quiet):
        return None
    side = "long" if net > 0 else "short" if net < 0 else "flat"
    parts = [f"3y net p{ranks['p3y']:g} (net {side})"]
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
