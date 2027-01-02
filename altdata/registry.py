"""Alternative-data series. To add one: write a fetcher in sources/ that returns a pandas Series indexed by
datetime.date, then add one entry here. kind picks the comparison set in core.py:
  daily   - one row per day with a weekly travel pattern (day-of-week aligned and holiday-adjusted YoY)
  weekly  - one row per week (4- and 13-week averages against the same weeks a year earlier)
  level   - an index or rate whose level already means something (YoY or change, percentile, distance from a base)
  flash   - one dated customs bulletin and its previous-month match (fetch receives an aware cutoff)
max_lag  - calendar days from the latest observation to today (SGT) before the panel shows STALE; set from the
           publisher's own schedule.
better   - "up" or "down": which way is stronger activity (claims: down).
why      - one line on the macro read and the main caveat.
touches  - the markets a move in the series bears on (FX, rates, equity, commodity), for the Takeaways and cards.
params   - passed to the comparison in core.py (daily: holidays = holiday set, pct_start; level: see core.level).
compact  - True: one short summary line (the 28- and 91-day comparisons) instead of the full daily read.
"""
import datetime as dt

from . import holidays
from .sources import dts, eia, fred, hkimmd, indeed, portwatch, tsa

SERIES = [
    dict(id="tsa", name="TSA checkpoint throughput", group="US consumer: travel", country="US", kind="daily",
         fetch=tsa.fetch, unit="people / day", better="up", max_lag=4,
         source="TSA (tsa.gov/travel/passenger-volumes)", url="https://www.tsa.gov/travel/passenger-volumes",
         touches="USD, UST front end, airlines/US consumer discretionary, jet fuel cracks",
         why="Daily count of people screened at US airports: discretionary services demand, business travel and "
             "leisure. Not seasonally adjusted, never revised. Weather, airline outages and shutdown-era FAA flight "
             "cuts move single weeks; read the 28- and 91-day lines for trend and confirm with jet fuel demand."),
    dict(id="jet", name="Jet fuel product supplied", group="US consumer: travel", country="US", kind="weekly",
         fetch=lambda: eia.fetch("WKJUPUS2"), unit="kb/d", better="up", max_lag=13,
         source="EIA Weekly Petroleum Status Report", url="https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WKJUPUS2&f=W",
         why="Air-travel cross-check on TSA (includes cargo and military). The weekly print is noisy; use the "
             "4-week line."),
    dict(id="gasoline", name="Gasoline product supplied", group="US consumer: driving", country="US", kind="weekly",
         fetch=lambda: eia.fetch("WGFUPUS2"), unit="kb/d", better="up", max_lag=13,
         source="EIA Weekly Petroleum Status Report", url="https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WGFUPUS2&f=W",
         why="Implied US gasoline demand: driving, so a check on whether people who fly less drive instead. Weekly "
             "noise is large (inventory timing); the 4- and 13-week lines carry the signal. Structural efficiency "
             "gains pull the trend down about 0.5-1% a year."),
    dict(id="claims", name="Initial jobless claims", group="US labour", country="US", kind="weekly",
         fetch=lambda: fred.fetch("ICSA"), unit="claims / week (SA)", better="down", max_lag=12, seasonal=False,
         touches="UST 2y, Fed path, USD", source="US Department of Labor via FRED (ICSA)", url="https://fred.stlouisfed.org/series/ICSA",
         why="Weekly layoffs. Rising claims lead payrolls; seasonal adjustment struggles around Thanksgiving, "
             "Christmas and the January reset, so lean on the 4-week line and the YoY."),
    dict(id="wei", name="NY Fed Weekly Economic Index", group="US activity", country="US", kind="level",
         fetch=lambda: fred.fetch("WEI", "2008-01-01"), unit="% (4-quarter GDP growth scale)", better="up", max_lag=12,
         alert=True, touches="UST 2y, Fed path, USD, SPX",
         params=dict(yoy_lag_days=364, pct_start=dt.date(2008, 1, 1), change_days=91),
         source="Federal Reserve Bank of New York via FRED (WEI)", url="https://fred.stlouisfed.org/series/WEI",
         why="Ten weekly series (claims, fuel sales, steel, rail, retail, payroll tax) scaled to read as year-on-year "
             "real GDP growth; the composite this tab's single series should agree with before a view leans on them."),
] + [
    dict(id=f"indeed_{c.lower()}", name=f"Indeed job postings, {n}", group="Labour demand", country=c, kind="level",
         fetch=(lambda c=c: indeed.fetch(c)), unit="index, 1 Feb 2020 = 100 (SA)", better="up", max_lag=16,
         params=dict(yoy_lag_days=364, pct_start=dt.date(2020, 2, 1), base=100.0, change_days=91, stride=7,
                     window_days=7),
         source="Indeed Hiring Lab (CC BY 4.0)", url="https://github.com/hiring-lab/job_postings_tracker",
         why="Postings on Indeed, a 7-day trailing average: labour demand weeks before JOLTS or national vacancy "
             "surveys. Indeed's own share of the market moves the level, so read the change and the cross-country "
             "ranking more than the level.")
    for c, n in (("US", "US"), ("GB", "UK"), ("CA", "Canada"), ("AU", "Australia"), ("DE", "Germany"), ("FR", "France"),
                 ("IE", "Ireland"), ("IT", "Italy"), ("ES", "Spain"), ("NL", "Netherlands"))
]

from .sources import aemo  # noqa: E402

SERIES.append(dict(
    id="au_nsw_demand", name="Australia electricity demand: New South Wales and ACT", group="Australia",
    country="AUS", kind="daily", fetch=aemo.fetch, unit="MW (daily mean)", better="up", max_lag=1,
    compact=True, params=dict(holidays=holidays.NSW, pct_start=aemo.pct_start()),
    source="Australian Energy Market Operator (AEMO), aggregated price and demand, NSW1",
    url="https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/aggregated-data",
    touches="AUD, ACGB 2y, ASX200",
    why="Mean scheduled grid demand over a full NEM day in NSW and the ACT. Activity and industrial shifts "
        "can move it ahead of national data. Temperature, rooftop solar and outages can dominate. Regional "
        "coverage only. End-of-day files use fixed AEST. Percentiles use two full years plus the current year."))


# --- Multi-economy additions (16 Dec 2026, owner's ask: alt data for different economies, used by the Takeaways) ---

TOUCH = {  # markets a country's trade volumes bear on
    "CHN": "CNH, AUD, iron ore/copper, HSI/CSI300, CGB", "JPN": "JPY, Nikkei/TOPIX, JGB", "KOR": "KRW, KOSPI, KTB",
    "TWN": "TWD, TAIEX, semis", "SGP": "SGD (S$NEER), STI", "HKG": "HKD, HSI", "IND": "INR, Nifty, IGB",
    "IDN": "IDR, JCI, coal", "MYS": "MYR, KLCI, palm oil/LNG", "THA": "THB, SET", "VNM": "VND, USD/CNH supply chains",
    "PHL": "PHP, PSEi", "AUS": "AUD, ASX200, ACGB, iron ore/LNG/coal", "NZL": "NZD, dairy", "DEU": "EUR, DAX, Bund",
    "NLD": "EUR, Rotterdam energy/containers", "GBR": "GBP, FTSE, gilts", "FRA": "EUR, CAC, OAT", "ITA": "EUR, BTP spread",
    "USA": "USD, SPX, UST", "CAN": "CAD, TSX, crude", "BRA": "BRL, IBOV, iron ore/soy", "MEX": "MXN, MEXBOL, nearshoring",
    "ZAF": "ZAR, JSE, metals", "NOR": "NOK, Brent", "CHL": "CLP, copper", "WLD": "global cyclicals, AUD/KRW/TWD beta, freight",
}
NAMES = {"CHN": "China", "JPN": "Japan", "KOR": "Korea", "TWN": "Taiwan", "SGP": "Singapore", "HKG": "Hong Kong",
         "IND": "India", "IDN": "Indonesia", "MYS": "Malaysia", "THA": "Thailand", "VNM": "Vietnam", "PHL": "Philippines",
         "AUS": "Australia", "NZL": "New Zealand", "DEU": "Germany", "NLD": "Netherlands", "GBR": "UK", "FRA": "France",
         "ITA": "Italy", "USA": "US", "CAN": "Canada", "BRA": "Brazil", "MEX": "Mexico", "ZAF": "South Africa",
         "NOR": "Norway", "CHL": "Chile", "WLD": "World"}
from .sources import kcs_flash  # noqa: E402

# Same release window next month (at most 31 days), then the 11th or 21st with holiday delays.
# A posting lag of up to seven days occurs in the public archive.
for _end in (10, 20):
    for _flow in ("export", "import"):
        SERIES.append(dict(
            id=f"kr_{_flow[:3]}{_end}", name=f"Korea {_flow}s, first {_end} days",
            country="KOR", group="Korea", kind="level", unit="US$ million", better="up", max_lag=36,
            fetch=lambda day=_end, flow=_flow: kcs_flash.fetch(day, flow),
            source="Korea Customs Service, provisional trade (KOGL Type 1)", url=kcs_flash.BOARD,
            touches="KRW, KOSPI, KTB 2y",
            why=f"Customs {_flow}s for days 1–{_end} of the month. Compare the same cut last year. "
                "Working days, Lunar New Year, chip and energy prices distort nominal totals. "
                "First 20 days include days 1–10. USD millions, rounded to the nearest 100m "
                "where KCS publishes only a headline. Level alerts off."))


from .sources import jp_flash, kr_exports  # noqa: E402

# Publication timestamps override the generic calendar-day lag. Keep these
# separate from the four original KCS level series and their historical study.
for _end in (10, 20):
    SERIES.extend([
        dict(id=f"kr_flash{_end}", name=f"Korea Customs exports, days 1–{_end}", country="KOR",
             group="Korea", kind="flash", unit="USD", better="up", max_lag=36,
             fetch=lambda now, end=_end: kr_exports.fetch(end, now),
             source="Korea Customs Service (KOGL Type 1)", url=kcs_flash.BOARD, touches=TOUCH["KOR"],
             why="Only exports per workday adjust for KCS working days. Semiconductors and destinations "
                 "are cumulative nominal exports. The categories overlap. The 20-day figure includes days 1–10."),
        dict(id=f"jp_flash{_end}", name=f"Japan Customs trade, days 1–{_end}", country="JPN",
             group="Japan", kind="flash", unit="JPY", better="up", max_lag=54,
             fetch=lambda now, end=_end: jp_flash.fetch(end, now),
             source="Japan Ministry of Finance, Trade Statistics", url=jp_flash.BOARD, touches=TOUCH["JPN"],
             why="Provisional exports and imports in yen, unadjusted for working days. Net is exports minus "
                 "imports. The 20-day figure includes days 1–10. Monthly releases can revise the totals."),
    ])


ASIA_LNY = {"CHN", "KOR", "TWN", "SGP", "HKG", "VNM", "MYS", "IDN"}
GROUP = {**{k: "Trade volumes: Asia (ship-tracked)" for k in ("CHN", "JPN", "KOR", "TWN", "SGP", "HKG", "IND", "IDN",
                                                               "MYS", "THA", "VNM", "PHL", "AUS", "NZL")},
         **{k: "Trade volumes: Europe (ship-tracked)" for k in ("DEU", "NLD", "GBR", "FRA", "ITA", "NOR")},
         **{k: "Trade volumes: Americas, Africa, world (ship-tracked)" for k in ("USA", "CAN", "BRA", "MEX", "ZAF", "CHL", "WLD")}}
PW_WHY = ("Seaborne {flow} in tonnes estimated by IMF PortWatch from ship positions (AIS): the earliest read of {n}'s "
          "goods trade, weeks before customs data. Tonnes, not value: bulk and oil dominate the weight, so a price-led "
          "move in customs data will not show here, and a coal or ore swing can swamp containers. Daily data are noisy "
          "and the last days are revised as late ship tracks land; read the 28- and 91-day lines.{lny}")
PW_URL = "https://portwatch.imf.org/pages/cb5856222a5b4105adc6ee7e880a1730"
EXPORTS = ("CHN", "JPN", "KOR", "TWN", "SGP", "HKG", "IND", "IDN", "MYS", "THA", "VNM", "PHL", "AUS", "NZL", "DEU", "NLD",
           "GBR", "FRA", "ITA", "NOR", "USA", "CAN", "BRA", "MEX", "ZAF", "CHL", "WLD")
IMPORTS = ("CHN", "USA", "IND", "DEU", "JPN", "KOR")

from .sources import china_mot  # noqa: E402

# Weekly MoT reports generally appear on Monday or Tuesday for the Sunday just ended.
# Allow a second weekend for holiday carry-over. Omitted reports are never interpolated.
for _field, _label, _unit, _why in (
    ("teu", "China monitored ports, container throughput", "TEU / week",
     "Measures container handling rather than tonnes. Transhipment and empty boxes enter the count."),
    ("parcels", "China express parcel collections", "pieces / week",
     "Tracks e-commerce dispatches. Promotions change timing and counts do not measure spend.")):
    SERIES.append(dict(
        id=f"cn_mot_{_field}", name=_label, country="CHN", group="China", kind="weekly",
        fetch=lambda field=_field: china_mot.fetch(field), unit=_unit, better="up", max_lag=14,
        params=dict(pct_start=dt.date(2024, 1, 1), holidays=holidays.ASIA),
        source="China Ministry of Transport, weekly logistics bulletins", url=china_mot.URL,
        touches="CNH, AUD, HSI, CGB", why=_why + " Weekly comparisons use the Sunday nearest "
        "the corresponding Lunar New Year or Golden Week date in holiday windows. "
        "A missing release removes the affected comparisons. Percentiles use the available rolling archive."))


for flow, isos in (("export", EXPORTS), ("import", IMPORTS)):
    for iso in isos:
        lunar = iso in ASIA_LNY
        windows = {"IND": holidays.INDIA, "JPN": holidays.JAPAN}.get(
            iso, holidays.ASIA if lunar else holidays.PLAIN)
        adjustment = {"IND": " Compared at the same offset from Diwali in the festival window.",
                      "JPN": " Japan Golden Week is aligned from 29 April to 6 May."}.get(iso, "")
        SERIES.append(dict(
            id=f"pw_{flow[:3]}_{iso.lower()}", name=f"{NAMES[iso]} seaborne {flow}s", country=iso if iso != "WLD" else "World",
            group=GROUP[iso] if flow == "export" else "Trade volumes: imports (domestic demand, ship-tracked)",
            kind="daily", fetch=(lambda iso=iso, flow=flow: portwatch.trade(iso, flow)), unit="tonnes / day", better="up",
            max_lag=12, compact=True,
            params=dict(holidays=windows, pct_start=dt.date(2020, 1, 1)),
            source="IMF PortWatch (Daily_Trade_Data_REG)", url=PW_URL, touches=TOUCH[iso],
            why=PW_WHY.format(flow=flow + "s", n=NAMES[iso], lny=" Lunar New Year and Golden Week windows are compared "
                              "with the same days around last year's holiday." if lunar else adjustment)))

from .sources import destatis  # noqa: E402

# Thursdays: prior Saturday is five days old, then up to twelve before the next release.
SERIES.append(dict(
    id="de_truck", name="Germany truck toll mileage", country="DEU", group="Germany: industry",
    kind="daily", fetch=destatis.fetch, unit="index (2021 = 100, calendar and seasonally adjusted)",
    better="up", max_lag=12, compact=True, touches="EUR, Bund 2y, DAX",
    params=dict(holidays=holidays.PLAIN, pct_start=dt.date(2010, 1, 1)),
    source="Destatis, Deutsche Bundesbank and BALM (42191-b01, KSB)", url=destatis.REPORT + ".html",
    why="Mileage of trucks with at least four axles on German motorways can flag a turn in industrial output. "
        "Destatis updates daily readings on Thursdays. Germany's calendar effects are already adjusted. "
        "Cross-border traffic, rerouting and revisions to the experimental adjustment can distort the read."))


CHOKE = (
    ("Strait of Hormuz", "hormuz", "Brent/Dubai spreads, tanker rates, JPY/KRW/INR (oil importers), Gulf risk"),
    ("Bab el-Mandeb Strait", "bab", "Red Sea security, Europe-Asia freight, Brent"),
    ("Suez Canal", "suez", "Europe-Asia freight, EGP, euro-area goods inflation"),
    ("Panama Canal", "panama", "US Gulf-Asia LNG/grain, freight, PAB/COP"),
    ("Malacca Strait", "malacca", "Asia oil and container flows, SGD, MYR"),
    ("Taiwan Strait", "taiwan", "TWD, regional risk premium, China coastal trade"),
    ("Cape of Good Hope", "cape", "rerouting around the Red Sea, freight, ZAR"),
)
for name, sid, touch in CHOKE:
    SERIES.append(dict(
        id=f"pw_cp_{sid}", name=f"{name} transits", group="Shipping chokepoints (ship-tracked)", country="Global",
        kind="daily", fetch=(lambda name=name: portwatch.chokepoint(name)), unit="ships / day", better="up",
        max_lag=12, compact=True, params=dict(holidays=holidays.PLAIN, pct_start=dt.date(2020, 1, 1)),
        source="IMF PortWatch (Daily_Chokepoints_Data)", url="https://portwatch.imf.org/pages/chokepoints", touches=touch,
        why="Daily count of ships through the passage (all types), from AIS: security shocks, rerouting and canal "
            "draft limits show here first. Small daily counts swing by single ships; read the 28-day line. "
            "'Better = up' here means more traffic, not better for every market."))

# Taipower updates daily through yesterday. Allow the current morning before declaring yesterday missing.
from .sources import taipower  # noqa: E402

SERIES.append(dict(
    id="tw_peak", name="Taiwan estimated daily peak power demand", country="TWN",
    group="Taiwan", kind="daily", fetch=taipower.fetch, unit="MW", better="up", max_lag=2, compact=True,
    params=dict(holidays={"Lunar New Year": holidays.ASIA["Lunar New Year"]}, pct_start=dt.date(2024, 1, 1)),
    source="Taiwan Power Company, adapted from open data 24945 + 25850 (OGDL-Taiwan 1.0)",
    url="https://data.gov.tw/dataset/25850", touches="TWD, TAIEX, semis",
    why="Estimated system peak in MW from operating reserve divided by the published reserve ratio. "
        "Useful for factory demand, but temperature, holidays and rounded inputs matter. "
        "This is an instantaneous peak across users, not chips alone. Lunar New Year adjusted."))


SERIES += [
    dict(id="hk_mainland", name="Hong Kong arrivals: Mainland visitors", group="Asia consumer: travel", country="HK",
         kind="daily", fetch=lambda: hkimmd.fetch("Mainland Visitors", "Arrival"), unit="arrivals / day", better="up",
         max_lag=4, params=dict(holidays=holidays.ASIA, pct_start=dt.date(2024, 3, 1)),
         source="Hong Kong Immigration Department (data.gov.hk)",
         url="https://data.gov.hk/en-data/dataset/hk-immd-set5-statistics-daily-passenger-traffic",
         touches="HSI (consumer, Macau-linked), HKD, CNY consumer sentiment",
         why="Daily Mainland arrivals at every Hong Kong control point: Chinese discretionary spending and Hong "
             "Kong retail and hotel demand, ahead of monthly retail sales. Day trips dominate the count, so spend per "
             "visitor can diverge; 2023 reopening distorts YoY until 2024, so percentiles start Mar 2024."),
    dict(id="dts_withheld", name="US withheld income and payroll taxes", group="US labour", country="US",
         kind="weekly", fetch=dts.withheld_weekly, unit="$m / week", better="up", max_lag=10,
         source="US Treasury Daily Treasury Statement (FiscalData API)",
         url="https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/",
         touches="UST 2y, Fed path, USD, US consumer",
         why="Taxes withheld from pay, deposited daily: nominal wage bill (jobs x hours x pay) with no survey. "
             "Paydays and month-ends move single weeks, so read the 4- and 13-week lines; January withholding-table "
             "changes and the Feb 2023 statement redesign (spliced here) bend the YoY."),
]


# MOEA calendar through 2027: January 2027 due 24 Feb, so the Dec print remains valid
# for 31 + 24 - 1 days. Month ends fall within core.level's six-day YoY / quarter tolerance.
from .sources import moea_orders  # noqa: E402

SERIES.append(dict(
    id="tw_orders", name="Taiwan monthly export orders", country="TWN", group="Taiwan",
    kind="level", fetch=moea_orders.fetch, seed=moea_orders.seed, unit="US$ million", better="up", max_lag=54,
    params=dict(pct_start=dt.date(1984, 1, 1)), source="Taiwan MOEA, adapted from open data 6845 (OGDL-Taiwan 1.0)",
    url="https://data.gov.tw/dataset/6845", touches="TWD, TAIEX, semis",
    why="Monthly USD orders received by Taiwan firms, released around the 20th of the next month. "
        "Look for changes versus a year ago. Offshore production, pricing, holiday timing and cancellations "
        "can separate orders from domestic shipments. Nominal levels trend, so level alerts are off."))


# --- Numbers that speakers on the shows we read say they watch (2 Jan 2027, owner's ask), where a free source exists ---

def _bn(s):
    return s / 1000.0


def _yoy(s):
    """Monthly index to % YoY, dated at month end."""
    import pandas as pd
    m = s.copy()
    m.index = pd.to_datetime(m.index) + pd.offsets.MonthEnd(0)
    g = (100 * (m / m.shift(12) - 1))[m.index.to_series().diff(12).dt.days.between(360, 370)].dropna()
    return pd.Series(g.values, index=g.index.date)


_DTS = dict(country="US", group="US income and taxes", kind="level", better="up", max_lag=20,
            source="US Treasury Daily Treasury Statement (FiscalData API)",
            url="https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/",
            touches="UST bill supply and the quarterly refunding, UST 10y, USD, SPX")
SERIES += [
    dict(_DTS, id="dts_nonwithheld", name="US income tax not withheld from pay, last four months", unit="% YoY",
         fetch=lambda: dts.nonwithheld_growth(1), params=dict(pct_start=dt.date(2007, 1, 1), window_days=490, stride=7),
         why="Estimated payments and balances due: capital gains, bonuses, business income, so the quickest cash read of "
             "the wealth effect and of the deficit. Base trap: Los Angeles wildfire relief moved 2025 payments to 15 "
             "October 2025, which lifts late 2025 and depresses the comparison for late 2026. Read it beside the two-year "
             "line. Held from the 10th to the 23rd around each instalment."),
    dict(_DTS, id="dts_nonwithheld_2y", name="US income tax not withheld from pay, yearly pace over two years",
         unit="% a year", fetch=lambda: dts.nonwithheld_growth(2),
         params=dict(pct_start=dt.date(2008, 1, 1), window_days=855, stride=7),
         why="The same four-month sum against two years earlier, as a yearly pace: looks through one-off shifts in last "
             "year's due dates. A fall here as well as in the one-year line is the real warning."),
    dict(id="indeed_us_new", name="Indeed new job postings, US", group="Labour demand", country="US", kind="level",
         fetch=lambda: indeed.fetch("US", "new postings"), unit="index, 1 Feb 2020 = 100 (SA)", better="up", max_lag=16,
         params=dict(yoy_lag_days=364, pct_start=dt.date(2020, 2, 1), base=100.0, change_days=91, stride=7, window_days=7),
         source="Indeed Hiring Lab (CC BY 4.0)", url="https://github.com/hiring-lab/job_postings_tracker",
         touches="UST 2y, Fed path, USD",
         why="Postings on Indeed for seven days or less. Total postings can rise because old adverts stay up; new ones "
             "falling while the total rises means slower hiring, not more demand."),
    dict(id="ppi_bankruptcy", name="US producer price: bankruptcy and other commercial lawyers", group="US credit stress",
         country="US", kind="level", fetch=lambda: _yoy(fred.fetch("PCU541110541110903")), unit="% YoY", better="down",
         max_lag=54, params=dict(pct_start=dt.date(2015, 12, 1)),
         source="US Bureau of Labor Statistics via FRED (PCU541110541110903)",
         url="https://fred.stlouisfed.org/series/PCU541110541110903", touches="HY and CCC spreads, Russell 2000, UST 2y",
         why="What lawyers charge for bankruptcy and other business work: demand for restructurings. The index also covers "
             "other commercial work and law-firm fee inflation, so only an acceleration says something."),
    dict(id="fed_custody", name="Treasuries held at the New York Fed for foreign central banks", group="Dollar funding",
         country="US", kind="level", fetch=lambda: _bn(fred.fetch("WMTSECL1")), unit="$bn", better="up", max_lag=12,
         params=dict(pct_start=dt.date(2010, 1, 1)), source="Federal Reserve H.4.1 via FRED (WMTSECL1)",
         url="https://fred.stlouisfed.org/series/WMTSECL1", touches="USD/Asia, JPY, CNH, UST 5-10y, cross-currency basis",
         why="Wednesday level, face value. A falling level often goes with a rising dollar, when foreign central banks sell "
             "Treasuries to support their currencies. Moves to other custodians look the same."),
]
