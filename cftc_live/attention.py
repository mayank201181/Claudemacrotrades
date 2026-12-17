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
from .build import WIN, week
from .schedule import expected_report, release_utc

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


def _candidate(m, h, group, g, as_of, expected):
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
    if not row or not row["signal"]:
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
    return report(rows, as_of, built_at=meta["generated"], report_date=meta["report_date"],
                  next_release_utc=meta.get("next_release_utc"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="output file, default attention.json beside cftc.json")
    args = parser.parse_args()
    table = json.loads((args.source / "cftc.json").read_text())
    history = json.loads((args.source / "hist.json").read_text())
    write_report(args.out or args.source / "attention.json", build(table, history))
