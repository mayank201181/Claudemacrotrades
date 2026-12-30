"""Join GDP, release controls and calendar controls to indicative OANDA closes."""
from __future__ import annotations

from functools import lru_cache
import json

import numpy as np
import pandas as pd

from events import (AUX, LON, NY, UK, WORK, ca_panel, date_flags, export, fetch,
                    ff_uk, last_london_day, numeric, xau_uk)
from i01.spot import SPREAD, minute_prices
from vintages import verify_vintages

# Label in FF, label in the D07 archive, mirror, GBP-positive direction, Dec Myfxbook observation.
MONTHLY = {
    "retail": ("Retail Sales m/m", "Retail Sales (MoM)", "retail_sales_m_m", 1, "318981"),
    "cpi": ("CPI y/y", "CPI (YoY)", "cpi_y_y", 1, "318706"),
    "pay": ("Average Earnings Index 3m/y", "Average Earnings Index +Bonus",
            "average_earnings_index_3m_y", 1, "318590"),
    "claims": ("Claimant Count Change", "Claimant Count Change", "claimant_count_change", -1, "318587"),
    "unemp": ("Unemployment Rate", "Unemployment Rate", "unemployment_rate", -1, "318591"),
}


def monthly(ff, xau):
    result = []
    mfb = json.loads((UK / "mfb.json").read_text())["events"]
    for key, (label, xl, mirror, sign, ident) in MONTHLY.items():
        v = ff.loc[ff.label.eq(label), ["date", "clock", "actual", "forecast", "previous"]].copy()
        assert not v.date.duplicated().any() and len(v) == 239
        v["source"] = "history.csv"
        r, = [i for i in mfb if i["id"] == "mfb_" + ident]
        assert r["country"] == "GBP" and r["timezone"] == "UTC" and r["time"] == "07:00"
        v.loc[-1] = [pd.Timestamp(r["date"]), r["time"], r["actual"], r["consensus"],
                     r["previous"], "mfb.json " + ident]
        v = v.reset_index(drop=True)
        periods = v.date.dt.to_period("M").copy()
        # UK July 2025 retail data were published on 5 September, August on 19 September.
        if key == "retail":
            periods.loc[v.date.eq("2025-09-05")] = pd.Period("2025-08")
            assert xau.loc[xau.date.between("2025-09-01", "2025-09-30") &
                           xau.label.eq(xl), "Event"].str[-5:].tolist() == ["(Jul)", "(Aug)"]
        assert periods.tolist() == list(pd.period_range("2007-01", "2026-12", freq="M"))
        for name in ["actual", "previous", "forecast"]:
            assert v[name].str.endswith("K" if key == "claims" else "%").all()
            v[name] = numeric(v[name])
        v["item"] = key
        v["unit"] = "k" if key == "claims" else "pp"
        v["first"] = v.actual.shift()
        v["prior_date"] = v.date.shift()
        v["revision"] = (v.previous - v["first"]).round(4)
        v["gbp_rev"] = sign * v.revision
        v["gbp_news"] = sign * (v.actual - v.forecast).round(4)
        # The second FF archive has local-time placeholders. Check date and value, not time.
        b = pd.read_csv(AUX / f"ff_{mirror}.csv")
        b = b[b.Currency.eq("GBP")].copy()
        b["date"] = pd.to_datetime(b.DateTime.str[:10])
        b = b.sort_values("date")
        b["mirror_actual"] = numeric(b.Actual)
        b["mirror_prev"] = numeric(b.Previous)
        b["mirror_rev"] = (b.mirror_prev - b.mirror_actual.shift()).round(4)
        v = v.merge(b[["date", "mirror_actual", "mirror_prev", "mirror_rev"]], how="left",
                    on="date", validate="1:1")
        a = xau[xau.label.eq(xl)].sort_values("date").copy()
        a["xau_clock"] = pd.to_datetime(a.Date + " " + a.Time).dt.tz_localize(
            "Asia/Singapore").dt.tz_convert(LON).dt.strftime("%H:%M")
        a["xau_actual"] = numeric(a.Actual)
        a["xau_prior_actual"] = a.xau_actual.shift()
        a["xau_prev"] = numeric(a.Previous)
        a["xau_rev"] = (a.xau_prev - a.xau_prior_actual).round(4)
        a["xau_prior_date"] = a.date.shift()
        v = v.merge(a[["date", "xau_clock", "xau_actual", "xau_prev", "xau_rev",
                       "xau_prior_date", "xau_prior_actual"]], how="left", on="date", validate="1:1")
        v["confirmed"] = (v.prior_date.eq(v.xau_prior_date) & v["first"].eq(v.xau_prior_actual)
                          & v.previous.eq(v.xau_prev) & v.actual.eq(v.xau_actual))
        v["conflict"] = v.xau_clock.notna() & v.clock.ne(v.xau_clock)
        result.append(v)
    panel = pd.concat(result, ignore_index=True)
    assert panel.loc[panel.item.eq("cpi"), "revision"].dropna().eq(0).all()
    return panel.sort_values(["date", "item"]).reset_index(drop=True)


def attach_lagged(gdp, m):
    data = gdp.copy()
    for item, variable in [("retail", "gbp_rev"), ("claims", "gbp_rev"),
                           ("pay", "gbp_rev"), ("cpi", "gbp_news")]:
        z = m[m.item.eq(item)][["date", variable]].copy()
        z.columns = [item + "_date", item]
        data = pd.merge_asof(data, z, left_on="date", right_on=item + "_date",
                            tolerance=pd.Timedelta(days=45), allow_exact_matches=False)
    return data


def months(ff, gdp):
    """Non-GDP dates at each London month-end and the rescheduled CA release."""
    holidays = set(ff.loc[ff.label.eq("Bank Holiday"), "date"])
    records = []
    for dt in pd.bdate_range("2007-01-01", "2026-11-30", freq="BME"):
        while dt in holidays or dt.weekday() > 4:
            dt -= pd.Timedelta(days=1)
        if dt.month % 3 == 0:
            assert dt == last_london_day(dt)
        if dt not in set(gdp.date):
            records.append(dict(date=dt, role="quarter" if dt.month % 3 == 0 else "month",
                                **date_flags(dt)))
    c, = ff[ff.date.eq("2011-10-25") & ff.label.eq("Current Account")].itertuples()
    assert c.clock == "09:30" and c.actual == "-2.0B" and c.forecast == "-9.7B"
    records.append(dict(date=c.date, role="ca_only_vs_gdp", **date_flags(c.date)))
    return pd.DataFrame(records).sort_values("date").reset_index(drop=True)


@lru_cache(maxsize=2)
def direct(month):
    p = WORK / "primary" / f"EURGBP-{month}.parquet"
    s = pd.read_parquet(p, columns=["time", "close"]).set_index("time").close
    assert s.index.is_unique and s.index.is_monotonic_increasing and (s.index % 60 == 0).all()
    return s


def marks(s, cuts):
    # A bar stamped t is the minute *starting* at t, so its close is known at t+60.
    arr = s.index.to_numpy()
    idx = np.searchsorted(arr, cuts - 60, side="right") - 1
    lag = np.where(idx >= 0, (cuts - arr[idx]) // 60, np.nan)
    px = np.where(idx >= 0, s.to_numpy()[idx], np.nan)
    return px, lag


def quote(date, clock, source):
    month = date.strftime("%Y-%m")
    start = pd.Timestamp(f"{date:%F} {clock}", tz=LON) + pd.Timedelta(minutes=30)
    times = [start, *(pd.Timestamp(f"{date:%F} {t}", tz=LON) for t in ("15:40", "16:00", "16:20")),
             pd.Timestamp(f"{date:%F} 17:00", tz=NY)]
    cuts = np.array([int(t.timestamp()) for t in times])
    assert (np.diff(cuts) > 0).all()
    if source == "direct":
        px, lag = marks(direct(month), cuts)
    else:
        a, la = marks(minute_prices("EURUSD", month), cuts)
        b, lb = marks(minute_prices("GBPUSD", month), cuts)
        px, lag = a / b, np.maximum(la, lb)
    base = dict(entry_utc=start.tz_convert("UTC").strftime("%H:%M"),
                exit_utc=times[-1].tz_convert("UTC").strftime("%H:%M"),
                entry_lag=lag[0], ny_lag=lag[-1], fix_max_lag=lag[1:4].max())
    if lag[0] != 1 or not (1 <= lag[-1] <= 5):
        return dict(**base, reason="entry" if lag[0] != 1 else "close")
    assert px[0] > 0 and px[-1] > 0
    cost = 100 * SPREAD / px[0]
    gross = 100 * (px[0] - px[-1]) / px[0]
    net = gross - cost
    v = dict(**base, gross=gross, cost=cost, net=0. if abs(net) < 1e-10 else net, reason="")
    if (lag[1:4] == 1).all():
        assert (px > 0).all()
        legs = -100 * np.diff(px) / px[0]
        assert np.isclose(legs.sum(), gross)
        v.update(zip(["pre_1540", "to_1600", "to_1620", "post_1620"], legs, strict=True))
    return v


def prices(z, source):
    # Sort by date to limit disk reads. One price per distinct day and release time.
    rows = []
    for r in z[["date", "clock"]].drop_duplicates().sort_values("date").itertuples():
        rows.append(dict(date=r.date, clock=r.clock, **quote(r.date, r.clock, source)))
    return z.merge(pd.DataFrame(rows), on=["date", "clock"], validate="m:1").assign(feed=source)


def early():
    """Month-end *editions*, never treated as the scheduled release day."""
    v = pd.read_parquet(UK / "vintage.parquet")
    v = v[v.series_id.eq("IHYQ")].sort_values("vintage_date")
    records = []
    for q in pd.period_range("1998Q4", "2006Q3", freq="Q"):
        a, b = q.asfreq("M") + 2, q.asfreq("M") + 3
        x = v[v.reference_period.eq(str(q))]
        values = []
        for m in (a, b):
            r = x[x.vintage_date.le(m.end_time)].iloc[-1]
            assert r.vintage_date_precision == "month"
            values.append(float(r.value))
        records.append(dict(quarter=str(q), prior_month=str(a), subsequent_month=str(b),
                            prior_pp=values[0], subsequent_pp=values[1],
                            change_pp=round(values[1]-values[0], 1),
                            minute_era=b.year >= 2005, verified_release_day=False))
    return pd.DataFrame(records)


def investment_calendar(ca, ff, xau):
    """News overlap for Tuesday's discretionary scenario. No price or P&L join."""
    fields = ["date", "quarter", "clock", "clock_sgt", "revision_pp", "surprise_pp",
              "ca_surprise_bn", "ff_surprise_bn", "summer", "quarter_end", "source"]
    gdp = ca.loc[ca.revision_pp.ge(.3), fields].copy()
    f = ff.loc[ff.label.eq("Revised Business Investment q/q")].copy()
    x = xau.loc[xau.label.eq("Business Investment (QoQ)")].copy()
    f["inv_clock"] = f.clock
    for col in ("actual", "forecast"):
        f["inv_" + col] = numeric(f[col])
        x["check_" + col] = numeric(x[col.title()])
    joined = gdp.merge(f[["date", "inv_clock", "inv_actual", "inv_forecast"]],
                       how="left", on="date", validate="1:1")
    joined = joined.merge(x[["date", "Time", "check_actual", "check_forecast"]],
                          how="left", on="date", validate="1:1")
    assert joined.Time.eq(joined.clock_sgt).all()
    joined["inv_surprise_pp"] = (joined.inv_actual - joined.inv_forecast).round(3)
    joined["both_news_conditions"] = joined.ca_surprise_bn.gt(0) & joined.inv_surprise_pp.ge(0)
    return joined.drop(columns=["Time"])


def run():
    fetch()
    ff, xau = ff_uk(), xau_uk()
    ca = ca_panel(ff, xau)
    export(ca, "ca.csv")
    export(investment_calendar(ca, ff, xau), "large_news.csv")
    export(early(), "early_months.csv")
    m = monthly(ff, xau)
    export(verify_vintages(m), "vintage_check.csv.gz")
    both = pd.concat([prices(attach_lagged(ca, m), feed) for feed in ["direct", "cross"]],
                     ignore_index=True)
    export(both, "finals.csv.gz")
    export(prices(months(ff, ca), "direct"), "calendar.csv.gz")
    controls = prices(m, "direct")
    # Keep the dates for calendar diagnostics. No result on a disputed release clock.
    controls.loc[controls.conflict, "reason"] = "conflicting clocks"
    controls.loc[controls.conflict, ["gross", "cost", "net"]] = np.nan
    controls = controls.drop(columns=["pre_1540", "to_1600", "to_1620", "post_1620", "fix_max_lag"])
    export(controls, "monthly.csv.gz")


if __name__ == "__main__":
    run()
