"""Private History instrument registry. No prices or histories in these inputs.

The two auxiliary maps contain instrument identifiers only. Benchmark IDs are
from the investpy resources directory (checked against A49); DTCC tenor pairs
are the printed FX cells in the A45 Vol index dated 2026-12-11. A delivery run
must measure its own coverage from actually accepted rows.
"""
from __future__ import annotations

import csv
from pathlib import Path

from hybrid import collect, fx_sources, market_sources as markets
from scripts.freshness import symbol_calendar
from technicals import feeds, sdr_feed
from vol import cboe, sources as vol

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX_NAMES = dict(
    EUR="Euro", USD="US dollar", CAD="Canadian dollar loonie", AUD="Aussie Australia",
    NZD="Kiwi New Zealand", GBP="Sterling pound cable", CHF="Swiss franc", JPY="Japanese yen",
    CNH="Offshore yuan renminbi", CNY="Onshore yuan renminbi", SGD="Singapore dollar",
    MYR="Malaysian ringgit", IDR="Indonesian rupiah", INR="Indian rupee", PHP="Philippine peso",
    THB="Thai baht", TWD="Taiwan dollar", KRW="Korean won", HKD="Hong Kong dollar",
    BRL="Brazilian real", MXN="Mexican peso", ZAR="South African rand", TRY="Turkish lira",
    PLN="Polish zloty", HUF="Hungarian forint", CZK="Czech koruna", CLP="Chilean peso",
    COP="Colombian peso", PEN="Peruvian sol", ILS="Israeli shekel", DKK="Danish krone",
    NOK="Norwegian krone", SEK="Swedish krona",
)
ASIA = vol.ASIA | {"JPY"}
EMEA = set("TRY ZAR ILS PLN HUF CZK".split())
LATAM = set("BRL MXN COP CLP PEN".split())
TENORS = dict(zip("5 10 21 42 63 126 252".split(), "1W 2W 1M 2M 3M 6M 1Y".split()))
CAL = dict(US="XSIF", CA="CAD", DE="DE", UK="GBP", FR="FR", IT="IT", ES="ES", CH="CHF",
           SE="SEK", NO="NOK", JP="JPY", AU="AUD", NZ="NZD", CN="CNY", SG="SGD", MY="MYR",
           KR="KRW", TW="TWD", HK="HKD", TH="THB", PH="PHP", ID="IDR", IN="INR", MX="MXN",
           BR="BRL", ZA="ZAR", EU="XECB")
SOURCES = {
    "yahoo": "Yahoo Finance", "investing": "Investing.com", "duka": "Dukascopy bid, NY 17:00",
    "nyhour": "Yahoo hourly, NY 17:00", "cross": "Same-date USD legs, NY 17:00",
    "cboe": "Cboe", "stooq": "Stooq", "fred": "FRED", "ecb": "ECB AAA spot curve",
    "mof": "Japan MoF", "bund": "Bundesbank", "boe": "Bank of England", "rba": "RBA",
    "slope": "Same-date yield difference", "sdr": "DTCC SDR 5Y median",
    "swap": "MNB BIRS fixing", "copper": "Westmetall / LME", "eia": "EIA",
    "dtcc": "DTCC FX ATM estimate", "h10": "Fed H.10", "ecbfx": "ECB reference fixing",
}
PRIVATE = "Internal use only. Review vendor and upstream exchange terms before wider use."
PUBLIC = "Retain attribution. Check underlying series terms before wider use."
ROLL = ("Unadjusted vendor front. Marks verified switches to listed contracts only. "
        "Earlier expired contracts unavailable.")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def region(*codes):
    legs = set(codes)
    for group, label in [(ASIA, "Asia"), (EMEA, "EMEA"), (LATAM, "LatAm"),
                         ({"AUD", "NZD"}, "Oceania"), ({"USD", "CAD", "XSIF"}, "North America")]:
        if legs & group and (label != "North America" or legs <= group):
            return label
    return "Europe"


def item(key, name, cls, sub, area, feed, symbol, *, aliases="", cal="", unit="price",
         bar="ohlc", alt="", check="", conv="", source="", second="", prefix="", roll="", tenor=""):
    return dict(id=key, name=name, aliases=aliases, asset_class=cls, sub_class=sub, region=area,
                unit=unit, bar_type=bar, source=source or SOURCES[feed], symbol=str(symbol),
                second=second or SOURCES.get(alt, ""), convention=conv,
                calendar=cal or symbol_calendar(key, "technicals"), roll_note=roll,
                licence=PRIVATE if feed in {"duka", "nyhour", "yahoo", "cross", "investing",
                                             "cboe", "copper"} or roll else PUBLIC,
                feed=feed, second_feed=alt, second_symbol=str(check), prefix=prefix, tenor=tenor)


def fx(coverage):
    h10 = {s for pair in fx_sources.H10 | fx_sources.H10_EXTRA for s in (pair[:3], pair[3:])}
    # collect.DROPPED pairs (USDTRY, 19 Dec 2026) leave the analysis tabs but keep their archived bars here:
    # History refuses to drop a published series (replacements.reconcile).
    for key in sorted(vol.fx_universe() | {"USDCLP", "USDCOP", "USDPEN"} | collect.DROPPED):
        a, b = key[:3], key[3:]
        yahoo = feeds.yahoo_ticker(key)
        if key in vol.SYNTH_FX:
            feed, symbol, alt, check = "cross", key, "nyhour", yahoo
        elif (coverage.get(key, {}).get("source", "").startswith("Dukascopy")
              or key in {"USDILS", "GBPTRY", "EURTRY", "USDCZK", "USDPLN",
                         "CADSGD", "AUDHKD", "CNHJPY", "CHFSGD", "EURHKD", "EURDKK", "GBPCNH",
                         "EURPLN", "NZDSGD", "HKDJPY", "SGDHKD", "USDDKK"}):
            feed, symbol, alt, check = "duka", key, "nyhour", yahoo
        else:
            feed, symbol, alt, check = "nyhour", yahoo, "duka", key
        prefix = "Fed H.10 · noon NY" if {a, b} <= h10 else ""
        if key in {"EURHUF", "USDTRY", "USDHUF", "USDIDR", "USDPHP"}:
            prefix = "ECB reference fixing"
        convention = ("Same-day NY cross vs direct hourly" if feed == "cross" else
                      "NY 17:00 · Dukascopy bid vs Yahoo hourly quote")
        if key in {"USDINR", "USDMYR", "USDTHB", "USDBRL", "USDCNY", "USDKRW", "USDTWD",
                   "EURBRL", "EURINR", "EURKRW", "AUDINR", "AUDKRW", "SGDINR", "SGDTHB", "NZDSEK"}:
            alt, check, convention = "h10", key, "NY 17:00 hourly vs Fed noon NY"
        if key in {"USDIDR", "USDPHP", "USDHUF", "EURHUF"}:
            alt, check, convention = "ecbfx", key, "NY 17:00 hourly vs ECB afternoon fixing"
        second = ""
        if key in {"USDCLP", "USDCOP"}:
            alt, check = "latam", key
            second, convention = (("SII Chile", "NY 17:00 vs SII previous banking-day transactions")
                                  if key == "USDCLP" else ("SFC Colombia TRM", "NY 17:00 vs TRM validity start"))
        if key == "USDPEN":
            alt, check, convention = "investing", "2177", "NY 17:00 vs Investing daily quote, cut differs"
        cal = "FX" if b == "PEN" else symbol_calendar(key, "technicals")
        if cal != "FX":
            cal = "FX+" + cal
        yield item(key, a + "/" + b, "FX", "G10" if {a,b} <= feeds.G10 else "Asia / EM",
                   region(a,b), feed, symbol, aliases=f"{a} {FX_NAMES[a]} {b} {FX_NAMES[b]}",
                   bar="close" if feed == "cross" else "ohlc", cal=cal,
                   alt=alt, check=check, prefix=prefix, second=second,
                   conv=convention)


def volatility():
    for v in cboe.INDICES:
        k = v.ticker
        if k == "RVX":
            yield item(k, f"{k} · {v.name} {v.days}d volatility", "Vol", "Volatility index", "North America",
                       "cboe", k, aliases=v.symbol+" IV", cal="XNYS", unit="%", bar="close",
                       alt="fred", check="RVXCLS", conv="FRED republication · same Cboe series")
            continue
        native = k in markets.CBOE
        yield item(k, f"{k} · {v.name} {v.days}d volatility", "Vol", "Volatility index", "North America",
                   "yahoo" if native else "cboe", "^" + k if native else k, aliases=v.symbol + " IV",
                   cal="XNYS", unit="%", bar="ohlc" if native else "close",
                   alt="cboe" if native else "yahoo", check=k if native else "^" + k,
                   conv="Publisher close vs exchange feed", prefix="Cboe" if native else "")
    for row in read_csv(HERE / "dtcc_tenors.csv"):
        pair = row["symbol"]
        for n in row["sessions"].split():
            t = TENORS[n]
            yield item(f"{pair}_IV_{t}", f"{pair[:3]}/{pair[3:]} {t} ATM IV", "Vol", "FX implied",
                       region(pair[:3], pair[3:]), "dtcc", pair, aliases=pair + " implied volatility",
                       cal="FX", unit="%", bar="close", tenor=n, conv="Trade-driven · latest eligible pool")


def government():
    official = {"US":"FRED", "CA":"Bank of Canada", "DE":"Bundesbank", "UK":"Bank of England",
                "AU":"RBA", "NZ":"RBNZ", "CH":"SNB", "CN":"ChinaBond", "KR":"AsianBondsOnline",
                "ID":"AsianBondsOnline", "PH":"AsianBondsOnline", "TH":"AsianBondsOnline",
                "MY":"Bank Negara Malaysia", "SG":"MAS", "JP":"Japan MoF"}
    names = {"US":"Treasury UST", "DE":"Bund", "UK":"Gilt", "JP":"JGB", "FR":"OAT", "IT":"BTP",
             "AU":"ACGB", "SG":"SGS", "KR":"KTB", "CN":"CGB", "MY":"MGS", "IN":"G-Sec"}
    for row in read_csv(HERE / "benchmarks.csv"):
        c = row["code"]
        for t in ("2Y", "5Y", "10Y", "30Y"):
            k = c + t
            token = f"{c}.yield_{t.lower()}"
            if not row[t] and k not in {"MY2Y", "ID2Y"}:
                continue
            cal = CAL[c]
            name = names.get(c, "")
            alias = " ".join(filter(None, [cal, name, t, name.split()[-1] + t if name else ""]))
            common = dict(cal=cal, unit="bp", aliases=alias)
            core = (k, f"{row['country']} {t} yield", "Rates", "Government", region(cal))
            if not row[t]:
                yield item(*core, "countries", token, source=official[c], bar="close", **common)
                continue
            alt, check = "", ""
            if c == "US":
                alt, check = "fred", "DGS" + t[:-1]
            elif c == "JP":
                alt, check = "mof", t
            elif k in {"DE2Y", "DE10Y"}:
                alt, check = "bund", k
            elif k == "UK10Y":
                alt, check = "boe", "IUDMNPY"
            elif k == "AU10Y":
                alt, check = "rba", k
            elif c in official and k not in {"CA30Y", "AU30Y", "KR10Y"}:
                alt, check = "countries", token
            second = official[c] if alt else ""
            prefix = second if alt and (alt != "countries" or c in {"CA", "DE", "MY"}) else ""
            yield item(*core, "investing", row[t], alt=alt, check=check, second=second,
                       conv="Benchmark vs domestic curve · fixing time and construction differ" if alt else "",
                       prefix=prefix, **common)
    for t in ("2Y", "5Y", "10Y", "30Y"):
        yield item("EU"+t, f"Euro area AAA {t} zero-coupon yield", "Rates", "Government", "Europe",
                   "ecb", "SR_"+t, aliases=f"EUR{t}_AAA", cal="XECB", bar="close", unit="bp")
        if t != "30Y":
            yield item("SE"+t, f"Sweden {t} yield", "Rates", "Government", "Europe",
                       "countries", "SEGVB"+t+"C", source="Sveriges Riksbank", aliases=f"SEK {t}",
                       cal="SEK", bar="close", unit="bp")


def rates():
    for k,v in sdr_feed.ASSETS.items():
        yield item(k, sdr_feed.name(k), "Rates", "Swap", region(k[:3]), "sdr", v,
                   aliases="5Y IRS OIS", bar="close", unit="bp", conv="Median of the trades from 15:00 to 17:00 local, no high/low")
    yield item("USD5YSPREAD", "USD 5Y SOFR swap spread", "Rates", "Spread", "North America",
               "sdr", "USDSOFR-UST5Y", source="DTCC + US Treasury", aliases="SOFR OIS UST 5Y par",
               cal="XSIF", bar="close", unit="bp", conv="Same NY date · trades from 15:00 to 17:00 less Treasury par of about 15:30")
    yield item("HUF5YIRS", "HUF 5Y BIRS", "Rates", "Swap", "EMEA", "swap", "HUF5YIRS",
               aliases="Budapest 6M BUBOR", bar="close", unit="bp")
    for k,v in (markets.SLOPES | {"DIFF_EUR":("US2Y","EU2Y"),"DIFF_JPY":("US2Y","JP2Y")}).items():
        yield item(k, f"{v[0]} − {v[1]}", "Rates", "Spread", "North America", "slope", k,
                   aliases="curve slope", bar="close", unit="bp")
    rates = dict(DFII10="US real yield 10Y", T10YIE="US breakeven 10Y", SOFR="Secured overnight financing rate",
                 SOFR99="SOFR 99th percentile", IORB="Interest on reserve balances", DCPF3M="US financial CP 3M",
                 DTB3="US T-bill 3M", BAMLC0A0CM="ICE BofA US investment grade OAS",
                 BAMLEMCBPIOAS="ICE BofA EM corporate OAS", BAMLH0A0HYM2="ICE BofA US high yield OAS")
    for k,name in rates.items():
        second = k == "SOFR"
        yield item(k, name, "Rates", "Credit" if k.startswith("BAML") else "US rates", "North America",
                   "fred", k, cal="XSIF", bar="close", unit="bp", alt="countries" if second else "",
                   check="US.overnight_fix" if second else "", second="NY Fed" if second else "",
                   conv="Same upstream fixing" if second else "")
    extra = {
        "UK.real_yield_10y":("UKREAL10Y","UK real yield 10Y","Bank of England"),
        "UK.breakeven_10y":("UKBE10Y","UK inflation curve 10Y","Bank of England"),
        "EU.overnight_fix":("ESTR","Euro short-term rate €STR","ECB"),
        "UK.overnight_fix":("SONIA","Sterling overnight rate","Bank of England via FRED"),
        "CA.overnight_fix":("CORRA","Canadian overnight rate","Bank of Canada"),
        "NZ.overnight_fix":("NZON","New Zealand overnight rate","RBNZ"),
        "AU.overnight_fix":("AUON","Australian cash rate","RBA"),
        "MY.overnight_fix":("MYOR","Malaysia overnight rate","BNM"),
        "BR.overnight_fix":("SELIC","Brazil effective overnight rate","BCB"),
        "TH.overnight_fix":("THOR","Thai overnight rate","Bank of Thailand"),
        "MY.interbank_3m":("MY3M","Malaysia 3M interbank","BNM"),
    }
    for country, provider in (("UK", "Bank of England"), ("AU", "ASX / RBA")):
        for i in range(1,5):
            extra[f"{country}.ois_meeting_{i}"] = (f"{country}OIS{i}", f"{country} meeting {i} implied rate", provider)
    for token,(k,name,source) in extra.items():
        cal = CAL[token[:2]]
        yield item(k, name, "Rates", "Domestic curve", region(cal), "countries", token,
                   source=source, cal=cal, bar="close", unit="bp")


# Liquidity proxies have their own IDs. No splice between a fund, cash index,
# futures contract, government curve or physical assessment.
EXTRA = {
    "SOX": ("PHLX Semiconductor", "^SOX", 40034, "XNYS"),
    "DJI": ("Dow Jones Industrial Average", "^DJI", 169, "XNYS"),
    "IXIC": ("Nasdaq Composite", "^IXIC", 14958, "XNYS"),
    "TSX": ("S&P/TSX Composite", "^GSPTSE", 24441, "XTSE"),
    "KOSDAQ": ("KOSDAQ", "^KQ11", 38016, "XKRX"),
    "KOSPI200": ("KOSPI 200", "^KS200", 37427, "XKRX"),
    "SSEC": ("Shanghai Composite", "000001.SS", 40820, "XSHG"),
    "TOPIX": ("TOPIX", "^TOPX", 41042, "XJPX"),
    "KLCI": ("FTSE Bursa Malaysia KLCI", "^KLSE", 961365, "MYR"),
    "JKSE": ("Jakarta Composite", "^JKSE", 29049, "XIDX"),
    "PSEI": ("Philippines PSEi Composite", "PSEI.PS", 49692, "PHP"),
    "MEXBOL": ("Mexico S&P/BMV IPC", "^MXX", 27254, "XMEX"),
    "JSE": ("JSE All Share", "^J203.JO", "", "XJSE"),
    "CAC40": ("CAC 40", "^FCHI", 167, "XPAR"),
    "IBEX": ("IBEX 35", "^IBEX", 174, "XMAD"),
    "MIB": ("FTSE MIB", "FTSEMIB.MI", 177, "XMIL"),
    "SMI": ("Switzerland SMI", "^SSMI", 176, "XSWX"),
    "AEX": ("AEX", "^AEX", 168, "XAMS"),
    "OMX": ("OMX Stockholm 30", "^OMX", 25685, "XSTO"),
    "INDIAVIX": ("India VIX", "^INDIAVIX", 17942, "XNSE"),
}
FUNDS = {
    "EEM": ("iShares MSCI Emerging Markets", 505), "FXI": ("iShares China Large-Cap", 512),
    "EFA": ("iShares MSCI EAFE", 510), "SPY": ("SPDR S&P 500", 525),
    "QQQ": ("Invesco QQQ", 651), "KRE": ("SPDR S&P Regional Banking", 38281),
    "BIZD": ("VanEck BDC Income", 941481), "CSI300_ETF": ("CSI 300 ETF · Shanghai", ""),
}
ALIASES = dict(N225="Nikkei NKY NIKKEI", TAIEX="TWSE", ASX200="AS51", NIFTY="NIFTY50",
               FTSE="FTSE100", RTY="RUT", DJI="DJIA", BOVESPA="IBOV", NDX="NASDAQ",
               EEM="MSCI EM ETF", EFA="MSCI EAFE ETF")


def indices(coverage):
    base = {k:(name,yahoo,invest,symbol_calendar(k,"technicals")) for k,(name,yahoo,invest,_) in markets.INDEX.items()}
    for k,(name,yahoo,invest,cal) in (base|EXTRA).items():
        area = ("Asia" if cal in "XKRX XSES XJPX XNSE XSHG XHKG MYR XIDX PHP THB XTAI".split()
                else "North America" if cal in ("XNYS","XTSE","FX") else "Oceania" if cal == "XASX"
                else "LatAm" if cal in ("BVMF","XMEX") else "EMEA" if cal == "XJSE" else "Europe")
        cls = "FX" if k == "DXY" else "Vol" if k in {"MOVE","INDIAVIX"} else "Equities"
        inv = coverage.get(k, {}).get("source","").startswith("Investing") or k in {"PSEI","TOPIX","KOSPI200"}
        prefix = "Stooq" if k in markets.INDEX and markets.INDEX[k][3] else "Investing.com" if k=="NIFTY" else ""
        if k == "TOPIX":
            yield item(k, name, cls, "Index", area, "investing", invest, cal=cal,
                       alt="yjp", check="998405.T", second="Yahoo Finance Japan",
                       conv="Cash close vs Japanese daily close · latest table")
            continue
        yield item(k, name, cls, "Index", area, "investing" if inv else "yahoo",
                   invest if inv else yahoo, aliases=ALIASES.get(k,""), cal=cal,
                   alt="" if k=="MOVE" else "yahoo" if inv else "investing" if invest else "",
                   check="" if k=="MOVE" else yahoo if inv else invest,
                   prefix=prefix, conv="Yahoo identity excluded" if k=="MOVE" else "Venue close vs vendor cash quote" if invest else "")
    funds = {("CPER" if k=="COPPER" else k):(v[0],markets.FUND_IDS[k]) for k,v in markets.FUNDS.items()}
    for k,(name,invest) in (funds|FUNDS).items():
        cls = "Rates" if k == "TLT" else "Commodities" if k in {"GLD","USO","CPER"} else "Equities"
        cn = k == "CSI300_ETF"
        yield item(k, name, cls, "ETF", "Asia" if cn else "North America", "yahoo",
                   "510300.SS" if cn else k, aliases=ALIASES.get(k,""), cal="XSHG" if cn else "XNYS",
                   alt="investing" if invest else "", check=invest, conv="Raw exchange close" if invest else "")


FUTURES = {
    "WTI":("WTI crude","CL",8849), "BRENT":("Brent last-day financial","BZ",""),
    "NATGAS":("Henry Hub natural gas","NG",8862), "RBOB":("RBOB gasoline","RB",954867),
    "ULSD":("Heating oil","HO",8988), "TTF":("Dutch gas","TTF",""),
    "COPPER":("COMEX copper","HG",8831), "GOLD_FUT":("Gold","GC",8830),
    "SILVER_FUT":("Silver","SI",8836), "PLAT":("Platinum","PL",8910), "PALL":("Palladium","PA",8883),
    "WHEAT":("Chicago wheat","ZW",8917), "CORN":("Corn","ZC",8918),
    "SOY":("Soybeans","ZS",8916), "SOYMEAL":("Soybean meal","ZM",8919),
    "SOYOIL":("Soybean oil","ZL",8915), "RICE":("Rough rice","ZR",13916), "OATS":("Oats","ZO",959199),
    "SUGAR":("Sugar No. 11","SB",8869), "COCOA":("US cocoa","CC",8894),
    "COFFEE":("Coffee C","KC",8832), "COTTON":("US cotton","CT",8851), "OJ":("Orange juice","OJ",8891),
}
BOND_FUT = dict(UST2_FUT=("US 2Y note","ZT"), UST5_FUT=("US 5Y note","ZF"), UST10_FUT=("US 10Y note","ZN"),
                ULTRA10=("Ultra 10Y note","TN"), BOND=("US T-bond","ZB"), ULTRA=("Ultra US T-bond","UB"),
                SOFR3=("3M SOFR","SR3"), FF=("30D fed funds","ZQ"))
INDEX_FUT = dict(ES=("S&P 500 mini","ES"), NQ=("Nasdaq mini","NQ"), NKD=("Nikkei USD","NKD"),
                 YM=("Dow mini","YM"), RTY_FUT=("Russell 2000 mini","RTY"))


def contracts():
    for k,(name,iid,_) in markets.METALS.items():
        yield item(k, name, "Commodities", "Spot metal", "Global", "investing", iid,
                   aliases="gold" if k=="XAUUSD" else "silver", alt="duka", check=k,
                   conv="Investing spot close vs Dukascopy bid at 17:00 New York")
    for k,(name,_,code,check) in markets.ENERGY.items():
        # The US release clock is shared. Brent observations observe London holidays.
        yield item(k+"_SPOT", name, "Commodities", "Physical", "Global", "eia", code,
                   cal="XLON" if k == "BRENT" else "XFED", alt="fred", check=check,
                   bar="close", conv="FRED republication · same upstream source")
    yield item("LME_COPPER", "Copper LME cash settlement", "Commodities", "Physical", "Global",
               "copper", "LME_Cu_cash", cal="XLON", bar="close")
    for k,(name,root,check) in FUTURES.items():
        yield item(k, name+" front future", "Commodities", "Future", "Global", "yahoo", root+"=F",
                   aliases=f"{root} {k.removesuffix('_FUT')}_FUT", cal="IFEU" if k=="TTF" else "XCME", roll=ROLL,
                   alt="investing" if check else "", check=check,
                   conv="Roll and settlement conventions can differ" if check else "")
    for k,(name,root) in (BOND_FUT|INDEX_FUT).items():
        if k == "SOFR3":
            yield item(k, name+" front future", "Rates", "Future", "North America", "investing", 1199745,
                       cal="XCME", aliases="SR3 SRAc1", roll="Unadjusted CME SRAc1. No verified historical roll calendar.",
                       alt="yahoo", check="SR3=F", conv="Sparse daily comparison · front contract may differ")
            continue
        yield item(k, name+" front future", "Rates" if k in BOND_FUT else "Equities", "Future",
                   "Asia" if k=="NKD" else "North America", "yahoo", root+"=F", cal="XCME",
                   aliases=root, roll=ROLL)


def raw_universe():
    coverage = {x["asset"]: x for x in read_csv(ROOT / "technicals/coverage.csv")}
    rows = [*fx(coverage), *government(), *rates(), *volatility(), *indices(coverage), *contracts()]
    if len({x["id"] for x in rows}) != len(rows):
        raise ValueError("Duplicate History id")
    return sorted(rows, key=lambda x: (x["asset_class"], x["id"]))


def universe():
    """Historical identifier and URL registry. Use extensions.universe for acquisition.

    Keep the former provider codes here to verify migrations and provide
    search aliases. This mapping is not the list of active primary feeds.
    """
    entries = raw_universe()
    references = {}
    for group in ("markets", "reference"):
        for row in read_csv(HERE / f"publishers_{group}.csv"):
            key = row["id"], row["role"], row["feed"], row["code"]
            if key in references:
                raise ValueError("Duplicate publisher mapping")
            references[key] = row["url"], row["note"]
    for spec in entries:
        for role, field, symbol in (("source","feed","symbol"), ("second_source","second_feed","second_symbol"),
                                    ("prefix","prefix","prefix")):
            feed, code = spec[field], spec[symbol]
            if feed == "dtcc":
                url = "https://pddata.dtcc.com/ppd/cftcdashboard"
                note = (f"Cumulative Reports → Foreign Exchange. Filter options on {code[:3]}/{code[3:]} "
                        f"around {TENORS[spec['tenor']]} expiry. Desk ATM estimate.")
            elif feed:
                url, note = references.pop((spec["id"], role, feed, code))
            else:
                url = note = ""
            spec[role+"_url"] = url
            spec[role+"_note"] = note
    if references:
        raise ValueError("Orphaned publisher mapping")
    return entries
