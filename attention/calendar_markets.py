"""Issuer mapping for published Attention instruments. Never infer a bank from free text."""
import re

BANK = dict(US="FOMC", EA="ECB", GB="BoE", JP="BoJ", AU="RBA", NZ="RBNZ", CA="BoC", CH="SNB",
            NO="Norges", SE="Riksbank", CN="PBoC", IN="RBI", ID="BI", KR="BoK", MY="BNM",
            PH="BSP", SG="MAS", TH="BoT", TW="CBC", MX="Banxico", BR="BCB", ZA="SARB")
COUNTRY = {
    "Australia": "AU", "Brazil": "BR", "Canada": "CA", "China": "CN", "Euro area": "EA",
    "France": "EA", "Germany": "EA", "India": "IN", "Indonesia": "ID", "Italy": "EA",
    "Japan": "JP", "Malaysia": "MY", "Mexico": "MX", "New Zealand": "NZ", "Norway": "NO",
    "Philippines": "PH", "Singapore": "SG", "South Africa": "ZA", "South Korea": "KR",
    "Spain": "EA", "Sweden": "SE", "Switzerland": "CH", "Taiwan": "TW", "Thailand": "TH",
    "United Kingdom": "GB", "United States": "US",
}
CCY = dict(USD="US", EUR="EA", GBP="GB", JPY="JP", AUD="AU", NZD="NZ", CAD="CA", CHF="CH",
           NOK="NO", SEK="SE", CNY="CN", CNH="CN", INR="IN", IDR="ID", KRW="KR", MYR="MY",
           PHP="PH", SGD="SG", THB="TH", TWD="TW", MXN="MX", BRL="BR", ZAR="ZA", HKD="HK",
           HUF="HU", TRY="TR", PLN="PL", CLP="CL", COP="CO", DKK="DK")
# Underlying exposure, not the listing venue of a country ETF. Include FOMC for
# global baskets, dollar commodities, credit, crypto and volatility benchmarks.
_MARKETS = {
    "US": """ACWI AMZN AVGO BANK BKLN BKX BOND BRENT BTC BTCUSD COMP COPPER CPER CRWV DBA DJI DJIA
             DJT DJU DXY EEM EFA FAO_FOOD FF GASOLINE GDX GLD GOLD GOOGL GVZ HEATOIL HENRYHUB HGX
             HYG ICLN IGV IHF ITA IWM IXB IYR IYT KBE KBWB KRE LQD META MID MOVE MSEAFE MSEM MSFT
             MU NATGAS NBI NDX NVDA NYA ORCL OSX OVX PALL PLAT RBOB RLG RLV RSP RTY RUA RUI RUT
             SKEW SMH SNDK SOFR3 SOX SOXX SP600 SPREIT SPX SPXEW TLT ULSD ULTRA ULTRA10 USO UTEN
             VIX VIX3M VNQ VNQI VVIX VXN WTI XAG XAGUSD XAU XAUUSD XBI XHB XLB XLC XLE XLF XLI
             XLK XLP XLRE XLU XLV XLY XME XOI XOP XRT XSW SILVER""",
    "EA": "AEX ATX BEL20 CAC DAX EXV1 FTSEMIB IBEX OMXH25 STOXX600 SX5E TTF",
    "GB": "FTSE FTSE250", "AU": "ASX200 AS51", "NZ": "NZX50", "CA": "TSX", "CH": "SMI",
    "CN": "ASHR CHINEXTF CSI300 ETF3033 ETF510300 EWH FTXIN9 HSCEI HSI HSTECH MCHI SHCOMP SSE50F SZCOMP",
    "JP": "N225 NKY NKY_JPY ETF1306 EWJ", "KR": "EWY KODEX200 KOSDAQ KOSPI KRX SAMSUNG SKHYNIX",
    "TW": "EWT TAIEX TWSE TSMC", "IN": "INDA NIFTY NIFTYBANK NIFTYIT SENSEX", "SG": "STI",
    "MY": "KLSE", "TH": "SET TDEX THD", "PH": "EPHE PSEI", "ID": "JKSE LQ45",
    "NO": "OSEBX", "SE": "OMX30", "MX": "EWW MEXBOL MXX", "BR": "BOVESPA EWZ IBOV",
    "ZA": "JSEALSI JSE40", "TR": "BIST100", "AR": "ARGT", "CL": "ECH", "IL": "EIS",
    "PL": "EPOL", "SA": "KSA", "DK": "OMXC25",
}
_INDEX = {k: c for c, codes in _MARKETS.items() for k in codes.split()}
_RATES = dict(US="US", UST="US", AU="AU", ACGB="AU", JP="JP", JGB="JP", UK="GB", GILT="GB",
              EU="EA", DE="EA", BUND="EA", ES="EA", IT="EA", FR="EA", **CCY)


def _banks(name):
    # Materialize the fixed C13 prefixes only. No ticker substring matches.
    key = name.rsplit(":", 1)[-1].upper().replace(" ", "").replace("/", "").removesuffix("_FUT")
    if key in _INDEX:
        return {_INDEX[key]}
    if key in {"US_DE_10Y", "US_JP_10Y", "US_JP_2Y"}:
        return {"US", _RATES[key[3:5]]}
    if "_" in key:
        return set().union(*(_banks(leg) for leg in key.split("_")))
    if len(key) == 6 and key[:3] in CCY and key[3:] in CCY:
        return {CCY[key[:3]], CCY[key[3:]]}
    if key in CCY:
        return {CCY[key]}
    mat = re.fullmatch(r"([A-Z]{2,4})(?:\d+[YS].*|\d+(?:FUT)?|)", key)
    issuer = _RATES.get(mat[1]) if mat else None
    return {issuer} if issuer else set()


def banks_for(row):
    """Issuer countries for one desk row or C13 map. Both legs count on a pair."""
    x = row.get("x") or {}
    if row.get("role") in {"leg_a", "leg_b"}:
        return _banks(row["outcome"])
    instrument = x.get("instrument") or row.get("instrument") or row.get("id", "")
    result = _banks(instrument)
    country = COUNTRY.get(x.get("country") or instrument.split("|")[0])
    if country and instrument != "FAO_FOOD":
        result.add(country)
    if row.get("tab") == "countries":
        # C13's primary outcome for local macro indicators is the local
        # currency versus USD (or DXY). Keep alternate local outcomes local.
        role = row.get("role") or (row.get("fwd") or {}).get("role") or "fx"
        indicator = x.get("indicator") or row.get("id", "").split("|")[-1]
        if role == "fx" or indicator in {"fx_usd", "fx_fix"}:
            result.add("US")
    if row.get("tab") == "cftc" and instrument in CCY:
        result.add("US")
    for leg in (x.get("a"), x.get("b")):
        if isinstance(leg, str):
            result.update(_banks(leg))
    return result
