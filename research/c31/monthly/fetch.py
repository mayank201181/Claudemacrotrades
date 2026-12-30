"""Build the supplemental flow inputs in an external directory.

Run from the repository root: python -m research.c31.monthly.fetch --help
The fixed state is the same public carry used for the daily panel. Prices are
never downloaded here. In particular, do not use this for the live tab.
"""
import argparse
import calendar
from collections import defaultdict
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import time

from asiaflows import sources

AS_OF = dt.date(2026, 12, 26)
STATE_SHA = "daed3524287135e4f067265618fd706122ab4bc4ba4c6c3ffa0d78731de95677"
STATE_URL = ("https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
             "8d56c6061d0c707bbbf8c854dae882eb3758518f/asiaflows_state.json")
TWSE = "https://www.twse.com.tw/rwd/en/fund/BFI82U?type=month&monthDate={}&response=json"
TWSE_DAY = "https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate={}&response=json"
TWSE_SESSIONS = "https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={}&response=json"
INDIA = "https://raw.githubusercontent.com/kksimsr/macro-data-cache/55a1c54d6a1b122a699d80a1a1900ec74a9d7534/"
ARCHIVES = {
    "NSDL-archive": INDIA + "data/india/fpi_nsdl_history.csv",
    "NSDL-2026": INDIA + "raw/nsdl/yearwise_2026.html.gz",
    "RBI-DBIE": INDIA + "raw/india_external/foreign-investment-inflows-bulletin.json.gz",
    "RBI-20260823": ("https://raw.githubusercontent.com/kksimsr/macro-data-cache/"
                     "dde89b4da5fae6dbcb1f93a8d04f7b7b9ba95988/"
                     "raw/india_external/foreign-investment-inflows-bulletin.json.gz"),
    "RBI-20260929": ("https://raw.githubusercontent.com/kksimsr/macro-data-cache/"
                     "54dbf63184433f683b4a9f81acfebd4819e40ac8/"
                     "raw/india_external/foreign-investment-inflows-bulletin.json.gz"),
    "NSDL-routes": ("https://raw.githubusercontent.com/vrushank15/FII_Dashboard/"
                    "5d1adf8604680352d82f16519583008a1dcbae75/data/nsdl_month_totals.csv"),
    **{f"NSDL-{year}": ("https://raw.githubusercontent.com/IIMKashipur/Rupee-Intelligence/"
                       f"f771b4f2df27a7340911e63a8ef47813d2ab8283/data/raw/nsdl_{year}.html")
       for year in range(2012, 2026)},
    "NSDL-legacy-check": ("https://raw.githubusercontent.com/MrChartist/fii-dii-data/"
                          "7b6e91cab5b22e408c81a6d2694d5e19b0bf4eb4/data/fpi_yearly_monthly.json"),
    "NSDL-layout": ("https://raw.githubusercontent.com/priyanshrm/navigating_the_dilemma/"
                    "cca6da8618d75c1dda84a7c60101746ddecca47c/fpi_data_2000_2025_FINAL.csv"),
}
SERIES = {
    "kr_bok_hh": ("KR", "USD mn", 60),
    "tw_foreign_monthly": ("TW", "TWD mn", 7),
    "in_fpi_equity_monthly": ("IN", "INR mn", 7),
    "in_fpi_debt_monthly": ("IN", "INR mn", 7),
    "in_rbi_fpi": ("IN", "USD mn", 120),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    if isinstance(value, bool) or value is None:
        raise ValueError("missing or invalid amount")
    n = sources.num(value)
    require(n is not None and math.isfinite(n), "invalid amount")
    return n


def month_end(m):
    d = dt.date.fromisoformat(m + "-01")
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def months(first, last):
    d = dt.date.fromisoformat(first + "-01")
    while d <= month_end(last):
        yield d.isoformat()[:7]
        d = d.replace(day=28) + dt.timedelta(days=4)
        d = d.replace(day=1)


def observation(line, period, value, src):
    market, unit, lag = SERIES[line]
    available = month_end(period) + dt.timedelta(days=lag)
    if available <= AS_OF:
        return dict(id=line, market=market, period=period, flow=round(number(value), 6),
                    unit=unit, available=available.isoformat(), source=src)


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def download(work, url, offline):
    """Keep byte receipts, including for publisher 'no records' responses."""
    if url.startswith("https://www.twse.com.tw/"):
        if url.startswith(TWSE_SESSIONS.split("?")[0]):
            file = work / "twse_dates" / (url.split("date=")[1][:8] + ".json")
        elif url.startswith(TWSE_DAY.split("{}")[0]):
            file = work / "twse_day" / (url.split("dayDate=")[1][:8] + ".json")
        else:
            file = work / "twse" / (url.split("monthDate=")[1][:8] + ".json")
        meta = file.with_suffix(".meta")
    else:
        parts = url.split("/")
        file = work / "gh" / "/".join(parts[4:])
        meta = file.with_name(file.name + ".meta")
    if not (meta.exists() and file.exists()):
        if offline:
            raise FileNotFoundError(file)
        file.parent.mkdir(parents=True, exist_ok=True)
        response = sources.get(url, timeout=30)
        data = response.content
        info = dict(fetched_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    url=url, sha256=hashlib.sha256(data).hexdigest())
        if url.startswith("https://www.twse.com.tw/"):
            json.loads(data)  # An HTML block page is not an empty month.
            time.sleep(4.2)
        file.write_bytes(data)
        meta.write_text(json.dumps(info), encoding="utf-8")
    data = file.read_bytes()
    info = json.loads(meta.read_text(encoding="utf-8"))
    require(info["url"] == url and info["sha256"] == hashlib.sha256(data).hexdigest(),
            f"source or hash mismatch for {file.name}")
    return data, info


def taiwan(doc, period):
    """TWD. Old BFI82U has one aggregate, new forms separate foreign dealers."""
    if period == "2004-03" and doc.get("stat") == "Search date less then 2004/03/31, please retry!":
        return None
    token = period.replace("-", "") + "01"
    params = doc.get("params", {})
    start = period.replace("-", "/")
    require(doc.get("stat") == "OK" and params.get("type") == "month"
            and params.get("monthDate") == token and doc.get("date", "")[:6] == token[:6]
            and doc.get("title", "").startswith(f"{start}/01 to {start}/")
            and doc.get("fields") == ["Item", "Total Buy", "Total Sell", "Difference"]
            and doc.get("hints") == "(NT$)", f"TWSE date, scope or units {period}")
    return twse_net(doc, period)


def twse_net(doc, period):
    """Check net buying against gross components on either BFI82U frequency."""
    combined = sources.TWSE_FOREIGN
    legs = [r for r in doc["data"] if r[0].startswith(combined) or r[0] == "Foreign Dealers"]
    for row in legs:
        buy, sell, net = map(number, row[1:])
        require(min(buy, sell) >= 0 and buy - sell == net, f"TWSE net {period}")
    if len(legs) == 1 and legs[0][0] == combined:
        return number(legs[0][3])
    require(len(legs) == 2, f"TWSE split not complete {period}")
    return sources.parse_twse(doc)["foreign"]


def rbi(doc):
    """The inward FPI entry, not the net of residents' outward purchases."""
    require(doc.get("unit") == "US $ Millions"
            and doc.get("reportTitle") == "Foreign Investment Inflows - Monthly", "RBI table")
    out = {}
    for row in doc["data"]:
        m = row["month"][:7].replace(":", "-")
        month_end(m)
        require(m not in out, f"RBI duplicate {m}")
        inward = number(row["fpis"])
        identity = (inward + number(row["offshoreFunds"]) + number(row["gdrsAdrs"])
                    - number(row["portfolioByIndia"]))
        # Five rounded line items. Early reports are in whole USD millions.
        require(abs(identity - number(row["netPortfolioInvestment"])) <= 2.5, f"RBI totals {m}")
        out[m] = inward
    return out


def yearwise(page, year):
    """Parse original NSDL Yearwise.aspx HTML, including unclosed <tr> tags.

    Validate *all* monthly component columns against the annual row before
    dropping incomplete months. The second Equity and Debt fields belong to
    mutual funds from 2024. They never enter direct stock or bond flows.
    """
    match = re.search(r'<div id="rpt".*?</table>', page, re.S)
    require(match is not None, "NSDL report missing")
    table = match.group()
    require(f"Monthly FPI Net Investments (Calendar Year - {year})" in table
            and "INR Crores" in table, "NSDL units or year")
    lines = re.split(r"<tr\b[^>]*>", table)
    if year < 2024:
        fields = ["Equity", "Debt"] + (["Debt-VRR"] if year >= 2020 else [])
        fields += (["Hybrid"] if year >= 2017 else []) + ["Total"]
        width = len(fields)
    else:
        fields = ["Equity", "Debt-General Limit", "Debt-VRR", "Debt-FAR", "Hybrid",
                  "Equity", "Debt", "Hybrid", "Solution Oriented", "Other", "AIF"]
        width = len(fields) + 1  # Total spans two header rows.
    require(any(re.findall(r"<th\b[^>]*>([^<]+)</th>", line) == fields
                for line in lines), "NSDL categories changed")
    width_debt = 1 + int(year >= 2020) + int(year >= 2024)
    annual = None
    amounts = {}
    out = {}
    names = list(calendar.month_name)
    for line in lines:
        cells = re.findall(r"<td\b[^>]*>([^<]+)</td>", line)
        if len(cells) < 2:
            continue
        title = cells[0]
        require(len(cells) == 1 + width, f"NSDL row width {title}")
        if title == f"Total - {year}":
            require(annual is None, "duplicate annual NSDL total")
            annual = [number(x) for x in cells[1:]]
            continue
        label = title.removesuffix(" **")
        require(label in names[1:], f"unexpected NSDL row {title}")
        m = f"{year}-{names.index(label):02d}"
        require(m not in amounts, f"duplicate NSDL month {m}")
        # Before FAR and fund lines were shown, the report uses '-' in
        # those columns. A missing entry elsewhere is never an implied 0.
        missing = {i for i, value in enumerate(cells[1:]) if value == "-"}
        expected = {3, 5, 6, 7, 8, 9, 10} if "2024-01" <= m <= "2024-07" else set()
        require(missing == expected, f"NSDL incomplete categories {m}")
        values = [0.0 if x == "-" else number(x) for x in cells[1:]]
        amounts[m] = values
        # In April 2014 the printed legs disagree with the published grand
        # total by INR 3 crore. They independently sum to their annual totals.
        exception = m == "2014-04" and values == [9600.0, -9185.0, 418.0]
        require(exception or abs(sum(values[:-1]) - values[-1]) <= width / 2, f"NSDL total {m}")
        if title == label:
            out[m] = values[0], sum(values[1:1 + width_debt]), values[-1]
    require(len(amounts) == 12 and annual == [sum(column) for column in zip(*amounts.values())],
            f"NSDL annual columns {year}")
    return out


def csv_rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def legacy_equity(data):
    """Check early monthly equities against a daily NSDL transcription.

    Never use this transcription's debt or hybrid fields. They include
    apparent cumulative amounts on the last report of some months.
    """
    by_month = defaultdict(dict)
    for row in csv_rows(data):
        day = dt.datetime.strptime(row["reporting_date"], "%d-%b-%Y").date().isoformat()
        if "2002-01" <= day[:7] < "2012-01":
            bucket = by_month[day[:7]]
            require(day not in bucket, f"duplicate NSDL report {day}")
            cells = [v for k, v in row.items() if k.startswith("Equity_")
                     and k.endswith("Net_Investment_Rs_Crore") and v]
            require(len(cells) in (1, 2), f"NSDL equity layout {day}")
            bucket[day] = sum(map(number, cells))
    return by_month


def historical_categories(data):
    """Cross-check the old two-category presentation against a second archive."""
    doc = json.loads(data)
    require(doc["source"] == "NSDL Yearwise.aspx (Calendar Year)", "NSDL legacy source")
    columns = ("equity", "debt_general", "total")
    rows = {}
    for year in range(2005, 2017):
        table = doc["years"][str(year)]
        for m, row in enumerate(table["months"], 1):
            require(set(row) == {"month", *columns} and row["month"] == calendar.month_name[m],
                    f"NSDL legacy categories {year}-{m}")
            rows[f"{year}-{m:02d}"] = tuple(number(row[k]) for k in columns)
        require(len(table["months"]) == 12 and
                all(sum(number(r[k]) for r in table["months"]) == number(table["total"][k])
                    for k in columns), f"NSDL legacy annual {year}")
    return rows


def route_check(data):
    """Secondary monthly NSDL/CDSL subtotals from April 2021."""
    legs = defaultdict(dict)
    for row in csv_rows(data):
        m, cat = row["month"], row["category"]
        if row["route"] != "Sub-total" or cat not in {"Equity", *sources.DEBT}:
            continue
        require(cat not in legs[m], f"duplicate monthly route {m}")
        legs[m][cat] = number(row["net_rs_crore"])
    for m in months("2021-04", "2026-11"):
        expected = {"Equity", "Debt-General Limit", "Debt-VRR"}
        if m >= "2024-09" or "Debt-FAR" in legs[m]:
            expected.add("Debt-FAR")
        require(set(legs[m]) == expected, f"NSDL route coverage {m}")
    return legs


def state_legs(rows):
    if not rows or not all(r.get("nsdl_v2") is True for r in rows):
        raise ValueError("state missing or unverified NSDL report")
    return (sum(number(r["equity_inr"]) for r in rows),
            sum(number(r["debt_inr"]) for r in rows))


def check_record(market, period, daily_count, delta, unit, tolerance):
    require(abs(delta) <= tolerance + 1e-8, f"publisher disagreement for {market} {period}")
    return dict(id=market, period=period, daily_n=daily_count,
                daily_less_monthly=round(delta, 4), unit=unit, tolerance=round(tolerance, 4))


def india(files, raw, checks):
    """Reconcile by custodian report month, never by the prior trade date."""
    archive = {}
    for row in csv_rows(files["NSDL-archive"]):
        m = row["month"]
        require(m not in archive, f"duplicate NSDL month {m}")
        archive[m] = number(row["equity_INRcr"]), number(row["total_INRcr"])
    recent = {}
    for year in range(2012, 2027):
        raw_page = files[f"NSDL-{year}"]
        if year == 2026:
            raw_page = gzip.decompress(raw_page)
        recent.update(yearwise(raw_page.decode(), year))
    early = legacy_equity(files["NSDL-layout"])
    historical = historical_categories(files["NSDL-legacy-check"])
    check = route_check(files["NSDL-routes"])
    carry = defaultdict(list)
    for date, row in raw.items():
        carry[date[:7]].append(row)
    for m in months("2002-01", "2026-11"):
        if m < "2012-01":
            eq, total = archive[m]
            daily = early[m]
            require(daily and abs(eq - sum(daily.values())) <= 0.5 * (1 + len(daily)),
                    f"NSDL legacy equity {m}")
            debt, src = total - eq, "NSDL-archive two categories"
        else:
            eq, debt, total = recent[m]
            src = "NSDL-" + m[:4]
            if m <= "2026-07":
                require((eq, total) == archive[m], f"NSDL aggregate check {m}")
        if "2005-01" <= m <= "2016-12":
            require(historical[m] == (eq, debt, total), f"NSDL legacy component check {m}")
        if m >= "2021-04":
            route = check[m]
            direct = sum(v for k, v in route.items() if k in sources.DEBT)
            require(abs(eq - route["Equity"]) <= 0.51 and abs(debt - direct) <= 1.52,
                    f"NSDL route check {m}")
        if m >= "2024-01":
            daily_eq, daily_debt = state_legs(carry[m])
            # One rounded monthly total per route and daily precision of 0.01 crore.
            n = len(carry[m])
            checks.append(check_record("in_fpi_equity", m, n, daily_eq - eq, "INR crore", 0.5 + n * 0.005))
            checks.append(check_record("in_fpi_debt", m, n, daily_debt - debt, "INR crore", 1.5 + n * 0.015))
        yield observation("in_fpi_equity_monthly", m, eq * 10, src)
        yield observation("in_fpi_debt_monthly", m, debt * 10, src)


def rbi_observations(files):
    latest = rbi(json.loads(gzip.decompress(files["RBI-DBIE"])))
    revised = set()
    for key in ("RBI-20260823", "RBI-20260929"):
        older = rbi(json.loads(gzip.decompress(files[key])))
        require(older.keys() <= latest.keys(), "RBI history shrank")
        revised.update(k for k in older if older[k] != latest[k])
    for m, value in latest.items():
        src = "RBI-DBIE revised" if m in revised else "RBI-DBIE"
        yield observation("in_rbi_fpi", m, value, src)


def verify(receipts, pinned):
    """Timestamps can change on redownload. URLs and content must be identical."""
    def signature(rows):
        return {(r["id"], r["url"], r["sha256"]) for r in rows}
    with pinned.open(encoding="utf-8") as handle:
        known = signature(csv.DictReader(handle))
    require(len(known) == len(receipts) and signature(receipts) == known, "changed source receipts")


def build(work, state_file, offline=False, pinned=None):
    data = state_file.read_bytes()
    require(hashlib.sha256(data).hexdigest() == STATE_SHA, "Expected the pinned Asia flows state")
    state = json.loads(data)
    raw = state["raw"]
    receipts = [dict(id="state", url=STATE_URL, sha256=STATE_SHA,
                     captured_utc=state["built_at"], clock="publisher build")]

    def record(key, info):
        receipts.append(dict(id=key, url=info["url"], sha256=info["sha256"],
                             captured_utc=info["fetched_utc"], clock="fetch"))

    rows = [observation("kr_bok_hh", m, r["hh"], "state BoK 301Y013 BOPF21142000")
            for m, r in sorted(raw["bok"].items())]
    files = {}
    for key, url in ARCHIVES.items():
        files[key], info = download(work, url, offline)
        record(key, info)
    checks = []
    rows.extend(india(files, raw["nsdl"], checks))
    rows.extend(rbi_observations(files))

    daily_tw = defaultdict(list)
    for date, row in raw["twse"].items():
        daily_tw[date[:7]].append(number(row["foreign"]))
    for m in months("2004-03", "2026-11"):
        url = TWSE.format(m.replace("-", "") + "01")
        data, info = download(work, url, offline)
        net = taiwan(json.loads(data), m)
        record("TWSE-" + m, info)
        # TWSE rejects pre-April 2004 requests. Its April series begins on
        # the seventh. Keep that receipt but omit a partial first month.
        if m >= "2004-05":
            require(net is not None, f"missing TWSE month {m}")
            if m in daily_tw:
                days = daily_tw[m]
                checks.append(check_record("tw_foreign", m, len(days), sum(days) - net, "TWD", 0))
            rows.append(observation("tw_foreign_monthly", m, net / 1e6, "TWSE-" + m))
    rows = sorted(filter(None, rows), key=lambda r: (r["id"], r["period"]))
    require(len(set((r["id"], r["period"]) for r in rows)) == len(rows), "duplicate period")
    require(set(r["id"] for r in rows) == set(SERIES), "missing monthly series")
    require(len(checks) == 3 * len(list(months("2024-01", "2026-11"))), "incomplete reconciliation")
    if pinned is not None:
        verify(receipts, pinned)
    write_csv(work / "series.csv", rows)
    write_csv(work / "receipts.csv", receipts)
    write_csv(work / "reconciliation.csv", checks)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=Path("/workspace/scratch/c31/monthly"))
    p.add_argument("--state", type=Path, help="asiaflows_state.json, default one directory above --work")
    p.add_argument("--offline", action="store_true", help="require all cached public captures")
    p.add_argument("--verify", action="store_true", help="compare content with committed receipts")
    args = p.parse_args()
    build(args.work, args.state or args.work.parent / "asiaflows_state.json", args.offline,
          Path(__file__).with_name("receipts.csv") if args.verify else None)
