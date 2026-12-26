"""Advance calendar. Extract dates only. No result, vote, policy or budget contents."""

from __future__ import annotations

import re
from io import BytesIO
from urllib.parse import quote

import holidays
import pandas as pd

from capture import C24, CUT, RAW, blob, get
from indices import ASIA, CONFIG

POLICY = {
    "NKVI": ("boj", "JP"),
    "VKOSPI": ("local_cb", "KR"),
    "VIXTWN": ("local_cb", "TW"),
    "INDIAVIX": ("local_cb", "IN"),
    "AVIX": ("rba", "AU"),
    "VHSI": ("fed", "US"),
    "VIX": ("fed", "US"),
    "VXN": ("fed", "US"),
    "VSTOXX": ("ecb", "EU"),
    "QVIX50": ("lpr", "CN"),
    "iVX": ("lpr", "CN"),
}
ELECTION = ["NKVI", "VKOSPI", "VIXTWN", "INDIAVIX", "AVIX"]
LUNAR = ASIA
BUDGET = ["INDIAVIX", "AVIX"]
PM = "GLAM-Workbench/pm-transcripts-data/4e2409546a80bd1fafb67416d8245d6bc9bc5987/transcripts/transcript-"
NAG = "Karthikeya0008/nse-anomaly-rag/ba16bc784cce0372823152008694cf27115569f2/db/raw_text/wikipedia/"
RULES = {
    "us_law.md": "lexifina/united-states-law/9d4dc74593318e43d66da402ca38a12b771c9ea2/title-2/7.md",
    "jp_law.md": "Kohei-Wada/houritsu/9e80e27627d18352b62862ee81e7568726448d91/laws/act/325/325AC1000000100.md",
    "jp_dates.txt": "ochyai/open-japan-politech-platform/1ed82f38173b3417494190f3ce16d0991fa8675b/packages/ingestion/src/elections/seed-elections.ts",
    "au_dates.txt": "joshborgnolo/auspol-tracker/bba91e231f9f3d6747c239297ce03b4f4f21f96a/.build/map/senate_past.py",
    "au_notice.md": "bendyline/knowledge/fce250fac437d13b10c764b76e1ff9dc55ddfac8/catalogs/wikipedia/on-this-day-en/content/articles/462915.md",
    "tw_law.md": "victorhsieh/tw-law-corpus/c6b4edd338a4d11785a00e2209b4fc35a7acb1f2/總統/總統副總統選舉罷免法.md",
    "tw_dates.txt": "hansioux/starrrv/51e738b81c88389de818e9dec12e857b59257ba1/taiwan_data.py",
    "in_dates.txt": "maheck9/heston-lstm-volatility/a8f66d44cbbe30dce81eece15050c16f32f0cc9c/src/data/election_features.py",
    "in2014.txt": "usamaahmedsh/synthetic-data-langchain-rag/68687dbad64059c43cd4b7fb9950595a28d0974b/data/raw/imran_khan/pages/2014_Indian_general_election.txt",
    "in2019.json": NAG + "2019-05-19_2019_Indian_general_election.json",
    "in2024.md": "jhellingsdata/RADataHub/1cc25097c45751647d068718268ffba3b4fc5580/Chart Packs/elections_inflation/Election_md_dump/2024_Indian_general_election.md",
    "in_feb.json": NAG + "2020-02-01_Union_budget_of_India.json",
    "in_notice.txt": "sahitpj/Article-Analysis/52dada89c498838e8de5bff5e2b57de2de5bb51e/webscrapper/webscrapper/article_data/2017-01-08T04:36:57+05:30->118506.txt",
    "in_pm.txt": "shekhargulati/what-will-X-say/7e355110858596101efb3e4c374c20144f80ed4d/speeches/506_a585480c-efca-43bc-bc7d-5bf082f524da.txt",
    "kr_rule.txt": "vacanza/holidays/v0.110/holidays/countries/south_korea.py",
    "tw_rule.txt": "vacanza/holidays/v0.110/holidays/countries/taiwan.py",
}


def source_files():
    return {
        name: get("events/" + name, RAW + quote(path, safe="/")).decode("utf-8-sig")
        for name, path in RULES.items()
    }


def schedule(data, raw):
    s = pd.read_csv(
        BytesIO(blob(C24, "research/c24/schedule.csv")), parse_dates=["date", "known", "retired"]
    )
    blob(C24, "research/c24/schedule_sources.csv")
    calendars = []

    def add(key, state, date, known, source, quality="rule", retired=pd.NaT):
        day = pd.Timestamp(date)
        if day <= pd.Timestamp(CUT) and day >= pd.Timestamp(CONFIG[key][1]):
            calendars.append(
                dict(
                    index=key,
                    state=state,
                    event_date=day,
                    known=pd.Timestamp(known),
                    retired=retired,
                    source=source,
                    status=quality,
                )
            )

    for key, (event, country) in POLICY.items():
        for row in s[s.country.eq(country) & s.event.eq(event)].itertuples():
            add(key, "policy", row.date, row.known, f"C24 {event} {row.source}", row.quality, row.retired)
    if holidays.__version__ != "0.110":
        raise ValueError("Please use holidays 0.110")
    for year in range(2000, 2027):
        tw = holidays.country_holidays("TW", years=year, language="en_US")
        lunar = min(day for day, title in tw.items() if title == "Chinese New Year")
        for key in LUNAR:
            add(key, "lunar", lunar, f"{year - 1}-11-01", "TW lunisolar calendar, holidays 0.110")
        if year % 2 == 0:
            first = pd.Timestamp(year=year, month=11, day=1)
            election = first + pd.Timedelta(days=(-first.weekday()) % 7 + 1)
            for key in CONFIG:
                add(key, "us_vote", election, f"{year}-01-01", "us_law.md 2 USC 7")
        if year >= 2010:
            kr = holidays.country_holidays("KR", years=year, language="en_US")
            for day, title in kr.items():
                if title == "National Assembly Election Day" or (
                    title == "Presidential Election Day" and year not in (2017, 2025)
                ):
                    add("VKOSPI", "election", day, f"{year}-01-01", "kr_rule.txt art 34 " + title)
    # Known dates below are conservative notice bounds, not purported announcement timestamps.
    if "少なくとも十二日前に公示" not in data["jp_law.md"]:
        raise ValueError("Japan notice rule")
    general = re.findall(r'chamber: "HOUSE_OF_REPRESENTATIVES",\s*date: "([0-9-]+)"', data["jp_dates.txt"])
    for day in sorted(set(general)):
        add(
            "NKVI",
            "election",
            day,
            pd.Timestamp(day) - pd.Timedelta(days=12),
            "jp_dates.txt + jp_law.md art 31",
        )
    if "at least 33 days" not in data["au_notice.md"]:
        raise ValueError("Australia notice rule")
    au = re.search(r"(?m)^ELECTIONS = \{(.+)\}", data["au_dates.txt"])[1]
    for day in re.findall(r'"(\d{4}-\d\d-\d\d)"', au):
        add(
            "AVIX",
            "election",
            day,
            pd.Timestamp(day) - pd.Timedelta(days=33),
            "au_dates.txt + au_notice.md",
        )
    if "競選活動期間為二十八日" not in data["tw_law.md"]:
        raise ValueError("Taiwan notice rule")
    for date in ("2020-01-11", "2024-01-13"):
        if date not in data["tw_dates.txt"]:
            raise ValueError("Taiwan national vote")
        add(
            "VIXTWN",
            "election",
            date,
            pd.Timestamp(date) - pd.Timedelta(days=28),
            "tw_dates.txt + tw_law.md arts 34 and 36",
        )
    for date, known, doc, token in (
        ("2014-05-16", "2014-03-05", "in2014.txt", "5 March"),
        ("2019-05-23", "2019-03-10", "in2019.json", "10 March 2019"),
        ("2024-06-04", "2024-03-16", "in2024.md", "16 March 2024"),
    ):
        if date not in data["in_dates.txt"] or token not in data[doc]:
            raise ValueError("India schedule")
        add("INDIAVIX", "election", date, known, "Lok Sabha count, in_dates.txt + " + doc, "announced")
    if "presented on February 1" not in data["in_feb.json"] or "on February 1" not in data["in_notice.txt"]:
        raise ValueError("Check the Indian budget convention")
    # A fixed fiscal-calendar rule. Check its coverage separately; no ex-post rescheduling.
    for y in range(2017, 2027):
        add(
            "INDIAVIX",
            "budget",
            f"{y}-02-01",
            f"{y}-01-08",
            "Standing 1 Feb since 2017, in_notice.txt + in_feb.json + in_pm.txt",
        )
    for day, known, doc in AU_BUDGET:
        if pd.Timestamp(known).strftime("%d/%m/%Y") not in data[doc]:
            raise ValueError("Australian notice")
        add("AVIX", "budget", day, known, doc, "announced")
    return pd.DataFrame(calendars).sort_values(["index", "state", "event_date", "known"])


def attach(calendar, closes):
    """One entry per event when it first appears in the next seven calendar days."""
    dates = []
    seen = set()
    for row in calendar.itertuples():
        px = closes[row.index].dropna().index
        lo = max(row.event_date - pd.Timedelta(days=7), row.known + pd.Timedelta(days=1))
        end = min(row.event_date, row.retired) if pd.notna(row.retired) else row.event_date
        i = px.searchsorted(lo)
        key = (row.index, row.state, row.event_date)
        signal = pd.NaT
        if i < len(px) and px[i] < end and key not in seen:
            signal = px[i]
            seen.add(key)
        dates.append(signal)
    return calendar.assign(signal=dates)


def build_calendar(closes, raw):
    from markets import emit

    calendar = attach(schedule(source_files(), raw), closes)
    scope = {(k, "policy") for k in POLICY} | {(k, "us_vote") for k in CONFIG}
    for state, keys in [("lunar", LUNAR), ("budget", BUDGET), ("election", ELECTION)]:
        scope.update((k, state) for k in keys)
    emit("calendar", calendar)
    budgets = pd.read_csv(BytesIO(raw["in_budgets.csv"]), parse_dates=["presented_on"])
    budgets = budgets.loc[budgets.presented_on >= CONFIG["INDIAVIX"][1], ["presented_on", "budget_type"]]
    emit(
        "india_budget_check",
        budgets.assign(
            in_rule=budgets.presented_on.isin(
                calendar.loc[calendar["index"].eq("INDIAVIX") & calendar.state.eq("budget"), "event_date"]
            )
        ),
    )
    return calendar, scope


AU_BUDGET = [
    ("2023-05-09", "2023-04-02", "pm44871.xml"),
    ("2024-05-14", "2024-05-02", "pm45902.xml"),
    ("2025-03-25", "2025-03-12", "pm46655.xml"),
    ("2026-05-12", "2026-02-25", "pm47254.xml"),
]
RULES.update({file: PM + file[2:] for _, _, file in AU_BUDGET})


if __name__ == "__main__":
    for f, p in RULES.items():
        a = get("events/" + f, RAW + quote(p, safe="/"))
        print(f, len(a), flush=True)
