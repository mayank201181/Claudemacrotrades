"""German heavy-truck motorway mileage, daily KSB series from Destatis report 5421901.

The weekly workbook contains two different daily series and a *centred* seven-day
average. Use the single-day seasonally and calendar adjusted column only.
The Alt job has xlrd for EIA .xls but no openpyxl. Read this one OOXML table
directly with the standard library and reject layout changes.
"""
import datetime as dt
import io
import math
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd

from .http import get

REPORT = ("https://www.destatis.de/DE/Themen/Branchen-Unternehmen/Industrie-Verarbeitendes-Gewerbe/"
          "Publikationen/Downloads-Konjunktur/statistischer-bericht-lkw-maut-fahrleistungsindex-5421901")
URL = REPORT + ".xlsx?__blob=publicationFile"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def parse(body):
    with ZipFile(io.BytesIO(body)) as book:
        def xml(name):
            if book.getinfo(name).file_size > 12_000_000:
                raise ValueError("Destatis: oversized worksheet")
            return ET.fromstring(book.read(name))

        workbook = xml("xl/workbook.xml")
        props = workbook.find("{*}workbookPr")
        if props is not None and props.get("date1904", "0") not in ("0", "false"):
            raise ValueError("Destatis: unexpected date system")
        sheet = workbook.find(".//{*}sheet[@name='42191-b01']")
        if sheet is None:
            raise ValueError("Destatis: missing table 42191-b01")
        links = xml("xl/_rels/workbook.xml.rels")
        target = next(r.attrib["Target"] for r in links if r.get("Id") == sheet.attrib[RID])
        rows = xml("xl/" + target).find("{*}sheetData")
        strings = ["".join(i.itertext()).strip() for i in xml("xl/sharedStrings.xml")]

    if [r.get("r") for r in rows[:4]] != ["1", "2", "3", "4"]:
        raise ValueError("Destatis: missing table headers")
    out = {}
    for row in rows:
        n = int(row.get("r"))
        cells = {c.get("r")[:-len(str(n))]: c for c in row.findall("{*}c")}

        def label(col):
            c = cells[col]
            return strings[int(c.findtext("{*}v"))] if c.get("t") == "s" else ""

        if n == 1 and not ("Lkw-Maut-Fahrleistungsindex" in label("A") and "2021=100" in label("A")):
            raise ValueError("Destatis: series or base year changed")
        if n < 4:
            continue
        if n == 4:
            if label("A") != "Datum" or label("E") != "Kalender- und saisonbereinigt (KSB)":
                raise ValueError("Destatis: date or adjusted column changed")
            continue
        if label("A") == "Ende der Tabelle.":
            break
        if any(cells[col].get("t", "n") != "n" for col in ("A", "E")):
            raise ValueError("Destatis: non-numeric observation")
        day = dt.date(1899, 12, 30) + dt.timedelta(days=int(cells["A"].findtext("{*}v")))
        value = float(cells["E"].findtext("{*}v"))
        if day != dt.date(2008, 1, 1) + dt.timedelta(days=len(out)) or not (math.isfinite(value) and value > 0):
            raise ValueError("Destatis: invalid date sequence or mileage")
        out[day] = value
    else:
        raise ValueError("Destatis: incomplete table")
    if not out:
        raise ValueError("Destatis: empty table")
    return pd.Series(out, dtype=float)


def fetch():
    series = parse(get(URL, timeout=25, tries=2).content)
    if len(series) < 3 * 365 or series.index[-1] > dt.date.today():
        raise ValueError("Destatis: implausible history span")
    return series
