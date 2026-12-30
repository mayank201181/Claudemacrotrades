"""Build the compact tab payload from one Asia flows carry and public prices.

From the project root, use python -m research.c31.build_flows_stats --help.
A direct script invocation works as well. No tables of research results are read.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "research.c31"

import numpy as np
import pandas as pd

from asiaflows import build
from .conversion import obtain
from .inference import cluster, median, up
from .match import design
from .observations import dashboard_lines, NOT_DAILY
from .prices import days, load_panel, date_label, END
from .verify_inputs import WORK, HERE, STATE

LIMIT = 300_000
DEFAULT_WINDOWS = (1, 5, 20, 60)
ALIASES = {"1": None, "5": 1, "20": 4, "60": 12}


def number(x, digits=4):
    return round(float(x), digits) if x is not None and np.isfinite(x) else None


def historical(total):
    """Inclusive signed tail of today's amount. Only earlier observations can qualify."""
    if len(total) == 0 or not np.isfinite(total[-1]):
        return np.zeros(len(total), bool)
    x = total[-1]
    a = total >= x if x > 0 else total <= x if x < 0 else np.isfinite(total)
    a[-1] = False
    return a


def compact_response(d, qualify, tape, h, cut):
    if tape is None:
        return [0, None, None, 0, None, None, None, None, 0]
    path = tape.future(h, max(END, cut))
    event = np.flatnonzero(qualify)
    gate = d.gate[event]
    event = event[gate <= cut]
    gate = d.gate[event]
    # A tab history at a later rebuild must never know an outcome after the data cut.
    ok = np.isfinite(path.obs[gate]) & (path.exit[gate] <= cut)
    event = event[ok]
    gate = gate[ok]
    dates, actual = cluster(gate, path.obs[gate])
    pairs = d.matches[event]
    control = d.gate[pairs.clip(min=0)]
    valid = ((pairs >= 0) & np.isfinite(path.obs[control]) & (path.exit[control] < gate))
    if path.published is not None:
        valid &= path.published[control] < gate
    _, x, y = cluster(gate[valid], path.obs[gate[valid]], path.obs[control[valid]])
    fresh = len(np.unique(gate[path.fresh[gate]]))
    return [len(dates), number(median(actual)), number(up(actual)), len(y),
            number(median(y)), number(up(y)), number(median(x)), number(up(x)), fresh]


def words(line, lookup):
    w = "4" if line.freq == "weekly" else "20"
    latest = lookup[w]
    text = "four weeks" if line.freq == "weekly" else "20 sessions"
    if latest["sum"] is None:
        return f"A missing observation or conversion blocks the latest {text}."
    amount = latest["sum"]
    description = "purchases" if amount > 0 else "sales" if amount < 0 else "flat flows"
    beginning = f"Net {description} of ${abs(amount)/1000:,.2f}bn over {text}"
    a = latest["after"]["fx"]["5"]
    if a[3] >= 10:
        def move(x):
            return "0.00%" if round(x, 2) == 0 else f"{x:+.2f}%"
        qualifier = (f"net {description} of at least ${abs(amount)/1000:,.2f}bn over {text}"
                     if amount else f"any net flow over {text}")
        warning = "" if a[8] else ", but no case had fresh New York closes throughout"
        return (f"On {a[3]} matched dates with {qualifier}, the median five-session "
                f"{line.home[0][3:]} move was {move(a[6])} versus {move(a[4])} on ordinary dates{warning}.")
    if a[0]:
        return (f"{beginning} had {a[0]} prior release dates with a five-session "
                f"{line.home[0][3:]} move and only {a[3]} with a price match.")
    return (f"{beginning} had {latest['n']} earlier observations as large, "
            f"with no complete five-session {line.home[0][3:]} comparison.")


def payload(state, lines, panel):
    cut = int(days([pd.Timestamp(state["built_at"]).tz_convert("America/New_York").date()])[0])
    data = {
        "version": 1, "as_of": state["built_at"], "unit": "USD mn", "percentile": "past only, midrank, 0 to 100",
        "rule": "Earlier sums at least as positive or at least as negative. Zero admits all. Last 30 dates newest first.",
        "after": "First close after the release day, then 5 or 20 actual sessions. Up means positive. Ties are not up.",
        "markets": "FX up = local stronger vs USD. Index and FX log %. Yield change bp. Shares are fractions.",
        "match": "Earlier 25th to 75th percentile with similar price move. Medians use one observation per release date.",
        "columns": ["n", "median", "share_up", "n_matched", "normal_median", "normal_share_up",
                    "paired_case_median", "paired_case_share_up", "n_strict_clocks"],
        "fx_clock": "Last same-day hourly quote at or before NY17. Strict requires fresh NY17 throughout.",
        "weekly": {"units": "reporting weeks", "day_to_week_proxy": ALIASES, "one_day": NOT_DAILY,
                   "tab_long": "13 weeks, separately supplied"},
        "prices": {k: {"through": t.last, "from": t.first,
                       "age_days": int(cut - t.d[-1]), "round_trip": t.cost}
                   for k, t in sorted(panel.items()) if any(k in ln.home or k == ln.reference for ln in lines.values())},
        "lines": {}
    }
    now = pd.Timestamp(state["built_at"]).tz_convert("Asia/Singapore").to_pydatetime()
    for key, line in lines.items():
        boxes = {}
        is_week = line.freq == "weekly"
        for w in ((1, 4, 5, 12, 13, 20, 60) if is_week else DEFAULT_WINDOWS):
            d = design(line, w, panel, raw_tab=True)
            target = historical(d.amount)
            idx = np.flatnonzero(target)
            packet = {"sum": number(d.amount[-1], 2), "pct": number(d.f.pct.iat[-1], 2),
                      "history_n": int(d.f.past.iat[-1]), "n": int(len(idx)) if np.isfinite(d.amount[-1]) else None,
                      "dates": [date_label(d.date[k]) for k in idx[-30:][::-1]], "after": {}}
            for label, name in zip(("fx", "index", "yield"), line.home):
                packet["after"][label] = {str(h): compact_response(d, target, panel.get(name), h, cut)
                                           for h in (5, 20)}
            boxes[str(w)] = packet
        date = line.frame.index[-1].date()
        expected = build.expected_asof(line.src, now, set(line.closures))
        if line.src == "nsdl":
            from asiaflows.context import trade_day
            expected = pd.Timestamp(trade_day(str(expected))).date()
        stamp = line.frame.converted_at.iat[-1]
        data["lines"][key] = {
            "as_of": str(date), "known": str(line.frame.known.iat[-1].date()),
            "age_days": int((now.date()-date).days), "behind": bool(date < expected),
            "converted_at": None if pd.isna(stamp) else str(stamp.date()),
            "markets": dict(zip(("fx", "index", "yield"), line.home)),
            "reference": line.reference, "frequency": line.freq,
            "windows": boxes, "sentence": words(line, boxes),
            "day_windows": ALIASES if is_week else {str(w):w for w in DEFAULT_WINDOWS},
        }
    if "kr_res_us_equity" in data["lines"]:
        data["lines"]["kr_res_us_equity"]["coverage"] = (
            "KSD settlements change from total to 50 names on 17 Nov 2026. "
            "26 Nov is a monthly residual included in tab accounting only.")
    return data


def emit(data, path):
    body = (json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)+"\n").encode()
    if len(body) >= LIMIT:
        raise ValueError("flows_stats.json exceeds the 300 KB cap")
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(body)
    if json.loads(tmp.read_bytes()) != data:
        raise ValueError("round-trip failed")
    tmp.replace(path)
    return len(body)


def rebuild(state, work, *, cached=False):
    if not cached:
        from .markets.acquire import acquire
        from .rates import build as rates
        acquire(work, core=True)
        rates(work, offline=False)
    timestamp = pd.Timestamp(state["built_at"]).tz_convert("America/New_York")
    cutoff = timestamp.normalize().tz_localize(None) - pd.Timedelta(days=int(timestamp.hour < 17))
    fx = obtain(state, work)
    panel = load_panel(work, cutoff, core=True, optional=cached)
    if not panel:
        raise ValueError("empty public price cache")
    return payload(state, dashboard_lines(state, fx), panel)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, default=WORK/STATE)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--out", type=Path, default=HERE/"flows_stats.json")
    p.add_argument("--cached", action="store_true", help="Use existing price panel and conversion captures")
    a = p.parse_args()
    doc = rebuild(json.loads(a.state.read_bytes()), a.work, cached=a.cached)
    size = emit(doc, a.out)
    print(f"{len(doc['lines'])} lines, {size} bytes, state {doc['as_of']}")


if __name__ == "__main__":
    main()
