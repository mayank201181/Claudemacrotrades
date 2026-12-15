"""Public exchange prices for the weekly historical overlays.

Input cache files are private. Return observed exchange-date series only.
Most ETFs use vendor closes (splits reflected, distributions not reinvested).
Futures use the vendor's front series except for the linked NYMEX curves.
"""
from __future__ import annotations

import gzip
import json
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode

import exchange_calendars as xc
import numpy as np
import pandas as pd

from hybrid import transport


# Calendar, conservative local completion clock, zone. Earlier scheduled closes
# on short days do not advance the admission clock. Futures use New York labels.
_VENUES = """
US XNYS 1600 America/New_York
VO XNYS 1700 America/New_York
DX ICE 1700 America/New_York
FU CMES 1700 America/New_York
UT 24/7 2400 UTC
JP XTKS 1530 Asia/Tokyo
KR XKRX 1530 Asia/Seoul
TW XTAI 1330 Asia/Taipei
AU XASX 1615 Australia/Sydney
HK XHKG 1610 Asia/Hong_Kong
UK XLON 1640 Europe/London
FR XPAR 1800 Europe/Paris
DA XETR 1745 Europe/Berlin
DE XETR 1800 Europe/Berlin
CH XSWX 1800 Europe/Zurich
CA XTSE 1700 America/Toronto
BR BVMF 1800 America/Sao_Paulo
MX XMEX 1600 America/Mexico_City
NL XAMS 1800 Europe/Amsterdam
IT XMIL 1800 Europe/Rome
ES XMAD 1800 Europe/Madrid
BE XBRU 1800 Europe/Brussels
AT XWBO 1800 Europe/Vienna
SE XSTO 1800 Europe/Stockholm
DK XCSE 1800 Europe/Copenhagen
NO XOSL 1700 Europe/Oslo
FI XHEL 1900 Europe/Helsinki
TR XIST 1900 Europe/Istanbul
IN XBOM 1600 Asia/Kolkata
CN XSHG 1600 Asia/Shanghai
SG XSES 1800 Asia/Singapore
TH XBKK 1700 Asia/Bangkok
MY XKLS 1800 Asia/Kuala_Lumpur
ID XIDX 1700 Asia/Jakarta
NZ XNZE 1800 Pacific/Auckland
ZA XJSE 1800 Africa/Johannesburg
"""
VENUES = {v: (cal, int(h), zone) for v, cal, h, zone in
          (line.split() for line in _VENUES.strip().splitlines())}

# One observable instrument per ID. Country and sector funds stay distinct
# from the benchmark. I index, E ETF, F future, C cryptocurrency.
_CATALOG = """
SPX ^GSPC US I S&P 500
NDX ^NDX US I Nasdaq 100
VIX ^VIX VO I VIX
DXY DX-Y.NYB DX I US Dollar Index
BRENT BZ=F FU F Brent
GOLD GC=F FU F Gold
SX5E ^STOXX50E DE I Euro Stoxx 50
DAX ^GDAXI DA I DAX
NKY ^N225 JP I Nikkei 225
HSI ^HSI HK I Hang Seng
KOSPI ^KS11 KR I KOSPI
TAIEX ^TWII TW I TAIEX
ASX200 ^AXJO AU I S&P/ASX 200
WTI CL=F FU F WTI
COPPER HG=F FU F Copper
NATGAS NG=F FU F US natural gas
SILVER_FUT SI=F FU F Silver
BTCUSD BTC-USD UT C Bitcoin / USD
LQD LQD US E iShares iBoxx Investment Grade Corporate Bond ETF
HYG HYG US E iShares iBoxx High Yield Corporate Bond ETF
DJI ^DJI US I Dow Jones Industrial Average
COMP ^IXIC US I Nasdaq Composite
RUT ^RUT US I Russell 2000
SOX ^SOX US I PHLX Semiconductor
BKX ^BKX US I KBW Nasdaq Bank
ATX ^ATX AT I Austrian Traded Index
BEL20 ^BFX BE I BEL 20
BOVESPA ^BVSP BR I Bovespa
TSX ^GSPTSE CA I S&P/TSX Composite
SMI ^SSMI CH I Swiss Market Index
CHINEXTF 159915.SZ CN E E Fund ChiNext ETF
ETF510300 510300.SS CN E Huatai-PineBridge CSI 300 ETF
SSE50F 510050.SS CN E ChinaAMC SSE 50 ETF
SHCOMP 000001.SS CN I Shanghai Composite
SZCOMP 399001.SZ CN I Shenzhen Component
EXV1 EXV1.DE DE E iShares STOXX Europe 600 Banks UCITS ETF
STOXX600 ^STOXX DE I STOXX Europe 600
OMXC25 ^OMXC25 DK I OMX Copenhagen 25
IBEX ^IBEX ES I IBEX 35
OMXH25 ^OMXH25 FI I OMX Helsinki 25
CAC ^FCHI FR I CAC 40
ETF3033 3033.HK HK E CSOP Hang Seng TECH Index ETF
HSCEI ^HSCE HK I Hang Seng China Enterprises
JKSE ^JKSE ID I Jakarta Composite
LQ45 ^JKLQ45 ID I Jakarta LQ45
NIFTY ^NSEI IN I Nifty 50
NIFTYBANK ^NSEBANK IN I Nifty Bank
NIFTYIT ^CNXIT IN I Nifty IT
SENSEX ^BSESN IN I BSE Sensex
FTSEMIB FTSEMIB.MI IT I FTSE MIB
ETF1306 1306.T JP E NEXT FUNDS TOPIX ETF
KODEX200 069500.KS KR E Samsung KODEX 200 ETF
KOSDAQ ^KQ11 KR I KOSDAQ
MXX ^MXX MX I Mexican IPC
KLSE ^KLSE MY I FTSE Bursa Malaysia KLCI
AEX ^AEX NL I AEX Amsterdam
OSEBX OSEBX.OL NO I Oslo Benchmark
NZX50 ^NZ50 NZ I S&P/NZX 50
OMX30 ^OMX SE I OMX Stockholm 30
STI ^STI SG I Straits Times
TDEX TDEX.BK TH E ThaiDEX SET50 ETF
BIST100 XU100.IS TR I BIST 100
FTSE ^FTSE UK I FTSE 100
FTSE250 ^FTMC UK I FTSE 250
ACWI ACWI US E iShares MSCI ACWI ETF
ARGT ARGT US E Global X MSCI Argentina ETF
ASHR ASHR US E Xtrackers Harvest CSI 300 China A-Shares ETF
ECH ECH US E iShares MSCI Chile ETF
EEM EEM US E iShares MSCI Emerging Markets ETF
EFA EFA US E iShares MSCI EAFE ETF
EIS EIS US E iShares MSCI Israel ETF
EPHE EPHE US E iShares MSCI Philippines ETF
EPOL EPOL US E iShares MSCI Poland ETF
EWH EWH US E iShares MSCI Hong Kong ETF
EWJ EWJ US E iShares MSCI Japan ETF
EWT EWT US E iShares MSCI Taiwan ETF
EWW EWW US E iShares MSCI Mexico ETF
EWY EWY US E iShares MSCI South Korea ETF
EWZ EWZ US E iShares MSCI Brazil ETF
GDX GDX US E VanEck Gold Miners ETF
ICLN ICLN US E iShares Global Clean Energy ETF
IGV IGV US E iShares Expanded Tech-Software ETF
IHF IHF US E iShares US Healthcare Providers ETF
INDA INDA US E iShares MSCI India ETF
ITA ITA US E iShares US Aerospace & Defense ETF
IWM IWM US E iShares Russell 2000 ETF
IYR IYR US E iShares US Real Estate ETF
IYT IYT US E iShares US Transportation ETF
KBE KBE US E SPDR S&P Bank ETF
KRE KRE US E SPDR S&P Regional Banking ETF
KSA KSA US E iShares MSCI Saudi Arabia ETF
MCHI MCHI US E iShares MSCI China ETF
RSP RSP US E Invesco S&P 500 Equal Weight ETF
SMH SMH US E VanEck Semiconductor ETF
SOXX SOXX US E iShares Semiconductor ETF
THD THD US E iShares MSCI Thailand ETF
VNQ VNQ US E Vanguard Real Estate ETF
VNQI VNQI US E Vanguard Global ex-US Real Estate ETF
XBI XBI US E SPDR S&P Biotech ETF
XHB XHB US E SPDR S&P Homebuilders ETF
XLB XLB US E Materials Select Sector SPDR
XLC XLC US E Communication Services Select Sector SPDR
XLE XLE US E Energy Select Sector SPDR
XLF XLF US E Financial Select Sector SPDR
XLI XLI US E Industrial Select Sector SPDR
XLK XLK US E Technology Select Sector SPDR
XLP XLP US E Consumer Staples Select Sector SPDR
XLRE XLRE US E Real Estate Select Sector SPDR
XLU XLU US E Utilities Select Sector SPDR
XLV XLV US E Health Care Select Sector SPDR
XLY XLY US E Consumer Discretionary Select Sector SPDR
XME XME US E SPDR S&P Metals & Mining ETF
XOP XOP US E SPDR S&P Oil & Gas Exploration & Production ETF
XRT XRT US E SPDR S&P Retail ETF
XSW XSW US E SPDR S&P Software & Services ETF
BANK ^BANK US I Nasdaq Bank
DJT ^DJT US I Dow Jones Transportation Average
DJU ^DJU US I Dow Jones Utility Average
HGX ^HGX US I PHLX Housing
IXB ^IXB US I Materials Select Sector
KRX ^KRX US I KBW Nasdaq Regional Banking
MID ^MID US I S&P MidCap 400
NBI ^NBI US I Nasdaq Biotechnology
NYA ^NYA US I NYSE Composite
OSX ^OSX US I PHLX Oil Service
RLG ^RLG US I Russell 1000 Growth
RLV ^RLV US I Russell 1000 Value
RUA ^RUA US I Russell 3000
RUI ^RUI US I Russell 1000
SP600 ^SP600 US I S&P SmallCap 600
SPREIT ^SP500-60 US I S&P 500 Real Estate
SPXEW ^SPXEW US I S&P 500 Equal Weight
XAU ^XAU US I PHLX Gold and Silver
XOI ^XOI US I NYSE Arca Oil
GVZ ^GVZ VO I Cboe Gold Volatility
OVX ^OVX VO I Cboe Crude Oil Volatility
SKEW ^SKEW VO I Cboe SKEW
VIX3M ^VIX3M VO I Cboe 3-Month Volatility
VVIX ^VVIX VO I Cboe VIX of VIX
VXN ^VXN VO I Cboe Nasdaq-100 Volatility
JSE40 ^J200.JO ZA I FTSE/JSE Top 40
"""
MARKETS = {k: (ticker, venue, kind, name) for k, ticker, venue, kind, name in
           (row.split(maxsplit=4) for row in _CATALOG.strip().splitlines())}
# Inception, name transition or the last unexplained change of scale.
_FLOORS = {"NKY": "1989-03-01", "ASX200": "2000-04-03", "SMH": "2011-12-21", "KRX": "2009-09-08",
           "ETF510300": "2012-05-28", "ETF3033": "2020-08-28", "KODEX200": "2002-10-14",
           "TDEX": "2007-09-06", "ETF1306": "2001-07-13", "CHINEXTF": "2011-12-09",
           "SSE50F": "2005-02-23"}
_STUDY_FUNDS = set("ETF510300 ETF3033 KODEX200 TDEX ETF1306 ASHR THD EPHE CHINEXTF SSE50F "
                   "EWY EWW EWZ EWT EWH INDA EPOL ECH KSA ARGT EIS IXB".split())
# Some local ETFs are tagged EQUITY. Match an explicit exchange and fund
# name in addition to the ticker and currency. Shanghai uses two spellings.
_LOCAL_FUNDS = {
    "ETF510300": ("SHH", {"Huatai-PineBridge CSI 300 ETF", "Huatai-PB CSI 300 ETF"}),
    "SSE50F": ("SHH", {"China 50 ETF", "ChinaAMC China 50 ETF"}),
    "CHINEXTF": ("SHZ", {"E Fund ChiNext ETF"}),
    "TDEX": ("SET", {"ThaiDEX SET50"}),
}
_FUND_CURRENCIES = {"CN":"CNY", "HK":"HKD", "KR":"KRW", "JP":"JPY", "TH":"THB", "DE":"EUR", "US":"USD"}
# New York settlement window ends in minutes since local midnight.
_SETTLE = {"BRENT": 870, "WTI": 870, "NATGAS": 870, "COPPER": 780, "GOLD": 810,
           "SILVER_FUT": 805, "DXY": 1020}
_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
_REFUSAL = {401, 403, 429, 451}
_CN_AUCTIONS = {"CHINEXTF", "ETF510300", "SSE50F"}


@lru_cache(maxsize=128)
def _calendar(name, year):
    try:
        return xc.get_calendar(name, start=f"{year-1}-12-01", end=f"{year}-12-31")
    except (ValueError, KeyError, NotImplementedError):
        return None


@lru_cache(maxsize=16)
def _holiday_rules(name, year):
    # XBOM, XSHG and XSES can run out of published dates before New Year.
    # Financial holiday rules are provisional. Never use them to create bars.
    import holidays
    if name in holidays.list_supported_financial():
        return holidays.financial_holidays(name, years=[year-1,year])
    return {}


def _bell(symbol, day):
    cal, hhmm, zone = VENUES[MARKETS[symbol][1]]
    schedule = _calendar(cal, day.year)
    if schedule is not None:
        return schedule.session_close(day)
    return (day+pd.Timedelta(hours=hhmm//100, minutes=hhmm%100)).tz_localize(zone)


def expected(symbol: str, now: pd.Timestamp) -> str:
    """Latest due exchange date, using provisional holiday rules outside published spans."""
    cal, hhmm, zone = VENUES[MARKETS[symbol][1]]
    local = pd.Timestamp(now).tz_convert(zone)
    day = local.tz_localize(None).normalize()
    if local.hour * 100 + local.minute < hhmm:
        day -= pd.Timedelta(days=1)
    if cal != "24/7":
        schedule = _calendar(cal, day.year)
        if schedule is not None:
            # A year can end after the calendar object's final listed session.
            # date_to_session raises out-of-bounds on those December holidays.
            day = schedule.sessions.asof(day)
            # A temporary later close (for example on KR exam days) overrides
            # the usual clock. ICE here supplies holidays for the dollar index.
            if cal != "ICE" and schedule.session_close(day) > local:
                day = schedule.previous_session(day)
        else:
            closed = _holiday_rules(cal, day.year)
            while day.weekday() >= 5 or day.date() in closed:
                day -= pd.Timedelta(days=1)
    return day.date().isoformat()


class _Archive:
    """Compressed receipts live only under the caller's private cache."""

    def __init__(self, root, offline):
        self.root, self.offline = Path(root)/"markets", offline
        self.blocked = False

    def get(self, key, url):
        path = self.root/(key+".gz")
        ledger = path.with_suffix(".json")
        if self.offline:
            meta = json.loads(ledger.read_text())
            body = gzip.decompress(path.read_bytes())
            if meta["url"] != url or sha256(body).hexdigest() != meta["sha256"]:
                raise ValueError("Mismatched public receipt")
            return body, pd.Timestamp(meta["fetched"]).tz_convert("UTC")
        if self.blocked and url.startswith(_YAHOO):
            raise RuntimeError("Chart source declined further requests")
        fetched = pd.Timestamp.now(tz="UTC")

        def stop_on_refusal(seconds, reason):
            if getattr(reason, "code", None) in _REFUSAL:
                self.blocked |= url.startswith(_YAHOO)
                raise reason

        try:
            with transport.SHARED.on_backoff(stop_on_refusal):
                body = transport.get_bytes(url, timeout=25)
        except HTTPError as exc:
            # Some refusals are terminal, without a transport backoff.
            if exc.code in _REFUSAL and url.startswith(_YAHOO):
                self.blocked = True
            raise
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(body, compresslevel=2, mtime=0))
        ledger.write_text(json.dumps(dict(url=url, fetched=fetched.isoformat(), sha256=sha256(body).hexdigest())))
        return body, fetched


def _chart(store, symbol, now, interval="1d"):
    ticker, venue, kind, _ = MARKETS[symbol]
    if ticker.upper().endswith("=X"):
        raise ValueError("Daily spot FX is not an exchange index")
    if interval == "1d":
        key = symbol
        start = pd.Timestamp(year=1900, month=1, day=1, tz="UTC")
        params = dict(interval=interval, period1=int(start.timestamp()),
                      period2=int((now.normalize()+pd.Timedelta(days=1)).timestamp()))
        if symbol in _STUDY_FUNDS:
            params["events"] = "splits"
    else:
        key = interval+"/"+symbol
        params = dict(interval=interval, range="5d")
    body, seen = store.get(key, _YAHOO+quote(ticker, safe="")+"?"+urlencode(params))
    r = json.loads(body)["chart"]["result"][0]
    m = r["meta"]
    product = dict(I="INDEX", F="FUTURE", E="ETF", C="CRYPTOCURRENCY")[kind]
    local_fund = (m["instrumentType"] == "EQUITY" and symbol in _LOCAL_FUNDS
                  and m.get("exchangeName") == _LOCAL_FUNDS[symbol][0]
                  and m.get("longName") in _LOCAL_FUNDS[symbol][1])
    if (m["symbol"].upper() != ticker.upper() or m["dataGranularity"] != interval or
            (kind == "E" and m["currency"] != _FUND_CURRENCIES[venue]) or
            (m["instrumentType"] != product and not local_fund)):
        raise ValueError("Ticker, product or frequency mismatch")
    zone = m["exchangeTimezoneName"]
    idx = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None)
    frame = pd.DataFrame(r["indicators"]["quote"][0], index=idx)
    if interval != "1d":
        return frame.dropna(subset=["close"]), m, seen
    frame.index = idx = idx.normalize()
    frame = frame.loc[idx <= pd.Timestamp(expected(symbol, min(now, seen)))]
    # A forming bar never matures in cache. On overnight instruments the
    # evening quote can have *today's* date while trading tomorrow's session.
    if symbol in _SETTLE:
        edge = seen.tz_convert("America/New_York").tz_localize(None).normalize()
        frame = frame[frame.index < edge]
    period = (m.get("currentTradingPeriod") or {}).get("regular") or {}
    if period.get("end", 0) > seen.timestamp() and period.get("start"):
        live = pd.Timestamp(period["start"], unit="s", tz="UTC").tz_convert(zone)
        frame = frame[frame.index != live.tz_localize(None).normalize()]
    # A delayed response can still carry an old intraday quote just after
    # the bell. Require a market timestamp at or beyond the scheduled close.
    _, _, local_zone = VENUES[venue]
    current = seen.tz_convert(local_zone).tz_localize(None).normalize()
    if current in frame.index:
        stamp = pd.Timestamp(m.get("regularMarketTime", 0), unit="s", tz="UTC")
        if stamp < _bell(symbol, current):
            frame = frame[frame.index != current]
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    return frame, m, r.get("events", {}).get("splits", {})


def _auction_reference(symbol, within, price, meta, day, time):
    """Historical intraday bars can lose the mainland ETF closing auction.

    Only accept the next session's explicit prior close if the tape runs up
    to the auction, that field sits inside the day's observed range and the
    next session's change reconciles it on both native resolutions.
    """
    if symbol not in _CN_AUCTIONS or time.normalize() <= day:
        return False
    cal = _calendar("XSHG", time.year)
    if (cal is None or not cal.is_session(time.normalize())
            or cal.sessions.asof(time.normalize()-pd.Timedelta(days=1)) != day):
        return False
    bell = cal.session_close(day).tz_convert("Asia/Shanghai").tz_localize(None)
    return (bell-pd.Timedelta(minutes=5) <= within.index[-1] < bell and
            within.low.min() <= price <= within.high.max() and
            np.isclose(meta["fulldayPrice"]-meta["fulldayChange"], price, rtol=1e-6))


def _endpoint(store, symbol, day, now):
    """Require both Yahoo native resolutions. Never insert a last tick as a settlement."""
    values = []
    for interval in ("1m", "5m"):
        x, meta, seen = _chart(store, symbol, now, interval)
        if pd.Timestamp(expected(symbol, seen)) < day:
            raise ValueError("Session still trading on capture")
        quote_time = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC")
        time = quote_time.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None)
        within = x[x.index.normalize() == day]
        if within.empty:
            raise ValueError("No intraday comparison")
        if symbol in _SETTLE:
            if not day+pd.Timedelta(hours=18) <= time < day+pd.Timedelta(hours=41):
                raise ValueError("Unclear prior settlement date")
            price = float(meta["previousClose"])
            if symbol != "DXY" and not np.isclose(meta["fulldayPrice"]-meta["fulldayChange"], price, rtol=1e-6):
                raise ValueError("Settlement and change disagree")
            end = day+pd.Timedelta(minutes=_SETTLE[symbol])
            window = within[(within.index >= end-pd.Timedelta(minutes=5)) & (within.index < end)]
            tol = abs(price)*1e-6
            if not window.low.min()-tol <= price <= window.high.max()+tol:
                raise ValueError("Closing field outside settlement window")
        else:
            previous = time.normalize() > day
            if previous:
                later = x.index[x.index.normalize() > day].normalize().unique()
                if len(later) != 1 or later[0] != time.normalize():
                    raise ValueError("Ambiguous previous session")
                price = float(meta["previousClose"])
            else:
                if time.normalize() != day:
                    raise ValueError("Quote for wrong day")
                end = _bell(symbol, day)
                if quote_time < end-pd.Timedelta(minutes=1) or end > seen:
                    raise ValueError("Intraday quote does not establish a close")
                price = float(meta["regularMarketPrice"])
            # These two native charts end before the closing auction.
            if not (previous and symbol in ("KOSDAQ", "NZX50")):
                if not (np.isclose(within.close.iat[-1], price, rtol=1e-6)
                        or _auction_reference(symbol, within, price, meta, day, time)):
                    raise ValueError("Unconfirmed terminal field")
        values.append(price)
    if not np.isfinite(values).all() or not np.isclose(*values, rtol=1e-6):
        raise ValueError("Different endpoints")
    return values[0]


def _official(store, symbol, day):
    if symbol == "NKY":
        url = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"
        raw, seen = store.get("publisher_NKY", url)
        data = pd.read_csv(BytesIO(raw), encoding="cp932", encoding_errors="replace")
        dates, closes = data["Date of Data"], data.Close
    else:
        url = f"https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?date={day:%Y%m01}&response=json"
        raw, seen = store.get("publisher_TAIEX", url)
        payload = json.loads(raw)
        if payload.get("stat") != "OK" or "TAIEX" not in payload["title"]:
            raise ValueError("No TAIEX endpoint")
        data = pd.DataFrame(payload["data"], columns=payload["fields"])
        dates, closes = data.Date, data["Closing Index"]
    if pd.Timestamp(expected(symbol, seen)) < day:
        raise ValueError("Premature publisher reading")
    value = closes[pd.to_datetime(dates, format="%Y/%m/%d", errors="coerce") == day].item()
    return float(str(value).replace(",", ""))


def _clean(frame, symbol):
    x = frame.copy()
    value = pd.to_numeric(x.close, errors="coerce")
    ok = np.isfinite(value) & (value.ne(0) if symbol == "WTI" else value.gt(0))
    if symbol not in ("BTCUSD", "DJI"):
        ok &= x.index.weekday < 5
    x["close"] = value
    x = x.loc[ok].loc[_FLOORS.get(symbol):]
    if symbol in ("WTI", "NATGAS"):
        x = x.reindex(columns=["open", "high", "low", "close"])
        valid = (x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high))
        x.loc[~valid, "open"] = np.nan
    repeated = x.close.ne(x.close.shift()).cumsum()
    return x[x.groupby(repeated).cumcount() < 2].copy()


# These two left extensions use only the same instrument. Overlap is checked
# before combining. The weekly Nikkei loader avoids a monthly web crawl.
_HISTORY = {
    "DJI": ("dowr", "vincentarelbundock/Rdatasets/master/csv/stevedata/DJIA.csv",
            "date", "value", .0001, "stevedata"),
    "BTCUSD": ("btc", "coinmetrics/data/master/csv/btc.csv", "time", "PriceUSD", .01, "Coin Metrics"),
}


def _extend(store, symbol, frame):
    key, path, date, field, tolerance, name = _HISTORY[symbol]
    raw, _ = store.get(key, "https://raw.githubusercontent.com/"+path)
    history = pd.read_csv(BytesIO(raw), usecols=[date, field], index_col=date, parse_dates=[date])[field]
    history = history.dropna().sort_index()
    if symbol == "DJI":
        history = history.loc["1896-10-07":]
    ratio = (history/frame.close-1).dropna().abs()
    if len(ratio) < 250 or ratio.le(tolerance).mean() < .90 or not history.index.is_unique:
        raise ValueError("Unverified prefix")
    prefix = history[history.index < frame.index[0]].rename("close").to_frame()
    return pd.concat([prefix, frame]), name


def _topix_scale(store, s):
    """Require independent TOPIX cash evidence for the pre-2015 fund units."""
    boundary = pd.Timestamp("2015-01-05")
    if boundary not in s.index or not s.pct_change().at[boundary] < -.75:
        return s
    url = ("https://raw.githubusercontent.com/kohta-MGU/2026_DataVisualization/"
           "7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv")
    try:
        raw, _ = store.get("TOPIX_history", url)
        reference = pd.read_csv(BytesIO(raw), index_col=0, parse_dates=True).Close
        ratios = (s/reference).dropna()
        earlier, later = ratios[ratios.index < boundary], ratios[ratios.index >= boundary]
        if (min(len(earlier), len(later)) >= 250
                and np.isclose(earlier.tail(60).median()/later.head(60).median(), 10, rtol=.02)
                and np.isclose(earlier.iat[-1]/later.iat[0], 10, rtol=.02)):
            s.loc[s.index < boundary] /= 10
            return s
    except _REJECT:
        pass
    return s.loc[boundary:].copy()


def _fund_prices(store, series, events, zone, symbol, opens=None):
    """Detect missing split adjustments. TOPIX ETF has two documented scale errors."""
    s = series.copy()
    if symbol in _STUDY_FUNDS:
        starts = s.index[s.index.to_series().diff().dt.days.gt(45)]
        if len(starts):
            s = s.loc[starts[-1]:].copy()
    if symbol == "ETF1306":
        s = _topix_scale(store, s)
    for event in events.values():
        day = pd.Timestamp(event["date"], unit="s", tz="UTC").tz_convert(zone).tz_localize(None).normalize()
        if day <= s.index[0] or day > s.index[-1]:
            continue
        i = s.index.searchsorted(day)
        factor = float(event["numerator"])/float(event["denominator"])
        jump = s.iat[i]/s.iat[i-1]
        if factor <= 0:
            raise ValueError("Malformed split")
        # Issuer dates https://nextfunds.jp/news/2026/pd_260330a.html
        # Only undo the duplicate event when both rows and both neighbours agree.
        if (symbol == "ETF1306" and day == pd.Timestamp("2026-03-30") and factor == 10
                and jump < .5 and i+2 < len(s) and s.index[i+2] == pd.Timestamp("2026-04-01")
                and np.allclose(s.iloc[i:i+2]*factor, [s.iat[i-1], s.iat[i+2]], rtol=.075)):
            if day >= s.index[-1]-pd.DateOffset(years=1):
                raw, _ = store.get("TOPIX_check", _YAHOO+"1306.T?interval=60m&range=1y")
                r = json.loads(raw)["chart"]["result"][0]
                if r["meta"]["symbol"] != "1306.T" or r["meta"]["dataGranularity"] not in ("60m", "1h"):
                    raise ValueError("Unverified ETF cross-check")
                ix = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None)
                first = pd.Series(r["indicators"]["quote"][0]["open"], index=ix).groupby(ix.normalize()).first()
                for date in s.index[i:i+2]:
                    if date >= first.index[0] and not np.isclose(first.at[date], opens.at[date]*factor, rtol=.012):
                        raise ValueError("ETF split conflicts with hourly data")
            s.iloc[i:i+2] *= factor
        elif abs(np.log(jump)) > .20 and abs(np.log(jump*factor)) < .08:
            raise ValueError("Unadjusted split")
    if s.pct_change().abs().gt(.40).any():
        raise ValueError("Unverified fund scale")
    return s


def _curve(store, symbol):
    if symbol == "WTI":
        books = [("eia_cl", "pet/xls/PET_PRI_FUT_S1_D.xls")]
        columns = ["Cushing, OK Crude Oil Future Contract 1 ", "Cushing, OK Crude Oil Future Contract 2 "]
    else:
        books = [("gasf", "ng/hist_xls/RNGC1d.xls"), ("eia_gas2", "ng/hist_xls/RNGC2d.xls")]
        columns = ["Natural Gas Futures Contract 1 ", "Natural Gas Futures Contract 2 "]
    curves = []
    for key, path in books:
        raw, _ = store.get(key, "https://www.eia.gov/dnav/"+path)
        df = pd.read_excel(BytesIO(raw), sheet_name="Data 1", header=2, index_col=0)
        curves.append(df.iloc[:, :2 if symbol == "WTI" else 1])
    curve = pd.concat(curves, axis=1).sort_index()
    if not curve.index.is_unique or any(not str(c).startswith(columns[i]) for i,c in enumerate(curve)):
        raise ValueError("Unexpected EIA contracts")
    curve.columns = ["f1", "f2"]
    return curve


def _rolls(symbol, idx):
    # Contract cutoffs use planned exchange holidays, never observed price jumps.
    months = pd.period_range(idx[0], idx[-1], freq="M")
    closed = xc.get_calendar("XNYS").regular_holidays.holidays(months[0].start_time, months[-1].end_time)
    holidays = np.busdaycalendar(holidays=closed.to_numpy(dtype="datetime64[D]"))
    if symbol == "WTI":
        base = months.start_time+pd.Timedelta(days=24)
    else:
        base = (months+1).start_time
    return pd.DatetimeIndex(np.busday_offset(base.to_numpy(dtype="datetime64[D]"), -3,
                            "backward" if symbol == "WTI" else "forward", busdaycal=holidays))


def _linked(symbol, x, curve, day):
    """Causal F1/F2 links. Beyond the archive, omit the roll-night gap only."""
    curve = curve.loc[curve.dropna().index[0]:day]
    official = curve.f1.dropna()
    difference = (x.close-official).abs().dropna()
    if symbol == "NATGAS" and len(difference):
        difference = difference.loc[difference.index[-1]-pd.DateOffset(years=5):]
    if len(difference) < 250 or difference.le(.0051 if symbol == "WTI" else .00051).mean() < .90:
        raise ValueError("Unverified front-tenor alignment")
    s = pd.concat([official, x.close[x.index > official.index[-1]]])
    links = pd.Series(1., index=s.index)
    pairs = curve.dropna()
    for expiry in _rolls(symbol, s.index):
        i = s.index.searchsorted(expiry, side="right")
        if not 0 < i < len(s):
            continue
        j = pairs.index.searchsorted(expiry, side="right")-1
        if expiry <= official.index[-1] and j >= 0 and (expiry-pairs.index[j]).days <= 7:
            before, after = pairs.iloc[j]
        else:
            before, after = s.iat[i-1], x.at[s.index[i], "open"]
            if pd.isna(after) and i == len(s)-1:
                return (s*links.cumprod()).iloc[:-1]
        if not (np.isfinite([before,after]).all() and min(before,after) > 0):
            raise ValueError("Invalid roll link")
        links.iat[i] *= before/after
    return s*links.cumprod()


_REJECT = (ValueError, OSError, KeyError, IndexError, TypeError, RuntimeError, OverflowError,
           ArithmeticError, EOFError)


def _one(store, symbol, day, now, *, confirmation=None):
    ticker, _, kind, _ = MARKETS[symbol]
    source = "Yahoo Finance "+ticker
    frame, metadata, events = _chart(store, symbol, now)
    if frame.close.count() < 2:
        raise ValueError("Snapshot only")
    if symbol in ("NKY", "TAIEX"):
        try:
            frame.loc[day, "close"] = _official(store, symbol, day)
            source += " + "+("Nikkei" if symbol == "NKY" else "TWSE")+" close"
        except _REJECT:
            pass
    if symbol != "BTCUSD" and (day not in frame.index or pd.isna(frame.at[day, "close"])):
        try:
            frame.loc[day, "close"] = _endpoint(confirmation or store, symbol, day, now)
            source += " + verified 1m/5m closing field"
        except _REJECT:
            pass  # Leave the previous completed session visible as stale.
    if symbol in _HISTORY:
        try:
            frame, prefix = _extend(store, symbol, frame)
            source += " + "+prefix
        except _REJECT:
            pass
    x = _clean(frame.sort_index(), symbol)
    if len(x) < 2:
        raise ValueError("Insufficient completed history")
    s = x.close
    if symbol in ("WTI", "NATGAS"):
        s = _linked(symbol, x, _curve(store, symbol), day)
        source = "EIA NYMEX F1/F2 + "+source+" · linked at expiry, post-archive roll gaps omitted"
    elif kind == "F":
        source += " · front future, roll gaps retained"
    elif kind == "E":
        s = _fund_prices(store, s, events, metadata["exchangeTimezoneName"], symbol, x.get("open"))
        source += " · ETF price, no dividend reinvestment"
        if symbol == "ETF1306":
            source += " · TOPIX scale and duplicate split screened"
    elif symbol == "BTCUSD":
        source += " · complete UTC days"
    elif symbol == "DXY":
        source += " · exchange index, early vendor reconstruction"
    elif symbol == "DAX":
        source += " · performance index"
    elif symbol == "SPX":
        source += " · includes predecessor history"
    elif symbol == "NKY":
        source += " · from "+_FLOORS[symbol]+" after Saturday trading and early source differences"
    if (len(s) < 2 or not s.index.is_unique or not s.index.is_monotonic_increasing or
            s.index[-1] > day or not np.isfinite(s).all()):
        raise ValueError("Invalid daily tape")
    return s.astype(float).rename_axis("date").rename(symbol), source


def collect(cache: Path, now: pd.Timestamp, *, offline=False) -> dict[str, dict]:
    """Fetch once per market or verify cached receipts offline. No unobserved fills."""
    store = _Archive(cache, offline)
    now = pd.Timestamp(now).tz_convert("UTC")
    output = {}
    for symbol, (ticker, venue, kind, name) in MARKETS.items():
        calendar, hhmm, zone = VENUES[venue]
        group = {"DX":"FX", "FU":"Commodities", "VO":"Volatility", "UT":"Crypto"}.get(venue,"Equities")
        if symbol in ("HYG", "LQD"):
            group = "Credit"
        day = expected(symbol, now)
        row = dict(name=name, group=group, unit="%", source="Yahoo Finance "+ticker,
                   calendar=calendar, expected=day, timezone=zone, close=f"{hhmm//100:02}:{hhmm%100:02}")
        try:
            row["series"], row["source"] = _one(store, symbol, pd.Timestamp(day), now)
        except Exception as exc:
            # Upstream parsers, including legacy EIA workbooks, have different
            # error types. Do not publish response text or private cache paths.
            row["series"] = pd.Series(index=pd.DatetimeIndex([], name="date"), dtype=float, name=symbol)
            row["issue"] = f"Unavailable public history ({type(exc).__name__})"
        if calendar != "24/7" and _calendar(calendar, now.tz_convert(zone).year) is None:
            row["source"] += " · provisional exchange holiday rules"
        output[symbol] = row
    # Some valid responses still show the prior session's closing field.
    # At the end of the batch recheck delayed fields once, using the same
    # public endpoints. Do not repeat a refusal or replace the earlier tape.
    original = _Archive(cache, True)
    later = _Archive(Path(cache)/"confirm", offline)
    for symbol, row in output.items():
        if store.blocked or later.blocked:
            break
        old, day = row["series"], pd.Timestamp(row["expected"])
        if (old.empty or old.index[-1] >= day or MARKETS[symbol][2] not in ("I", "E")
                or not (store.root/"1m"/(symbol+".json")).is_file()):
            continue
        try:
            fresh, source = _one(original, symbol, day, now, confirmation=later)
        except _REJECT:
            continue
        if fresh.index[-1] == day and fresh.iloc[:-1].equals(old):
            row.update(series=fresh, source=source+" · delayed close confirmed")
    return output
