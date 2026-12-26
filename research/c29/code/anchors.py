"""Scheduled currency events, built independently of prices.

The date column is a deadline, a festival or a publication as stated, never a
manufactured transaction timestamp. Sign is the proposed currency direction.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from io import BytesIO
import json

import holidays
import pandas as pd

from providers import OUT, get, G10

FROM = date(2000, 1, 1)
UNTIL = date(2027, 2, 27)
FIELDS = (
    "event_id family kind ccy sign date known_date knowledge label amount unit "
    "foreign_share usd_m scale_basis source known_source note asset_class market "
    "metric_known proxy_share proxy_known"
).split()
GIT = "https://raw.githubusercontent.com/"
HOL = GIT + "vacanza/holidays/v0.110/holidays/"
HOLPY = "https://api.github.com/repos/vacanza/holidays/commits/v0.110"
TREAS = "https://home.treasury.gov/"
TREAS99 = TREAS + "system/files/131/Report-Penalty-Interest-Provisions-1999.pdf"
USCODE = (
    GIT
    + "civic-source/us-code/c569c4d53e18d3498df84bfa289ddcc607b3a59c/statutes/title-26/chapter-68/section-6654.md"
)
IRC = GIT + "lexifina/united-states-law/9d4dc74593318e43d66da402ca38a12b771c9ea2/title-26/7503.md"
IND = (
    GIT
    + "satkr22/LexRag/70cf71e4fb977b35f3a6cb7bd5d95fd826021f86/backend/app/rag/data_ingestion/parsed/"
)
IN61 = IND + "income-tax-1961_sections/section_211.json"
IN25 = IND + "income-tax-2025_sections/section_408.json"
JP = "https://www.mof.go.jp/english/policy/jgbs/publication/newsletter/jgb2023_09e.pdf"
AU = (
    GIT
    + "openaccountants/openaccountants/40616ff9ecbb4272aa170ba4b95e7799d3b4f0eb/skills/australia/au-super-guarantee.md"
)
RBA = "https://www.rba.gov.au/publications/bulletin/2023/mar/foreign-currency-exposure-and-hedging-in-australia.html"
NSE = GIT + "twallengren/calendar-project/7be1154ea64787c3dacb69fd98787c3a81ffd14e/"
NSE_CAL = NSE + "python/bdc_calendars/data/IN-NSE/holidays.csv"
NSE_DATES = NSE + "docs/delivery/nse-circulars-manifest.csv"
TRADE = (
    GIT
    + "knowmoreindia/trade-data/4db490fd2d483155cb68b68337f72117f6e5ae82/data/monthly/commodities.csv"
)
SA = (
    GIT
    + "kayShahbaaz/hajj-covid-impact-analysis/e33425b2175bbb47291951fb11d780f443f08ea6/data/policy.csv"
)
TW = "https://www.twse.com.tw/holidaySchedule/holidaySchedule?date=2027&response=json"
CAL = "https://github.com/mayank201181/Claudemacrotrades/blob/0cd076ac30e5d6a52e1444194a058d9388c6bb1b/seasonality/alignment.py"
WMR = "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2487991"
SPX = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1d&period1=946684800&period2=1798156800"
BISMX = "https://www.bis.org/publications/qr-202612/remittances-macroeconomic-stabilisers"
NPS22 = (
    GIT
    + "MLBootcamp-2024-Sinchon-Kaggle/Bank-of-Korea_ChatBot/7c108ab795cca9752334c7d7d4d4c042639a2f10/text_data/rectified_text_2022.txt"
)
KNEWS = GIT + "nasillmatic/nasillmatic.github.io/4bebad3385f355ba6c98524b8135a9147b17c1ab/posts/news/"
NPS24 = (
    GIT
    + "woozins/volatility_prediction/3f64a6d87df4140fdb6b2ff1750b174663e24c78/notebooks/backup_data/2024-06-21.txt"
)
NPS25 = (
    GIT
    + "hectorcho/ktitan-public/0bce7013b53ede17a54291c7f2a93bbb704c1a18/news_articles/2025-12-16/summary/summary_report.md"
)
NPS26 = GIT + "cyhodr02/hospital-ai-lab/522bbf0fffb0fbc3795f6fa475bfe2b4fd56d9ff/src/data/press.json"
NPSUS = TREAS + "system/files/206/July-2026-FX-Report.pdf"
KOREA = TREAS + "system/files/136/June-2025-FX-Report.pdf"


def row(
    kind,
    ccy,
    sign,
    day,
    label,
    source,
    note,
    *,
    family="tax",
    known="",
    how="rule",
    asset="fx",
    market=None,
    event_id=None,
    **kwargs,
):
    dt = pd.Timestamp(day).date().isoformat()
    symbol = market or ccy
    return (
        dict(
            event_id=event_id or f"{kind}_{symbol}_{dt}",
            family=family,
            kind=kind,
            ccy=ccy,
            sign=sign,
            date=dt,
            known_date=known,
            knowledge=how,
            label=label,
            source=source,
            note=note,
            scale_basis="none",
            asset_class=asset,
            market=symbol,
        )
        | kwargs
    )


def last_business(year, month, closed=()):
    dt = date(year, month, monthrange(year, month)[1])
    while dt.weekday() >= 5 or dt in closed:
        dt -= timedelta(days=1)
    return dt


def tax_day(year, month):
    """General US calendar-year date, not special relief for specific taxpayers."""
    dc = holidays.UnitedStates(subdiv="DC", years=year)
    day = date(year, month, 15)
    while day.weekday() >= 5 or (day in dc and (month != 4 or year >= 2007)):
        day += timedelta(days=1)
    return day


def tax_records():
    for url in (TREAS99, USCODE, IRC, IN61, IN25, JP, AU, RBA):
        get(url)
    for year in range(2000, 2028):
        for month in (1, 4, 6, 9, 12):
            day = tax_day(year, month)
            forced = year == 2020 and month in (4, 6)
            if forced:
                day = date(2020, 7, 15)
            if day > UNTIL:
                continue
            publication = TREAS + "news/press-releases/" + ("sm948" if month == 4 else "sm970")
            if forced:
                get(publication)
            for corp in (False, True):
                if month == (1 if corp else 12):
                    continue
                label = "Calendar-year corporate estimate" if corp else "Individual estimated payment"
                yield row(
                    "us_tax",
                    "USD",
                    1,
                    day,
                    label,
                    TREAS99 + "|" + IRC,
                    f"US Treasury pp 76–77. Instalment for month {month}. General deadline only. "
                    "USD funding demand is a hypothesis.",
                    event_id=f"us_est_{year}_{month}_{'corp' if corp else 'individual'}",
                    known=("2020-03-18" if month == 4 else "2020-04-09") if forced else "",
                    how="by" if forced else "rule",
                    known_source=publication if forced else TREAS99,
                )
        if year >= 2027:
            continue
        annual = tax_day(year, 4)
        if year in (2020, 2021):
            annual = date(2020, 7, 15) if year == 2020 else date(2021, 5, 17)
            link = TREAS + "news/press-releases/" + ("sm953" if year == 2020 else "jy0065")
            get(link)
            yield row(
                "us_filing",
                "USD",
                1,
                annual,
                "US individual tax day",
                link,
                "National COVID extension. Excludes state and disaster relief.",
                known="2020-03-21" if year == 2020 else "2021-03-17",
                how="exact",
            )
        else:
            yield row(
                "us_filing",
                "USD",
                1,
                annual,
                "US individual tax day",
                TREAS99 + "|" + IRC,
                "Original national calendar deadline. A last-minute filing system reprieve is outside this rule.",
                how="rule",
            )
        yield row(
            "japan_fye",
            "JPY",
            1,
            date(year, 3, 31),
            "Japanese fiscal year-end",
            JP,
            "Statutory fiscal boundary. Repatriation hypothesis only. No dated conversion mandate.",
        )
        for month in (3, 6, 9, 12):
            day = date(year, month, 15)
            yield row(
                "india_advance",
                "INR",
                1,
                day,
                "India corporate advance tax",
                IN61 if day < date(2026, 4, 1) else IN25,
                "General corporate instalment date. No individual relief or collection data. "
                "Calendar anchor even when a bank holiday intervenes.",
            )
            if day >= date(2003, 9, 1):
                qend = last_business(year, month)
                yield row(
                    "super_quarter",
                    "AUD",
                    -1,
                    qend,
                    "Australian super quarter-end",
                    AU + "|" + RBA,
                    "Quarterly overseas allocation proxy. No compulsory FX date. "
                    "Payday contributions from July 2026 remove the old quarterly deadline.",
                )
                if qend <= date(2026, 6, 30):
                    deadline = date(year + int(month == 12), month % 12 + 1, 28)
                    yield row(
                        "super_due",
                        "AUD",
                        -1,
                        deadline,
                        "Super guarantee receipt deadline",
                        AU,
                        "General statutory 28th before bank-holiday relief. "
                        "Contribution receipts can precede it. Last quarter June 2026.",
                    )
        for cc in ("BRL", "MXN"):
            yield row(
                "year_remit",
                cc,
                -1,
                last_business(year, 12),
                "Year-end corporate remittance hypothesis",
                CAL,
                "Calendar proxy only. No fixed corporate conversion date. "
                "Outward profits distinct from inward household remittances.",
            )
    notices = [
        (
            "2022-09-23",
            NPS22,
            "Agreed USD 10bn swap capacity. BOK retrospective. Exact release day unresolved.",
            "post",
        ),
        (
            "2023-04-14",
            KNEWS + "maekyung/20230414/index.html",
            "Press date for USD 35bn swap agreement.",
            "by",
        ),
        (
            "2023-12-16",
            KNEWS + "hankyung/20231216/index.html",
            "Press date for one-year extension of up to 10% strategic hedging.",
            "by",
        ),
        ("2024-06-21", NPS24, "Dated news archive reports swap expansion.", "by"),
        ("2025-12-15", NPSUS, "Rhee calls for strategic ambiguity. A public signal, no order.", "post"),
        (
            "2025-12-16",
            NPS25,
            "Dated news reports hedge-window and USD 65bn swap extension for 2026.",
            "by",
        ),
        (
            "2026-12-24",
            NPS26,
            "Ministry release 10:40 UTC. Strategic hedge authority extended through 2027. Swap renewal planned.",
            "exact",
        ),
    ]
    for dt, src, text, how in notices:
        get(src)
        yield row(
            "nps_notice",
            "KRW",
            1,
            dt,
            "Korea NPS hedge or FX-swap news",
            src,
            text + " Limits are not executed amounts.",
            how=how,
            known=dt if how != "post" else "",
        )
    yield row(
        "nps_window",
        "KRW",
        0,
        "2027-01-01",
        "NPS strategic hedge authority continues",
        NPS26,
        "Policy window starts. No fixed hedge order and no inferred swap draw.",
        known="2026-12-24",
        how="exact",
    )


def festival_records():
    assert holidays.__version__ == "0.110"
    stamp = json.loads(get(HOLPY))["commit"]["committer"]["date"][:10]
    get(TW)
    for name in ("taiwan", "south_korea", "saudi_arabia", "india", "united_states"):
        get(HOL + "countries/" + name + ".py")
    nse = pd.read_csv(BytesIO(get(NSE_CAL)))
    dates = pd.read_csv(BytesIO(get(NSE_DATES)))
    muhurat = nse[nse.description.eq("Muhurat Trading") & nse.status.eq("CONFIRMED")]
    confirmed = {int(d[:4]): d for d in muhurat.date}
    public = {}
    for r in dates.itertuples():
        if "Muhurat Trading session on account of Diwali" in r.subject and "CMTR" in r.circular_or_title:
            public.setdefault(int(r.date[:4]), r.date)
    closed = pd.read_csv(BytesIO(get(SA)))
    restricted = set(closed.loc[closed.international_allowed.eq("No"), "year"])
    for year in range(2000, 2028):
        for cc in ("CNH", "KRW", "TWD", "SGD"):
            kr = cc == "KRW"
            region = "south_korea" if kr else "taiwan"
            dates = holidays.country_holidays(
                "KR" if kr else "TW", years=year, language="en_US", observed=False
            )
            name = "Korean New Year" if kr else "Chinese New Year"
            day = min(d for d, label in dates.items() if label == name)
            assert day.month in (1, 2)
            src = HOL + "countries/" + region + ".py"
            if cc == "TWD" and year == 2027:
                src += "|" + TW
            yield row(
                "lunar",
                cc,
                1,
                day,
                name,
                src,
                "First lunar day. Local cash demand hypothesis. "
                "Local holidays can start earlier. No measured FX ticket.",
                family="holiday",
                known=stamp if year == 2027 else "",
                known_source=HOLPY if year == 2027 else "",
            )
        if year >= 2027:
            continue
        for d, label in holidays.SaudiArabia(years=year, language="en_US", observed=False).items():
            if "Day of Arafah" not in label:
                continue
            for cc in ("MYR", "IDR"):
                yield row(
                    "hajj",
                    cc,
                    0 if year in restricted else -1,
                    d,
                    "Hajj | Arafah",
                    HOL + "countries/saudi_arabia.py|" + SA,
                    "Foreign pilgrims excluded."
                    if year in restricted
                    else "Pilgrimage calendar proxy. Moon sighting can change the civil date. Travel payments often earlier.",
                    family="holiday",
                )
        if year in confirmed:
            yield row(
                "diwali",
                "INR",
                -1,
                confirmed[year],
                "Diwali | NSE Muhurat",
                NSE_CAL,
                "Date public by trading-hours notice. Gold imports are measured monthly and never used as an entry signal.",
                family="holiday",
                known=public[year],
                how="by",
                known_source=NSE_DATES,
            )
        elif year >= 2001:
            for d, label in holidays.India(years=year, language="en_US", observed=False).items():
                if label == "Diwali":
                    yield row(
                        "diwali",
                        "INR",
                        -1,
                        d,
                        "Diwali | holiday",
                        HOL + "countries/india.py",
                        "Festival calendar proxy for gold demand. No amount attributed to the day.",
                        family="holiday",
                    )
        for cc in ("PHP", "INR", "MXN"):
            yield row(
                "christmas",
                cc,
                1,
                date(year, 12, 25),
                "Christmas household remittance hypothesis",
                HOL + "countries/united_states.py" + ("|" + BISMX if cc == "MXN" else ""),
                "Fixed festival date. No compulsory payment. Day 0 is the next open FX day.",
                family="holiday",
            )


def hedge_records():
    # The NYSE schedule is the common US equity signal clock. The direction
    # is deliberately absent here and is evaluated at each entry in the test.
    import exchange_calendars as xc

    cal = xc.get_calendar("XNYS", start="1999-12-01", end="2027-03-01")
    dates = pd.Series(cal.sessions, index=cal.sessions)
    for t in dates.groupby(dates.index.to_period("M")).last():
        if not FROM <= t.date() <= UNTIL:
            continue
        for cc in G10:
            kind = "hedge_quarter" if t.month % 3 == 0 else "hedge_month"
            yield row(
                kind,
                cc,
                0,
                t,
                "Quarter-end equity hedge" if t.month % 3 == 0 else "Month-end equity hedge",
                CAL + "|" + SPX,
                "US equity return since prior month end, through the close available at entry. "
                "Final monthly direction frozen at T−1. Future sign pending.",
                family="hedge",
            )


def records():
    return list(tax_records()) + list(festival_records()) + list(hedge_records())


def save():
    data = pd.DataFrame(records()).reindex(columns=FIELDS).sort_values(["date", "event_id"])
    assert data.event_id.is_unique and (data.date <= UNTIL.isoformat()).all()
    data.to_csv(OUT / "sources/calendar.csv", index=False)
    print(data.groupby("kind").size())


if __name__ == "__main__":
    save()
    import providers as inputs

    inputs.receipts().to_csv(inputs.WORK / "anchors_receipts.csv", index=False)
