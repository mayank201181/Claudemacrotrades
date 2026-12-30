"""Pair dated GDP releases before reading any exchange-rate outcome."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path(os.environ["D07_WORK"]).resolve()
OUT = Path(__file__).resolve().parents[2] / "g10"
SHARED = WORK / "i01" / "inputs"
LOCAL = WORK / "g10" / "inputs"
FF = "history.csv"
FX_DEC = "fxstreet_recent.json"
FX_NOV = "fxstreet-after-2026-11-18.json"
SG = "Asia/Singapore"
PAIRS = {
    "DE": ("EURUSD", 1, "Europe/Berlin", "08:00"),
    "EA": ("EURUSD", 1, "Europe/Brussels", "11:00"),
    "JP": ("USDJPY", -1, "Asia/Tokyo", "08:50"),
    "AU_prior": ("AUDUSD", 1, "Australia/Sydney", "11:30"),
    "CA_prior": ("USDCAD", -1, "America/Toronto", "08:30"),
    "CA_month": ("USDCAD", -1, "America/Toronto", "08:30"),
    "US_AUD": ("AUDUSD", -1, "America/New_York", "08:30"),
    "US_CAD": ("USDCAD", 1, "America/New_York", "08:30"),
}


def num(x):
    return np.nan if pd.isna(x) or x == "" else float(str(x).replace("%", "").strip())


def fxstreet(name, country, label="Gross Domestic Product (QoQ)"):
    f = (SHARED if name == FX_DEC else LOCAL) / name
    r, = (r for r in json.loads(f.read_text()) if r["country"] == country and r["name"] == label)
    assert r["unit"] == "%" and r["actual"] != ""
    return dict(utc=pd.Timestamp(r["date_utc"]), actual=num(r["actual"]), previous=num(r["previous"]),
                forecast=num(r["consensus"]), source=name)


def te(day, key, name=None):
    f = LOCAL / (name or f"te_{day}.json")
    data = json.loads(f.read_text())
    assert data["timezone"] == "UTC"
    r, = (r for r in data["sheets"]["Recent"]
          if r["Date"] == day and r["CountryCode"] == "CA" and r["Event"] == key)
    utc = pd.to_datetime(day + " " + r["Time"], format="%Y-%m-%d %I:%M %p", utc=True)
    return dict(utc=utc, actual=num(r["Actual"]), previous=num(r["Previous"]),
                snapshot=pd.Timestamp(data["generatedAt"]), source=f.name)


def inputs():
    # Calendar notes identify the publication sequence. Duplicated Forex Factory
    # archives help with fields and clocks, not independent votes on data quality.
    detail = pd.read_csv(SHARED / "calendar_final_gdp_q_q.csv")
    ea = detail[detail.Currency.eq("EUR")]
    assert ea.DateTime.max().startswith("2014-07-02")
    assert "discontinued this data in Jul 2014" in ea.iloc[-1].Detail
    assert "Preliminary release" in detail.loc[detail.Currency.eq("JPY"), "Detail"].iloc[0]
    assert "Flash release" in pd.read_csv(LOCAL / "revised_gdp_q_q.csv").iloc[0].Detail
    assert "Preliminary release" in pd.read_csv(LOCAL / "german_final_gdp_q_q.csv").iloc[0].Detail
    first = pd.read_csv(LOCAL / "prelim_flash_gdp_q_q.csv").iloc[0]
    assert first.DateTime.startswith("2016-04-29")
    f = pd.read_csv(LOCAL / FF, header=None,
                    names=["utc", "currency", "impact", "label", "actual", "forecast", "previous"])
    f["utc"] = pd.to_datetime(f.utc, utc=True)
    ca = set(f.loc[f.currency.eq("JPY") & f.label.eq("Current Account"), "utc"])
    same = f.loc[f.currency.isin(["USD", "AUD", "CAD"]) & f.label.ne("Final GDP q/q")]
    events = {(ts, ccy): " | ".join(sorted(labels))
              for (ts, ccy), labels in same.groupby(["utc", "currency"]).label}
    f = f[f.label.str.endswith(("GDP q/q", "GDP m/m"), na=False) | f.label.eq("Final GDP Price Index q/q")].copy()
    for k in ("actual", "previous", "forecast"):
        f[k] = f[k].map(num)
    f["source"] = FF
    x = pd.concat([pd.read_csv(SHARED / f"xau{y}.csv").assign(source=f"xau{y}.csv")
                   for y in range(2008, 2027)], ignore_index=True)
    x = x[x["Cur."].isin(["EUR", "JPY", "CAD", "AUD", "USD"]) & x["Imp."].ne("Low")
          & x.Event.str.startswith(("GDP (QoQ)", "German GDP (QoQ)", "GDP (MoM)"))].copy()
    x = x.rename(columns={"Cur.": "currency", "Actual": "actual", "Previous": "previous",
                          "Forecast": "forecast"})
    for k in ("actual", "previous", "forecast"):
        x[k] = x[k].map(num)
    x["utc"] = pd.to_datetime(x.Date + " " + x.Time).dt.tz_localize(SG).dt.tz_convert("UTC")
    return f, x, ca, events


def ff_series(f, ccy, name):
    return f.loc[f.currency.eq(ccy) & f.label.eq(name)].sort_values("utc").copy()


def pair(market, period, a, b, stage, note="", lagged=False):
    """Previous on each lagged release is the now-reported prior quarter."""
    pair_name, direction, zone, expected = PAIRS[market]
    stamp = b["utc"].tz_convert(zone)
    date = stamp.tz_localize(None).normalize()
    if stamp.strftime("%H:%M") != expected:
        note = "off standard release clock"
    old = a["actual"] if a else np.nan
    if a:
        assert a["utc"] < b["utc"]
        assert (b["utc"] - a["utc"]).days <= (115 if lagged else 60)
    else:
        note = note or "no earlier print"
    current = b["previous"] if lagged else b["actual"]
    return dict(market=market, pair=pair_name, direction=direction, reference=str(period),
                date=date, era="pre" if date.year < 2008 else "main",
                stage=stage, prior_utc=a["utc"] if a else pd.NaT, release_utc=b["utc"],
                prior=old, revised=current, revision_pp=round(current - old, 1),
                current_actual=b["actual"], current_forecast=b.get("forecast", np.nan),
                displayed_previous=b["previous"], prior_source=a["source"] if a else "",
                release_source=b["source"], skip=note)


def direct(f, x, ca):
    pre_de = ff_series(f, "EUR", "German Prelim GDP q/q")
    fin_de = ff_series(f, "EUR", "German Final GDP q/q")
    pre_jp = ff_series(f, "JPY", "Prelim GDP q/q")
    fin_jp = ff_series(f, "JPY", "Final GDP q/q")
    flash = ff_series(f, "EUR", "Flash GDP q/q")
    second = ff_series(f, "EUR", "Revised GDP q/q")
    last = ff_series(f, "EUR", "Final GDP q/q")
    # The FF history omits March's Japanese final and November's first estimate,
    # and stops 4 Dec. The D07 annual archive and FXStreet supply those rows.
    mar, = x.loc[x.currency.eq("JPY") & x.Date.eq("2026-03-10")].to_dict("records")
    assert mar["Event"].endswith("(Q4)") and mar["Time"] == "07:50"
    fin_jp = pd.concat([fin_jp, pd.DataFrame([mar, fxstreet(FX_DEC, "JP")])])
    pre_jp = pd.concat([pre_jp, pd.DataFrame([fxstreet(FX_NOV, "JP")])])
    second = pd.concat([second, pd.DataFrame([
        fxstreet(FX_DEC, "EMU", "Gross Domestic Product s.a. (QoQ)")])])
    cuts = [
        ("DE", pre_de, fin_de, "Final - Prelim"),
        ("EA", second, last, "Final - Revised"),
        ("EA", flash, second.loc[second.utc.ge("2014-09-01")], "Revised - Flash"),
        ("JP", pre_jp, fin_jp, "Final - Prelim"),
    ]
    for market, old, new, stage in cuts:
        zone = PAIRS[market][2]
        for b in new.sort_values("utc").to_dict("records"):
            # The old EA Final fell in the next calendar quarter after Revised.
            when = b["utc"].tz_convert(zone).tz_localize(None).to_period("Q")
            q = when - (2 if stage == "Final - Revised" else 1)
            earlier = old.loc[(old.utc < b["utc"]) & (old.utc >= b["utc"] - pd.Timedelta(days=60))]
            assert len(earlier) == 1 or (stage == "Final - Revised" and str(q) == "2006Q3")
            a = earlier.iloc[0].to_dict() if len(earlier) else None
            if a:
                assert a["utc"].tz_convert(zone).tz_localize(None).to_period("Q") - 1 == q
            row = pair(market, q, a, b, stage)
            if market == "JP":
                row["ff_joint_ca"] = b["utc"] in ca if b["source"] == FF else np.nan
            # Preserve each printed actual. A 'Previous' field is not generally
            # the preceding vintage. The exception is recorded, not overwritten.
            if a and b["source"] == FF and b["previous"] != a["actual"]:
                assert (market, str(q)) == ("DE", "2008Q3")
            yield row


def lagged(f, x):
    # AU and CA report the prior quarter alongside a new quarterly estimate.
    au = ff_series(f, "AUD", "GDP q/q")
    canada = x.loc[x.currency.eq("CAD") & x.Event.str.startswith("GDP (QoQ)")]
    aug, nov = [fxstreet(f"fxs_2026-{suffix}.json", "CA") for suffix in ("08-29", "12-01")]
    canada = pd.concat([canada, pd.DataFrame([aug, nov])])
    # Preserve the vendor disagreement without scoring a post-entry update.
    before = te("2026-11-30", "GDP Growth Rate QoQ", "te_live.json")
    after = te("2026-11-30", "GDP Growth Rate QoQ")
    assert before["snapshot"] < nov["utc"] < after["snapshot"] - pd.Timedelta(minutes=30)
    assert before["previous"] == nov["previous"] == aug["actual"] == .8
    assert after["previous"] == 1 and after["actual"] == nov["actual"]
    for market, group in [("AU_prior", au), ("CA_prior", canada)]:
        a = None
        for b in group.sort_values("utc").to_dict("records"):
            q = b["utc"].tz_localize(None).to_period("Q") - 1
            if a:
                assert a["utc"].tz_localize(None).to_period("Q") == q
            if market == "CA_prior":
                # Canada releases monthly industry GDP at the same time.
                assert (ff_series(f, "CAD", "GDP m/m").utc == b["utc"]).sum() == 1
            note = "FXStreet prior field not identified as revised" if b["source"].startswith("fxs_") else ""
            yield pair(market, q - 1, a, b, "Previous - last actual", note, lagged=True)
            a = b


def monthly(f, x):
    # Canadian advance GDP is a monthly activity release, not expenditure GDP.
    # Use one FF observation per reference month. The first archive's July 2023
    # labels repeat Jun twice, so leave that advance unclassified.
    ff = ff_series(f, "CAD", "GDP m/m")
    ff = ff[ff.utc.ge("2023-09-01")].copy()
    ff["reference"] = pd.period_range(start="2023-06", end="2026-09", freq="M")
    m = x.loc[x.currency.eq("CAD") & x.Event.str.startswith("GDP (MoM)")].copy()
    earlier = None
    for b in ff.to_dict("records"):
        q = b["reference"]
        # Releases Sep 2023 to Nov 2026 are required, including the months
        # with two releases or a slip from month-end to the next month's start.
        day = b["utc"].strftime("%Y-%m-%d")
        offset = b["utc"].tz_localize(None).to_period("M").ordinal - q.ordinal
        assert offset in (2, 3)
        both = m[m.Date.eq(day)]
        advance = None
        if len(both):
            this, = both[both.Event.str.endswith(f"({q.strftime('%b')})")].to_dict("records")
            assert this["utc"] == b["utc"] and this["actual"] == b["actual"]
            advance, = both[both.Event.str.endswith(f"({(q + 1).strftime('%b')})")].to_dict("records")
        elif day in ("2026-09-29", "2026-10-30", "2026-11-30"):
            advance = te(day, "GDP MoM Prel")
            assert advance["utc"] == b["utc"] and te(day, "GDP MoM")["actual"] == b["actual"]
        else:
            assert day in ("2026-07-31", "2026-08-28")
        yield pair("CA_month", q, earlier, b, "Monthly - advance")
        earlier = advance


def verify_vintages(z):
    """Append independent monthly checks, never eligibility based on later data."""
    y = pd.read_csv(LOCAL / "oecd.csv")
    assert (y.FREQ.eq("Q") & y.MEASURE.eq("B1GQ_Q") & y.UNIT_MEASURE.eq("XDC")
            & y.UNIT_MULT.eq(0)).all()
    y["quarter"] = pd.PeriodIndex(y.TIME_PERIOD, freq="Q")
    y["month"] = pd.PeriodIndex(y.EDITION.astype(str), freq="M")
    for market, territory in [("AU_prior", "AUS"), ("CA_prior", "CAN")]:
        g = y.loc[y.REF_AREA.eq(territory)].pivot(
            index="quarter", columns="month", values="OBS_VALUE").pct_change(fill_method=None) * 100
        for i, row in z[z.market.eq(market)].iterrows():
            q = pd.Period(row.reference, freq="Q")
            # First regular quarterly print is about two months after quarter-end.
            edition = (q + 1).asfreq("M", "end") + 3
            z.at[i, "oecd_check_month"] = str(edition)
            z.at[i, "oecd_revised_check"] = g.at[q, edition]
    return z


def ledger():
    f, x, ca, events = inputs()
    rows = [*direct(f, x, ca), *lagged(f, x), *monthly(f, x), *us_third(f, x, events)]
    z = pd.DataFrame(rows).sort_values(["market", "date"]).reset_index(drop=True)
    assert not z.duplicated(["market", "date"]).any()
    assert not z.duplicated(["market", "reference"]).any()
    assert z.date.dt.weekday.lt(5).all() and z.date.max() <= pd.Timestamp("2026-12-18")
    assert z.loc[z.skip.eq(""), ["prior", "revised", "revision_pp"]].notna().all().all()
    return verify_vintages(archive_crosscheck(z, x))


def archive_crosscheck(z, x):
    """Record secondary archive disagreements, without optimizing by quote outcome."""
    for key, ccy, label in [("AU_prior", "AUD", "GDP (QoQ)"), ("DE", "EUR", "German GDP (QoQ)"),
                            ("EA", "EUR", "GDP (QoQ)"), ("JP", "JPY", "GDP (QoQ)")]:
        check = x[x.currency.eq(ccy) & x.Event.str.startswith(label)]
        for i, r in z[z.market.eq(key) & z.release_source.eq(FF)].iterrows():
            day = check.loc[check.Date.eq(r.date.strftime("%Y-%m-%d"))]
            if day.empty:
                continue
            a = day.iloc[(day.utc - r.release_utc).abs().argmin()]
            z.at[i, "xau_clock_gap_min"] = (a.utc - r.release_utc).total_seconds() / 60
            z.at[i, "xau_actual_gap_pp"] = round(a.actual - r.current_actual, 1)
            if key == "AU_prior":
                z.at[i, "xau_previous_gap_pp"] = round(a.previous - r.revised, 1)
    # A named FF archive confirms the two 2008 upgrade clocks that differ in XAU.
    for path, stamp, ccy in [(SHARED / "calendar_final_gdp_q_q.csv", "2008-06-11", "JPY"),
                             (LOCAL / "gdp_q_q.csv", "2008-06-04", "AUD")]:
        named = pd.read_csv(path)
        row, = named.loc[named.DateTime.str.startswith(stamp) & named.Currency.eq(ccy)].itertuples()
        b, = z.loc[z.date.eq(stamp) & z.market.eq("JP" if ccy == "JPY" else "AU_prior")].itertuples()
        assert pd.Timestamp(row.DateTime) == b.release_utc
        assert num(row.Actual) == b.current_actual and num(row.Previous) == b.displayed_previous
    # Survey discrepancies affect descriptions of consensus, never a trade.
    # XAU's Japanese current-account releases were on separate dates in March.
    for date, key, ccy, ff_survey, xau_survey in [
        ("2024-03-11", "JP", "JPY", .3, -.1),
        ("2024-12-09", "JP", "JPY", .3, .2),
        ("2024-06-27", "US_AUD", "USD", 1.4, 1.3),
    ]:
        r, = z.loc[z.market.eq(key) & z.date.eq(date)].itertuples()
        other, = x.loc[x.currency.eq(ccy) & x.Date.eq(date) & x.Event.str.startswith("GDP (QoQ)")].itertuples()
        assert r.current_forecast == ff_survey and other.forecast == xau_survey
        assert xau_survey < r.current_actual == other.actual <= ff_survey
    for date in ["2024-03-08", "2026-03-09"]:
        month = pd.read_csv(SHARED / f"xau{date[:4]}.csv")
        release = month.loc[month["Cur."].eq("JPY") & month.Date.str.startswith(date[:7])
                            & month.Event.str.contains("Current Account"), "Date"]
        assert set(release) == {date}
    return z


def us_third(f, x, events):
    """US third vs second, declared separately in g10/us_protocol.md."""
    from hashlib import sha256
    assert sha256((OUT / "us_protocol.md").read_bytes()).hexdigest() == (
        "dfb407cee75434e4efbcc132f7c7e7485e35eef110405453e63a439b87d3858c")
    second = pd.read_csv(LOCAL / "prelim_gdp_q_q.csv")
    third = pd.read_csv(SHARED / "calendar_final_gdp_q_q.csv")
    names = {}
    for key, frame in [("Prelim", second), ("Final", third)]:
        rows = frame.loc[frame.Currency.eq("USD")]
        assert "annualized format" in rows.iloc[0].Detail
        assert "Advance, Preliminary, and Final" in rows.iloc[0].Detail
        names[key] = dict(zip(rows.DateTime.str[:10], rows.Actual.map(num), strict=True))
    reported = f.loc[f.currency.eq("USD") & f.label.isin(
        ["Advance GDP q/q", "Prelim GDP q/q", "Final GDP q/q"])].sort_values("utc")
    steps = []
    quarter = pd.Period("2006Q4")
    for b in reported.to_dict("records"):
        if b["label"] != "Final GDP q/q":
            steps.append(b)
            continue
        date = b["utc"].strftime("%F")
        assert b["actual"] == names["Final"][date]
        end = quarter.end_time.normalize()
        assert 75 <= (b["utc"].tz_localize(None).normalize() - end).days <= 116
        roles = [s["label"].split()[0] for s in steps]
        missing = ""
        if roles != ["Advance", "Prelim"]:
            assert (str(quarter), roles) in [("2018Q4", ["Advance"]), ("2025Q3", ["Prelim"])]
            missing = "US incomplete three-print sequence"
        a = steps[-1] if "Prelim" in roles else None
        if a:
            assert a["utc"].tz_convert("America/New_York").strftime("%H:%M") == "08:30"
            assert a["actual"] == names["Prelim"][a["utc"].strftime("%F")] == b["previous"]
        if not missing:
            assert steps[0]["utc"] < a["utc"] < b["utc"]
        # The old annual archive assigns 2.7% to 2008 Q1 real GDP. The two
        # named FF archives agree on 1.0%. FF separately identifies the 2.7%
        # price index. Both real-GDP readings imply a positive revision.
        if "2008-01-01" <= date < "2026-07-01":
            other, = x.loc[x.currency.eq("USD") & x.Date.eq(date)
                           & x.Event.str.startswith("GDP (QoQ)")].to_dict("records")
            assert other["utc"] == b["utc"]
            if date >= "2014-07-01":
                assert other["Event"].endswith(f"(Q{quarter.quarter})")
            if other["actual"] != b["actual"]:
                price, = f["actual"].loc[f.utc.eq(b["utc"]) & f.currency.eq("USD")
                                          & f.label.eq("Final GDP Price Index q/q")]
                assert date == "2008-06-26" and price == other["actual"] == 2.7 and b["actual"] == 1.
        if date == "2026-09-30":
            source = json.loads((SHARED / "fin_09-30.json").read_text())
            final, = (i for i in source["items"] if i["id"] == "capital:1184922")
            assert "實際GDP年化季率終值" in final["title"] and final["date"] == date
            assert (num(final["previous"]), num(final["actual"])) == (a["actual"], b["actual"])
        # Some mirrors stamp actual publication a minute or two after the
        # scheduled time. Keep every intervening US release before the entry.
        during = []
        for minute in range(1, 30):
            tick = b["utc"] + pd.Timedelta(minutes=minute)
            if (tick, "USD") in events:
                during.append(f"+{minute}m {events[tick, 'USD']}")
        for key in ("US_AUD", "US_CAD"):
            row = pair(key, quarter, a, b, "US third - second, annualized", missing)
            row["advance_utc"] = steps[0]["utc"] if "Advance" in roles else pd.NaT
            row["other_us"] = events.get((b["utc"], "USD"), "")
            row["us_before_entry"] = " | ".join(during)
            row["other_local"] = events.get((b["utc"], key[-3:]), "")
            yield row
        steps = []
        quarter += 1
    # The current third estimate was still ahead as at the cut.
    pending, = (e for e in json.loads((SHARED / FX_DEC).read_text())
                if e["country"] == "US" and e["name"] == "Gross Domestic Product Annualized")
    assert str(quarter) == "2026Q3" and [r["label"] for r in steps] == ["Advance GDP q/q", "Prelim GDP q/q"]
    assert pending["date_utc"] == "2026-12-23T13:30:00Z" and not pending["actual"]
    assert num(pending["previous"]) == steps[-1]["actual"] == 4.3
