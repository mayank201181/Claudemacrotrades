"""Additional issuer filings, distribution notices and attributed releases for C29.

Rows hand-read from PDFs include physical PDF page numbers. Other extracts
are checked against the cited text and distribution or effective date.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from urllib.parse import quote

from dividends import RAW, event, number, units

IN = RAW + "hemanth090/nifty-rag/06712ac77d00babd97c65507520d0bcdee3e5caa/data/pdfs/"
NESTLE = (RAW + "ramkivs/iips-review-recovered/67f3be2266feba77e0809672dcf9212139cf582b/"
          "evidence/consumer-e06-source-archive/docs/NESTLE_INDIA/FY2025-26/ANNUAL_REPORT/"
          "65cd4ca1-41a5-4526-b920-66b4133a4e5a.pdf")
BSE = (RAW + "CodeFingers809/brnch-htf/2fa7bb00d9bdf1089d758b6752ab3d30fcc408af/"
       "announcements-server-py/bse_data/text_content/500210_9c74674914.txt")
BSE_ANN = (RAW + "rohitshaw19092004-gif/finn/cc5bcd2c54fdddacf45f08f52e628c9df0c3d89f/"
           "data/raw/bse_announcements.json")
KOREA = (RAW + "fdo2a/fdo2a.github.io/daece426ced8c07c50153297eb3b5f3dc0a2bd76/"
         "kr/news/2026-11-25.html")
MY = RAW + "RainyBread/IDQSmodel/7e6e5cd48cfb9f98d3a0440e49889cd6aee7219b/"
MY_ST = RAW + "David-Chew-HL/YK-Co-Finder/ba6752759b27656b5ef658d0ca718298c6b09430/extracted/"
JP_DOCS = (
    ("jpbig", "MakiOiji9/corporate-analysis", "bea2ee11699e7081a6f7324c79e1dd1d8372dd2f",
     r".*/sources/.*\.pdf\.txt"),
    ("jpar", "a9303001/FinancialReport", "2be43b5bec3fe95815205cda680e4f4f7474a864",
     r".*(?:AnnualReport|annual_result|Quarter|Q2).*\.md"),
)
EDINET = RAW + "knowyouareloved/tokyo-comps/c98560f282ab50c5da16283f2b9e877e4e8c05fe/data/"


def india():
    from dividends_india import NEWS
    # Date of the exchange letter, first distribution day, dividend per share,
    # issuer-wide rupees, percentage of shares in the indicated category.
    # Gross excludes withholding tax. Publication is the cover letter's date.
    for code, filed, pay, dps, gross, pct, pgs, category in [
        ("INFY", "2025-06-02", "2025-06-30", "22", 9137 * 10**7, "29.40",
         "1,36,114", "FPI excluding ADRs"),
        ("TCS", "2025-05-27", "2025-06-24", "30", 10854 * 10**7, "12.04",
         "1,69,112,241", "FPI"),
        ("SBIN", "2025-05-21", "2025-05-30", "15.90", units(number("15.90") * 8924620034),
         "11.07", "1,19,141,147–148", "Non-residents incl GDRs. Gross from March shares × DPS"),
        ("TATASTEEL", "2025-06-06", "2025-07-04", "3.60", 449407 * 10**5, "18.29",
         "1–2,35,134", "FPI excluding GDRs"),
        ("TATACONSUM", "2025-05-22", "2025-06-21", "8.25", 81634 * 10**5, "22.29",
         "1,136,214,464", "FII, foreign companies and DRs. Scheduled start Saturday"),
        ("JSWSTEEL", "2025-07-03", "2025-07-29", "2.80", 685 * 10**7, "10.77",
         "1,170,206,208", "FPI categories I & II"),
        ("NTPC", "2025-08-07", "2025-09-25", "3.35", 324838 * 10**5, "17.79",
         "1,91,132,134", "FPI/FII"),
        ("POWERGRID", "2025-08-03", "2025-09-12", "1.25", "", "", "1,6", "Dispatch date"),
        ("NESTLEIND", "2026-06-05", "2026-07-30", "5", 96416 * 10**5, "9.74",
         "1,106,182–183", "FPI categories I & II only. Excludes promoter"),
    ]:
        url = NESTLE if code == "NESTLEIND" else IN + code + "_FY25.pdf"
        note = f"Exchange letter and annual report PDF pp {pgs}. Final INR {dps}/share. {category}."
        if pct:
            note += f" March {filed[:4]} holdings."
        if code == "NESTLEIND":
            url += "|" + NEWS + "2026-07-03.csv"
            note += (" Amount covers final only. Economic Times July 3 reports another "
                     "INR 2/share special payable the same day.")
        yield event("INR", code, pay, filed, "NSE " + code, url, note, amount=gross,
                    fraction=str(number(pct) / 100) if pct else "", metric_known=filed)
    yield event("INR", "INFY", "2026-11-11", "2026-10-23", "NSE INFY", BSE_ANN,
                "Infosys BSE announcement. Interim INR 26/share, record Nov 3.", knowledge="exact")
    yield event("INR", "INGERRAND", "2025-12-11", "2025-11-14", "NSE INGERRAND", BSE,
                "BSE results filing. Interim INR 55/share, record Nov 25.", knowledge="exact")

    # These reports list both declaration and payment days but do not
    # establish that the latter was public on the former. Do not backdate.
    for code, filed, url, page, payouts in [
        ("SBILIFE", "2025-08-07", IN + "SBILIFE_FY25.pdf", 110,
         "2014-04-10 2015-04-06 2016-04-11 2017-04-17 2018-04-12 2019-04-22 "
         "2021-04-19 2022-04-16 2023-03-28 2024-03-30 2025-03-24"),
        ("ONGC", "2025-08-07", IN + "ONGC_FY25.pdf", 268, "2024-09-10 2024-11-29 2025-02-19"),
        ("POWERGRID", "2025-08-03", IN + "POWERGRID_FY25.pdf", 6, "2024-12-04 2025-02-28"),
        ("NESTLEIND", "2026-06-05", NESTLE, 182, "2026-02-26"),
        ("INGERRAND", "2025-11-14", BSE, "", "2025-08-22"),
    ]:
        for pay in payouts.split():
            yield event("INR", code, pay, filed, "NSE " + code, url,
                        f"Paid according to annual report PDF p {page}." if page
                        else "Paid according to BSE results filing.")


def korean_release(a):
    text = a.read("2026-11-25.html", KOREA)
    if "삼성전자 배당금 지급일인 27일 외국인 배당금은 15조 8000억원" not in text:
        raise ValueError("Missing November 2026 payment statement")
    yield event("KRW", "kcif", "2026-11-27", "2026-11-25", "Korea incl Samsung Electronics", KOREA,
                "Edaily digest citing KCIF, article 018-0006415260. Forecast foreign receipts on "
                "Samsung payment day across issuers. Includes 005930. No FX conversion assumed.",
                amount=15800000000000, basis="foreign", metric_known="2026-11-25")


    sk_day = KOREA.replace("2026-11-25", "2026-11-27")
    sk_size = (RAW + "haunpapa/fromus-reports/f8f6b1baebe67d832a8804ce8ebf0d79107f0120/"
               "reports/daily/2026-11-27.html")
    dates = a.read("docs/krfd/kr/news/2026-11-27.html", sk_day)
    figures = a.read("docs/krcheck/reports/daily/2026-11-27.html", sk_size)
    if ("SK하이닉스는 12월 29일" not in dates or "14조1,035억원" not in figures
            or "6조9,799억원" not in figures):
        raise ValueError("SK hynix calendar or amount missing")
    yield event("KRW", "000660", "2026-12-29", "2026-11-27", "KRX 000660 SK hynix",
                sk_day + "|" + sk_size,
                "Korea Economic TV 215-0001274214 and press digest citing Hankyung A3. "
                "Q3 foreign receipts estimated KRW 6.9799tn of 14.1035tn. No conversion assumed.",
                amount=14103500000000, fraction=f"{number(69799) / 141035:.10f}",
                metric_known="2026-11-27")


def normalize(s):
    return re.sub(r"[\s|]+", "", unicodedata.normalize("NFKC", s))


JDATE = r"20\d{2}年\d{1,2}月\d{1,2}日"


def jdate(s):
    return date(*map(int, re.findall(r"\d+", s)))


def tanshin(a):
    seen = set()
    for tag, repo, sha, pattern in JP_DOCS:
        for p in a.paths(repo, sha, tag, pattern):
            url = f"{RAW}{repo}/{sha}/{quote(p)}"
            text = normalize(a.read("docs/" + tag + "/" + p, url))
            payment = re.search(fr"配当支払開始予定日({JDATE})", text[:1450])
            stamp = re.search(JDATE, text[:420])
            issuer = re.search(r"コード番号([0-9]{4})", text[:320])
            if not payment or not stamp or not issuer:
                continue
            code = issuer[1]
            pay, filed = jdate(payment[1]), jdate(stamp[0])
            if (code, pay) in seen or not 0 < (pay - filed).days < 100 or pay.weekday() > 4:
                continue
            seen.add((code, pay))
            yield event("JPY", code, pay.isoformat(), filed.isoformat(), "TSE " + code, url,
                        "Tanshin filing. Scheduled dividend payment start.")


def edinet(a):
    # This table reports effective dates for ordinary share cash dividends.
    # Restrict to inspected statements whose gross amounts are in JPY millions.
    pattern = fr"({JDATE}).{{0,22}}?普通株式(.{{0,32}}?)({JDATE})({JDATE})"
    for code in ("6752", "6758", "7203", "7267", "8031", "8058", "9432"):
        src = "debug/" + code + ".tsv"
        prov = "provenance/" + code + ".json"
        raw = a.read("docs/ed/data/" + src, EDINET + src)
        filing = json.loads(a.read("docs/ed/data/" + prov, EDINET + prov))["filing_date"]
        info = {line.split("\t")[0]: line.split("\t")[-1] for line in raw.splitlines()
                if "CurrentYearInstant_OrdinaryShareMember" in line}
        prefix = "jpcrp_cor:NumberOfSharesHeldNumberOfUnits"
        foreign = (int(info[prefix + "ForeignInvestorsOtherThanIndividuals"])
                   + int(info[prefix + "ForeignIndividualInvestors"]))
        total = int(info[prefix + "Total"])
        seen = set()
        for line in raw.splitlines():
            if "効力発生日" not in line or "配当" not in line:
                continue
            for m in re.finditer(pattern, normalize(line)):
                pay = jdate(m[4]).isoformat()
                if pay in seen:
                    continue
                seen.add(pay)
                record = jdate(m[3]).isoformat()
                # The next digits in the concatenated field are DPS.
                cash = re.match(r"(?:利益剰余金)?(\d{2,3},\d{3})", m[2])[1]
                gross = int(cash.replace(",", "")) * 10**6
                note = f"EDINET annual report. Cash effective {pay}, record {record}."
                share = ""
                if record == "2026-03-31":
                    share = f"{number(foreign) / total:.10f}"
                    note += " Foreign share by trading units at March 2026."
                yield event("JPY", code, pay, filing, "TSE " + code, EDINET + src, note,
                            known_source=EDINET + prov, amount=gross, fraction=share,
                            metric_known=filing)
        if len(seen) != 5:
            raise ValueError(f"EDINET extract changed for {code}")


def extra_india():
    from dividends_india import BAJAJ, NEWS, REPORTS
    releases = (RAW + "jklu-jaipur/Corporate-Action-PDF-Analysis/"
                "21dd91393161cb9ec89562d2dc04d459b0731cff/data/tagging.csv")
    for code, known, pay, dps, row in [
        ("GODREJCP", "2018-07-30", "2018-08-21", "2", 236),
        ("TCS", "2020-10-07", "2020-11-03", "12", 115),
        ("MARICO", "2020-10-13", "2020-11-25", "", 114),
        ("COLPAL", "2020-10-21", "2020-11-17", "18", 105),
        ("NESTLEIND", "2020-10-23", "2020-11-20", "135", 88),
        ("TECHM", "2020-10-23", "2020-11-12", "15", 89),
        ("ANGELBRKG", "2020-10-26", "2020-11-20", "4.15", 85),
    ]:
        note = f"BSE release transcription, CSV row {row}. "
        note += f"INR {dps}/share." if dps else "Conditional payment day, subject to declaration."
        amount = ""
        if code == "NESTLEIND":
            amount = 96415716 * 135
            note += " Gross from announced 96,415,716 shares."
        yield event("INR", code, pay, known, "NSE " + code, releases, note, amount=amount,
                    metric_known=known)
    for code, known, pay, newspaper, dps in [
        ("VBL", "2026-04-02", "2026-04-10", "Economic Times", "0.50"),
        ("TCS", "2026-05-05", "2026-06-12", "Mint", "31"),
        ("BAJAJ_AUTO", "2026-05-27", "2026-07-24", "Mint", "150"),
        ("HCLTECH", "2026-10-12", "2026-10-26", "Mint", "12"),
    ]:
        note = f"{newspaper} summary of issuer calendar."
        if dps:
            note += f" INR {dps}/share."
        source = NEWS + known + ".csv"
        amount = share = metric = ""
        if code == "BAJAJ_AUTO":
            source += "|" + BAJAJ
            amount, share, metric = 419247 * 10**5, "0.0882", "2026-06-25"
            note += " Exchange letter and report pp 1,65,147,155. On or around. March FII/FPI."
        elif code == "TCS":
            source += "|" + REPORTS + "TCS_Annual_Report_2025-26.pdf"
            amount, share, metric = 112161 * 10**6, "0.0966", "2026-07-19"
            note += " Annual report pp 34,36,95. March FPI. Gross and share known by later archive."
        yield event("INR", code, pay, known, "NSE " + code, source, note, amount=amount,
                    fraction=share, metric_known=metric)


def malaysia():
    # Dated AGM notices lodged with annual reports. Amounts are proposed
    # gross dividends, or for F&N issued shares times DPS, in ringgit.
    # The 2020 Apollo proposal was subsequently changed, so it is omitted.
    for company, part, known, pay, sen, gross in [
        ("2828_CIHLDG_2020", 1, "2020-09-29", "2020-11-12", "10", 16_200_000),
        ("2828_CIHLDG_2021", 1, "2021-09-28", "2021-11-11", "12", 19_440_000),
        ("2836_CARLSBG_2021", 3, "2022-03-16", "2022-05-12", "46", 140_600_000),
        ("2836_CARLSBG_2022", 3, "2023-03-16", "2023-05-18", "25", 76_400_000),
        ("2836_CARLSBG_2023", 4, "2024-03-22", "2024-06-21", "31", 94_800_000),
        ("2836_CARLSBG_2024", 3, "2025-03-28", "2025-07-04", "35", 107_000_000),
        ("3255_HEIM_2024", 2, "2025-04-08", "2025-07-23", "115", 347_412_700),
        ("3689_FN_2020", 2, "2020-12-21", "2021-02-05", "33", ""),
        ("3689_FN_2021", 2, "2021-12-17", "2022-02-09", "33", ""),
        ("3689_FN_2022", 2, "2022-12-19", "2023-02-10", "33", ""),
        ("3689_FN_2023", 2, "2023-12-19", "2024-02-06", "50", ""),
        ("3689_FN_2024", 2, "2024-12-17", "2025-02-10", "33", ""),
        ("5102_GCB_2020", 1, "2021-04-23", "2021-06-04", "1", ""),
        ("5102_GCB_2021", 1, "2022-04-28", "2022-06-10", "2", ""),
        ("5102_GCB_2024", 3, "2025-04-29", "2025-06-09", "1.5", ""),
        ("5533_OCB_2020", 1, "2021-04-28", "2021-07-30", "1.5", ""),
        ("5533_OCB_2023", 1, "2024-04-26", "2024-07-31", "1.5", 1_542_750),
        ("5533_OCB_2024", 1, "2025-04-25", "2025-07-31", "2", 2_057_000),
        ("6432_APOLLO_2021", 1, "2021-08-27", "2022-01-12", "25", 20_000_000),
        ("6432_APOLLO_2022", 1, "2022-08-26", "2023-01-11", "15", 12_000_000),
        ("6432_APOLLO_2023", 1, "2023-08-25", "2023-11-03", "15", 12_000_000),
        ("6432_APOLLO_2024", 1, "2024-08-28", "2024-11-07", "5", 4_000_000),
        ("7035_CCK_2020", 2, "2021-04-26", "2021-06-18", "2", ""),
        ("7035_CCK_2021", 2, "2022-04-27", "2022-06-20", "1.25", 7_883_985),
        ("7035_CCK_2022", 2, "2023-04-27", "2023-06-20", "3.5", 21_747_201),
        ("7035_CCK_2023", 2, "2024-04-30", "2024-06-19", "4.25", ""),
        ("7035_CCK_2024", 2, "2025-04-29", "2025-06-23", "3.5", 21_730_937),
    ]:
        number_id, code, _ = company.split("_")
        url = MY + f"12_validity/pdftotext_raw/{company}_AnnualReport_part{part}_official.txt"
        note = f"Dated AGM notice. Proposed final {sen} sen/share."
        if code == "FN":
            gross = units(number(sen) * 366778501 / 100)
            note += " Gross from 366,778,501 issued shares."
            if sen == "50":
                note += " Includes 17 sen special."
        yield event("MYR", code, pay, known, f"Bursa {number_id} {code}", url, note,
                    amount=gross, metric_known=known)
    yield event("MYR", "AEONCR", "2023-07-20", "2023-05-23", "Bursa AEON Credit",
                MY_ST + quote("AEON Credit Service (M) Berhad 2023.txt"),
                "Dated AGM notice. Proposed final 21 sen/share.")

    for path, code, known, pay, sen in [
        ("AJI_2024_05_02_3478d9763b", "AJI", "2024-05-02", "2024-05-30", "212"),
        ("CCK_2024_12_26_00743c7941", "CCK", "2024-12-26", "2025-01-22", "5"),
        ("APOLLO_2024_12_04_40774629ea", "APOLLO", "2024-12-04", "2024-12-31", "30"),
        ("APOLLO_2025_06_18_7483b10d6f", "APOLLO", "2025-06-18", "2025-07-23", "20"),
        ("PPB_2024_08_29_3b94579d0a", "PPB", "2024-08-29", "2024-09-26", "12"),
        ("PPB_2025_08_27_2d730571a9", "PPB", "2025-08-27", "2025-09-26", "12"),
        ("NESTLE_2025_07_24_54a8979c5a", "NESTLE", "2025-07-24", "2025-10-02", "70"),
        ("FFB_20251230_3E289088", "KMLOONG", "2025-12-30", "2026-02-10", "3"),
    ]:
        yield event("MYR", code, pay, known, "Bursa " + code,
                    MY + f"02_extracted_text/news/NEWS_{path}.txt",
                    f"Archived news quoting declared dividend of {sen} sen/share.")
    press = RAW + "mhdzulfitriii/news-scrap/25303ec50ee20f3ed0b72636070aaaec96aba7df/dataset.json"
    for article, code, known, pay, sen in [
        (814627, "CDB", "2026-08-14", "2026-09-29", "3.4"),
        (814627, "CARLSBG", "2026-08-14", "2026-11-12", "21"),
        (812739, "BAT", "2026-07-30", "2026-09-28", "5"),
        (811722, "ECOSHOP", "2026-07-23", "2026-08-27", "0.6"),
        (811722, "CTOS", "2026-07-23", "2026-08-28", "0.70"),
        (812374, "DUFU", "2026-07-28", "2026-09-18", "2"),
        (814147, "MRDIY", "2026-08-12", "2026-09-08", "1.3"),
        (814147, "SDG", "2026-08-12", "2026-11-04", "11.18"),
        (812545, "CHINTEK", "2026-07-30", "2026-08-28", "12"),
        (814479, "PHARMA", "2026-08-14", "2026-10-13", "0.48"),
        (814479, "KEYFIELD", "2026-08-14", "2026-09-21", "1.5"),
        (812201, "DXN", "2026-07-27", "2026-08-28", "0.6"),
    ]:
        yield event("MYR", code, pay, known, "Bursa " + code, press,
                    f"The Edge Malaysia article {article}. Dated component {sen} sen/share.")


def records(a):
    yield from malaysia()
    yield from extra_india()
    yield from india()
    yield from korean_release(a)
    yield from tanshin(a)
    yield from edinet(a)
