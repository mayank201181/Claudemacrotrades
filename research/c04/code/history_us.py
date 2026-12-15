"""Prepare daily Dow, NBER Macrohistory and long gold observations outside Git.

The input cutoff is an instant in UTC. Period labels use day one. Monthly and
annual observation dates are reference periods, without a release-date claim.
The CLI writes notes only when requested. No path matching is performed here.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlparse

import numpy as np
import pandas as pd
import requests


DOWBASE = ("https://raw.githubusercontent.com/fja05680/dow-sp500-100-years/"
           "52a1ddd481fc947e511f709896d4f2b3fb49fb0e/")
DOWFILE = DOWBASE + "DJA-orig.csv"
DOWDOC = "https://www.measuringworth.com/datasets/DJA/DowSource.htm"
LONDON = ("https://raw.githubusercontent.com/olddatasets/gold-spot-downloader/"
          "c55498585692993c99cbeaec16c78ef1a2033912/data/backfill/measuringworth_london_latest.csv")
GOLD = ("https://raw.githubusercontent.com/datasets/gold-prices/"
        "fa0bfa2add4966067bf82499f24807c8bbb0d3d5/")
FRED = "https://fred.stlouisfed.org/"
HOSTS = {"raw.githubusercontent.com", "fred.stlouisfed.org", "query1.finance.yahoo.com"}


class Capture:
    """Immutable query-specific receipt plus content digest."""
    def __init__(self, raw, fetch):
        self.raw = Path(raw)
        self.fetch = fetch
        self.raw.mkdir(parents=True, exist_ok=True)
        self.records = {}

    def get(self, name, url):
        host = urlparse(url).hostname
        if host not in HOSTS:
            raise ValueError("Unapproved source " + str(host))
        path = self.raw / (name + ".data")
        sidecar = self.raw / (name + ".receipt")
        if self.fetch and not sidecar.exists():
            record = dict(path=path.name, url=url, status="failed", sha256="")
            try:
                args = {"headers": {"User-Agent": "Mozilla/5.0"}} if host.endswith("yahoo.com") else {}
                resp = requests.get(url, timeout=35, allow_redirects=False, **args)
                record["status"] = str(resp.status_code)
                if resp.status_code == 200:
                    record["sha256"] = sha256(resp.content).hexdigest()
                    path.write_bytes(resp.content)
            except requests.exceptions.RequestException as exc:
                record["status"] = type(exc).__name__
            record["retrieved_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
            sidecar.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
        if not sidecar.exists():
            raise FileNotFoundError(f"Missing source receipt for {url}")
        data = json.loads(sidecar.read_text())
        if data["url"] != url:
            raise ValueError("Source query changed, use a fresh cache")
        self.records[name] = data
        if data["status"] != "200":
            raise RuntimeError(f"Source {url} returned {data['status']}. No alternate endpoint tried.")
        body = path.read_bytes()
        if sha256(body).hexdigest() != data["sha256"]:
            raise ValueError("Source digest mismatch " + name)
        return body

    def staged(self, name, url, path, status):
        data = path.read_bytes()
        self.records[name] = dict(path=path.name, url=url, status=status,
                                  sha256=sha256(data).hexdigest(), retrieved_utc="")
        return data


@dataclass(frozen=True)
class Registry:
    nber: str
    symbol: str
    title: str
    units: str
    begin: str
    end: str
    digest: str
    omit: tuple

    @property
    def asset(self):
        return "USH_" + self.symbol + "_M"

    @property
    def file(self):
        return self.nber + ".dat"

    @property
    def link(self):
        return "https://data.nber.org/databases/macrohistory/rectdata/" + self.nber[1:3] + "/" + self.file


# SHA-256 of the original monthly series before any exclusions. Fields are
# transcribed programmatically from FRED table headers, notes and date ranges.
REGISTRY = {
    "M11005USM293NNBR": Registry("m11005", "RAIL_SHARES", "American Railroad Stock Prices for United States",
        "Dollars per Share", "1855-01-01", "1937-01-01",
        "efdf6df5c3598daf6fdfccddb1bf088a2a79b55f93c58fc5df3cca81c48aa293", (('1855-01', '1856-12'),)),
    "M11016USM052NNBR": Registry("m11016", "RAIL_BONDS", "American Railroad Bond Prices, High Grade for United States",
        "Dollars", "1857-01-01", "1937-01-01",
        "0328c286bdee2a85d876dfdf0d87b96d4308699a88f6047da5e5e3d61a3d9544", (('1887-06', '1887-06'),)),
    "M1123ADEM324NNBR": Registry("m11023a", "DE_SHARES", "Index of Stock Prices for Germany",
        "Index 1913=100", "1870-01-01", "1913-12-01",
        "9220cc78c67cf51ac7e7cb0debebd764e6bc59714acc8c90e9b03fbb386a5a88", ()),
    "M13001USM156NNBR": Registry("m13001", "CALL", "Call Money Rates, Mixed Collateral for United States",
        "Percent", "1857-01-01", "1970-11-01",
        "3022635bdb88fcb57233176dc41fba8aa314cb5a9ba686d4d5f6b39526fa724e", (('1963-02', '1963-02'),)),
    "M13002US35620M156NNBR": Registry("m13002", "CP", "Commercial Paper Rates for New York, NY",
        "Percent", "1857-01-01", "1971-12-01",
        "4ef8e75b658afdcdf0d219ed314f5900f75bd50575dd5ea48952e8b57f75323f", ()),
    "M13016GB00LONM156NNBR": Registry("m13016", "GB_DISCOUNT", "Open Market Rates of Discount for London, Great Britain",
        "Percent", "1824-01-01", "1939-11-01",
        "bc109a21869a0c73b35c71c403694e748547416996844ccf23651fb99e88393b", ()),
    "M13019USM156NNBR": Registry("m13019", "RAIL_YIELD", "American Railroad Bond Yields, High Grade for United States",
        "Percent", "1857-01-01", "1937-01-01",
        "c4db57789ba085afdc39ba39f1cca5578a987fac35aae2b77b637ca3c6a2d4a1", ()),
    "M1341AGB40000M156NNBR": Registry("m13041a", "GB_CONSOLA", "Yield of Three Percent Consols for England",
        "Percent", "1840-01-01", "1852-12-01",
        "360fd584480a227f08ddc83324b87fb47d5766ed63aa5d4922d1d7b2faad0014", ()),
    "M1341BGB40000M156NNBR": Registry("m13041b", "GB_CONSOLB", "Yield of Three Percent Consols for England",
        "Percent", "1852-01-01", "1888-12-01",
        "f0d665c16f1f50f1fa8138acf1aeaa21e955e1b8a77a92a5555d2229e171194f", ()),
    "M1341CGB40000M156NNBR": Registry("m13041c", "GB_CONSOLC", "Yield of Consols for England",
        "Percent", "1888-03-01", "1938-12-01",
        "f393437a7ba58654dd06bf6fc05bdd2ba8fc5ffddf24d47465dd9ce87ee83466", ()),
    "M14002DEM368NNBR": Registry("m14002", "USDMARK", "Average Monthly Berlin Rates of Exchange on New York for Germany",
        "Marks per 100 Dollars", "1887-03-01", "1914-07-01",
        "a5d263073588229d003039c5921872e88b89f64a25ec66961e5553a4b9253792", ()),
    "M1404AUSM306NNBR": Registry("m14004a", "USDFRANC", "Average Monthly New York Rates of Exchange on Paris",
        "Francs per Dollar", "1876-01-01", "1914-07-01",
        "66a3a16dc2685020dd24a8dfc25c01e385bb32bd7f6482a40807770ec12d3774", (('1882-01', '1882-01'), ('1884-01', '1884-01'))),
}

NOTES = {
    "RAIL_SHARES": "NBER flags its early unweighted splice as unreliable. Keep the weighted segment.",
    "RAIL_BONDS": "NBER inverts the yield. This is a derived price, with a suspected print error omitted.",
    "DE_SHARES": "Representative shares, then a broader weighted index.",
    "CALL": "Renewal rate then going rate. One suspected decimal shift omitted.",
    "CP": "Maturities change from prime short bills to four-to-six-month paper.",
    "GB_DISCOUNT": "First-class bills, then three-month bankers' bills or nearest available.",
    "RAIL_YIELD": "High-grade railroad yield adjusted for economic drift by the source.",
    "GB_CONSOLA": "Annual Register. Separate source segment.",
    "GB_CONSOLB": "Statistical Abstract for the United Kingdom. Separate source segment.",
    "GB_CONSOLC": "Coupon changes within this segment. Overlapping source segments remain separate.",
    "USDMARK": "Berlin sight-draft averages. Legacy mark quote per 100 USD.",
    "USDFRANC": "Bankers' francs per USD. Posted then actual rates. NBER's two interpolations omitted.",
}


def read_nber(cache, code, entry):
    """Validate every month against the original FRED table before dropping blanks.

    Accept official FRED CSV, a privately archived public FRED Markdown table,
    or a staged NBER rectangular file. Direct requests use only FRED CSV.
    """
    url = FRED + "data/" + code
    staged = cache.raw.parent.parent / "staged" / "history"
    roots = [cache.raw / "index", cache.raw, staged]
    csv = next((p / (code + ".csv") for p in roots if (p / (code + ".csv")).exists()), None)
    dat = next((p / entry.file for p in roots if (p / entry.file).exists()), None)
    table = cache.raw / "index" / (code + "_0.txt")
    dates = pd.date_range(entry.begin, entry.end, freq="MS")
    if table.exists():
        text = cache.staged(code, url, table, "indexed FRED table").decode("utf-8")
        need = [url, f"| Series ID | {code} |", f"| Date Range | {entry.begin} to {entry.end} |",
                f"| Units | {entry.units} |", f"| Title | {entry.title} |",
                "| Frequency | Monthly |", "| Source | National Bureau of Economic Research |"]
        if not all(part in text for part in need):
            raise ValueError("FRED table identity mismatch " + code)
        pairs = re.findall(r"\| (\d{4}-\d\d-\d\d) \| ([0-9.]+) \|", text)
        if not pd.DatetimeIndex([x for x, _ in pairs]).equals(dates):
            raise ValueError("FRED table incomplete " + code)
        series = pd.Series([np.nan if y == "." else float(y) for _, y in pairs], index=dates)
    elif dat and not csv:
        text = cache.staged(code, entry.link, dat, "staged NBER").decode("latin-1")
        pairs = re.findall(r"(?m)^\s*(\d{4})\s+(\d{1,2})\s+([.\d+-]+)\s*$", text)
        ix = pd.DatetimeIndex([pd.Timestamp(int(y), int(m), 1) for y, m, _ in pairs])
        series = pd.Series([float(v) if v != "." else np.nan for _, _, v in pairs], index=ix)
    else:
        file_url = FRED + "graph/fredgraph.csv?id=" + code
        data = (cache.staged(code, file_url, csv, "staged FRED CSV") if csv
                else cache.get(code + "_csv", file_url))
        frame = pd.read_csv(io.BytesIO(data), na_values=".")
        if list(frame) not in (["observation_date", code], ["DATE", code]):
            raise ValueError("FRED CSV field mismatch " + code)
        series = pd.Series(frame[code].astype(float).values, index=pd.to_datetime(frame.iloc[:, 0]))
    if not series.index.is_unique or not series.index.isin(dates).all():
        raise ValueError("Monthly key mismatch " + code)
    series = series.reindex(dates)
    canonical = series.to_csv(float_format="%.10g", na_rep=".", header=False, date_format="%Y-%m-%d")
    if sha256(canonical.encode()).hexdigest() != entry.digest:
        raise ValueError("Revised or incomplete historical table. Inspect before accepting " + code)
    omitted = []
    for first, last in entry.omit:
        series.loc[first:last] = np.nan
        omitted.append(first if first == last else first + " to " + last)
    detail = f"NBER {entry.nber}. Original units {entry.units}. " + NOTES[entry.symbol]
    if omitted:
        detail += " Excluded " + ", ".join(omitted) + "."
    clean = series.dropna()
    detail += f" Missing months within usable span {series.loc[clean.index.min():clean.index.max()].isna().sum()}."
    if entry.units == "Percent":
        clean = clean * 100
    return clean, detail


def dow_query(cutoff):
    args = dict(period1=0, period2=int((cutoff.normalize() + pd.Timedelta(days=1)).timestamp()),
                interval="1d")
    return "https://query1.finance.yahoo.com/v8/finance/chart/%5EDJI?" + urlencode(args)


def dow(cache, cutoff):
    file = cache.get("dow", DOWFILE)
    header = "\n".join(file.decode().splitlines()[:4])
    markers = re.findall(r"[A-Z][a-z]+ \d{1,2}, \d{4}", header)
    if "Samuel H. Williamson" not in header or len(markers) != 3 or markers[0] != markers[1]:
        raise ValueError("Unexpected MeasuringWorth splice header")
    transition, last_old = [pd.to_datetime(x, format="%B %d, %Y") for x in markers[1:]]
    legacy = pd.read_csv(io.BytesIO(file), skiprows=4, parse_dates=["Date"],
                         date_format="%m/%d/%Y").set_index("Date").DJIA
    if transition not in legacy or last_old not in legacy or not legacy.index.is_monotonic_increasing:
        raise ValueError("Unverified historical Dow link")
    if not legacy.index.is_unique or legacy.isna().any():
        raise ValueError("Duplicate Dow dates or missing observations")
    yurl = dow_query(cutoff)
    data = json.loads(cache.get(f"dow_yahoo_{cutoff:%Y%m%d}", yurl))
    r = data["chart"]["result"][0]
    meta = r["meta"]
    if [meta[k] for k in ["symbol", "instrumentType", "dataGranularity", "exchangeTimezoneName"]] != [
            "^DJI", "INDEX", "1d", "America/New_York"]:
        raise ValueError("Unexpected DJIA instrument")
    ix = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(meta["exchangeTimezoneName"])
    ix = ix.tz_localize(None).normalize()
    prices = pd.Series(r["indicators"]["quote"][0]["close"], index=ix).dropna()
    if not prices.index.is_unique or not prices.index.is_monotonic_increasing or (prices.index.weekday > 4).any():
        raise ValueError("Modern Dow timestamp failure")
    # Conservative when the close is early. Weekly refreshes should run after 16:00 ET.
    bound = cutoff.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None) - pd.Timedelta(hours=16)
    prices = prices.loc[:bound.normalize()]
    common = legacy.index.intersection(prices.index)
    if common.empty:
        raise ValueError("No ^DJI overlap for verification")
    ratios = (legacy.loc[common] / prices.loc[common] - 1).abs()
    if len(ratios) < 250 or ratios.median() > 0.0001:
        raise ValueError("Dow series overlap check failed")
    splice = prices.index.min()
    linked = pd.concat([legacy[legacy.index < splice], prices])
    gaps = linked.index[linked.index.to_series().diff() > pd.Timedelta(days=7)]
    breaks = ", ".join(f"{linked.index[linked.index.get_loc(day)-1].date()} to {day.date()}" for day in gaps)
    rolls = legacy.index[legacy.index > last_old].min()
    desc = (f"Linked Dow Jones Average through {legacy.index[legacy.index < transition].max().date()}. "
            f"Industrial segment from {transition.date()}. ^DJI takes over on {splice.date()}. "
            f"Saturday sessions retained. Close gaps over seven calendar days run from {breaks}.")
    link_note = (
        f"Williamson’s adjusted single Dow Jones Average covers {legacy.index.min().date()} "
        f"through {legacy.index[legacy.index < transition].max().date()}. It includes railways. "
        f"The archive first uses the industrial average on **{transition.date()}**. This is the "
        f"provider’s link date. The first industrial series ends on {last_old.date()}. The next "
        f"observation is {rolls.date()}. Price returns exclude dividends. Historical Saturdays remain "
        f"in session counts. Gaps exceeding seven calendar days run from {breaks}.\n\n"
        f"Use [Yahoo ^DJI]({yurl}) from {splice.date()} onward. Across {len(common):,} shared closes "
        f"the median absolute discrepancy relative to Yahoo is {ratios.median()*1e4:.5f} bp. "
        f"The largest is {ratios.max()*100:.2f}% on {ratios.idxmax().date()}. "
        f"Using the full Yahoo segment avoids carrying archive date errors into the overlap. "
        f"The older observations retain the [archive’s adjustments]({DOWFILE}) without further rescaling. "
        f"[MeasuringWorth methodology]({DOWDOC}) gives the historical index changes."
    )
    return linked, desc, link_note


def gold(cache):
    london = pd.read_csv(io.BytesIO(cache.get("london", LONDON)), parse_dates=["date"])
    gbp = london[london.currency == "GBP"].set_index("date").price
    if not gbp.index.equals(pd.date_range(gbp.index.min(), gbp.index.max(), freq="YS")):
        raise ValueError("London data period failure")
    readme = cache.get("gold_README", GOLD + "README.md").decode()
    start = int(re.search(r"data from (\d{4})", readme)[1])

    def fetch_table(key, fmt):
        file = cache.get("gold_" + key, GOLD + "data/" + key + ".csv")
        frame = pd.read_csv(io.BytesIO(file))
        return pd.Series(frame.Price.values, index=pd.to_datetime(frame.Date.astype(str), format=fmt))

    annual = fetch_table("annual", "%Y")
    monthly = fetch_table("monthly", "%Y-%m")
    dated = fetch_table("monthly-processed", "%Y-%m-%d")
    if not monthly.equals(dated):
        raise ValueError("Gold monthly tables disagree")
    early = monthly[monthly.index.year < start]
    if (early.groupby(early.index.year).nunique() != 1).any():
        raise ValueError("Revisit reported gold frequency")
    real = monthly[monthly.index.year >= start]
    if not real.index.equals(pd.date_range(real.index.min(), real.index.max(), freq="MS")):
        raise ValueError("Gold monthly data incomplete")
    # The archive skips the transition year in its annual file. The monthly
    # file contains all twelve genuine observations for that exact year.
    switch = pd.Timestamp(start, 1, 1)
    if switch not in annual:
        year = real[real.index.year == start]
        if len(year) != 12 or year.isna().any():
            raise ValueError("Incomplete first year of monthly gold")
        annual.loc[switch] = year.mean()
        annual = annual.sort_index()
    if not annual.index.equals(pd.date_range(annual.index.min(), annual.index.max(), freq="YS")):
        raise ValueError("Annual gold data incomplete")
    return gbp, annual, real


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Write native levels and basis-point yields. Keep all downloads private."""
    cutoff = pd.Timestamp(cutoff)
    cutoff = cutoff.tz_localize("UTC") if cutoff.tz is None else cutoff.tz_convert("UTC")
    target = Path(target)
    cache = Capture(raw, fetch)
    coverage = []
    asof = cutoff.tz_localize(None)

    def emit(asset, freq, unit, name, source, detail, series):
        if freq == "monthly":
            series = series.loc[series.index < asof.to_period("M").start_time]
        if freq == "annual":
            series = series.loc[series.index.year < asof.year]
        if (series.empty or not series.index.is_unique or not series.index.is_monotonic_increasing
                or not np.isfinite(series).all() or (unit == "%" and (series <= 0).any())
                or series.index.max() > asof):
            raise ValueError("Invalid output series " + asset)
        (target / freq).mkdir(parents=True, exist_ok=True)
        series.rename_axis("date").rename("close").to_csv(
            target / freq / (asset + ".csv"), date_format="%Y-%m-%d", float_format="%.13g")
        coverage.append(dict(asset=asset, frequency=freq, unit=unit, name=name, source=source,
                             detail=detail, first=series.index.min().date().isoformat(),
                             last=series.index.max().date().isoformat(), n=len(series)))

    daily, detail, link_note = dow(cache, cutoff)
    emit("USH_DOW_D", "daily", "%", "Dow Jones Average and DJIA", DOWFILE, detail, daily)
    gbp, annual, monthly = gold(cache)
    emit("USH_GOLD_GBP_A", "annual", "%", "London gold in GBP", LONDON,
         "MeasuringWorth London series via archive. Fixed and wartime quotes included. "
         "Later USD observations excluded.", gbp)
    emit("USH_GOLD_USD_A", "annual", "%", "Gold in USD per troy ounce", GOLD + "data/annual.csv",
         f"Annual averages. Timothy Green then World Bank from {monthly.index.min().year}. "
         "First World Bank year is the mean of its twelve monthly observations.", annual)
    emit("USH_GOLD_USD_M", "monthly", "%", "Gold in USD per troy ounce", GOLD + "data/monthly.csv",
         "World Bank Pink Sheet via public archive. Excludes repeated annual figures.", monthly)
    for code, entry in REGISTRY.items():
        series, detail = read_nber(cache, code, entry)
        emit(entry.asset, "monthly", "bp" if entry.units == "Percent" else "%", entry.title,
             FRED + "data/" + code, detail, series)
    frame = pd.DataFrame(coverage)
    frame.to_csv(target / "coverage_us.csv", index=False)
    records = pd.DataFrame.from_dict(cache.records, orient="index").rename_axis("key")
    records[["url", "path", "status", "sha256", "retrieved_utc"]].to_csv(target / "sources_us.csv")
    return frame, link_note


def write_notes(frame, link_note, path):
    by_id = frame.set_index("asset")
    transition = by_id.loc["USH_GOLD_USD_M", "first"][:4]
    lines = [
        "# Dow, long gold series and NBER Macrohistory", "",
        f"**{len(frame)} histories.** Daily dates refer to closes. Annual and monthly dates label the "
        "first day of each period. Publication can be later. The price columns retain quoted levels "
        "in native units. The % flag indicates how to calculate a move. Rates are in basis points.", "",
        "## The linked Dow", "", link_note, "", "## Gold", "",
        f"[London GBP]({LONDON}) uses the sterling segment of a public MeasuringWorth archive. "
        "It includes long pegs and wartime quotes. The later dollar segment stays separate. "
        "The statutory British gold-content schedule is excluded because it measures a legal parity.", "",
        f"The [USD archive]({GOLD}README.md) combines Timothy Green’s annual averages and the "
        f"[World Bank Pink Sheet](https://www.worldbank.org/en/research/commodity-markets). "
        f"Before {transition} the archive repeats each annual price twelve times. The monthly file "
        f"here begins in {transition}. The archive’s annual file skips that year, so its annual "
        "figure here is the arithmetic mean of the twelve published months. Other years use the "
        "archive’s annual series. Fixed prices can produce long runs of zero volatility.", "",
        "| History | First | Last | Observations |", "|---|---|---|---:|",
    ]
    for row in frame.iloc[:4].itertuples():
        lines.append(f"| [{row.asset}]({row.source}) | {row.first} | {row.last} | {row.n:,} |")
    lines += [
        "", "## NBER monthly securities, rates and exchange", "",
        "Source links open St. Louis Fed tables. Each notes link gives the original NBER definition. "
        "The three consol segments overlap and remain distinct. The Bank of England workbook "
        "supplies the longer sterling–dollar series separately.", "",
        "| Series | First | Last | N | Original units | Notes |", "|---|---|---|---:|---|---|",
    ]
    for code, entry in REGISTRY.items():
        row = by_id.loc[entry.asset]
        lines.append(f"| [{entry.asset}]({row.source}) | {row['first'][:7]} | {row['last'][:7]} | "
                     f"{row.n:,} | {entry.units} | [{entry.nber}]({FRED}series/{code}) |")
    lines += [
        "", "### Interpretation and exclusions", "",
        "The source’s blanks remain gaps. Missing months cannot count as observed returns. "
        "The bond price is mechanically related to the yield. Counting the two as independent "
        "would double-count a single market.", "",
    ]
    for entry in REGISTRY.values():
        detail = NOTES[entry.symbol]
        if entry.omit:
            excluded = ", ".join(a if a == b else (a + " through " + b) for a, b in entry.omit)
            detail += f" Excluded {excluded}."
        lines.append(f"- **{entry.symbol}** {detail}")
    lines += [
        "", "The suspect bond observation is below one fifth of both adjacent months, whose values "
        "differ by less than 2%. The suspect call rate is exactly ten times both neighbours. "
        "Neither value was corrected by hand. NBER identifies the unreliable share-price splice "
        "and the two interpolated Paris exchange quotes in its series notes.", "",
        "## Reproduction", "",
        "Run [history_us.py](../code/history_us.py) with --raw, --target and --cutoff. "
        "Add --fetch on the first download. Sources and digests are written to sources_us.csv "
        "beside coverage_us.csv in the private working directory. The Dow download depends on "
        "the cutoff. The two historical GitHub archives and the gold compilation are pinned.", "",
        "The cloud session could not fetch NBER chapters directly (HTTP 403). "
        "The separate data.nber.org host was outside the network allowlist. Two direct FRED "
        "table requests returned HTTP 503. This build reads public FRED tables indexed by Exa. "
        "Their headings, complete date grids and original values were checked before exclusions.", "",
        "On a clean machine the script requests FRED’s official CSV for each series. To replay "
        "privately, place the FRED CSV named by its series ID in the raw directory or staged/history. "
        "The reader also accepts the indexed public FRED table at index/{series ID}_0.txt "
        "or an equivalent NBER rectangular year–month–value file named for the indicator. "
        "A changed canonical SHA-256 stops the build for review. No NBER raw file was needed here.", "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", required=True, type=Path)
    cli.add_argument("--target", required=True, type=Path)
    cli.add_argument("--cutoff", required=True, type=pd.Timestamp)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--notes", type=Path)
    args = cli.parse_args()
    coverage, link_note = build(args.raw, args.target, args.cutoff, args.fetch)
    if args.notes:
        write_notes(coverage, link_note, args.notes)
    print(coverage[["asset", "frequency", "first", "last", "n"]].to_string(index=False))
