"""Official daily curves. All observed rates are percentage points, including swaps.

Do not interpolate missing dates or tenors. Fitted nodes here are the publisher's
own, clearly distinguished from benchmark bonds and transaction-based swaps.
"""
from collections import defaultdict
import csv
from datetime import date, datetime
from io import BytesIO
import math
import re
from zipfile import ZipFile

import openpyxl
import xlrd

from hybrid import market_sources as market, official_yields, transport, us_inflation
from technicals.swap_feed import BIRS_URL
from . import catalog
from .country_feed import mapping

UK = "https://www.bankofengland.co.uk/statistics/yield-curves"
TENORS = (1, 2, 3, 5, 7, 10, 20, 30, 40)


def _get(ctx, url):
    return ctx.once(("curve-bytes", url), lambda: transport.get_bytes(url, timeout=90))


def _number(v):
    try:
        return math.isfinite(float(v))
    except (ValueError, TypeError):
        return False


def _boe_archive(raw, kind):
    panel = defaultdict(dict)
    prefix = {"OIS": "OIS daily", "GOV": "GLC Nominal daily",
              "REAL": "GLC Real", "BE": "GLC Inflation"}[kind]
    with ZipFile(BytesIO(raw)) as archive:
        for name in sorted(archive.namelist()):
            if not name.rsplit("/", 1)[-1].startswith(prefix) or not name.endswith(".xlsx"):
                continue
            book = openpyxl.load_workbook(BytesIO(archive.read(name)), read_only=True, data_only=True)
            try:
                sheet, = [s for s in book.sheetnames if s.lower().endswith("spot curve")]
                rows = book[sheet].values
                header = next(r for r in rows if str(r[0]).strip() == "years:")
                cols = [(j, round(t * 2) / 2) for j, t in enumerate(header) if type(t) in (float, int)
                        and 0 < t <= 40 and abs(t * 2 - round(t * 2)) < 1e-8]
                if not cols or len({t for _, t in cols}) != len(cols):
                    raise ValueError("Ambiguous or missing BoE spot maturities")
                for row in rows:
                    if not isinstance(row[0], datetime):
                        continue
                    day = row[0].date().isoformat()
                    for j, t in cols:
                        if j < len(row) and type(row[j]) is not bool and _number(row[j]):
                            panel[t][day] = float(row[j])
            finally:
                book.close()
    return panel


def _boe_files(ctx, kind):
    """Continuously compounded zero yields, keyed by maturity in years and ISO date."""
    def load():
        slug = {"GOV": "glcnominal", "OIS": "ois", "REAL": "glcreal", "BE": "glcinflation"}[kind]
        url = official_yields.BOE_BOOK.rsplit("/", 1)[0] + "/" + slug + "ddata.zip"
        panel, warnings = defaultdict(dict), []
        for label, path in (("archive", url), ("latest", official_yields.BOE_BOOK)):
            try:
                part = _boe_archive(_get(ctx, path), kind)
                if not part and kind in ("REAL", "BE"):
                    raise ValueError("Missing BoE spot curve workbook")
            except Exception:
                if kind not in ("REAL", "BE"):
                    raise
                warnings.append("boe_" + label + "_unavailable")
                continue
            for tenor, points in part.items():
                panel[tenor].update(points)
        return panel, warnings
    return ctx.once(("boe-spot", kind), load)


def boe(ctx, kind="OIS"):
    return _boe_files(ctx, kind)[0]


def treasury_panel(ctx, real, start, end):
    return ctx.once(("treasury-panel", real, start, end), lambda: us_inflation.treasury(
        lambda url: _get(ctx, url), real, date.fromisoformat(start), date.fromisoformat(end)))


MARKETS = {row["code"]: row["country"] for row in catalog.read_csv(catalog.HERE / "benchmarks.csv")}
MARKETS.update(EU="Euro area", SE="Sweden", HU="Hungary", IL="Israel", PL="Poland",
               TR="Turkey", CZ="Czech Republic", CO="Colombia", CL="Chile", NL="Netherlands")
CAL = dict(catalog.CAL, HU="HUF", IL="ILS", PL="PLN", TR="TRY", CZ="CZK", CO="COP", CL="CLP", NL="XAMS")
STANDARD = TENORS[:-1]
NODES = dict(US=STANDARD, DE=STANDARD, UK=TENORS, EU=STANDARD, JP=TENORS, CH=STANDARD,
             CA=(2, 3, 5, 7, 10), AU=(2, 3, 5, 10), NO=(3, 5, 7, 10), SE=(2, 5, 7, 10),
             MY=STANDARD, CN=(1, 2, 3, 5, 7, 10, 30), SG=(1, 2, 5, 10, 20, 30))
ADB = dict(KR=(1, 2, 3, 5, 10, 20, 30), PH=(1, 2, 3, 5, 7, 10, 20), TH=(1, 2, 3, 5, 10, 20),
           HK=(1, 2, 3, 10), ID=STANDARD, JP=TENORS, CN=(1, 2, 3, 5, 7, 10, 30),
           MY=STANDARD, SG=NODES["SG"])
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            "TextView?type=daily_treasury_yield_curve")
NO = "https://data.norges-bank.no/api/data/GOVT_GENERIC_RATES/B..GBON?format=csv"
CH = "https://data.snb.ch/api/cube/rendeiduebd/data/csv/en?fromDate=1980-01&dimSel=D0(CHF)"
SE = "https://api.riksbank.se/swea/v1/Series"
ECB = "https://data.ecb.europa.eu/data/datasets/YC/YC."
AU_OLD = "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls"


def _adb(cc):
    return "https://asianbondsonline.adb.org/xml/government_bond_yields_xml.php?economy=" + cc


def _publisher(cc, t, kind):
    """Label the quote convention, including when no precise time is in the dataset."""
    if cc == "UK":
        label = {"OIS": "SONIA OIS", "GOV": "nominal gilt",
                 "REAL": "GLC Real gilt", "BE": "GLC Inflation (RPI-linked)"}[kind]
        return "Bank of England", f"{label} spot {t}Y", UK, "London close, continuously compounded spot. Open daily archive, spot curve sheet."
    if kind == "IRS":
        return "MNB", f"BIRS {t}Y", BIRS_URL, "11:00 Budapest BIRS vs 6M BUBOR. Use the annual sheets."
    if cc == "US":
        if kind in ("REAL", "BE"):
            label = "TIPS par" if kind == "REAL" else "nominal par − TIPS par"
            return ("US Treasury", f"{t} yr {label}", market.TREASURY,
                    "Daily constant maturities near 15:30 New York. Same-date par curves in percent.")
        return "US Treasury", f"{t} yr", TREASURY, "Daily par yield, indicative bid near 15:30 New York."
    if cc == "JP":
        return "Japan MoF", f"{t}Y", market.MOF+"historical/jgbcme_all.csv", "Daily JGB constant maturity at 15:00 Tokyo."
    if cc == "DE":
        k = f"D.I.ZST.ZI.EUR.S1311.B.A604.R{t:02d}XX.R.A.A._Z._Z.A"
        url = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/" + k + "?format=csv"
        return "Bundesbank", "BBSIS."+k, url, "Federal securities, daily Svensson term structure. Frankfurt fixing."
    if cc == "EU":
        k = f"B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{t}Y"
        return "ECB", k, ECB+k, "Euro area AAA spot curve. Daily TARGET business dates."
    if cc == "CA":
        k = f"BD.CDN.{t}YR.DQ.YLD"
        return "Bank of Canada", k, f"https://www.bankofcanada.ca/valet/observations/{k}/json", "Canada benchmark bond closing yield."
    if cc == "CH":
        return "SNB", f"{t}J", CH, "SNB monthly release of daily Confederation spot yields. Filter D0 CHF and D1 maturity."
    if cc == "NO":
        return "Norges Bank", f"{t}Y", NO, "Government bonds. Filter GBON and TENOR on business dates."
    if cc == "SE":
        return "Sveriges Riksbank", f"SEGVB{t}YC", SE, "Daily government bond rate. Find its series ID in SWEA."
    if cc == "AU":
        return "RBA", f"FCMYGBAG{t}D", market.RBA+"f2-data.csv", "F2 interpolated government yield, Australian close."
    url = mapping()[cc+".yield_2y"]["url"]
    if cc == "MY":
        return "Bank Negara Malaysia", "MGS "+str(t)+(" YEAR" if t == 1 else " YEARS"), url, "Daily indicative government yield. Filter MGS by tenor."
    if cc == "CN":
        return "ChinaBond", f"{t}Yr", url, "MOF-China Government Bond Yield Curve. Interpolated YTM near 17:30 Beijing. Select maturity and date range."
    if cc == "SG":
        return "MAS", f"{t}-Year", url, "SGS daily benchmark issue table. Use the Yield column."
    raise ValueError("Unknown official curve")


def _record(cc, t, kind, primary, alternate=None, prefix=False):
    code = f"CRV_{cc}_{kind}_{t}Y"
    source, symbol, url, note = primary
    second, check, second_url, second_note = alternate or ("", "", "", "")
    name = {"GOV": "government", "IRS": "BIRS swap", "OIS": "SONIA OIS spot",
            "REAL": "TIPS real par yield" if cc == "US" else "real gilt spot yield",
            "BE": "par breakeven" if cc == "US" else "RPI-linked spot breakeven"}[kind]
    sub = {"GOV": "Government curve", "REAL": "Real yield curve",
           "BE": "Breakeven curve"}.get(kind, "Swap curve")
    if kind == "GOV" and cc in {"DE", "UK", "EU", "CH"}:
        name = "AAA government spot" if cc == "EU" else "government spot"
    # The Confederation curve follows SIX sessions, including the Dec 31 closure.
    cal = "XSWX" if cc == "CH" else CAL[cc]
    conv = "Same US constant maturity, reporting dates differ" if cc == "US" else (
        "Different fixing times or benchmark construction" if second else "")
    if kind in ("REAL", "BE"):
        conv = "US Treasury par" if cc == "US" else "BoE GLC continuously compounded spot · RPI-linked gilts"
    s = catalog.item(code, f"{MARKETS[cc]} {t}Y {name}", "Rates", sub,
                     "LatAm" if cc in {"CO", "CL"} else catalog.region(cal),
                     "curve", symbol, cal=cal, aliases=f"{cc}{t}Y {CAL[cc]} {source} {kind}",
                     unit="%", bar="close", tenor=f"{t}Y", source=source,
                     alt="curve" if second else "", check=check, second=second,
                     conv=conv, prefix=second if prefix else "")
    s.update(source_url=url, source_note=f"{symbol} · {note}",
             second_source_url=second_url, second_source_note=f"{check} · {second_note}" if second else "",
             prefix_url=second_url if prefix else "", prefix_note=second_note if prefix else "")
    return s


def universe():
    """Yield curve views use percentage points. Legacy OHLC benchmarks remain in bp."""
    out = []
    for cc in MARKETS:
        for t in TENORS:
            adb = ("AsianBondsOnline", f"{t} year", _adb(cc), "Daily closing yield by tenor. Latest snapshot, history accumulates after activation.") if t in ADB.get(cc, ()) else None
            if t in NODES.get(cc, ()):
                primary = _publisher(cc, t, "GOV")
                second = adb
                if cc == "US":
                    second = ("Fed H.15 via FRED", f"DGS{t}", f"https://fred.stlouisfed.org/series/DGS{t}", "Treasury constant maturity.")
                prefix = cc == "US"
            elif adb:
                primary, second, prefix = adb, None, False
            else:
                continue
            out.append(_record(cc, t, "GOV", primary, second, prefix))
    # BoE extends nominal gilts to 40Y. Its published real and inflation
    # spot grid runs to 25Y. Keep matching nominal nodes for the audit.
    out.extend(_record("UK", t, "GOV", _publisher("UK", t, "GOV")) for t in (15, 25))
    for cc, ts in (("US", us_inflation.TENORS), ("UK", (3, 5, 7, 10, 15, 20, 25))):
        for kind in ("REAL", "BE"):
            out.extend(_record(cc, t, kind, _publisher(cc, t, kind)) for t in ts)
    for cc, kind, ts in (("UK", "OIS", (1, 2, 3, 5, 7, 10, 20)), ("HU", "IRS", (2, 3, 5, 7, 10, 20))):
        out.extend(_record(cc, t, kind, _publisher(cc, t, kind)) for t in ts)
    return out


def _rba(ctx, t, start):
    code = f"FCMYGBAG{t}D"
    rows = csv.reader(_get(ctx, market.RBA+"f2-data.csv").decode("utf-8-sig").splitlines())
    col = next(r for r in rows if r and r[0] == "Series ID").index(code)
    out = {datetime.strptime(r[0], "%d-%b-%Y").date().isoformat(): float(r[col])
           for r in rows if len(r) > col and _number(r[col])}
    if start < min(out):
        book = xlrd.open_workbook(file_contents=_get(ctx, AU_OLD))
        sh = book.sheet_by_name("Data")
        head = next(i for i in range(20) if sh.cell_value(i, 0) == "Mnemonic")
        if code in sh.row_values(head):
            j = sh.row_values(head).index(code)
            first = min(out)
            for row in range(head+1, sh.nrows):
                d, val = sh.cell_value(row, 0), sh.cell_value(row, j)
                if _number(d) and _number(val):
                    stamp = xlrd.xldate_as_datetime(d, book.datemode).date().isoformat()
                    if stamp < first:
                        out[stamp] = float(val)
    return out


def _birs(raw):
    book = xlrd.open_workbook(file_contents=raw)
    series = defaultdict(dict)
    for sheet in book.sheets():
        if not re.fullmatch(r"20\d\d", sheet.name):
            continue
        cols = {}
        for i in range(2):
            for j, label in enumerate(sheet.row_values(i)):
                m = re.fullmatch(r"(\d+) (?:év|years?)", str(label).lower().strip())
                if m:
                    cols[j] = int(m[1])
        for i in range(1, sheet.nrows):
            if sheet.cell_type(i, 0) != xlrd.XL_CELL_DATE:
                continue
            day = xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date().isoformat()
            for j, t in cols.items():
                if sheet.cell_type(i, j) == xlrd.XL_CELL_NUMBER:
                    series[t][day] = sheet.cell_value(i, j)
    return series


def _japan(ctx, code, start):
    pages = ["jgbcme.csv"]
    if start[:7] != ctx.end[:7]:
        pages.insert(0, "historical/jgbcme_all.csv")
    rows = {}
    for name in pages:
        csvdata = _get(ctx, market.MOF+name).decode("cp932", "replace").splitlines()
        for r in csv.DictReader(csvdata[1:]):
            if (r.get("Date") or "")[:1].isdigit() and _number(r[code]):
                rows[datetime.strptime(r["Date"], "%Y/%m/%d").date().isoformat()] = float(r[code])
    return rows


def _domestic(ctx, s, cc, t, start, end):
    from countries.mod import markets
    code, url = s["symbol"], s["source_url"]
    if cc == "JP":
        return _japan(ctx, code, start)
    if cc == "US":
        kind = s["id"].split("_")[2]
        if kind in ("REAL", "BE"):
            values = treasury_panel(ctx, True, start, end)[t]
            if kind == "BE":
                values = us_inflation.breakeven(treasury_panel(ctx, False, start, end)[t], values)
            return {day: v / 100 for day, v in values.items()}
        return market._treasury(f"US{t}Y", date.fromisoformat(start), date.fromisoformat(end))[0]
    if cc == "UK":
        return boe(ctx, s["id"].split("_")[2])[t]
    if cc == "AU":
        return _rba(ctx, t, start)
    if cc == "SE":
        from .country_feed import closes
        return {r[0]: r[4] for r in closes(s, max(start, "1900-01-01"), end)}
    if cc == "EU":
        path = "https://data-api.ecb.europa.eu/service/data/YC/" + code + "?startPeriod=2004&format=csvdata"
        rows = csv.DictReader(_get(ctx, path).decode("utf-8-sig").splitlines())
        return {r["TIME_PERIOD"]: r["OBS_VALUE"] for r in rows if _number(r.get("OBS_VALUE"))}
    if cc == "CN":
        from .chinabond_history import read
        return read(ctx, code, start, end)
    body = _get(ctx, url)
    if cc == "HU":
        return ctx.once(("curve-birs",), lambda: _birs(body))[t]
    if cc == "CA":
        return dict(markets.parse(body, {"params": dict(kind="valet", col=code)}))
    if cc == "CH":
        return dict(markets.parse(body, {"params": dict(kind="snb", col=code)}))
    if cc == "SG":
        labels = next(r for r in markets.table_rows(body.decode()) if "6-Mth" in r and "2-Year" in r)
        return dict(markets.parse(body, {"params": dict(kind="mas", col=labels.index(code)-labels.index("6-Mth"))}))
    lines = body.decode("utf-8-sig").splitlines()
    if cc == "DE":
        return {r[0]: r[1].replace(",", ".") for r in csv.reader(lines, delimiter=";")
                if len(r) > 1 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[0]) and _number(r[1].replace(",", "."))}
    if cc == "MY":
        def panel():
            data = defaultdict(dict)
            for row in csv.DictReader(lines):
                if (row["description"] == "MGS" and _number(row["yield"])
                        and row["category"] in {"Government Securities (Conventional)", "Government Securities (Conventional) New"}):
                    data["MGS "+row["tenor"]][row["date"]] = float(row["yield"])
            return data
        return ctx.once(("curve-mgs",), panel)[code]
    if cc == "NO":
        return {r["TIME_PERIOD"]: r["OBS_VALUE"] for r in csv.DictReader(lines, delimiter=";")
                if r["INSTRUMENT_TYPE"] == "GBON" and r["TENOR"] == code and _number(r["OBS_VALUE"])}
    raise ValueError("Unsupported domestic curve")


def _read(ctx, s, source, code, cc, years, start, end):
    if source == "Sveriges Riksbank" and cc == "NO" and code == "NOGVB10Y":
        from .country_feed import closes
        quotes = closes({"symbol": code, "unit": "%"}, max(start, "1980-01-01"), end)
        return {r[0]: r[4] for r in quotes}
    if source == "AsianBondsOnline":
        import xml.etree.ElementTree as ET
        root = ET.fromstring(_get(ctx, _adb(cc)))
        heading = root.findall("head/column")[1].text
        if "Latest" not in heading:
            raise ValueError("Unexpected ADB columns")
        stamp = re.search(r"20\d\d-\d\d-\d\d", heading)[0]
        return {stamp: r.findall("cell")[1].text for r in root.findall("row")
                if r.findtext("cell").strip() == code and _number(r.findall("cell")[1].text)}
    if source == "Fed H.15 via FRED":
        raw = _get(ctx, "https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code)
        rows = csv.DictReader(raw.decode("utf-8-sig").splitlines())
        day = rows.fieldnames[0]
        return {r[day]: r[code] for r in rows if _number(r.get(code))}
    return _domestic(ctx, s, cc, years, start, end)


def fetch(ctx, spec, start, end):
    _, cc, kind, label = spec["id"].split("_")
    def collect(source, code, lo):
        values = _read(ctx, spec, source, code, cc, int(label[:-1]), lo, end)
        return [[day, None, None, None, float(v)] for day, v in sorted(values.items())
                if lo <= day <= end and _number(v)]
    primary = collect(spec["source"], spec["symbol"], start)
    if not primary:
        raise ValueError("No dated curve observations")
    other, prefix, warnings = [], [], []
    if cc == "UK" and kind in ("REAL", "BE"):
        warnings.extend(_boe_files(ctx, kind)[1])
    if spec["second"]:
        try:
            if spec.get("hk_reference"):
                from .asia_benchmarks import hk_reference
                other, prefix, warnings = hk_reference(ctx, spec, start, end, primary)
            else:
                other = collect(spec["second"], spec["second_symbol"], start if spec["prefix"] else primary[0][0])
                if spec["prefix"]:
                    prefix = other
            if not other:
                warnings.append("no_second_observations")
        except Exception:
            warnings.append("second_unavailable")
    return dict(primary=primary, secondary=other, prefix=prefix, rolls=[], warnings=warnings)
