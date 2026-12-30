"""Dated national releases and observable inputs for Korea and India.

Only these public mirror files and the staged calendar supply event values.
The clocks are UTC. The calendar's forecast column is a survey proxy.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import tarfile
from io import BytesIO
from pathlib import Path

import holidays
from krin_india import apply_first_prints
from krin_korea import korea_firsts
import pandas as pd
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "krin"
INVEST = (
    "https://api.github.com/repos/omarbesbes/Economic-Calendar-Scraper-Investing.com/"
    "contents/complete_direct_js_scraper_139237_events_20250816_174328.csv"
    "?ref=6e6b463ef1b3db163203d3d8ea08e0676de7f8ff"
)
INVEST_SHA = "e13d1480f2a855b9c823c0854e08f06edfdc5799456237be22d0924fec9741af"


def _fetch(name, url, sha=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if path.exists():
        data = path.read_bytes()
    else:
        headers = {"Accept": "application/vnd.github.raw+json"} if "api.github.com/" in url else {}
        session = requests.Session()
        retries = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        session.mount("https://", HTTPAdapter(max_retries=retries))
        response = session.get(url, headers=headers, timeout=60)
        response.raise_for_status()
        data = response.content
    if sha and hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Digest mismatch for {name}")
    if not path.exists():
        path.write_bytes(data)
    return data


def get_investing() -> pd.DataFrame:
    """Untransformed archive. Add exactly four hours to DateTime for UTC."""
    return pd.read_csv(BytesIO(_fetch("invest.csv", INVEST, INVEST_SHA)), low_memory=False)


KCS_REV = "a27f2d826f97ab1b5d667c2007c5d49ab587839a"
KCS = "https://codeload.github.com/asss4508/trade-monitor/tar.gz/" + KCS_REV
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.KRW+USD.EUR.SP00.A?"
       "startPeriod=2014-01-01&endPeriod=2026-12-24&format=csvdata")
BRENT = "https://www.eia.gov/dnav/pet/hist_xls/RBRTED.xls"
OECD = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/"
        "KOR.M.N.CPI.._T.N.?startPeriod=2014-01&endPeriod=2026-11&format=csvfile")
COLS = ["series", "time_utc", "period", "actual", "consensus", "source"]
TARGETS = ("kr_exports", "kr_cpi", "in_iip")
# Calendar title in the 2015–2025 archive, 2026 title, agency.
EVENTS = {
    "kr_exports": ("KRW", "Exports (YoY)", "Exports YoY", "MOTIE"),
    "kr_cpi": ("KRW", "CPI (YoY)", "Inflation Rate YoY", "Statistics Korea"),
    "in_iip": ("INR", "Industrial Production (YoY)", "Industrial Production YoY", "MoSPI"),
    "kr_mom": ("KRW", "CPI (MoM)", "Inflation Rate MoM", "Statistics Korea"),
    "kr_bok": ("KRW", "Export Price Index (YoY)", "Export Prices YoY", "BOK"),
    "in_core": ("INR", "Infrastructure Output (YoY)", "Infrastructure Output YoY", "OEA"),
}
ASOF = pd.Timestamp("2026-12-26T04:55:00Z")
KOREA = holidays.KR(years=range(2013, 2028))
DIWALI = {pd.Period(d, freq="M") for d, holiday in holidays.IN(
    years=range(2013, 2028), language="en_US").items() if holiday == "Diwali"}


def _calendars():
    """Honor the reference month printed beside each event, including old Indian lags."""
    old = get_investing()
    recent = pd.read_csv(ROOT / ".cache" / "nonus.csv")
    months = {k: v for v, k in enumerate(calendar.month_abbr)}
    parts, rejected = [], []

    def reject(frame, keep, why):
        for r in frame.loc[~keep].itertuples():
            rejected.append([r.series, r.time_utc.isoformat(), r.Event, why])
        return frame.loc[keep].copy()

    for series, (ccy, old_title, tv_title, agency) in EVENTS.items():
        frame = old.loc[(old.Currency == ccy) & old.Event.str.startswith(old_title, na=False)].copy()
        frame["series"] = series
        frame["time_utc"] = pd.to_datetime(frame.DateTime, utc=True) + pd.Timedelta(hours=4)
        if series == "kr_exports":
            # Exclude mid-month revisions, even where a mirror shows a forecast field.
            frame = frame.loc[frame.time_utc.dt.day == 1].copy()
        month = frame.Event.str.extract(r"\(([A-Za-z]{3})\)$")[0].map(months)
        frame = reject(frame, month.notna() & frame.Actual.notna(), "Missing period or actual")
        time = frame.time_utc.dt.tz_localize(None)
        lag = (time.dt.month - month.loc[frame.index].astype(int)) % 12
        frame["period"] = [str(t - n) for t, n in zip(time.dt.to_period("M"), lag)]
        if series == "in_core":
            # Only post-month readings, before IIP, with an unambiguous period.
            frame = reject(frame, (lag == 1) | ((lag == 2) & (time.dt.day <= 5)),
                           "Date incompatible with reported month")
            frame = reject(frame, ~frame.period.duplicated(keep=False), "Conflicting prints")
        elif series in ("kr_exports", "kr_bok"):
            assert lag.eq(1).all()
        elif series == "in_iip":
            assert lag.isin([1, 2]).all()
        else:
            assert lag.isin([0, 1]).all()
        frame["actual"] = frame.Actual.str.rstrip("%").astype(float)
        frame["consensus"] = frame.Forecast.str.rstrip("%").astype(float)
        frame["source"] = f"Investing 6e6b463 • {agency}"
        parts.append(frame[COLS])

        tv = recent.loc[(recent.country == ccy[:2]) & (recent.title == tv_title)].copy()
        tv["series"] = series
        tv["time_utc"] = pd.to_datetime(tv.date, utc=True)
        tv["period"] = pd.to_datetime(tv.period.str.replace(".", "", regex=False),
                                       format="%b %Y").dt.strftime("%Y-%m")
        tv["consensus"] = tv.forecast.astype(float)
        tv["source"] = f"TV 456d79b • {agency}"
        keep = (tv.time_utc <= ASOF) & tv.actual.notna()
        if series in TARGETS:
            keep |= tv.actual.isna() & (tv.time_utc <= pd.Timestamp("2027-01-01T00:00Z"))
        parts.append(tv.loc[keep, COLS])
    all_rows = pd.concat(parts, ignore_index=True).sort_values("time_utc")
    assert not all_rows.duplicated(["series", "period"]).any()
    cols = ["series", "time_utc", "calendar_label", "reason"]
    pd.DataFrame(rejected, columns=cols).sort_values("time_utc").to_csv(
        ROOT / "tables" / "krin_exclusions.csv", index=False)
    return all_rows


def _days(period, through=None):
    dates = pd.date_range(period.start_time, periods=through or period.days_in_month)
    return sum(1.0 if d.weekday() < 5 else 0.5 for d in dates
               if d.weekday() < 6 and d.date() not in KOREA)


def _customs():
    """Read the dated KCS HWPX transcriptions, never the later monthly finals."""
    audit = []
    with tarfile.open(fileobj=BytesIO(_fetch("kcs.tar.gz", KCS)), mode="r:gz") as archive:
        for part in archive:
            if "/data/korea/releases/" not in part.name or not part.name.endswith(".json"):
                continue
            item = json.load(archive.extractfile(part))
            if item["span"] not in ("1-10", "1-20") or item.get("error"):
                continue
            period = pd.Period(item["period"], freq="M")
            span = int(item["span"].split("-")[1])
            # No hour on the official posting. Delay to next Korean midnight.
            clock = (pd.Timestamp(item["published"], tz="Asia/Seoul")
                     + pd.Timedelta(days=1)).tz_convert("UTC")
            if clock > ASOF:
                continue
            value = item["totals"]["exports_yoy"]["cur"]
            prev_days, days = _days(period - 12, span), _days(period, span)
            prev_full, full = _days(period - 12), _days(period)
            assert not pd.isna(value) and days > 0 and prev_full > 0
            row = dict(period=str(period), through_day=span, published_kst=item["published"],
                       time_utc=clock, workdays=days, prior_workdays=prev_days,
                       month_days=full, prior_month_days=prev_full,
                       world_yoy=value, extrapolated_yoy=(100 + value)*prev_days/days*full/prev_full - 100,
                       url=item["source"])
            for group, label, name in (("countries", "중국", "china"), ("items", "반도체", "chips")):
                row[name + "_yoy"] = next((e["yoy"] for e in item[group]["exports"]
                                            if e["name"] == label), None)
            audit.append(row)
    audit = pd.DataFrame(audit).sort_values(["period", "through_day"])
    assert not audit.duplicated(["period", "through_day"]).any()
    audit.to_csv(ROOT / "tables" / "krin_customs.csv", index=False, float_format="%.6f")
    return audit


def _price_series():
    rates = pd.read_csv(BytesIO(_fetch("ecb.csv", ECB)), parse_dates=["TIME_PERIOD"])
    rates = rates.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    krw = rates.KRW / rates.USD
    brent = pd.read_excel(BytesIO(_fetch("brent.xls", BRENT)), sheet_name="Data 1",
                          skiprows=2, index_col=0).iloc[:, 0]
    assert krw.index.is_unique and brent.index.is_unique
    return {"kr_fx": (krw.dropna(), 7, "ECB USDKRW cross"),
            "kr_oil": ((krw * brent).dropna(), 14, "EIA Brent × ECB USDKRW")}


def _price_change(prices, p, buffer):
    stop = p.days_in_month - buffer
    means = []
    for q in [p - 1, p]:
        sample = prices.loc[q.start_time:q.start_time + pd.Timedelta(days=stop - 1)]
        if len(sample) < 5:
            return None
        means.append(sample.mean())
    return 100 * (means[1] / means[0] - 1)


def _oecd_dec_base():
    # Only available for the live case. Never impute earlier releases with revised values.
    oecd = pd.read_csv(BytesIO(_fetch("krcpi.csv", OECD)))
    base = oecd[(oecd.TIME_PERIOD == "2025-12") & (oecd.TRANSFORMATION == "G1") &
                (oecd.UNIT_MEASURE == "PC")]
    return base.OBS_VALUE.item()


def build():
    """Return targets and earlier inputs. Dates in the inputs are availability bounds."""
    (ROOT / "tables").mkdir(exist_ok=True)
    rows = apply_first_prints(_calendars(), _fetch, ROOT / "tables")
    calendar = _release_dates()
    monthly = calendar[calendar.event_type == "monthly"]
    clocks = dict(zip(monthly.ref_month, monthly.release_date))
    rows = korea_firsts(rows, _mirror, _fetch("kcs.tar.gz", KCS), clocks, ROOT / "tables")
    t = rows.loc[rows.series.isin(TARGETS)].rename(columns={"series": "release"}).copy()
    features = []
    prices = _price_series()
    customs = _customs()
    customs20 = customs.loc[customs.through_day == 20]
    features.extend(_customs_audit(customs20, calendar))
    base = _oecd_dec_base()
    for series, frame, value in [
        ("kr_10d", customs.loc[customs.through_day == 10], "world_yoy"),
        ("kr_20d", customs20, "world_yoy"),
        ("kr_20wd", customs20, "extrapolated_yoy"),
        ("kr_cn20", customs20, "china_yoy"),
    ]:
        for r in frame.itertuples():
            if pd.notna(getattr(r, value)):
                features.append([series, r.time_utc, r.period, getattr(r, value), float("nan"),
                                 "KCS " + r.url.split("=")[-1]])
    for target in t.itertuples():
        p = pd.Period(target.period, freq="M")
        before = rows.loc[(rows.time_utc < target.time_utc) & (rows.time_utc <= ASOF)]

        def add(name, stamp, actual, source):
            if stamp < target.time_utc and stamp <= ASOF and pd.notna(actual):
                features.append([name, stamp, str(p), actual, float("nan"), source])

        def history(name):
            return before.loc[before.series == name].set_index("period")

        cutoff = p.end_time.normalize().tz_localize("UTC") - pd.Timedelta(days=7) + pd.Timedelta(hours=20)
        if target.release == "kr_exports":
            add("kr_days", cutoff, 100 * (_days(p) / _days(p - 12) - 1),
                "KR calendar • statutory holidays and half Saturdays")
            xp = history("kr_bok")
            if str(p - 1) in xp.index and str(p - 2) in xp.index:
                current, prior = xp.loc[str(p - 1)], xp.loc[str(p - 2)]
                add("kr_xprice", max(current.time_utc, prior.time_utc),
                    current.actual - prior.actual, current.source + " • YoY change")
        elif target.release == "kr_cpi":
            for name, (series, buffer, source) in prices.items():
                add(name, cutoff, _price_change(series, p, buffer), source)
            yoy, mom = history("kr_cpi"), history("kr_mom")
            if p == pd.Period("2026-12", "M"):
                mom.loc["2025-12", ["actual", "time_utc"]] = [base, ASOF]
            if str(p - 1) in yoy.index and str(p - 12) in mom.index:
                seasonal = mom.loc[mom.index.str.endswith(f"-{p.month:02d}")]
                if len(seasonal) >= 2:
                    prior = yoy.loc[str(p - 1)]
                    roll = prior.actual - mom.loc[str(p - 12), "actual"] + seasonal.actual.mean()
                    source = "Statistics Korea • historical MoM"
                    if p == pd.Period("2026-12", "M"):
                        source += " + OECD Dec 2025 revised"
                    add("kr_base", max(prior.time_utc, seasonal.time_utc.max()), roll, source)
        else:
            core = history("in_core")
            if str(p) in core.index:
                row = core.loc[str(p)]
                add("in_core", row.time_utc, row.actual, row.source)
            add("in_diwali", cutoff, int(p - 12 in DIWALI) - int(p in DIWALI),
                "IN calendar • Diwali month vs prior year")
    x = pd.DataFrame(features, columns=COLS).sort_values(["time_utc", "series"])
    assert not x.duplicated(["series", "period"]).any()
    assert x.time_utc.max() <= ASOF and t.loc[t.actual.isna()].shape[0] == 3
    return t.reset_index(drop=True), x.reset_index(drop=True)


def _mirror(repo, rev, part, name, fingerprint):
    base = f"https://api.github.com/repos/{repo}/contents/{part}?ref={rev}"
    return _fetch(name, base, fingerprint)


def _release_dates():
    times = _mirror(
        "zacharyrognon05-alt/chip-canary", "211106934db2e2270e5d388a0ac24f88a8932654",
        "outputs/v2_reactions_by_event.csv", "event_clocks.csv",
        "23d865549275827c2e7d30e40ee4e211f9337e933978b7db9f0f799cbba29085")
    # Only the issuer-date columns are used, never any market or return data.
    dates = pd.read_csv(BytesIO(times), usecols=[
        "event_type", "ref_month", "release_date", "rule_based_date", "main_sample"])
    return dates.loc[~dates.rule_based_date & dates.main_sample].drop_duplicates()


def _customs_audit(official, dates):
    """Supplemental sensitivity. Dates sourced independently, values potentially revised."""
    dates = dates.loc[(dates.event_type == "first20") & (dates.ref_month != "2016-09")]
    assert not dates.ref_month.duplicated().any()
    clocks = dict(zip(dates.ref_month, dates.release_date))
    # Keep the later of press-office publication and any private transcription of its file date.
    for r in official.itertuples():
        clocks[r.period] = max(clocks.get(r.period, ""), r.published_kst)
    data = _mirror("excelsior00/trade-stat", "27e0fb76b4756ac5b58858003f052781f7033fdd",
                   "data/tenday.csv", "tenday.csv",
                   "a95821c678b126c18328893b83f6dee4c4a2f8e00302a876ac89233d16cd117f")
    api = pd.read_csv(BytesIO(data))
    api = api.loc[(api.period == "D20") & api.cnty.isin(["TOTAL", "CN"])]
    amounts = api.pivot(index="yymm", columns="cnty", values="exp")
    amounts.index = pd.to_datetime(amounts.index, format="%Y%m").to_period("M")
    features, audit = [], []
    for month, publication in sorted(clocks.items()):
        p = pd.Period(month, freq="M")
        if p not in amounts.index or p - 12 not in amounts.index:
            continue
        stamp = (pd.Timestamp(publication, tz="Asia/Seoul") + pd.Timedelta(days=1)).tz_convert("UTC")
        assert publication.startswith(month) and int(publication[-2:]) > 20
        ratios = amounts.loc[p] / amounts.loc[p - 12]
        world = round(100 * (ratios.TOTAL - 1), 1)
        china = round(100 * (ratios.CN - 1), 1)
        adjusted = ((100 + world) * _days(p - 12, 20) / _days(p, 20)
                    * _days(p) / _days(p - 12) - 100)
        source = "KCS API • revised • " + ("HWPX" if month in set(official.period) else "KCS calendar")
        for label, value in [("kr_20wd_rev", adjusted), ("kr_cn20_rev", china)]:
            features.append([label, stamp, month, value, float("nan"), source])
        audit.append([month, stamp, source, world, china, adjusted])
    cols = ["period", "time_utc", "source", "api_world_yoy", "api_china_yoy", "api_extrapolated_yoy"]
    out = pd.DataFrame(audit, columns=cols).merge(
        official[["period", "world_yoy", "china_yoy"]], how="left", on="period", validate="one_to_one")
    out.to_csv(ROOT / "tables" / "krin_vintage.csv", index=False, float_format="%.6f")
    return features
