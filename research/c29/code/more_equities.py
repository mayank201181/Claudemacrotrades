"""Dated supplements. Structured terms checked against the pinned public disclosure digests."""

from datetime import date
from io import BytesIO
import json
import re

import exchange_calendars as xc
import pandas as pd

from anchors import FIELDS, GIT, UNTIL, row
from equity_events import EXTRA, equity, EXPIRY, exchange_date
from providers import OUT, get

US = (
    GIT
    + "closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/i2_ipo_allocation/i2_lockup_schedule.csv"
)
IDREV = "f855c65b90f921d910fe672d884bb5237dce19b6"
TREE = "https://api.github.com/repos/komunika-mi/the-signal/git/trees/" + IDREV + "?recursive=1"
IDX = GIT + "komunika-mi/the-signal/" + IDREV + "/"
CBOE = "https://cdn.cboe.com/resources/spx/spx-fact-sheet.pdf"
RULE = "https://cdn.cboe.com/resources/regulation/rule_book/C1_Exchange_Rule_Book.pdf"
CBOE26 = "https://cdn.cboe.com/resources/options/Cboe2026OPTIONSCalendar.pdf"


def indonesian():
    # Pinned tree index, code, public by, start, end, cash budget (IDR mn), disclosed maximum shares.
    terms = [
        (0, "AALI", "1202", "1203", "0228", 400000, None),
        (1, "AMMN", "1022", "1022", "0122", 1000000, None),
        (11, "BBRI", "1022", "1022", "0121", 1000000, None),
        (14, "BREN", "1210", "1210", "0228", 2000000, None),
        (16, "BRIS", "1026", "1027", "0126", 500000, None),
        (17, "BRPT", "1019", "1019", "1231", 1000000, None),
        (26, "CBDK", "1127", "1130", "0228", 150000, None),
        (27, "CDIA", "1123", "1123", "0222", 1000000, 4000000000),
        (29, "ELSA", "1119", "1120", "0219", 84500, None),
        (30, "ERAA", "1208", "1209", "0308", 150000, None),
        (31, "EXCL", "1120", "1123", "0222", 1000000, None),
        (33, "GPRA", "1204", "1123", "0223", 40000, 333333333),
        (34, "MTEL", "1130", "1130", "0226", 500000, None),
        (36, "SCPI", "1211", "1214", "0112", 4370, 43664),
        (41, "CUAN", "1019", "1019", "1231", 500000, None),
        (42, "DSSA", "1019", "1019", "0118", 1000000, None),
        (49, "IGAR", "1211", "1210", "0203", 186800, 155658180),
        (55, "ICBP", "1023", "1026", "1231", 750000, None),
        (58, "INDF", "1023", "1026", "1231", 750000, None),
        (59, "ISSP", "1105", "1105", "0205", 150000, 250000000),
        (60, "ITMG", "1104", "1105", "0204", 2310000, None),
        (61, "JATI", "1109", "1110", "0209", 3377.6886, 28147405),
        (66, "LSIP", "1023", "1026", "1231", 750000, None),
        (68, "MBSS", "1021", "1022", "1231", 200000, 42169641),
        (73, "NFCX", "1110", "1109", "0208", 86975, 49000000),
        (74, "PBSA", "1123", "1020", "0119", 100000, None),
        (89, "PSKT", "1026", "1027", "0126", 5000, None),
        (93, "TBIG", "1030", "1102", "0129", 106000, 52800000),
        (105, "TRIS", "1102", "1103", "0202", None, 62000000),
        (106, "UNTR", "1001", "1001", "1231", 2000000, None),
    ]
    paths = [
        i["path"]
        for i in json.loads(get(TREE))["tree"]
        if i["path"].startswith("berita/")
        and any(word in i["path"] for word in ("buyback", "pembelian-kembali", "lock-up"))
    ]
    assert len(paths) == 109

    def full(mmdd):
        return date(2026 if int(mmdd[:2]) > 3 else 2027, int(mmdd[:2]), int(mmdd[2:])).isoformat()

    for number, ticker, known, start, end, budget, shares in terms:
        url = IDX + paths[number]
        extra = {73: 72, 93: 92}
        if number in extra:
            url += "|" + IDX + paths[extra[number]]
        for doc in url.split("|"):
            assert ticker in get(doc).decode()
        start, end, known = map(full, (start, end, known))
        cash = round(budget * 1e6) if budget else ""
        edges = [("buyback_start", 1, start), ("buyback_end", -1, end)]
        if ticker in ("IGAR", "SCPI"):
            edges.append(("buyback_payment", 1, "2027-02-15" if ticker == "IGAR" else "2027-01-19"))
        for kind, sign, d in edges:
            cal = ""
            if kind in ("buyback_start", "buyback_end") and ticker not in ("IGAR", "SCPI"):
                d, cal = exchange_date(d, "IDR", kind.split("_")[1])
            if d > UNTIL.isoformat():
                continue
            yield row(
                kind,
                "IDR",
                sign,
                d,
                ticker + " | IDX",
                url + ("|" + cal if cal else ""),
                "Dated IDX disclosure digest. Full cap, repeated at edges. Exchange-day proxy except tenders. No execution assumption."
                + (" Tender payment conditional on uptake." if kind == "buyback_payment" else "")
                + (
                    " October 30 to January 29 programme. November 2 execution date per original notice."
                    if ticker == "TBIG"
                    else ""
                ),
                known=known,
                how="by",
                metric_known=known,
                market=ticker + ".JK",
                asset="equity",
                family="equity",
                scale_basis="gross",
                amount=shares or cash,
                unit="shares" if shares else "IDR",
                gross_limit=cash,
                amount_type="shares authorised" if shares else "cash budget",
                programme_start=start,
                programme_end=end,
                flow_status="announced window",
            )


def us_unlocks():
    # Quote- or filing-level quantities only. No inference based on the IPO size.
    quantity = {
        1: 319000000,
        2: 319000000,
        3: 59100000,
        4: 328400000,
        5: 328400000,
        6: 328400000,
        16: 711075500,
        17: 200000,
        18: 400000,
        19: 171100000,
        22: 205005185,
        24: 318510767,
    }
    for i, x in pd.read_csv(BytesIO(get(US)), dtype=str).iterrows():
        d = x.expiry_date
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", d) or d > UNTIL.isoformat():
            continue
        # The embedded 14 September vintage is a bound on availability, not an exact announcement.
        kind = (
            "issue_restriction"
            if i == 27
            else "lock_conditional"
            if i in (8, 17, 18, 19, 24)
            else "lock_end"
        )
        yield equity(
            kind,
            "USD",
            x.ticker,
            -1 if i != 27 else 0,
            d,
            x.issuer,
            US,
            "SEC prospectus compilation. " + x.tranche.replace(";", ",")[:140] + ". "
            "Quoted maximum or approximation. Earlier waivers possible.",
            event_id=f"us_lock_{x.ticker}_{i}",
            known="2026-09-14",
            how="by",
            amount=quantity.get(i, ""),
            metric_known="2026-09-14",
            filing=x.accession_number,
            amount_type="eligible shares",
            flow_status="prospectus schedule",
        )


def spx_calendar():
    get(CBOE)
    get(CBOE26)
    get(RULE)
    q = pd.read_csv(BytesIO(get(EXPIRY)))
    monthly = set(q.loc[q.type == "monthly_options_last_trading_day", "date"])
    schedule = xc.get_calendar("XNYS", start="2025-12-01", end="2027-03-31")
    for day in schedule.sessions_in_range("2026-01-01", UNTIL.isoformat()):
        if day.date().isoformat() in monthly:
            continue
        last = schedule.next_session(day).month != day.month
        kind = "spx_eom" if last else "spx_weekly"
        yield equity(
            kind,
            "USD",
            "SPX",
            0,
            day,
            "SPXW | " + ("month-end" if last else "eligible weekday"),
            CBOE + "|" + RULE + ("|" + CBOE26 if day.year == 2026 else ""),
            "Cboe 4.13(e) and SPX product sheet. Eligible PM settlement session. "
            "Listings, dealer sign and open interest unverified. Calendar only.",
            flow_status="eligible session",
        )


def save():
    data = pd.DataFrame([r for f in (us_unlocks, indonesian, spx_calendar) for r in f()])
    assert data.event_id.is_unique
    data.reindex(columns=FIELDS + EXTRA).sort_values(["date", "event_id"]).to_csv(
        OUT / "sources/equities_extra.csv", index=False
    )
    print(data.groupby("kind").size())


if __name__ == "__main__":
    save()
    import providers as inputs

    inputs.receipts().to_csv(inputs.WORK / "more_equities_receipts.csv", index=False)
