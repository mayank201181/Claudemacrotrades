"""Rebuild the Asian inputs. All clocks are UTC. Does not evaluate a forecast.

Run after calendars.py. The historical PH supplement and bands are also shipped.
PIHPS is a rolling release. The default uses the frozen, pre-aggregation
line sums and counts. --extract-pihps verifies and reconstructs these from the
original Parquet receipts (requires pyarrow, or the frozen Parquet files if
the release has since changed).
"""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

import holidays
import numpy as np
import pandas as pd
import requests
from urllib3.util.retry import Retry

from design import I, T, C, ASOF, offset, save

# Keep the receipt hash binding across retries of transient mirror errors.
HTTP = requests.Session()
HTTP.mount("https://", requests.adapters.HTTPAdapter(max_retries=Retry(
    total=3, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET"}))))
CACHE = C / "asia"
SOURCE = pd.read_csv(I / "asia_sources.csv").set_index("file")
FIELDS = "series period time_utc actual consensus vintage source".split()


def archive(name):
    """Accept only the receipt-matching version. Never silently refresh a release."""
    meta = SOURCE.loc[name]
    file = CACHE / name
    if not file.exists():
        if name == "kr_kamis20.csv":
            pointer = archive("kr_kamis.lfs").read_text().splitlines()
            item = {"oid": pointer[1].split(":")[1], "size": int(pointer[2].split()[-1])}
            assert item["oid"] == meta.sha256
            mime = "application/vnd.git-lfs+json"
            batch = requests.post(
                "https://github.com/EazyNick/KAMIS.git/info/lfs/objects/batch",
                headers={"Accept": mime, "Content-Type": mime},
                json={"operation": "download", "transfers": ["basic"], "objects": [item]},
                timeout=40)
            batch.raise_for_status()
            url = batch.json()["objects"][0]["actions"]["download"]["href"]
            assert urlparse(url).hostname == "github-cloud.githubusercontent.com"
            response = HTTP.get(url, timeout=180)
        else:
            response = HTTP.get(meta.url, timeout=120)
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
    # These articles date the range and an independent BusinessWorld median
    # together. Keep the frozen main poll hierarchy for all benchmarks.
    news = pd.read_csv(archive("phnews.csv")).set_index("article_id")
    polls = []
    for date, ident, p, n, survey, lo, hi in [
        ("2024-06-03",4564,"2024-05",16,4.0,3.7,4.5),
        ("2024-07-01",10729,"2024-06",14,3.9,3.4,4.2)]:
        art = news.loc[ident]
        assert art.date == date and "bworldonline.com" in art.link
        text = " ".join(art.article.split())
        assert f"{n} analysts yielded a median estimate of {survey:g}%" in text
        assert f"{lo}-{hi}% forecast of the Bangko Sentral" in text
        stamp = utc(pd.Timestamp(date, tz="Asia/Manila") + pd.Timedelta(days=1))
        rows[p] = [p,date,stamp,lo,hi,f"phnews.csv article {ident}","bound"]
        polls.append([p,stamp,n,survey,lo,hi,ident,art.link])
    save(pd.DataFrame(polls,columns="period time_utc respondents median low high article url".split()),
         T/"asia_ph_polls.csv")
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
    # All establishments, 5+ employees. Use publication-day bounds on
    # contemporaneous reports. Never overwrite a 30+ historical observation.
    periods = {r[1] for r in out if r[0]=="jp_sched"}
    for p, stamp, val, src, locator in [
        ("2021-09","2021-11-09",0.1,"nikkei_2021-11-09-09-20-02.csv","所定内給与は0.1%増"),
        ("2021-11","2022-01-07",0.3,"jp40_2.txt","所定内給与は0.3%増"),
        ("2021-12","2022-02-08",0.2,"jp40_1.txt","所定内給与は0.2%増"),
        ("2022-01","2022-03-08",0.4,"jp40_3.txt","所定内給与は0.4%増"),
        ("2026-02","2026-04-09",3.3,"jp39_3.txt","所定内給与も前年比+3.3%"),
        ("2026-09","2026-11-07",3.7,"jp1_0.txt","所定内給与 | **＋3.7％**"),
        ("2026-10","2026-12-09",3.7,"jp1_2.txt","281,167 円（3.7％増）"),
    ]:
        assert locator in archive(src).read_text()
        when = pd.Timestamp(stamp,tz="Asia/Tokyo") + pd.Timedelta(days=1)
        assert utc(clocks.at[p,"time_utc"]) < utc(when)
        dest = offset(p,1)
        first = row("jp_sched_first",dest,when,val,"bound","MHLW preliminary 5+, prior month "+src)
        out.append(first)
        if dest not in periods:
            out.append(["jp_sched",*first[1:]])
    for p, stamp, val, src, locator, n in [
        ("2021-11","2021-12-22T15:00Z",-5.16,"nikkei_2021-12-22-17-20-03.csv","前年比5.16%減の82万955円",164),
        ("2026-11","2026-12-26T15:00Z",4.49,"jp6_1.txt","104万9991円で前年比4.49%",170)]:
        assert locator in archive(src).read_text()
        out.append(row("jp_keidanren",p,stamp,val,"bound",
                       f"Keidanren winter settlements, {n} firms, no payroll timing"))
    return out


def archived_orders():
    """NBS table 1. Its three leading numeric columns are PMI, output, orders."""
    a = pd.read_excel(archive("china.xlsx"),usecols=["date","PMI","PMI:新订单"])
    records = [(r[0].strftime("%Y-%m"),r[1],r[2],"china.xlsx")
               for r in a.itertuples(index=False,name=None)]
    for filename in ["nbs3_78.txt","nbs1_5.txt","nbs3_76.txt","nbs3_77.txt","nbs1_8.txt","nbs1_3.txt"]:
        text = archive(filename).read_text()
        if filename == "nbs1_5.txt":
            pattern = r"^(20\d\d)年(\d+)月\n([\d.]+)\n([\d.]+)\n([\d.]+)"
            lines = re.findall(pattern,text,re.M)[:13]
        else:
            data = [s for s in text.splitlines() if re.match(r"^\| 20\d\d年",s)]
            lines = []
            for s in data[:13]:
                cells = [k.strip() for k in s.split("|")]
                if "" in cells[2:5]:
                    continue
                yr, mo = re.fullmatch(r"(\d+)年(\d+)月",cells[1]).groups()
                lines.append([yr,mo,*cells[2:5]])
        assert len(lines) in (9,13), filename
        for y, m, headline, _, orders in lines:
            records.append((f"{y}-{int(m):02d}",float(headline),float(orders),filename))
    # The 2024-06 issue subset checks against the contemporaneous series where
    # it overlaps. Later vintages in this file put OUTPUT in the orders column.
    sub = pd.read_csv(archive("cnkey8_0.txt"))
    records += [(r.observation_date[:7],np.nan,r.pmi_new_orders,"cnkey8_0.txt")
                for r in sub.itertuples() if "/202406/" in r.source_page]
    return records


def cn_inputs(indicators):
    """Keep contemporary news and later transcriptions distinct."""
    clocks = indicators[indicators.series.eq("nbs")].set_index("period")
    out, checks, full = [], [], {}
    for p, headline, value, src in archived_orders():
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
        elif p in full:
            reason = "Duplicate report"
            assert abs(full[p][3] - value) < .001, p
        checks.append([p,stamp,src,headline,first,value,reason])
        if not reason:
            full[p] = row("cn_orders",p,stamp + pd.Timedelta(minutes=5),value,
                          "revised","NBS component, historical table "+src)
    save(pd.DataFrame(checks,columns="period nbs_utc file source_headline calendar_headline orders excluded".split()),
         T/"asia_orders.csv")

    # Local news times in China. A date without a minute is bounded by the
    # start of the following local day and may miss a same-day private release.
    news = pd.read_csv(I/"asia_cn_news.csv",keep_default_na=False)
    for r in news.itertuples():
        p = r.period
        body = archive(r.file).read_text()
        assert r.locator in body
        if r.time_local:
            assert r.time_local[:5] in body
            stamp = pd.Timestamp(f"{r.date_local} {r.time_local}",tz="Asia/Shanghai")
            kind = "first"
        else:
            stamp = pd.Timestamp(r.date_local,tz="Asia/Shanghai") + pd.Timedelta(days=1)
            kind = "bound"
        assert utc(clocks.at[p,"time_utc"]) <= utc(stamp)
        v = row("cn_orders_first",p,stamp,r.orders,kind,"Manufacturing orders "+r.file)
        out.append(v)
        if p in full:
            assert abs(full[p][3] - r.orders) < .001, (p,full[p][3],r.orders)
        else:
            full[p] = ["cn_orders",*v[1:]]
    return out + list(full.values())


def epmi():
    """Only contemporary reports are eligible. No interpolation across months."""
    out = []
    for month, value, filename in [("05",52.9,"epmi_7.txt"),("08",47.8,"epmi_33.txt"),
                                    ("11",50.6,"epmi_32.txt")]:
        body = archive(filename).read_text()
        assert str(value) in body and "EPMI" in body
        stamp = pd.Timestamp(SOURCE.at[filename,"dated"],tz="Asia/Shanghai") + pd.Timedelta(days=1)
        out.append(row("cn_epmi","2026-"+month,stamp,value,"bound","Reported EPMI "+filename))
    d = pd.read_excel(archive("cn_epmi_hist.xlsx"),sheet_name=0)
    assert "EPMI" in d.columns[1]
    gaps = pd.DataFrame({"period":pd.to_datetime(d.iloc[2:,0]).dt.strftime("%Y-%m"),
                         "epmi":pd.to_numeric(d.iloc[2:,1]),
                         "reason":"No publication clock in cn_epmi_hist.xlsx"})
    save(gaps.sort_values("period"),T/"asia_epmi_excluded.csv")
    return out


def prices(name, initial=False):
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
        # Restore the earliest observed December quote from each sequence
        # of revisions. November is a historical base in this source.
        if initial:
            a = a[pd.to_datetime(a.date).ge("2026-11-01")].copy()
            assert a.first_seen.max() < pd.Timestamp("2026-12-26")
            assert "timezone.utc" in archive("id_cli.py.txt").read_text()
            revisions = pd.read_parquet(archive("price_revision.parquet"))
            revisions = revisions[(revisions.tier==1) & (revisions.region_id=="0")]
            keys = ["date","commodity_id"]
            old = revisions.sort_values("revised_seen").drop_duplicates(keys)
            a = a.merge(old[keys+["old_price"]],on=keys,how="left",validate="one_to_one")
            a["price"] = a.old_price.fillna(a.price)
    elif name == "kr_kamis20.csv":
        a = pd.read_csv(archive(name), low_memory=False)
        a = a[(a.price_type == "retail") & (a.region == "평균") &
              (a.category_code.eq(200) | a.item_code.eq(111))].copy()
        a["basket"] = np.where(a.item_code.eq(111),"rice","vegetables")
        a["date"] = a.observed_date
        rice = a.loc[a.item_code.eq(111), ["date","kind_code","rank_code","variety","price_krw"]].copy()
        rice["in_window"] = ((rice.date >= "2006-12-01") & (rice.date < "2026-10-01") &
                             (pd.to_datetime(rice.date).dt.day <= 21))
        save(rice,T/"asia_kr_rice.csv")
        # The last archive day is 14 October. No partial October levels.
        a = a[a.date < "2026-10-01"].copy()
        a["price"] = a.price_krw
        a["line"] = a[["item_code","kind_code","rank_code","variety"]].astype(str).agg("|".join,axis=1)
    elif name == "th_pig_long.csv":
        a = pd.read_csv(archive(name))
        a = a[a.source.eq("text")].copy()
        a["basket"] = "live pig"
        a["line"] = a.region
        a["price"] = a.mid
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


def price_summary(a):
    """Close the sample on day 21, keeping line-item sums and observation counts."""
    return a.groupby([a.date.dt.to_period("M"),"basket","line"]).price.agg(["sum","count"]).reset_index()


def quote_history(panel):
    """Audit daily PIHPS source revisions independently of basket formation."""
    history = panel[["date", "line", "basket", "price", "price_idr", "first_seen"]].copy()
    history = history.rename(columns={"price": "first_idr", "price_idr": "latest_idr",
                                      "first_seen": "first_seen_utc"})
    history["first_seen_utc"] = pd.to_datetime(history.first_seen_utc, utc=True)
    edits = pd.read_parquet(archive("price_revision.parquet"))
    edits = edits[(edits.tier == 1) & (edits.region_id == "0")].copy()
    edits["date"] = pd.to_datetime(edits.date)
    edits["revised_seen"] = pd.to_datetime(edits.revised_seen, utc=True)
    edits = edits.rename(columns={"commodity_id": "line"})
    edits = edits.merge(history[["date", "line"]], on=["date", "line"], validate="many_to_one")
    edits = edits.sort_values(["date", "line", "revised_seen"])
    grouped = edits.groupby(["date", "line"])
    changes = grouped.agg(revisions=("revised_seen", "size"), first_change_utc=("revised_seen", "min"),
                          last_change_utc=("revised_seen", "max"), last_idr=("new_price", "last"))
    history = history.join(changes, on=["date", "line"], validate="one_to_one")
    history["revisions"] = history.revisions.fillna(0).astype(int)
    assert history.last_idr.fillna(history.first_idr).eq(history.latest_idr).all()
    assert history.first_seen_utc.max() <= utc(SOURCE.at["price.parquet", "dated"])
    assert history.last_change_utc.max() <= utc(SOURCE.at["price_revision.parquet", "dated"])
    history["changed"] = (history.first_idr != history.latest_idr).astype(int)
    save(history.drop(columns="last_idr").sort_values(["date", "line"]), T / "asia_id_revisions.csv")


def extract_pihps():
    """Preserve the rolling release before any change or median calculation."""
    parts = []
    for initial in (False,True):
        panel = prices("price.parquet", initial=initial)
        if initial:
            quote_history(panel)
        summary = price_summary(panel)
        summary["vintage"] = "bound" if initial else "revised"
        parts.append(summary)
    save(pd.concat(parts,ignore_index=True),I/"asia_id_lines.csv")


def changes(g, min_count):
    """Use the same published lines in each month's price comparison."""
    g = g.copy()
    g["mean"] = g["sum"] / g["count"]
    g = g[g["count"] >= min_count].reset_index(drop=True)
    prev = g.copy()
    prev["date"] += 1
    together = g.merge(prev,on=["date","basket","line"],suffixes=("_now","_prev"),validate="one_to_one")
    together["change"] = 100 * (together.mean_now / together.mean_prev - 1)
    return together.groupby(["date","basket"]).change.agg(["median","size"]).reset_index()


def food_inputs():
    out, categories = [], []
    for country, filename, minimum, start, end, vintage in [
        ("id","price.parquet",5,"2018-02","2026-12","revised"),
        ("id","price.parquet",5,"2026-12","2026-12","bound"),
        ("ph","ph_week.csv",2,"2024-02","2025-08","revised"),
        ("ph","ph_daily.csv",5,"2025-09","2026-12","revised"),
        ("th","th_pig_long.csv",2,"2018-02","2026-12","revised"),
        ("kr","kr_kamis20.csv",5,"2007-01","2025-10","revised"),
        ("kr","fruit.csv",5,"2025-11","2026-12","revised"),
    ] + [(name[2:4],name,5,name[5:12],name[5:12],"bound")
         for name in SOURCE.index if name.startswith("v_")]:
        if country == "id":
            summary = pd.read_csv(I/"asia_id_lines.csv")
            summary = summary[summary.vintage.eq(vintage)].drop(columns="vintage")
            summary["date"] = pd.PeriodIndex(summary.date,freq="M")
        elif filename == "kr_kamis20.csv":
            summary = price_summary(prices(filename))
            rice = summary[summary.basket.eq("rice")].copy()
        elif filename == "fruit.csv":
            summary = pd.concat([price_summary(prices(filename)),rice],ignore_index=True)
        else:
            summary = price_summary(prices(filename))
        for m, frame in changes(summary,minimum).groupby("date"):
            p = str(m)
            if not start <= p <= end:
                continue
            # Five full days of buffer after the day-21 observation cutoff
            # on backfills. This does not establish the historical issue clock.
            zone = {"th":"Asia/Bangkok","kr":"Asia/Seoul","ph":"Asia/Manila","id":"Asia/Jakarta"}[country]
            stamp = utc(pd.Timestamp(p+"-27").tz_localize(zone))
            snapshot = utc(SOURCE.at[filename,"dated"])
            if vintage == "bound" or p == "2026-12":
                stamp = snapshot
                if country == "id" and vintage == "bound":
                    stamp = max(stamp, utc(SOURCE.at["price_revision.parquet","dated"]))
            if stamp > ASOF:
                continue
            sources = []
            for _, r in frame.iterrows():
                f = "kr_kamis20.csv" if country=="kr" and r.basket=="rice" else filename
                sources.append(f)
                categories.append([country,p,stamp,f,vintage,r.basket,r["size"],r["median"]])
            suffix = "_first" if vintage == "bound" else ""
            out.append(row(country + "_food" + suffix, p, stamp, frame["median"].mean(),
                           vintage, "+".join(sorted(set(sources))) +
                           "; days 1-21; mean of matched category medians"))
    save(pd.DataFrame(categories,columns="country period time_utc file vintage group matched_lines mom_pct".split()),
         T/"asia_food.csv")
    return out


def pumps():
    """Posted retail price levels. The day cut is independent of CPI outcomes."""
    rows, audit = [], []
    daily = pd.read_excel(archive("oil_kr_hist.xlsx"),sheet_name="Sheet2",
                          usecols=["part_dt","gasoline_price"]).set_index("part_dt")
    assert daily.index.is_unique
    daily = daily[daily.index.day.isin(range(17,25))]
    levels = daily.resample("MS").mean().where(daily.resample("MS").count().ge(7))
    growth = 100 * (levels / levels.shift(1) - 1)
    for dt, v in growth.dropna().itertuples():
        p = dt.strftime("%Y-%m")
        stamp = utc(pd.Timestamp(p+"-27").tz_localize("Asia/Seoul"))
        rows.append(row("kr_pump",p,stamp,v,"revised","National Korean gasoline, days 17-24"))
        audit.append(["kr",p,stamp,"gasoline",levels.at[dt,"gasoline_price"],v,"oil_kr_hist.xlsx"])
    posted = pd.read_csv(archive("th_pump.csv"))[["Date","Diesel_B7","95"]]
    posted = posted.rename(columns={"Diesel_B7":"diesel_b7","95":"gasohol95"})
    dates = [x[:-4]+str(int(x[-4:])-543) for x in posted.pop("Date")]
    posted.index = pd.to_datetime(dates,format="%d/%m/%Y")
    # The supplier documents a shifted column and an earlier quality break.
    assert "2562-06-07" in archive("th_prep.txt").read_text()
    posted.loc["2019-06-07","gasohol95"] = 27.35
    daily = posted.sort_index().loc["2017-05-09":].resample("D").ffill()
    full = daily.loc["2017-06-01":"2022-02-28"]
    check = full.groupby(full.index.strftime("%Y-%m")).mean()
    eppo = pd.read_csv(archive("eppo_retail_monthly.csv"),index_col="month")
    assert (check - eppo.loc[check.index,check.columns]).abs().max().max() < .5
    now = pd.read_csv(archive("eppo_retail_daily.csv"),parse_dates=["date"],index_col="date")
    now = now.loc[now.brand.eq("ptt"),check.columns].sort_index()
    now = now.reindex(pd.date_range(now.index.min(),"2026-12-21")).ffill().loc["2026-11-01":]
    for filename, d in [("th_pump.csv",full),("eppo_retail_daily.csv",now)]:
        levels = d[d.index.day <= 21].resample("MS").mean()
        growth = 100 * (levels / levels.shift(1) - 1)
        for dt, v in growth.dropna().iterrows():
            p = dt.strftime("%Y-%m")
            stamp = utc(pd.Timestamp(p+"-27").tz_localize("Asia/Bangkok"))
            if p == "2026-12":
                stamp = utc(SOURCE.at[filename,"dated"])
            rows.append(row("th_pump",p,stamp,v.mean(),"revised",
                            "Thai retail B7 and gasohol 95, days 1-21"))
            for fuel, change in v.items():
                audit.append(["th",p,stamp,fuel,levels.at[dt,fuel],change,filename])
    return rows, audit


def energy_inputs():
    rows, audit = pumps()
    # Opinet overlap starts on 17 November. No extrapolation to earlier dates.
    op = {r["date"]:r["avg"]["전국"] for r in json.loads(archive("oil.json").read_text())["history"]}
    changes = {}
    for code in ("B027","D047"):
        a,b = [np.mean([op[f"2026-{m}-{d}"][code] for d in range(17,25)]) for m in (11,12)]
        changes[code] = 100 * (b/a - 1)
        audit.append(["kr","2026-12",utc(SOURCE.at["oil.json","dated"]),code,b,changes[code],"oil.json"])
    save(pd.DataFrame(audit,columns="country period time_utc fuel local_per_litre mom_pct file".split()),
         T/"asia_pump.csv")
    for suffix in ("","_first"):
        rows.append(row("kr_pump"+suffix,"2026-12",SOURCE.at["oil.json","dated"],
                        np.mean(list(changes.values())),"bound","Opinet national gasoline and diesel, 17-24"))
    # Event sign, not an assumed CPI weight. No code for a month without a release.
    assert "60원" in archive("krpol5_12.txt").read_text()
    assert "1,724원" in archive("krpol2_18.txt").read_text()
    policy = [
        ("th",-1,"thailand-diesel","0.70","B7 and B20 cut by 0.70 baht/l on 12 Dec"),
        ("id",0,"indonesia-subsidized","12月31日","subsidised fuel price frozen through 31 Dec"),
        ("ph",0,"philippines-eo-132","132","LPG and kerosene excise suspension renewed, no new cut"),
    ]
    caps = pd.read_csv(I/"asia_kr_caps.csv")
    for rec in caps.itertuples():
        text = archive(rec.file).read_text().replace(",", "")
        assert str(rec.gasoline_krw_l) in text and str(rec.diesel_krw_l) in text
        assert utc(pd.Timestamp(rec.effective_kst,tz="Asia/Seoul")) <= utc(rec.bound_utc)
    for p, group in caps.groupby("period"):
        last = group.iloc[-1]
        move = np.sign(group.decision.sum())
        desc = {"2026-06": "Supply cap cut KRW150/l 27 Jun",
                "2026-12": "Supply cap cut KRW60/l 12 Dec, held 24 Dec"}.get(p, "Supply cap held")
        assert bool(move == -1) == ("cut" in desc)
        rows.append(row("kr_policy",p,last.bound_utc,move,"bound",
                        f"{desc} at {last.gasoline_krw_l} gasoline and {last.diesel_krw_l} diesel KRW/l"))
    for cc,v,prefix,marker,desc in policy:
        name, = [x for x in SOURCE.index if x.startswith(prefix)]
        assert marker in archive(name).read_text()
        published = json.loads(archive(name).read_text())["publishAt"]
        rows.append(row(cc+"_policy","2026-12",published,v,"bound",desc))
    return rows


def rebate(events):
    """Annual support sign inferred from the RBA's dated programme discussion."""
    # An issue can precede several affected prints. Never use a post-release
    # confirmation to date a sign. Keep the supporting legislation timeline
    # separate from any calculation of the contribution to the CPI basket.
    d = events[events.release.eq("au")].set_index("period")
    out, audit = [], []
    for start, end, sign, chapter, rationale in [
        ("2024-07","2024-09",-1,"2024_aug_outlook","Additional state and national relief"),
        ("2024-10","2024-12",-1,"2024_nov_outlook","Cumulative relief still depresses annual inflation"),
        ("2025-01","2025-03",-1,"2025_feb_economic-conditions","Annual support before scheduled roll-off"),
        ("2025-04","2025-06",-1,"2025_may_australian-economic-conditions","QLD and WA unwind, annual relief still negative for inflation"),
        ("2025-07","2025-09",1,"2025_aug_outlook","State relief rolls off against July 2024 despite the extension"),
        ("2025-10","2025-12",1,"2025_nov_economic-conditions","Annual loss of state relief, partly offset by delayed federal payments"),
        ("2026-01","2026-03",1,"2026_feb_outlook","National programme has ended"),
        ("2026-04","2026-11",1,"2026_may_economic-conditions","RBA expects expiry to affect annual inflation into 2027"),
    ]:
        name = "rba_"+chapter+".html"
        assert "rebate" in archive(name).read_text().lower()
        stamp = pd.Timestamp(SOURCE.at[name,"dated"],tz="Australia/Sydney") + pd.Timedelta(days=1)
        for m in pd.period_range(start,end,freq="M"):
            p = str(m)
            assert p in d.index and utc(stamp) < utc(d.at[p,"time_utc"]), p
            out.append(row("au_rebate",p,stamp,sign,"proxy","RBA, net withdrawal y/y "+name))
            audit.append([p,utc(stamp),sign,name,rationale])
    save(pd.DataFrame(audit,columns="period time_utc sign file rationale".split()),T/"asia_rebates.csv")
    return out


def build():
    events = pd.read_csv(I/"events.csv")
    indicators = pd.read_csv(I/"indicators.csv")
    ph_supplement()
    rows = bsp() + jp_inputs(events) + cn_inputs(indicators) + epmi() + rebate(events) + food_inputs() + energy_inputs()
    panel = pd.DataFrame(rows,columns=FIELDS).sort_values(["series","period"])
    assert not panel.duplicated(["series","period"]).any()
    save(panel,I/"asia_features.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract-pihps",action="store_true",help="Reconstruct the rolling BI archive slice")
    if parser.parse_args().extract_pihps:
        extract_pihps()
    build()
