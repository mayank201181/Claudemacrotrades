"""Monthly rate inputs, external to the checkout. No event or outcome data.

Run with --work /path/to/private/work and either --fetch or --replay. Public
responses stay in WORK/yields. If the FRED gateway fails, put the text reader's
complete public CSV in WORK/yields/reader-CODE.txt. The receipt for FRED hashes
the CSV block (header, through November 2026, LF endings), excluding reader
markup. Other file hashes cover the downloaded bytes after HTTP decompression.
Multiple URLs and their corresponding hashes appear in the same order.

Output WORK/inputs/yields.csv and yields_available.csv use reference month starts
as the index. Rates and long-minus-short spreads are in percentage points.
A delay is an availability assumption, never verification of an original print.
For the 30-year interruption see https://fred.stlouisfed.org/series/GS30.
The per-series hash covers unrounded stored values, reference months and clocks.
Fresh responses can change container bytes or append history. Refuse changes to
the actual analysis inputs against the committed series hashes.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import warnings
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from analogs import rates
from scripts.freshness import is_session

END = pd.Timestamp("2026-12-16")
LAST = pd.Timestamp("2026-11-01")
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/"
RAW = "https://raw.githubusercontent.com/"
RATES = RAW + "TerryJDeveau/ratesplot/7aecb0134c290c381177c6828ec648e3c34c2330/ratesplot/data/"
UK_OLD = RAW + "pira2912/gilt-rv-model/c28aa44ac50bd3b291343f7e74a3749105e89487/boe_nominal_spot.csv"
UK_NEW = RAW + "GeorgeWG123/gilt-risk-analytics/cd9ab92a603862cc529805ae1eaf22952cb0975b/BoE_spot_curve.csv"
GOV = RAW + "danielprudhomme/fx-yields-2y/155254a99b88206e47d5b2c93a57f1d7f0762478/yields2y.json"
DAY = pd.Timedelta(days=1)


def checked(x):
    x = x.dropna().astype(float).sort_index()
    if (x.empty or x.index.hasnans or not x.index.is_unique or not np.isfinite(x).all()
            or not x.index.equals(x.index.normalize())):
        raise ValueError("Invalid or repeated observation")
    return x


def month_means(x):
    """C08 completeness floor applied after the same-day join of both tenors."""
    x = checked(x)
    means = x.resample("MS").mean()
    last = x.index.to_series().resample("MS").max()
    use = (x.resample("MS").count() >= 15) & ((means.index + pd.offsets.MonthEnd() - last).dt.days <= 7)
    return means[use], last[use]


def delayed(iso, days):
    """C08 local source floors on the last common observation of a month."""
    if iso == "AUS":
        holidays = sorted({d for y in range(days.min().year, days.max().year+2)
                           for d in rates._closed("AU", y)})
        cal = np.busdaycalendar(holidays=np.array(holidays, dtype="datetime64[D]"))
        start = (days + DAY).to_numpy(dtype="datetime64[D]")
        earliest = pd.DatetimeIndex(np.busday_offset(start, 1, "forward", busdaycal=cal))
        friday = earliest + pd.to_timedelta((4 - earliest.weekday) % 7, unit="D")
        pub = np.busday_offset(friday.to_numpy(dtype="datetime64[D]"), 0, "forward", busdaycal=cal)
        return pd.Series(pd.to_datetime(pub), index=days.index)
    if iso in ("JPN", "GBR"):
        cc = {"JPN": "JP", "GBR": "UK"}[iso]

        def next_bank_day(day):
            d = day.date() + rates.DAY
            while d.weekday() >= 5 or d in rates._closed(cc, d.year):
                d += rates.DAY
            return pd.Timestamp(d)

        ready = days.map(next_bank_day)
        if iso == "JPN":
            ready = ready.clip(lower=pd.Timestamp("2010-03-02"))
            ready.loc[days < "2002-08-01"] = pd.Timestamp("2010-06-23")
        return ready
    if iso == "IND":
        return days + 14 * DAY
    cal = {"CAN": "CAD", "EMU": "XECB", "SGP": "SGD", "CHN": "CNY"}.get(iso)
    if not cal:
        return days

    def next_session(day):
        day = day.date() + rates.DAY
        while not is_session(cal, day) or (iso == "CHN" and day.weekday() >= 5):
            day += rates.DAY
        return pd.Timestamp(day)

    return days.map(next_session)


class Panel:
    def __init__(self, work, fetch):
        self.work = work
        self.cache = work / "yields"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.fetch = fetch
        self.sources, self.values, self.available, self.rows = {}, {}, {}, []

    def read(self, name, url):
        file = self.cache / name
        if not file.is_file():
            if not self.fetch:
                raise FileNotFoundError(file)
            response = requests.get(url, allow_redirects=False, timeout=75)
            if response.status_code != 200:
                raise ValueError(f"HTTP {response.status_code} for {url}")
            file.write_bytes(response.content)
        raw = file.read_bytes()
        if url.startswith(FRED):
            code = url.split("id=")[-1]
            block = re.search(rb"(?m)^observation_date," + code.encode() +
                              rb"\n(?:\d{4}-\d\d-01,-?[\d.]+\n)+",
                              raw.replace(b"\r", b"").lstrip(b"\xef\xbb\xbf") + b"\n")
            if not block or b"2026-11-01," not in block[0]:
                raise ValueError(f"Incomplete public FRED CSV for {code}")
            raw = re.split(rb"(?m)^2026-12-01,", block[0])[0]
        self.sources[name] = (url, sha256(raw).hexdigest())
        return BytesIO(raw)

    def add(self, code, x, instrument, sources, notes, lag=7, floor=None, iso="USA"):
        x = checked(x).loc["1953-04-01":LAST]
        if code in self.values or not x.index.is_month_start.all():
            raise ValueError(f"Invalid series {code}")
        ready = pd.Series(x.index + pd.offsets.MonthEnd() + lag * DAY, index=x.index)
        if floor is not None:
            ready = pd.concat([ready, floor.reindex(x.index)], axis=1).max(axis=1, skipna=False)
        if ready.isna().any():
            raise ValueError(f"Missing publication clock {code}")
        ready = ready[ready <= END]
        x = x.loc[ready.index]
        if x.empty:
            raise ValueError(f"No publication by the cutoff for {code}")
        self.values[code], self.available[code] = x, ready
        body = pd.DataFrame(dict(value=x, available=ready)).rename_axis("date").to_csv(lineterminator="\n")
        urls, hashes = zip(*(self.sources[k] for k in sources))
        self.rows.append(dict(series=code, economy=iso, lag_days=lag,
                              clock="assumed EOM lag" + (" with publisher floor" if floor is not None else ""),
                              instrument=instrument, first=x.index[0].date(), last=x.index[-1].date(),
                              months=len(x), series_sha256=sha256(body.encode()).hexdigest(),
                              url="|".join(urls), sha256="|".join(hashes), notes=notes))

    def daily(self, iso, long, short, instrument, sources, notes):
        x, dates = month_means(checked(long) - checked(short))
        self.add("curve_" + iso, x, instrument, sources, notes, floor=delayed(iso, dates), iso=iso)

    def save(self):
        directory = self.work / "inputs"
        directory.mkdir(parents=True, exist_ok=True)
        receipts = pd.DataFrame(self.rows).sort_values("series")
        committed = HERE / "yield_sources.csv"
        if committed.exists():
            prior = pd.read_csv(committed).set_index("series").series_sha256
            fresh = receipts.set_index("series").series_sha256
            if not fresh.equals(prior):
                raise ValueError("Input series or clocks differ from C09. Recover the original capture.")
        values = pd.DataFrame(self.values).sort_index().rename_axis("date")
        clocks = pd.DataFrame(self.available).reindex(values.index).rename_axis("date")
        if not values.isna().equals(clocks.isna()):
            raise ValueError("Observation/clock mismatch")
        for name, frame in (("yields", values), ("yields_available", clocks)):
            file = directory / (name + ".pending")
            frame.to_csv(file, lineterminator="\n")
            check = pd.read_csv(file, index_col="date", parse_dates=["date"], float_precision="round_trip")
            if name == "yields_available":
                check = check.apply(pd.to_datetime)
            pd.testing.assert_frame_equal(frame, check, check_exact=True, check_freq=False)
            file.replace(directory / (name + ".csv"))
        receipts.to_csv(self.cache / "yield_sources.csv", index=False, lineterminator="\n")
        print(f"Verified {values.shape[1]} monthly series and {values.count().sum()} publication clocks")


def us(panel):
    """Read the monthly H.15 release, including the pre-daily archive."""
    fields = {f"RIFLGFCY{n:02d}_N.M": f"GS{n}" for n in (1, 2, 5, 10, 30)}
    fields.update({"RIFLGFCM03_N.M": "GS3M", "RIFLGFCY05_XII_N.M": "FII5",
                   "RIFLGFCY10_XII_N.M": "FII10", "RIMLPBAAR_N.M": "BAA"})
    data = {}
    with ZipFile(panel.read("h15.zip", H15)) as archive, archive.open("H15_data.xml") as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith("}Series"):
                continue
            code = fields.get(node.get("SERIES_NAME"))
            if code:
                if (code in data or node.get("FREQ") != "129" or node.get("UNIT_MULT") != "1"
                        or node.get("UNIT") not in {"Percent", "Percent:_Per_Year"}):
                    raise ValueError("Unexpected monthly H.15 metadata")
                rows = [(t.get("TIME_PERIOD"), float(t.get("OBS_VALUE")))
                        for t in node.findall("{*}Obs") if t.get("OBS_STATUS") == "A"]
                dates, y = zip(*rows)
                d = pd.to_datetime(dates)
                if not d.is_month_end.all():
                    raise ValueError("Unexpected H.15 period")
                data[code] = checked(pd.Series(y, index=d.to_period("M").to_timestamp())).loc[:LAST]
            node.clear()
    required = pd.date_range("1953-04-01", LAST, freq="MS")
    if not all(data[k].index.equals(required) for k in ("GS1", "GS10")):
        raise ValueError("Incomplete H.15 GS1 or GS10 archive")
    for field, code in fields.items():
        if code == "BAA":
            continue
        notes = "Monthly Treasury constant maturity. FII denotes inflation indexed."
        if code == "GS30":
            # The archive has values during the original hiatus. Respect the documented break.
            data[code].loc["2002-02":"2006-02"] = np.nan
            notes += " Suppress February 2002 to February 2006 per FRED GS30 discontinuation note."
        panel.add(code, data[code], "Fed H.15 " + field, ["h15.zip"], notes)
    for code, long, short in (("T10Y1YM", "GS10", "GS1"), ("T30Y5YM", "GS30", "GS5")):
        panel.add(code, (data[long] - data[short]).round(10), f"Fed H.15 {long} minus {short}",
                  ["h15.zip"], "Same-month H.15 averages. No gap filling.")
    for code, long, short, first in (("BAA10YM", "BAA", "GS10", "1953-04"),
                                    ("T10Y2YM", "GS10", "GS2", "1976-06"),
                                    ("T10Y3MM", "GS10", "GS3M", "1982-01")):
        name = "reader-" + code + ".txt"
        d = panel.read(name, FRED + code)
        x = pd.read_csv(d, parse_dates=["observation_date"], index_col="observation_date")[code]
        if not checked(x).index.equals(pd.date_range(first, LAST, freq="MS")):
            raise ValueError("Incomplete FRED spread history")
        diff = (x - (data[long] - data[short])).abs().dropna()
        if len(diff) < 500 or diff.max() > .0100001:
            raise ValueError(f"Unexpected spread versus H.15 overlap for {code}")
        panel.add(code, x, "FRED " + code, [name, "h15.zip"],
                  f"Published spread via public CSV text reader after HTTP 503. H.15 cross-check "
                  f"{len(diff)} months within 1 bp, {(diff > 1e-8).sum()} differ from separate rounded legs.")


def paired(panel):
    """One pair per economy. Only common observed sessions enter daily averages."""
    for iso, loader, source, title, notes in (
        ("JPN", rates._jp, {rates.MOF + "historical/jgbcme_all.csv": "jp_all.csv",
                            rates.MOF + "jgbcme.csv": "jp.csv"},
         "MoF JGB constant maturity", "Backfill floors as C08. Pre-Aug 2002 known 23 Jun 2010, "
         "otherwise no earlier than 2 Mar 2010. Earlier monthly values are retrospective."),
        ("AUS", rates._au, {rates.AU_ARCHIVE: "rba.xls", rates.RBA + "f2-data.csv": "rba.csv"},
         "RBA F2 Australian Government", "C08 Friday release floor after two NSW business days. "
         "No replacement for the 2013 archive break."),
    ):
        legs = loader(lambda url: panel.read(source[url], url), END.date())
        panel.daily(iso, legs[10], legs[2], title + " 10Y minus 2Y", list(source.values()), notes)

    # Static observations only. These mirrors cover central banks outside the allowed domains.
    for iso, tag, path, short, label in (
        ("DEU", "de-m", "bbk/BBSIS.M.I.ZST.ZI.EUR.S1311.B.A604.R{:02d}XX.R.A.A._Z._Z.A", 2,
         "Bundesbank Svensson"),
        ("CAN", "ca", "boc/BD.CDN.{}YR.DQ.YLD", 2, "Bank of Canada benchmark"),
        ("FRA", "fr", "webstat/FM.D.FR.EUR.FR2.BB.FRMOYTEC{}.HSTA", 2, "Banque de France TEC"),
        ("ESP", "es", "bde/D_G0B1F0Z{}", 3, "Banco de España secondary government bond")
    ):
        legs, files = {}, []
        for tenor in (short, 10):
            which = ({3: "N", 10: "P"}[tenor] if iso == "ESP" else tenor)
            key = path.format(which)
            name = f"{tag}-{tenor}.csv"
            files.append(name)
            body = panel.read(name, RATES + key + ".csv")
            if key.split("/")[1].removeprefix("BBSIS.").encode() not in body.getvalue().splitlines()[0]:
                raise ValueError("Mismatched national yield identifier")
            x = pd.read_csv(body, comment="#", index_col="date", parse_dates=True)
            legs[tenor] = checked(x.value)
        title = f"{label} 10Y minus {short}Y"
        note = "Publisher off-list. Pinned ratesplot archive. "
        if iso == "DEU":
            x = (legs[10] - legs[2]).dropna()
            if not x.index.is_month_end.all():
                raise ValueError("Incorrect German monthly clock")
            x.index = x.index.to_period("M").to_timestamp()
            panel.add("curve_DEU", x, title, files, note + "Published month-end nodes throughout.", iso=iso)
        else:
            panel.daily(iso, legs[10], legs[short], title, files, note + "Common daily observations.")

    uk = pd.read_csv(panel.read("gb-pira.csv", UK_OLD), index_col="date", parse_dates=True)[["y2", "y10"]]
    new = pd.read_csv(panel.read("boe-archived.csv", UK_NEW), index_col="date", parse_dates=True)
    new = new[["2.0", "10.0"]].dropna().rename(columns={"2.0": "y2", "10.0": "y10"})
    delta = (uk - new).dropna().abs()
    if len(delta) < 2500 or delta.max().max() > 0.00000051:
        raise ValueError("Disagreement between Bank of England GLC spot archives")
    full = pd.concat([uk, new[new.index > uk.index.max()]], verify_integrity=True)
    panel.daily("GBR", full.y10, full.y2, "BoE GLC nominal spot 10Y minus 2Y",
                ["gb-pira.csv", "boe-archived.csv"],
                f"BoE archive HTTP 403. Pinned extracts agree to source precision on both tenors for "
                f"{len(delta)} sessions. Append only after first archive ends.")

    ecb = {}
    for tenor in (2, 10):
        key = f"B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{tenor}Y"
        url = "https://data-api.ecb.europa.eu/service/data/YC/" + key + "?startPeriod=2004&format=csvdata"
        rows = pd.read_csv(panel.read(f"eu{tenor}y.csv", url), index_col="TIME_PERIOD", parse_dates=True)
        if not (rows.KEY.eq("YC." + key) & rows.UNIT.eq("PCPA") & rows.UNIT_MULT.eq(0)).all():
            raise ValueError("Incorrect ECB data definition")
        ecb[tenor] = rows.loc[rows.OBS_STATUS.eq("A"), "OBS_VALUE"]
    panel.daily("EMU", ecb[10], ecb[2], "ECB AAA government spot 10Y minus 2Y",
                ["eu2y.csv", "eu10y.csv"], "TARGET sessions. Euro area aggregate only.")


def asia(panel):
    # C08 MAS export. Repeated blanks are date-group headers, never prices.
    sg = RAW + ("Terrigible/Stock-Market-Returns/c664356284c7b624b549c0f0a58929ed0cbd896d/"
                "data/SGS%20-%20Historical%20Prices%20and%20Yields%20-%20Benchmark%20Issues.csv")
    source = pd.read_csv(panel.read("sg.csv", sg), skiprows=4, dtype=str)
    x = source.loc[source.iloc[:, 2].notna()].copy()
    year, month = x.iloc[:, 0].ffill(), x.iloc[:, 1].ffill()
    x.index = pd.to_datetime(year + "-" + month + "-" + x.iloc[:, 2], format="%Y-%b-%d")
    rates_sg = {n: x[f"Average Buying Rates of Govt Securities Dealers {n}-Year Bond Yield"].astype(float)
                for n in (2, 10)}
    panel.daily("SGP", rates_sg[10], rates_sg[2], "MAS SGS dealer benchmark 10Y minus 2Y",
                ["sg.csv"], "MAS off-list. Pinned public SGS export as in C08. Common sessions only.")

    base = RAW + "adityashukla2615/sovereigndesk/e59bf2eb2ac3cebb039a739494d97cd1191ca023/data/seed/"
    meta = json.load(panel.read("in-manifest.json", base + "manifest.json"))
    india = {}
    for tenor in (2, 10):
        key = f"fbil/gsec/par/{tenor}Y"
        record = next(row for row in meta["series"] if row["series_id"] == key)
        body = panel.read(f"in-{tenor}.csv", base + key + ".csv")
        if (record["sha256"] != sha256(body.getvalue()).hexdigest()
                or record["frequency"] != "D" or record["units"] != "%"):
            raise ValueError("Wrong FBIL seed data")
        s = pd.read_csv(body, index_col="date", parse_dates=True).value
        india[tenor] = s.loc[s.index[s.index.to_series().diff().dt.days.gt(14)][-1]:]
    panel.daily("IND", india[10], india[2], "FBIL G-sec par 10Y minus 2Y",
                ["in-2.csv", "in-10.csv", "in-manifest.json"],
                "FBIL off-list. C08 SovereignDesk seed. Contiguous segment only, last session plus 14 days floor.")

    # Extend the paired ChinaBond nodes with documented secondary observations only.
    book = "https://codeload.github.com/rainx/cn_treasury_curve/zip/232d4e317a5472b8f8e2bebeddc9b0cad4863e23"
    short = RAW + "BukSeong/pg975/d9fe1f8a60a80aed6e99a98b1fa9e947f33ca195/data/macro/chinabond_cn_gov_2y_daily.csv"
    long = RAW + "ericxuzhesheng/China-US-Rate-Mechanism/3f254bb9b299c5a2e1b8eb8d99ff317985b460ce/data/cn_bond_yield.csv"
    frames = []
    with ZipFile(panel.read("cn.zip", book)) as archive, warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Workbook contains no default style.*", category=UserWarning)
        for year in range(2002, 2017):
            name, = [s for s in archive.namelist() if s.endswith(f"/cn_treasury_curve/xlsx/{year}.xlsx")]
            df = pd.read_excel(BytesIO(archive.read(name)), engine="openpyxl")
            if list(df) != ["日期", "标准期限说明", "标准期限(年)", "收益率(%)"]:
                raise ValueError("Unrecognised ChinaBond archive")
            df.columns = ["date", "label", "tenor", "value"]
            q = df[df.tenor.isin([2, 10])].copy()
            q["date"] = pd.to_datetime(q.date)
            if not q.date.dt.year.eq(year).all() or not q.label.eq(q.tenor.astype(int).astype(str) + "y").all():
                raise ValueError("Wrong ChinaBond year or tenor")
            frames.append(q.pivot(index="date", columns="tenor", values="value"))
    old = pd.concat(frames, verify_integrity=True)
    s = pd.read_csv(panel.read("cn_check.csv", short), index_col="observation_date", parse_dates=True)
    if not (s.series_code.eq("CN_GOV_2Y_SECONDARY") & s.unit.eq("percent_per_annum")).all():
        raise ValueError("Unexpected secondary China 2Y series")
    y = pd.read_csv(panel.read("cn_rates.csv", long), index_col="日期", parse_dates=True)
    newer = {2: s.value, 10: y.loc[y["曲线名称"].eq("中债国债收益率曲线"), "10年"]}
    legs = {}
    for n, extra in newer.items():
        prefix = checked(old[n])
        check = (prefix - checked(extra)).abs().dropna()
        if len(check) < 200 or check.max() > (0 if n == 2 else .001):
            raise ValueError("ChinaBond archives disagree")
        legs[n] = pd.concat([prefix, extra[extra.index > prefix.index.max()]])
    panel.daily("CHN", legs[10], legs[2], "ChinaBond sovereign 10Y minus 2Y",
                ["cn.zip", "cn_check.csv", "cn_rates.csv"],
                "Publisher off-list. C08 annual archive, then Eastmoney 2Y and AKShare ChinaBond 10Y. "
                "Overlap verified exactly on 2Y and within 0.1 bp on 10Y.")


def oecd(panel):
    """Secondary matched-month curves. No domestic outcome is read for this selection."""
    frames = {}
    for code in ("IRLT", "IR3TIB"):
        url = OECD + f".M.{code}.PA.....?format=csvfile"
        df = pd.read_csv(panel.read(f"oecd-{code}.csv", url), low_memory=False)
        if not (df.FREQ.eq("M") & df.MEASURE.eq(code) & df.UNIT_MEASURE.eq("PA")
                & df.UNIT_MULT.eq(0) & df.METHODOLOGY.eq("N")).all():
            raise ValueError("Unexpected OECD rate definition")
        q = df[df.OBS_STATUS.eq("A")].pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE")
        q.index = pd.to_datetime(q.index, format="%Y-%m")
        frames[code] = q
    daily = json.load(panel.read("gov2y.json", GOV))
    for iso, cc in (("CHE", "CHF"), ("NZL", "NZD")):
        dates, y = zip(*daily[cc])
        avg, _ = month_means(pd.Series(y, index=pd.to_datetime(dates)))
        panel.add("curve_" + iso, frames["IRLT"][iso] - avg,
                  f"OECD IRLT minus {cc} sovereign 2Y", ["oecd-IRLT.csv", "gov2y.json"],
                  "SNB and RBNZ off-list. C08 observation-only mirror. Monthly long leg and observed "
                  "short-leg mean may use different session counts.", lag=45, iso=iso)
    for iso in "CHL IDN IRL ITA KOR MEX NLD NOR SWE ZAF".split():
        slope = frames["IRLT"][iso] - frames["IR3TIB"][iso]
        panel.add("curve_" + iso, slope, "OECD IRLT minus IR3TIB",
                  ["oecd-IRLT.csv", "oecd-IR3TIB.csv"],
                  "Long government yield minus 3M money-market rate. Secondary proxy, "
                  "nonstandard observation flags excluded.", lag=45, iso=iso)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    if any(p.resolve().is_relative_to(REPO) for p in (work, work / "inputs", work / "yields")):
        raise ValueError("Use an external private working directory")
    panel = Panel(work, args.fetch)
    us(panel)
    paired(panel)
    asia(panel)
    oecd(panel)
    panel.save()


if __name__ == "__main__":
    main()
