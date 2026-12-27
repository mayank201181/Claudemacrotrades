"""Exchange payment calendars. Ownership is an entitlement proxy, never a conversion forecast."""
from __future__ import annotations

import io
import json
import re
from datetime import date
from zipfile import ZipFile

from .feeds import RAW, Report, require, table
from .model import DAY, dividend, iso, number

TW_DATES = RAW + "wenchiehlee/Python-Actions.FinMind/main/data/stage1_raw/raw_dividend_schedule.csv"
TW_HOLDINGS = "https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date={}&selectType=ALLBUT0999&response=json"
IDX = "https://codeload.github.com/mitbal/daguerreo-data/zip/refs/heads/main"
IDX_FILE = RAW + "mitbal/daguerreo-data/main/jkse/dividends/{}.csv"
KSEI = RAW + "yufyfirdiansyah/ksei-foreign-flow/main/data/snapshots/{}.json"
KSEI_INDEX = "https://api.github.com/repos/yufyfirdiansyah/ksei-foreign-flow/contents/data/snapshots"
KSEI_SITE = "https://web.ksei.co.id/archive_download/holding_composition"
TW_NAMES = {"2330": "TSMC", "2454": "MediaTek", "4749": "Advanced Echem Materials"}


def taiwan_holdings(day, get):
    url = TW_HOLDINGS.format(day.strftime("%Y%m%d"))
    data = json.loads(get(url))
    if data.get("stat") != "OK":
        return None
    require(data["date"] == day.strftime("%Y%m%d") and data["fields"][3] == "發行股數"
            and data["fields"][5] == "全體外資及陸資持有股數" and len(data["data"]) > 500,
            "wrong ownership file")
    return {r[0]: (number(r[3]), int(r[5].replace(",", ""))) for r in data["data"]}, url


def taiwan(today, get, notices=()):
    source = table(get(TW_DATES))
    require(len(source) > 1000 and "現金股利_合計" in source[0], "incomplete Taiwan schedule")
    active = {}
    for r in source:
        due, code, ex = r["現金_股利_發放日"], r["stock_code"], r["除息_交易日"]
        if (due and ex and re.fullmatch(r"\d{4}", code) and str(today - 3 * DAY) <= due <= str(today + 65 * DAY)
                and r["現金股利_合計"] and float(r["現金股利_合計"]) > 0):
            key = (code, iso(ex))
            require(ex < due, "invalid Taiwan date pair")
            active[key] = (due, number(r["現金股利_合計"]), r["股東會_日期"])
    # A known issuer date can precede the calendar mirror. The registered
    # ownership is still read automatically and paired with the filing.
    records = {}
    for entry in notices:
        if entry["id"].startswith("tw:") and entry["reference"] and entry["date"] >= str(today - 3 * DAY):
            _, code, ex = entry["id"].split(":")
            records[code, ex] = entry
            active.setdefault((code, ex), (entry["date"], None, entry["first_public"]))
    history = {}
    result = Report()
    for (code, ex), (due, per_share, public) in active.items():
        notice = records.get((code, ex))
        record = notice and notice["reference"]
        holders = {}
        link = None
        asof = None
        if code != "4749":  # Taipei Exchange is a separate market.
            target = min(date.fromisoformat(record or ex), today)
            for n in range(8):
                asof = target - DAY * n
                if asof.weekday() >= 5:
                    continue
                if asof not in history:
                    history[asof] = taiwan_holdings(asof, get)
                if history[asof]:
                    holders, link = history[asof]
                    break
            require(link, "missing exchange ownership")
        shares, foreign = holders.get(code, (None, None))
        name = TW_NAMES.get(code, f"Taiwan listing {code}")
        basis = "not known"
        note = "Payment calendar from the exchange archive."
        other = []
        if link:
            other.append(("Taiwan Stock Exchange ownership", link))
        fraction = None
        if shares and foreign:
            fraction, basis = foreign / shares, "exchange"
            note = (f"Taiwan Stock Exchange on {asof}. Foreign and mainland investors held {foreign:,} "
                    f"of {shares:,} issued shares. Amount estimated before tax.")
            result.as_of = max(result.as_of or "", str(asof))
        if per_share:
            url, label = TW_DATES, "FinMind payment archive"
        else:
            url, label = notice["url"], notice["publisher"]
        total = notice["amount"] if notice else round(per_share * shares) if shares else None
        result.rows.append(dividend(f"tw:{code}:{ex}", due, "TWD", name, url, label,
                                    amount=total, estimate=bool(shares and not notice),
                                    share=fraction, basis=basis, note=note, public=public or None, by=True, other=other,
                                    side="unknown", reason="Holders may retain the dividend or receive foreign currency."))
    return result


def indonesia(today, get):
    # The public archive holds the entire exchange in a single small download.
    # No extraction to disk. Never use the market value in the ownership file.
    with ZipFile(io.BytesIO(get(IDX))) as z:
        files = [f for f in z.infolist() if re.search(r"/jkse/dividends/[A-Z0-9]{4}\.csv$", f.filename)]
        require(len(files) > 300 and sum(f.file_size for f in files) < 20e6, "incomplete payment directory")
        calendar = []
        for f in files:
            code = f.filename.rsplit("/", 1)[-1][:-4]
            for r in table(z.read(f)):
                d = r["payment_date"]
                if not d or not str(today - 3 * DAY) <= d <= str(today + 65 * DAY):
                    continue
                if not r["ex_date"] or not r["dividend"] or float(r["dividend"]) <= 0:
                    continue
                require(iso(r["ex_date"]) < iso(d), "invalid Indonesian date pair")
                calendar.append((code, r["ex_date"], d, number(r["dividend"])))
    periods = sorted(item["name"][:-5] for item in json.loads(get(KSEI_INDEX))
                     if re.fullmatch(r"20\d\d-\d\d\.json", item["name"]))
    require(periods, "missing ownership index")
    cache = {}
    report = Report()
    for code, ex, day, amount in calendar:
        months = [p for p in periods if p <= min(ex, str(today))[:7]]
        fraction = shares = None
        note, other = "No recent depository balance available.", []
        for month in reversed(months[-2:]):
            if month not in cache:
                cache[month] = json.loads(get(KSEI.format(month)))
            stock = cache[month]
            stamp = iso(stock["date"])
            require(stamp[:7] == month and len(stock["tickers"]) > 400, "wrong depository table")
            if stamp > min(ex, str(today)) or date.fromisoformat(stamp) < today - 75 * DAY:
                continue
            report.as_of = max(report.as_of or "", stamp)
            owners = stock["tickers"].get(code)
            if owners and owners["f"] and owners["sec"]:
                shares = number(owners["sec"])
                fraction = number(owners["f"]) / shares
                note = (f"At {stamp}, the Indonesian depository recorded {int(owners['f']):,} of {shares:,} "
                        "units as foreign. Registered holders can differ from the final recipients.")
                other = [("Central depository", KSEI_SITE), ("Ownership archive", KSEI.format(month))]
            break
        report.rows.append(dividend(f"id:{code}:{ex}", day, "IDR", f"Indonesian listing {code}",
                                    "https://web.ksei.co.id/services/registered-securities/shares/lc/" + code,
                                    "Indonesian central depository", amount=round(amount * shares, 2) if shares else None,
                                    estimate=bool(shares), share=fraction, basis="exchange" if fraction else "not known",
                                    note=note, other=[("Payment archive", IDX_FILE.format(code)), *other]))
    return report


THAILAND = RAW + "kidchenko/thaidividends/main/data/set-dividends.json"


def thailand(today, get):
    data = json.loads(get(THAILAND))
    require(len(data) > 500 and data[0]["symbol"], "empty Thai calendar")
    result = Report()
    for r in data:
        due = r["paymentDate"]
        if (not due or not str(today - 3 * DAY) <= due <= str(today + 65 * DAY)
                or r["dividendType"] != "Cash Dividend" or r["currency"] != "Baht"
                or "Depositary Receipt" in r["name"] or not r["amount"]):
            continue
        code = r["symbol"]
        if not re.fullmatch(r"[A-Z0-9-]{1,12}", code):
            continue
        result.rows.append(dividend(f"th:{code}:{r['exDate']}", due, "THB", f"Thai listing {code}",
                                    f"https://www.set.or.th/en/market/product/stock/quote/{code}/rights-benefits",
                                    "Stock Exchange of Thailand", status="expected", other=[("Exchange archive", THAILAND)],
                                    note="Payment per share only. Total and overseas holdings are unavailable."))
    return result
