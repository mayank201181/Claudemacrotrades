"""Prospective release comparisons. Store only derived YoY and observation clocks."""
import calendar
import datetime as dt
import math
import statistics
from zoneinfo import ZoneInfo

from . import core
from .sources import fred

# High-frequency daily inputs versus independently published monthly observations,
# plus the weekly checks from the timing audit. Never use WEI as an independent control.
PAIRS = [
    ("TSA checkpoints / BTS domestic enplanements", "tsa_month", "ENPLANED", "month"),
    ("Indeed US postings / BLS job openings", "indeed_month", "JTSJOL", "month"),
    ("Treasury withholding / BLS aggregate weekly payrolls", "dts_withheld", "CES0500000017", "month"),
    ("TSA / EIA jet fuel", "tsa_week", "jet", "week"),
    ("TSA / EIA gasoline", "tsa_week", "gasoline", "week"),
    ("Indeed US / initial claims", "indeed_week", "claims", "week"),
]
NY = ZoneInfo("America/New_York")
D = dt.timedelta(days=1)


def period(d, k):
    month = d.month - 1 + k
    y, m = d.year + month//12, month%12 + 1
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def monthly(s, kind, cutoff):
    """A complete month of daily input or a single identified monthly print."""
    if s.index.has_duplicates:
        raise ValueError("Ambiguous release period")
    values = {d: float(x) for d, x in s.items() if d < cutoff and math.isfinite(x) and x >= 0}
    levels = {}
    if kind in fred.MONTHLY:
        if any(d.day != 1 for d in values):
            raise ValueError("Not a monthly FRED series")
        levels = {period(d, 0): x for d, x in values.items() if period(d, 0) < cutoff}
    else:
        for d in values:
            if d != period(d, 0):
                continue
            days = [d-i*D for i in range(d.day)]
            if all(day in values for day in days):
                total = sum(values[day] for day in days)
                levels[d] = total if kind == "tsa" else total/d.day
    return {str(d): x/levels[period(d, -12)] - 1 for d, x in levels.items() if levels.get(period(d, -12))}


def collect(inputs, panels, cutoff):
    samples = {}
    for key, age in (("ENPLANED", 125), ("JTSJOL", 65), ("CES0500000017", 45)):
        try:
            x = monthly(fred.fetch(key), key, cutoff)
            if x:
                # Desk review ages, not official schedules. A new release can arrive earlier.
                samples[key] = (x, max(x), age)
        except Exception:
            continue
    for p in panels:
        k = p["id"]
        if p.get("error") or k not in ("tsa", "indeed_us", "jet", "gasoline", "claims", "dts_withheld"):
            continue
        if p["as_of"] >= str(cutoff) or p.get("ambiguous_weeks"):
            continue
        if k in inputs:
            s = inputs[k]
            try:
                samples[k.split("_")[0]+"_month"] = (monthly(s, k, cutoff), p["as_of"], p["max_lag"])
            except ValueError:
                continue
        if k == "tsa":
            # The 800-day UI chart cannot supply the 156-week release ledger.
            # Reuse the exact same day-by-day comparison on the full source.
            if k not in inputs:
                continue
            v = inputs[k].to_dict()
            points = {str(d): core._alignment(v, d, 28, None)["mapped"]
                      for d in v if d.weekday() == 4 and d < cutoff}
        elif k == "indeed_us":
            if k not in inputs:
                continue
            v = inputs[k].to_dict()
            points = {str(d): x/v[d-364*D]-1 for d, x in v.items() if d.weekday() == 4 and v.get(d-364*D)}
        else:
            h = p["hist"]
            points = dict(zip(h["d"], h["yoy4"]))
        # Claims weeks end Saturday. Pair with the preceding Friday and retain the true end date.
        weekday = 5 if k == "claims" else 4
        points = {d: x for d, x in points.items() if x is not None and dt.date.fromisoformat(d).weekday() == weekday
                  and dt.date.fromisoformat(d) < cutoff}
        if k == "dts_withheld":
            # Keep the true Friday date. Use the last complete four-week reading per month.
            points = {d: x for d, x in points.items() if (dt.date.fromisoformat(d)+7*D).day <= 7}
        samples[{"tsa":"tsa_week", "indeed_us":"indeed_week"}.get(k, k)] = (points, p["as_of"], p["max_lag"])
    return samples


def expected_period(end, monthly_input, key):
    """Latest complete activity period implied by the feed's own observation date."""
    d = dt.date.fromisoformat(end)
    if not monthly_input:
        return d - ((d.weekday() - (5 if key == "claims" else 4)) % 7)*D
    if key == "dts_withheld":
        # A final Friday can precede month-end by up to six days.
        month_end = period(d + 7*D, -1)
        return month_end - ((month_end.weekday()-4) % 7)*D
    return period(d+D, -1)


def record(old, sample, stamp, monthly_input, key=None):
    """No retrospective first releases. The latest period on startup is a baseline only."""
    stamp = stamp.isoformat()
    if old.get("checked", old.get("verified", "")) >= stamp:
        return old
    values, end, lag = sample or ({}, None, None)
    values = {d: x for d,x in values.items() if math.isfinite(x)}
    old_points = old.get("points", {})
    if not values:
        return dict(old, unavailable=True)
    baseline = old.get("baseline", max(values))
    points = dict(old_points)
    for d, x in values.items():
        if d < baseline:
            continue
        row = points.get(d, dict(previous=old.get("verified"), versions=[]))
        versions = row["versions"]
        value = round(float(x), 8)
        if "outside_since" in row:
            versions = versions+[[row["outside_since"], None]]
            row = dict(previous=row["previous"])
        if not versions or versions[-1][1] != value:
            points[d] = dict(row, versions=versions+[[stamp, value]])
    keep = sorted(points)[-(60 if monthly_input else 156):]
    # A missing observation inside a successful read is a dated withdrawal.
    # Reinstatement must leave a new timestamp even at the same numeric value.
    first = min(values)
    for d in keep:
        versions = points[d]["versions"]
        if d < first and versions[-1][1] is not None:
            # A rolling publisher table can age out an already matched pair.
            # Retain the last known value. Do not use it for a later release.
            if "outside_since" not in points[d]:
                points[d] = dict(points[d], outside_since=stamp)
        elif d not in values and versions[-1][1] is not None:
            points[d] = dict(points[d], versions=versions+[[stamp, None]])
    expected = str(expected_period(end, monthly_input, key))
    complete = max(values)
    gap = max(expected, max(keep)) > complete
    missing = {d for d in keep if points[d]["versions"][-1][1] is None}
    out = dict(baseline=baseline, checked=stamp, as_of=end, max_lag=lag, complete_through=complete,
               expected_period=expected, points={d:points[d] for d in keep},
               missing=sorted((missing | {expected}) - values.keys()))
    if gap:
        return dict(out, verified=old.get("verified"), unavailable=True)
    return dict(out, verified=stamp)


def correlation(x, y):
    if len(x) < 12:
        return None
    try:
        return round(statistics.correlation(x, y), 3)
    except statistics.StatisticsError:
        return None


def match(pair, archive):
    title, source, target, freq = pair
    a, b = archive[source], archive[target]
    result = dict(title=title, source=source, target=target, frequency=freq)
    if a.get("unavailable") or b.get("unavailable"):
        return dict(result, unavailable=True, matched=None, earlier=None)
    earlier, tied, reversed_order, sensitivity = [], 0, 0, []
    def usable(src):
        return {dt.date.fromisoformat(d): v for d, v in src["points"].items()
                if d > src["baseline"] and d not in src["missing"]}
    def available(row, other):
        versions = row["versions"]
        prior = other["previous"]
        if (not prior or versions[0][0] > prior
                or row.get("outside_since", "Z") <= other["versions"][0][0]):
            return None
        when, value = next(v for v in reversed(versions) if v[0] <= prior)
        # The first observation of the other series bounds the interval.
        # A withdrawal anywhere inside it makes the order uncertain.
        if value is None or any(x is None and prior < t <= other["versions"][0][0] for t, x in versions):
            return None
        return when, value
    x, y = usable(a), usable(b)
    pairs = []
    for d, r in sorted(x.items()):
        t = period(d, 0) if source == "dts_withheld" else d + D if target == "claims" else d
        if t not in y:
            continue
        pairs.append(d)
        u = y[t]
        xs, ys = r["versions"], u["versions"]
        # Freeze X at the last *successful* check before Y was first observed.
        # A refresh gap, or identical capture time, cannot demonstrate precedence.
        if before_target := available(r, u):
            stamp, at_release = before_target
            earlier.append(dict(period=str(d), target_period=str(t), source_seen=stamp, x=at_release,
                                target_seen=ys[0][0], y=ys[0][1], revised_x=xs[-1][1], revised_y=ys[-1][1],
                                x_updated=xs[-1][0], y_updated=ys[-1][0]))
        elif available(u, r):
            reversed_order += 1
        else:
            tied += 1
        before, after = ((period(t, -1), period(t, 1)) if freq == "month" else (t-28*D, t+28*D))
        if before in y and after in y:
            sensitivity.append((str(d), xs[0][1], y[before]["versions"][0][1], y[after]["versions"][0][1]))
    def corr(i, j):
        return correlation([z[i] for z in earlier], [z[j] for z in earlier])
    shifted, signals, prior, later = zip(*sensitivity) if sensitivity else ([], [], [], [])
    return dict(result, matched=len(pairs), first=str(pairs[0]) if pairs else None,
                last=str(pairs[-1]) if pairs else None, earlier=len(earlier), tied=tied, reversed=reversed_order,
                latest=earlier[-1] if earlier else None, as_observed=corr("x", "y"), revised=corr("revised_x", "revised_y"),
                start=earlier[0]["period"] if earlier else None,
                shifted=len(signals), shifted_start=shifted[0] if shifted else None, shifted_end=shifted[-1] if shifted else None,
                prior=correlation(signals, prior), later=correlation(signals, later))


def update(old, samples, stamp):
    archive = {k:record(old.get("archive", {}).get(k, {}), samples.get(k), stamp, freq == "month", k)
               for _, source, target, freq in PAIRS for k in (source, target)}
    return dict(archive=archive, rows=[match(p, archive) for p in PAIRS])
