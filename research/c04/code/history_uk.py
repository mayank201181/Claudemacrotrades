"""Extract the staged Bank of England Millennium workbook's historical levels.

Monthly and annual tapes are separate. All dates are reference periods. Python
date avoids pandas' nanosecond lower bound for the medieval annual indices.
The source workbook stays outside the published research directory.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
import csv
import math
from pathlib import Path
import re
import unicodedata

import openpyxl
from openpyxl.utils import column_index_from_string
import pandas as pd

FILENAME = "a-millennium-of-macroeconomic-data-for-the-uk.xlsx"
SOURCE = "https://www.bankofengland.co.uk/statistics/research-datasets"
MONTHS = dict(zip("jan feb mar apr may jun jul aug sep oct nov dec".split(), range(1, 13)))

# Column guards deliberately read the cached labels. No Excel formulas execute.
# Headers in the detail tabs sometimes predate the last cached observation.
HEAD = {
    "M1": (11, {"E6":"industrial production", "E8":"2012=100", "L8":"% pa",
                "N8":"% pa", "S8":"% pa", "T8":"% pa", "U8":"% pa",
                "V8":"1962=100", "W8":"% pa", "X8":"pps", "Y8":"per £"}),
    "M6": (9, {"K5":"wholesale/producer", "K7":"2010=100", "S5":"consumer price",
               "S7":"2015=100", "Z5":"average weekly earnings", "Z7":"£"}),
    "M9": (8, {"C5":"bank rate", "C7":"end month", "T5":"Treasury bill",
               "T7":"month end", "AE5":"LIBOR", "AE7":"monthly average"}),
    "M10": (7, {"AE4":"10 year yield", "K4":"consol yield", "AC4":"20 year",
                "K6":"averages", "AE6":"monthly average"}),
    "M11": (7, {"AI4":"interpolated", "AI6":"yield", "AJ6":"spread"}),
    "M13": (5, {"V4":"FTSE All-share", "W4":"FTSE industrial", "X3":"spliced monthly",
                "X4":"1962=100"}),
    "M14": (7, {"B3":"foreign currency per £", "B5":"Canadian dollar", "D5":"Euro",
                "G5":"Deutschemark", "J5":"Japanese Yen", "N5":"Swiss Franc",
                "O5":"US dollar", "U3":"BIS", "U4":"nominal", "W4":"real",
                "U5":"narrow", "W5":"narrow", "W6":"2010=100"}),
    "M15": (7, {"C1":"$/£", "C4":"per £", "C5":"Craighead"}),
    "A1": (8, {"L4":"composite estimate", "L6":"2013=100", "M6":"growth rate",
               "AB4":"unemployment", "AM4":"oil prices", "AM6":"per barrel",
               "AO4":"consumer price index", "AP4":"consumer price inflation",
               "AU4":"medium-term", "AV4":"consols", "AZ4":"share prices",
               "BB4":"real $/£", "BB6":"1913=100", "BH4":"Bank of England balance sheet",
               "BI6":"% of nominal GDP", "BS4":"net lending", "BT6":"% of nominal GDP",
               "BU4":"public sector debt", "BV6":"measure 1", "CB4":"current account",
               "CC6":"% of nominal GDP"}),
}


@dataclass(frozen=True)
class Series:
    stem: str
    sheet: str
    col: str
    unit: str
    name: str
    note: str
    yoy: bool = False

    @property
    def annual(self):
        return self.sheet.startswith("A")

    @property
    def asset(self):
        return "BOE_" + self.stem + ("_A" if self.annual else "_M")


SPECS = [
    Series("BANK", "M9", "C", "bp", "UK official rate",
           "Month-end Bank Rate and predecessor policy-rate conventions, including the lending-rate and repo eras."),
    Series("TBILL", "M9", "T", "bp", "UK Treasury bill rate",
           "Month-end allotment and tender discount-rate composite."),
    Series("LIBOR3M", "M9", "AE", "bp", "Sterling three-month LIBOR",
           "Monthly mean of the historic sterling interbank rate."),
    Series("GILT", "M10", "AE", "bp", "UK medium and 10Y gilt yield",
           "Publisher composite. Early monthly estimates interpolate quarterly yields. Later redemption and zero yields."),
    Series("CONSOL", "M10", "K", "bp", "UK consols and long yields",
           "Publisher composite of long yields. Mixes end-of-month and average observations. Ends with a 20Y spot rate."),
    Series("CORP", "M11", "AI", "bp", "Sterling corporate bond yield",
           "Publisher reconstruction with interpolated periods. Changes in issuer mix and quotation basis."),
    Series("CREDIT", "M11", "AJ", "bp", "Sterling corporate bond spread",
           "Publisher reconstruction with interpolated periods. Benchmark and option treatment vary. Input in percentage points."),
    Series("SHARES", "M13", "X", "%", "UK share prices",
           "Publisher chain of changing share baskets, later FTSE All-Share. April 1962 base 100. Excludes dividends."),
    Series("INDUSTRIAL", "M13", "W", "%", "UK industrial shares",
           "Financial Times industrial price index excluding financials. April 1962 base 100."),
    Series("GBPUSD", "M15", "C", "%", "Sterling in US dollars",
           "USD per GBP. Historical composite, mixed month-end and average. Direct M14 O continuation after the linked overlap."),
    Series("GBPJPY", "M14", "J", "%", "Sterling in yen", "Monthly average JPY per GBP."),
    Series("GBPCHF", "M14", "N", "%", "Sterling in Swiss francs", "Monthly average CHF per GBP."),
    Series("GBPCAD", "M14", "B", "%", "Sterling in Canadian dollars", "Monthly average CAD per GBP."),
    Series("GBPDEM", "M14", "G", "%", "Sterling in German marks", "Monthly average DEM per GBP. Ends at currency transition."),
    Series("GBPEUR", "M14", "D", "%", "Sterling in euros", "Monthly average EUR per GBP. Euro series alone."),
    Series("NEER", "M14", "U", "%", "Sterling nominal effective index",
           "BIS narrow monthly index, 2010 base 100."),
    Series("REER", "M14", "W", "%", "Sterling real effective index",
           "BIS narrow monthly index, 2010 base 100."),
    Series("CPI", "M6", "S", "%", "UK consumer prices",
           "Historical consumer and living-cost series. NSA index, 2015 base 100."),
    Series("CPIYOY", "M6", "S", "pp", "UK consumer inflation",
           "Percent change in the unadjusted consumer price index over exactly 12 months.", True),
    Series("PPI", "M6", "K", "%", "UK wholesale and producer prices",
           "Historical composite of wholesale and producer prices. NSA index, 2010 base 100."),
    Series("PPIYOY", "M6", "K", "pp", "UK wholesale and producer inflation",
           "Percent change in the unadjusted price index over exactly 12 months.", True),
    Series("WAGES", "M6", "Z", "%", "UK weekly earnings",
           "Spliced seasonally adjusted weekly earnings in pounds sterling."),
    Series("IP", "M1", "E", "%", "UK industrial output",
           "Seasonally adjusted index, 2012 base 100. Wartime gap retained."),
    Series("CPI", "A1", "AO", "%", "English and UK consumer prices",
           "Annual historical composite across different periods and geographies. Index, 2015 base 100."),
    Series("CPIYOY", "A1", "AP", "pp", "English and UK consumer inflation",
           "Publisher annual percent change in A1 AO. Historical baskets change."),
    Series("GDP", "A1", "L", "%", "English and UK real output",
           "Factor-cost output index, 2013 base 100. Early England and later geographically consistent UK."),
    Series("GDPYOY", "A1", "M", "pp", "English and UK real output growth",
           "Publisher annual percent change in A1 L. Geographic and reconstruction breaks."),
    Series("UNEMP", "A1", "AB", "pp", "UK unemployment",
           "Annual rate in percent. Early British estimates are approximate."),
    Series("OIL", "A1", "AM", "%", "Historical oil price",
           "Annual US dollars per barrel. Historical crude composite, no continuous futures claim."),
    Series("GILT", "A1", "AU", "bp", "UK medium and 10Y government yield",
           "Calendar-year average, includes early medium-dated issues."),
    Series("CONSOL", "A1", "AV", "bp", "UK long government yields",
           "Annual average. Earlier issue and annuity yields precede historical consols."),
    Series("SHARES", "A1", "AZ", "%", "UK annual share prices",
           "Separate annual construction from A31 W. Year-end levels, April 1962 base 100."),
    Series("REALGBPUSD", "A1", "BB", "%", "Real sterling against the dollar",
           "CPI-based annual real exchange-rate index, 1913 base 100, from A33 C."),
    Series("BALANCE", "A1", "BI", "pp", "Bank of England balance sheet",
           "Consolidated balance sheet as a percentage of nominal GDP."),
    Series("FISCAL", "A1", "BT", "pp", "UK public sector net lending",
           "Percent of nominal GDP. Negative indicates borrowing. Early central-government coverage."),
    Series("DEBT", "A1", "BV", "pp", "UK public sector debt",
           "Workbook measure 1, par debt as percent of nominal GDP. Historical boundaries vary."),
    Series("CURRENT", "A1", "CC", "pp", "UK current account",
           "Balance as a percentage of comparable nominal GDP. Early estimates cover Great Britain."),
]


def _normal(x):
    return " ".join(unicodedata.normalize("NFKC", str(x)).lower().split())


def _date(row, tab):
    if tab == "M14":
        if isinstance(row[0], (date, datetime)):
            return date(row[0].year, row[0].month, 1)
        return None
    if not isinstance(row[0], (int, float)) or int(row[0]) != row[0]:
        return None
    year = int(row[0])
    if tab.startswith("A"):
        return date(year, 1, 1)
    month = MONTHS.get(_normal(row[1])[:3])
    return date(year, month, 1) if month else None


# All dates in the M1 summary must agree with the more complete sheets.
M1_LINKS = {
    "G": ("M6", "K"), "H": ("M6", "S"),
    "L": ("M9", "C"), "N": ("M9", "T"), "S": ("M9", "AE"),
    "T": ("M10", "AE"), "U": ("M10", "K"),
    "W": ("M11", "AI"), "X": ("M11", "AJ"),
    "V": ("M13", "X"), "Y": ("M15", "C"),
}


def _validate_links(data):
    for key, detail in M1_LINKS.items():
        top = data["M1", key]
        tape = data[detail]
        if not top or any(d not in tape or tape[d][0] != x[0] for d, x in top.items()):
            raise ValueError(f"Summary and detailed history disagree at M1 {key}")
    for level, growth in [("AO", "AP"), ("L", "M")]:
        x = data["A1", level]
        for d, (y, _) in data["A1", growth].items():
            lag = d.replace(year=d.year - 1)
            if abs((x[d][0] / x[lag][0] - 1) * 100 - y) > 1e-9:
                raise ValueError(f"Annual growth mismatch in A1 {growth}")


def _read(path):
    needed = defaultdict(set)
    for s in SPECS:
        needed[s.sheet].add(s.col)
    needed["M14"].add("O")
    needed["M1"].update(M1_LINKS)
    bycol = defaultdict(dict)
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        for tab, cols in needed.items():
            name, = [x for x in book.sheetnames if x.startswith(tab + ".")]
            sh = book[name]
            first, gates = HEAD[tab]
            indexes = {key: column_index_from_string(key) - 1 for key in cols}
            stream = sh.iter_rows(values_only=True)
            header = [next(stream) for _ in range(first - 1)]
            for address, text in gates.items():
                col, row = re.fullmatch(r"([A-Z]+)(\d+)", address).groups()
                value = header[int(row) - 1][column_index_from_string(col) - 1]
                if _normal(text) not in _normal(value):
                    raise ValueError(f"Unexpected workbook label {tab}!{address}")
            for rownum, row in enumerate(stream, first):
                stamp = _date(row, tab)
                if stamp is None:
                    continue
                for col, j in indexes.items():
                    x = row[j]
                    if not isinstance(x, (float, int)) or not math.isfinite(x):
                        continue
                    tape = bycol[tab, col]
                    if stamp in tape:
                        raise ValueError(f"Duplicate date {tab}!{col}{rownum}")
                    tape[stamp] = (float(x), rownum)
    finally:
        book.close()
    _validate_links(bycol)
    return bycol


def _series(s, bycol):
    tape = bycol[s.sheet, s.col]
    vals = {stamp: obs[0] for stamp, obs in tape.items()}
    keys = sorted(vals)
    reference = f"{s.sheet}!{s.col}{tape[keys[0]][1]}:{s.col}{tape[keys[-1]][1]}"
    if s.stem == "GBPUSD":
        # The M15 tail is already a direct link to M14 O in this edition.
        # Extend that exact series only after a complete identical trailing year.
        newer = bycol["M14", "O"]
        common = keys[-12:]
        if len(common) < 12 or any(k not in newer or vals[k] != newer[k][0] for k in common):
            raise ValueError("Unverified sterling tail")
        extra = sorted(day for day in newer if day > keys[-1])
        if extra:
            vals.update({d: newer[d][0] for d in extra})
            reference += f" + M14!O{newer[extra[0]][1]}:O{newer[extra[-1]][1]}"
    if s.yoy:
        levels = vals
        vals = {}
        for stamp, level in levels.items():
            lag = stamp.replace(year=stamp.year - 1)
            if lag in levels and levels[lag] > 0:
                vals[stamp] = 100.0 * (level / levels[lag] - 1.0)
    if s.unit == "bp":
        vals = {d: x * 100 for d, x in vals.items()}
    if s.unit == "%" and min(vals.values()) <= 0:
        raise ValueError(f"Non-positive price or index for {s.asset}")
    return sorted(vals.items()), reference


def build(staged: Path, target: Path):
    src = Path(staged) / FILENAME
    target = Path(target)
    data = _read(src)
    records = []
    for spec in SPECS:
        series, ref = _series(spec, data)
        freq = "annual" if spec.annual else "monthly"
        out = target / freq / (spec.asset + ".csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(("date", "close"))
            writer.writerows((d.isoformat(), format(x, ".17g")) for d, x in series)
        first, last = series[0][0], series[-1][0]
        span = last.year - first.year
        if not spec.annual:
            span = 12 * span + last.month - first.month
        holes = span + 1 - len(series)
        records.append(dict(asset=spec.asset, frequency=freq, unit=spec.unit, name=spec.name,
                            source=SOURCE, detail=f"{ref}. {spec.note} Missing periods within span {holes}.",
                            first=first.isoformat(), last=last.isoformat(), n=len(series)))
    frame = pd.DataFrame(records)
    if frame.asset.duplicated().any():
        raise ValueError("Duplicate historical identifiers")
    frame.to_csv(target / "coverage_uk.csv", index=False)
    return frame


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("staged", type=Path)
    p.add_argument("target", type=Path)
    args = p.parse_args()
    print("Source SHA-256", sha256((args.staged / FILENAME).read_bytes()).hexdigest())
    print(build(**vars(args))["asset frequency unit first last n".split()].to_string(index=False))
