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

import pandas as pd

from .holidays import comparator as _comparator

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


def _clean(d, lag_days):
    """True when neither the date nor its comparator sits in the pandemic span."""
    c = d - dt.timedelta(days=lag_days)
    return not (COVID[0] <= d <= COVID[1] or COVID[0] <= c <= COVID[1])


def daily(s, pct_start=dt.date(2023, 1, 1), chart_days=800, holidays=None, flip_days=14):
    """s: pandas Series of floats indexed by datetime.date, one row per day (gaps allowed). holidays: holiday set
    from holidays.py (None = US travel holidays; PLAIN = none; ASIA = Lunar New Year and Golden Week)."""
    if holidays is not None:
        tbl = holidays

        def comparator(d, lag_years=1):  # noqa: F811 - the same comparison with this series' holiday set
            return _comparator(d, lag_years, tbl)
    else:
        comparator = _comparator
    s = s.dropna().sort_index()
    v = {d: float(x) for d, x in s.items()}
    days = sorted(v)
    last = days[-1]
    lag = dt.timedelta(days=364)

    def window(end, n):
        ds = [end - dt.timedelta(days=i) for i in range(n)]
        return ds if all(d in v for d in ds) else None

    def yoy_plain(end, n):
        ds = window(end, n)
        if not ds or not all(d - lag in v for d in ds):
            return None
        return sum(v[d] for d in ds) / sum(v[d - lag] for d in ds) - 1

    def yoy_adj(end, n):
        ds = window(end, n)
        if not ds:
            return None
        cs = [comparator(d)[0] for d in ds]
        if not all(c in v for c in cs):
            return None
        return sum(v[d] for d in ds) / sum(v[c] for c in cs) - 1

    def avg(end, n):
        ds = window(end, n)
        return sum(v[d] for d in ds) / n if ds else None

    # history of the YoY readings (for percentiles and the chart)
    hist = {"d": [], "yoy7_adj": [], "yoy28_adj": [], "yoy91": [], "vs2019_7": []}
    p7, p91 = [], []
    for d in days:
        if d < days[0] + dt.timedelta(days=364 + 91):
            continue
        y7, y28, y91 = yoy_adj(d, 7), yoy_adj(d, 28), yoy_plain(d, 91)
        if d >= pct_start and _clean(d, 371):
            p7.append(y7)
            p91.append(y91)
        if d >= last - dt.timedelta(days=chart_days):
            a7 = avg(d, 7)
            b7 = avg(comparator(d, d.year - 2019)[0], 7) if d.year > 2019 else None
            hist["d"].append(d.isoformat())
            hist["yoy7_adj"].append(_r(y7))
            hist["yoy28_adj"].append(_r(y28))
            hist["yoy91"].append(_r(y91))
            hist["vs2019_7"].append(_r(a7 / b7 - 1 if a7 and b7 else None))

    # month to date against last year: day-of-week aligned and holiday adjusted
    mtd = [d for d in days if d.year == last.year and d.month == last.month and d <= last]
    mtd_ly = [d - lag for d in mtd]
    mtd_adj = [comparator(d)[0] for d in mtd]
    mtd_out = None
    if mtd and all(d in v for d in mtd_ly) and all(d in v for d in mtd_adj):
        cur = sum(v[d] for d in mtd)
        mtd_out = dict(days=len(mtd), start=mtd[0].isoformat(), diff=round(cur - sum(v[d] for d in mtd_ly)),
                       yoy=_r(cur / sum(v[d] for d in mtd_ly) - 1),
                       diff_adj=round(cur - sum(v[d] for d in mtd_adj)), yoy_adj=_r(cur / sum(v[d] for d in mtd_adj) - 1))

    # seasonal rank: this week's 7-day average against the same aligned week of every clean earlier year
    a_now = avg(last, 7)
    same_week = {}
    for k in range(1, 15):
        d0 = comparator(last, k)[0]
        if d0 < days[0]:
            break
        if COVID[0] <= d0 <= COVID[1] + dt.timedelta(days=270):  # 2020 and 2021 travel was not a demand signal
            continue
        a = avg(d0, 7)
        if a:
            same_week[d0.year] = a
    rank = 1 + sum(a > a_now for a in same_week.values()) if a_now else None

    y7, y91 = yoy_adj(last, 7), yoy_plain(last, 91)
    y28 = yoy_adj(last, 28)
    p28 = []
    for d in days:
        if d >= pct_start and _clean(d, 371) and d >= days[0] + dt.timedelta(days=364 + 35):
            p28.append(yoy_adj(d, 28))
    then = yoy_adj(last - dt.timedelta(days=flip_days), 28)
    flip = None
    if y28 is not None and then is not None and (y28 > 0) != (then > 0):
        flip = "up" if y28 > 0 else "down"
    latest = dict(
        date=last.isoformat(), value=v[last],
        day_yoy=_r(v[last] / v[last - lag] - 1) if last - lag in v else None,
        day_comp=(last - lag).isoformat(),
        yoy7=_r(yoy_plain(last, 7)), yoy7_adj=_r(y7), yoy28_adj=_r(y28), yoy91=_r(y91),
        pct_yoy28_adj=pct_rank(p28, y28), flip28=flip, flip_days=flip_days,
        yoy91_adj=_r(yoy_adj(last, 91)),
        avg7=_r(a_now, 0), avg91=_r(avg(last, 91), 0),
        pct_yoy7_adj=pct_rank(p7, y7), pct_yoy91=pct_rank(p91, y91), pct_n=len([x for x in p7 if x is not None]),
        pct_start=pct_start.isoformat(),
        vs2019_7=hist["vs2019_7"][-1] if hist["vs2019_7"] else None,
        holiday=comparator(last)[1],
        seasonal_rank=rank, seasonal_years=sorted(same_week) + [last.year],
        mtd=mtd_out,
    )
    # seasonal overlay: 7-day average for each clean year over the same aligned 120-day window ending 30 days ahead
    overlay = {}
    for k in range(0, 8):
        end = (comparator(last, k)[0] if k else last) + dt.timedelta(days=30)
        if k and COVID[0] <= end <= COVID[1] + dt.timedelta(days=270):
            continue
        row = [avg(end - dt.timedelta(days=i), 7) for i in range(119, -1, -1)]
        if any(row):
            overlay[str((end - dt.timedelta(days=30)).year)] = [_r(x, 0) for x in row]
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
    d = list(s.index)
    x = [float(t) for t in s.values]
    n = len(x)

    def mean(i, k):
        if i + 1 < k:
            return None
        value = sum(x[i - k + 1:i + 1]) / k
        return value if math.isfinite(value) else None

    def prior(i, years=1):
        j = i - 52 * years
        if holidays is not None:
            match, name = _comparator(d[i], years, holidays)
            if name:
                j = ((match - d[0]).days + 3) // 7
        return j

    def yoy(i, k):
        a, b = mean(i, k), mean(prior(i), k)
        return a / b - 1 if a and b else None

    hist = {"d": [], "yoy4": [], "yoy13": []}
    p4, p13 = [], []
    for i in range(n):
        if i < 52 + 13:
            continue
        y4, y13 = yoy(i, 4), yoy(i, 13)
        if d[i] >= pct_start and _clean(d[i], 371):
            p4.append(y4)
            p13.append(y13)
        if d[i] >= d[-1] - dt.timedelta(days=5 * 365):
            hist["d"].append(d[i].isoformat())
            hist["yoy4"].append(_r(y4))
            hist["yoy13"].append(_r(y13))
    i = n - 1
    same = {}
    for k in range(1, 11):
        j = prior(i, k)
        if j < 3:
            break
        if COVID[0] <= d[j] <= COVID[1]:
            continue
        avg = mean(j, 4)
        if avg is not None:
            same[d[j].year] = avg
    a4 = mean(i, 4)
    wk_yoy = x[i] / x[i - 52] - 1 if i >= 52 and x[i - 52] else None
    latest = dict(date=d[i].isoformat(), value=x[i], wk_yoy=_r(yoy(i, 1) if holidays is not None else wk_yoy),
                  avg4=_r(a4, 1), yoy4=_r(yoy(i, 4)), yoy13=_r(yoy(i, 13)),
                  pct_yoy4=pct_rank(p4, yoy(i, 4)), pct_yoy13=pct_rank(p13, yoy(i, 13)), pct_start=pct_start.isoformat(),
                  pct_n=len([t for t in p4 if t is not None]),
                  seasonal_rank=1 + sum(a > a4 for a in same.values()) if a4 and (same or holidays is None) else None,
                  seasonal_years=sorted(same) + [d[i].year])
    return dict(latest=latest, hist=hist)


def level(s, yoy_lag_days=364, pct_start=None, base=None, chart_days=5 * 365, change_days=91, stride=1):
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
    sample = [v[d] for d in days if (pct_start is None or d >= pct_start) and not (COVID[0] <= d <= COVID[1])]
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
