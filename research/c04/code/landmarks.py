"""Build a selective, descriptive timeline for historical chart annotations.

Usage: python research/c04/code/landmarks.py

The dated facts below were read from the linked public accounts on 15 December
2026 UTC. The Federal Reserve decision dates embedded in statement URLs were
also checked against the official downloaded statements. All other sources
were opened via Exa, including PDFs and central-bank chronologies. For dates
printed without a year we use the heading, row group or report year. The
opening day is used for the multi-day Bretton Woods meeting. Policy events
are dated by announcement unless labelled as an implementation.

Dates are the events' civil dates as reported. Reports may have been written
later. Treat these as descriptive captions only. For a dated chart, allow
only earlier days because announcements and market closes differ by zone.
No outcome data enter the generator. Historical proximity does not imply
a causal link. The list is selective and coverage is denser in recent decades.
"""
from __future__ import annotations

import argparse
import csv
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("date", "landmark", "url", "region", "access")
SOURCES = {
    "S01": ("NY Fed annual report",
            "https://fraser.stlouisfed.org/files/docs/historical/frbny/1927_frb_newyork.pdf"),
    "S02": ("Federal Reserve History • 1929 crash",
            "https://www.federalreservehistory.org/essays/stock-market-crash-of-1929"),
    "S03": ("Federal Reserve History • bank holiday",
            "https://www.federalreservehistory.org/essays/bank-holiday-of-1933"),
    "S04": ("US Holocaust Memorial Museum • WWII chronology",
            "https://encyclopedia.ushmm.org/content/en/article/world-war-ii-key-dates"),
    "S05": ("IMF • chronology",
            "https://www.imf.org/external/pubs/ft/survey/sup0998/14.htm"),
    "S06": ("Federal Reserve History • Treasury–Fed Accord",
            "https://www.federalreservehistory.org/essays/treasury-fed-accord"),
    "S07": ("Federal Reserve History • dollar convertibility",
            "https://www.federalreservehistory.org/essays/gold-convertibility-ends"),
    "S08": ("Federal Reserve History • oil shock",
            "https://www.federalreservehistory.org/essays/oil-shock-of-1973-74"),
    "S09": ("Federal Reserve History • reserve targeting",
            "https://www.federalreservehistory.org/essays/anti-inflation-measures"),
    "S10": ("BoJ Institute for Monetary and Economic Studies • monetary history",
            "https://www.imes.boj.or.jp/research/papers/english/me33-5.pdf"),
    "S11": ("Federal Reserve History • 1987 crash",
            "https://www.federalreservehistory.org/essays/stock-market-crash-of-1987"),
    "S12": ("UN • Iraq–Kuwait chronology",
            "https://peacekeeping.un.org/sites/default/files/past/unikom/background.html"),
    "S13": ("BoE • Quarterly Bulletin",
            "https://www.bankofengland.co.uk/quarterly-bulletin/1992/q4/operation-of-monetary-policy"),
    "S14": ("Federal Reserve • statement",
            "https://www.federalreserve.gov/fomc/19940204default.htm"),
    "S15": ("RBA • Asian crisis chronology",
            "https://www.rba.gov.au/publications/rdp/2001/2001-03/appendix-a.html"),
    "S16": ("ECB • euro history",
            "https://www.ecb.europa.eu/euro/intro/html/index.en.html"),
    "S17": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/boarddocs/press/general/2001/20010103/"),
    "S18": ("9/11 Memorial • chronology",
            "https://911memorial.org/sites/default/files/inline-files/What%20Happened%20on%209%3A11_2.pdf"),
    "S19": ("UN • Iraq Programme chronology",
            "https://www.un.org/depts/oip/background/chron.html"),
    "S20": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/boarddocs/press/monetary/2004/20040630/default.htm"),
    "S21": ("IMF • China exchange rate study",
            "https://www.imf.org/-/media/files/publications/wp/2019/wpiea2019050.pdf"),
    "S22": ("IEA • emergency stock notice",
            "https://www.iea.org/news/iea-announcement-of-emergency-stock-release"),
    "S23": ("St. Louis Fed • financial crisis timeline",
            "https://fraser.stlouisfed.org/timeline/financial-crisis"),
    "S24": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/press/monetary/20070918a.htm"),
    "S25": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/press/monetary/20081216b.htm"),
    "S26": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/press/monetary/20090318a.htm"),
    "S27": ("SEC and CFTC • market events report",
            "https://www.sec.gov/files/marketevents-report.pdf"),
    "S28": ("ECB • SMP announcement",
            "https://www.ecb.europa.eu/press/pr/date/2010/html/pr100510.en.html"),
    "S29": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/press/monetary/20101103a.htm"),
    "S30": ("BoJ • earthquake report",
            "https://www.boj.or.jp/en/about/release_2011/rel110311a.htm"),
    "S31": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20110921a.htm"),
    "S32": ("ECB • monetary policy chronology",
            "https://www.ecb.europa.eu/mopo/pdf/mb201306en_chronology.pdf?454fdb16cea4c6c211dfd08f119a8618="),
    "S33": ("ECB • London speech",
            "https://www.ecb.europa.eu/press/key/date/2012/html/sp120726.en.html"),
    "S34": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20120913a.htm"),
    "S35": ("BoJ • monetary policy chronology",
            "https://www.boj.or.jp/en/mopo/outline/ref%5Fqqe.htm"),
    "S36": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20131218a.htm"),
    "S37": ("SNB • monetary policy release",
            "https://www.snb.ch/public/asset/en/www-snb-ch/publications/communication/press-releases/2015/pre_20150115/publications0_en/pre_20150115.en.pdf"),
    "S38": ("People's Bank of China • IMFC statement",
            "https://www.imf.org/external/AM/2015/imfc/statement/eng/chn.pdf"),
    "S39": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20151216a.htm"),
    "S40": ("UK Parliament • Brexit timeline",
            "https://commonslibrary.parliament.uk/research-briefings/cbp-7960/"),
    "S41": ("UC Santa Barbara • inaugural addresses",
            "https://www.presidency.ucsb.edu/documents/presidential-documents-archive-guidebook/inaugural-addresses"),
    "S42": ("PIIE • US–China trade chronology",
            "https://www.piie.com/sites/default/files/documents/trump-trade-war-timeline.pdf"),
    "S43": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20190731a.htm"),
    "S44": ("US EIA • Saudi oil outage",
            "https://www.eia.gov/todayinEnergy/detail.php?id=41413"),
    "S45": ("WHO • pandemic timeline",
            "https://www.who.int/news/item/27-04-2020-who-timeline---covid-19"),
    "S46": ("NYSE • trading report",
            "https://www.nyse.com/article/assessing-nyse-model-performance"),
    "S47": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm"),
    "S48": ("ECB • PEPP announcement",
            "https://www.ecb.europa.eu/press/pr/date/2020/html/ecb.pr200318_1%7E3949d6f266.en.html"),
    "S49": ("RBA • yield target review",
            "https://www.rba.gov.au/monetary-policy/reviews/yield-target/"),
    "S50": ("US EIA • petroleum report",
            "https://www.eia.gov/petroleum/weekly/archive/2020/200422/includes/analysis_print.php"),
    "S51": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20211103a.htm"),
    "S52": ("EU Council • sanctions chronology",
            "https://www.consilium.europa.eu/en/policies/sanctions-against-russia-explained/"),
    "S53": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm"),
    "S54": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm"),
    "S55": ("ECB • monetary policy decisions",
            "https://www.ecb.europa.eu/press/press_conference/monetary-policy-statement/shared/pdf/ecb.ds220721~de2b7f0639.fr.pdf"),
    "S56": ("BoE • gilt purchases",
            "https://www.bankofengland.co.uk/news/2022/september/bank-of-england-announces-gilt-market-operation"),
    "S57": ("China State Council • Xinhua bulletin",
            "https://english.www.gov.cn/statecouncil/ministries/202212/08/content_WS63913c92c6d0a757729e4135.html"),
    "S58": ("FDIC • bank closures",
            "https://www.fdic.gov/resources/resolutions/bank-failures/in-brief/2023"),
    "S59": ("UN Secretary-General • statement",
            "https://www.un.org/sg/en/content/sg/statements/2023-10-07/statement-attributable-the-spokesperson-for-the-secretary-general-regarding-the-situation-the-middle-east"),
    "S60": ("BIS • Bulletin 90",
            "https://www.bis.org/publications/bulletin-90-market-turbulence-and-carry-trade-unwind-august-2024.pdf"),
    "S61": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm"),
    "S62": ("China State Council • Xinhua bulletin",
            "https://english.www.gov.cn/news/202409/24/content_WS66f22d00c6d0868f4e8eb322.html"),
    "S63": ("PIIE • US–China tariff chart",
            "https://www.piie.com/research/piie-charts/2019/us-china-trade-war-tariffs-date-chart"),
    "S64": ("White House • EO 14257",
            "https://www.whitehouse.gov/presidential-actions/2025/04/regulating-imports-with-a-reciprocal-tariff-to-rectify-trade-practices-that-contribute-to-large-and-persistent-annual-united-states-goods-trade-deficits/"),
    "S65": ("White House • EO 14266",
            "https://www.whitehouse.gov/presidential-actions/2025/04/modifying-reciprocal-tariff-rates-to-reflect-trading-partner-retaliation-and-alignment/"),
    "S66": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20250917a.htm"),
    "S67": ("White House • tariff order",
            "https://www.whitehouse.gov/presidential-actions/2026/02/ending-certain-tariff-actions/"),
    "S68": ("IEA • Middle East stock release",
            "https://www.iea.org/news/iea-member-countries-to-carry-out-largest-ever-oil-stock-release-amid-market-disruptions-from-middle-east-conflict"),
    "S69": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm"),
    "S70": ("Federal Reserve • FOMC statement",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm"),
}

# Source key, cited date, primary geographic or commodity context, caption.
# 'statement' uses the eight-digit stamp on that FOMC release.
FACTS = (
    ("S01", "August 5, 1927", "US", "New York Fed cuts its discount rate"),
    ("S02", "October 28, 1929", "US", "Wall Street crash, Black Monday"),
    ("S03", "March 6, 1933", "US", "Roosevelt orders a bank holiday"),
    ("S04", "September 1, 1939", "GLOBAL", "Germany invades Poland"),
    ("S04", "December 7, 1941", "GLOBAL", "Pearl Harbor attack"),
    ("S05", "July 1, 1944", "GLOBAL", "Bretton Woods conference opens"),
    ("S06", "March 4, 1951", "US", "Treasury–Fed Accord announced"),
    ("S07", "October 20, 1960", "GLOBAL", "Run on the London gold market"),
    ("S05", "August 15, 1971", "US", "US suspends dollar convertibility into gold"),
    ("S05", "March 19, 1973", "Europe", "Joint European float against the dollar"),
    ("S08", "October 19, 1973", "Oil", "Arab oil embargo against the US"),
    ("S09", "October 6, 1979", "US", "Volcker announces reserve targeting"),
    ("S05", "August 13, 1982", "GLOBAL", "Mexico faces foreign debt crisis"),
    ("S10", "September 22, 1985", "GLOBAL", "Plaza Accord on currency markets"),
    ("S05", "February 22, 1987", "GLOBAL", "Louvre Accord on exchange rates"),
    ("S11", "October 19, 1987", "GLOBAL", "Black Monday equity crash"),
    ("S12", "2 August 1990", "Oil", "Iraq invades Kuwait"),
    ("S13", "16 September 1992", "UK", "Sterling leaves the ERM"),
    ("S14", "February 4, 1994", "US", "Fed announces tighter reserve conditions"),
    ("S05", "February 1, 1995", "GLOBAL", "IMF approves Mexico support package"),
    ("S15", "2 July 1997", "Asia", "Thailand floats the baht"),
    ("S15", "14 August 1997", "Asia", "Indonesia drops the rupiah band"),
    ("S05", "December 4, 1997", "Asia", "IMF approves South Korea support package"),
    ("S15", "14 August 1998", "Asia", "Hong Kong authorities buy equities"),
    ("S15", "17 August 1998", "GLOBAL", "Russia widens the rouble band"),
    ("S16", "1 January 1999", "Europe", "Euro launches for non-cash payments"),
    ("S17", "statement", "US", "Fed cuts its target by 50 bp"),
    ("S18", "September 11, 2001", "GLOBAL", "September 11 attacks in the US"),
    ("S19", "19 March 2003", "Oil", "Iraq war begins (UN chronology)"),
    ("S20", "statement", "US", "Fed raises its target by 25 bp"),
    ("S21", "July 21, 2005", "China", "China announces a managed yuan float"),
    ("S22", "01 September 2005", "Oil", "IEA coordinates Katrina oil release"),
    ("S23", "August 9, 2007", "Europe", "BNP Paribas freezes three funds"),
    ("S24", "statement", "US", "Fed cuts 50 bp amid tighter credit"),
    ("S23", "March 14, 2008", "US", "Fed approves Bear Stearns financing"),
    ("S23", "September 7, 2008", "US", "Fannie and Freddie conservatorship announced"),
    ("S23", "September 15, 2008", "GLOBAL", "Lehman Brothers files for bankruptcy"),
    ("S23", "October 3, 2008", "US", "US enacts TARP legislation"),
    ("S25", "statement", "US", "Fed adopts near-zero target range"),
    ("S26", "statement", "US", "Fed expands asset purchases"),
    ("S27", "May 6, 2010", "US", "US equity flash crash"),
    ("S28", "10 May 2010", "Europe", "ECB launches Securities Markets Programme"),
    ("S29", "statement", "US", "Fed announces further Treasury purchases"),
    ("S30", "March 11, 2011", "Japan", "Tohoku earthquake in Japan"),
    ("S31", "statement", "US", "Fed announces maturity extension (Twist)"),
    ("S32", "8 DECEMBER 2011", "Europe", "ECB announces three-year refinancing"),
    ("S33", "26 July 2012", "Europe", "Draghi’s “whatever it takes” speech"),
    ("S34", "statement", "US", "Fed announces monthly agency MBS purchases"),
    ("S35", "April 4, 2013", "Japan", "BoJ launches QQE"),
    ("S36", "statement", "US", "Fed announces taper of asset purchases"),
    ("S35", "October 31, 2014", "Japan", "BoJ expands QQE"),
    ("S37", "15 January 2015", "Europe", "SNB abandons the EURCHF floor"),
    ("S38", "August 11, 2015", "China", "PBoC changes the yuan fixing rule"),
    ("S39", "statement", "US", "Fed raises rates from near zero"),
    ("S35", "January 29, 2016", "Japan", "BoJ announces negative interest rates"),
    ("S40", "23 June 2016", "UK", "UK holds EU membership referendum"),
    ("S35", "September 21, 2016", "Japan", "BoJ adopts yield curve control"),
    ("S41", "January 20, 2017", "US", "Trump takes office for first term"),
    ("S40", "29 March 2017", "UK", "UK triggers Article 50"),
    ("S42", "July 6, 2018", "China", "US and China implement tariff lists"),
    ("S42", "May 10, 2019", "China", "US raises tariffs on Chinese imports"),
    ("S43", "statement", "US", "Fed cuts its target range"),
    ("S44", "September 14, 2019", "Oil", "Attacks on Abqaiq and Khurais"),
    ("S45", "31 Dec 2019", "China", "Wuhan reports pneumonia cluster"),
    ("S40", "31 January 2020", "UK", "UK leaves the EU"),
    ("S46", "March 9, 2020", "US", "US market-wide trading halt"),
    ("S45", "11 March 2020", "GLOBAL", "WHO characterizes COVID-19 as a pandemic"),
    ("S47", "statement", "US", "Fed returns to near-zero rates"),
    ("S48", "2020-03-18", "Europe", "ECB announces pandemic bond purchases"),
    ("S49", "19 March 2020", "Australia", "RBA adopts three-year yield target"),
    ("S50", "April 20, 2020", "Oil", "Front-month WTI futures trade below zero"),
    ("S41", "January 20, 2021", "US", "Biden takes office"),
    ("S49", "2 November 2021", "Australia", "RBA drops three-year yield target"),
    ("S51", "statement", "US", "Fed announces a slower pace of QE"),
    ("S52", "24 February 2022", "GLOBAL", "Russia begins full-scale invasion of Ukraine"),
    ("S53", "statement", "US", "Fed raises rates from pandemic lows"),
    ("S54", "statement", "US", "Fed raises rates by 75 bp"),
    ("S55", "21 July 2022", "Europe", "ECB raises rates and approves TPI"),
    ("S56", "28 September 2022", "UK", "BoE announces temporary gilt purchases"),
    ("S57", "Dec 7, 2022", "China", "China eases COVID restrictions"),
    ("S35", "December 20, 2022", "Japan", "BoJ modifies yield curve control"),
    ("S58", "March 10, 2023", "US", "Silicon Valley Bank closes"),
    ("S35", "July 28, 2023", "Japan", "BoJ announces more flexible yield control"),
    ("S59", "7 October 2023", "GLOBAL", "Hamas attacks Israel"),
    ("S35", "March 19, 2024", "Japan", "BoJ ends negative rates and yield control"),
    ("S60", "5 August 2024", "Japan", "TOPIX sell-off in Japan"),
    ("S61", "statement", "US", "Fed cuts its target range by 50 bp"),
    ("S62", "September 24, 2024", "China", "PBoC announces stock market support tools"),
    ("S41", "January 20, 2025", "US", "Trump takes office for second term"),
    ("S63", "February 4, 2025", "China", "US increases tariffs on Chinese imports"),
    ("S64", "April 2, 2025", "GLOBAL", "US announces reciprocal tariffs"),
    ("S65", "April 9, 2025", "GLOBAL", "US orders a tariff pause for most partners"),
    ("S63", "May 14, 2025", "China", "US–China tariff reductions take effect"),
    ("S66", "statement", "US", "Fed cuts its target range by 25 bp"),
    ("S67", "February 20, 2026", "US", "US orders termination of IEEPA tariffs"),
    ("S68", "28 February 2026", "Oil", "Middle East war begins (IEA chronology)"),
    ("S68", "11 March 2026", "Oil", "IEA agrees emergency oil stock release"),
    ("S63", "July 24, 2026", "China", "US moves China tariffs to Section 301"),
    ("S69", "statement", "US", "Fed raises its target range by 25 bp"),
    ("S70", "statement", "US", "Fed raises rates again by 25 bp"),
)


def event_date(stamp: str, url: str) -> date:
    if stamp == "statement":
        if urlsplit(url).hostname != "www.federalreserve.gov":
            raise ValueError(url)
        day, = re.findall(r"(?<!\d)\d{8}(?!\d)", url)
        return datetime.strptime(day, "%Y%m%d").date()
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(stamp, fmt).date()
        except ValueError:
            pass
    raise ValueError(stamp)


def build() -> list[dict[str, str]]:
    if {fact[0] for fact in FACTS} != SOURCES.keys():
        raise ValueError("Source inventory mismatch")
    rows = []
    previous = date.min
    for key, stamp, region, caption in FACTS:
        publisher, url = SOURCES[key]
        day = event_date(stamp, url)
        if day <= previous or not url.startswith("https://") or not caption.strip():
            raise ValueError((key, day, caption))
        previous = day
        access = "opened official release" if stamp == "statement" else "opened via Exa"
        rows.append(dict(date=day.isoformat(), landmark=caption, url=url, region=region,
                         access=f"{access} • {publisher}"))
    return rows


def audit(rows: list[dict[str, str]], documents: Path) -> None:
    """Optional source-date reconciliation against retained text or page extracts.

    Documents are plain text named after SOURCES keys, e.g. S01.txt.
    A date in a year-headed chronology need not appear on one line.
    The source material is excluded from the public deliverables.
    """
    for (key, stamp, _, _), row in zip(FACTS, rows, strict=True):
        text = (documents / f"{key}.txt").read_text(encoding="utf-8")
        normalized = " ".join(text.casefold().replace(".", "").split())
        day = date.fromisoformat(row["date"])
        forms = {day.strftime(fmt).casefold() for fmt in
                 ("%B %d", "%b %d", "%d %B", "%d %b")}
        forms |= {re.sub(r"\b0(?=\d)", "", s) for s in forms}
        if str(day.year) not in normalized or not (
                day.isoformat() in normalized or any(
                    re.search(rf"\b{re.escape(part)}\b", normalized) for part in forms)):
            raise ValueError(f"Missing date evidence for {key} / {day}")
        if stamp == "statement" and day.strftime("%Y%m%d") not in row["url"]:
            raise ValueError(key)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "landmarks.csv")
    parser.add_argument("--audit-text", type=Path, help="Optional private source text directory")
    args = parser.parse_args()
    rows = build()
    if args.audit_text:
        audit(rows, args.audit_text)
    with args.output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with args.output.open(encoding="utf-8", newline="") as source:
        if list(csv.DictReader(source)) != rows:
            raise ValueError("Timeline round-trip failed")
    print(f"{len(rows)} dates, {len(SOURCES)} sources, {rows[0]['date']} to {rows[-1]['date']}")


if __name__ == "__main__":
    main()
