"""Check every report month and lock the three-way jobs roster before reading prices."""
from io import BytesIO
import numpy as np
import pandas as pd

from common import D, NY, C12, INPUTS, blob, sha256

OUT = D / "details"
RAW = D / ".cache/t02"  # shared public downloads with ISM
D15 = "6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac"
C21 = "7c2d526b037382f7bd6031206dfe3449eb6b4f6c"
C58 = "c3ae427be5ee379b78ad69f7af66540829126ee5"


def pin(rev, path, **kwargs):
    return pd.read_csv(BytesIO(blob(rev, path)), **kwargs)


def roster():
    raw = RAW / "ff.csv"
    assert sha256(raw.read_bytes()).hexdigest() == "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5"
    ff = pd.read_csv(raw, header=None, names=["time", "ccy", "impact", "title", "actual", "forecast", "prior"])
    names = {"Non-Farm Employment Change":"jobs", "Unemployment Rate":"jobless",
             "Average Hourly Earnings m/m":"pay"}
    f = ff[(ff.ccy == "USD") & ff.title.isin(names) & ff.time.between("2007", "2026-12-30")].copy()
    f["t"] = pd.to_datetime(f.time, utc=True)
    assert f.t.dt.tz_convert(NY).dt.strftime("%H:%M").eq("08:30").all()
    assert not f.duplicated(["t", "title"]).any()
    n = f.pivot(index="t", columns="title", values=["actual", "forecast"])
    assert n.notna().all().all() and len(n) == 239
    vintage = pin(C21, "research/c21/tables/payroll_vintages.csv").dropna(subset=["time_utc"])
    vintage.index = pd.to_datetime(vintage.time_utc, utc=True)
    assert vintage.index.equals(n.index)
    event_month = n.index.tz_localize(None).to_period("M")
    assert not event_month.has_duplicates
    missing = pd.period_range("2007-01", "2026-12", freq="M").difference(event_month)
    assert list(map(str, missing)) == ["2025-10"]
    gaps = n.index.to_series().diff().dt.days
    assert list(gaps[gaps>38].index.strftime("%F")) == ["2013-10-22", "2025-11-20"]
    periods = pd.PeriodIndex(vintage.period, freq="M")
    assert list(map(str, pd.period_range("2006-12","2026-11",freq="M").difference(periods))) == ["2025-10"]
    e = pd.DataFrame(dict(period=vintage.period, release_utc=n.index.strftime("%FT%H:%MZ"), gap_days=gaps))
    for k, short in names.items():
        a = n["actual", k].str.rstrip("K%").astype(float)
        s = n["forecast", k].str.rstrip("K%").astype(float)
        if short == "jobs":
            e["ff_first"] = a
            assert a[a!=vintage.alfred_first].index.strftime("%F").tolist() == ["2020-05-08"]
            a = vintage.alfred_first
            assert (s == vintage.consensus).all()
        e[short+"_actual"], e[short+"_survey"] = a, s
        r = (a-s).round(5)
        e[short] = r
        e[short+"_z"] = r/r.shift().expanding(12).std(ddof=1).replace(0,np.nan)
        sign = np.sign(r)*(-1 if short == "jobless" else 1)
        e[short+"_side"] = sign.map({1:"beat",0:"inline",-1:"miss"})
    fed = pin(C12, "research/c12/events.csv", usecols=["date","event","action"], parse_dates=["date"])
    policy = fed[fed.event=="US_FED"].set_index("date").action.sort_index()
    e.index = e.index.tz_localize(None).normalize()
    e.index.name = "date"
    e["fed"] = policy.reindex(e.index - pd.Timedelta(days=1),method="ffill").values
    assert e.fed.isin(["hike","hold","cut"]).all()
    # Temporal adjacency matters, including for the two shutdown-related missing observations.
    adjacent = pd.Series(np.r_[False, (periods[1:]-1)==periods[:-1]], index=e.index)
    e["prior_first_k"] = e.jobs_actual.shift().where(adjacent)
    e["prior_revision_k"] = (vintage.alfred_second-vintage.alfred_first).shift().values
    e["prior_revision_k"] = e.prior_revision_k.where(adjacent)
    e["following_negative"] = e.prior_first_k.lt(0)
    e["ordinary"] = e.jobs.abs().lt(50)
    e["u_against"] = e.jobs * e.jobless > 0
    e["w_against"] = e.jobs * e.pay < 0
    e["both_against"] = e.u_against & e.w_against
    e["both_support"] = (e.jobs * e.jobless < 0) & (e.jobs * e.pay > 0)
    old = pin(D15, "research/d15/t01_events.csv",index_col="date",parse_dates=True)
    assert e.index.equals(old.index) and e.fed.equals(old.fed)
    for k in ("jobs","jobless","pay"):
        assert np.allclose(e[k],old[k]) and np.allclose(e[k+"_z"], old[k+"_z"],atol=1e-6,equal_nan=True)
    cal = pin(INPUTS,"us_surveys/us_calendar_tradingview_20261226.csv")
    assert ((cal.title=="Non Farm Payrolls") & (cal.date=="2027-01-08T13:30:00.000Z")).any()
    assert e.index[-1] == pd.Timestamp("2026-12-04") and e.jobs_actual.iloc[-1] == -6
    assert e.jobs_actual.lt(0).sum() == 1+e.following_negative.sum()
    e.to_csv(OUT/"t04_roster.csv",float_format="%.7g")
    return e


if __name__ == "__main__":
    f = roster()
    print(f.groupby(["jobs_side","jobless_side","pay_side"]).size())
    print(f.loc[f.following_negative, ["prior_first_k","prior_revision_k","jobs","jobs_side"]])
