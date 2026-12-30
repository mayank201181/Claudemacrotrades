"""Index changes and dated supplemental notices. All reporter archives are public, pinned and secondary.

The external document locator is a citation copied from a public index. Fetches here
are solely from the allowed hosts. Release and cash dates are distinct.
"""

from __future__ import annotations

from io import BytesIO
import json
import re

import exchange_calendars as xc
import pandas as pd

import providers as p
from anchors import GIT, row, FIELDS

SP = GIT + "fja05680/sp500/6dbde3d1160add8a45ce407d226929854229f8c9/inputs/"
NEWS = GIT + "arvinkil2/news/3b72ac32995181c6a65e573cadfae8b6b590ef30/content/stories/"
FEED = (
    GIT
    + "sanderdayan1982/g8-radar-news/8788d02321bb5e85b74d0011c74446bec8a3e64a/public/data/radar_news_full.json"
)
PLAN = "https://www.bis.org/speeches/20261020-economic-activity-prices-and-monetary-policy-japan.pdf"
SCHEDULE = "2026-12-25-boj-jgb-purchases-fall-2-1-trillion-january-march"
YANKEE = "2026-12-11-fed-restarts-reserve-management-buying-10-billion"
EXTRA = (
    "programme_start programme_end amount_type flow_status effective_open filing review_id ticker "
    "announcement release_utc"
).split()
SEEN = p.CUTOFF[:10]


def story(key, phrase):
    source = NEWS + key + ".md"
    text = p.get(source).decode()
    assert key[:10] <= SEEN and phrase in text, key
    return source


def spx():
    url = SP + "sp500_changes.csv"
    changes = pd.read_csv(BytesIO(p.get(url)), dtype=str, keep_default_na=False)
    assert b"first trading day" in p.get(SP + "README.md")
    sessions = xc.get_calendar("XNYS", start="1999-12-01", end="2027-03-31").sessions
    for x in changes.itertuples():
        if not "2000-01-01" <= x.date <= "2027-02-27":
            continue
        assert x.action in ("add", "remove")
        date = pd.Timestamp(x.date)
        ix = sessions.searchsorted(date)
        close = sessions[ix - 1].date().isoformat()
        known = ""
        # These two SP news archive formats carry the publication date.
        # Do not date documents by the merger itself or their accession year.
        stamp = re.search(r"^https?://press\.spglobal\.com/(\d{4}-\d\d-\d\d)-", x.source)
        folder = re.search(
            r"^https?://www\.(?:spglobal|spindices)\.com/.*?/announcements/(\d{8})-", x.source
        )
        if stamp:
            known = stamp[1]
        elif folder:
            known = pd.to_datetime(folder[1], format="%Y%m%d").date().isoformat()
        if known and (known > SEEN or abs((date - pd.Timestamp(known)).days) > 90):
            known = ""
        rename = x.reason == "rename"
        ticker = x.ticker.replace(".", "-")
        if ticker in set(p.TICK) | set(p.FX) | {"COP", "BKX", "KOSDAQ", "SENSEX", "IXIC"}:
            ticker = "stock_" + ticker
        side = 0 if rename else (1 if x.action == "add" else -1)
        yield row(
            "index_rename" if rename else "index_constituent",
            "USD",
            side,
            close,
            "S&P 500 | " + x.action + " | " + x.company,
            url,
            "Prior XNYS close for effective open. "
            + x.reason
            + ". Symbol as then traded, possible reuse. "
            "Notice dates read only from dated S&P press locators in public history.",
            asset="equity",
            family="index",
            market=ticker,
            how="by" if known else "unknown",
            known=known,
            known_source=url if known else "",
            filing=x.source,
            event_id=f"sp500_{x.date}_{x.action}_{x.ticker}",
            ticker=x.ticker,
            review_id="sp500_" + x.date,
            effective_open=x.date,
        )


def purchases():
    from bs4 import BeautifulSoup

    mof = "https://www.mof.go.jp/english/policy/jgbs/topics/press_release/20261224-01e.htm"
    publication = " ".join(BeautifulSoup(p.get(mof), "lxml").stripped_strings)
    assert "January 2027 Approximately 15 billion yen February 2027 Not be implemented" in publication
    yield row(
        "bond_buyback_month",
        "JPY",
        1,
        "2027-01-01",
        "MOF | January indexed JGB buyback plan",
        mof,
        "January envelope only. No day of operation in this release. February explicitly skipped.",
        family="bonds",
        asset="bond",
        market="JP10Y_IL",
        known="2026-12-24",
        how="exact",
        known_source=mof,
        amount=15_000_000_000,
        unit="JPY",
        metric_known="2026-12-24",
        programme_start="2027-01-01",
        programme_end="2027-01-31",
        amount_type="approximate monthly total",
        flow_status="month label, no execution day",
    )
    feed = json.loads(p.get(FEED))
    news = next(x for x in feed["items"] if x["url"].endswith("mpr261225a.pdf"))
    assert news["published_at"] == "2026-12-25T08:00:00.000Z"
    dec = story(SCHEDULE, "January 14 and 20")
    assert p.get(PLAN).startswith(b"%PDF")
    q4 = story("2026-10-30-boj-jgb-purchase-schedule-dollar-operations", "2,300 billion yen")
    known = "2026-12-25"

    def op(kind, day, market, quantity, desc, **kw):
        return row(
            kind,
            "JPY",
            1 if quantity else 0,
            day,
            "BoJ | " + desc,
            dec + "|" + FEED + "|" + PLAN,
            "Quarterly schedule, sizes approximate and revisable. Archived report and dated BoJ feed. "
            "Koeda chart 19 corroborates the monthly total.",
            family="bonds",
            asset="bond",
            known=known,
            how="exact",
            known_source=FEED,
            filing=news["url"],
            release_utc=news["published_at"],
            market=market,
            amount=quantity * 10**9 if quantity else "",
            unit="JPY",
            metric_known=known,
            **kw,
        )

    for day in ("2027-01-14", "2027-01-20"):
        yield op(
            "cb_buy",
            day,
            "JP2Y",
            295,
            "over 1 to 3 years",
            amount_type="approximate offer",
            scale_basis="estimate",
        )
    yield op(
        "cb_buy",
        "2027-01-27",
        "JP10Y_IL",
        30,
        "inflation indexed",
        amount_type="approximate offer",
        scale_basis="estimate",
    )
    yield op("cb_schedule", "2027-01-29", "JP10Y", 0, "February timetable due")
    yield row(
        "cb_schedule",
        "JPY",
        0,
        known,
        "BoJ | Jan–Mar 2027 schedule released",
        FEED,
        "08:00 UTC release. Seven January buckets. February operations await 29 January notice.",
        family="bonds",
        asset="bond",
        known=known,
        how="exact",
        market="JP10Y",
        known_source=FEED,
        filing=news["url"],
        release_utc=news["published_at"],
    )
    # Month labels, explicitly distinct from tender days. Do not manufacture
    # individual dates for the other five buckets or count both as purchases.
    for period in pd.period_range("2026-10", "2027-02", freq="M"):
        jan = period.year == 2027
        start = str(period.start_time.date())
        by = known if jan else "2026-10-30"
        yield row(
            "cb_purchase_month",
            "JPY",
            1,
            start,
            "BoJ | monthly JGB plan " + str(period),
            (dec + "|" + FEED if jan else q4) + "|" + PLAN,
            (
                "January total includes the individually dated lines. JPY bn by ascending tenor through 1y, "
                "3y, 5y, 10y, 25y, longer and indexed: 100, 590, 530, 550, 150, 150, 30."
                if str(period) == "2027-01"
                else "Monthly plan per Koeda chart 19. No daily allocations inferred."
            ),
            family="bonds",
            asset="bond",
            amount=(2100 if jan else 2300) * 10**9,
            unit="JPY",
            market="JP10Y",
            how="by",
            known=by,
            metric_known=by,
            programme_start=start,
            programme_end=str(period.end_time.date()),
            amount_type="approximate monthly total",
            flow_status="month label, no execution day",
        )
    fed = story(YANKEE, "December 14 to January 14")
    for leg, q in [("reserve management", 10_000_000_000), ("reinvestment", 12_400_000_000)]:
        for when, dt in [("start", "2026-12-14"), ("end", "2027-01-14")]:
            yield row(
                "cb_window_" + when,
                "USD",
                1,
                dt,
                "NY Fed | " + leg,
                fed,
                "Approximate purchases over the entire period. No assertion of a trade on the boundary. "
                "13-week bill is a comparator only.",
                asset="bond",
                family="bonds",
                known="2026-12-11",
                how="by",
                market="US13W",
                amount=q,
                unit="USD",
                metric_known="2026-12-11",
                event_id="fed_" + leg.split()[0] + "_" + when,
                programme_start="2026-12-14",
                programme_end="2027-01-14",
                amount_type="monthly plan",
                flow_status="window",
            )
    source = story("2026-11-26-ghana-completes-first-ddep-bond-buyback", "GH¢12.60 billion")
    for day, kind, amt in [
        ("23", "bond_tender", 28_580_000_000),
        ("25", "bond_buyback", 12_600_000_000),
        ("26", "bond_buyback_settlement", 12_600_000_000),
    ]:
        yield row(
            kind,
            "GHS",
            1,
            "2026-11-" + day,
            "Ghana | DDEP February 2027",
            source,
            "First invitation ceiling then face taken. Settlement excludes accrued interest.",
            asset="bond",
            family="bonds",
            market="GH_DDEP",
            amount=amt,
            unit="GHS",
            known="2026-11-26",
            how="post",
            metric_known="2026-11-26",
            programme_start="2026-11-23",
            programme_end="2026-11-25",
        )


def stock_changes():
    ndx = story("2026-12-11-nasdaq-100-reconstitution-anthropic-coreweave", "Nasdaq: MDLN")
    fast = story("2026-12-03-anthropic-join-nasdaq-100-december-21", "December 21")
    exit3 = story("2026-11-11-msci-drops-strategy-global-indexes-december", "Yellow Cake")
    jakarta = story("2026-11-11-msci-removes-two-indonesian-stocks-global-standard", "November 30")
    for label, close, opening, members, ref, by in [
        (
            "Nasdaq 100",
            "2026-12-18",
            "2026-12-21",
            "ANT GM HLT KMB MDLN -ALNY -CRWV -DXCM -MCHP -ODFL",
            ndx,
            "2026-12-11",
        ),
        (
            "MSCI Global Standard",
            "2026-11-30",
            "2026-12-01",
            "-MSTR -3350.T -YCA.L",
            exit3,
            "2026-11-11",
        ),
        ("MSCI Global Standard", "2026-11-30", "2026-12-01", "-BRPT.JK -BRMS.JK", jakarta, "2026-11-11"),
    ]:
        for member in members.split():
            m = member.lstrip("-")
            src = fast + "|" + ndx if m == "ANT" else ref
            date = "2026-12-03" if m == "ANT" else by
            ccy = {"T": "JPY", "JK": "IDR", "L": "GBP"}.get(m.split(".")[-1], "USD")
            yield row(
                "index_constituent",
                ccy,
                -1 if member.startswith("-") else 1,
                close,
                label + " | " + m,
                src,
                "Rebalance close. BRMS demoted to Small Cap. No flow inferred from AUM.",
                asset="equity",
                family="index",
                market=m,
                known=date,
                how="by",
                known_source=src,
                effective_open=opening,
                ticker=m,
                review_id=label + "_" + close,
            )
    d = "2026-10-15"
    yield row(
        "index_pause",
        "TRY",
        0,
        d,
        "MSCI | Turkey freeze",
        story(d + "-msci-freezes-turkey-index-changes", "Turkey"),
        "Effective immediately. Index restriction only.",
        family="index",
        asset="equity",
        market="XU100",
        known=d,
        how="by",
    )


def issuers():
    # These are dated approvals, not dates chosen by estimating daily execution.
    for name, m, release, day, q, u, suffix in [
        ("Shell", "SHEL.L", "10-29", "10-29", 5000, "USD", "shell-q3-buyback-record-refining-margin"),
        ("AppLovin", "APP", "11-05", "11-04", 3200, "USD", "applovin-revenue-jumps-55-percent-buyback"),
        (
            "Lam Research",
            "LRCX",
            "11-05",
            "11-05",
            25000,
            "USD",
            "lam-research-25-billion-buyback-authorization",
        ),
        ("Airbnb", "ABNB", "11-06", "11-06", 12000, "USD", "airbnb-revenue-jumps-19-percent-buyback"),
        ("Airbus", "AIR.PA", "11-09", "07-21", 5000, "EUR", "airbus-starts-five-billion-euro-buyback"),
        (
            "Steel Dynamics",
            "STLD",
            "11-10",
            "11-09",
            3000,
            "USD",
            "steel-dynamics-3-billion-repurchase-authorization",
        ),
        (
            "POSCO",
            "005490.KS",
            "12-01",
            "12-01",
            250000,
            "KRW",
            "posco-holdings-250-billion-won-buyback-cancellation",
        ),
        (
            "Eli Lilly",
            "LLY",
            "12-07",
            "12-07",
            30000,
            "USD",
            "lilly-30-billion-buyback-dividend-increase",
        ),
        (
            "Academy Sports",
            "ASO",
            "12-08",
            "12-08",
            1000,
            "USD",
            "academy-sports-raises-guidance-buyback",
        ),
    ]:
        link = story("2026-" + release + "-" + suffix, name.split()[0])
        yield row(
            "buyback_authority",
            "GBP" if m == "SHEL.L" else u,
            0,
            "2026-" + day,
            name + " | authorisation",
            link,
            "Approval, announcement or dated report. Gross mandate. No dated trading instruction.",
            asset="equity",
            market=m,
            family="equities",
            known="2026-" + release,
            how="post",
            amount=q * 10**6,
            unit=u,
            metric_known="2026-" + release,
            amount_type="programme authorisation",
        )
    link = story("2026-11-09-airbus-starts-five-billion-euro-buyback", "800 million euros")
    for k, d, side in [("start", "2026-11-09", 1), ("end", "2026-12-23", -1)]:
        yield row(
            "buyback_" + k,
            "EUR",
            side,
            d,
            "Airbus | first tranche",
            link,
            "Inside the larger EUR 5bn mandate. Maximum for full tranche.",
            asset="equity",
            family="equities",
            market="AIR.PA",
            known="2026-11-09",
            how="exact",
            amount=800_000_000,
            unit="EUR",
            metric_known="2026-11-09",
            scale_basis="gross",
            amount_type="tranche limit",
            programme_start="2026-11-09",
            programme_end="2026-12-23",
        )
    link = story("2026-12-02-suncor-2027-guidance-12-billion-buybacks", "$1 billion per month")
    for d, end in [("2027-01-01", "2027-01-31"), ("2027-02-01", "2027-02-28")]:
        yield row(
            "buyback_month",
            "CAD",
            1,
            d,
            "Suncor | monthly plan",
            link,
            "Monthly guidance per 6-K, accession 0001104659-26-133868. CAD 12bn annual. "
            "TSX volume comparator only. Includes no assumption of an order on the first.",
            family="equities",
            asset="equity",
            market="SU.TO",
            amount=1_000_000_000,
            unit="CAD",
            known="2026-12-02",
            how="by",
            metric_known="2026-12-02",
            programme_start=d,
            programme_end=end,
            amount_type="monthly guidance",
            flow_status="month label, no execution day",
        )
    link = story("2026-12-09-micron-jumps-11-percent-buyback-restriction-expires", "December 9")
    yield row(
        "blackout_end",
        "USD",
        1,
        "2026-12-09",
        "Micron | CHIPS restriction expires",
        link,
        "Large repurchases permitted, timing evidenced by retrospective account. Ceiling at October 8.",
        known="2026-12-09",
        how="post",
        family="equities",
        asset="equity",
        market="MU",
        amount=35_160_000_000,
        unit="USD",
        metric_known="2026-12-09",
        amount_type="authorised limit",
    )
    for m, label, d, by, amt, u, suffix, note in [
        (
            "SANA",
            "Sana",
            "10-15",
            "10-16",
            25_000_000,
            "USD",
            "sana-atm-offering-25m",
            "ATM prospectus ceiling",
        ),
        (
            "META",
            "Meta",
            "10-28",
            "10-26",
            40_000_000,
            "shares",
            "meta-35bn-equity-offerings-ai",
            "Forward sale final terms",
        ),
        (
            "PEPG",
            "PepGen",
            "11-10",
            "11-10",
            125_000_000,
            "USD",
            "pepgen-dm1-data-125-million-offering",
            "Shares and warrants",
        ),
        (
            "KYMR",
            "Kymera",
            "11-23",
            "11-25",
            11_638_000,
            "shares",
            "kymera-prices-175-billion-upsized-offering",
            "Pricing",
        ),
        (
            "CRWV",
            "CoreWeave",
            "12-07",
            "12-07",
            7_000_000,
            "shares",
            "coreweave-3-billion-share-warrant-offering",
            "Common only, plus 43m pre-funded warrants",
        ),
        (
            "GRAL",
            "GRAIL",
            "12-22",
            "12-24",
            3_325_149,
            "shares",
            "grail-closes-402-million-offering-galleri",
            "Close reported, common only, including shoe",
        ),
    ]:
        link = story("2026-" + by + "-" + suffix, label)
        by = "2026-" + max(d, by)
        yield row(
            "share_settlement" if m == "GRAL" else "share_sale",
            "USD",
            -1,
            "2026-" + d,
            label + " | public sale",
            link,
            note,
            known=by,
            how="post",
            asset="equity",
            family="equities",
            amount=amt,
            unit=u,
            market=m,
            metric_known=by,
            amount_type=note,
        )
        if m == "META":
            yield row(
                "share_sale",
                "USD",
                0,
                "2026-10-28",
                "Meta | mandatory convertible preferred",
                link,
                "Distinct from common. No preferred turnover denominator.",
                asset="equity",
                family="equities",
                market="META_PREF",
                amount=250_000_000,
                unit="depositary shares",
                known=by,
                how="post",
                metric_known=by,
            )
        if m in ("CRWV", "KYMR"):
            dt = "2026-12-09" if m == "CRWV" else "2026-11-25"
            yield row(
                "share_settlement",
                "USD",
                0,
                dt,
                label + " | offering settlement",
                link,
                "Same shares as pricing. No additional order assumed.",
                known=by,
                how="by",
                asset="equity",
                family="equities",
                amount=amt,
                unit=u,
                market=m,
                metric_known=by,
                flow_status="confirmed" if m == "CRWV" else "expected",
                amount_type=note,
            )


def oil():
    for d, by, m, q, suffix, desc in [
        (
            "10-07",
            "10-08",
            "HO",
            10_000_000,
            "france-diesel-reserve-release",
            "France diesel release over three months. Heating oil proxy",
        ),
        (
            "10-10",
            "10-11",
            "WTI",
            4_000_000,
            "us-spr-emergency-crude-exchange",
            "US emergency exchange ceiling. Single secondary source",
        ),
        (
            "10-23",
            "10-23",
            "WTI",
            400_000,
            "doe-spr-exchange-phillips66-lake-charles",
            "US Phillips 66 exchange approval",
        ),
    ]:
        ref = story("2026-" + by + "-" + suffix, "barrels")
        yield row(
            "reserve_authority",
            "USD",
            -1,
            "2026-" + d,
            desc,
            ref,
            "Public statement. No dated delivery. May cover an award listed separately.",
            family="commodities",
            asset="commodity",
            known="2026-" + by,
            how="post",
            amount=q,
            metric_known="2026-" + by,
            market=m,
            unit="bbl",
            amount_type="announced maximum",
        )
    for by, mt, name, when in [
        ("10-05", "11", "opec-plus-holds-november-quotas", "10-04"),
        ("11-01", "12", "opec-plus-holds-december-output-targets", "11-01"),
    ]:
        src = story("2026-" + by + "-" + name, "OPEC")
        yield row(
            "opec_target",
            "USD",
            0,
            "2026-" + mt + "-01",
            "OPEC+ | unchanged",
            src,
            "Targets rolled forward. Zero change only, physical supply unknown.",
            amount=0,
            unit="bbl/day",
            market="BRENT",
            known="2026-" + by,
            how="by",
            metric_known="2026-" + by,
            family="commodities",
            asset="commodity",
            amount_type="change in target",
        )
        yield row(
            "opec_news",
            "USD",
            0,
            "2026-" + when,
            "OPEC+ | hold meeting",
            src,
            "Decision date in retrospective public account.",
            market="BRENT",
            known="2026-" + by,
            how="post",
            family="commodities",
            asset="commodity",
        )
    src = story("2026-11-13-india-tenders-largest-strategic-oil-reserve", "February 26, 2027")
    for stage, d in [("notice", "2026-11-13"), ("bids", "2027-02-26")]:
        yield row(
            "reserve_capacity_" + stage,
            "INR",
            0,
            d,
            "India | Chandikhol capacity tender",
            src,
            "Build and operate tender. No purchase or delivery of crude established.",
            market="BRENT",
            known="2026-11-13",
            how="by",
            family="commodities",
            asset="commodity",
            amount=4_000_000,
            unit="tonnes capacity",
            metric_known="2026-11-13",
            amount_type="storage capacity",
        )


def norges():
    old = GIT + (
        "mymro/oil-price-prediction-thesis/d6819e30e103a3fa711a7f3e762963132fe07fd6/"
        "scraper/upi_articles/1512051960000_Norwaysell.txt"
    )
    new = GIT + "Jozzanova/Market_summary/5d29e3a32bb28aba158c3f50681bfab800099a00/data/letters/"
    agenda = new + "2026-11-28/norgesbank.en.md"
    dec = new + "2026-12-01/norgesbank.en.md"
    assert "$108 million per day up to and including Dec. 15" in p.get(old).decode()
    assert "through 11 December" in p.get(dec).decode()
    assert "foreign exchange purchases for December" in p.get(agenda).decode()
    yield row(
        "official_announcement",
        "NOK",
        0,
        "2026-11-30",
        "Norges Bank | December amounts due",
        agenda,
        "Scheduled publication. Net amount verified in 1 December recap.",
        family="official",
        known="2026-11-28",
        how="by",
    )
    # 2026 recap refers to the three earlier months too. This is knowledge
    # after those days and cannot date their previous announcements.
    for start, end, by, src, amt, u, sign in [
        ("2017-12-01", "2017-12-15", "2017-11-30", old, 108_000_000, "USD", 1),
        ("2026-09-01", "2026-12-11", "2026-12-01", dec, 176_000_000, "NOK", -1),
    ]:
        for date in pd.bdate_range(start, end):
            dt = str(date.date())
            # None of the stated Mon–Fri windows contains a Norwegian public holiday.
            yield row(
                "official_intervention",
                "NOK",
                sign,
                dt,
                "Norges Bank | daily fiscal conversion",
                src,
                (
                    "UPI. Sale of foreign exchange, approximate USD equivalent per day."
                    if sign > 0
                    else "E24 recap via public archive. Buys currency for NOK 300m, sells currency for NOK 124m. "
                    "Daily net krone sale, unchanged for Sep–Nov. Late dates retained as context."
                ),
                family="official",
                amount=amt,
                unit=u,
                known=by,
                how="post" if dt < by else "by",
                known_source=src,
                metric_known=by,
                scale_basis="programme",
                programme_start=start,
                programme_end=end,
                amount_type="daily net schedule",
                flow_status="fiscal conversion",
                event_id="norges_daily_" + dt,
            )


def argentina():
    url = (
        GIT + "Dcostanzo30/ppi-lector/f65c66b176e2689e196d2f0b0ddb6ca4af38c124/estudios/hitos/hitos.csv"
    )
    meta = "https://api.github.com/repos/Dcostanzo30/ppi-lector/commits/f65c66b176e2689e196d2f0b0ddb6ca4af38c124"
    t = p.get(url).decode()
    assert "4.378 millones" in t and "lunes 11/1" in t
    assert json.loads(p.get(meta))["commit"]["committer"]["date"].startswith("2026-11-25")
    for asset, symbol, stage in [
        ("bond", "AR_USD", "bond_debt_service"),
        ("fx", "ARS", "official_debt_service"),
    ]:
        yield row(
            stage,
            "ARS",
            0,
            "2027-01-11",
            "Argentina | Bonares and Globales",
            url,
            "Finance Secretariat maturity profile per dated digest. Due Saturday January 9, "
            "credit Monday January 11. Same USD obligation in both rows. Source of dollars unknown.",
            amount=4_378_000_000,
            unit="USD",
            known="2026-11-25",
            how="by",
            known_source=meta,
            metric_known="2026-11-25",
            amount_type="aggregate USD debt service",
            market=symbol,
            family="bonds" if asset == "bond" else "official",
            asset=asset,
            scale_basis="gross",
        )


def save():
    df = pd.DataFrame(
        [r for fn in [spx, purchases, stock_changes, issuers, oil, norges, argentina] for r in fn()]
    )
    assert df.event_id.is_unique
    df.reindex(columns=FIELDS + EXTRA).sort_values(["date", "event_id"]).to_csv(
        p.OUT / "sources/notices.csv", index=False
    )
    p.receipts().to_csv(p.WORK / "notices_receipts.csv", index=False)
    print(df.groupby("kind").size())


if __name__ == "__main__":
    save()
