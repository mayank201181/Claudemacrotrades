"""Rebuild the Asian inputs. All clocks are UTC. Does not evaluate a forecast.

Run after calendars.py. The historical PH supplement and bands are also shipped.
The rolling PIHPS release can change. In that event retain the frozen features and
category tables or provide the files matching inputs/asia_sources.csv locally.
"""
from __future__ import annotations

import calendar
import csv
import hashlib
import json
import re
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
import requests

from design import I, T, C, ASOF, offset, save

CACHE = C / "asia"
SOURCE = pd.read_csv(I / "asia_sources.csv").set_index("file")
FIELDS = "series period time_utc actual consensus vintage source".split()


def archive(name):
    """Accept only the receipt-matching version. Never silently refresh a release."""
    meta = SOURCE.loc[name]
    file = CACHE / name
    if not file.exists():
        response = requests.get(meta.url, timeout=120)
        response.raise_for_status()
        file.parent.mkdir(exist_ok=True, parents=True)
        if hashlib.sha256(response.content).hexdigest() != meta.sha256:
            raise ValueError(f"Source changed: {name}. Use the supplied frozen tables.")
        file.write_bytes(response.content)
    if hashlib.sha256(file.read_bytes()).hexdigest() != meta.sha256:
        raise ValueError(f"Digest mismatch for {name}")
    return file


def utc(stamp):
    stamp = pd.Timestamp(stamp)
    if stamp.tzinfo is None:
        raise ValueError("Timestamp missing timezone")
    return stamp.tz_convert("UTC")


def row(series, period, stamp, value, vintage, source):
    when = utc(stamp)
    assert when <= ASOF and np.isfinite(value), (series, period, when)
    return [series, str(period), when, float(value), np.nan, vintage, source]


def bsp():
    """Explicit attribution, two endpoints and identifiable month are mandatory."""
    hist = "phhead.csv"
    rows = {}
    months = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if i}
    with archive(hist).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            h = r["Headlines"].lower().strip()
            if not ("bsp" in h or "bangko sentral" in h) or "inflation" not in h:
                continue
            mo = re.search(r"\b(" + "|".join(months) + ")", h)
            band = re.search(r"(?<!\d)(\d(?:\.\d+)?)%?\s*(?:-|to)\s*(\d(?:\.\d+)?)%", h)
            if not mo or not band:
                continue
            d = pd.to_datetime(r["Date"], format="%m/%d/%Y")
            m = months[mo[1]]
            p = pd.Period(year=d.year - (m > d.month), month=m, freq="M")
            if abs((d - p.end_time.normalize()).days) > 12:
                raise ValueError((h, d, p))
            lo, hi = map(float, band.groups())
            assert hi > lo
            bound = d.tz_localize("Asia/Manila") + pd.Timedelta(days=1)
            rec = [str(p), str(d.date()), utc(bound), lo, hi, f"{hist} L{reader.line_num}", "bound"]
            if str(p) in rows:
                assert rows[str(p)][3:5] == rec[3:5], "Conflicting band"
            if str(p) not in rows or rows[str(p)][2] > rec[2]:
                rows[str(p)] = rec
    # Transcriptions from the dated documents in the manifest. Use the later
    # reprint's day-end for November 2026 (BSP's own announcement was 27 Nov).
    for p, issue, bound, lo, hi, src, vintage, term in [
        ("2019-10","2019-11-01","2019-11-01T00:30:48Z",.5,1.3,"bsp25_0.txt","first","0.5 percent to 1.3 percent"),
        ("2025-01","2025-01-31","2025-01-31T16:00:00Z",2.5,3.3,"bsp4_0.txt","bound","2.5%-3.3%"),
        ("2026-11","2026-11-28","2026-11-28T16:00:00Z",7.2,8.2,"bsp10_3.txt","bound","7.2%-8.2%"),
    ]:
        assert term in archive(src).read_text()
        rows[p] = [p, issue, utc(bound), lo, hi, src, vintage]
    d = pd.DataFrame(rows.values(), columns="period issue time_utc low high source vintage".split())
    d["midpoint"] = ((d.low + d.high) / 2).round(3)
    d = d.sort_values("period")
    save(d, I / "asia_bsp.csv")
    return [row("ph_mid", r.period, r.time_utc, r.midpoint, r.vintage,
                "BSP " + r.source) for r in d.itertuples()]


def ph_supplement():
    """Keep unverified minutes out of intraday analysis and unverified polls blank."""
    rows = []
    for p, date, stamp, provider in [
        ("07", "08-05", "10-28", "PSA+Daily Tribune"),
        ("09", "10-06", "10-28", "PSA+Context"),
        ("10", "11-05", "11-05", "PSA release day"),
        ("11", "12-04", "12-04", "PSA release day"),
    ]:
        a = pd.read_csv(archive("psa_2026-" + stamp + ".csv"))
        matched = a[(a.area == "national") & (a.series == "all") & (a.date == "2026-" + p + "-01")]
        assert len(matched) == 1
        rows.append(["ph", "2026-"+p, "2026-"+date+"T15:59:00Z", matched.yoy.iloc[0],
                     np.nan, provider, 0])
    save(pd.DataFrame(rows, columns="release period time_utc actual consensus source market_ok".split()),
         I / "asia_ph.csv")


def jp_inputs(events):
    """Exclude weekends and Japanese national holidays, measured on civil dates."""
    cal = holidays.Japan(years=range(2006, 2028))
    days = {}
    out, audit = [], []
    for p in pd.period_range("2006-01","2026-11",freq="M"):
        count = sum(d.weekday() < 5 and d.date() not in cal
                    for d in pd.date_range(p.start_time, p.end_time))
        days[p] = count
        if p.year >= 2007:
            when = (p.end_time.normalize() + pd.Timedelta(days=1)).tz_localize("Asia/Tokyo")
            out.append(row("jp_days",p,when,count-days[p-12],"bound","JP national holiday calendar 0.110"))
            audit.append([str(p), count, days[p-12], count-days[p-12],
                          int(p.month == 1) if p.year >= 2018 else None])
    save(pd.DataFrame(audit,columns=["period","working_days","year_ago_days","delta",
                                     "regular_rotation_calendar_from_2018"]),T/"asia_workdays.csv")
    # MHLW TL sheet. All industries, 30+ employees. Select the second table
    # (annual % changes), never the level in the first table.
    a = pd.read_excel(archive("jp_sched.xls"), sheet_name="TL",header=None)
    assert "Scheduled cash earnings" in a.iloc[0,5] and "30 or more" in a.iloc[1,5]
    clocks = events[events.release.eq("jp")].set_index("period")
    for r in a.tail(74).itertuples(index=False,name=None):
        if not isinstance(r[0],(int,float)) or not 2007 <= r[0] <= 2025:
            continue
        for m in range(1,13):
            p = f"{int(r[0])}-{m:02d}"
            v = pd.to_numeric(r[m+7],errors="coerce")
            if pd.isna(v) or p not in clocks.index:
                continue
            stamp = utc(clocks.at[p,"time_utc"]) + pd.Timedelta(days=1)
            out.append(row("jp_sched",offset(p,1),stamp,v,"revised","MHLW 30+ revised TL prior month"))
    assert "281,167" in archive("jp1_2.txt").read_text()
    # All establishments, unlike TL. Do not append this to the revised sample.
    out.append(row("jp_sched","2026-11","2026-12-09T15:00Z",3.7,"bound","MHLW Oct preliminary, all 5+"))
    assert "104万9991円" in archive("jp6_1.txt").read_text()
    out.append(row("jp_keidanren","2026-11","2026-12-26T15:00Z",4.49,"bound",
                   "Keidanren winter settlements, 170 firms; not actual payroll"))
    return out


def cn_inputs(indicators):
    """Condition on actual official PMI clock. Reject a known January backfill."""
    clocks = indicators[indicators.series.eq("nbs")].set_index("period")
    d = pd.read_excel(archive("china.xlsx"),usecols=["date","PMI","PMI:新订单"])
    records = [(r[0].strftime("%Y-%m"),r[1],r[2],"china.xlsx")
               for r in d.itertuples(index=False,name=None)]
    sub = pd.read_csv(archive("cnkey8_0.txt"))
    records += [(r.observation_date[:7],np.nan,r.pmi_new_orders,"cnkey8_0.txt")
                for r in sub.itertuples()]
    out, checks = [], []
    for p, headline, value, src in records:
        if p not in clocks.index:
            continue
        stamp = utc(clocks.at[p,"time_utc"])
        first = clocks.at[p,"actual"]
        reason = ""
        if src == "china.xlsx" and p.endswith("-01"):
            reason = "January may be filled from February"
        elif np.isfinite(headline) and abs(headline-first) > .001:
            reason = "NBS headline mismatch"
        elif pd.isna(first) or not bool(clocks.at[p,"market_ok"]):
            reason = "No confirmed NBS print clock"
        checks.append([p,stamp,src,headline,first,value,reason])
        if not reason:
            out.append(row("cn_orders",p,stamp + pd.Timedelta(minutes=5),value,
                           "revised","NBS component, historical table "+src))
    save(pd.DataFrame(checks,columns="period nbs_utc file source_headline calendar_headline orders excluded".split()),
         T/"asia_orders.csv")
    assert "新订单指数持平于49.4%" in archive("new_china8_0.txt").read_text()
    out.append(row("cn_orders","2026-11","2026-11-30T16:00Z",49.4,"bound","NBS 30 Nov report via dated news"))
    return out


def prices(name):
    """Source-specific panel of publication dates, comparable items and prices."""
    if name == "price.parquet":
        import pyarrow.parquet as pq
        a = pq.read_table(archive(name), filters=[("tier","=",1),("region_id","=","0"),
                                                 ("withdrawn","=",False)]).to_pandas()
        b = pd.read_parquet(archive("dim_commodity.parquet"))
        assert b[(b.tier == 1) & (b.category_id == "cat_1")].name.str.startswith("Beras").all()
        codes = a.commodity_id.str[4:].astype(int)
        a["basket"] = np.select([codes.between(1,6),codes.between(11,16)],
                                ["rice","vegetables"],default="")
        a["line"] = a.commodity_id
        a["price"] = a.price_idr
    elif name == "fruit.csv" or name.startswith("v_kr"):
        a = pd.read_csv(archive(name))
        a = a[(a.cls_code == 1) & (a.cat_code == 200)].copy()
        a["basket"] = "vegetables"
        a["line"] = a[["cat_code","item_code","kind_code","rank_code","unit"]].astype(str).agg("|".join,axis=1)
    elif name == "ph_week.csv":
        a = pd.read_csv(archive(name)).rename(columns={"week_end":"date","weekly_average_price":"price"})
        pork = a.commodity_normalized.str.startswith("Pork") & ~a.commodity_normalized.str.contains("Imported")
        rice = a.category_raw.eq("LOCAL COMMERCIAL RICE") & a.commodity_normalized.isin(
            ["Premium","Regular Milled","Well Milled"])
        veg = a.category_raw.isin(["HIGHLAND VEGETABLES","LOWLAND VEGETABLES"])
        a["basket"] = np.select([rice, pork, veg], ["rice","pork","vegetables"], default="")
        a["line"] = a.series_key
    else:
        a = pd.read_csv(archive(name)).rename(columns={"price_prevailing":"price"})
        # Ignore old reports uploaded in later months & breaks in expected URLs.
        pub = a.source_url.str.extract(r"uploads/(\d{4}/\d{2})")[0].str.replace("/","-")
        a = a[pub <= a.date.str[:7]].copy()
        a["basket"] = np.select([a.commodity_group.eq("Rice"),a.commodity.str.startswith("Pork"),
                                 a.commodity_group.eq("Vegetables") & ~a.commodity.str.contains("Corn")],
                                ["rice","pork","vegetables"],default="")
        a["line"] = a.commodity + "|" + a.unit
    a.date = pd.to_datetime(a.date)
    a = a[(a.date.dt.day <= 21) & (a.price > 0) & a.basket.ne("")].copy()
    if a.duplicated(["date","line"]).any():
        raise ValueError("Duplicate dated line in " + name)
    return a


def changes(a, min_count):
    """Close the sample on day 21. Compare like-for-like monthly means only."""
    g = a.groupby([a.date.dt.to_period("M"),"basket","line"]).price.agg(["mean","count"])
    g = g[g["count"] >= min_count].reset_index()
    prev = g.copy()
    prev["date"] += 1
    together = g.merge(prev,on=["date","basket","line"],suffixes=("_now","_prev"),validate="one_to_one")
    together["change"] = 100 * (together.mean_now / together.mean_prev - 1)
    return together.groupby(["date","basket"]).change.agg(["median","size"]).reset_index()


def food_inputs():
    out, categories = [], []
    for country, filename, minimum, start, end, vintage in [
        ("id","price.parquet",5,"2018-02","2026-12","revised"),
        ("ph","ph_week.csv",2,"2024-02","2025-08","revised"),
        ("ph","ph_daily.csv",5,"2025-09","2026-12","revised"),
        ("kr","fruit.csv",5,"2025-11","2026-12","revised"),
    ] + [(name[2:4],name,5,name[5:12],name[5:12],"bound")
         for name in SOURCE.index if name.startswith("v_")]:
        a = prices(filename)
        for m, frame in changes(a,minimum).groupby("date"):
            p = str(m)
            if not start <= p <= end:
                continue
            # Five full days of buffer after the day-21 observation cutoff
            # on backfills. This does not establish the historical issue clock.
            zone = {"kr":"Asia/Seoul","ph":"Asia/Manila","id":"Asia/Jakarta"}[country]
            stamp = utc(pd.Timestamp(p+"-27").tz_localize(zone))
            snapshot = utc(SOURCE.at[filename,"dated"])
            if vintage == "bound" or p == "2026-12":
                stamp = snapshot
            if stamp > ASOF:
                continue
            for _, r in frame.iterrows():
                categories.append([country,p,stamp,filename,vintage,r.basket,r["size"],r["median"]])
            suffix = "_first" if vintage == "bound" else ""
            out.append(row(country + "_food" + suffix, p, stamp, frame["median"].mean(),
                           vintage, filename + "; days 1-21; mean of matched category medians"))
    save(pd.DataFrame(categories,columns="country period time_utc file vintage group matched_lines mom_pct".split()),
         T/"asia_food.csv")
    return out


def energy_inputs():
    rows = []
    # Opinet overlap starts on 17 November. No extrapolation to earlier dates.
    op = {r["date"]:r["avg"]["전국"] for r in json.loads(archive("oil.json").read_text())["history"]}
    changes = {}
    for code in ("B027","D047"):
        a,b = [np.mean([op[f"2026-{m}-{d}"][code] for d in range(17,25)]) for m in (11,12)]
        changes[code] = 100 * (b/a - 1)
    for suffix in ("","_first"):
        rows.append(row("kr_pump"+suffix,"2026-12",SOURCE.at["oil.json","dated"],
                        np.mean(list(changes.values())),"bound","Opinet national gasoline and diesel, 17-24"))
    # Event sign, not an assumed CPI weight. No code for a month without a release.
    policy = [
        ("th",-1,"thailand-diesel","0.70","B7 and B20 cut by 0.70 baht/l on 12 Dec"),
        ("id",0,"indonesia-subsidized","12月31日","subsidised fuel price frozen through 31 Dec"),
        ("ph",0,"philippines-eo-132","132","LPG and kerosene excise suspension renewed, no new cut"),
    ]
    for cc,v,prefix,marker,desc in policy:
        name, = [x for x in SOURCE.index if x.startswith(prefix)]
        assert marker in archive(name).read_text()
        rows.append(row(cc+"_policy","2026-12",SOURCE.at[name,"dated"],v,"bound",desc))
    return rows


def build():
    events = pd.read_csv(I/"events.csv")
    indicators = pd.read_csv(I/"indicators.csv")
    ph_supplement()
    rows = bsp() + jp_inputs(events) + cn_inputs(indicators) + food_inputs() + energy_inputs()
    panel = pd.DataFrame(rows,columns=FIELDS).sort_values(["series","period"])
    assert not panel.duplicated(["series","period"]).any()
    save(panel,I/"asia_features.csv")


if __name__ == "__main__":
    build()
