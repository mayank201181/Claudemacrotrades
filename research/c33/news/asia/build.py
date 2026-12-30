"""Construct the C33 7, 8, 11 and 12 news manifests and supplemental PBoC response chronology.

Run python build.py in an offline directory with raw files named as in receipts.csv.
Requires Python 3.11+, pandas, pyarrow, lxml and pdftotext. The export takes no price inputs.
"""

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal as D
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from lxml import html

from debt import sourcefiles, us

NY = ZoneInfo("America/New_York")


def records(path, *, fields=True, encoding="utf-8-sig", delimiter=","):
    with Path(path).open(encoding=encoding, newline="") as stream:
        parser = csv.DictReader if fields else csv.reader
        yield from parser(stream, delimiter=delimiter)


def document(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


URL = {}
DIGEST = {}
if Path("downloads.tsv").exists():
    for file, url, digest in records("downloads.tsv", fields=False, delimiter="\t"):
        URL[file] = url
        DIGEST[file] = digest
else:
    for receipt in records("receipts.csv"):
        URL[receipt["file"]] = receipt["url"]
        DIGEST[receipt["file"]] = receipt["sha256"]
used = set()
rows = []
fields = [
    "date",
    "time_utc",
    "precision",
    "kind",
    "entity",
    "polarity",
    "description",
    "scheduled",
    "expectedness",
    "actual",
    "consensus",
    "unit",
    "surprise",
    "source",
    "source_date",
    "evidence",
]
unknown = "Unknown, no dated poll."


def num(x):
    return format(D(str(x)).normalize(), "f")


def add(
    kind,
    entity,
    day,
    time,
    precision,
    fact,
    file,
    loc,
    sd="",
    scheduled=False,
    expected=unknown,
    a=None,
    c=None,
    unit="",
    polarity=1,
):
    if not "2005-01-01" <= day <= "2026-12-24":
        return
    datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")
    if sd:
        date.fromisoformat(sd)
    assert precision in ("minute", "hour", "date", "retrospective")
    assert time.endswith(":59") or precision == "minute" or time == "18:29"
    if a is None:
        assert c is None and not unit
        a = c = delta = ""
    else:
        assert c is not None and unit
        a, c = num(a), num(c)
        delta = num(D(a) - D(c))
    used.add(file)
    row = [
        day,
        time,
        precision,
        kind,
        entity,
        polarity,
        fact.rstrip(".") + ".",
        "yes" if scheduled else "no",
        expected,
        a,
        c,
        unit,
        delta,
        URL[file],
        sd,
        loc,
    ]
    assert len(row) == len(fields)
    rows.append(dict(zip(fields, row)))


def utc_fields(stamp):
    return stamp.astimezone(UTC).strftime("%Y-%m-%d %H:%M").split()


def ny_end(day):
    return utc_fields(datetime.fromisoformat(day + "T23:59").replace(tzinfo=NY))


def cash_deltas():
    # Current-quarter borrowing versus the preceding Treasury estimate. Neither is a poll.
    # Approximate change removing cash = headline change - change in target end cash
    # + change in starting cash, relative to prior projected starting and ending balances.
    used.update(["ustschedule.html", "ustyrs.html", *sourcefiles()])
    for new, old, a, p, d, ca, cb, pb, day, stamp in us():
        assert abs((a - p) - d) <= 1 and ca is not None
        if stamp and stamp.astimezone(NY).strftime("%H:%M:%S") == "15:00:00":
            time = utc_fields(stamp)[1]
            precision, clock = "minute", "15:00 ET release stamp"
        else:
            # Avoid the old system's default 12:00Z and an off-schedule 2018 metadata clock.
            time, precision, clock = "23:59", "date", "release date only"
        text = f"US Treasury raised its current-quarter marketable borrowing estimate by USD {d:,}bn"
        if a < 0:
            text += f", shrinking the projected paydown to USD {-a}bn"
        else:
            text += f" to USD {a:,}bn"
        evidence = (
            f"{new[3:9]} opening paragraph, {clock}. Prior USD {p}bn per {old[3:9]}. "
            f"Approximate revision ex cash {ca:+}bn using start {pb[0]} to {cb[2]} and end {pb[1]} to {cb[0]}bn."
        )
        add(
            7,
            "US",
            day,
            time,
            precision,
            text,
            new,
            evidence,
            day,
            True,
            "No dated poll. Change compares two official projections, including cash needs.",
        )
    used.add("bdro5.html")
    add(
        7,
        "UK",
        "2022-09-23",
        "22:59",
        "date",
        "The UK Growth Plan announced a package of tax cuts in the mini-budget",
        "bdro1.html",
        "Ramsden, fiscal news section, Growth Plan dated 23 September. London day end.",
        "2022-10-07",
        True,
        "Package size versus expectations unknown, no dated poll.",
    )


def rating_actions():
    # Purposive dated chronology, excluding repetitions, ambiguous watch direction,
    # administrative harmonisation and suspect lagged agency-observation dates.
    file = "rat0.json"
    used.update(["rat0.md", "rat6.csv"])
    series = document(file)["events"]
    country = {"US": "the US", "FR": "France", "GB": "the UK", "JP": "Japan"}
    for i in (
        8,
        9,
        66,
        67,
        69,
        70,
        71,
        72,
        73,
        78,
        80,
        81,
        83,
        93,
        149,
        160,
        162,
        163,
        172,
        185,
        192,
        241,
        243,
        329,
        332,
        336,
        337,
        338,
        342,
        343,
        344,
        346,
        347,
        348,
        349,
        367,
        401,
        415,
    ):
        r = series[i]
        cc = r["country_iso2"]
        entity = "UK" if cc == "GB" else cc
        name = country[cc]
        agency = r["agency"]
        id_ = r["id"]
        if i == 66:
            assert series[328]["date"] == r["date"]
            text = "Moody's moved the sovereign outlooks on the UK and France to negative"
            id_ += " and " + series[328]["id"]
        elif i == 81:
            assert series[139]["date"] == r["date"]
            text = "S&P and Fitch cut the UK sovereign rating to AA"
            id_ += " and " + series[139]["id"]
        elif r["notches"] < 0:
            text = f"{agency} cut the sovereign rating of {name} from {r['old_rating']} to {r['new_rating']}"
        else:
            assert r["new_outlook"] == "Negative" and r["old_outlook"] != "Negative"
            text = f"{agency} moved the sovereign outlook on {name} to negative"
        day, clock = r["date"], "23:59"
        convention = "Archive date without clock or zone."
        if entity == "US":
            day, clock = ny_end(r["date"])
            convention = "Archive date bounded at New York day end."
        add(
            7,
            entity,
            day,
            clock,
            "date",
            text,
            file,
            f"Foreign sovereign rating history, {id_}. {convention}",
            expected="Action unpolled. A review window may have been scheduled.",
        )
    file = "rat13.csv"
    more = {
        134: ("US", "S&P moved the US AAA sovereign outlook to negative"),
        230: ("FR", "S&P moved the French AA- sovereign outlook to negative"),
        250: ("FR", "S&P placed the French AAA sovereign rating on negative watch"),
        461: ("UK", "S&P moved the UK AAA sovereign outlook to negative"),
        669: ("JP", "Moody's placed the Japanese Aa2 sovereign rating under review for downgrade"),
        672: ("JP", "S&P cut the Japanese sovereign rating to AA-"),
        673: ("JP", "S&P moved the Japanese AA sovereign outlook to negative"),
        4259: ("US", "Fitch cut the US sovereign rating to AA+"),
    }
    used.update(("mood11.html", "sp11.html", "fitch1.html", "spa1.html"))
    for d, text in [
        ("2011-07-13", "Moody's placed the US Aaa sovereign rating under review for downgrade"),
        ("2011-07-14", "S&P placed the US AAA sovereign rating on negative watch"),
        ("2011-08-05", "S&P lowered the US sovereign rating from AAA to AA+"),
        ("2013-10-15", "Fitch placed the US AAA sovereign rating on negative watch"),
    ]:
        day, clock = ny_end(d)
        add(
            7,
            "US",
            day,
            clock,
            "date",
            text,
            "spa2.pdf",
            f"Fed FEDS 2017-052, Table 1 p30. US announcement {d}, New York day end.",
        )

    for i, r in enumerate(records(file), 2):
        if i not in more:
            continue
        cc, text = more[i]
        day = datetime.strptime(r["Date"], "%m/%d/%Y").strftime("%Y-%m-%d")
        loc = f"Sovereign history row {i}, {r['Country']}, {r['Agency']}. Archive date without clock or zone."
        clock, precision = "23:59", "date"
        if i == 4259:
            clock, precision = "21:59", "hour"
            loc = "Sovereign history row 4259. Already public by Yellen response at 17:28 ET, Treasury JY1665. Hour is an upper bound."
        elif cc == "US":
            day, clock = ny_end(day)
            loc = f"Sovereign history row {i}, US announcement {r['Date']}, New York day end."
        add(
            7,
            cc,
            day,
            clock,
            precision,
            text,
            file,
            loc,
            expected="Action unpolled. A review window may have been scheduled.",
        )


def chip_news():
    firms = {
        "AMD": "AMD",
        "AVGO": "Broadcom",
        "NVDA": "Nvidia",
        "INTC": "Intel",
        "TXN": "Texas Instruments",
        "MU": "Micron",
        "QCOM": "Qualcomm",
    }
    file = "eps30.parquet"
    data = pd.read_parquet(file, columns=["ticker", "earnings_date", "eps_estimate", "eps_actual"])
    used.update(("eps30_data.py.txt", "nvnews.csv", "nvsec.json", "nvevents.csv"))
    news = {i: r for i, r in enumerate(records("nvnews.csv"), 2) if i in (6161, 6733, 7746, 8048)}
    for r in data.itertuples(index=False):
        if r.ticker not in firms or not r.eps_actual < r.eps_estimate:
            continue
        dt = r.earnings_date.to_pydatetime()
        orig = dt.strftime("%Y-%m-%d")
        if not "2005-01-01" <= orig <= "2026-12-24":
            continue
        evidence = f"Yahoo earnings history, {r.ticker} {orig}. "
        if r.ticker == "NVDA" and orig == "2022-11-16":
            day, time = utc_fields(parsedate_to_datetime(news[6161]["date"]))
            precision = "minute"
            evidence += "Issuer GlobeNewswire 16:20 ET, NVDA archive row 6161. SEC 8-K 0001045810-22-000163."
        elif dt.hour in (16, 17):
            day, time = utc_fields(dt.replace(minute=59, tzinfo=NY))
            precision = "hour"
            evidence += f"{dt.hour}:00 naive archive hour assumed ET, bounded at hour end."
        else:
            day, time, precision = orig, "23:59", "date"
            evidence += "Ambiguous archive hour discarded. Date only."
        issuer = "Avago Technologies" if (r.ticker, orig) == ("AVGO", "2010-09-01") else firms[r.ticker]
        text = f"{issuer} reported quarterly earnings per share below the archived analyst estimate"
        add(
            8,
            r.ticker,
            day,
            time,
            precision,
            text,
            file,
            evidence,
            scheduled=True,
            expected="Yahoo historical EPS estimate on archive share basis. Pre-release vintage unverified.",
            a=round(float(r.eps_actual), 6),
            c=round(float(r.eps_estimate), 6),
            unit="USD/share",
        )
    # Additional identifiable issuer and newswire reports. Use the public clock, not internal notification.
    for i, text, anticipation in [
        (8048, "The US FTC sued to block Nvidia’s proposed purchase of Arm", unknown),
        (
            7746,
            "The Financial Times reported that Nvidia’s proposed purchase of Arm had collapsed",
            "Regulatory opposition was public, no dated completion poll.",
        ),
        (
            6733,
            "Nvidia preannounced quarterly revenue below its prior guidance on weaker gaming demand",
            "Preliminary USD 6.7bn versus USD 8.1bn prior company guidance. No dated poll.",
        ),
    ]:
        raw = parsedate_to_datetime(news[i]["date"])
        day, time = utc_fields(raw)
        loc = f"NVDA news archive row {i}, {news[i]['source_name']} {raw:%H:%M %z}."
        if i == 6733:
            loc += " Guidance comparison at rows 6730 and 6732. SEC 8-K 0001045810-22-000133."
        else:
            loc += " Earliest evidenced Reuters report here, original may be earlier."
        add(
            8,
            "NVDA",
            day,
            time,
            "minute",
            text,
            "nvnews.csv",
            loc,
            raw.date().isoformat(),
            expected=anticipation,
        )
    filings = document("nvsec.json")["filings"]["recent"]
    n = filings["accessionNumber"].index("0001045810-25-000082")
    assert filings["form"][n] == "8-K"
    details = list(records("nvevents.csv"))[10]
    assert details["date"] == "2025-04-09" and "H20" in details["event"]
    assert filings["accessionNumber"][n].replace("-", "") in details["source_url"]
    stamp = datetime.fromisoformat(filings["acceptanceDateTime"][n])
    day, time = utc_fields(stamp)
    add(
        8,
        "NVDA",
        day,
        time,
        "minute",
        "Nvidia disclosed a US export licence requirement on H20 chips for China",
        "nvsec.json",
        "SEC 8-K 0001045810-25-000082 accepted 21:22:59 UTC. H20 details in us-china-ai-gap events row 12. Private notices on 9 and 14 April.",
        day,
    )
    for suffix, sha, description in [
        (
            "3",
            "4c2fdb8f55e049553b9f4f1a3241f86d739c8cf8",
            "DeepSeek released V3, claiming cost-efficient training and performance comparable with leading closed models",
        ),
        (
            "",
            "23807ced51627276434655dd9f27725354818974",
            "DeepSeek released R1, claiming performance comparable with OpenAI o1 on reasoning tasks",
        ),
    ]:
        file = f"deep{suffix}.json"
        used.add(file)
        r = next(row for row in document(file) if row["sha"] == sha)
        day, time = utc_fields(datetime.fromisoformat(r["commit"]["committer"]["date"]))
        add(
            8,
            "DeepSeek",
            day,
            time[:2] + ":59",
            "hour",
            description,
            f"deepread{suffix}.md",
            f"Issuer README introduction, release commit {sha[:12]} at {time} UTC. Commit hour proxy, publication lag unknown.",
            day,
        )


def china_calendar():
    ff = "ff.csv"
    used.add("inv.csv")
    cross_check = [
        r
        for r in records("inv.csv")
        if r["Currency"] == "CNY"
        and r["DateTime"].startswith("2025/02/14")
        and r["Event"].startswith("New Loans")
    ]
    assert len(cross_check) == 1 and cross_check[0]["Forecast"] == "770.0B"
    quotes = defaultdict(dict)
    for n, row in enumerate(records(ff, fields=False), 1):
        if row[1] != "CNY" or row[3] not in ("New Loans", "1-y Loan Prime Rate", "5-y Loan Prime Rate"):
            continue
        if not row[4] or not row[5]:
            continue
        stamp = datetime.fromisoformat(row[0])
        day, time = utc_fields(stamp)
        a, c = [D(x.rstrip("B%")) for x in row[4:6]]
        if c <= 0:
            continue
        if row[3] != "New Loans":
            quotes[(day, time)][row[3][:1]] = (n, a, c)
            continue
        if abs(a - c) * 4 < c:
            continue
        assert all(x.endswith("B") for x in row[4:6])
        polarity = 1 if a > c else -1
        rel = "above" if polarity == 1 else "below"
        loc = f"Forex Factory row {n}, CNY New Loans. Variable release window, calendar timestamp."
        if day == "2025-02-14":
            loc += " Unusual 770bn forecast also in Investing calendar row 131774, January loans."
        add(
            11,
            "China",
            day,
            time,
            "minute",
            f"China reported new yuan loans of CNY {a:,}bn, {rel} the archived forecast",
            ff,
            loc,
            scheduled=True,
            expected="Forex Factory monthly forecast. Pre-release vintage unverified.",
            a=a,
            c=c,
            unit="CNY bn",
            polarity=polarity,
        )
    for (day, time), q in sorted(quotes.items()):
        surprises = [k for k in sorted(q) if q[k][1] < q[k][2]]
        if not surprises:
            continue
        key = surprises[0]
        n, a, c = q[key]
        other = "5" if key == "1" else "1"
        if len(surprises) > 1:
            text = "China set both one-year and five-year loan prime rates below the archived forecasts"
        else:
            text = f"China set the {key}-year loan prime rate below the archived forecast"
        loc = f"Forex Factory row {n}, {key}-year LPR, calendar timestamp."
        if other in q:
            m, a2, c2 = q[other]
            loc += f" Concurrent {other}-year at {a2}% versus {c2}% forecast, row {m}."
        add(
            11,
            "China",
            day,
            time,
            "minute",
            text,
            ff,
            loc,
            scheduled=True,
            expected=f"Forex Factory {key}-year forecast. Pre-release vintage unverified.",
            a=a,
            c=c,
            unit="percentage points",
        )


def china_property():
    file = "estate.csv"
    # Officially announced, concrete property credit or tax rules in the dated archive.
    # Omit broad language, unverified private guidance and later implementations.
    translations = {
        2: "China required a minimum 40% down payment on second homes",
        3: "China raised the minimum second-home down payment to 50% and tightened mortgage rates",
        4: "China raised first-home deposits to at least 30% and suspended mortgages on third homes",
        5: "China raised the minimum second-home down payment to 60%",
        7: "China directed second- and third-tier cities with rapid housing inflation to impose purchase curbs",
        10: "China mandated enforcement of a 20% income tax on gains from qualifying home resales",
        12: "China allowed buyers who had repaid their first mortgage to use first-home terms on a replacement purchase",
        13: "China lowered the second-home commercial mortgage deposit floor to 40%",
        14: "China lowered the housing fund down payment to 20% on second homes where the first mortgage was repaid",
        15: "China cut the first-home commercial mortgage deposit floor to 25% in cities without purchase curbs",
        17: "China eased first- and second-home down payment requirements outside cities with purchase restrictions",
        18: "China cut housing transaction taxes outside Beijing, Shanghai, Guangzhou and Shenzhen",
        21: "Beijing tightened mortgage qualification and raised second-home down payments",
        25: "China set floors for new first- and second-home mortgages relative to the loan prime rate",
        27: "China set tiered limits on banks’ property lending and residential mortgage exposures",
        30: "China lowered the national first-home mortgage floor to 20 basis points below the loan prime rate",
        32: "China allowed qualifying cities to lower or remove the first-home mortgage rate floor",
        34: "China introduced a recurring review mechanism to suspend local first-home rate floors after sustained house price declines",
        35: "China extended support for maturity extensions on property developer financing",
        37: "China set national down payment floors at 20% for first and 30% for second homes",
        39: "China cut first- and second-home deposit floors to 15% and 25% and removed the national mortgage rate floor",
        43: "China lengthened the maximum residential mortgage term from 30 to 40 years",
        44: "China announced a fiscal interest subsidy on qualifying first-home mortgages",
    }
    used.update(("estate2026.md", "rb9.html"))
    for i, r in enumerate(records(file), 2):
        if i not in translations:
            continue
        day = r["public_date"]
        loc = f"Property policy chronology, {r['event_id']} public_date, row {i}. Beijing day end."
        source = file
        sd = ""
        if i == 43:
            source, sd = "policy_26_0.md", day
            loc = "NFRA and PBoC regulation 5 of 2026, Article 13, corroborating RE2026_01. Beijing day end."
        add(
            11,
            "China",
            day,
            "15:59",
            "date",
            translations[i],
            source,
            loc,
            sd,
            expected="Administrative property measure. Surprise unknown, no dated poll.",
            polarity=-int(r["direction"]),
        )
    add(
        11,
        "China",
        "2024-09-24",
        "15:59",
        "date",
        "China unveiled a stimulus package with borrower relief and targeted property finance support",
        "ch1.html",
        "Governor Pan, 18 October speech, section I identifies 24 September announcement. Beijing day end.",
        "2024-10-29",
        expected="Property support package. Surprise unknown, no dated poll.",
    )


def china_policy():
    file = "pboc.json"
    used.update((file, "pboc.md"))
    staged = defaultdict(list)
    for x in document(file)["events"]:
        if x["type"] != "rrr":
            continue
        day = x["announceDate"]
        if day == "2024-09-27":
            # Governor Pan's subsequent chronology explicitly dates announcement to Sept 24.
            day = "2024-09-24"
        if "2005-01-01" <= day <= "2026-12-24":
            staged[day].append(x)
    policy = []
    for day, steps in sorted(staged.items()):
        n = sum(int(D(str(s["delta"])) * 100) for s in steps)
        ids = ", ".join(s["id"] for s in steps)
        assert len({s["scope"] for s in steps}) == 1 and n != 0
        loc = f"{steps[0]['scope'].capitalize()} CNY reserve ratio. {ids}. Announcement date, Beijing day end."
        if len(steps) > 1:
            loc += " Announced instalments summed."
        if day == "2024-09-24":
            loc += " First announcement per Governor Pan, BIS speech 29 October 2024. Effective 27 September."
        if day == "2008-11-26":
            loc += " Large-bank tier used."
        policy.append(
            {
                "date": day,
                "time_utc": "15:59",
                "entity": "PBoC",
                "change_bp": n,
                "source": URL[file],
                "evidence": loc,
            }
        )
    return policy


def japan():
    file = "mof.csv"
    quarters = {}
    for q in ("2024Q2", "2024Q3", "2026Q2", "2026Q3"):
        f = f"j{q}.html"
        used.add(f)
        printed = html.parse(f).xpath('//p[@class="writeDate"]/text()')[0]
        quarters[q] = datetime.strptime(printed, "%B %d, %Y").strftime("%Y-%m-%d")
    year, month = None, None
    for n, r in enumerate(records(file, fields=False, encoding="cp932"), 1):
        if len(r) <= 8:
            continue
        if re.fullmatch("[0-9]{4}", r[3]):
            year = int(r[3])
        if r[4] and re.fullmatch("[A-Za-z]{3}", r[4]):
            month = datetime.strptime(r[4], "%b").month
        if not year or year < 2005 or not r[5].isdigit() or "Japanese yen" not in r[8]:
            continue
        day = date(year, month, int(r[5])).isoformat()
        q = f"{year}Q{1 + (month - 1) // 3}"
        sd = quarters.get(q, "")
        sign = 1 if "Japanese yen (bought)" in r[8] else -1
        if sign < 0:
            assert "Japanese yen (sold)" in r[8]
        if day == "2011-03-18":
            used.add("jpy11.pdf")
            add(
                12,
                "JPY",
                day,
                "03:59",
                "date",
                "The G7 announced coordinated intervention with Japan to sell yen",
                "g711.html",
                "US Treasury TG1110 dated 17 March, bounded at New York day end. MOF operations row 464 and April FOMC transcript confirm sales.",
                "2011-03-17",
                polarity=-1,
            )
            continue
        text = (
            "Japan bought yen and sold dollars in the FX market"
            if sign == 1
            else "Japan sold yen and bought dollars in the FX market"
        )
        loc = f"MOF daily FX operations, row {n}. Tokyo operation day end."
        source = file
        if sd:
            source = f"j{q}.html"
            table = " ".join(html.parse(source).getroot().text_content().split())
            public_day = date.fromisoformat(day).strftime("%B %-d, %Y")
            assert public_day in table and "Japanese yen (bought)" in table and sign == 1
            loc += f" Confirmed in {q} release."
        else:
            loc += " Later official history, first confirmation date unavailable."
        add(
            12,
            "JPY",
            day,
            "14:59",
            "retrospective",
            text,
            source,
            loc,
            sd,
            expected="No dated poll. Operation identified retrospectively, public timing uncertain.",
            polarity=sign,
        )


def india_fx():
    # The pinned RBI archive transcribes the circulars and press releases.
    # Later implementation dates do not generate extra cases.
    used.update(
        (
            "in6.pdf",
            "in3.html",
            "in1.pdf",
            "in202.pdf",
            "rbi8306.md",
            "rbi11843.md",
            "rbip55471.md",
            "rbi8952.md",
            "rbip55473.md",
            "rbip63784.md",
            "rbi13738.md",
        )
    )
    actions = [
        (
            "2013-01-14",
            "rbip27957.md",
            1,
            "The RBI announced a dollar swap facility to support banks’ foreign currency export credit",
            "Release 27957. Additional USD supply.",
        ),
        (
            "2013-07-08",
            "rbi8225.md",
            1,
            "India prohibited bank proprietary trading in currency futures and exchange-traded FX options",
            "Notification 8225. Limits on directional USD demand.",
        ),
        (
            "2013-08-14",
            "rbip29309.md",
            1,
            "India reduced resident remittance and automatic overseas direct investment limits",
            "Release 29309 and notification 8306. Lower outflow ceilings.",
        ),
        (
            "2013-08-28",
            "rbip29423.md",
            1,
            "The RBI opened a dollar swap window for three public sector oil importers",
            "Release 29423. Oil company USD demand moved to RBI.",
        ),
        (
            "2013-09-04",
            "rbip29480.md",
            1,
            "The RBI announced a swap window to attract foreign currency nonresident deposits",
            "Release 29480. USD inflow incentive, before 6 September offer.",
        ),
        (
            "2014-06-03",
            "rbip31329.md",
            -1,
            "India raised its resident remittance limit and approved exchange-traded currency hedging by foreign investors",
            "Statement paragraphs 12–13. More scope for outflows and INR hedging.",
        ),
        (
            "2014-07-03",
            "rbi9088.md",
            -1,
            "India restored the prior higher ceiling for eligible overseas direct investment",
            "Notification 9088 paragraph 2. More scope for outflows.",
        ),
        (
            "2020-03-27",
            "rbip49582.md",
            1,
            "The RBI allowed eligible Indian banks to participate in offshore rupee non-deliverable forwards from June",
            "Regulatory statement item 10. Improved offshore USD intermediation assumed.",
        ),
        (
            "2022-07-06",
            "rbip53979.md",
            1,
            "India eased foreign currency borrowing and temporarily exempted incremental nonresident deposits from reserve requirements",
            "Liberalisation of Forex Flows, items 1, 4 and 5. Inflow incentive.",
        ),
        (
            "2023-06-06",
            "rbi12509.md",
            -1,
            "The RBI allowed eligible banks to offer non-deliverable rupee hedges to resident non-retail users",
            "Notification 12509 paragraph 2, cash settlement in INR. More scope to hedge INR exposure.",
        ),
        (
            "2025-09-22",
            "rbi12897.md",
            1,
            "India allowed eligible standalone primary dealers into the non-deliverable rupee derivatives market",
            "Notification 12897 paragraph 2. Greater USD intermediation assumed.",
        ),
        (
            "2026-03-27",
            "rbi13344.md",
            1,
            "The RBI capped banks’ end-of-day net open rupee positions in the onshore deliverable market at USD 100mn",
            "Notification 13344 paragraph 2. Smaller speculative USD positions assumed.",
        ),
        (
            "2026-04-01",
            "rbi13363.md",
            1,
            "The RBI barred authorised dealers from offering rupee non-deliverable derivatives to resident and nonresident clients",
            "Notification 13363 paragraph 2. Constraints on speculative USD demand assumed.",
        ),
        (
            "2026-04-20",
            "rbi13373.md",
            -1,
            "The RBI withdrew its April 1 rupee derivatives restrictions while retaining limits on related-party trading",
            "Notification 13373 paragraph 2. USD demand restrictions relaxed.",
        ),
        (
            "2026-06-05",
            "rbip62864.md",
            1,
            "The RBI announced concessional foreign exchange swaps for state-owned borrowers and support for fresh nonresident deposits",
            "Governor paragraph 27. USD inflow incentive, before 8 June instructions.",
        ),
        (
            "2026-10-10",
            "rbip63783.md",
            1,
            "India introduced a foreign exchange risk reserve on qualifying derivatives and announced a dollar window for oil importers",
            "Release 63783 item 4 and companion 63784. Disincentive for USD purchases and direct USD supply.",
        ),
    ]
    policy_clocks = {
        "2014-06-03": ("05:59", "4157 at 05:30", True),
        "2020-03-27": ("05:59", "4194 at 05:30", False),
        "2026-06-05": ("04:59", "4232 at 04:30", True),
    }
    for day, file, sgn, text, loc in actions:
        assert day in URL[file]
        assert day[:4] in Path(file).read_text()
        if day in policy_clocks:
            clock, proxy, scheduled = policy_clocks[day]
            precision = "hour"
            loc += f" C03 decision clock row {proxy} UTC, hour proxy."
        else:
            clock, precision, scheduled = "18:29", "date", False
            loc += " India day end."
        expected = "Administrative FX measure. Surprise unknown, no dated poll."
        if day == "2023-06-06":
            expected = "Proposal public on 6 April, RBI governor paragraph 26. No dated poll."
        add(12, "INR", day, clock, precision, text, file, loc, day, scheduled, expected, polarity=sgn)


def asia_fx():
    # Validate the archived policy announcement clocks underpinning the stated hour proxies.
    used.add("c03.csv")
    clocks = {
        3684: "2018-09-27T07:20",
        3702: "2020-03-19T07:24",
        4157: "2014-06-03T05:30",
        4194: "2020-03-27T05:30",
        4232: "2026-06-05T04:30",
    }
    matched = {n: r["release_utc"][:16] for n, r in enumerate(records("c03.csv"), 2) if n in clocks}
    assert matched == clocks
    # Direction reflects announced dollar supply, access to local currency or restrictions on outflows.
    # For two-way rules the associated direction is explicitly an assumption.
    korea = {
        "2006-12-15": (
            1,
            "Korea authorised the central bank to provide foreign currency loans via swaps with domestic banks",
        ),
        "2007-08-10": (
            -1,
            "Korea restricted foreign currency lending to approved overseas uses and manufacturing investment",
        ),
        "2007-09-11": (1, "The Bank of Korea intervened in the FX swap market to provide dollars"),
        "2008-01-28": (
            1,
            "Korea allowed foreign currency lending for domestic investment by non-manufacturers",
        ),
        "2008-09-26": (1, "Korea announced at least USD 10bn of foreign currency supply to the private sector"),
        "2008-10-17": (
            1,
            "The Bank of Korea announced competitive swap auctions to supply USD 10bn from reserves",
        ),
        "2008-10-19": (
            1,
            "Korea announced a foreign currency debt guarantee and another USD 20bn from reserves",
        ),
        "2008-10-27": (
            1,
            "The Bank of Korea allowed exporters to borrow foreign currency to settle knock-in knock-out and other FX options",
        ),
        "2008-11-13": (1, "The Bank of Korea announced foreign currency loans against export bills"),
        "2008-11-27": (
            1,
            "The Bank of Korea announced competitive dollar loan auctions funded through Fed swaps",
        ),
        "2008-12-01": (
            1,
            "Korea removed rollover restrictions on eligible foreign currency working capital loans",
        ),
        "2009-02-26": (
            1,
            "Korea eased restrictions on nonresident FX deposits and residents’ foreign currency borrowing",
        ),
    }
    for day, (sgn, text) in korea.items():
        assumption = (
            "Tighter USD funding assumed KRW-negative"
            if sgn < 0
            else "Greater USD funding access assumed KRW-supportive"
        )
        add(
            12,
            "KRW",
            day,
            "14:59",
            "date",
            text,
            "kr4.pdf",
            f"Baba and Shim, BIS June 2010, Table 1 p34, announcement date. Seoul day end. {assumption}.",
            polarity=sgn,
        )
    india_fx()
    add(
        12,
        "MYR",
        "2016-11-11",
        "15:59",
        "date",
        "Malaysia barred domestic financial institutions from facilitating offshore non-deliverable ringgit forwards",
        "in202.pdf",
        "BIS WP 1383, October 2026, section 5.1.2. Kuala Lumpur day end. Restraint on offshore MYR shorts assumed supportive.",
    )
    used.add("bmy2.html")
    for day, text in [
        ("2016-12-02", "Malaysia widened access to onshore ringgit hedging for residents and nonresidents"),
        ("2017-04-13", "Malaysia allowed full dynamic ringgit hedging by registered investors"),
    ]:
        add(
            12,
            "MYR",
            day,
            "15:59",
            "date",
            text,
            "mr1.html",
            "BNM governor, 24 May 2017 remarks on Financial Markets Committee measures. Kuala Lumpur day end. Onshore access assumed MYR-supportive.",
            "2017-06-21",
        )
    used.update(("cf1.pdf", "cnc4.html"))
    add(
        12,
        "CNH",
        "2015-08-11",
        "01:59",
        "hour",
        "China shifted the renminbi fixing mechanism towards the previous trading day’s market close",
        "in202.pdf",
        "BIS WP 1383 section 5.1.1. First fix hour proxy from WP 727 section 3.3, 09:15 Beijing. Less official support assumed CNH-negative.",
        polarity=-1,
    )
    add(
        12,
        "CNH",
        "2017-05-25",
        "15:59",
        "date",
        "Bloomberg reported that China had introduced a countercyclical factor in the renminbi fixing",
        "cf3.pdf",
        "BIS Working Paper 727 p7, first cited report. Beijing day end. Offset to depreciation pressure assumed CNH-supportive.",
    )
    for i, r in enumerate(records("bi.csv"), 2):
        if i not in (1818, 2122):
            continue
        if i == 1818:
            text = "Bank Indonesia introduced a domestic non-deliverable forward market to support rupiah stability"
            c03 = "3684 at 07:20"
        else:
            text = "Bank Indonesia accelerated the use of foreign investors’ rupiah vostro accounts as underlying for domestic non-deliverable forwards"
            c03 = "3702 at 07:24"
        loc = f"Bank Indonesia {r['code']} row {i}, C03 decision clock row {c03} UTC, hour bound. Stabilisation assumed IDR-supportive."
        add(
            12,
            "IDR",
            r["date"],
            "07:59",
            "hour",
            text,
            "bi.csv",
            loc,
            r["date"],
            True,
            "Scheduled decision. Administrative FX step unpolled.",
        )


def write(name, items):
    with open(name, "w", newline="", encoding="utf8") as out:
        w = csv.DictWriter(out, fieldnames=list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def receipts():
    out = []
    for file in sorted(used):
        p = Path(file)
        t = datetime.fromtimestamp(p.stat().st_mtime, tz=UTC)
        sha = sha256(p.read_bytes()).hexdigest()
        assert sha == DIGEST[file], file
        out.append(
            {
                "file": file,
                "url": URL[file],
                "retrieved_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "sha256": sha,
                "bytes": p.stat().st_size,
            }
        )
    if Path("downloads.tsv").exists():
        write("receipts.csv", out)


if __name__ == "__main__":
    cash_deltas()
    rating_actions()
    chip_news()
    china_calendar()
    china_property()
    policy = china_policy()
    japan()
    asia_fx()
    rows.sort(key=lambda x: (x["kind"], x["date"], x["time_utc"]))
    # Audit conflicts before applying the one-case-per-kind-per-UTC-day rule.
    seen = set()
    news = []
    for r in rows:
        key = r["kind"], r["date"]
        if key in seen:
            print("Later on same day", key, r["description"])
            continue
        seen.add(key)
        news.append(r)
    print("Dates", Counter(r["kind"] for r in news))
    print("Precision", Counter((r["kind"], r["precision"]) for r in news))
    print("FX", Counter(r["entity"] for r in news if r["kind"] == 12))
    receipts()
    write("china_policy.csv", policy)
    write("news.csv", news)
