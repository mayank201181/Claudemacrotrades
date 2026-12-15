"""Monthly US CPI-U and public credit proxies. No market matches or trades.

Call after history_us.py and macro_source.py. Annualized rates and differences
are in basis points. Reference dates identify months, never release timestamps.
Raw source files, normalized histories and metadata are private by default.
"""
from __future__ import annotations

import argparse
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

if __package__:
    from .fred_refresh import checked_file, guard_receipt
else:
    from fred_refresh import checked_file, guard_receipt

FRED = "https://fred.stlouisfed.org/"
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
BOND = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"
BOND_NOTE = ("https://www.federalreserve.gov/econres/notes/feds-notes/"
             "updating-the-recession-risk-and-the-excess-bond-premium-20161006.html")
BOND_METHOD = ("https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/"
               "recession-risk-and-the-excess-bond-premium-20160408.html")
RIGHTS = "https://www.federalreserve.gov/disclaimer.htm"
BLS = "U.S. Bureau of Labor Statistics"
NBER = "National Bureau of Economic Research"
CPI = "CPIAUCNS"
NOTE = "M1329AUSM193NNBR"
ACCEPT = "M13007US35620M156NNBR"
LONG = "M1333AUSM156NNBR"
PAPER = "M13002US35620M156NNBR"
RAIL = "M13019USM156NNBR"
HEADERS = {CPI: (BLS, "Index 1982-1984=100"), NOTE: (NBER, "Percent per Annum"),
           ACCEPT: (NBER, "Percent"), LONG: (NBER, "Percent")}
H15_KEYS = {
    "RIFSGFSM03_N.M": "bill",
    "H0.RIFSPPFM03_N.M": "finance",
    "RIFSPPFAAD90_N.M": "aa_finance",
    "H1.RIFLGFY10P_N.M": "long_legacy",
}
CAPTURE = "Latest available source history. No point-in-time claim."


def _clock(cutoff):
    stamp = pd.Timestamp(cutoff)
    stamp = stamp.tz_localize("UTC") if stamp.tz is None else stamp.tz_convert("UTC")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(cutoff)):
        stamp += pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    return stamp


def _read_fred(work, code, stamp, fetch):
    """Use direct or staged FRED CSV. Retained indexed tables are replay-only.

    Indexed tables must contain the exact FRED headers and full date range.
    Validate all reference months, including the BLS missing month.
    """
    root = work / "raw" / "macro_extra"
    dest = root / stamp.strftime("%Y%m%dT%H%M%SZ")
    direct = FRED + "graph/fredgraph.csv?id=" + code
    table = FRED + "data/" + code
    index = root / "index" / (code + ".txt")
    stage = work / "staged" / "history" / (code + ".csv")
    file = dest / (code + ".csv")
    receipt = file.with_suffix(".json")
    if fetch and not receipt.exists() and not stage.exists():
        dest.mkdir(parents=True, exist_ok=True)
        info = {"request": direct, "status": "", "sha256": ""}
        try:
            r = requests.get(direct, timeout=40, allow_redirects=False)
            info["status"] = str(r.status_code)
            if r.status_code == 200:
                info["sha256"] = sha256(r.content).hexdigest()
                file.write_bytes(r.content)
        except requests.exceptions.RequestException as e:
            info["status"] = type(e).__name__
        info["retrieved_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        receipt.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    info = json.loads(receipt.read_text()) if receipt.exists() else {}
    if info and info["request"] != direct:
        raise ValueError("Unexpected FRED source " + code)
    guard_receipt(info, code, fetch=fetch, indexed=index.is_file() and not stage.exists())
    updated = ""
    if info.get("status") == "200" or stage.is_file():
        mode = "direct" if info.get("status") == "200" else "staged"
        path = file if mode == "direct" else stage
        if mode == "staged":
            checked_file(stage, stamp)
        payload = path.read_bytes()
        if mode == "direct" and info["sha256"] != sha256(payload).hexdigest():
            raise ValueError("FRED CSV digest mismatch")
        frame = pd.read_csv(BytesIO(payload), dtype=str)
        if list(frame) not in (["observation_date", code], ["DATE", code]):
            raise ValueError("Unexpected CSV columns " + code)
    elif not fetch and index.is_file():
        mode = "indexed public FRED table"
        payload = index.read_bytes()
        text = payload.decode("utf-8")
        source, unit = HEADERS[code]
        expected = (f"URL: {table}\n", f"| Series ID | {code} |", f"| Source | {source} |",
                    "| Frequency | Monthly |", f"| Units | {unit} |",
                    "| Seasonal Adjustment | Not Seasonally Adjusted |")
        if not all(k in text for k in expected):
            raise ValueError("Indexed FRED metadata mismatch " + code)
        a, b = re.search(r"\| Date Range \| ([\d-]+) to ([\d-]+) \|", text).groups()
        clock, tz = re.search(r"\| Last Updated \| (.+?) (C[DS]T) \|", text).groups()
        t = pd.to_datetime(clock, format="%Y-%m-%d %I:%M %p").tz_localize("America/Chicago")
        if t.tzname() != tz or t > stamp:
            raise ValueError("The selected FRED snapshot is later than the cutoff")
        updated = t.tz_convert("UTC").isoformat()
        pairs = re.findall(r"(?m)^\| (\d{4}-\d{2}-\d{2}) \| ([\d.+-]+) \|$", text)
        if not pairs or (pairs[0][0], pairs[-1][0]) != (a, b):
            raise ValueError("Incomplete indexed FRED range " + code)
        frame = pd.DataFrame(pairs, columns=["observation_date", code])
    else:
        raise FileNotFoundError(f"Missing {code}. Stage the public series CSV from {direct}")
    dates = pd.DatetimeIndex(pd.to_datetime(frame.iloc[:, 0], format="%Y-%m-%d"))
    if not len(dates) or not pd.date_range(dates[0], dates[-1], freq="MS").equals(dates):
        raise ValueError("Truncated or misaligned reference calendar " + code)
    s = pd.Series(pd.to_numeric(frame[code].replace(".", np.nan)).values, index=dates, name=code)
    if not np.isfinite(s.dropna()).all() or (code == CPI and s.dropna().le(0).any()):
        raise ValueError("Invalid observation " + code)
    record = dict(code=code, source=table if mode.startswith("indexed") else direct,
                  method=mode, updated_utc=updated,
                  sha256=sha256(payload).hexdigest(), direct=direct,
                  direct_status=info.get("status", ""), stage_as=code + ".csv")
    return (s if code == CPI else 100 * s), record


def _h15(work):
    """Read the shared, previously downloaded H.15 release in place."""
    root = work / "raw" / "macro" / "additional"
    key = "raw/H15.zip"
    entry = pd.read_csv(root / "sources.csv").set_index("path").loc[key]
    path = root / key
    if sha256(path.read_bytes()).hexdigest() != entry.sha256 or entry.url != H15:
        raise ValueError("Shared H.15 URL or checksum mismatch")
    result = {}
    with ZipFile(path) as book, book.open("H15_data.xml") as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith("}Series"):
                continue
            code = node.get("SERIES_NAME")
            if code in H15_KEYS:
                if (node.get("FREQ") != "129" or node.get("UNIT_MULT") != "1"
                        or H15_KEYS[code] in result):
                    raise ValueError("Unexpected H.15 unit or series " + code)
                observations = [(x.get("TIME_PERIOD"), float(x.get("OBS_VALUE")))
                                for x in node.findall("{*}Obs") if x.get("OBS_STATUS") == "A"]
                end = pd.DatetimeIndex(pd.to_datetime([k for k, _ in observations]))
                if not (end.is_unique and end.is_monotonic_increasing and end.is_month_end.all()):
                    raise ValueError("Invalid H.15 date keys " + code)
                s = pd.Series([100 * x for _, x in observations], index=end.to_period("M").to_timestamp())
                result[H15_KEYS[code]] = s.asfreq("MS")
            node.clear()
    if set(result) != set(H15_KEYS.values()):
        raise ValueError("H.15 release missing a required series")
    return result, dict(code="H15", source=H15, method="shared H.15 DDP", updated_utc="",
                        sha256=entry.sha256, direct=H15, direct_status="200", stage_as="")


def _bonds(work, stamp, fetch):
    """Archive the Board's monthly staff series with its HTTP modification timestamp.

    Only the two published aggregates are used. Their full histories can revise.
    Keep this separate from the dated ledger of official statistical releases.
    """
    dest = work / "raw" / "macro_extra" / stamp.strftime("%Y%m%dT%H%M%SZ")
    file = dest / "ebp_csv.csv"
    receipt = file.with_suffix(".json")
    if fetch and not receipt.exists():
        dest.mkdir(parents=True, exist_ok=True)
        r = requests.get(BOND, timeout=40, allow_redirects=False)
        if r.status_code != 200 or not r.headers.get("Last-Modified"):
            raise ValueError("Missing Board credit release or modification timestamp")
        updated = pd.Timestamp(parsedate_to_datetime(r.headers["Last-Modified"])).tz_convert("UTC")
        info = dict(request=BOND, status="200", sha256=sha256(r.content).hexdigest(),
                    updated_utc=updated.isoformat(), retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat())
        file.write_bytes(r.content)
        receipt.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    payload = file.read_bytes()
    info = json.loads(receipt.read_text())
    if (info["request"] != BOND or info["status"] != "200"
            or info["sha256"] != sha256(payload).hexdigest()):
        raise ValueError("Board credit URL or receipt mismatch")
    updated = pd.Timestamp(info["updated_utc"])
    if updated > stamp:
        raise ValueError("Board credit file updated after cutoff. Use the archived snapshot.")
    df = pd.read_csv(BytesIO(payload), parse_dates=["date"], float_precision="round_trip")
    if list(df) != ["date", "gz_spread", "ebp", "est_prob"]:
        raise ValueError("Changed Board credit CSV format")
    d = df.set_index("date")[["gz_spread", "ebp"]]
    if (not len(d) or not d.index.equals(pd.date_range(d.index[0], d.index[-1], freq="MS"))
            or np.isinf(d.to_numpy()).any() or (d.gz_spread.dropna() <= 0).any()
            or d.index[-1] >= updated.tz_convert("America/New_York").tz_localize(None).to_period("M").start_time):
        raise ValueError("Unexpected Board credit data or month")
    return 100 * d, dict(code="GZ_EBP", source=BOND, method="Board staff monthly CSV",
                         updated_utc=info["updated_utc"], sha256=info["sha256"],
                         direct=BOND, direct_status=info["status"], stage_as="")


def _history(work, asset, code):
    root = work / "history"
    coverage = pd.read_csv(root / "coverage_us.csv").set_index("asset").loc[asset]
    path = root / "monthly" / (asset + ".csv")
    df = pd.read_csv(path, parse_dates=["date"], float_precision="round_trip")
    if (len(df) != coverage.n or coverage.unit != "bp" or code not in coverage.source
            or df.date.duplicated().any() or not df.date.is_monotonic_increasing
            or not df.date.dt.is_month_start.all()):
        raise ValueError("Unexpected prior NBER input " + asset)
    return df.set_index("date").close.asfreq("MS"), dict(
        code=code, source=coverage.source, method="history_us.py private derivative",
        updated_utc="", sha256=sha256(path.read_bytes()).hexdigest(),
        direct="", direct_status="", stage_as="")


def _stitch(old, new):
    """Switch once. Never replace a gap in the newer series from an earlier source."""
    first = new.index[0]
    if first <= old.index[0] or first > old.index[-1] + pd.offsets.MonthBegin(1):
        raise ValueError("Insufficient overlap to make the declared source transition")
    return pd.concat([old.loc[old.index < first], new]).asfreq("MS")


def _shared(left, right):
    idx = left.index.intersection(right.index)
    if not len(idx):
        raise ValueError("No common monthly references")
    return (left.loc[idx] - right.loc[idx]).round(9)


def _link(*series):
    return " ".join(H15 if k == "H15" else FRED + "series/" + k for k in series)


def _check_cpi(work, latest, yoy, stamp):
    """Only dated BLS releases may supply the clock for the BLS comparison."""
    events = work / "core" / "macro" / "inflation.csv"
    if not events.is_file():
        events = work / "a" / "macro" / "inflation.csv"  # earlier private captures
    if not events.is_file():
        return ""
    d = pd.read_csv(events, parse_dates=["reference"])
    d = d[pd.to_datetime(d.available_utc, utc=True) <= stamp]
    if not len(d):
        return ""
    # The ledger can extend beyond the pinned BLS history using OECD first
    # editions. Those values and publication bounds do not date the BLS print.
    d = d.loc[d.reference.eq(latest) & d.source.str.startswith("BLS NSA CPI-U", na=False)]
    if d.empty:
        return ""
    ref = d.iloc[-1]
    change = yoy.diff(6).loc[latest]
    if not np.isclose(change, ref.value, atol=1e-9, rtol=0, equal_nan=True):
        raise ValueError("Latest CPI does not agree with the C01 event ledger")
    return ref.available_utc


def build(work: Path, cutoff: pd.Timestamp, fetch: bool):
    """Emit monthly reference series and a compact source and timing audit."""
    work, stamp = Path(work), _clock(cutoff)
    out = work / "history" / "macro_extra"
    out.mkdir(parents=True, exist_ok=True)
    data, log, rows = {}, [], []
    for code in HEADERS:
        data[code], receipt = _read_fred(work, code, stamp, fetch)
        log.append(receipt)
    for asset, code in (("USH_CP_M", PAPER), ("USH_RAIL_YIELD_M", RAIL)):
        data[code], receipt = _history(work, asset, code)
        log.append(receipt)
    rates, receipt = _h15(work)
    log.append(receipt)
    bonds, bond_record = _bonds(work, stamp, fetch)
    log.append(bond_record)
    last_month = (stamp.tz_convert("America/New_York").tz_localize(None).to_period("M") - 1).start_time

    def save(asset, title, unit, series, sources, detail, release="", updated=""):
        s = series.loc[:last_month].asfreq("MS").rename("close").rename_axis("date")
        if not len(s.dropna()) or not np.isfinite(s.dropna()).all():
            raise ValueError("Empty or nonfinite monthly series " + asset)
        s.to_csv(out / (asset + ".csv"), float_format="%.15g")
        gaps = " ".join(s.index[s.isna()].strftime("%Y-%m"))
        rows.append(dict(asset=asset, name=title, frequency="monthly", unit=unit,
                         first=s.first_valid_index().date(), last=s.last_valid_index().date(),
                         n=s.count(), missing=gaps, latest_release_utc=release,
                         source_updated_utc=updated, vintage=CAPTURE, source=sources, detail=detail))

    prices = data[CPI].loc[:last_month]
    yoy = (100 * (prices / prices.shift(12) - 1)).iloc[12:]
    cpi_release = _check_cpi(work, prices.last_valid_index(), yoy, stamp)
    hint = "BLS CPI-U, all items, US city average, NSA. No interpolation. "
    save("CPI", "US consumer price index", "index", prices, _link(CPI),
         hint + "Index base 1982–1984 = 100. Dates are reference months.", cpi_release, log[0]["updated_utc"])
    save("CPI_YOY", "US consumer inflation, 12 months", "percent", yoy, _link(CPI),
         hint + "Percentage change over 12 calendar months. Either missing endpoint removes the change.",
         cpi_release, log[0]["updated_utc"])

    staff = ("Board of Governors, Favara, Gilchrist, Lewis and Zakrajšek (2016), FEDS Notes. "
             "Staff estimates in percentage points × 100. Monthly updates began in 2016. "
             "The usual target is after 10 am on the fourth business day of the following month. "
             "FOMC blackout periods and source delays can postpone publication. "
             "Source timestamp is the CSV Last-Modified header. No exact release time is inferred. "
             "The entire history may revise. Some input suppliers changed in September 2026 "
             "without a methodology change. Attribute derived comparisons to the Board. "
             "Keep private the source files and underlying third-party material.")
    links = " ".join([BOND, BOND_NOTE, BOND_METHOD, RIGHTS])
    save("GZ_SPREAD", "Gilchrist–Zakrajšek corporate bond spread", "bp",
         bonds.gz_spread, links, "Simple mean of US nonfinancial senior unsecured bond spreads "
         "over synthetic risk-free bonds with matching cash flows. " + staff,
         updated=bond_record["updated_utc"])
    save("EBP", "Excess bond premium", "bp", bonds.ebp, links,
         "GZ spread less the estimated component attributable to expected defaults. "
         "This residual and the GZ spread share the same bonds. " + staff,
         updated=bond_record["updated_utc"])

    finance = _stitch(rates["finance"], rates["aa_finance"])
    cp = _stitch(data[PAPER], finance)
    government = _stitch(data[NOTE], rates["bill"])
    onsets = [x.index[0] for x in (rates["bill"], rates["finance"], rates["aa_finance"])]
    schedule = (f"Secondary-market 3m bill from {onsets[0]:%Y-%m}. "
                f"Directly placed 3m finance paper from {onsets[1]:%Y-%m}, "
                f"90-day AA financial commercial paper from {onsets[2]:%Y-%m}. "
                "Each switch is unadjusted. Do not infer a market shock across a change in instrument.")
    overlap = (rates["aa_finance"] - rates["finance"]).abs().dropna()
    early = (data[PAPER] - rates["finance"]).abs().dropna()
    if not len(overlap) or overlap.max() > 1.00001 or not len(early):
        raise ValueError("Recheck the finance paper transition")
    save("CP_BILL", "US 3m finance paper less 3m bill", "bp",
         _shared(finance, rates["bill"]), _link("H15"),
         "H.15 monthly discount rates. " + schedule +
         f" Finance paper series overlap for {len(overlap)} months, maximum gap {overlap.max():.2f} bp.")
    save("CP_GOV", "US paper less short Treasury, historical composite", "bp",
         _shared(cp, government), _link(PAPER, NOTE, "H15"),
         "NBER prime paper in New York versus Treasury notes and certificates. Maturities vary. "
         "The notes generally run 3–6 months. April–June 1928 use 6–9 month certificates. " + schedule +
         f" The median absolute gap between NBER paper and direct finance paper is {early.median():.2f} bp "
         f"over {len(early)} common months. Use within-era changes and respect instrument transitions.")
    save("CP_ACCEPT", "NY prime paper less 90-day prime bankers' acceptances", "bp",
         _shared(data[PAPER], data[ACCEPT]), _link(PAPER, ACCEPT),
         "NBER. Both legs are private obligations. Acceptance rates are weekly averages, then daily "
         "quotations from 1951. Prime paper terms change. This comparison has no sovereign leg.")
    save("RAIL_GOV", "High-grade railroad less long-term US government yield", "bp",
         _shared(data[RAIL], data[LONG]), _link(RAIL, LONG),
         "NBER. Macaulay high-grade rail yield adjusted for economic drift less partially tax-exempt "
         "long Treasuries. The government sample includes Liberty issues until 1925 and call terms change. "
         "The yield difference includes tax, term and call effects.")
    old = (data[LONG]-rates["long_legacy"]).abs().dropna()
    if len(old) < 12 or old.median() > 1:
        raise ValueError("Check the long Treasury leg against the H.15 composite")
    _segments(out, data, rates, last_month)
    result = pd.DataFrame(rows)
    result.to_csv(out / "metadata.csv", index=False)
    audit = pd.DataFrame(log)
    audit.to_csv(out / "sources.csv", index=False)
    wanted = audit.loc[~audit.direct_status.isin(["", "200"]),
                       ["code", "direct", "stage_as", "direct_status", "method"]].copy()
    wanted.rename(columns={"direct": "url", "direct_status": "status"}).to_csv(out / "wanted.csv", index=False)
    return result


def _segments(output, data, rates, last_month):
    """Separate government and private-leg source blocks, with explicit basis breaks."""
    cuts = [
        (data[NOTE].index[0], "NBER NY prime paper", "Treasury notes/certificates", "Mid-month week sample"),
        (pd.Timestamp("1922-01"), "NBER NY prime paper", "Treasury notes/certificates", "Daily average"),
        (pd.Timestamp("1924-01"), "NBER 4–6m paper", "Treasury notes/certificates", "Prime double and single names"),
        (pd.Timestamp("1928-04"), "NBER 4–6m paper", "Treasury certificates", "6–9m government tenor"),
        (pd.Timestamp("1928-07"), "NBER 4–6m paper", "Treasury notes/certificates", "3–6m government tenor"),
        (rates["bill"].index[0], "NBER 4–6m paper", "3m secondary bill", "H.15 bill leg"),
        (pd.Timestamp("1942-01"), "NBER 60–90d prime bills", "3m secondary bill", "Dealer offers"),
        (rates["finance"].index[0], "3m direct finance paper", "3m secondary bill", "H.15 discount quotes"),
        (rates["aa_finance"].index[0], "AA financial CP 90d", "3m secondary bill", "H.15 fitted CP rates"),
    ]
    last = min(last_month, rates["aa_finance"].index[-1], rates["bill"].index[-1])
    rows = []
    for i, (first, paper, sovereign, note) in enumerate(cuts):
        end = min(last, cuts[i+1][0] - pd.offsets.MonthBegin(1)) if i+1 < len(cuts) else last
        if first <= end:
            rows.append(dict(first=first.date(), last=end.date(), paper=paper, sovereign=sovereign, note=note))
    pd.DataFrame(rows).to_csv(output / "cp_gov_segments.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("cutoff")
    parser.add_argument("--fetch", action="store_true")
    df = build(**vars(parser.parse_args()))
    print(df[["asset", "first", "last", "n", "missing"]].to_string(index=False))
