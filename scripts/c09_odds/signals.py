"""Only the transformations and confirmation rules on the sealed C09 shortlist.

Inputs map reference months to (publication date, value). A release clock is a
sequence of assessments, including neutral ones. Missing months stay missing.
"""
from __future__ import annotations

from datetime import timedelta
from itertools import groupby
from statistics import fmean

import numpy as np
import pandas as pd

if __package__:
    from .snapshot import Report
else:
    from snapshot import Report

DAY = timedelta(days=1)
METHODS = {
    "permits": ("archive", "alfred_permits"),
    "claims": ("archive", "alfred_claims"),
    "continuing": ("archive", "alfred_claims"),
    "petroleum": ("archive", "eia_weekly"),
    "IP_USA": ("archive", "g17_initial_chain"),
    "ISM_PRICES_USA": ("archive", "report_captures"),
    "EMPLOYMENT_HISTORY_USA": ("archive", "report_captures"),
    "ORDERS_HISTORY_USA": ("archive", "report_captures"),
}
REVISED = {"hours", "sahm", "BCI_USA", "GACDFSA066MSFRBPHI", "NOCDFSA066MSFRBPHI"}


def definitions(questions):
    result = {}
    for q in questions:
        for key, name, prefix in (("signal", "series", ""), ("confirm", "second", "second_")):
            if q[key]:
                result[q[key]] = (q[name], q[prefix + "transform"], q[prefix + "rule"])
    return result


def weekly(records, cut):
    """At least three weekly prints including one within seven days of month-end."""
    result = {}
    dates = sorted(d for d, (stamp, _) in records.items() if stamp <= cut)
    for month, group in groupby(dates, lambda d: pd.Period(d, "M")):
        weeks = list(group)
        end = month.end_time.date()
        if len(weeks) >= 3 and end < cut and (end - weeks[-1]).days <= 7:
            issued = max(end + DAY, max(records[d][0] for d in weeks))
            result[month] = issued, fmean(records[d][1] for d in weeks)
    return result


def annual(data, difference=False):
    result = {}
    for m, (when, x) in data.items():
        if m - 12 in data:
            prior, base = data[m - 12]
            if difference or base > 0:
                result[m] = max(when, prior), x - base if difference else 100 * (x / base - 1)
    return result


def transformed(data, method):
    if method == "level":
        return data
    lag = {"d3": 3, "d12": 12}[method]
    return {m: (max(data[m-i][0] for i in range(lag+1)), x - data[m-lag][1])
            for m, (_, x) in data.items() if all(m-i in data for i in range(lag+1))}


def direction(values, rule):
    if rule == "mean":
        # Cross the previous 36-month mean of the change, including exact prior ties.
        prev, now = [round(values[i+36] - fmean(values[i:i+36]), 10) for i in (0, 1)]
        return int(prev <= 0 < now) - int(prev >= 0 > now)
    smooth = np.round([fmean(values[i:i+3]) for i in range(len(values)-2)], 10)
    if rule == "C08":
        others = smooth[[0, 1, 3, 4]]
        return int(smooth[2] < others.min()) - int(smooth[2] > others.max())
    # BB4 uses the first extremum in a tie, plus a strict right-hand move.
    if smooth.argmin() == 4 and (smooth[5:] > smooth[4]).any():
        return 1
    if smooth.argmax() == 4 and (smooth[5:] < smooth[4]).any():
        return -1
    return 0


def assessments(tape, definition, data, cut):
    """Extend, never replace, the already published C09 assessment clock."""
    name, method, rule = definition
    usable = {m: (t, x) for m, (t, x) in data.items() if t <= cut and m.end_time.date() < cut}
    if name in ("hours", "claims", "continuing", "petroleum"):
        usable = annual(usable, difference=name == "hours")
    orient = -1 if name in ("claims", "continuing", "sahm", "baa") else 1
    series = transformed(usable, method)
    width = {"C08": 7, "BB4": 11, "mean": 38}[rule]
    quality = int(name not in REVISED and "ISM" not in name and "_HISTORY_" not in name)
    status, evidence = METHODS.get(name, ("unverified", "published_history"))
    if name.startswith("joint_"):
        status, evidence = "market", "joint_as_of"
    if name in ("curve2", "curve3m", "baa"):
        status, evidence = "unverified", "month_end_plus_seven"

    prev = pd.Period(tape[-1].month, "M")
    turns = [(pd.Period(r.month, "M"), r.direction) for r in tape if r.direction]
    by_issue = {}
    for m in sorted(t for t in series if t > prev):
        window = [series.get(m - i) for i in reversed(range(width))]
        if None in window:
            continue
        dates, values = zip(*window)
        stamp = max(dates)
        if stamp <= tape[-1].available or (stamp - m.end_time.date()).days > 125:
            continue
        side = direction([orient * float(x) for x in values], rule)
        if rule == "BB4":
            if m != prev + 1:
                turns.clear()
            if side and turns:
                last, kind = turns[-1]
                if (side == kind or m.ordinal - last.ordinal < 4
                        or any(s == side and m.ordinal - t.ordinal < 15 for t, s in turns[-2:])):
                    side = 0
            if side:
                turns.append((m, side))
        prev = m
        # A catch-up publication supplies one assessment, for the latest reference.
        by_issue[stamp] = Report(tape[0].signal, m.start_time.date(), stamp, side, quality,
                                  status if side else "", evidence if side else "")
    return [by_issue[t] for t in sorted(by_issue)]
