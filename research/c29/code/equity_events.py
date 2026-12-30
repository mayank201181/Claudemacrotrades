"""Equity calendars. Use public filing records only, never precomputed returns."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
import json
import re

import pandas as pd
import QuantLib as ql
from datetime import timedelta
from anchors import TW as TWSE
from bond_events import QL

from anchors import row, FIELDS, TREAS, FROM, UNTIL, GIT
from providers import OUT, get, CUTOFF

TW = GIT + "oeni/twse-buyback-monitor/ca0d0b3d21fa0842f7b48fa80181a61a90049400/data/"
MOPS = GIT + "shinbutou/nccu_bigdata/4c3a9cceee4709886a963cf0ae372d2506e29170/databases/detailed_info/"
FILINGS = (
    "1101_107 1101_108 1101_109 2303_107 2303_108 2303_109 2408_107 2409_108 2454_109 "
    "2474_109 2492_107 2883_109 2885_106 2885_107 3481_108"
).split()
KR = GIT + "schung-pixel/kr-ipo-db/ce0878dfbacf2e08b53dd32e6949217d7e15eac6/docs/data/deals.json"
HKREV = "69c0a2f2022790af4dd6c29d04721cfdab3087d4"
HKREPO = "Serenasnchen/hk-ipo-cornerstone"
HK = GIT + HKREPO + "/" + HKREV + "/data/"
HKTREE = "https://api.github.com/repos/" + HKREPO + "/git/trees/" + HKREV + "?recursive=1"
EXPIRY = (
    GIT
    + "plainfoldhq/options-expiration-dates/4c6587e95af892cb8dac7d93c55339524a72161d/data/expirations_2000_2050.csv"
)
FED = "https://www.federalreserve.gov/newsevents/pressreleases/bcreg"
SEEN = CUTOFF[:10]
EXTRA = [
    "programme_start",
    "programme_end",
    "board_day",
    "realised_shares",
    "realised_cash",
    "filing",
    "issue_pct",
    "flow_status",
    "gross_limit",
    "amount_type",
    "revision_date",
    "revision_source",
]


def equity(kind, ccy, symbol, sign, day, label, url, note, *, amount="", **kwargs):
    return row(
        kind,
        ccy,
        sign,
        day,
        label,
        url,
        note,
        family="equity",
        asset="equity",
        market=symbol,
        amount=amount,
        unit="shares" if amount != "" else "",
        **({"scale_basis": "gross"} if amount != "" else {}),
        **kwargs,
    )


def roc(s):
    yr, mo, day = map(int, s.strip().split("/"))
    return date(yr + 1911, mo, day).isoformat()


def tw_publication():
    """Use first evidence of disclosure, never treat a board date as a filing timestamp."""
    by, finish = {}, {}
    for file in FILINGS:
        url = MOPS + file + ".csv"
        raw = pd.read_csv(BytesIO(get(url)), dtype=str).fillna("")
        for _, record in raw.iterrows():
            m = re.search(r"5[.、]預定買回之期間[:：]\s*(\d+/\d+/\d+)", record["說明"])
            if m:
                key = file[:4], roc(m[1])
                by[key] = min(by.get(key, ("9999", "", "")), (roc(record["發言日期"]), url, "exact"))
    url = TW + "changes_log.csv"
    for r in pd.read_csv(BytesIO(get(url)), dtype=str).itertuples():
        m = re.search(r"(\d+/\d+/\d+)\s*~", str(r.detail))
        if r.type == "changed" and "done:N->Y" in str(r.detail) and r.detect_date <= SEEN:
            finish[(r.code, roc(r.board_date))] = r.detect_date
        if r.type in ("new", "backfill") and m and r.detect_date <= SEEN:
            key = r.code, roc(m[1])
            by[key] = min(by.get(key, ("9999", "", "")), (r.detect_date, url, "by"))
    return by, finish


def numeric(x):
    value = str(x).strip().replace(",", "")
    return value if re.fullmatch(r"\d+(\.\d+)?", value) else ""


def exchange_date(stamp, ccy, key):
    d = date.fromisoformat(stamp)
    calendar = ql.Taiwan() if ccy == "TWD" else ql.Indonesia()
    src = QL + ("taiwan.cpp" if ccy == "TWD" else "indonesia.cpp")
    get(src)
    closed = set()
    if ccy == "TWD" and d.year in [2026, 2027]:
        src = TWSE.replace("2027", str(d.year))
        records = json.loads(get(src))["data"]
        closed = {a[0] for a in records if "開始交易" not in a[1] and "最後交易" not in a[1]}

    def is_open(d):
        return (
            d.weekday() < 5 and d.isoformat() not in closed
            if closed
            else calendar.isBusinessDay(ql.Date(d.day, d.month, d.year))
        )

    while not is_open(d):
        d += timedelta(days=1 if key == "start" else -1)
    return d.isoformat(), src


def buybacks():
    by, finish = tw_publication()
    url = TW + "snapshot_latest.csv"
    for r in pd.read_csv(BytesIO(get(url)), dtype=str).fillna("").itertuples():
        if r.is_cumulative != "False":
            continue
        start, end, board = map(roc, (r.period_start, r.period_end, r.board_date))
        if board > SEEN:
            continue
        symbol = r.code + (".TW" if r.market == "sii" else ".TWO")
        known, src, how = by.get((r.code, start), ("", "", "unknown"))
        # A public snapshot at the cutoff verifies an open window even without its original filing.
        if not known and end > SEEN:
            known, src, how = SEEN, url, "by"
        if known and known < board:
            known, src, how = "", "", "unknown"
        finished = finish.get((r.code, board), "")
        if finished and r.done == "Y" and start <= finished <= SEEN:
            yield equity(
                "buyback_report",
                "TWD",
                symbol,
                0,
                finished,
                r.name + " | " + r.code,
                url + "|" + TW + "changes_log.csv",
                "Detected final execution report. Programme total, "
                "including explicit zero. Trade dates unknown.",
                known=finished,
                how="post",
                amount=numeric(r.bought_shares),
                metric_known=finished,
                board_day=board,
                programme_start=start,
                programme_end=end,
                flow_status="reported total",
                amount_type="reported shares",
                realised_cash=numeric(r.bought_amount),
            )
        for key, statutory, sign in [("start", start, 1), ("end", end, -1)]:
            d, session_source = exchange_date(statutory, "TWD", key)
            retired = key == "end" and r.done == "Y" and (d > SEEN or (finished and finished < d))
            revision = (finished or SEEN) if retired else ""
            if retired:
                sign = 0
            if not FROM.isoformat() <= d <= UNTIL.isoformat():
                continue
            yield equity(
                "buyback_" + key,
                "TWD",
                symbol,
                sign,
                d,
                r.name + " | " + r.code,
                url + "|" + session_source,
                "MOPS exchange-adjusted window " + key + ". Proposed shares for whole authorisation. "
                "Board vote alone does not date disclosure. Completed totals are retrospective.",
                event_id=f"bb_{r.market}_{r.code}_{board}_{end}_{key}",
                known=known,
                amount=numeric(r.planned_shares),
                how=how,
                known_source=src,
                programme_start=start,
                programme_end=end,
                board_day=board,
                gross_limit=numeric(r.amount_cap),
                metric_known=known,
                realised_shares=numeric(r.bought_shares),
                realised_cash=numeric(r.bought_amount),
                flow_status="cancelled"
                if retired
                else "completed"
                if r.done == "Y"
                else "reported window",
                revision_date=revision,
                revision_source=(TW + "changes_log.csv" if finished else url) if retired else "",
                amount_type="shares authorised",
            )


def kr_date(s):
    m = re.search(r"(20\d\d)년\s*(\d+)월\s*(\d+)일", str(s))
    if m:
        try:
            return date(*map(int, m.groups())).isoformat()
        except ValueError:
            return None


def kr_groups(lock):
    """Cumulative free float table first, else sum explicit locked tranches. No standard-length imputation."""
    initial = (lock.get("float0") or {}).get("shares")
    sched = lock.get("schedule") or []
    listed = lock.get("listed")
    if (
        initial is not None
        and sched
        and all(g.get("months") and g.get("shares") is not None for g in sched)
        and all(
            x <= y
            for x, y in zip(
                [initial] + [g["shares"] for g in sched],
                [g["shares"] for g in sched] + [listed or sched[-1]["shares"]],
            )
        )
    ):
        prev = initial
        for g in sched:
            yield g["months"], g["shares"] - prev, "change in scheduled free float"
            prev = g["shares"]
    else:
        groups = defaultdict(int)
        for g in lock.get("groups") or []:
            if g.get("months") and g.get("shares"):
                groups[g["months"]] += g["shares"]
        for months, shares in groups.items():
            yield (
                months,
                shares,
                "identified holder tranches" + ("" if lock.get("groups_full") else " only (partial)"),
            )


def kr_deals():
    data = json.loads(get(KR, timeout=150))
    assert data["kind_as_of"] <= SEEN
    for x in data["deals"]:
        listing = x.get("listing_dt")
        if not listing or not x.get("stock_code") or x.get("withdrawn_dt"):
            continue
        symbol = x["stock_code"] + (".KS" if x["board"] == "KOSPI" else ".KQ")
        label = x["corp_name"] + " | " + x["stock_code"]
        date_link = next(
            (s["rcept_no"] for s in x.get("sources", []) if s["field_name"] == "listing_dt"), ""
        )
        payment = kr_date(x.get("payment_raw"))
        filing = x.get("latest_filing_dt")
        if payment and payment <= UNTIL.isoformat() and filing and filing <= SEEN:
            for amount, kind in [
                (x.get("shares_offered"), "ipo_placement"),
                (x.get("secondary_shares"), "ipo_secondary"),
            ]:
                if amount and amount > 0:
                    yield equity(
                        kind,
                        "KRW",
                        symbol,
                        -1,
                        payment,
                        label,
                        KR,
                        "DART subscription payment date. Secondary component overlaps total. "
                        "No pre-listing price."
                        if kind.endswith("secondary")
                        else "DART total offer shares at payment date. Includes any secondary component.",
                        amount=amount,
                        known=filing,
                        how="by",
                        metric_known=filing,
                        filing=x["latest_rcept_no"],
                        amount_type="offered shares",
                        event_id=f"{kind}_{symbol}_{x['first_rcept_no']}",
                    )
        lock = x.get("lockup") or {}
        if not lock or listing > SEEN:
            continue
        rcp = lock.get("src_float") or x.get("latest_rcept_no")
        # Conservative public-by date. The prospectus alone does not confirm the actual listing date.
        known = max([listing] + [pd.Timestamp(v[:8]).date().isoformat() for v in [rcp, date_link] if v])
        if known > SEEN:
            continue
        for i, (months, count, basis) in enumerate(kr_groups(lock)):
            if count <= 0 or not 0 < months <= 120 or (int(months) != months and months != 0.5):
                continue
            after = pd.DateOffset(days=15) if months == 0.5 else pd.DateOffset(months=int(months))
            d = (pd.Timestamp(listing) + after).date()
            if d > UNTIL or d < FROM:
                continue
            total = lock.get("listed") or x.get("listed_shares")
            if total and count > total:
                continue
            yield equity(
                "lock_end",
                "KRW",
                symbol,
                -1,
                d,
                label,
                KR,
                f"DART {basis}. Listing {listing} plus {months} months. "
                "Scheduled unlock, actual release and subsequent selling unverified.",
                event_id=f"lock_kr_{symbol}_{listing}_{i}",
                amount=count,
                known=known,
                how="by",
                metric_known=known,
                filing=str(rcp or "") + "/" + str(date_link or ""),
                issue_pct=round(100 * count / total, 5) if total else "",
                amount_type="eligible shares",
            )


def hk_text_date(text, d):
    dt = pd.Timestamp(d)
    mon = dt.strftime("%B").lower()
    tokens = re.sub(r"[^a-z0-9]", "", text.lower())
    return any(
        re.sub(r"[^a-z0-9]", "", s.lower()) in tokens
        for s in [
            f"{mon}{dt.day}{dt.year}",
            f"{dt.day}{mon}{dt.year}",
            f"{mon}{dt.day:02}{dt.year}",
            f"{dt.day:02}{mon}{dt.year}",
            d,
        ]
    )


def hk_locks():
    """Use the hand-checked allotment where present. Verify dated rows against archived text."""
    files = {i["path"] for i in json.loads(get(HKTREE))["tree"]}
    data = pd.read_csv(BytesIO(get(HK + "universe_hkex.csv")), dtype=str)
    files_needed = [
        name
        for name in sorted(files)
        if name.startswith(
            (
                "data/text/allotment/",
                "data/gold_verified/",
                "data/extract/allotment/anthropic__claude-haiku-5.5/",
            )
        )
        and name.endswith((".json", ".txt"))
    ]
    with ThreadPoolExecutor(3) as pool:
        blobs = dict(zip(files_needed, pool.map(lambda name: get(HK + name[5:]), files_needed)))

    def reader(name):
        return blobs["data/" + name]

    for x in data.itertuples():
        if x.announce_date > SEEN:
            continue
        code = x.stock_code
        checked = "gold_verified/" + code + ".json"
        extract = (
            checked
            if "data/" + checked in files
            else ("extract/allotment/anthropic__claude-haiku-5.5/" + code + ".json")
        )
        if "data/" + extract not in files:
            continue
        result = json.loads(reader(extract))
        raw = "text/allotment/" + code + ".txt"
        body = reader(raw).decode("utf-8")
        groups = defaultdict(list)
        for one in result.get("cornerstones") or []:
            d = one.get("lockup_end_date")
            if not d or not x.announce_date < d <= UNTIL.isoformat() or not hk_text_date(body, d):
                continue
            groups[d].append(one)
        for d, group in groups.items():
            values = [int(g.get("shares_allocated") or 0) for g in group]
            digits = re.sub(r"[,\s]", "", body)
            verified = all(v > 0 and str(v) in digits for v in values)
            total = sum(values) if verified else ""
            if total and result.get("offer_shares_total") and total > result["offer_shares_total"]:
                total = ""
            yield equity(
                "lock_end",
                "HKD",
                code[-4:] + ".HK",
                -1,
                d,
                x.stock_name + " | " + code,
                HK + raw,
                "HKEX allotment text. Last restricted day. Sum of named dated cornerstone lots "
                "where all share counts trace to text. No inference of a sale.",
                amount=total,
                known=x.announce_date,
                how="exact",
                known_source=HK + "universe_hkex.csv",
                filing=x.file_link,
                metric_known=x.announce_date,
                amount_type="eligible shares",
                event_id=f"lock_hk_{code}_{d}",
            )


def sales():
    # Dated US Treasury TARP transactions. Use their published precision including rounded counts.
    items = [
        ("2010-11-17", "GM", "tg959", 358546795, "Base IPO pricing. No greenshoe.", ""),
        ("2010-12-06", "C", "TG995", 2400000000, "Rounded Treasury block pricing.", ""),
        ("2012-03-08", "AIG", "tg1446", 206896552, "Base pricing.", 103448276),
        ("2012-05-06", "AIG", "tg1571", 163934426, "Base pricing.", 65573770),
        ("2012-05-07", "AIG", "tg1572", 24600000, "Rounded overallotment exercise.", ""),
        ("2012-08-03", "AIG", "tg1671", 163934426, "Base pricing.", 98360656),
        ("2012-09-10", "AIG", "tg1703", 553846153, "Base pricing.", 153846153),
        ("2012-12-11", "AIG", "tg1796", 234169156, "Final disposal.", ""),
        (
            "2013-12-09",
            "GM",
            "jl2236",
            "",
            "Final disposal announced. Exact final-day volume unknown.",
            "",
        ),
        ("2014-04-09", "ALLY", "jl2351", 95000000, "IPO pricing.", ""),
        ("2014-05-09", "ALLY", "jl2392", 7245670, "Overallotment exercise.", ""),
        (
            "2014-10-17",
            "ALLY",
            "jl2668",
            11249044,
            "Completed trading plan total. No daily allocation.",
            "",
        ),
        ("2014-12-19", "ALLY", "jl9727", 54900000, "Rounded final sale.", ""),
    ]
    for d, symbol, ref, amount, note, repurchased in items:
        url = TREAS + "news/press-releases/" + ref
        get(url)
        yield equity(
            "share_sale",
            "USD",
            symbol,
            -1,
            d,
            "US Treasury | " + symbol,
            url,
            note,
            amount=amount,
            known=d,
            how="exact",
            metric_known=d,
            amount_type="shares offered",
        )
        if repurchased:
            yield equity(
                "repurchase_block",
                "USD",
                symbol,
                1,
                d,
                "Issuer cross | " + symbol,
                url,
                "Issuer purchase within the same Treasury offering. Do not add to the block.",
                amount=repurchased,
                known=d,
                how="exact",
                metric_known=d,
                amount_type="issuer take",
            )
    u = TREAS + "news/press-releases/"
    get(u + "jl1970")
    get(u + "tg966")
    yield equity(
        "share_settlement",
        "USD",
        "GM",
        -1,
        "2010-11-23",
        "US Treasury | GM",
        u + "tg966",
        "Delivery of IPO cash. Shares in the original pricing announcement. Ex-post date.",
        known="2010-11-23",
        how="post",
        amount=358546795,
        metric_known="2010-11-17",
        known_source=u + "tg959",
        amount_type="base shares",
    )
    yield equity(
        "share_sale",
        "USD",
        "GM",
        -1,
        "2013-06-05",
        "US Treasury | GM",
        u + "jl1970",
        "Intended sale alongside index inclusion, subject to market conditions.",
        amount=30000000,
        known="2013-06-05",
        how="exact",
        metric_known="2013-06-05",
    )
    yield equity(
        "index_add",
        "USD",
        "GM",
        1,
        "2013-06-06",
        "GM enters S&P 500",
        u + "jl1970",
        "Treasury confirmed the effective close. Concurrent Treasury sale.",
        known="2013-06-05",
        how="by",
    )
    yield equity(
        "share_settlement",
        "USD",
        "ALLY",
        -1,
        "2014-04-15",
        "US Treasury | ALLY",
        u + "jl2351",
        "Scheduled closing for IPO subject to conditions.",
        amount=95000000,
        known="2014-04-09",
        how="exact",
        metric_known="2014-04-09",
        amount_type="base shares",
    )


def blackout():
    items = [
        ("20200625c", "2020-07-01", "2020-09-30", "Prohibition", "blackout"),
        ("20200930b", "2020-10-01", "2020-12-31", "Extended prohibition", "blackout"),
        ("20201218b", "2021-01-01", "2021-03-31", "Income-based cap", "buyback_cap"),
        ("20210325a", "2021-04-01", "2021-06-30", "Cap through stress test", "buyback_cap"),
    ]
    for key, start, end, desc, group in items:
        url = FED + key + ".htm"
        get(url)
        for side, day, sign in [("start", start, -1), ("end", end, 1)]:
            if (side == "end" and end in ("2020-09-30", "2021-03-31")) or (
                side == "start" and start in ("2020-10-01", "2021-04-01")
            ):
                sign = 0
            yield equity(
                group + "_" + side,
                "USD",
                "BKX",
                sign,
                day,
                "US large banks | " + desc,
                url,
                "Fed capital distribution restriction. Bank index proxy. No inferred earnings-season bans. "
                "No change at contiguous renewals. June 2021 expiry conditional on the stress test.",
                known=pd.Timestamp(key[:-1]).date().isoformat(),
                how="exact",
                programme_start=start,
                programme_end=end,
                flow_status=desc,
            )


def expiry():
    for r in pd.read_csv(BytesIO(get(EXPIRY))).itertuples():
        if r.date > UNTIL.isoformat():
            continue
        if r.type == "monthly_options_last_trading_day":
            for name in ("SPX", "NDX", "RTY"):
                yield equity(
                    "options_expiry",
                    "USD",
                    name,
                    0,
                    r.date,
                    name + (" | quarterly overlap" if int(r.is_quarterly) else " | monthly"),
                    EXPIRY,
                    "US standard monthly expiration session. AM versus PM exercise differs. "
                    "No inferred gamma sign. No weekly series.",
                )
        if r.type == "vix_settlement" and r.date >= "2006-02-24":
            yield equity(
                "vix_expiry",
                "USD",
                "VIX",
                0,
                r.date,
                "VIX monthly settlement",
                EXPIRY,
                "Settlement calendar. VIX spot is a volatility diagnostic only.",
            )


def save():
    records = [
        event
        for builder in (buybacks, kr_deals, hk_locks, sales, blackout, expiry)
        for event in builder()
    ]
    data = pd.DataFrame(records).reindex(columns=FIELDS + EXTRA).sort_values(["date", "event_id"])
    dup = data[data.event_id.duplicated(keep=False)]
    if len(dup):
        raise ValueError(dup.event_id.head(10).tolist())
    assert data.date.between(FROM.isoformat(), UNTIL.isoformat()).all()
    data.to_csv(OUT / "sources/equities.csv", index=False)
    print(data.groupby("kind").size(), data.date.ge("2026-12-28").sum())


if __name__ == "__main__":
    save()
    import providers as inputs

    inputs.receipts().to_csv(inputs.WORK / "equity_events_receipts.csv", index=False)
