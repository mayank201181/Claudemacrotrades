"""National cash benchmarks, distinct from the fitted curves in history.curves."""

import csv
import io
import math
import zipfile
from datetime import date

from hybrid import transport
from . import country_feed

# The Bundesbank's BBSSY current-issue family, as in hybrid.market_sources._bund.
# These keys identify a tenor and a security type. The BBSIS Svensson estimates
# are a different instrument even on days when their yields are close.
_BUND = {
    "DE2Y": "A610.000000WT0202",
    "DE5Y": "A620.000000WT0505",
    "DE10Y": "A630.000000WT1010",
    "DE30Y": "A640.000000WT3030",
}
_BTP = {f"IT{n}Y": f"MFN_BMK.D.020.922.0.EUR.{200+n}" for n in (5, 10, 30)}
_BDS = "https://a2a.bancaditalia.it/infostat/dataservices/export/EN/CSV/ALL/CUBE/BANKITALIA/DIFF/BMK0200"
_SWEA = {f"{cc}{t}Y": f"{country}GVB{t}Y"
         for cc, country in (("UK", "GB"), ("FR", "FR"), ("DE", "DE")) for t in (5, 10)}
_RIKSBANK = "Sveriges Riksbank"

# These findings concern the legacy cash benchmark, not other official curve
# series which remain available under their own names.
BLOCKED = {
    "IT2Y": "BMK0200 has no two-year BTP. Its discontinued CTZ was a zero-coupon note.",
    "CA30Y": "The Bank of Canada 30Y benchmark is for reference only. Commercial reuse requires CanDeal permissions.",
}
for _country, _reason in {
    "ES": "Banco de España secondary-market maturity groups do not identify a current benchmark issue.",
    "FR": "Banque de France TEC constant-maturity yields are not current OAT issues.",
    "CH": "SNB government spot yields use an estimated curve, not a current Confederation bond.",
    "UK": "BoE nominal par yields are fitted. No verified free current daily gilt benchmark history.",
    "US": "Treasury constant maturities are par curve rates. No verified free daily on-the-run history.",
}.items():
    BLOCKED.update({f"{_country}{n}Y": _reason for n in (2, 5, 10, 30)
                    if f"{_country}{n}Y" not in _SWEA})


def _swea_reference(key):
    symbol = _SWEA[key]
    url = country_feed.SWEA + symbol + "/1980-01-01"
    note = (f"SWEA international government bonds → {symbol} (Refinitiv). "
            "Daily yield in percent converted to bp. Published next Swedish banking day. "
            "No exact fixing time or security identifier supplied.")
    return symbol, url, note


def route(key):
    second = {}
    if key in _BUND:
        ticker = "D.REN.EUR." + _BUND[key] + ".A"
        source, symbol = "Bundesbank", "BBSSY." + ticker
        url = "https://api.statistiken.bundesbank.de/rest/data/BBSSY/" + ticker + "?format=csv"
        convention = "Current federal security at the Frankfurt midday reference"
        note = f"Deutsche Bundesbank BBSSY current {key[2:]} issue. Percent converted to bp. Estimates excluded."
        if key in _SWEA:
            code, link, description = _swea_reference(key)
            second = dict(second=_RIKSBANK, second_feed="swea", second_symbol=code,
                          second_source_url=link, second_source_note=description)
            convention += " vs Refinitiv via SWEA · fixing time and chosen issue can differ"
    elif key in _SWEA:
        source = _RIKSBANK
        symbol, url, note = _swea_reference(key)
        convention = "Refinitiv international government bond yield via SWEA · daily, exact cut unspecified"
    elif key in _BTP:
        source, symbol, url = "Bank of Italy", _BTP[key], _BDS
        convention = "MTS benchmark BTP gross yield to maturity · daily observations released monthly"
        note = (f"Banca d’Italia BDS → BMK0200_DATA.csv → {symbol}. "
                "Daily gross yield of the new issue once it becomes the most traded. "
                "Monthly release, percent converted to bp.")
    else:
        return None
    return dict(feed="europe_benchmarks", source=source, source_url=url, source_note=note,
                symbol=symbol, bar_type="close", convention=convention,
                calendar="GBP" if key.startswith("UK") else key[:2], **second,
                licence="Credit the central bank. Preserve statistics and metadata. Check third-party rights before sharing.")


def _add(rows, day, value):
    if day in rows or date.fromisoformat(day).isoformat() != day:
        raise ValueError("Invalid benchmark date")
    if value in ("", "."):
        return
    try:
        number = float(value)
    except ValueError:
        raise ValueError("Invalid benchmark yield") from None
    if not math.isfinite(number):
        raise ValueError("Nonfinite benchmark yield")
    rows[day] = number


def _bund(raw, symbol):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    if next(reader, None) != ["", symbol, symbol + "_FLAGS"]:
        raise ValueError("Unexpected BBSSY series")
    rows = {}
    pct = False
    for row in reader:
        if row[:2] == ["Einheit", "PROZENT"]:
            pct = True
        if row and row[0][:1].isdigit():
            if len(row) != 3 or not pct:
                raise ValueError("Expected BBSSY percent series with flags")
            if "Geschätzter Wert" not in row[2]:
                _add(rows, row[0], row[1].replace(",", "."))
    return {symbol: rows}


def _btp(raw):
    """Parse the BDS daily cube once for all BTPs, using codes rather than column order."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        def member(name):
            entry = archive.getinfo(f"BMK0200_{name}.csv")
            if entry.file_size > 8_000_000:
                raise ValueError("Oversize BDS member")
            return csv.reader(io.StringIO(archive.read(entry).decode("latin-1")), delimiter=";")

        legend = list(member("LEGEND"))
        data = member("DATA")
        header = next(data, [])
        if header[:1] != ["DATA_OSS"] or len(set(header)) != len(header):
            raise ValueError("Invalid BDS header")
        columns = {}
        for key, symbol in _BTP.items():
            label = f"Gross yield of benchmark {key[2:-1]}-year BTP"
            if ["Time series", symbol, label] not in legend or symbol not in header:
                raise ValueError("Unexpected BMK0200 series")
            columns[symbol] = header.index(symbol)
        rows = {symbol: {} for symbol in columns}
        for row in data:
            if len(row) != len(header):
                raise ValueError("Invalid BDS row")
            for symbol, col in columns.items():
                _add(rows[symbol], row[0].replace("/", "-"), row[col])
        return rows


def fetch(ctx, spec, start, end):
    from .sources import _closes

    key = spec["id"]
    expected = route(key)
    if (not expected or spec["unit"] != "bp" or
            any(spec[k] != expected[k] for k in ("feed", "symbol", "source", "source_url"))):
        raise ValueError("Unexpected benchmark route")
    url, symbol = expected["source_url"], expected["symbol"]

    def load():
        raw = transport.get_bytes(url, headers={"User-Agent": "MacroDesk/1.0"}, timeout=40)
        return _bund(raw, symbol) if key in _BUND else _btp(raw)

    def swea():
        return country_feed.closes({"symbol": _SWEA[key], "unit": "bp"}, max(start, "1980-01-01"), end)

    if expected["source"] == _RIKSBANK:
        primary = swea()
    else:
        data = ctx.once(("europe_benchmarks", url), load)[symbol]
        primary = _closes({d: v for d, v in data.items() if start <= d <= end}, scale=100)
    if not primary:
        raise ValueError("No eligible national benchmark observations")
    secondary, warnings = [], []
    if expected.get("second_feed") == "swea":
        try:
            secondary = swea()
            if not secondary:
                warnings.append("no_second_observations")
        except Exception:
            warnings.append("second_unavailable")
    return dict(primary=primary, secondary=secondary, prefix=[], rolls=[], warnings=warnings)
