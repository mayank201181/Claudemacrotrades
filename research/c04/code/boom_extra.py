"""Private monthly context for dated investment episodes, distinct from daily bars.

Run after the UK and US histories. Dates denote complete observation months.
Availability at announcement time is unknown. Source files and extracts stay
under the external work directory. Use --fetch to snapshot inputs once per
cutoff, then omit it for offline replay. C04_STAGED_HISTORY may supply the
BoE workbook and exact <FRED series ID>.csv downloads. For an upstream reset
the archive can also hold a complete indexed FRED page under
raw/boom_extra/index/<FRED series ID>.txt. Each such page must preserve the
official URL, metadata and every dated row, including explicit missing values.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

BIS = "https://stats.bis.org/api/v2/data/dataflow/BIS/"
OECD = "https://sdmx.oecd.org/public/rest/"
FRED = "https://fred.stlouisfed.org/data/"
GRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
BOE = "https://www.bankofengland.co.uk/statistics/research-datasets"
BOOK = "a-millennium-of-macroeconomic-data-for-the-uk.xlsx"
FX_DOC = "https://www.bis.org/pages/statistics/xrusd-documentation.pdf"
FX = BIS + "WS_XRU/1.0/M.CN+JP+GB..?format=csv"
POLICY_DOC = "https://www.bis.org/pages/statistics/cbpol-doc.pdf"
POLICY = BIS + "WS_CBPOL/1.0/M.CN+JP?format=csv"
RATES = OECD + "data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/CHN+JPN.M.......?format=csvfile"
CP = FRED + "M13002US35620M156NNBR"
RBA_STEM = "https://www.rba.gov.au/publications/rdp/2019/2019-11/rdp-2019-11-"
RBA_FILE = RBA_STEM + "supplementary-information.zip"
RBA_META = RBA_STEM + "online-appendices.pdf"
PUBLIC = {"bis_fx": FX, "bis_policy": POLICY, "financial": RATES,
          "rba_suppl_zip": RBA_FILE}
FRED_IDS = {
    "JP_CD3M_M": "IR3TCD01JPM156N", "JP_TBILL_M": "INTGSTJPM193N",
    "UK_BANKRUPT_M": "M09042GBM155NNBR", "US_FAILURES_M": "M09028USM474NNBR",
    "US_RAIL_RAW_M": "M1319AUSM156NNBR", "US_LONG_M": "M1333AUSM156NNBR",
    "CN_TBILL_CHECK": "IR3TTS01CNM156N",
    "US_SECLOANS_M": "M14074USM027NNBR",
}
# Access and coverage notes from the source inventory. Rebuilding does not
# retry denied sources or silently replace them with another instrument.
GAPS = [
    ("US_1850_RATES", "https://fred.stlouisfed.org/release?rid=264",
     "outside_window", "Weekly US and state bond series begin after the land grant. No extrapolation."),
    ("US_1870S_BANKS", "https://fred.stlouisfed.org/series/M14046US35620M156NNBR",
     "sparse", "Four or five bank reports per year in the 1870s. Insufficient for continuous monthly paths."),
    ("NBER_RATES", "https://www.nber.org/research/data/nber-macrohistory-xiii-interest-rates",
     "http_403", "Direct chapter inventory denied. No alternative request to this source."),
    ("NBER_BANKS", "https://www.nber.org/research/data/nber-macrohistory-xiv-money-and-banking",
     "http_403", "Direct chapter inventory denied. No alternative request to this source."),
    ("CN_GOV_YIELDS", RBA_FILE, "publisher_withheld",
     "RDP 2019-11 readme withholds government yields for copyright. Only public workbook inputs used."),
    ("USDCNY_PARITY_M", "https://iftp.chinamoney.com.cn/english/bmkcpr/",
     "outside_allowlist", "CFETS USD/CNY central parity. BIS period-end yuan is a separate reference rate."),
    ("CN10Y_PRE_M", "https://indices.chinabond.com.cn/cbweb-czb-web/czb/bzcxsmDown",
     "outside_allowlist", "MOF-China government yield curve. Historical monthly coverage unverified."),
]


def capture(root, key, url, fetch):
    """Snapshot even HTTP failures. Never follow automatic redirects."""
    root.mkdir(exist_ok=True, parents=True)
    path, receipt = root / key, root / (key + ".json")
    if fetch and not receipt.exists():
        try:
            r = requests.get(url, timeout=75, allow_redirects=False)
            status, data = r.status_code, r.content
        except requests.RequestException:
            status, data = 0, b""
        path.write_bytes(data)
        rec = dict(path=key, url=url, sha256=sha256(data).hexdigest(), status=status,
                   retrieved_utc=datetime.now(timezone.utc).isoformat())
        receipt.write_text(json.dumps(rec, sort_keys=True))
    rec = json.loads(receipt.read_text())
    if rec["url"] != url or rec["sha256"] != sha256(path.read_bytes()).hexdigest():
        raise ValueError("Monthly history receipt mismatch " + key)
    return path, rec


def snapshot(work, raw, root, cutoff):
    """Freeze a self-contained cache. Optional indexed tables are public FRED text.

    For a network reset on the FRED CSV only, accept an existing public table
    snapshot with its full URL and complete date range. Never seek alternate
    access following a source refusal.
    """
    staged = Path(os.environ.get("C04_STAGED_HISTORY", work / "staged" / "history"))
    records = []

    def local(path, key, url, kind):
        if not path.exists():
            return
        data = path.read_bytes()
        (root / key).write_bytes(data)
        records.append(dict(path=key, url=url, sha256=sha256(data).hexdigest(),
                            retrieved_utc=datetime.now(timezone.utc).isoformat(),
                            status=200, kind=kind))

    def remote(key, url):
        # Reuse a direct response from this same NY-day source inventory.
        prior = raw / "probe"
        if (prior / (key + ".json")).is_file():
            file, r = capture(prior, key, url, False)
            if pd.Timestamp(r["retrieved_utc"]).tz_convert("America/New_York").date() == cutoff.date():
                (root / key).write_bytes(file.read_bytes())
                (root / (key + ".json")).write_text(json.dumps(r, sort_keys=True))
        path, record = capture(root, key, url, True)
        records.append(dict(**record, kind="direct"))
        return path, record["status"]

    for key, url in PUBLIC.items():
        remote(key, url)
    for code in FRED_IDS.values():
        files = [p for p in staged.rglob("*.csv") if p.stem.upper() == code]
        if len(files) > 1:
            raise ValueError("Ambiguous external source for " + code)
        if files:
            local(files[0], code, GRAPH + code, "staged")
            continue
        file, status = remote(code, GRAPH + code)
        if status == 503 and b"reset before headers" in file.read_bytes():
            key = code + ".txt"
            local(raw / "index" / key, key, FRED + key, "indexed_public_table")
    local(staged / BOOK, BOOK, BOE, "staged")
    local(work / "history/monthly/USH_CP_M.csv", "USH_CP_M.csv", CP, "history_us")
    pd.DataFrame(records).to_csv(root / "sources.csv", index=False)


def fred(file, code):
    """Require a complete monthly calendar, preserving explicit missing values."""
    if file.suffix == ".txt":
        text = file.read_text(encoding="utf-8")
        needed = ["URL: " + FRED + code + ".txt", "| Series ID | " + code + " |",
                  "| Frequency | Monthly |"]
        span = re.search(r"\| Date Range \| (\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", text)
        if any(item not in text for item in needed) or not span:
            raise ValueError("Missing source identifier or span for " + code)
        rows = re.findall(r"(?m)^\| (\d{4}-\d\d-\d\d) \| ([-.0-9]+) \|", text)
        dates = pd.DatetimeIndex([d for d, _ in rows])
        values = pd.Series([v if v != "." else np.nan for _, v in rows], index=dates)
        start, end = span.groups()
    else:
        frame = pd.read_csv(file, na_values=["."])
        if list(frame) not in [["observation_date", code], ["DATE", code]]:
            raise ValueError("Unexpected FRED columns for " + code)
        dates = pd.DatetimeIndex(frame.iloc[:, 0])
        values = pd.Series(frame[code].values, index=dates)
        start, end = dates.min(), dates.max()
    if not dates.equals(pd.date_range(start, end, freq="MS")):
        raise ValueError("Truncated or non-monthly FRED table " + code)
    return pd.to_numeric(values, errors="raise").dropna()


def official(frame, **criteria):
    selected = frame[frame.FREQ.eq("M")]
    for key, val in criteria.items():
        selected = selected[selected[key].eq(val)]
    if selected.empty or not selected.UNIT_MULT.eq(0).all() or not selected.OBS_STATUS.eq("A").all():
        raise ValueError("Unexpected public monthly metadata " + str(criteria))
    index = pd.to_datetime(selected.TIME_PERIOD, format="%Y-%m")
    return pd.Series(pd.to_numeric(selected.OBS_VALUE).values, index=index).dropna().sort_index()


def british(workbook):
    import openpyxl

    wb = openpyxl.load_workbook(workbook, read_only=True, data_only=True)

    def read(prefix):
        sheet, = [s for s in wb.sheetnames if s.startswith(prefix + ".")]
        return pd.DataFrame(wb[sheet].iter_rows(values_only=True))

    m, w = read("M9"), read("W2")
    wb.close()
    if ("Monthly Average" not in str(m.iloc[6, 3]) or
            "three month" not in " ".join(m[6][:7].astype(str)).lower() or
            "deposits+7 day bills" not in " ".join(w[25][:7].astype(str)).lower()):
        raise ValueError("Unexpected BoE workbook column headings")
    m = m.iloc[7:, :7].dropna(subset=[0, 1, 3, 6])
    dates = pd.to_datetime(m[0].astype(int).astype(str) + " " + m[1], format="%Y %b")
    bill = pd.Series((pd.to_numeric(m[6]) - pd.to_numeric(m[3])).values * 100, index=dates)
    w = w.iloc[7:, :26].dropna(subset=[0, 3])
    dates = pd.to_datetime(w[0], format="mixed", dayfirst=True)
    if dates.duplicated().any() or not dates.is_monotonic_increasing:
        raise ValueError("Non-monotonic Banking Department calendar")
    num = w[[3, 5, 12, 13, 19, 25]].apply(pd.to_numeric)
    num.index = dates
    # Col Z is a ratio even though the workbook formats the cells as percent.
    r = num.loc[num[25].notna()]
    check = r[5] / (r[12] + r[13] + r[19])
    if not np.allclose(r[25], check, atol=1e-7):
        raise ValueError("Unverified reserve ratio in Bank Return")
    last = num.groupby(num.index.to_period("M")).tail(1)
    return bill, last[3], last[25].dropna() * 1e4


def build(work: Path, cutoff: pd.Timestamp, fetch: bool):
    """Build monthly context from genuine observed series and matched pairs."""
    work = Path(work)
    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        cutoff = cutoff.tz_localize("UTC")
    cutoff = cutoff.tz_convert("America/New_York")
    raw = work / "raw" / "boom_extra"
    root = raw / "snapshots" / cutoff.tz_convert("UTC").strftime("%Y%m%dT%H%M%SZ")
    target = work / "history" / "boom_extra"
    target.mkdir(exist_ok=True, parents=True)
    root.mkdir(exist_ok=True, parents=True)
    if fetch and not (root / "sources.csv").exists():
        snapshot(work, raw, root, cutoff)
    receipts = pd.read_csv(root / "sources.csv")
    files, urls, series, rows, gaps = {}, {}, {}, [], list(GAPS)
    for rec in receipts.itertuples(index=False):
        path = root / rec.path
        if sha256(path.read_bytes()).hexdigest() != rec.sha256:
            raise ValueError("Cannot replay changed input " + rec.path)
        if rec.status == 200:
            files[rec.path] = path
            urls[rec.path] = rec.url
        else:
            fallback = (receipts.path == rec.path + ".txt").any()
            reason = "Public table staged." if fallback else "Source unavailable for this build."
            gaps.append((rec.path, rec.url, f"http_{rec.status}", reason))

    def save(asset, x, unit, name, currency, source, warning, detail=""):
        x = x.dropna().sort_index().astype(float)
        x.index = x.index.to_period("M").to_timestamp() + pd.offsets.MonthEnd(0)
        x = x.loc[x.index < cutoff.tz_localize(None).normalize()]
        if x.empty:
            gaps.append((asset, source, "no_completed_months", warning))
            return
        if asset in series or x.index.has_duplicates or not np.isfinite(x).all():
            raise ValueError("Duplicate or invalid monthly input " + asset)
        if unit == "%" and x.min() <= 0:
            raise ValueError("Relative change of a nonpositive observation " + asset)
        x.rename_axis("date").rename("close").to_csv(target / (asset + ".csv"), float_format="%.17g")
        holes = len(pd.period_range(x.index[0], x.index[-1], freq="M")) - len(x)
        rows.append(dict(asset=asset, frequency="monthly", unit=unit, name=name,
                         currency=currency, source=source, warning=warning,
                         detail=(detail + f" {holes} absent months within span.").strip(),
                         first=x.index[0].date(), last=x.index[-1].date(), n=len(x)))
        series[asset], urls[asset] = x, source

    if "bis_fx" in files:
        f = pd.read_csv(files["bis_fx"])
        for region, currency, collection, note in [
            ("CN", "CNY", "E", "BIS period-end onshore yuan reference, ECB in the stimulus window. "
                              "Not the CFETS central parity or offshore CNH."),
            ("JP", "JPY", "E", "BIS period-end yen, European Commission in the bubble window."),
            ("GB", "GBP", "A", "Reciprocal of BIS average GBP per USD. British historical observations "
                              "derive from BoE and overlap the Millennium workbook."),
        ]:
            x = official(f, REF_AREA=region, CURRENCY=currency, COLLECTION=collection)
            pair = "GBPUSD" if currency == "GBP" else "USD" + currency
            save(pair + "_M", 1 / x if currency == "GBP" else x, "%", pair + " monthly reference",
                 pair[3:] + " per " + pair[:3], FX, note + " Separate from NY daily FX.", FX_DOC)
    if "bis_policy" in files:
        f = pd.read_csv(files["bis_policy"])
        x = official(f, REF_AREA="CN", UNIT_MEASURE=368)
        compilation, = f.loc[f.REF_AREA.eq("CN"), "COMPILATION"].unique()
        save("CN1Y_LOAN_M", x * 100, "bp", "China one-year lending benchmark", "CNY", POLICY,
             "Benchmark definition changes from official lending rate to loan prime rate.",
             "BIS monthly end-period. " + compilation)
        # BIS CBPOL metadata gives 8 September 1998 as the last discount
        # rate observation. The September month-end is already a call target.
        discount = f.loc[f.TIME_PERIOD < "1998-09"]
        x = official(discount, REF_AREA="JP", UNIT_MEASURE=368)
        save("JP_DISCOUNT_M", x * 100, "bp", "BoJ official discount rate", "JPY", POLICY,
             "Month-end official discount rate. Ends before the switch to overnight targets.",
             POLICY_DOC)
    if "financial" in files:
        f = pd.read_csv(files["financial"])
        for asset, country, measure, currency, name, note in [
            ("CN10Y_M", "CHN", "IRLT", "CNY", "China long government yield",
             "OECD long rate, approximately ten years. Leaves earlier infrastructure window uncovered."),
            ("CN3M_IB_M", "CHN", "IR3TIB", "CNY", "China three-month interbank rate",
             "Bank funding indicator. No sovereign or issuer-specific risk interpretation."),
            ("JP_CALL_M", "JPN", "IRSTCI", "JPY", "Japan call money rate",
             "OECD overnight rate. Monthly observation includes changes within the month."),
        ]:
            x = official(f, REF_AREA=country, MEASURE=measure, UNIT_MEASURE="PA")
            save(asset, x * 100, "bp", name, currency, RATES, note, "OECD STES " + country + "." + measure)

    if "rba_suppl_zip" in files:
        # Only columns released in the public replication package. Its yield
        # and bank-credit placeholders are deliberately excluded.
        with ZipFile(files["rba_suppl_zip"]) as z:
            model = pd.read_excel(BytesIO(z.read("Eviews_data.xlsx")), sheet_name="eviews",
                                  usecols=["Dates", "tsf", "r007"], index_col="Dates")
        if not model.index.equals(pd.date_range(model.index.min(), model.index.max(), freq="MS")):
            raise ValueError("Incomplete RDP 2019-11 model calendar")
        cite = "Jones and Bowman, RBA RDP 2019-11, Eviews_data.xlsx. Table A1 in " + RBA_META
        save("CN_REPO7_M", model.r007 * 100, "bp", "China weighted seven-day repo rate", "CNY",
             RBA_FILE, "Interbank bond collateral. R007 within the historical study window.",
             cite + " CEIC via RBA.")
        save("CN_TSF_M", model.tsf, "%", "China total social financing", "CNY billions", RBA_FILE,
             "Seasonally adjusted financing stock. Historical research vintage. No splice or issuer spread.",
             cite + " CEIC and RBA.")
    descriptors = {
        "JP_CD3M_M": ("bp", "Japan three-month certificates of deposit", "JPY",
                      "OECD historical CD series. Coverage ends before current period."),
        "JP_TBILL_M": ("bp", "Japan Treasury bill yield", "JPY",
                       "IMF IFS. Tenor not guaranteed to match the CD rate. Historical series only."),
        "UK_BANKRUPT_M": ("%", "Great Britain bankruptcy notices", "count",
                          "Unadjusted London Gazette notices. Legal regime and seasonality affect counts."),
        "US_SECLOANS_M": ("%", "US reporting banks’ loans on securities", "USD billions",
                          "Loans to brokers and others on securities, reporting member banks across 101 cities. "
                          "Reporting form changed during 1934. Broader than margin debt."),
        "US_FAILURES_M": ("%", "US business failures", "count",
                         "Unadjusted Bradstreet's counts. NBER derived some months from quarterly totals through 1908."),
        "US_RAIL_RAW_M": ("bp", "US railroad bond yields", "USD",
                          "Macaulay arithmetic mean, remaining term at least ten years. "
                          "Excludes the potentially interpolated August to December 1914 interval."),
        "US_LONG_M": ("bp", "US long federal bond yield", "USD",
                      "Average of daily yields on callable bonds. Some partially tax exempt. "
                      "Includes Liberty issues early in sample."),
    }
    for asset, code in FRED_IDS.items():
        key = code if code in files else code + ".txt"
        if key not in files:
            continue
        x = fred(files[key], code)
        if asset == "CN_TBILL_CHECK":
            reason = "Historical descriptor alone does not establish an independent risk-free bill."
            if "CN3M_IB_M" in series:
                x.index = x.index + pd.offsets.MonthEnd(0)
                comp = (x * 100 - series["CN3M_IB_M"]).dropna()
                if len(comp) and comp.abs().max() < .01:
                    reason = (f"Matches the three-month interbank rate in all {len(comp)} common months "
                              "within 0.01 bp. Cannot identify an independent sovereign series.")
            gaps.append((asset, urls[key], "rejected", reason))
            continue
        if asset == "US_RAIL_RAW_M":
            # NBER m13019a warns of linear interpolation between July and December.
            x = x[~((x.index.year == 1914) & (x.index.month > 7))]
        unit, name, currency, warning = descriptors[asset]
        save(asset, x * (100 if unit == "bp" else 1), unit, name, currency, urls[key],
             warning, "https://fred.stlouisfed.org/series/" + code)

    if BOOK in files:
        bank_bill, discounts, reserve = british(files[BOOK])
        save("UK_DISC_BANK_M", bank_bill, "bp", "UK prime bill less Bank Rate", "GBP", BOE,
             "Three-month prime bill discount less official rate. Both monthly averages.",
             "Bank of England Millennium workbook, M9 columns G minus D.")
        save("UK_ADVANCES_M", discounts, "%", "BoE discounts and advances", "GBP millions", BOE,
             "Banking Department only. Last weekly return in each month. No inflation adjustment.",
             "Bank of England Millennium workbook, W2 column D.")
        save("UK_RESERVE_M", reserve, "bp", "BoE reserve ratio", "GBP ratio", BOE,
             "Notes and coin relative to deposits and bills. Last weekly return in each month.",
             "Bank of England Millennium workbook, W2 column Z.")
    else:
        gaps.append(("UK_BANKING", BOE, "needs_staging", BOOK))
    if "USH_CP_M.csv" in files:
        p = pd.read_csv(files["USH_CP_M.csv"], parse_dates=["date"]).set_index("date").close
        p.index = p.index + pd.offsets.MonthEnd(0)
        series["USH_CP_M"], urls["USH_CP_M"] = p, CP
    else:
        gaps.append(("USH_CP_M", CP, "needs_history_us", "Run the US monthly history builder first."))

    for asset, left, right, name, currency, warning in [
        ("JP_CD_TBILL_M", "JP_CD3M_M", "JP_TBILL_M", "Japan CD less bill", "JPY",
         "Bank funding proxy. CD and Treasury bill tenor or averaging can differ. No issuer spread."),
        ("US_RAIL_GOV_M", "US_RAIL_RAW_M", "US_LONG_M", "US rail less government yield", "USD",
         "Tax, maturity, coupon and call terms differ. Raw yield gap, without option adjustment."),
        ("US_CP_RAIL_M", "USH_CP_M", "US_RAIL_RAW_M", "US commercial paper less railroad yield", "USD",
         "Short funding relative to long corporate yields. Tenor and credit both differ."),
    ]:
        if left in series and right in series:
            save(asset, series[left] - series[right], "bp", name, currency, urls[left] + " | " + urls[right],
                 warning, left + " minus " + right + ". Identical months only.")
    result = pd.DataFrame(rows, columns=[
        "asset", "frequency", "unit", "name", "currency", "source", "warning",
        "detail", "first", "last", "n",
    ])
    result.to_csv(target / "metadata.csv", index=False)
    pd.DataFrame(gaps, columns=["asset", "source", "status", "detail"]).to_csv(target / "wanted.csv", index=False)
    verify(target, cutoff, series)
    return result


def verify(target, cutoff, inputs):
    """Check the serialized tapes and independently reconstruct paired gaps."""
    metadata = pd.read_csv(target / "metadata.csv")
    if metadata.asset.duplicated().any():
        raise ValueError("Repeated series in monthly metadata")
    tapes = {}
    for row in metadata.itertuples(index=False):
        x = pd.read_csv(target / (row.asset + ".csv"), parse_dates=["date"],
                        float_precision="round_trip").set_index("date").close
        if (len(x) != row.n or not x.index.is_month_end.all() or
                str(x.index.min().date()) != row.first or str(x.index.max().date()) != row.last or
                x.index.max().date() >= cutoff.date() or not x.index.equals(inputs[row.asset].index)):
            raise ValueError("Invalid monthly calendar " + row.asset)
        np.testing.assert_allclose(x, inputs[row.asset], rtol=1e-13, atol=1e-11)
        tapes[row.asset] = x
    if "USH_CP_M" in inputs:
        tapes["USH_CP_M"] = inputs["USH_CP_M"]
    for key, lhs, rhs in [
        ("JP_CD_TBILL_M", "JP_CD3M_M", "JP_TBILL_M"),
        ("US_RAIL_GOV_M", "US_RAIL_RAW_M", "US_LONG_M"),
        ("US_CP_RAIL_M", "USH_CP_M", "US_RAIL_RAW_M"),
    ]:
        if key in tapes:
            dates = tapes[lhs].index.intersection(tapes[rhs].index)
            if not dates.equals(tapes[key].index):
                raise ValueError("Non-synchronous spread " + key)
            np.testing.assert_allclose(tapes[key] + tapes[rhs].loc[dates], tapes[lhs].loc[dates],
                                       rtol=1e-13, atol=1e-10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--cutoff", type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    date = args.cutoff or pd.Timestamp((args.work / "core/as_of.txt").read_text().strip())
    print(build(args.work, date, args.fetch)[["asset", "unit", "first", "last", "n"]].to_string(index=False))
