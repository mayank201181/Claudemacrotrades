"""Rebuild release admission and dated controls without consulting returns."""
from __future__ import annotations

import json
import re
from zipfile import ZipFile

import exchange_calendars as xc
import numpy as np
import pandas as pd

from config import (ASOF, AUDIT, CUTS, DAYS, END, FF, MARKET, NY, SCHEDULE, SOURCES, TV,
                    csv, read)

EXCEPTIONS = {"2008-02-05", "2014-03-05", "2014-06-02", "2015-08-03", "2012-10-29"}


def raw_calendar():
    ff = pd.read_csv(SOURCES / "ff.csv", names=["utc", "cc", "impact", "event", "actual", "consensus", "previous"])
    ff["row"] = ff.index + 1
    ff = ff[ff.cc == "USD"].copy()
    ff["utc"] = pd.to_datetime(ff.utc, utc=True)
    ff["date"] = ff.utc.dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    tv = read("inputs", "us_surveys/us_calendar_tradingview_20261226.csv")
    tv["utc"] = pd.to_datetime(tv.date, utc=True)
    tv["date"] = tv.utc.dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    return ff, tv


def next_calendar(tv):
    dates = read("c21", "tables/ism_dates.csv")
    verified = set(dates.loc[dates.official_mirror_match, "tv_id"])
    future = []
    for k, mmdd in SCHEDULE.items():
        item = tv[(tv.title == TV[k]) & (tv.date == "2027-" + mmdd)]
        assert len(item) == 1 and item.actual.isna().all()
        r = item.iloc[0]
        if k.startswith("ISM"):
            assert r.id in verified
        future.append({"release": k, "scheduled_utc": r.utc.isoformat(), "scheduled_sgt": r.utc.tz_convert("Asia/Singapore").isoformat(),
                       "calendar_id": str(r.id), "archived_forecast": None if pd.isna(r.forecast) else float(r.forecast)})
    return future


def surprise(x):
    """Subtract the archived survey in its own unit. Preserve exact cut ties."""
    return (x.actual - x.consensus).round(8)


def two_month_revisions(jobs):
    # The Philadelphia vintage triangle reports monthly changes. Compare
    # both previously announced changes against the immediately prior edition.
    v = read("c21", "tables/payroll_vintages.csv").set_index("period", verify_integrity=True)
    period = pd.PeriodIndex(jobs.period, freq="M")
    one, two = v.reindex((period - 1).astype(str)), v.reindex((period - 2).astype(str))
    adj = ((one.philly_month.to_numpy() == period.astype(str).to_numpy()) &
           (two.philly_month.to_numpy() == (period - 1).astype(str).to_numpy()))
    prior = (one.philly_second - one.philly_first).to_numpy()
    before = (two.philly_third - two.philly_second).to_numpy()
    # Require the first revision to be corroborated at this print. No
    # interpolation across gaps or substitution of a vintage released later.
    ok = adj & np.isclose(prior, jobs.revision.to_numpy())
    return np.where(ok, prior + before, np.nan)


def precommitted_polls(frame):
    raw = read("c03", "events.csv", low_memory=False)
    ids = {"US_NFP": "NFP", "US_CORE_CPI": "CPI", "US_CORE_PCE": "PCE",
           "US_RETAIL": "RETAIL", "US_ISM": "ISM_M"}
    raw = raw[raw.event.isin(ids) & (raw.timing == "pre_release")].copy()
    raw["series"] = raw.event.map(ids)
    raw["utc"] = pd.to_datetime(raw.release_utc, utc=True)
    capture = pd.to_datetime(raw.capture_utc, utc=True)
    committed = pd.to_datetime(raw.commit_utc, utc=True)
    raw = raw[(capture < raw.utc) & (committed < raw.utc)]
    cols = ["series", "utc", "consensus", "capture_utc", "quote_source"]
    return frame.merge(raw[cols].rename(columns={"consensus": "pre_poll"}), how="left",
                       on=["series", "utc"], validate="one_to_one")


def events(ff, tv):
    """One row per release and side. No price conditioning or price-derived news."""
    labor = read("c21", "data/events.csv")
    jobs = labor[labor.release.isin(["NFP", "U3", "AHE"])].rename(columns={"release": "series", "time_utc": "utc"})
    jobs = jobs[jobs.actual.notna()].copy()
    nfp = jobs[jobs.series == "NFP"].copy()
    nfp["revision2"] = two_month_revisions(nfp)
    u3 = jobs[jobs.series == "U3"].set_index("utc")
    nfp["u3_gap"] = nfp.utc.map(surprise(u3))
    core = read("c22", "tables/calendar_selected.csv").rename(columns={"time_utc": "utc"})
    core["series"] = core.release.map({"core_m": "CPI", "pce_m": "PCE"})
    ism = read("c19", "tables/target_history.csv").rename(columns={"release_utc": "utc"})
    ism["series"] = "ISM_" + ism.target
    retail = ff[ff.event == FF["RETAIL"]].copy()
    for c in ("actual", "consensus"):
        retail[c] = pd.to_numeric(retail[c].str.rstrip("%"))
    retail["source"] = "FF"
    fill = tv[(tv.title == TV["RETAIL"]) & (tv.utc > retail.utc.max()) & (tv.utc <= ASOF)]
    retail = pd.concat([retail, fill.rename(columns={"forecast": "consensus"}).assign(source="TV")])
    retail["series"] = "RETAIL"
    cols = ["series", "utc", "actual", "consensus", "source", "u3_gap", "revision", "revision2"]
    parts = [nfp, jobs[jobs.series == "AHE"].drop(columns="revision"), core[core.series.notna()], ism, retail]
    a = pd.concat([p.reindex(columns=cols) for p in parts], ignore_index=True)
    a["utc"] = pd.to_datetime(a.utc, utc=True, format="mixed")
    a = a[a.utc <= ASOF].copy()
    a["date"] = a.utc.dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    a["clock"] = a.utc.dt.tz_convert(NY).dt.strftime("%H:%M")
    a["precise"] = a.clock.isin(["08:30", "10:00"]) & ~a.date.isin(pd.to_datetime(list(EXCEPTIONS)))
    # Archive line audit, irrespective of the size or sign of the gap.
    legacy = ff[ff.event.isin(FF.values())].copy()
    legacy["series"] = legacy.event.map({v: k for k, v in FF.items()})
    for c in ("actual", "consensus"):
        legacy[c] = pd.to_numeric(legacy[c].str.replace(",", "", regex=False).str.rstrip("K%"))
    a = a.merge(legacy[["series", "date", "row", "actual", "consensus", "utc"]],
                how="left", on=["series", "date"], suffixes=("", "_ff"), validate="one_to_one")
    a["archive_override"] = ((a.utc != a.utc_ff) | ~np.isclose(a.actual, a.actual_ff, equal_nan=True)
                             | ~np.isclose(a.consensus, a.consensus_ff, equal_nan=True)) & a.row.notna()
    a["cut"] = a.series.map(CUTS)
    assert a.cut.notna().all() and a.date.isin(DAYS).all()
    a["gap"] = surprise(a)
    a["units"] = (a.gap / a.cut).round(8)
    a["qualified"] = a.units.abs() >= 1
    a["side"] = np.where(a.qualified, a.series + np.where(a.gap > 0, "_above", "_below"), "")
    a = precommitted_polls(a)
    a["signed_pre_units"] = ((a.actual - a.pre_poll) / a.cut).round(8)
    a["same_pre_side"] = (a.signed_pre_units * np.sign(a.gap) >= 1) & a.qualified
    earlier = read("c33", "events.csv", parse_dates=["date"])
    a["c33_date"] = a.date.isin(earlier.date)
    a["c33_jobs_or_cpi"] = a.date.isin(earlier[earlier.kind.isin([3, 4])].date)
    a["fresh"] = a.qualified & ~a.c33_date & (a.side != "NFP_below")
    a["rank"] = a.series.map({k: i for i, k in enumerate(CUTS)})
    a = a.sort_values(["date", "utc", "rank"]).reset_index(drop=True)
    a["leader"] = a.qualified & ~a.date.where(a.qualified).duplicated()
    a["fresh_leader"] = a.fresh & ~a.date.where(a.fresh).duplicated()
    a["same_day_count"] = a.qualified.groupby(a.date).transform("sum")
    a["ordinary_block"] = True
    a["reason"] = np.select([a.gap.isna(), ~a.qualified, a.c33_date, a.side.eq("NFP_below"), ~a.fresh_leader],
                             ["missing survey or first print", "inside cut", "C33 ledger date", "discovery side",
                              "same-day companion"], default="new date")
    assert not a[a.fresh_leader].date.duplicated().any()
    return a


def fed_calendar():
    s = read("c24", "schedule.csv", parse_dates=["known", "date", "retired"])
    f = s[s.event.eq("fed") & s.quality.eq("verified")].copy()
    assert f.known.notna().all() and (f.known < f.date).all()
    return f.sort_values("date")


def next_meetings(days, f):
    """Next scheduled decision using only announcements then on record."""
    day = days.values[:, None]
    meetings = f.date.to_numpy()[None, :]
    active = ((f.known.to_numpy()[None, :] < day) & (meetings >= day) &
              (day < f.retired.fillna(pd.Timestamp("2100-01-01")).to_numpy()[None, :]))
    valid = active.any(axis=1)
    nxt = pd.DatetimeIndex(f.date.to_numpy()[active.argmax(axis=1)]).where(valid)
    nxt = nxt.where((nxt - days).days <= 75)
    # Exchange calendar, not ex post count of observed prices. Same-day = 0.
    ny = xc.get_calendar("XNYS", start="2006-01-01", end="2027-12-31")
    sess = ny.sessions.tz_localize(None)
    count = np.where(nxt.notna(), sess.searchsorted(nxt, "right") - sess.searchsorted(days, "right"), np.nan)
    return pd.DataFrame({"meeting": nxt, "sessions_to_fed": count}, index=days)


def zq(symbol):
    raw = json.loads((SOURCES / (symbol + ".json")).read_bytes())["chart"]["result"][0]
    assert raw["meta"]["symbol"] == symbol
    d = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None).normalize()
    q = pd.DataFrame(raw["indicators"]["quote"][0], index=d)
    q = q.loc[(q.volume > 0) & q.close.notna() & (q.index <= END)]
    return q.close[~q.index.duplicated(keep="last")].sort_index()


def effective():
    with ZipFile(SOURCES / "H15.zip") as z:
        block = z.read("H15_data.xml").split(b'SERIES_NAME="RIFSPFF_N.D"', 1)[1].split(b"</kf:Series>", 1)[0]
    observations = re.findall(rb'OBS_STATUS="A" OBS_VALUE="(-?[0-9.]+)" TIME_PERIOD="([0-9-]+)"', block)
    return pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in observations}).sort_index().loc[:END]


def implied_move(price, meeting, effective_history, last_public):
    """Month-average future. Keep the latest known overnight rate flat up to decision day."""
    month = meeting.replace(day=1)
    remaining = meeting.days_in_month - meeting.day
    if remaining < 4 or not np.isfinite(price) or last_public not in effective_history.index:
        return np.nan
    r = effective_history.loc[last_public]
    known = effective_history.loc[month:min(last_public, meeting)]
    projected = known.sum() + r * (meeting.day - len(known))
    return ((meeting.days_in_month * (100 - price) - projected) / remaining - r) * 100


def pricing(frame):
    q, hist = zq("ZQ=F"), effective()
    dates = frame.index
    out = []
    for d, meeting in zip(dates, frame.meeting):
        if pd.isna(meeting) or meeting.to_period("M") != d.to_period("M"):
            out.append((pd.NaT, pd.NaT, np.nan))
            continue
        pos = q.index.searchsorted(d) - 1
        trade = q.index[pos] if pos >= 1 else pd.NaT
        if pd.isna(trade) or trade.month != d.month or (d - trade).days > 4:
            out.append((pd.NaT, pd.NaT, np.nan))
            continue
        # Allow two completed US business days, avoiding use of the release
        # morning's EFFR. Require a printed futures price, no rolled returns.
        before = q.index[pos - 1]
        idx = hist.index.searchsorted(before, "right") - 1
        last = hist.index[idx] if idx >= 0 else pd.NaT
        est = implied_move(q.iloc[pos], meeting, hist, last)
        out.append((trade, last, est))
    return pd.DataFrame(out, index=dates, columns=["zq_prior", "effr_cut", "priced_bp"])


def positions(days):
    c = pd.read_csv(MARKET / "cot.csv")
    c = c[c.market.eq("USDJPY")].merge(pd.read_csv(AUDIT / "cot_releases.csv", usecols=["asof", "timing"]),
                                          on="asof", validate="one_to_one")
    release = pd.to_datetime(c.release, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    c["safe"] = release + pd.to_timedelta(7 * c.timing.eq("estimated calendar").astype(int), unit="D")
    c["yen_long"] = -c.net > 0  # C24 signs yen contracts in USDJPY direction.
    c["yen_short"] = -c.net < 0
    c = c.sort_values("safe")
    x = pd.merge_asof(pd.DataFrame({"date": days}), c, left_on="date", right_on="safe",
                      allow_exact_matches=False, tolerance=pd.Timedelta(days=15)).set_index("date")
    old = (days.to_series() - pd.to_datetime(x["asof"])).dt.days > 25
    for name in ("yen_long", "yen_short"):
        x[name] = x[name].astype(object).mask(old)
    return x[["asof", "release", "timing", "safe", "yen_long", "yen_short"]].add_prefix("cot_")


def control_stamps(ledger, ff, fed):
    """Keep the actual time of excluded news, even outside the weekday grid."""
    assert fed.zone.eq(NY).all()
    scheduled = (fed.date + pd.to_timedelta(fed.time + ":00")).dt.tz_localize(NY).dt.tz_convert("UTC")
    times = pd.concat([ledger.utc, ff.loc[ff.impact.eq("High Impact Expected"), "utc"], scheduled])
    stamps = pd.DatetimeIndex(times).as_unit("ns").unique().sort_values()
    stamps = stamps[(stamps >= DAYS[0].tz_localize(NY)) & (stamps <= ASOF)]
    return tuple((stamps.asi8 // 60_000_000_000).tolist())


def load():
    ff, tv = raw_calendar()
    nxt = next_calendar(tv)
    ledger = events(ff, tv)
    fed = fed_calendar()
    states = next_meetings(DAYS, fed)
    states = states.join(pricing(states)).join(positions(DAYS))
    blocked = set(ledger.date) | set(fed.date) | set(ff.loc[ff.impact.eq("High Impact Expected"), "date"])
    states["ordinary"] = ~DAYS.isin(blocked)
    states["january"] = DAYS.month == 1
    states["turn"] = ((DAYS.month == 12) & (DAYS.day >= 25)) | ((DAYS.month == 1) & (DAYS.day <= 7))
    states.attrs["excluded_utc_minutes"] = control_stamps(ledger, ff, fed)
    cols = ["date", "utc", "series", "source", "row", "archive_override", "precise", "gap", "cut", "units",
            "u3_gap", "revision", "revision2", "side", "c33_date", "c33_jobs_or_cpi", "fresh_leader", "same_day_count",
            "signed_pre_units", "same_pre_side", "capture_utc", "quote_source", "reason"]
    csv(ledger[cols], "releases.csv")
    csv(states.loc[states.index.isin(ledger.date)].rename_axis("date").reset_index(), "audit/known_at_release.csv")
    return ledger, states, nxt
