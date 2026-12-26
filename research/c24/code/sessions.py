"""Tradable windows from planned calendars. No tomorrow's bar determines a signal."""
from __future__ import annotations

from functools import lru_cache

import exchange_calendars as xc
import numpy as np
import pandas as pd
import QuantLib as ql
from korean_lunar_calendar import KoreanLunarCalendar

from design import (CLASS, CONTRACTS, END, HORIZONS, ROOT, START, TIMED, US_RATES,
                    US_EQUITY)

VENUES = {
    "US": "XNYS", "EU": "XEUR", "DE": "XETR", "GB": "XLON", "JP": "XTKS",
    "AU": "XASX", "CN": "XSHG", "HK": "XHKG", "KR": "XKRX", "TW": "XTAI",
    "IN": "XBOM", "SG": "XSES", "ID": "XIDX", "BR": "BVMF", "CH": "XSWX",
    "NZ": "XNZE", "TH": "XBKK", "PH": "XPHS", "NO": "XOSL", "MY": "XKLS",
    "MX": "XMEX", "ZA": "XJSE", "CA": "XTSE", "SE": "XSTO",
}
START_CAL, END_CAL = "1999-01-01", "2027-02-01"
NY = "America/New_York"
DAY = pd.Timedelta(days=1)
# Do not anticipate unscheduled US exchange closures (terrorism, storm, mourning).
UNEXPECTED = pd.to_datetime(["2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14",
                             "2004-06-11", "2007-01-02", "2012-10-29", "2012-10-30",
                             "2018-12-05", "2025-01-09"])
LAST_YEAR = {"XSHG", "XBOM", "XSES"}


@lru_cache(None)
def calendar(code):
    return xc.get_calendar(code, start=START_CAL,
                           end="2026-12-31" if code in LAST_YEAR else END_CAL)


@lru_cache(None)
def sessions(code):
    if code == "FX":
        grid = pd.bdate_range(START_CAL, END_CAL)
        return grid[~grid.strftime("%m-%d").isin(["01-01", "12-25"])]
    if code in {"USGov", "JPB", "AUB", "DEB", "GBB", "ECB"}:
        cal = {"USGov": ql.UnitedStates(ql.UnitedStates.GovernmentBond),
               "JPB": ql.Japan(), "AUB": ql.Australia(), "GBB": ql.UnitedKingdom(),
               "DEB": ql.Germany(ql.Germany.Settlement), "ECB": ql.TARGET()}[code]
        days = pd.bdate_range(START_CAL, END_CAL)
        use = [cal.isBusinessDay(ql.Date(d.day, d.month, d.year)) for d in days]
        out = days[use]
    else:
        out = calendar(code).sessions
        if code in LAST_YEAR:
            # First weeks are only a holiday-flagged projection for the snapshot.
            out = out.union(pd.bdate_range("2027-01-01" if code == "XBOM"
                                           else "2027-01-04", END_CAL))
    if code in {"XNYS", "USGov"}:
        out = out.union(UNEXPECTED)
    return out[out.weekday < 5].sort_values()


def venue(m, country, zone):
    if CLASS.get(m) == "FX":
        return "ECB" if zone in {"Europe/Berlin", "Europe/Brussels", "Europe/Paris"} else "FX"
    if m in US_RATES:
        return "USGov"
    if CLASS.get(m) == "rates":
        return country + "B"
    if m in CONTRACTS:
        return "XLON" if m == "TTF" else "CMES"
    if m == "SX5E":
        return "XPAR"
    if m in {"HSCEI", "HSI"}:
        return "XHKG"
    return VENUES[country]


def local_to_utc(dates, cut, zone):
    idx = pd.DatetimeIndex(dates)
    if isinstance(cut, str):
        stamp = idx + pd.to_timedelta(cut + ":00")
    else:
        stamp = idx + pd.to_timedelta(np.asarray(cut, dtype=str).astype(object) + ":00")
    return stamp.tz_localize(zone, ambiguous="raise", nonexistent="shift_forward").tz_convert(
        "UTC").tz_localize(None)


def stamp_rows(days, cuts, zones):
    out = np.full(len(days), np.datetime64("NaT"), dtype="datetime64[ns]")
    zones, cuts, days = np.asarray(zones), np.asarray(cuts), pd.DatetimeIndex(days)
    for zone in np.unique(zones):
        choose = zones == zone
        out[choose] = local_to_utc(days[choose], cuts[choose], zone)
    return pd.DatetimeIndex(out)


def cut_times(days, m, country, zone, default):
    """Retain the economically earlier of the documented close and holiday cut."""
    days = pd.DatetimeIndex(days)
    a = local_to_utc(days, default, zone)
    code = venue(m, country, zone)
    if code in set(VENUES.values()) | {"XPAR"} and m not in CONTRACTS:
        c = calendar(code)
        raw = pd.DatetimeIndex(c.schedule.close.reindex(days)).tz_localize(None)
        buffer = {"FTSE": 5, "DAX": 5, "STI": 10, "VIX": 15, "HSI": 10,
                  "HSCEI": 10, "ASX200": 12, "JCI": 15}.get(m, 0)
        raw = raw + pd.Timedelta(minutes=buffer)
        a = a.where(raw.isna(), raw)
    elif m in US_RATES | (CONTRACTS - {"TTF"}):
        # Some US bond and futures closes precede the standard equity early close.
        early = days.isin(calendar("XNYS").early_closes)
        hour = "14:00" if m in US_RATES else "12:30"
        a = a.where(~early, np.minimum(a, local_to_utc(days, hour, NY)))
    return a


@lru_cache(None)
def lunar():
    k = KoreanLunarCalendar()
    dates = []
    for year in range(1999, 2028):
        assert k.setLunarDate(year, 1, 1, False)
        dates.append(k.SolarIsoFormat())
    return pd.DatetimeIndex(dates)


@lru_cache(None)
def third_fridays():
    return pd.date_range(START_CAL, END_CAL, freq="WOM-3FRI")


def preceding(cal, dates):
    return cal[cal.searchsorted(dates, side="right") - 1]


@lru_cache(None)
def global_flows():
    ny = sessions("XNYS")
    expiry = preceding(ny, third_fridays())
    exp_time = local_to_utc(expiry, "09:30", NY)
    # Mark the *reopening* separately from holiday dates for local cash markets.
    return {"option_month": exp_time, "option_quarter": exp_time[expiry.month % 3 == 0]}


@lru_cache(None)
def known_flows(m, country, zone, cut):
    """Known-by-rule exposures. Dates at market close are local session labels."""
    grid = sessions(venue(m, country, zone))
    ends = grid[:-1][grid[:-1].month != grid[1:].month]
    dates = {"month_end": ends, "quarter_end": ends[ends.month % 3 == 0],
             "year_end": ends[ends.month == 12]}
    for tag, utc in global_flows().items():
        at = cut_times(grid, m, country, zone, cut).searchsorted(utc, "right")
        dates[tag] = grid[at[at < len(grid)]]
    # Post-holiday refers to the domestic market even if offshore FX traded.
    local = sessions(VENUES[country]) if CLASS[m] == "FX" else grid
    reopen = local[1:][(local[1:] - local[:-1]).days >= 4]
    dates["post_holiday"] = reopen
    for tag, month, day, length in [("golden_jp", 4, 29, 7), ("golden_cn", 10, 1, 7),
                                    ("lunar_new_year", 1, 1, 7)]:
        anchors = (lunar() if tag == "lunar_new_year" else
                   pd.DatetimeIndex([pd.Timestamp(y, month, day) for y in range(1999, 2028)]))
        # Include the first reopening even if the venue was closed for the week.
        tag_mask = np.zeros(len(grid), bool)
        for start in anchors:
            i, j = grid.searchsorted([start, start + DAY * length])
            tag_mask[i:j + 1] = True
        dates[tag] = grid[tag_mask]
    # A second, domestic derivatives calendar. Separate from Cboe spillovers.
    # Rules and effective-date references are in the study protocol.
    if m in {"DAX", "SX5E", "FTSE", "KOSPI", "N225", "TOPIX", "TAIEX",
             "HSI", "HSCEI", "NIFTY"}:
        if m in {"DAX", "SX5E", "FTSE"}:
            expiry = preceding(grid, third_fridays())
        elif m in {"N225", "TOPIX", "KOSPI"}:
            nth = "WOM-2THU" if m == "KOSPI" else "WOM-2FRI"
            expiry = preceding(grid, pd.date_range(START_CAL, END_CAL, freq=nth))
        elif m in {"HSI", "HSCEI"}:
            expiry = grid[grid.get_indexer(ends) - 1]
        elif m == "TAIEX":
            planned = pd.date_range("2002-01-01", END_CAL, freq="WOM-3WED")
            expiry = grid[grid.searchsorted(planned)]
        else:
            months = pd.date_range("2001-07-31", END_CAL, freq="ME")
            planned = pd.DatetimeIndex([day - DAY * ((day.weekday() - (
                3 if day < pd.Timestamp("2025-09-01") else 1)) % 7) for day in months])
            expiry = preceding(grid, planned)
        dates["local_expiry"] = expiry
        dates["local_quarterly"] = expiry[expiry.month % 3 == 0]
    if m in CONTRACTS:
        from markets_rolls import planned_rolls
        dates["futures_roll"] = pd.DatetimeIndex(planned_rolls(m))
    elif CLASS[m] == "FX":
        # Standard Monday before IMM Wednesday in Mar, Jun, Sep, Dec.
        imm = pd.date_range(START_CAL, END_CAL, freq="WOM-3WED")
        dates["futures_roll"] = preceding(grid, imm[imm.month % 3 == 0] - 2 * DAY)
    elif m in US_EQUITY - {"VIX"}:
        fri = third_fridays()
        dates["futures_roll"] = preceding(grid, fri[fri.month % 3 == 0] - 8 * DAY)
    elif m in US_RATES:
        # The final business week before the quarterly delivery month.
        dates["futures_roll"] = grid[grid.get_indexer(ends[ends.month % 3 == 2]) - 4]
    if "futures_roll" in dates:
        pos = grid.searchsorted(dates["futures_roll"])
        dates["pre_roll"] = grid[pos[(pos > 0) & (pos < len(grid))] - 1]
    return dates


@lru_cache(None)
def publications(archive=False):
    name = "schedule_archive.csv" if archive else "schedule.csv"
    x = pd.read_csv(ROOT / name, keep_default_na=False, dtype=str)
    x["day"] = pd.to_datetime(x.date)
    x["utc"] = stamp_rows(x.day, x.time.str[:5], x.zone)
    if archive:
        x["available"] = x["retires"] = pd.NaT
    else:
        if not x.quality.isin(["rule", "verified"]).all():
            raise ValueError("Unverified dates in advance calendar")
        x["available"] = stamp_rows(pd.to_datetime(x.known) + DAY, ["00:00"] * len(x), x.zone)
        if x.available.isna().any():
            raise ValueError("Undated announcement")
        x["retires"] = stamp_rows(pd.to_datetime(x.retired), ["00:00"] * len(x), x.zone)
    return x


@lru_cache(None)
def coverage():
    return pd.read_csv(ROOT / "schedule_coverage.csv", keep_default_na=False)


def groups(m, country, base):
    """C14 conventions, with the domestic rather than both FX legs."""
    country = "EU" if country == "EA" else country
    cpi, cb = {"US": "us_cpi"}.get(country, "local_cpi"), {
        "US": "fed", "JP": "boj", "EU": "ecb", "DE": "ecb",
        "GB": "boe", "AU": "rba", "CN": "lpr",
    }.get(country, "local_cb")
    own = CLASS[m] != "commodity"
    codes = set(base.event)
    tags = {f: base[base.event == f] for f in
            ("payrolls", "us_cpi", "fed", "ecb", "boj", "boe", "rba", "lpr",
             "opec", "eia_gas", "msci", "auction10", "auction30") if f in codes}
    if own:
        for name, rule in [("local_cpi", cpi), ("local_cb", cb)]:
            target = base[base.event == rule]
            if rule.startswith("local"):
                target = target[target.country == country]
            if len(target):
                tags[name] = target
    return tags


def flag_plans(origin, clock, grid, gclock, events, h, tag, archive=False, dates=None):
    """Estimate whether a dated announcement is present within h planned sessions.

    Bind availability to EACH entry. A cancellation released on day D cannot remove
    an event in a D-1 replay. Retired is already the first excluded date.
    """
    out = np.zeros(len(origin), dtype=bool)
    first = grid.searchsorted(origin, "right")
    # Rebalance dates are actual venue-close dates. Skip closed venues.
    if tag == "msci":
        which = grid.get_indexer(events.day)
    else:
        which = gclock.searchsorted(events.utc, "right")
        eq = (which > 0) & (events.utc.to_numpy() == gclock[np.maximum(which - 1, 0)].values)
        which[eq] = -1  # uncertain order at an exactly coincident close
    av, retired = events.available.to_numpy(), events.retires.to_numpy()
    valid = (which >= 3) & (which < len(grid))
    if not archive:
        valid &= av <= gclock[np.clip(which - 3, 0, len(grid) - 1)].values
    # Search origin rows, not future realised sessions or price coverage.
    for k in np.flatnonzero(valid):
        j = which[k]
        lo, hi = first.searchsorted([j - h + 1, j + 1])
        if lo == hi:
            continue
        before = np.ones(hi - lo, bool) if tag == "msci" else clock[lo:hi] < events.utc.iat[k]
        if archive:
            out[lo:hi] |= before
        else:
            ok = (clock[lo:hi] >= av[k]) & before
            if pd.notna(retired[k]):
                ok &= clock[lo:hi] < retired[k]
            out[lo:hi] |= ok
            if dates is not None:
                dates[lo:hi][ok] = np.fmin(dates[lo:hi][ok], events.day.iat[k].to_datetime64())
    return out


def schedule_matrix(m, country, days, clocks, zone, cut, archive=False, verified=False):
    origin = pd.DatetimeIndex(days)
    grid = sessions(venue(m, country, zone))
    gclock = cut_times(grid, m, country, zone, cut)
    first = grid.searchsorted(origin, "right")
    if (first + 4 >= len(grid)).any():
        raise ValueError("Future calendar too short")
    base = publications(archive)
    if verified:
        base = base.loc[base.quality.eq("verified")]
    tags = groups(m, country, base)
    flows = {} if archive or verified else known_flows(m, country, zone, cut)
    data = {}
    for h in HORIZONS:
        last = grid[first + h - 1]
        for tag, selected in tags.items():
            trace = None
            if not (archive or verified):
                trace = np.full(len(days), np.datetime64("NaT"), dtype="datetime64[ns]")
                data[f"announcement_{tag}_{h}"] = trace
            on = flag_plans(origin, clocks, grid, gclock, selected, h, tag, archive, trace)
            # Unknown history is distinct from an observed absence. Use study
            # intervals and the dated positives themselves, including retired rows.
            mask = np.zeros(len(days), bool)
            c = coverage()
            for key, ctry in selected[["event", "country"]].drop_duplicates().values:
                bounds = c[(c.event == key) & (c.country == ctry)]
                bounds = bounds[bounds.scope.eq("archive") == archive]
                for a, b in bounds[["first", "last"]].values:
                    mask |= (grid[first] >= pd.Timestamp(a)) & (last <= pd.Timestamp(b))
            data[tag] = np.where(on | mask, on.astype(float), np.nan)
        for tag, dates in flows.items():
            signal = grid.isin(dates)
            data[tag] = np.logical_or.reduce([signal[first + k] for k in range(h)]).astype(float)
        for tag, items in [("us_event", ("payrolls", "us_cpi", "fed")),
                           ("own_event", ("local_cb", "local_cpi"))]:
            if tag == "own_event" and (country == "US" or CLASS[m] == "commodity"):
                continue
            values = np.stack([data.get(f, np.full(len(days), np.nan)) for f in items])
            # A single known event establishes presence. Absence needs coverage.
            data[tag] = np.where(np.any(values == 1, axis=0), 1., np.max(values, axis=0))
            if not (archive or verified):
                calendar_days = [data[f"announcement_{f}_{h}"] for f in items
                                 if f"announcement_{f}_{h}" in data]
                if calendar_days:
                    data[f"announcement_{tag}_{h}"] = np.fmin.reduce(calendar_days)
        for f in TIMED:
            if f in data:
                data[f"{f}_{h}"] = data.pop(f)
        if not archive:
            data[f"planned_{h}"] = last
    if not archive:
        data["holiday_flag"] = np.logical_or.reduce([
            ((grid[first + j].month == 12) & (grid[first + j].day >= 24)) |
            ((grid[first + j].month == 1) & (grid[first + j].day <= 2)) for j in range(5)
        ]) | np.isin(origin.strftime("%m-%d"), ["12-23", "12-24"]) | (
            np.asarray((grid[first + 4] - origin).days) > 7)
    return pd.DataFrame(data, index=origin)
