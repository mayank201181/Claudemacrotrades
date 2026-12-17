"""Comparisons for alternative-data series. The owner's rule (29 Nov 2026): no raw level on its own; every number
is shown against something (year on year, a smoothed average against the same window a year ago, a percentile of
its own history, or a pre-pandemic baseline).

Daily series (TSA): day-of-week aligned YoY (t vs t-364), 7/28/91-day sums against the same days a year earlier,
the same with holiday-shift adjustment (holidays.comparator), month to date against last year, a seasonal rank of
the 7-day average against the same week of every clean year, and percentiles of the YoY readings against their own
post-pandemic history.
Weekly series (EIA product supplied, jobless claims): 4- and 13-week averages against the same weeks a year
earlier (52 weeks back, so the week of year lines up), seasonal rank against the same week of earlier years.
Level/index series (Indeed postings, NY Fed WEI): YoY or change, plus percentile of the level since a stated start.

Percentile = (below + half of ties) / n * 100 over the stated sample, today included.
"""
import datetime as dt
import math
from collections import Counter

import pandas as pd

from .holidays import comparator as _comparator, gaps

COVID = (dt.date(2020, 3, 1), dt.date(2022, 3, 31))  # comparisons touching this span are left out of percentiles


def pct_rank(sample, x):
    s = [v for v in sample if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if x is None or not s or (isinstance(x, float) and math.isnan(x)):
        return None
    below = sum(v < x for v in s)
    ties = sum(v == x for v in s)
    return round(100.0 * (below + 0.5 * ties) / len(s), 1)


def _r(x, nd=4):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else round(float(x), nd)


def _clean(first, last):
    """The entire inclusive interval must lie outside the excluded span."""
    return last < COVID[0] or first > COVID[1]


def _relative(current, base):
    return current / base - 1 if current is not None and base not in (None, 0) else None


def _alignment(v, last, n, table):
    """Retain the existing per-day comparison. Also shift the whole block once
    by the holiday covering most of its dates (latest wins a tie)."""
    days = [last - dt.timedelta(days=i) for i in range(n)]
    mapped = [_comparator(d, table=table) for d in days]
    prior = [c for c, _ in mapped]
    offsets = Counter((name, d-c) for d, (c, name) in zip(days, mapped) if name)
    weekday = dt.timedelta(weeks=52)
    anchor, shift = offsets.most_common(1)[0][0] if offsets else ("Weekday", weekday)
    missing = gaps(table, {d.year-k for d in days for k in (0, 1)})

    def compare(ref):
        if all(d in v and math.isfinite(v[d]) for d in days + ref):
            return _r(_relative(sum(v[d] for d in days), sum(v[d] for d in ref)))
        return None

    return dict(days=n, start=str(days[-1]), distinct=len(set(prior)),
                mapped=compare(prior), weekday=compare([d-weekday for d in days]),
                weekday_end=str(last-weekday), anchor=None if missing else anchor,
                aligned=None if missing else compare([d-shift for d in days]),
                aligned_end=None if missing else str(last-shift))


def unambiguous(s):
    duplicate = set(s.index[s.index.duplicated()]) | s.attrs.get("duplicate", set())
    return s[~s.index.isin(duplicate)] if duplicate else s


def daily(s, pct_start=dt.date(2023, 1, 1), chart_days=800, holidays=None, flip_days=14):
    """s: pandas Series of floats indexed by datetime.date, one row per day (gaps allowed). holidays: holiday set
    from holidays.py (None = US travel holidays; PLAIN = none; ASIA = Lunar New Year and Golden Week)."""
    if holidays is not None:
        tbl = holidays

        def comparator(d, lag_years=1):  # noqa: F811 - the same comparison with this series' holiday set
            return _comparator(d, lag_years, tbl)
    else:
        comparator = _comparator
    s = unambiguous(s).dropna().sort_index()
    v = {d: float(x) for d, x in s.items()}
    days = sorted(v)
    last = days[-1]
    lag = dt.timedelta(days=364)
    positions = {d: i for i, d in enumerate(days)}
    prior = {d: comparator(d)[0] for d in days}

    def window(end, n):
        i = positions.get(end)
        if i is None or i + 1 < n or (end - days[i + 1 - n]).days != n - 1:
            return None
        return days[i + 1 - n:i + 1][::-1]

    def yoy(end, n, adjusted=True):
        """Relative change and percentile eligibility using the actual comparator dates."""
        ds = window(end, n)
        if not ds:
            return None, False
        cs = [prior[d] for d in ds] if adjusted else [d - lag for d in ds]
        if not all(c in v for c in cs):
            return None, False
        clean = _clean(ds[-1], end) and all(_clean(c, c) for c in cs)
        return _relative(sum(v[d] for d in ds), sum(v[c] for c in cs)), clean

    def avg(end, n):
        ds = window(end, n)
        return sum(v[d] for d in ds) / n if ds else None

    # history of the YoY readings (for percentiles and the chart)
    hist = {"d": [], "yoy7_adj": [], "yoy28_adj": [], "yoy91": [], "vs2019_7": []}
    p7, p28, p91 = [], [], []
    chart_start = last - dt.timedelta(days=chart_days)
    for d in days:
        if d < min(chart_start, pct_start):
            continue
        (y7, c7), (y28, c28), (y91, c91) = yoy(d, 7), yoy(d, 28), yoy(d, 91, False)
        if d >= pct_start:
            for sample, value, clean in ((p7, y7, c7), (p28, y28, c28), (p91, y91, c91)):
                if clean and value is not None:
                    sample.append(value)
        if d >= chart_start:
            a7 = avg(d, 7)
            b7 = avg(comparator(d, d.year - 2019)[0], 7) if d.year > 2019 else None
            hist["d"].append(d.isoformat())
            hist["yoy7_adj"].append(_r(y7))
            hist["yoy28_adj"].append(_r(y28))
            hist["yoy91"].append(_r(y91))
            hist["vs2019_7"].append(_r(_relative(a7, b7)))

    # month to date against last year: day-of-week aligned and holiday adjusted
    mtd = [d for d in days if d.year == last.year and d.month == last.month and d <= last]
    mtd_ly = [d - lag for d in mtd]
    mtd_adj = [prior[d] for d in mtd]
    mtd_out = None
    if len(mtd) == last.day and all(d in v for d in mtd_ly) and all(d in v for d in mtd_adj):
        cur = sum(v[d] for d in mtd)
        ly, adj = sum(v[d] for d in mtd_ly), sum(v[d] for d in mtd_adj)
        mtd_out = dict(days=len(mtd), start=mtd[0].isoformat(), diff=round(cur - ly),
                       yoy=_r(_relative(cur, ly)), diff_adj=round(cur - adj), yoy_adj=_r(_relative(cur, adj)))

    # seasonal rank: this week's 7-day average against the same aligned week of every clean earlier year
    a_now = avg(last, 7)
    same_week = {}
    for k in range(1, 15):
        d0 = comparator(last, k)[0]
        if d0 < days[0]:
            break
        # At New Year the same weekday can actually fall in the adjacent calendar year.
        if COVID[0].year <= last.year - k <= COVID[1].year:
            continue
        a = avg(d0, 7)
        if a is not None:
            same_week[last.year - k] = a
    rank = 1 + sum(a > a_now for a in same_week.values()) if a_now is not None else None

    y7, y28, y91 = yoy(last, 7)[0], yoy(last, 28)[0], yoy(last, 91, False)[0]
    then = yoy(last - dt.timedelta(days=flip_days), 28)[0]
    flip = None
    if y28 is not None and then is not None and y28 * then < 0:
        flip = "up" if y28 > 0 else "down"
    latest = dict(
        date=last.isoformat(), value=v[last],
        day_yoy=_r(_relative(v[last], v.get(last - lag))),
        day_comp=(last - lag).isoformat(),
        yoy7=_r(yoy(last, 7, False)[0]), yoy7_adj=_r(y7), yoy28_adj=_r(y28), yoy91=_r(y91),
        pct_yoy28_adj=pct_rank(p28, y28), flip28=flip, flip_days=flip_days,
        yoy91_adj=_r(yoy(last, 91)[0]),
        avg7=_r(a_now, 0), avg91=_r(avg(last, 91), 0),
        pct_yoy7_adj=pct_rank(p7, y7), pct_yoy91=pct_rank(p91, y91),
        pct_n=len(p7), pct_n_28=len(p28), pct_n_91=len(p91),
        pct_start=pct_start.isoformat(),
        vs2019_7=hist["vs2019_7"][-1] if hist["vs2019_7"] else None,
        holiday=comparator(last)[1],
        alignment={key: _alignment(v, last, n, holidays)
                   for key, n in (("7d", 7), ("28d", 28), ("91d", 91), ("MTD", last.day))},
        seasonal_rank=rank, seasonal_years=sorted(same_week) + [last.year],
        mtd=mtd_out,
    )
    # seasonal overlay: 7-day average for each clean year over the same aligned 120-day window ending 30 days ahead
    overlay = {}
    for k in range(0, 8):
        end = (comparator(last, k)[0] if k else last) + dt.timedelta(days=30)
        if k and COVID[0].year <= last.year - k <= COVID[1].year:
            continue
        row = [avg(end - dt.timedelta(days=i), 7) for i in range(119, -1, -1)]
        if any(a is not None for a in row):
            overlay[str(last.year - k)] = [_r(x, 0) for x in row]
    return dict(latest=latest, hist=hist, overlay=dict(series=overlay, end_offset=30, len=120))


def weekly(s, pct_start=dt.date(2010, 1, 1), holidays=None):
    """s: Series of floats indexed by week-ending datetime.date (one row per week)."""
    s = s.dropna().sort_index()
    # Opt-in weekly calendars only. Keep a missing report missing, rather than moving all
    # following 52-week matches forward by one row. A weekly anchor maps to the closest
    # same weekday relative to the previous holiday (at most three days off).
    if holidays is not None:
        first, final = s.index[0], s.index[-1]
        if any((day - first).days % 7 for day in s.index):
            raise ValueError("Inconsistent week-ending day")
        s = s.reindex(pd.date_range(first, final, freq="7D").date)
        pct_start = max(first + dt.timedelta(weeks=65), pct_start)
    values = {d: float(t) for d, t in s.items()}
    last = max(values)
    lag = dt.timedelta(weeks=52)

    def prior(end, years=1):
        if holidays is not None:
            match, name = _comparator(end, years, holidays)
            if name:
                # Nearest week-end on this series' actual reporting weekday.
                return end + dt.timedelta(weeks=((match - end).days + 3) // 7)
        return end - years * lag

    def mean(end, k):
        window = [values.get(end - dt.timedelta(weeks=i)) for i in reversed(range(k))]
        return sum(window) / k if all(x is not None and math.isfinite(x) for x in window) else None

    def yoy(end, k):
        return _relative(mean(end, k), mean(prior(end), k))

    def clean(end, k):
        return _clean(end - dt.timedelta(days=k * 7 - 1), end)

    hist = {"d": [], "yoy4": [], "yoy13": []}
    p4, p13 = [], []
    for d in values:
        y4, y13 = yoy(d, 4), yoy(d, 13)
        if d >= pct_start:
            for sample, value, k in ((p4, y4, 4), (p13, y13, 13)):
                if value is not None and clean(d, k) and clean(prior(d), k):
                    sample.append(value)
        if d >= last - dt.timedelta(days=5 * 365):
            hist["d"].append(d.isoformat())
            hist["yoy4"].append(_r(y4))
            hist["yoy13"].append(_r(y13))
    same = {}
    for k in range(1, 11):
        earlier = prior(last, k)
        a = mean(earlier, 4)
        if a is not None and clean(earlier, 4):
            same[earlier.year] = a
    a4 = mean(last, 4)
    y4, y13 = yoy(last, 4), yoy(last, 13)
    latest = dict(date=last.isoformat(), value=values[last], wk_yoy=_r(yoy(last, 1)),
                  avg4=_r(a4, 1), yoy4=_r(y4), yoy13=_r(y13),
                  pct_yoy4=pct_rank(p4, y4), pct_yoy13=pct_rank(p13, y13), pct_start=pct_start.isoformat(),
                  pct_n=len(p4), pct_n_13=len(p13),
                  seasonal_rank=1 + sum(a > a4 for a in same.values()) if a4 is not None and (same or holidays is None) else None,
                  seasonal_years=sorted(same) + [last.year])
    return dict(latest=latest, hist=hist)


def level(s, yoy_lag_days=364, pct_start=None, base=None, chart_days=5 * 365, change_days=91, stride=1,
          window_days=1):
    """Index or rate series. YoY (or change) against yoy_lag_days back, change over change_days, percentile of the
    level since pct_start (pandemic span excluded), distance from a base value (e.g. Indeed's 1 Feb 2020 = 100)."""
    s = s.dropna().sort_index()
    v = {d: float(x) for d, x in s.items()}
    days = sorted(v)
    last = days[-1]

    def near(d, tol=6):
        for k in range(tol + 1):
            for dd in (d - dt.timedelta(days=k), d + dt.timedelta(days=k)):
                if dd in v and dd <= last:
                    return dd
        return None

    ly = near(last - dt.timedelta(days=yoy_lag_days))
    ch = near(last - dt.timedelta(days=change_days))
    span = dt.timedelta(days=window_days - 1)
    sample = [v[d] for d in days if (pct_start is None or d >= pct_start) and _clean(d - span, d)]
    hist = {"d": [], "v": []}
    for d in days[::-1][::stride][::-1]:
        if d >= last - dt.timedelta(days=chart_days):
            hist["d"].append(d.isoformat())
            hist["v"].append(_r(v[d]))
    latest = dict(date=last.isoformat(), value=_r(v[last]),
                  yoy=_r(v[last] / v[ly] - 1) if ly and v[ly] else None, yoy_diff=_r(v[last] - v[ly]) if ly else None,
                  yoy_date=ly.isoformat() if ly else None,
                  chg=_r(v[last] - v[ch]) if ch else None, chg_days=change_days,
                  pct=pct_rank(sample, v[last]), pct_start=(pct_start or days[0]).isoformat(), pct_n=len(sample),
                  vs_base=_r(v[last] / base - 1) if base else None)
    return dict(latest=latest, hist=hist)
