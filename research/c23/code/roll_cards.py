"""Owner correction. Label switch exposure without changing the case population."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from switches import large_dates, touches, RAW_FRONT


def prepare(tape, bars):
    """Precompute the superseded additive path on the identical session index."""
    if tape.market == "BRENT":
        tape.brent_dates = tuple(large_dates())
        if not set(tape.brent_dates).issubset(tape.days):
            raise ValueError("Switch calendar and Brent tape differ")
    if tape.market not in RAW_FRONT:
        return
    from card_groups import _measurements
    if tape.values != tape.close:
        raise ValueError(f"Raw metal path not selected for {tape.market}")
    old = [float(b["value_adjusted"]) for b in bars]
    move, sigma, hits, div = _measurements(tape.close, old, tape.unit, True, tape.blocks)
    tape.adjusted = replace(tape, values=old, move=move, sigma=sigma, hits=hits, divisor=div)


def exposure(tp, t, *, scale=True, horizons=(2, 5, 10, 20), further=None):
    """Only original Brent entry observations can have a direct switch flag."""
    if not tp.brent_dates:
        return {}
    windows = {f"move{h}": (t, t+h) for h in horizons}
    if scale:
        windows["scale60"] = (t-60, t)
    if further is not None:
        windows["further"] = (t, further)
    flags = {}
    for name, (a, b) in windows.items():
        if a >= 0 and b < len(tp.days) and tp.blocks[a] == tp.blocks[b]:
            found = touches(tp.brent_dates, tp.days[a], tp.days[b])
            if found:
                flags[name] = list(found)
    return flags


def annotate(tape, result, i):
    """A case's own unit and an independently scaled adjusted comparison."""
    from card_groups import H, _numeric
    if tape.adjusted is not None:
        result["move_basis"] = "London fixing" if result["source"] == "LBMA" else "raw front including carry"
        for label, series in (("moves_adjusted_check", tape.adjusted.move), ("moves_sigma", tape.sigma),
                              ("moves_sigma_adjusted_check", tape.adjusted.sigma)):
            result[label] = {str(h): _numeric(series[h][i]) if i is not None else None for h in H}
        if i is None:
            for name, stamp in (("from_last_inside_ex_post", "end"), ("from_third_outside", "confirmed_on")):
                result[name+"_adjusted_check"] = {
                    str(h): _numeric(tape.adjusted.move[h][tape.idx(result[stamp])]) for h in H}
    if tape.brent_dates:
        b, c = tape.idx(result["end"]), tape.idx(result["confirmed_on"])
        windows = {"last_inside": exposure(tape, b, scale=False, horizons=(*H, 60)),
                   "confirmation": exposure(tape, c, scale=False)}
        if i is not None:
            windows["reached"] = exposure(tape, i, horizons=(*H, 60))
        result["brent_switches"] = {k: v for k, v in windows.items() if v}
        result["brent_switch_flag"] = any(windows.values())


def annotate_group(result, tapes, market, signal, side, age, by_class, margin, since):
    """Same population under the old return basis. All clocks stay fixed."""
    from card_groups import groups
    own = tapes[market]
    if (by_class and own.meta["asset_class"] == "Commodity") or own.adjusted is not None:
        other = {k: tp.adjusted or tp for k, tp in tapes.items()}
        previous = groups(other, market, signal, side, age, by_class=by_class, m=margin, since=since)
        for metric in ("ended_before", "reached"):
            assert result[metric]["n"] == previous[metric]["n"]
        result["adjusted_check"] = {k: previous[k] for k in ("ended_before", "reached", "conditional_on_reaching")}


def warning(events, tp, a, b, anchor, t, j=None):
    """Attach a date list for each affected source window in the card's group."""
    if tp.brent_dates:
        reached = anchor == "reached"
        window = exposure(tp, t, scale=reached, horizons=(2, 5, 10, 20, 60) if reached else (2, 5, 10, 20),
                          further=j if reached else None)
        if window:
            events.append(dict(market=tp.market, start=tp.days[a], end=tp.days[b],
                               anchor=anchor, date=tp.days[t], affected=window))


def card_warning(row, tp):
    from regime_views import active_panels
    # Differentiate the instrument itself from shared commodity comparators.
    for section, _, _ in active_panels(row):
        for p in (section, section["since_2000"]):
            for field in ("past", "relatives"):
                for case in p[field]:
                    if case.get("brent_switch_flag"):
                        row["brent_case_flag"] = True
            if p["groups_class"].get("brent_switch_flag"):
                row["brent_class_flag"] = True
    if tp.market == "BRENT":
        row["brent_current_scale"] = exposure(tp, len(tp.days)-1, horizons=())
        row["brent_case_flag"] = bool(row["brent_current_scale"] or row.get("brent_case_flag"))
    if row.get("brent_case_flag") or row.get("brent_class_flag"):
        row["brent_warning"] = (
            "Brent history includes an estimated switch gap over 3%. See each affected window."
            if row.get("brent_case_flag") else
            "Only the commodity-class comparison includes Brent windows with estimated switch gaps over 3%.")


def mark_current(doc, tapes):
    tp = tapes["BRENT"]
    doc["method"]["metal_moves"] = (
        "Raw gold, silver and copper fronts include carry at switches. The earlier additive path "
        "is reported in adjusted_check and moves_adjusted_check, with its own volatility. "
        "London fixings are common. Brent retains the adjustment. brent_switch_flag marks "
        "an absolute removed gap above 3% of the previous close in a reported window. "
        "A gap belongs to the incoming date and affects (entry, endpoint]. scale60 is the "
        "60-change volatility through entry. Class flags refer to Brent observations only.")
    doc["brent"] = dict(source="Yahoo BZ=F", start_year=int(tp.days[0][:4]),
                         card_present=any(x["market"] == "BRENT" for x in doc["markets"]),
                         as_of=tp.days[-1], switches_over_3pct=list(tp.brent_dates),
                         scale60=exposure(tp, len(tp.days)-1, horizons=()).get("scale60", []),
                         details="brent_switches.csv")
    for row in doc["markets"]:
        card_warning(row, tapes[row["market"]])
