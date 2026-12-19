"""Map C13 outcomes to common instruments and local CPI jurisdictions.

Grouping changes only how tab votes meet. The original map and its price
source, availability, clock, quote and measured risk stay with every outcome.
"""
from __future__ import annotations

import argparse
import re
from math import sqrt
from pathlib import Path

import pandas as pd

from attention.calendar_markets import CCY, COUNTRY

TABS = {"analogs", "cftc", "countries", "hybrid", "technicals", "trend"}
# C14 groups ECB members for calendars. C15 needs the national CPI.
REPORTER = {**COUNTRY, "Germany": "DE", "Spain": "ES", "France": "FR", "Italy": "IT"}

# Canonicalise by actual priced market, not the name of the signal.
# In particular TL1 uses the ETF while Technicals uses 000300.SS.
ALIASES = {
    "trend:CSI300": "ETF510300", "tech:N225": "NKY", "tech:RTY": "RUT",
    "tech:WTI": "WTI_FUT", "tech:NATGAS": "NATGAS_FUT",
    "tech:GOLD_FUT": "GOLD", "feeds:UST10 fut": "ZN=F", "feeds:UST2 fut": "ZT=F",
    "feeds:HeatOil": "HO=F", "feeds:Gasoline": "RB=F", "feeds:JSE ALSI": "JSEALSI",
}
# C13's recorded FX conventions. Crosses keep their native tapes. The USD
# inverses are measured as exact reciprocal prices by c13.prices.supplement.
FX_ORDER = "EUR GBP AUD NZD USD CAD CHF NOK SEK SGD CNH JPY".split()
NATIONAL = {
    "US": """AMZN AVGO BANK BKLN BKX COMP CRWV DIA DJI DJT DJU DXY GOOGL HGX HYG IGV IHF ITA
             IWM IXB IYR IYT KBE KBWB KRE KRX LQD META MID MOVE MSFT MU NBI NDX NDX_SPX NVDA
             NYA ORCL OSX QQQ RLG RLV RSP RUA RUI RUT SKEW SMH SNDK SOX SOXX SP600 SPREIT SPX
             SPXEW SPX_UTEN SPY TLT TN=F UB=F VIX VIX3M VIXY VNQ VVIX VXN XAU XBI XHB XLB XLC
             XLE XLF XLI XLK XLP XLRE XLU XLV XLY XME XOI XOP XRT XSW ZB=F ZF=F ZN=F ZQ=F ZT=F""",
    "AR": "ARGT", "AT": "ATX", "AU": "ASX200", "BE": "BEL20", "BR": "BOVESPA EWZ",
    "CA": "TSX", "CH": "SMI", "CL": "ECH",
    "CN": "ASHR CHINEXTF CSI300 ETF510300 FTXIN9 HSCEI MCHI SHCOMP SSE50F SZCOMP",
    "DE": "DAX", "DK": "OMXC25", "EA": "SX5E", "ES": "IBEX", "FI": "OMXH25", "FR": "CAC",
    "GB": "FTSE FTSE250", "HK": "ETF3033 EWH HSI HSTECH", "ID": "JKSE LQ45", "IL": "EIS",
    "IN": "INDA NIFTY NIFTYBANK NIFTYIT SENSEX", "IT": "FTSEMIB", "JP": "ETF1306 EWJ NIY=F NKD=F NKY",
    "KR": "EWY KODEX200 KOSDAQ KOSPI SAMSUNG SKHYNIX", "MX": "EWW MXX", "MY": "KLSE",
    "NL": "AEX", "NO": "OSEBX", "NZ": "NZX50", "PH": "EPHE PSEI", "PL": "EPOL",
    "SA": "KSA", "SE": "OMX30", "SG": "STI", "TH": "SET TDEX THD", "TR": "BIST100",
    "TW": "EWT TAIEX TSMC", "ZA": "JSE40 JSEALSI",
    # Cross-market baskets, commodities, commodity vol and relative prices.
    "": """ACWI BRENT BTCUSD COPPER COPPER_GOLD CPER DBA EEM EFA EXV1 GDX GLD GOLD GOLD_SILVER
           GVZ HO=F HSI_SPX ICLN KOSPI_SPX NATGAS NATGAS_FUT OVX PA=F PL=F RB=F SILVER_FUT STOXX600 TTF
           USO US_DE_10Y US_JP_10Y US_JP_2Y VNQI WTI WTI_FUT XAGUSD XAUUSD""",
}
LOCAL = {asset: code for code, members in NATIONAL.items() for asset in members.split()}


def instrument(outcome: str) -> tuple[str, int, str]:
    """Return canonical instrument, direction multiplier and underlying market."""
    prefix, sep, name = outcome.partition(":")
    if sep and prefix not in {"tech", "trend", "hybrid", "feeds"}:
        raise ValueError(f"Unexpected C13 tape prefix: {outcome}")
    key = ALIASES.get(outcome, name if sep else prefix)
    if key in LOCAL:
        return key, 1, LOCAL[key]
    candidate = key.upper().replace("/", "").replace("-", "")
    base, terms = candidate[:3], candidate[3:]
    if base in CCY and terms in CCY and base != terms:
        # In the C13 universe every non-USD cross has a preferred base.
        left, right = [FX_ORDER.index(ccy) if ccy in FX_ORDER else len(FX_ORDER)
                       for ccy in (base, terms)]
        if left == right:
            raise ValueError(f"Unknown C13 FX convention: {key}")
        country = CCY[terms] if base == "USD" else CCY[base] if terms == "USD" else ""
        return (base + terms, 1, country) if left < right else (terms + base, -1, country)
    if re.fullmatch(r"[A-Z]{2}(?:\d+Y){1,3}", key) and key[:2] in NATIONAL.keys() | {"UK", "EU"}:
        return key, 1, {"UK": "GB", "EU": "EA"}.get(key[:2], key[:2])
    if key[:3] in CCY and re.fullmatch(r"5Y[A-Z0-9]+", key[3:]):
        return key, 1, CCY[key[:3]]
    raise ValueError(f"Unreviewed C13 outcome: {outcome}")


def crosswalk(maps: pd.DataFrame) -> pd.DataFrame:
    """Keep one row for every pinned map, including unavailable instruments."""
    if not maps["map"].is_unique or maps["map"].isna().any():
        raise ValueError("C13 map must be unique and non-null")
    if not set(maps.tab).issubset(TABS | {"moves", "scanner"}):
        raise ValueError("Unrecognised tab")
    parts = {k: instrument(k) for k in maps.loc[maps.role != "joint", "outcome"].unique()}
    legs = maps.loc[maps.role.isin(["leg_a", "leg_b"])].groupby("id").outcome.unique()
    if set(legs.index) != set(maps.loc[maps.role == "joint", "id"]):
        raise ValueError("Unpaired Hybrid mapping")
    local_pairs = {}
    for pair, outcomes in legs.items():
        if len(outcomes) != 2:
            raise ValueError(f"Expected two Hybrid outcomes for {pair}")
        a, b = [parts[k][2] for k in outcomes]
        local_pairs[pair] = a if a == b else ""
    records = []
    for row in maps.itertuples(index=False):
        if row.role == "joint":
            asset, orientation, country, reason = "", 1, local_pairs[row.id], "joint"
        else:
            asset, orientation, country = parts[row.outcome]
            if (orientation < 0) != row.source.startswith("1 / "):
                raise ValueError(f"FX orientation disagrees with C13 source on map {row.map}")
            if row.tab == "countries":
                country = REPORTER[row.id.split("|", 1)[0]]
            if row.tab not in TABS:
                asset, reason = "", "outside_six_tabs"
            elif row.source == "Unavailable":
                asset, reason = "", "no_tape"
            else:
                reason = "inverse" if orientation < 0 else "direct"
        records.append((row.map, asset, orientation, country, row.tab, row.role, row.outcome, reason))
    result = pd.DataFrame(records, columns=["map", "asset", "orientation", "country",
                                           "tab", "role", "outcome", "reason"])
    units = maps.unit.groupby(result.asset.to_numpy()).nunique().drop("", errors="ignore")
    if units.gt(1).any():
        raise ValueError("Mixed quote units on common instrument")
    return result.sort_values("map").reset_index(drop=True)


def compare_tapes(events, tags, table):
    """Compare coincident C13 paths, separately from the combined-score scan."""
    eligible = events.score.ge(60) & events.entry_date.ge("2005-01-01") & events.bar_utc.isna()
    x = events.loc[eligible].merge(tags[["event", "known_date"]], how="left", on="event", validate="1:1")
    x = x.merge(table, how="left", on="map", validate="m:1")
    if x[["known_date", "asset"]].isna().any().any():
        raise ValueError("Missing archived tag or C13 map")
    keys = ["asset", "known_date", "entry_date"]
    x = x[x.asset != ""].sort_values(["score", "event"], ascending=[False, True])
    x = x.drop_duplicates([*keys, "tab"]).dropna(subset=["r5"])
    # Compare signed native risk units. No claim that the two clocks or
    # volatilities coincide, or that -r is a reciprocal price return.
    x["move"] = x.orientation * x.r5 / (x.sd60 * sqrt(5))
    x = x[[*keys, "tab", "outcome", "move"]]
    pairs = x.merge(x, on=keys, suffixes=("_a", "_b"))
    pairs = pairs[pairs.tab_a < pairs.tab_b].copy()
    pairs["same_tape"] = pairs.outcome_a == pairs.outcome_b
    pairs["opposite"] = pairs.move_a * pairs.move_b < 0
    pairs["gap"] = (pairs.move_a - pairs.move_b).abs() > .1
    return pairs.groupby("same_tape").agg(pairs=("asset", "size"), opposite=("opposite", "sum"),
                                          gap=("gap", "sum"))


def build(c13: Path, output: Path):
    table = crosswalk(pd.read_csv(c13 / "mapping.csv", keep_default_na=False))
    table.to_csv(output, index=False, lineterminator="\n")
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("c13", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tags", type=Path, help="C14 tags.csv.gz for the 5d tape check")
    args = parser.parse_args()
    table = build(args.c13, args.output)
    if args.tags:
        fields = ["event", "map", "entry_date", "bar_utc", "score", "r5", "sd60"]
        events = pd.read_csv(args.c13 / "events.csv", usecols=fields, low_memory=False)
        tags = pd.read_csv(args.tags, usecols=["event", "known_date"])
        print(compare_tapes(events, tags, table))
