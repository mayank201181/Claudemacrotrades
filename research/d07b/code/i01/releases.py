"""Replay the D07 vintage ledger and check timing before joining any outcome."""
from __future__ import annotations

import numpy as np
import pandas as pd

from i01.sources_uk import FOLDER, OUT, scan
from inference import export
import t12

INPUT = FOLDER / "inputs"
t12.ROOT = INPUT


def growth_vintages():
    """Same vintage for numerator and denominator, as in t12.uk_revisions."""
    d = pd.read_csv(INPUT / "uk_revisions.csv")
    assert d.REF_AREA.eq("GBR").all() and d.MEASURE.eq("B1GQ_Q").all()
    assert d.UNIT_MEASURE.eq("XDC").all() and d.UNIT_MULT.eq(0).all()
    y = d.pivot(index="TIME_PERIOD", columns="EDITION", values="OBS_VALUE")
    y.index, y.columns = pd.PeriodIndex(y.index, freq="Q"), pd.PeriodIndex(y.columns.astype(str), freq="M")
    return 100 * y.pct_change(fill_method=None)


def validate_scan():
    """Reuse the pinned ledger. Independently check the release pairs and CA flag."""
    ledger = scan("uk")
    g = growth_vintages()
    cal = t12.calendar()
    ca = cal[cal.Event.str.startswith("Current Account")]
    gdp = cal[cal.Event.str.startswith("GDP (QoQ)")]
    gdp = gdp[gdp.date.lt("2014-07-01") | gdp.Event.str.contains(r"\(Q[1-4]\)")]
    expected = pd.period_range("2007Q4", "2026Q2", freq="Q")
    assert ledger.quarter.tolist() == list(map(str, expected))
    for r, quarter in zip(ledger.itertuples(), expected, strict=True):
        m = quarter.asfreq("M", "end") + 3
        assert np.isclose(g.at[quarter, m], r.prior_check)
        assert np.isclose(g.at[quarter, m+1], r.next_check)
        if r.quarter == "2026Q2":
            v = t12.capital("fin_08-14.json", 1174534)
            f = t12.capital("fin_09-30.json", 1184885)
            assert "初值" in v["title"] and "終值" in f["title"]
            assert (v["date"], f["date"], f["time"]) == (r.vintage, r.event, r.clock_sgt)
            assert t12.num(v["actual"]) == r.prior_qoq
            assert t12.num(f["actual"]) == r.final_qoq
            assert t12.num(f["forecast"]) == r.archived_fc
            simultaneous = any(item["country"] == "英國" and "經常帳" in item["title"]
                               and item["datetime"] == f["datetime"]
                               for item in t12.data("fin_09-30.json")["items"])
        else:
            f, = gdp[gdp.Date.eq(r.event)].itertuples()
            if r.event >= "2014-07-01":
                assert f"(Q{quarter.quarter})" in f.Event
            assert f.Time == r.clock_sgt
            assert (t12.num(f.Actual), t12.num(f.Forecast)) == (r.final_qoq, r.archived_fc)
            if r.quarter == "2008Q1":
                assert r.vintage == "2008-05" and round(g.at[quarter, m-1], 1) == r.prior_qoq
            else:
                v, = gdp[gdp.Date.eq(r.vintage)].itertuples()
                assert v.date.to_period("M") == m - 1 and t12.num(v.Actual) == r.prior_qoq
            simultaneous = (ca.Date.eq(r.event) & ca.Time.eq(r.clock_sgt)).any()
        assert simultaneous == r.current_account_row
    # A rescheduled CA, confirmed independently of the missing row in D07.
    gap, = ledger.loc[~ledger.current_account_row, "event"]
    assert gap == "2011-10-05"
    x = pd.read_csv(INPUT / "calendar_forex_factory_calendar_2011.csv")
    x = x[x.Currency.eq("GBP") & x.Date.str.startswith("2011-10")]
    assert x.loc[x.Event.eq("Final GDP q/q"), "Date"].tolist() == [gap]
    assert x.loc[x.Event.eq("Current Account"), "Date"].tolist() == ["2011-10-25"]
    y = pd.read_csv(INPUT / "calendar_current_account.csv")
    record, = y[y.Currency.eq("GBP") & y.DateTime.str.startswith("2011-10-25")].Detail
    assert "shifted 20 days later" in record
    ledger["era"] = "main"
    return ledger


def earlier():
    """Timezone of this archive is US Eastern standard time throughout the year."""
    ff = pd.read_csv(INPUT / "calendar_forexfactory_2007.csv")
    ff = ff[ff.country.eq("GBP")].sort_values("datetime")
    ff["when"] = (pd.to_datetime(ff.datetime).dt.tz_localize("Etc/GMT+5")
                  .dt.tz_convert("Europe/London"))
    ff["month"] = ff.when.dt.strftime("%Y-%m")
    vintage = pd.read_parquet(INPUT / "vintage.parquet")
    v = vintage[vintage.series_id.eq("IHYQ")]
    assert v.loc[v.vintage_date.lt("2007-01-01"), "vintage_date_precision"].eq("month").all()
    result = []
    for quarter in pd.period_range("2006Q4", "2007Q3", freq="Q"):
        m = quarter.asfreq("M", "end") + 3
        records = []
        for month, label, file in [(m-1, "Second Estimate GDP q/q", "second_estimate"),
                                   (m, "Final GDP q/q", "final")]:
            event, = ff[ff.month.eq(str(month)) & ff.new.eq(label)].itertuples()
            assert event.when.strftime("%H:%M") == "09:30"
            stamp = event.when.strftime("%Y-%m-%d")
            # The second mirror has several midnight placeholders. Use dates and amounts only.
            other = pd.read_csv(INPUT / f"calendar_{file}_gdp_q_q.csv")
            same = other[other.Currency.eq("GBP") & other.DateTime.str.startswith(stamp)]
            assert same.Actual.tolist() == [event.actual]
            # ONS IHYQ in this archive logs revisions only and dates old vintages to month end.
            # It checks the print size, never the actual release date.
            series = v[v.reference_period.eq(str(quarter)) & v.vintage_date.le(month.end_time)]
            assert series.sort_values("vintage_date").value.iloc[-1] == t12.num(event.actual)
            records.append(event)
        old, new = records
        ca = ff.new.eq("Current Account") & ff.when.eq(new.when)
        before, final, forecast = map(t12.num, (old.actual, new.actual, new.forecast))
        result.append(dict(quarter=str(quarter), event=new.when.strftime("%Y-%m-%d"),
                           clock_sgt=new.when.tz_convert("Asia/Singapore").strftime("%H:%M"),
                           vintage=old.when.strftime("%Y-%m-%d"), prior_qoq=before,
                           final_qoq=final, revision_pp=round(final-before, 1),
                           archived_fc=forecast, surprise_pp=round(final-forecast, 1),
                           current_account_row=ca.any(), era="pre", source="FF 2007"))
    return pd.DataFrame(result)


def releases():
    z = pd.concat([earlier(), validate_scan()], ignore_index=True)
    z["event"] = pd.to_datetime(z.event)
    assert z.event.is_monotonic_increasing and z.event.is_unique
    assert z.event.dt.weekday.lt(5).all()
    assert (z.final_qoq - z.prior_qoq).round(1).eq(z.revision_pp).all()
    assert (z.final_qoq - z.archived_fc).round(1).eq(z.surprise_pp).all()
    return z


def calendar_now():
    """Consensus snapshots at the study cut. No subsequent result is consumed."""
    v = t12.capital("fin_11-13.json", 1178946)
    assert v["date"] == "2026-11-12" and "第三季度GDP季率初值" in v["title"]
    assert t12.num(v["actual"]) == .7
    assert round(growth_vintages().at[pd.Period("2026Q3"), pd.Period("2026-12")], 1) == .7
    te, ff, mf = (t12.data(n) for n in ("te_recent.json", "fxstreet_recent.json", "mfb.json"))
    stamp = "2026-12-22T07:00:00Z"
    assert te["generatedAt"] == "2026-12-21T00:13:42+0000" and te["timezone"] == "UTC"
    assert mf["updated_at"] == "2026-12-18T15:32:00Z"
    economic = {a["Event"]: a for a in te["sheets"]["Recent"]
                if a["CountryCode"] == "GB" and a["Date"] == stamp[:10]}
    for key, expected in [("GDP Growth Rate QoQ Final", "0.7%"), ("Current Account", "£-20.1B"),
                          ("Business Investment QoQ Final", "0.4%"),
                          ("Public Sector Net Borrowing Ex Banks", "£-10.9B")]:
        event = economic[key]
        assert event["Time"] == "07:00 AM" and not event["Actual"] and event["Consensus"] == expected
    row, = [a for a in mf["events"] if a["id"] == "mfb_319152"]
    other, = [a for a in ff if a["id"] == "6f813c00-f5fe-4c23-812a-73b829921cfb"]
    assert row["datetime"] == other["date_utc"] == stamp
    assert row["previous"] == economic["GDP Growth Rate QoQ Final"]["Previous"] == "0.5%"
    assert t12.num(row["consensus"]) == t12.num(other["consensus"]) == t12.num(other["previous"]) == .7
    assert not row["actual"] and not other["actual"]
    export(pd.DataFrame([dict(release_utc=stamp, q3_first_date=v["date"], q3_first_qoq=.7,
                              q2_final_qoq=.5, q3_consensus_qoq=.7, current_account_gbp_bn=-20.1,
                              borrowing_ex_banks_gbp_bn=10.9, investment_qoq=.4,
                              te_updated_utc=te["generatedAt"], mfb_updated_utc=mf["updated_at"],
                              fxstreet_commit="cfc69eae5fa09bb22c467148b1c1dd5dcf6cb3af")]),
           OUT / "calendar.csv")
