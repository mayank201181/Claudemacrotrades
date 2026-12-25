"""Wider public close histories used in the descriptive chart search.

All ETF identifiers remain ETF identifiers. No spot FX or counterfactual
instrument history. The prices and raw provider replies stay off Git.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from cash_source import _roll, _verified_roll_open, chart, close_frame, endpoint, intraday, request, source_ledger

# asset, vendor symbol, market location, instrument kind, descriptive title
LISTING = """
DJI ^DJI US index Dow Jones Industrial Average
COMP ^IXIC US index Nasdaq Composite
RUT ^RUT US index Russell 2000
SOX ^SOX US sector PHLX Semiconductor
BKX ^BKX US sector KBW Nasdaq Bank
BANK ^BANK US sector Nasdaq Bank
IGV IGV US sectorETF iShares Expanded Tech-Software ETF
RSP RSP US ETF Invesco S&P 500 Equal Weight ETF
LQD LQD US creditETF iShares iBoxx Investment Grade Corporate Bond ETF
HYG HYG US creditETF iShares iBoxx High Yield Corporate Bond ETF
NATGAS NG=F US future Henry Hub natural gas
SILVER_FUT SI=F US future COMEX silver
BTCUSD BTC-USD UTC crypto Bitcoin in US dollars
FTSE ^FTSE UK index FTSE 100
CAC ^FCHI FR index CAC 40
STOXX600 ^STOXX DE index STOXX Europe 600
SMI ^SSMI CH index Swiss Market Index
NIFTY ^NSEI IN index Nifty 50
SENSEX ^BSESN IN index BSE Sensex
CSI300 000300.SS CN index CSI 300
SHCOMP 000001.SS CN index Shanghai Composite
HSTECH HSTECH.HK HK index Hang Seng TECH
HSCEI ^HSCE HK index Hang Seng China Enterprises
BOVESPA ^BVSP BR index Bovespa
TSX ^GSPTSE CA index S&P/TSX Composite
MXX ^MXX MX index Mexican IPC
XLE XLE US sectorETF Energy Select Sector SPDR
XLB XLB US sectorETF Materials Select Sector SPDR
XLI XLI US sectorETF Industrial Select Sector SPDR
XLY XLY US sectorETF Consumer Discretionary Select Sector SPDR
XLP XLP US sectorETF Consumer Staples Select Sector SPDR
XLV XLV US sectorETF Health Care Select Sector SPDR
XLF XLF US sectorETF Financial Select Sector SPDR
XLK XLK US sectorETF Technology Select Sector SPDR
XLC XLC US sectorETF Communication Services Select Sector SPDR
XLU XLU US sectorETF Utilities Select Sector SPDR
XLRE XLRE US sectorETF Real Estate Select Sector SPDR
VNQ VNQ US sectorETF Vanguard Real Estate ETF
KRE KRE US sectorETF SPDR S&P Regional Banking ETF
KBE KBE US sectorETF SPDR S&P Bank ETF
SMH SMH US sectorETF VanEck Semiconductor ETF
DJT ^DJT US index Dow Jones Transportation Average
DJU ^DJU US sector Dow Jones Utility Average
NYA ^NYA US index NYSE Composite
MID ^MID US index S&P MidCap 400
SP600 ^SP600 US index S&P SmallCap 600
SPXEW ^SPXEW US index S&P 500 Equal Weight
RUI ^RUI US index Russell 1000
RUA ^RUA US index Russell 3000
RLG ^RLG US index Russell 1000 Growth
RLV ^RLV US index Russell 1000 Value
NBI ^NBI US sector Nasdaq Biotechnology
HGX ^HGX US sector PHLX Housing
GSO ^GSO US sector Goldman Sachs Software
DJUSSW ^DJUSSW US sector Dow Jones US Software
XAU ^XAU US sector PHLX Gold and Silver
XOI ^XOI US sector NYSE Arca Oil
OSX ^OSX US sector PHLX Oil Service
KRX ^KRX US sector KBW Nasdaq Regional Banking
SPENERGY ^SP500-10 US sector S&P 500 Energy
SPMATERIALS ^SP500-15 US sector S&P 500 Materials
SPINDUSTRIAL ^SP500-20 US sector S&P 500 Industrials
SPDISCRET ^SP500-25 US sector S&P 500 Consumer Discretionary
SPSTAPLES ^SP500-30 US sector S&P 500 Consumer Staples
SPHEALTH ^SP500-35 US sector S&P 500 Health Care
SPFINANCE ^SP500-40 US sector S&P 500 Financials
SPTECH ^SP500-45 US sector S&P 500 Information Technology
SPCOMM ^SP500-50 US sector S&P 500 Communication Services
SPUTIL ^SP500-55 US sector S&P 500 Utilities
SPREIT ^SP500-60 US sector S&P 500 Real Estate
AEX ^AEX NL index AEX Amsterdam
FTSEMIB FTSEMIB.MI IT index FTSE MIB
IBEX ^IBEX ES index IBEX 35
BEL20 ^BFX BE index BEL 20
ATX ^ATX AT index Austrian Traded Index
OMX30 ^OMX SE index OMX Stockholm 30
OMXC25 ^OMXC25 DK index OMX Copenhagen 25
OSEBX OSEBX.OL NO index Oslo Benchmark
OMXH25 ^OMXH25 FI index OMX Helsinki 25
WIG20 ^WIG20 PL index WIG20
BIST100 XU100.IS TR index BIST 100
FTSE250 ^FTMC UK index FTSE 250
SX7E ^SX7E DE sector EURO STOXX Banks
STI ^STI SG index Straits Times
SET ^SET.BK TH index SET
KLSE ^KLSE MY index FTSE Bursa Malaysia KLCI
JKSE ^JKSE ID index Jakarta Composite
PSEI PSEI.PS PH index PSEi
KOSDAQ ^KQ11 KR index KOSDAQ
KOSPI200 ^KS200 KR index KOSPI 200
SZCOMP 399001.SZ CN index Shenzhen Component
CHINEXT 399006.SZ CN index ChiNext
NIFTYBANK ^NSEBANK IN sector Nifty Bank
NZX50 ^NZ50 NZ index S&P/NZX 50
JSE40 ^J200.JO ZA index FTSE/JSE Top 40
MERVAL ^MERV AR index S&P Merval
IPSA ^IPSA CL index S&P IPSA
TA125 TA125.TA IL index Tel Aviv 125
TASI ^TASI.SR SA index Tadawul All Share
VXN ^VXN US vol Cboe Nasdaq-100 Volatility
VVIX ^VVIX US vol Cboe VIX of VIX
VIX3M ^VIX3M US vol Cboe 3-Month Volatility
OVX ^OVX US vol Cboe Crude Oil Volatility
GVZ ^GVZ US vol Cboe Gold Volatility
SKEW ^SKEW US vol Cboe SKEW
""".strip()


@dataclass(frozen=True)
class Market:
    asset: str
    symbol: str
    location: str
    kind: str
    name: str

    @property
    def asset_class(self):
        return {"future": "Commodities", "creditETF": "Credit", "crypto": "Crypto",
                "vol": "Volatility"}.get(self.kind, "Equities")

    @property
    def product(self):
        return "ETF" if self.kind.endswith("ETF") else {
            "future": "FUTURE", "crypto": "CRYPTOCURRENCY"}.get(self.kind, "INDEX")


MARKETS = [Market(*s.split(maxsplit=4)) for s in LISTING.splitlines()]
NAMES = {m.asset: m.name for m in MARKETS}


# If a symbol has only a snapshot, attempt a verified same-index identifier.
# No ETF is silently substituted for an index.
ALTERNATES = {
    "CSI300": ["399300.SZ", "^CSI300"],
    "HSTECH": ["^HSTECH", "HSTECH.HI"],
    "WIG20": ["WIG20.WA", "WIG20P.WA"],
    "PSEI": ["^PSEI", "PSEI.PS"],
    "JSE40": ["^J200", "J200.JO"],
    "IPSA": ["^IPSA.SN", "SPIPSA.SN"],
}
MORE = [
    Market("SOXX", "SOXX", "US", "sectorETF", "iShares Semiconductor ETF"),
    Market("XSW", "XSW", "US", "sectorETF", "SPDR S&P Software & Services ETF"),
    Market("IYR", "IYR", "US", "sectorETF", "iShares US Real Estate ETF"),
    Market("VNQI", "VNQI", "US", "ETF", "Vanguard Global ex-US Real Estate ETF"),
    Market("IWM", "IWM", "US", "ETF", "iShares Russell 2000 ETF"),
    Market("EEM", "EEM", "US", "ETF", "iShares MSCI Emerging Markets ETF"),
    Market("EFA", "EFA", "US", "ETF", "iShares MSCI EAFE ETF"),
    Market("ACWI", "ACWI", "US", "ETF", "iShares MSCI ACWI ETF"),
    Market("EWJ", "EWJ", "US", "ETF", "iShares MSCI Japan ETF"),
    Market("MCHI", "MCHI", "US", "ETF", "iShares MSCI China ETF"),
    Market("XBI", "XBI", "US", "sectorETF", "SPDR S&P Biotech ETF"),
    Market("XME", "XME", "US", "sectorETF", "SPDR S&P Metals & Mining ETF"),
    Market("XHB", "XHB", "US", "sectorETF", "SPDR S&P Homebuilders ETF"),
    Market("XRT", "XRT", "US", "sectorETF", "SPDR S&P Retail ETF"),
    Market("GDX", "GDX", "US", "sectorETF", "VanEck Gold Miners ETF"),
    Market("IYT", "IYT", "US", "sectorETF", "iShares US Transportation ETF"),
    Market("IHF", "IHF", "US", "sectorETF", "iShares US Healthcare Providers ETF"),
    Market("XOP", "XOP", "US", "sectorETF", "SPDR S&P Oil & Gas Exploration & Production ETF"),
    Market("EXV1", "EXV1.DE", "DE", "sectorETF", "iShares STOXX Europe 600 Banks UCITS ETF"),
    Market("ICLN", "ICLN", "US", "sectorETF", "iShares Global Clean Energy ETF"),
    Market("ITA", "ITA", "US", "sectorETF", "iShares US Aerospace & Defense ETF"),
    Market("NIFTYIT", "^CNXIT", "IN", "sector", "Nifty IT"),
    Market("SSE50", "000016.SS", "CN", "index", "SSE 50"),
    Market("LQ45", "^JKLQ45", "ID", "index", "Jakarta LQ45"),
]
MARKETS.extend(MORE)
NAMES.update({m.asset: m.name for m in MORE})
# ISO market zone and approximate conservative local closing clock.
# These timestamps serve for admission only. Calendar dates remain local.
VENUES = {
    "US": ("XNYS", "America/New_York", 17), "UK": ("XLON", "Europe/London", 17),
    "FR": ("XPAR", "Europe/Paris", 18), "DE": ("XETR", "Europe/Berlin", 18),
    "CH": ("XSWX", "Europe/Zurich", 18), "CA": ("XTSE", "America/Toronto", 17),
    "BR": ("BVMF", "America/Sao_Paulo", 18), "MX": ("XMEX", "America/Mexico_City", 16),
    "NL": ("XAMS", "Europe/Amsterdam", 18), "IT": ("XMIL", "Europe/Rome", 18),
    "ES": ("XMAD", "Europe/Madrid", 18), "BE": ("XBRU", "Europe/Brussels", 18),
    "AT": ("XWBO", "Europe/Vienna", 18), "SE": ("XSTO", "Europe/Stockholm", 18),
    "DK": ("XCSE", "Europe/Copenhagen", 18), "NO": ("XOSL", "Europe/Oslo", 17),
    "FI": ("XHEL", "Europe/Helsinki", 19), "PL": ("XWAR", "Europe/Warsaw", 18),
    "TR": ("XIST", "Europe/Istanbul", 19), "IN": ("XBOM", "Asia/Kolkata", 16),
    "CN": ("XSHG", "Asia/Shanghai", 16), "HK": ("XHKG", "Asia/Hong_Kong", 17),
    "SG": ("XSES", "Asia/Singapore", 18), "TH": ("XBKK", "Asia/Bangkok", 17),
    "MY": ("XKLS", "Asia/Kuala_Lumpur", 18), "ID": ("XIDX", "Asia/Jakarta", 17),
    "PH": ("XPHS", "Asia/Manila", 16), "KR": ("XKRX", "Asia/Seoul", 16),
    "NZ": ("XNZE", "Pacific/Auckland", 18), "ZA": ("XJSE", "Africa/Johannesburg", 18),
    "AR": ("XBUE", "America/Argentina/Buenos_Aires", 18), "CL": ("XSGO", "America/Santiago", 18),
    "IL": ("XTAE", "Asia/Jerusalem", 18), "SA": ("XSAU", "Asia/Riyadh", 16),
}
HISTORICAL = {
    "DJI": ("dowr", "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/stevedata/DJIA.csv"),
    "BTCUSD": ("btc", "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv"),

}
# Sourced launch and ticker-change cutoffs are documented in cash_notes.md.
INCEPTION = {"SMH": "2011-12-21", "HSTECH": "2020-07-27", "CSI300": "2005-04-08"}
# Two unexplained scale breaks in the same vendor series. Start after the last.
RELIABLE = {"KRX": "2009-09-08"}
GAS = "https://www.eia.gov/dnav/ng/hist_xls/RNGC{}d.xls"
GAS_KEYS = ["gasf", "eia_gas2"]


def gas_expiries(idx):
    """NYMEX NG terminates three business days before the delivery month."""
    import exchange_calendars as xc
    months = pd.period_range(idx[0], idx[-1], freq="M")
    start, end = months[0].start_time, months[-1].end_time.normalize()
    holidays = xc.get_calendar("XNYS").regular_holidays.holidays(start=start, end=end)
    planned = np.busdaycalendar(holidays=holidays.to_numpy(dtype="datetime64[D]"))
    anchors = (months + 1).start_time.to_numpy(dtype="datetime64[D]")
    return pd.DatetimeIndex(np.busday_offset(anchors, -3, "forward", busdaycal=planned))


def gas_curve(archive, fetch):
    from io import BytesIO
    tables = []
    for i, key in enumerate(GAS_KEYS, 1):
        book, _ = request(archive, key, GAS.format(i), fetch)
        frame = pd.read_excel(BytesIO(book), sheet_name="Data 1", header=2, index_col=0)
        if not frame.columns[0].startswith(f"Natural Gas Futures Contract {i} ("):
            raise ValueError("Wrong EIA natural gas contract")
        tables.append(frame.iloc[:, 0].rename(f"f{i}"))
    curve = pd.concat(tables, axis=1).sort_index()
    assert curve.index.is_unique and len(curve.dropna()) > 250
    return curve


def delayed_close(archive, market, ticker, expected, fetch):
    """A prior closing field for venues whose chart ends before the auction.

    Restrict this exception to the two independently checked venues. Require
    both the same day and one subsequent session at each native resolution.
    """
    checks = []
    for interval in ("1m", "5m"):
        intr, meta = intraday(archive, market.asset, ticker, interval, fetch, market.product)
        days = intr.index.normalize()
        later = days[days > expected].unique()
        current = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC").tz_convert(
            meta["exchangeTimezoneName"]).tz_localize(None).normalize()
        if len(later) != 1 or later[0] != current or expected not in days:
            raise ValueError("Unclear previous close date")
        prev = float(meta["previousClose"])
        if not np.isfinite(prev) or prev <= 0:
            raise ValueError("Unusable previous close")
        checks.append(prev)
    if not np.isclose(*checks, rtol=1e-6):
        raise ValueError("Previous close disagreement")
    return checks[0]


def expected_day(m, cutoff):
    from technicals.data import exchange_calendar
    if m.kind == "crypto":
        return cutoff.tz_localize(None).normalize() - pd.Timedelta(days=1), "UTC", 24
    venue, zone, hour = VENUES[m.location]
    local = cutoff.tz_convert(zone)
    edge = local.tz_localize(None).normalize() - pd.Timedelta(days=int(local.hour < hour))
    try:
        cal = exchange_calendar("CMES" if m.kind == "future" else venue, edge.year)
        day = cal.date_to_session(edge, direction="previous")
    except (KeyError, ValueError, NotImplementedError):
        day = pd.offsets.BDay().rollback(edge)
    return day, zone, hour


def native(m, archive, cutoff, fetch):
    error = "no historical observations"
    for key, ticker in enumerate(dict.fromkeys([m.symbol] + ALTERNATES.get(m.asset, []))):
        root = archive if key == 0 else archive / f"alt{key}"
        try:
            x, meta = chart(root, m.asset, ticker, cutoff, fetch)
            if meta["instrumentType"] != m.product:
                raise ValueError("Wrong product type")
            if x.close.count() < 2:
                raise ValueError("Snapshot without daily history")
            return x, ticker, meta
        except (ValueError, KeyError, TypeError) as exc:
            error = str(exc)[:120]
    raise ValueError(error)


def earlier(m, archive, x, fetch):
    """Use verified same-asset coverage only. Preserve observed price levels."""
    from io import BytesIO
    key, url = HISTORICAL[m.asset]
    data, _ = request(archive, key, url, fetch)
    if m.asset == "DJI":
        y = pd.read_csv(BytesIO(data), index_col="date", parse_dates=["date"]).value
        # Early single-average observations are excluded before the first DJIA.
        y = y.loc["1896-10-07":]
        label = "Dow industrial series from stevedata"
        tol = 1e-4
    else:
        y = pd.read_csv(BytesIO(data), index_col="time", parse_dates=["time"]).PriceUSD
        label = "Coin Metrics daily PriceUSD"
        tol = .01
    y = y.dropna().sort_index()
    paired = x.close.rename("native").to_frame().join(y.rename("prior")).dropna()
    fraction = (paired.prior / paired.native - 1).abs().le(tol)
    if len(paired) < 250 or fraction.mean() < .90 or not y.index.is_unique:
        raise ValueError("Failed historical alignment test")
    extra = y[y.index < x.index[0]].rename("close").to_frame().reindex(columns=x.columns)
    return pd.concat([extra, x]), label, f"{int(fraction.sum())}/{len(paired)} common closes within {tol * 100:g}%."


def one(m, archive, cutoff, fetch, log):
    links = None
    expected, zone, hour = expected_day(m, cutoff)
    x, ticker, meta = native(m, archive, cutoff, fetch)
    notes = []
    source = "Yahoo Finance " + ticker
    x = x.loc[:expected].copy()
    if (expected not in x.index or pd.isna(x.at[expected, "close"])) and m.kind != "crypto":
        try:
            settle = {"NATGAS": 870, "SILVER_FUT": 805}
            value, how = endpoint(archive, m.asset, ticker, m.product, expected, fetch, settle.get(m.asset))
            x.loc[expected, ["open", "high", "low", "close"]] = [np.nan, np.nan, np.nan, value]
            notes.append("Endpoint verified on 1m and 5m " + how + ".")
        except (ValueError, KeyError, TypeError, IndexError):
            if m.asset in {"KOSDAQ", "NZX50"}:
                try:
                    value = delayed_close(archive, m, ticker, expected, fetch)
                    x.loc[expected, ["open", "high", "low", "close"]] = [np.nan, np.nan, np.nan, value]
                    notes.append("Auction close from adjacent-session 1m and 5m prior-close fields.")
                except (ValueError, KeyError, TypeError, IndexError):
                    notes.append("No verified closing field for expected session.")
            else:
                notes.append("No verified closing field for expected session.")
    if m.asset in RELIABLE:
        x = x.loc[RELIABLE[m.asset]:]
        notes.append("History before unexplained price scale breaks excluded.")
    if m.asset in INCEPTION:
        x = x.loc[INCEPTION[m.asset]:]
        notes.append("Launch or ticker transition floor applied.")
    if m.asset in HISTORICAL:
        x, earlier_source, detail = earlier(m, archive, x, fetch)
        source += " + " + earlier_source
        notes.append(detail)
    if m.product == "ETF":
        notes.append("ETF price. No dividend reinvestment.")
    if m.kind == "future" and m.asset != "NATGAS":
        notes.append("Vendor front contract. Roll gaps retained.")
    if m.kind == "crypto":
        notes.append("Last full UTC day. Weekends count.")
    if m.asset == "SPREIT":
        notes.append("Includes vendor history before the sector split.")
    x = close_frame(x, m.asset, log, weekends=m.location in {"IL", "SA", "UTC"} or m.asset == "DJI")
    if len(x) < 2:
        raise ValueError("No usable daily series")
    if m.asset == "NATGAS":
        gas = gas_curve(archive, fetch)
        paired = x.close.to_frame().join(gas.f1).dropna()
        matches = int((paired.close - paired.f1).abs().le(.00051).sum())
        # Early vendor rows round to cents. EIA is used for that entire era.
        # Check the five years adjacent to the transition at the true tick.
        recent = paired.loc[paired.index[-1] - pd.DateOffset(years=5):]
        joint = int((recent.close - recent.f1).abs().le(.00051).sum())
        if len(recent) < 250 or joint < .90 * len(recent):
            raise ValueError("Unverified natural gas front series")
        x, links = _roll(x, gas, expected, calendar=gas_expiries, notes=notes,
                         terminal_open=lambda day: _verified_roll_open(archive, m.asset, ticker, x, day))
        x.index.name = "date"
        source = "EIA NYMEX F1/F2 + " + source
        notes.append(f"Continuous adjusted gas. Half-tick matches {matches}/{len(paired)} overall, "
                     f"{joint}/{len(recent)} in five years before splice.")
    clock = (x.index + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert("UTC")
    x["available_utc"] = clock
    x["cut_utc"] = clock
    x = x.loc[x.available_utc <= cutoff].copy()
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.close.gt(0).all()
    lag = (expected - x.index[-1]).days
    if lag:
        notes.append(f"Stale by {lag} calendar days vs expected.")
    for col in ("available_utc", "cut_utc"):
        x[col] = x[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return x, links, dict(source=source, status="stale" if lag else "fresh", detail=" ".join(notes),
                   first=x.index[0].date(), last=x.index[-1].date(), n=len(x),
                   expected=expected.date(), last_available_utc=x.available_utc.iloc[-1],
                   ticker=ticker, vendor_name=meta.get("shortName", ""), bar_type="close")


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    archive = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    (target / "bars").mkdir(parents=True, exist_ok=True)
    rows, log = [], []
    for m in MARKETS:
        row = dict(asset=m.asset, name=m.name, asset_class=m.asset_class, kind=m.kind,
                   unit="index" if m.product == "INDEX" else "price")
        try:
            frame, links, summary = one(m, archive, cutoff, fetch, log)
            if links is not None:
                links.to_csv(target / "gas_rolls.csv", index=False, float_format="%.17g")
            frame.to_csv(target / "bars" / f"{m.asset}.csv", float_format="%.17g")
            row.update(summary)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            row.update(source="Yahoo Finance " + m.symbol, status="unavailable", detail=str(exc)[:120],
                       n=0, ticker=m.symbol, bar_type="unavailable")
        rows.append(row)
        if fetch:
            print(m.asset, row.get("status"), row.get("n"), row.get("last", ""), flush=True)
    cov = pd.DataFrame(rows)
    assert cov.asset.is_unique
    cov.to_csv(target / "coverage_extended.csv", index=False)
    pd.DataFrame(log, columns=["asset", "date", "action", "reason"]).to_csv(
        target / "cleaning_extended.csv", index=False)
    keys = set(NAMES) | {v[0] for v in HISTORICAL.values()} | set(GAS_KEYS)
    source_ledger(raw, archive, keys).to_csv(target / "sources_extended.csv", index=False)
    return cov


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    print(build(**vars(p.parse_args())).groupby(["asset_class", "status"]).size())
