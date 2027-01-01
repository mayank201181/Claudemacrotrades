"""Section 8. Split shorter and surviving spells at their own observable dates.

The context records have no directional claim, p-value or optimisation. A stay
ending earlier has no day N. It can only be tagged at its last inside and
confirmation closes. Never invent a day N by looking beyond that episode.
"""
from __future__ import annotations

import csv
from contextlib import contextmanager
import gzip
import io
import numpy as np

from card_groups import H, REGIME, FIELDS, MISSING, read_tapes
from panel import ROOT, WORK, SIDES
import today
import roll_cards
import card_controls

SWITCHES = ("vix", "dollar", "curve_level")
ANCHORS = ("last_inside", "confirmation", "reached")
WINDOWS = ("all", "since_2000")


@contextmanager
def table(path, fields):
    with gzip.GzipFile(path, "wb", mtime=0, compresslevel=6) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=fields)
            out.writeheader()
            yield out


def case_rows(members, signal, m, side, age):
    """One row per observed anchor. Never extend a shorter stay to N."""
    extreme = min if side == 1 else max
    for tp in members:
        flags, runs = tp.states[signal, m]
        for a, b, c in runs[side]:
            if c is None:
                continue
            if b-a+1 >= age:
                i = next(day for day in range(a+age-1, b+1) if flags[day] == side)
                anchors = (("reached", i),)
                j = extreme(range(i, b+1), key=tp.close.__getitem__)
                further = tp.native(i, j)
            else:
                anchors = (("last_inside", b), ("confirmation", c))
                further = np.nan
            for anchor, t in anchors:
                row = dict(market=tp.market, source=tp.segments[a], first_close=tp.days[0],
                           start=tp.days[a], end=tp.days[b], confirmed=tp.days[c], length=b-a+1,
                           anchor=anchor, date=tp.days[t], proxy=int(m is not None and any(tp.proxy[a:c+1])),
                           further=further, **tp.regimes[t])
                row.update({"move"+str(h): float(tp.move[h][t]) for h in H})
                if tp.adjusted is not None:
                    row.update({f"adjusted_check_move{h}": float(tp.adjusted.move[h][t]) for h in H})
                    if anchor == "reached":
                        row["adjusted_check_further"] = tp.adjusted.native(t, j)
                if tp.brent_dates:
                    risk = roll_cards.exposure(tp, t, scale=anchor == "reached",
                                                further=j if anchor == "reached" else None)
                    row["brent_switch_flag"] = int(bool(risk))
                    row.update({"brent_"+key: " ".join(days) for key, days in risk.items()})
                yield row


def stats(rows, col, side):
    x = np.fromiter((row[col] for row in rows), float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [0, None, None, None]
    return [int(len(x)), float(np.median(x)), float(x.mean()), float(x.min() if side == 1 else x.max())]


def summarize(rows, anchor, s):
    result = dict(n=len(rows), proxy_n=sum(row["proxy"] for row in rows), fewer_than_ten=len(rows) < 10)
    for h in H:
        result["move"+str(h)] = stats(rows, "move"+str(h), s)
    if anchor == "reached":
        result["further"] = stats(rows, "further", s)
    return result


def compare(rows, today_state, side, start_year, sources, *, since=0):
    selected = [r for r in rows if int(r["start"][:4]) >= since]
    answer = dict(start_year=max(start_year, since), sources=sources, views={})
    for anchor in ANCHORS:
        obs = [r for r in selected if r["anchor"] == anchor]
        output = {"unfiltered": summarize(obs, anchor, side), "missing": {}}
        for key in SWITCHES:
            keep = [r for r in obs if r[key] == today_state[key]]
            output[key] = summarize(keep, anchor, side)
            output["missing"][key] = sum(r[key] in ("", None, MISSING[key]) for r in obs)
        joint = [r for r in obs if r["all_three"]]
        output["all_three"] = dict(n=len(joint), fewer_than_ten=len(joint) < 10,
                                   cases=[[r["market"], r["start"], r["date"]] for r in joint])
        answer["views"][anchor] = output
    return answer


def filtered(members, signal, m, s, age, now, scope, name, archive, results):
    unit = members[0].unit
    keys = dict(scope=scope, population=name, margin=m, signal=signal, side=SIDES[s], N=age, unit=unit)
    events = list(case_rows(members, signal, m, s, age))
    for r in events:
        observed = {"above", "below", "just crossed"}
        r["dollar_difference"] = ("no reading" if r["dollar"] not in observed or r["dxy"] not in observed else
                                  "same" if r["dollar"] == r["dxy"] else
                                  "crossing" if "just crossed" in (r["dollar"], r["dxy"]) else "opposite")
        r["all_three"] = int(all(r[k] == now[k] for k in SWITCHES))
        line = {**keys, **{k: (f"{v:.9g}" if np.isfinite(v) else "")
                           if isinstance(v, float) else v for k, v in r.items()}}
        archive[0].writerow(line)
        if r["dollar_difference"] in ("crossing", "opposite"):
            archive[1].writerow(line)
    docs = {}
    for label, cutoff in zip(WINDOWS, (0, 2000)):
        ss = [tp.sample("2000-01-01" if cutoff else None) for tp in members]
        names = sorted({seg for _, segments in ss for seg in segments})
        start_year = min(int(day[:4]) for day, _ in ss)
        panel = compare(events, now, s, start_year, names, since=cutoff)
        docs[label] = panel
        for anchor, choices in panel["views"].items():
            for key, data in choices.items():
                if key == "missing":
                    continue
                base = dict(**keys, period=label, start_year=panel["start_year"], source="/".join(names),
                            anchor=anchor, view=key, state=now.get(key, ""),
                            no_reading=choices["missing"].get(key, ""))
                results.writerow({**base, **{k: v for k, v in data.items() if not isinstance(v, list)},
                                  **{f"{h}_{stat}": val for h, path in data.items()
                                     if h.startswith("move") or h == "further"
                                     for stat, val in zip(("n", "median", "mean", "worst"), path)}})
        assert (panel["views"]["confirmation"]["unfiltered"]["n"] ==
                panel["views"]["last_inside"]["unfiltered"]["n"])
    return docs


def active_panels(row):
    """Card primary at each margin plus all supplementary price and oscillator clocks."""
    for panel in (row, row["one_margin"]):
        primary = panel.get("past_signal")
        if not primary or not panel.get("age"):
            continue
        yield panel, primary, panel["margin"] if primary.isdigit() else None
        clocks = {**panel["zones"], **{k: panel[k] for k in ("rsi", "macd") if k in panel}}
        for name, current in clocks.items():
            if name != primary and current.get("groups"):
                yield current, name, panel["margin"] if name.isdigit() else None


def add_regime_views(doc, tapes, output=ROOT):
    now = {k: doc["regime_now"][k]["state"] for k in SWITCHES}
    if any(not state or state.startswith("no ") for state in now.values()):
        raise ValueError("Missing current state. Do not match missing histories to missing states.")
    doc["method"]["regime_views"] = (
        "Context only. Each move vector gives [n, median, mean, worst] in the market's native unit. "
        "Survivors use the first in-zone close at age N or later. Shorter stays have no N. "
        "Their last_inside and confirmation filters each use their own date. Do not add these two counts. "
        "Single switches compare with regime_now. Curve slope is a tag only. All-three lists contain "
        "[market, start, anchor date]. See regime_cases.csv.gz for the full dates, source tags and moves. "
        "Fewer than ten is thin. Missing readings are in the unfiltered view. Secondary clocks with "
        "their own history carry their own views. Class keys use the 252-session rule.")
    base = ["scope", "population", "margin", "signal", "side", "N", "unit"]
    case_cols = base + ["dollar_difference", "market", "source", "first_close", "start", "end", "confirmed", "length", "anchor",
                        "date", "proxy", *FIELDS, "all_three", *["move"+str(h) for h in H], "further"]
    case_cols += [f"adjusted_check_move{h}" for h in H] + ["adjusted_check_further", "brent_switch_flag",
                  "brent_scale60", "brent_further"] + [f"brent_move{h}" for h in H]
    view_cols = base + ["period", "start_year", "source", "anchor", "view", "state", "no_reading",
                        "n", "proxy_n", "fewer_than_ten"] + [
                            label+"_"+measure for label in [*["move"+str(h) for h in H], "further"]
                            for measure in ("n", "median", "mean", "worst")]
    with (table(output/"regime_cases.csv.gz", case_cols) as cases,
          table(output/"dollar_case_differences.csv.gz", case_cols) as gaps,
          table(output/"regime_views.csv.gz", view_cols) as results):
        archive = (cases, gaps)
        for row in doc["markets"]:
            market = row["market"]
            tp = tapes[market]
            for section, signal, m in active_panels(row):
                side = 1 if section["side"] == "low" else -1
                panels = filtered([tp], signal, m, side, section["age"], now, "market", market, archive, results)
                for label, dest in (("all", section), ("since_2000", section["since_2000"])):
                    sub = panels[label]["views"]
                    for key, grp in (("reached", "reached"), ("confirmation", "ended_before")):
                        if sub[key]["unfiltered"]["n"] != dest["groups"][grp]["n"]:
                            raise ValueError(f"{market} group and regime ledger disagree")
                    dest["regime_views"] = panels[label]
                section["regime_class_key"] = tp.meta["asset_class"]
        classes = doc["regime_classes"] = {}
        for klass in sorted(set(tp.meta["asset_class"] for tp in tapes.values())):
            members = [tp for tp in tapes.values() if tp.meta["asset_class"] == klass]
            assert len(set(tp.unit for tp in members)) == 1
            classes[klass] = []
            for m in (.5, 1.):
                for s in SIDES:
                    for age in (10, 20, 45):
                        panels = filtered(members, "252", m, s, age, now, "class", klass, archive, results)
                        classes[klass].append(dict(margin=m, side=SIDES[s], age=age, unit=members[0].unit, **panels))
    roll_cards.mark_current(doc, tapes)
    card_controls.add(doc, tapes)
    return doc


if __name__ == "__main__":
    print("Reading card tapes", flush=True)
    tapes = read_tapes(WORK)
    print("Building both margin panels", flush=True)
    document = today.load(WORK, tapes)
    print("Attaching dated regime context", flush=True)
    add_regime_views(document, tapes)
    today.write(document)
