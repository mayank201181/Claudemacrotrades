"""India additional dated AGM schedules and retrospective payment entries."""
from urllib.parse import quote

from dividends import RAW, event, number, units
from dividends_records import IN

HISTORY = RAW + "knightofcookies/annual-report-analysis/6ad44b66bf64e773d04c8a6eb7a811f8524e57ba/cleaned/"
MRF = (RAW + "EstebanBraganza77/AnnualReportRAG/65c5f345b716146a393d6ed277dc81450352eb7e/"
       "data/anual_reports/MRF/Annual-Report-")
BAJAJ = (RAW + "kaushik-hadiya/financial-agentic-rag/37599309ecf111e6ee4623ff7e24f15e3effc872/"
         "docs/AR_29442_BAJAJ-AUTO_2025_2026_A_23800060_25062026131543.pdf")
NEWS = (RAW + "aarshrana007/Stock_Analysis/e3bd2e623adb5b0ca12519ceac791bb357ccda69/"
        "news_data/india_financial_news_")
REPORTS = (RAW + "Snehasis-Rath09/AI-Annual-Report/c5cde331b327c4a182672849f1f3d5cd8c0eba99/"
           "data/raw_reports/")


def fy25_starts():
    # Explicit first scheduled days. Ranges without a single named start,
    # deadlines ("by", "on or before") and relative formulas are excluded.
    # All amounts are INR, with unit conversion shown at source precision.
    for code, known, pay, dps, gross, shares, pct, category, pages in [
        ("ADANIENT", "05-29", "06-30", "1.30", 0, 1154180729, "11.71", "FII/FPI", "207,211,578"),
        ("ADANIPORTS", "05-30", "06-26", "7", 151210 * 10**5, 0, "13.43", "FII/FPI", "261,265,390,650"),
        ("ASIANPAINT", "06-03", "06-30", "20.55", 0, 959197790, "12.22", "FII", "96,101,145"),
        ("GRASIM", "07-21", "08-29", "10", 68061 * 10**5, 0, "13.45",
         "FII. Excludes GDRs. Gross approximate, pro rata for partly paid shares", "133,222,226"),
        ("HDFCBANK", "07-14", "08-11", "22", 1683489 * 10**5, 0, "41.81",
         "FII/FPI/foreign banks, excludes ADRs", "6,18,358,599"),
        ("HINDALCO", "07-28", "08-26", "5", 0, 2247226523, "28.12", "FII", "23,220,223"),
        ("HINDUNILVR", "05-29", "07-04", "24", 0, 2349591262, "10.62",
         "FPI, excludes Unilever group", "65,130,231"),
        ("ICICIBANK", "08-05", "09-03", "11", 0, 7121927830, "37.30", "FII/FPI", "133,159,162"),
        ("MARUTI", "08-05", "09-03", "135", 42444 * 10**6, 0, "",
         "Suzuki Motor Corp promoter only, 183246476 / 314402574 shares", "11,105,127"),
        ("TITAN", "06-27", "07-25", "11", 97656 * 10**5, 0, "17.81", "FII/OCB", "123,189,191"),
        ("TRENT", "06-11", "07-07", "5", 17774 * 10**5, 0, "19.66",
         "Foreign corporate only", "119,120,155"),
        ("ULTRACEMCO", "07-28", "08-20", "77.50", 228375 * 10**5, 0, "15.17",
         "FPI", "110,145–146"),
    ]:
        released = "2025-" + known
        source = IN + code + "_FY25.pdf"
        note = (f"Exchange letter p 1. Final INR {dps}/share. Scheduled start (on or after). "
                f"March 2025 {category}. PDF pp {pages}.")
        if not gross:
            gross = units(shares * number(dps))
            note += f" March shares {shares} × DPS."
        ratio = str(number(pct) / 100) if pct else f"{number(183246476) / 314402574:.10f}"
        yield event("INR", code, "2025-" + pay, released, "NSE " + code,
                    source, note, amount=gross, fraction=ratio, metric_known=released)


def past(name, year):
    folder = "" if name == "HDFC" else f"2014-2018/{name}/"
    return HISTORY + quote(f"{folder}{name}_{year}.txt")


def meetings():
    # Each AGM pack prints the payment date or scheduled start. Use the AGM
    # itself only as an upper bound on publication. The next report confirms
    # that the same meeting was held. It supplies no amount or ownership input.
    # Share counts and institutional holdings below are the then available
    # March figures. Dollar equivalents are deliberately not calculated here.
    for code, company, rows in [
        ("HINDUNILVR", "HUL", [
            (2014, "06-30", "07-04", "7.50", 2162696292, 304939962),
            (2015, "06-29", "07-03", "9", 2163464851, 324791190),
            (2016, "06-30", "07-05", "9.50", 2163936971, 307197989),
            (2017, "06-30", "07-05", "10", 2164349639, 287042963),
        ]),
        ("ITC", "ITC", [
            (2014, "07-30", "07-31", "6", 7953182950, 1532106319),
            (2015, "07-31", "08-03", "6.25", 8015519541, 1660641784),
            (2016, "07-22", "07-25", "8.50", 8047206991, 1645268125),
            (2017, "07-28", "07-31", "4.75", 12147383071, 2433789792),
        ]),
        ("INFY", "Infosys", [
            (2014, "06-14", "06-16", "43", 574236166, 241768875),
            (2015, "06-22", "06-24", "29.50", 1148472332, 435979762 + 58637491),
            (2016, "06-18", "06-20", "14.25", 2296944664, 520192213 + 404052549),
            (2017, "06-24", "06-27", "14.75", 2296944664, 879913689),
        ]),
        ("TCS", "TCS", [
            (2014, "06-27", "07-04", "20", 1958727979, 315454993),
            (2015, "06-30", "07-07", "24", 1958727979, 292590035 + 39280903),
            (2016, "06-17", "06-24", "27", 1970427941, 200246839 + 131330700),
            (2017, "06-16", "06-23", "27.50", 1970427941, 35648888 + 297284243),
        ]),
        ("WIPRO", "Wipro", [
            (2014, "07-23", "07-31", "5", 2466317273, 249751355),
            (2015, "07-22", "07-31", "7", 2469043038, 264482812),
            (2016, "07-18", "07-22", "1", 2470713290, 270144642),
        ]),
        ("HDFCBANK", "HDFC", [
            (2022, "07-16", "07-18", "15.50", 5545540976, 1608881315),
            (2023, "08-11", "08-14", "19", 5579742786, 1467312437),
        ]),
        ("TATAMOTORS", "Tata Motors", [
            (2014, "07-31", "08-01", "", 0, 0),
            (2016, "08-09", "08-11", "", 0, 0),
        ]),
    ]:
        for year, agm, pay, dps, issued, institutional in rows:
            meeting = f"{year}-{agm}"
            note = ("AGM pack gives payment start. AGM as publication bound, "
                    "later report confirms meeting.")
            gross = ratio = ""
            if issued:
                gross = units(number(dps) * issued)
                ratio = f"{number(institutional) / issued:.10f}"
                note += (f" Final INR {dps} × March shares {issued}. "
                         f"March FII/FPI {institutional}, excludes foreign promoters.")
            if code == "ITC" and year == 2016:
                note += " Includes INR 2 special."
            if code == "INFY" and year == 2015:
                note += " Pre-bonus shares and DPS."
            if company == "Tata Motors":
                note += " Ordinary and A shares. Different rates."
            yield event("INR", code, f"{year}-{pay}", meeting, "NSE " + code,
                        past(company, year), note, amount=gross, fraction=ratio,
                        metric_known=meeting, known_source=past(company, year + 1))


def mrf():
    # Dates, rates, share totals and pages read from consecutive MRF annual reports.
    for year, first, second, final, agm, dps, fpi, calendar, capital, proof in [
        (2017, "11-18", "02-23", "08-11", "08-04", 54, 457366, 48, 28, 47),
        (2018, "11-30", "02-23", "08-17", "08-09", 54, 345775, 48, 27, 52),
        (2019, "11-28", "02-25", "08-16", "08-09", 54, 264309, 53, 29, 47),
        (2020, "11-29", "03-03", "10-16", "09-24", 94, 222450, 49, 26, 41),
        (2021, "12-01", "03-03", "09-02", "08-12", 94, 0, 42, 43, 47),
        (2022, "12-03", "03-04", "08-25", "08-04", 144, 0, 48, 50, 45),
        (2023, "12-02", "03-06", "08-21", "07-27", 169, 0, 47, 49, 55),
        (2024, "11-30", "03-04", "08-23", "", 194, 0, 56, 58, 0),
    ]:
        url = MRF + str(year) + ".pdf"
        upper = f"{year}-{agm}" if agm else "2025-07-09"
        for pay in (f"{year-1}-{first}", f"{year}-{second}"):
            yield event("INR", "MRF", pay, upper, "NSE MRF", url,
                        f"Annual report PDF p {calendar}. Interim INR 3/share, retrospective.")
        note = (f"Annual report PDF pp {calendar},{capital}. "
                f"Final INR {dps} × March shares 4241143.")
        if proof:
            note += f" AGM as publication bound. Next report p {proof} confirms meeting."
        if fpi:
            note += f" March FIIs {fpi}."
        yield event("INR", "MRF", f"{year}-{final}", upper, "NSE MRF", url,
                    note, amount=dps * 4241143, fraction=f"{number(fpi)/4241143:.10f}" if fpi else "",
                    known_source=MRF + str(year + 1) + ".pdf" if proof else "", metric_known=upper)


def retrospective():
    for company, code, pays in [
        ("Coal India", "COALINDIA", ["2014-01-25", "2015-03-10"]),
        ("HUL", "HINDUNILVR", ["2013-11-15", "2014-11-14", "2015-11-02", "2016-11-15", "2017-11-14"]),
    ]:
        for pay in pays:
            year = int(pay[:4]) + int(pay[5:7] == "11")
            yield event("INR", code, pay, "2025-03-26", "NSE " + code, past(company, year),
                        "Interim paid per annual report. Date known by archive only.")
    yield event("INR", "INFY", "2025-10-27", "2026-04-24", "NSE INFY", NEWS + "2026-04-24.csv",
                "Economic Times retrospective. Interim INR 23/share.")
    # Explicit scheduled starts with no evidence of the public date before
    # payment. Keep them for the coverage audit, outside the predictive set.
    for code, company, pay in [
        ("ONGC", "ONGC", "2014-09-19"), ("ONGC", "ONGC", "2015-09-15"),
        ("HINDUNILVR", "HUL", "2018-07-04"), ("ITC", "ITC", "2018-07-31"),
        ("INFY", "Infosys", "2018-06-26"), ("TCS", "TCS", "2018-06-19"),
    ]:
        yield event("INR", code, pay, "2025-03-26", "NSE " + code, past(company, int(pay[:4])),
                    "Scheduled payment start per annual report. Date known by archive only.")
    for code, pay, pdf, pages, gross in [
        ("WIPRO", "2025-08-08", "wipro-annual-report-2025-26.pdf", "100", 524139 * 10**5),
        ("WIPRO", "2026-02-09", "wipro-annual-report-2025-26.pdf", "100", 629232 * 10**5),
        ("HINDUNILVR", "2026-07-03", "Hindustan-unilever-annual-report-2025-26.pdf", "51", ""),
        ("ASIANPAINT", "2026-07-13", "asianpaints-Annual-Report-2025-26.pdf", "103,108", ""),
        ("INFY", "2026-06-25", "infosys-ar-26.pdf", "38,122,323,381", 10117 * 10**7),
    ]:
        note = f"Annual report PDF pp {pages}. Known by archive only. "
        if code == "WIPRO":
            note += "Reported net cash outflow."
        elif code == "INFY":
            note += "Final INR 25/share. Proposed gross less treasury. FPI share at March 2026."
        else:
            note += "Scheduled start (on or after)."
        yield event("INR", code, pay, "2026-07-19", "NSE " + code, REPORTS + pdf, note,
                    amount=gross, fraction="0.2631" if code == "INFY" else "",
                    basis="none" if code == "WIPRO" else "", metric_known="2026-07-19")


def additional():
    yield from fy25_starts()
    yield from meetings()
    yield from mrf()
    yield from retrospective()
    yield event("INR", "HDFCBANK", "2024-08-12", "2024-08-09", "NSE HDFCBANK",
                past("HDFC", 2024), "AGM pack states start on or after Aug 12. FY25 report "
                "pp 2,12 confirms AGM. Final INR 19.50/share. March FII/FPI/foreign banks.",
                amount=1481398 * 10**5, fraction="0.4136", metric_known="2024-08-09",
                known_source=IN + "HDFCBANK_FY25.pdf")
