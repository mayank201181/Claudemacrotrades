"""Information calendars and strictly backward-looking state variables."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .curves import scale
from .inputs import END

DAYS = pd.bdate_range("2000-01-03", END, name="date")
T = pd.Timestamp
WEEK_FLOORS = dict(crude=100., cushing=50., distillate=100., gasoline=100.,
                   gas=1., eu=.05, singapore=100., ara=1., runs=25.)
FLOWS = dict(freight=7, vlcc=7, aframax=7, lng_freight=14,
             crude_exports=14, gas_exports=55, feedgas=14, vessels=14)
WEATHER = ("forecast", "eu_forecast", "hdd", "eu_noaa", "eu_hdd")


def lookup(known, values, index, *, prior=False, age=None):
    """As of an information date. Never forward-fill beyond the age limit."""
    a = pd.DataFrame({"known": pd.to_datetime(np.asarray(known)), "data": np.asarray(values)})
    a = a.dropna(subset=["known"]).sort_values("known", kind="stable").drop_duplicates("known", keep="last")
    result = pd.merge_asof(pd.DataFrame({"x": pd.DatetimeIndex(index)}), a, left_on="x",
                           right_on="known", allow_exact_matches=not prior,
                           tolerance=None if age is None else pd.Timedelta(days=age))
    return pd.Series(result.data.to_numpy(), index=index)


def rank(v, history):
    good = history[np.isfinite(history)]
    if not np.isfinite(v) or not len(good):
        return np.nan
    return ((good < v).sum() + .5*(good == v).sum())/len(good)


def seasonal(level, known, *, weekly=False, changes=None, revised=None, revised_on=None):
    """Same time of year in the previous five years, always available earlier.

    Each year contributes one band around the calendar anniversary. Explicitly
    avoid using any other issue in the same publication batch.
    """
    ix = pd.DatetimeIndex(level.index)
    if not ix.is_unique or not ix.is_monotonic_increasing:
        raise ValueError("Seasonal calendar is not unique and sorted")
    radius = pd.Timedelta(days=14 if weekly else 15)
    left = np.array([ix.searchsorted(ix - pd.DateOffset(years=k) - radius) for k in range(1, 6)]).T
    right = np.array([ix.searchsorted(ix - pd.DateOffset(years=k) + radius, side="right")
                      for k in range(1, 6)]).T
    stamps = np.asarray(known, dtype="datetime64[ns]")
    v = level.to_numpy(float)
    chg = None if changes is None else changes.to_numpy(float)
    adj = None if revised is None else revised.to_numpy(float)
    rebase = None if revised_on is None else np.asarray(revised_on, dtype="datetime64[ns]")
    output = np.full((len(v), 6), np.nan)
    for i in np.flatnonzero(np.isfinite(v)):
        positions = [np.arange(l, r) for l, r in zip(left[i], right[i])]
        j = np.concatenate(positions)
        valid = np.isfinite(v[j]) & (stamps[j] < stamps[i])
        years = np.repeat(np.arange(5), right[i]-left[i])[valid]
        j = j[valid]
        output[i, 3:5] = len(j), len(np.unique(years))
        if len(j) < (15 if weekly else 40) or output[i, 4] < (5 if weekly else 3):
            continue
        base = v[j]
        if adj is not None:
            base = np.where((rebase[j] <= stamps[i]) & np.isfinite(adj[j]), adj[j], base)
        output[i, 0] = rank(v[i], base)
        output[i, 1] = v[i]-np.median(base)
        output[i, 5] = np.median(base)
        if chg is not None and np.isfinite(chg[j]).sum() >= 15:
            if len(np.unique(years[np.isfinite(chg[j])])) == 5:
                output[i, 2] = np.nanmedian(chg[j])
    return pd.DataFrame(output, index=ix,
                        columns=["rank5", "gap", "season", "peers", "years", "prior_median"])


def stocks(key, f):
    d = f.sort_index().copy()
    d["known"] = pd.to_datetime(d.known)
    if (d.known < d.index).any() or not d.known.is_monotonic_increasing:
        raise ValueError("Invalid inventory release calendar: "+key)
    consecutive = d.index.to_series().diff().dt.days.between(6, 8)
    delta = d.value.diff().where(consecutive)
    if "actual_change" in d:
        delta = d.actual_change.combine_first(delta)
    d["delta"] = delta
    season = seasonal(d.value, d.known, weekly=True, changes=delta, revised=d.get("basis_now"),
                      revised_on=d.get("basis_known"))
    d = d.join(season)
    d["pre_rank"] = d.rank5.shift().where(consecutive)
    d["co"] = d.known.duplicated(keep=False) | d.get("co_release", False)
    d["error"] = d.delta-d.season
    # A positive reading means a tighter balance, on either benchmark.
    d["z"] = -d.error/scale(d.error, WEEK_FLOORS[key])
    d["poll_error"] = d.delta - d.get("forecast", np.nan)
    d["poll_z"] = -d.poll_error/scale(d.poll_error, WEEK_FLOORS[key])
    d.loc[d.co, ["z", "poll_z"]] = np.nan
    return d


def positions(a):
    """Release-date percentiles of managed money net as a share of OI."""
    result = {}
    for market, group in a.groupby("market"):
        x = group.sort_values("published").copy()
        x["known"] = x.published.dt.normalize()
        x["net"] = (x.long-x.short)/x.oi
        s = x.set_index("published").net
        # Previous 156 calendar weeks. No migration headers or Tuesday backfill.
        pos = s.index.searchsorted(s.index-pd.Timedelta(weeks=156))
        data = s.to_numpy()
        x["pct"] = [rank(data[i], data[j:i]) if i-j >= 104 else np.nan for i, j in enumerate(pos)]
        result[market] = x
    return result


def flow(key, f):
    a = f.sort_index().copy()
    a["known"] = pd.to_datetime(a.known)
    if key in ("crude_exports", "feedgas", "vessels"):
        a["metric"] = a.value.rolling(4).mean().where(a.index.to_series().diff(3).dt.days.le(24))
        window, minimum = 52, 35
    elif key == "gas_exports":
        a["metric"] = a.value
        window, minimum = 12, 10
    elif key == "lng_freight":
        a["metric"] = a.value
        window, minimum = 52, 35
    else:
        a["metric"] = a.value
        window, minimum = 252, 168
    x = a.metric.to_numpy()
    a["pct"] = [rank(x[i], x[max(i-window, 0):i]) if
                np.isfinite(x[max(i-window, 0):i]).sum() >= minimum else np.nan
                for i in range(len(x))]
    return a


def weather(key, f):
    a = f.sort_index().copy()
    a["known"] = pd.to_datetime(a.known)
    # Observed HDD is the latest trailing week less the previous week.
    if "forecast" in key:
        a["swing"] = a.value
    else:
        a["swing"] = a.value - a.value.reindex(a.index-pd.Timedelta(days=7)).to_numpy()
    a["z"] = a.swing/scale(a.swing, 1.)
    return a


def to_sessions(known, sessions, max_wait=4):
    """First close on or after a usable day, never beyond a long outage."""
    ix = pd.DatetimeIndex(known)
    n = sessions.searchsorted(ix)
    if not len(sessions):
        return pd.DatetimeIndex([pd.NaT]*len(ix))
    dates = sessions[np.minimum(n, len(sessions)-1)]
    return dates.where((n < len(sessions)) & ((dates-ix).days <= max_wait))


def collapse(frame, sessions, *, strict=False, max_wait=4):
    f = frame.copy()
    f["anchor"] = to_sessions(f.known, sessions, max_wait=max_wait)
    f = f.dropna(subset=["anchor"])
    if strict:
        f = f.loc[~f.anchor.duplicated(keep=False)]
    return f.sort_values("known", kind="stable").drop_duplicates("anchor", keep="last").set_index("anchor")


def news(shocks, calendar):
    """Bound the timestamp from above, preserving reconstruction flags."""
    records = []
    for r in shocks.itertuples():
        stamp = T(f"{r.date} {r.time_utc}", tz="UTC").tz_convert("America/New_York")
        # An upper bound of noon NY also protects shortened sessions.
        day = stamp.tz_localize(None).normalize()+pd.Timedelta(days=int(stamp.hour >= 12))
        label = r.description.lower()
        if r.kind == 2:
            typ = "relief"
        elif any(w in label for w in ("ofac", "sanction", "eu announces", "iran stops oil")):
            typ = "sanctions"
        elif any(w in label for w in ("attack", "pirate", "militant", "destroy", "sabotage", "gunmen",
                                      "drone", "bomb", "missile", "strike", "explosive", "seizure",
                                      "fire on", "seizes", "seized", "tanker is hit")):
            typ = "attack"
        else:
            typ = "closure"
        records.append(dict(source="C33", event=r.date, time_utc=r.time_utc,
                            known=day, tag=typ, sign=1 if r.kind == 1 else -1, precision=r.precision,
                            original=r.source, source_date=r.source_date, label=r.description))
    opec = calendar[calendar.kind.isin(["opec_news", "opec_target"])]
    for r in opec.itertuples():
        dated = r.kind == "opec_target"
        day = T(r.known_date if dated else r.date)
        if dated and (r.knowledge == "post" or not r.sign):
            continue
        records.append(dict(source="C29", event=str(day.date()), time_utc="", known=day+pd.Timedelta(days=1),
                            tag="target" if dated else "meeting", sign=r.sign, precision="date",
                            original=r.source, source_date=r.known_date, label=r.label))
    d = pd.DataFrame(records).sort_values("known")
    # One vote per target announcement. Multiple scheduled months do not
    # create extra decisions. A mixed direction is not a signed event.
    mixed = d.groupby(["known", "tag"]).sign.transform("nunique").gt(1)
    d["eligible"] = ~mixed & d.precision.ne("retrospective")
    d["eligible"] &= ~d.duplicated(["known", "tag", "sign"])
    return d


def space(mask, distance):
    """Admit the first hit and ignore repeats for the next distance-1 rows."""
    selected = np.zeros(len(mask), bool)
    allowed = 0
    for i in np.flatnonzero(mask):
        if i >= allowed:
            selected[i] = True
            allowed = i+distance
    return selected


def regime(be, spx):
    b = be.f.close.rolling(63).mean()
    x = lookup(be.f.known, b, DAYS, prior=True, age=7)
    eq = lookup(spx.f.known, spx.f.move.rolling(20).sum(), DAYS, prior=True, age=7)
    return pd.DataFrame({"above": x.ge(200), "below": x.lt(200), "risk_on": eq.ge(0),
                         "risk_off": eq.lt(0)}, index=DAYS)
