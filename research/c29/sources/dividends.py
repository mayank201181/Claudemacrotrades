"""Public payment schedules for C29. No market or FX outcomes.

Run with --cache pointing outside the checkout. The default is offline.
--fetch populates the cache from pinned public mirrors and TWSE. See
dividends.md for scope, definitions, clocks and manual source checks.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import time
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

FIELDS = ("event_id family kind ccy sign date known_date knowledge label amount unit "
          "foreign_share usd_m scale_basis source known_source note metric_known").split()
LAST = "2027-02-27"
CUT = "2026-12-26"
HERE = Path(__file__).resolve().parent
RAW = "https://raw.githubusercontent.com/"
GH = "https://github.com/"
QFI = "https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date={}&selectType=ALLBUT0999&response=json"
MOPS = "ed123698745ed-oss/mops-fetch-test"
MOPS_SHA = "6693a44b58bd1037c0ffd6cfd5fe57902fae545d"
FIN = "wenchiehlee/Python-Actions.FinMind/da3f777581e414b295486fb552c71c87ac47f3db/"
FIN_SCHEDULE = RAW + FIN + "data/stage1_raw/raw_dividend_schedule.csv"
TSMC = (RAW + "mohammedelmejrab/omnistream/f5f5959bf0db5020c6fca04eafd16cd20f79fdf1/"
        "data/real/real-v2/raw/edgar-tsmc/6aa56fbfb6a569b65ccdb4dd6c852027a0c8e787350141d7a6b176019c433d0e.html")
TSMC_REVISION = (RAW + "ShuChun2024/tw-stock-tracker/541feb46e7dac6cbe0d2170ee97e14171013ecd7/"
                 "events.json")
OTC_4749 = RAW + "Sanwanh/twstock-site/68493933094c3f49f2cb56f6340c73ef14f2c842/data/stocks/4749.json"
CNA = (RAW + "agora0/news/6baec69833e12cf1d96d3af4e550bca9ee277619/_posts/_archive/"
       + quote("2026-08-11-CNA-台積電第2季股利維持每股7元-12-10除息.html"))
IDX = ("mitbal/daguerreo-data", "fe396683631694388a7d4be6d946a1e373607eb5")
FILING = ("seoultra/stocks-idx-data", "16c51d3a7a58da0db3ffd57e52a41490071fb530")
KSEI = ("yufyfirdiansyah/ksei-foreign-flow", "182fe8bc600f681b5b2e7a329ee94a8bf4ffefc8")
SET = ("kidchenko/thaidividends", "e815a0af009f105caf51ee3b89189de7ed1cce0c")
KOR = (RAW + "codesquad-members-2023/FineAnts-team-02/49b67fe3af72fda005d5df667ff39d051463f52c/"
       "fineAnts_app/src/main/resources/dividends.tsv")
JP = "sato-kabu/stock-strategy-site"
JP_SHA = "2a06a3c6ee66897fb8075bbbaef934f8e79497ca"


def day(s):
    return date.fromisoformat(str(s))


def number(x):
    return Decimal(str(x))


def units(x):
    """Round only derived cash, once, to a whole unit of the named currency."""
    return str(number(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def event(ccy, code, pay, known, label, source, note, *, knowledge="", amount="",
          unit="", fraction="", metric_known="", known_source="", basis=""):
    day(pay)
    if known:
        day(known)
        assert known <= CUT
    if metric_known:
        day(metric_known)
        assert metric_known <= CUT
    if not knowledge:
        knowledge = "unknown" if not known else ("by" if known <= pay else "post")
    if amount != "":
        assert number(amount) > 0
    if fraction != "":
        assert 0 <= number(fraction) <= 1
    return dict(event_id=f"div_{ccy.lower()}_{code.lower()}_{pay.replace('-', '')}",
                family="dividend", kind="dividend", ccy=ccy, sign=-1, date=pay,
                known_date=known, knowledge=knowledge, label=label, amount=amount,
                unit=(unit or ccy) if amount != "" else "",
                foreign_share=fraction, usd_m="",
                scale_basis=basis or ("gross" if amount != "" else "none"),
                source=source, known_source=known_source, note=note,
                metric_known=metric_known if amount != "" else "")


class Archive:
    def __init__(self, root, fetch=False):
        self.root = Path(root).resolve()
        self.fetch = fetch
        self.root.mkdir(parents=True, exist_ok=True)
        if (self.root / ".git").exists() or self.root.is_relative_to(HERE.parents[2]):
            raise ValueError("Choose a cache outside the repository")

    def local(self, file, url):
        p = self.root / file
        if not p.exists() and self.fetch:
            import requests
            p.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(4):
                if url.startswith("https://www.twse.com.tw/"):
                    time.sleep(4)
                try:
                    r = requests.get(url, timeout=45)
                    r.raise_for_status()
                    if p.suffix == ".json":
                        r.json()
                    p.write_bytes(r.content)
                    break
                except (requests.RequestException, ValueError):
                    if attempt == 3:
                        raise
                    time.sleep(5 * 2**attempt)
        return p

    def read(self, file, url):
        return self.local(file, url).read_text(encoding="utf-8-sig")

    def paths(self, repo, sha, tag, pattern):
        uri = f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
        obj = json.loads(self.read(f"tree_{tag}.json", uri))
        if obj["truncated"] or obj["sha"] != sha:
            raise ValueError("Incomplete or unpinned GitHub tree")
        return [i["path"] for i in obj["tree"] if i["type"] == "blob"
                and re.fullmatch(pattern, i["path"])]

    def git(self, alias, repo, *args):
        p = self.root / (alias + ".git")
        if self.fetch and not p.exists():
            subprocess.run(["git", "clone", "--bare", "--quiet", GH + repo[0] + ".git", str(p)],
                           check=True)
        return subprocess.check_output(["git", "--git-dir=" + str(p), *args],
                                       text=True, encoding="utf-8")

    @lru_cache(maxsize=16)
    def positions(self, d):
        ds = d.strftime("%Y%m%d")
        obj = json.loads(self.read(f"qfi/{d}.json", QFI.format(ds)))
        if not obj.get("data"):
            return {}
        if obj.get("date") != ds or obj["fields"][3] != "發行股數" or "持有股數" not in obj["fields"][5]:
            raise ValueError(f"Unrecognised TWSE schema for {ds}")
        return {e[0].strip(): e for e in obj["data"]}

    def holders(self, d):
        for back in range(11):
            trading = d - timedelta(days=back)
            if trading.weekday() < 5:
                data = self.positions(trading)
                if data:
                    return trading.isoformat(), data
        raise ValueError(f"No TWSE session near {d}")


def friday(announcement):
    d = day(announcement)
    return d - timedelta(days=(d.weekday() - 5) % 7 + 1)


def ownership(cash, issued, foreign, participating=0):
    """Preserve the distinction between company-wide and foreign-only cash."""
    if not issued or not foreign or not (0 < foreign <= issued):
        return (units(cash * participating), "", "gross") if participating else ("", "", "none")
    fraction = f"{number(foreign) / number(issued):.10f}"
    if participating:
        return units(cash * participating), fraction, "gross"
    return units(cash * foreign), fraction, "foreign"



NCCU = "shinbutou/nccu_bigdata"
NCCU_SHA = "4c3a9cceee4709886a963cf0ae372d2506e29170"


def roc(text):
    y, m, d = map(int, re.findall(r"\d+", text))
    return date(y + 1911 if y < 1000 else y, m, d).isoformat()


def nccu(a):
    """Issuer-stamped MOPS releases. Keep only explicit ordinary cash payments."""
    pattern = (r"(?:現金股利|現金股息|現金).{0,5}?(?:發放日|發放日期)"
               r"(?:暫訂|期|擬訂|訂|預訂|預計|為|於|謹訂|:|民國){0,5}"
               r"((?:10\d|201\d|2020)[/年.]\d{1,2}[/月.]\d{1,2})")
    for p in a.paths(NCCU, NCCU_SHA, "nccu", r"databases/detailed_info/\d{4}_10[6-9]\.csv"):
        code = Path(p).name[:4]
        url = f"{RAW}{NCCU}/{NCCU_SHA}/{p}"
        for r in csv.DictReader(io.StringIO(a.read("docs/nccu/" + p, url))):
            title = (r.get("主旨") or "").strip()
            if (re.search("子公司|轉投資|孫公司|重要子|受託|潤泰創新國際|代|原訂|原定", title)
                    or "特別股" in title and "普通股" not in title):
                continue
            s = re.sub(r"\s+", "", unicodedata.normalize("NFKC", r.get("說明") or ""))
            payment = re.search(pattern, s)
            if not payment:
                continue
            pay, ann = roc(payment[1]), roc(r["發言日期"])
            if not 0 < (day(pay) - day(ann)).days < 200:
                continue
            cash_terms = s.split("發放股利種類及金額:")[-1].split("4.除權")[0][:110]
            gross = re.search(r"現金(?:股利|股息|約).{0,32}?(\d{1,3}(?:,\d{3}){2,4})元", cash_terms)
            dps = re.search(r"每(?:普通)?股(?:分派|發放|配發)?(?:現金股利)?(?:新台幣|新臺幣)?(\d{1,3}(?:\.\d+)?)元", cash_terms)
            if "特別股" in cash_terms and "普通股" not in cash_terms:
                continue
            yield (code, pay), (ann, url, int(gross[1].replace(",", "")) if gross else 0,
                               number(dps[1]) if dps else 0, r["發言時間"].strip())


def taiwan(a):
    ledger, times = {}, {}
    for p in a.paths(MOPS, MOPS_SHA, "tw", r".*/TaiwanStockDividend_\d+\.json"):
        url = f"{RAW}{MOPS}/{MOPS_SHA}/{p}"
        doc = json.loads(a.read("raw/" + p, url), parse_float=Decimal)
        for r in doc.get("data", []):
            cash = r["CashEarningsDistribution"] + r["CashStatutorySurplus"]
            pay = r["CashDividendPaymentDate"]
            if not pay or cash <= 0 or pay > LAST:
                continue
            key = r["stock_id"], pay
            facts = (r["AnnouncementDate"], r["CashExDividendTradingDate"],
                     cash, int(r["ParticipateDistributionOfTotalShares"]))
            if key in ledger and ledger[key][:4] != facts:
                raise ValueError(f"Conflicting FinMind rows for {key}")
            ledger[key] = (*facts, url, "")
            times[key] = r["AnnouncementTime"]
    # The mirror script maps AnnouncementDate to its fifth field. See dividends.md.
    for r in list(csv.reader(io.StringIO(a.read("raw_dividend_schedule.csv", FIN_SCHEDULE))))[1:]:
        code, name, ann, ex, pay = r[0], r[1], r[4], r[5], r[9]
        if (code.startswith("0") or not ann or not pay or not ex or pay > LAST
                or ann >= pay or ex >= pay or number(r[16] or "0") <= 0):
            continue
        key = code, pay
        ledger.setdefault(key, (ann, ex, number(r[16]), 0, FIN_SCHEDULE, name))
    notices = {}
    for key, receipt in nccu(a):
        if key not in notices or receipt[0] < notices[key][0]:
            notices[key] = receipt
    for key, (filed, url, gross, dps, _) in notices.items():
        if gross or dps:
            ledger.setdefault(key, (filed, "", dps, 0, url, ""))
    source = a.read("edgar-tsmc.html", TSMC)
    if "January 7, 2027" not in source or "2027年1月7日" not in a.read("cna.html", CNA):
        raise ValueError("TSMC distribution evidence missing")
    for (code, pay), (ann, ex, cash, participating, url, name) in sorted(
            ledger.items(), key=lambda pair: pair[1][0]):
        assert ann < pay and ex < pay
        known, knowledge, proof = ann, "by", ""
        snap = friday(ann)
        clock = times.get((code, pay), "")
        detail = "FinMind filing date may reflect a revision."
        reported = 0
        if (code, pay) in notices:
            filed, receipt, reported, _, filing_time = notices[code, pay]
            if not ex:
                detail = "MOPS issuer disclosure."
            else:
                reported = 0
            if filed <= ann:
                known, knowledge, clock = filed, "exact", filing_time
                if receipt != url:
                    proof = receipt
                    detail = "MOPS release. DPS from FinMind."
        if (code, pay) == ("2330", "2027-01-07"):
            # The company confirmed the calendar before the final amount was set.
            known, knowledge, proof = "2026-08-11", "exact", CNA
            amendments = json.loads(a.read("docs/twnews/tws/events.json", TSMC_REVISION))
            release = next(x for x in amendments["events"] if x.get("stock_id") == code and
                           x.get("date") == "2026-11-25" and "第二季每股現金股利金額" in x.get("title", ""))
            amended = release["description"].split("3.變更後")[1].split("4.變更")[0]
            reported = int(re.search(r"新台幣([\d,]+)元", amended)[1].replace(",", ""))
            assert str(cash) in amended and release["published_date"] == "1151126"
            url = TSMC + "|" + TSMC_REVISION + "|" + url
            snap = day("2026-12-16")
            detail = "Aug 11 board notice. DPS revised Nov 25, published by Nov 26. Record-date ownership."
        stamp, book = a.holders(snap)
        issued = foreign = 0
        if code in book:
            record = book[code]
            issued, foreign = (int(str(v).replace(",", "")) for v in (record[3], record[5]))
            name = record[1].strip()
            url += "|" + QFI.format(stamp.replace("-", ""))
        else:
            stamp = ""
        amount, frac, basis = ownership(cash, issued, foreign, participating)
        if (code, pay) == ("4749", "2026-12-28"):
            # TPEx listing. Both share count and fraction are from a dated
            # snapshot before the shares went ex, not from the TWSE book.
            obj = json.loads(a.read("docs/sanwanh/data/stocks/4749.json", OTC_4749),
                             parse_float=Decimal)
            profile, metrics = obj["profile"], obj["metrics"]
            stamp = metrics["updated_at"][:10]
            assert profile["updated_at"][:10] == stamp == "2026-11-27" and stamp < ex
            issued = int(profile["shares_outstanding"])
            amount, frac, basis = units(cash * issued), str(metrics["foreign_pct"] / 100), "gross"
            detail += f" TPEx snapshot. Gross proxy {issued} issued shares × DPS."
            url += "|" + OTC_4749
        if reported:
            amount, basis = str(reported), "gross"
        note = detail
        if clock:
            note += f" Filed {clock} Taipei."
        if ex:
            note += f" Ex {ex}."
        if cash:
            note += f" TWD {cash:f}/share."
        if participating:
            note += f" Eligible shares {participating}."
        if frac:
            note += (f" Pre-ex foreign {stamp}." if url.endswith(OTC_4749)
                     else f" TWSE foreign incl mainland {stamp}.")
        if basis == "foreign":
            note += " Foreign shares × DPS."
        if (code, pay) == ("2330", "2027-01-07"):
            note += f" {foreign} / {issued} shares. DPS check TWD {units(cash * foreign)}."
        if code == "2330":
            name = "TSMC"
        yield event("TWD", code, pay, known, ("TW " + code + " " + name).strip(), url,
                    note, knowledge=knowledge, amount=amount, fraction=frac, basis=basis,
                    known_source=proof, metric_known=max(ann, stamp))



OLD = "yhzbambu/Lab_project"
OLD_SHA = "aa807b5ee19f3b7f4a5756b0f813785e753bd75c"


def earlier_taiwan(a):
    """Goodinfo-format cash histories, copied to a public archive on 16 Sep 2022.

    No AGM, ex-date, record-day or directorial vote is used as the date of
    disclosure. An actual payment date alone is retrospective evidence.
    """
    pattern = r"other_file/auto_selenium/result/\d{4}_DividendSchedule\.csv"
    for p in a.paths(OLD, OLD_SHA, "oldtw", pattern):
        url = RAW + OLD + "/" + OLD_SHA + "/" + p
        source = csv.reader(io.StringIO(a.read("docs/older/" + p, url)))
        head = next(source)
        if head[9] != "現金股利發放日":
            raise ValueError("Changed historical Taiwan format")
        for r in source:
            if not r[9] or not r[5] or not r[16] or number(r[16]) <= 0:
                continue
            ex = datetime.strptime(r[5].replace("即將除息", ""), "%y'%m/%d").date().isoformat()
            pay = datetime.strptime(r[9].replace("即將發放", ""), "%y'%m/%d").date().isoformat()
            if ex >= pay or pay >= "2022-09-16" or not p.endswith(r[1] + "_DividendSchedule.csv"):
                continue
            yield event("TWD", r[1], pay, "2022-09-16", "TW " + r[1], url,
                        f"Historical payment calendar. Ex {ex}. TWD {r[16]}/share.")


def taiwan_notices(a):
    """Date revisions in the 2011–20 MOPS headline archive.

    An explicit revised payment day takes priority. A headline saying only
    that terms changed can put a later floor on availability. It cannot
    supply an otherwise missing day. Separate holds for rate revisions.
    """
    raw = a.git("nccu", (NCCU, NCCU_SHA), "-c", "core.quotePath=false",
                "grep", "-I", "-E", "股利|股息", NCCU_SHA, "--", "databases/basic_info/")
    changes = defaultdict(list)
    for line in raw.splitlines():
        _, path, content = line.split(":", 2)
        cells = next(csv.reader([content]))
        if len(cells) < 6:
            continue
        code, stamp, clock, title = cells[1], cells[3], cells[4], cells[5]
        title = re.sub(r"\s+", "", unicodedata.normalize("NFKC", title))
        if (re.search("子公司|代本|代重|轉投資|特別股", title)
                or not re.search("現金股利|現金股息|股息發放", title)
                or not re.search("延期|延至|順延|延後|變更|調整|更正|颱風|豪雨", title)
                or not re.fullmatch(r"\d{2,3}/\d{1,2}/\d{1,2}", stamp)):
            continue
        stamp = roc(stamp)
        url = f"{RAW}{NCCU}/{NCCU_SHA}/{quote(path)}"
        match = re.search(r"(?:順延|延至|變更為).{0,18}?(10\d(?:年|/)\d{1,2}(?:月|/)\d{1,2})", title)
        revised = ""
        if match and not re.search("如|若|部分|地區", title):
            revised = roc(match[1])
        rate = re.search("配息率|股利分派比率|配發率|配發比率|現金股利分派率|發放率|每股|股息率|配息比率|發放比率", title)
        if rate:
            tag = "rate"
        elif re.search("颱風|豪雨|順延|延期|延至|延後", title):
            tag = "weather"
        elif re.search("發放日|發放日期|更正", title):
            tag = "terms"
        else:
            continue
        changes[code].append((stamp, clock, url, tag, revised))
    return {code: sorted(items) for code, items in changes.items()}


def revised_taiwan(a):
    ledger = {(r["event_id"].split("_")[2], r["date"]): r for r in taiwan(a)}
    for r in earlier_taiwan(a):
        ledger.setdefault((r["event_id"].split("_")[2], r["date"]), r)
    changes = taiwan_notices(a)
    seen = set()
    for (code, pay), row in ledger.items():
        prior = row["knowledge"] != "post"
        eligible = [(d, tm, url, kind, new) for d, tm, url, kind, new in changes.get(code, [])
                    if (not prior or d >= row["known_date"]) and 0 <= (day(pay) - day(d)).days <= 120
                    and (prior or new and abs((day(pay) - day(new)).days) <= 7)]
        updates = [item for item in eligible if item[3] != "rate"]
        if updates:
            d, tm, url, kind, new = updates[-1]
            seen.add((code, d, new))
            if new and abs((day(pay) - day(new)).days) <= 7:
                if new != pay:
                    row["note"] += f" Replaces {pay}."
                row["date"] = new
                row["event_id"] = "div_twd_" + code + "_" + new.replace("-", "")
                row["knowledge"] = "by" if d <= new else "post"
                row["known_date"] = d
                row["note"] += f" MOPS delay notice {d} {tm} Taipei."
            else:
                row["knowledge"] = "by"
                row["known_date"] = d
                if kind == "weather":
                    row["note"] += f" Weather notice {d}. Original schedule, credit day unresolved."
                    row["knowledge"], row["known_date"], row["scale_basis"] = "unknown", "", "none"
                else:
                    row["note"] += " Later MOPS correction. Dated from update."
            row["known_source"] = url
        if row["amount"] and eligible:
            d, tm, url, kind, _ = eligible[-1]
            if d > row["metric_known"]:
                row["metric_known"] = d
                if kind == "rate":
                    row["source"] += "|" + url
                    row["note"] += f" Rate update {d}."
        yield row
    # An explicit shifted day with no amount is still a dated cash receipt.
    for code, items in changes.items():
        for stamp, clock, url, kind, new in items:
            if not new or (code, stamp, new) in seen or (code, new) in ledger:
                continue
            if not 0 <= (day(new) - day(stamp)).days < 14:
                continue
            seen.add((code, stamp, new))
            yield event("TWD", code, new, stamp, "TW " + code, url,
                        f"MOPS revised credit date after weather closure, {clock} Taipei.")


def local_day(iso, hours):
    return datetime.fromisoformat(iso).astimezone(timezone(timedelta(hours=hours))).date().isoformat()


def thailand(a):
    def read(sha, path):
        return json.loads(a.git("set", SET, "show", sha + ":data/" + path + ".json"),
                          parse_float=Decimal)
    files = "data/set-dividends.json"
    stamps = a.git("set", SET, "log", "--reverse", "--format=%H %cI", SET[1], "--", files)
    observed = {}
    for item in stamps.splitlines():
        sha, raw_stamp = item.split()
        for r in read(sha, "set-dividends"):
            if (r.get("dividendType") == "Cash Dividend" and r.get("paymentDate")
                    and not r.get("tentative") and r.get("amount") and r["amount"] > 0
                    and r.get("currency") == "Baht" and r.get("exDate")):
                observed.setdefault((r["symbol"], r["exDate"], r["paymentDate"], r["amount"]),
                                    (local_day(raw_stamp, 7), sha))
    issuers = {e["symbol"]: e["name"] for e in read(SET[1], "companies")
               if e.get("securityType") == "S" and e.get("market") in ("SET", "mai")
               and not e.get("isIFF") and e.get("sector") not in ("PF&REIT", "REIT")}
    payments = defaultdict(list)
    for r in read(SET[1], "set-dividends"):
        k = r["symbol"], r.get("exDate"), r.get("paymentDate"), r.get("amount")
        code, ex, pay, cash = k
        if (code not in issuers or k not in observed or pay > LAST or ex >= pay or r.get("tentative")
                or r.get("dividendType") != "Cash Dividend" or r.get("currency") != "Baht"):
            continue
        payments[code, pay].append((ex, cash, *observed[k]))
    for (code, pay), groups in sorted(payments.items()):
        ex, cash, stamp, sha = max(set(groups), key=lambda x: (x[2], x[3], x[0], x[1]))
        url = f"{RAW}{SET[0]}/{sha}/{files}"
        note = f"SET/mai. First mirror containing confirmed cash payment, ex {ex}."
        if len(set(groups)) == 1:
            note += f" THB {cash}/share."
        else:
            note += " Multiple lines on one pay date. No aggregation."
        yield event("THB", code, pay, stamp, "SET " + code, url, note)


def idx_archive(a):
    """Date each IDX/KSEI observation by its first matching commit, in Jakarta."""
    lines = a.git("idx", IDX, "log", "--reverse", "--format=@@%H %cI", "-p",
                  IDX[1], "--", "jkse/dividends")
    observed = {}
    for line in lines.splitlines():
        if re.match(r"^@@[0-9a-f]{40} ", line):
            sha, raw_stamp = line[2:].split()
            stamp = local_day(raw_stamp, 7)
        elif line.startswith("+++ b/jkse/dividends/"):
            # The first snapshot uses CODE..csv. Later snapshots use
            # CODE.csv. Preserve the actual path at the observation commit.
            observed_path = line.removeprefix("+++ b/")
            code = Path(observed_path).name.split(".")[0]
        elif re.match(r"^\+\d{4}-", line):
            cells = line[1:].split(",")
            if len(cells) >= 3 and cells[2] and re.fullmatch(r"\d+(?:\.\d+)?", cells[1]):
                observed.setdefault((code, cells[0], cells[2], number(cells[1])),
                                    (stamp, sha, observed_path))
    paths = a.git("idx", IDX, "ls-tree", "-r", "--name-only", IDX[1], "jkse/dividends")
    for path in paths.splitlines():
        code = Path(path).stem
        text = a.git("idx", IDX, "show", IDX[1] + ":" + path)
        for r in csv.DictReader(io.StringIO(text)):
            pay, ex = r["payment_date"], r["ex_date"]
            if (not pay or not ex or len(pay) != 10 or len(ex) != 10 or pay > LAST
                    or not 0 < (day(pay) - day(ex)).days <= 120 or not r["dividend"]):
                continue
            cash = number(r["dividend"])
            if cash <= 0:
                continue
            stamp, sha, original = observed.get((code, ex, pay, cash), ("2026-12-25", IDX[1], path))
            source = f"{RAW}{IDX[0]}/{sha}/{original}"
            yield code, pay, ex, cash, stamp, source, r["dividend_type"]


def notice_day(r):
    """Never infer an announcement from an AGM, accounting or share-basis date."""
    text = r["loc"]
    pattern = (r"(?:KSEI-\d+/JKU/\d+|IDX e-reporting form [^()]{1,70}|announcement dated|letter [^()]{1,55},)"
               r"\s*(?:dated )?\(?(\d{1,2} [A-Za-z]{3,9} \d{4}|\d{4}-\d{2}-\d{2})")
    m = re.search(pattern, text, re.I)
    if m:
        for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(m[1], fmt).date().isoformat()
            except ValueError:
                continue
    # Some issuer releases give the AGM AND the later publication date.
    # Use only a date attached to the notice, publication or summary.
    dated = (r"(?:announced(?: on)?|dated(?: [A-Za-z]+,?)?|article of|published(?: on)?|"
             r"Jakarta,?)\s*(\d{1,2} [A-Za-z]{3,9} \d{4}|\d{4}-\d{2}-\d{2})")
    for m in re.finditer(dated, text + " " + (r.get("note") or ""), re.I):
        token = re.sub(r"\bJuni\b", "June", re.sub(r"\bMei\b", "May", m[1]))
        for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y"):
            try:
                candidate = datetime.strptime(token, fmt).date().isoformat()
            except ValueError:
                continue
            if r["as_of_date"] <= candidate < r["pay_date"]:
                return candidate
    if "Pengumuman Jadwal" in text:
        m = re.search(r"/(20\d{6})-", r["source_url"])
        if m and m[1] == r["as_of_date"].replace("-", ""):
            return r["as_of_date"]
    # Dated standalone schedule notices in the transcribed issuer files.
    # The schema defines as_of_date as announcement date. Do not rely on
    # this when the row could instead refer to a meeting or results report.
    if r.get("source_type") == "company_release" and re.search(
            "announcement of (?:the )?schedule|announcement to the shareholders|"
            "announcement 'Schedule and Distribution|Notice to shareholders: schedule|"
            "announcement of cash dividend payment|Pemberitahuan kepada para pemegang saham",
            text, re.I):
        return r["as_of_date"]
    return ""


SIGNAL = "komunika-mi/the-signal"
SIGNAL_SHA = "f855c65b90f921d910fe672d884bb5237dce19b6"
MONTHS = ("Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember").split()
# Forward issuers, cash amounts as printed in IDX filing summaries. Keep the
# cited precision, including rounded figures. The article is linked in each row.
FORWARD_GROSS = {
    "AMAR": ("41071175135.40", "Rp41.071.175.135,40"),
    "BBRI": ("21090000000000", "Rp21,09 triliun"),
    "BMRI": ("12040000000000", "Rp12,04 triliun"),
    "CITA": ("459400000000", "Rp459,4 miliar"),
    "DVLA": ("89600000000", "Rp89,6 miliar"),
    "GDST": ("48061000000", "Rp48,061 miliar"),
    "GEMS": ("100000000", "USD100 juta"),
    "IBST": ("150004483094.08", "Rp150.004.483.094,08"),
    "IPCM": ("23250000000", "Rp23,25 miliar"),
    "KDSI": ("40500000000", "Rp40,5 miliar"),
    "LPIN": ("28900000000", "Rp28,9 miliar"),
    "NCKL": ("1850000000000", "Rp1,85 triliun"),
    "RDTX": ("61800000000", "Rp61,8 miliar"),
    "SRTG": ("2000000000000", "Rp2 triliun"),
    "UNVR": ("2278873998000", "Rp2.278.873.998.000"),
}


def exchange_articles(a, keys):
    """Match the issuer and payment date in an IDX disclosure digest.

    Restrict to the body and source box of the issuer's own announcement.
    Ignore changes to related warrants and notices giving only a deadline.
    """
    by_code = defaultdict(list)
    for code, pay in keys:
        if pay >= "2026-08-01":
            by_code[code.lower()].append((code, pay))
    notices = {}
    for p in a.paths(SIGNAL, SIGNAL_SHA, "idxpress", r"berita/[^/]*dividen[^/]*\.html"):
        tokens = set(Path(p).stem.split("-"))
        if "waran" in tokens or not tokens.intersection(by_code):
            continue
        url = f"{RAW}{SIGNAL}/{SIGNAL_SHA}/{p}"
        page = a.read("docs/signal/" + p, url)
        stamp = re.search(r'"datePublished":"([^"]+)"', page)
        source = page.split('class="article-source-box"')[-1].split("</div>")[0]
        article = page.split('class="article-body"')[-1].split('class="article-tags"')[0]
        body = " ".join(re.sub(r"<[^>]+>", " ", article).split())
        if not stamp or "/ANNOUNCEMENTSTOCK/From_EREP/" not in source:
            continue
        publication = local_day(stamp[1], 7)
        for ticker in sorted(tokens.intersection(by_code)):
            for code, pay in by_code[ticker]:
                d = day(pay)
                if not 0 < (d - day(publication)).days < 90 or code not in body:
                    continue
                pattern = fr"(?<!\d){d.day} {MONTHS[d.month-1]}(?!\d)"
                clauses = [body[max(0, m.start() - 74):m.start()] for m in re.finditer(pattern, body)]
                if not any(re.search("bayar|cair", line) and "paling lambat" not in line
                           for line in clauses):
                    continue
                filing = re.search(fr"/(\d{{8}})_{code}_(E\w{{3}})_", source)
                if filing and filing[1] != publication.replace("-", ""):
                    continue
                seen = notices.get((code, pay))
                if seen is None or stamp[1] < seen[0]:
                    notices[code, pay] = (stamp[1], url, filing[2] if filing else "", body)
    return notices


def indonesia(a):
    # Use a named, transcribed issuer/KSEI release ahead of the broad mirror.
    ref, corrected = {}, set()
    paths = a.git("banks", FILING, "ls-tree", "-r", "--name-only", FILING[1], "issuers")
    for path in paths.splitlines():
        issuer = json.loads(a.git("banks", FILING, "show", FILING[1] + ":" + path),
                            parse_float=Decimal)
        code = issuer["code"]
        for r in issuer["dividends"]:
            pay, ex = r.get("pay_date"), r.get("ex_date")
            if not pay or not ex or ex >= pay or pay > LAST or not r.get("dps"):
                continue
            corrected.add((code, ex))
            ref[code, pay] = (r, f"{RAW}{FILING[0]}/{FILING[1]}/{path}",
                              issuer.get("currency", "IDR"))
    rows = defaultdict(list)
    for code, pay, ex, cash, stamp, url, kind in idx_archive(a):
        if (code, ex) in corrected and (code, pay) not in ref:
            continue
        rows[code, pay].append((ex, cash, stamp, url, kind))
    pos_path = "data/snapshots/2026-11.json"
    ksei = json.loads(a.git("ksei", KSEI, "show", KSEI[1] + ":" + pos_path))
    assert ksei["date"] == "2026-11-30"
    keys = sorted(set(rows) | set(ref))
    articles = exchange_articles(a, keys)
    for code, pay in keys:
        batch = rows[code, pay]
        known = url = amount = unit = share = metric = proof = ""
        basis = "none"
        if batch:
            ex, cash, known, url, kind = max(batch, key=lambda z: (z[2], z[0]))
        if (code, pay) in ref:
            r, release, currency = ref[code, pay]
            ex, cash, kind = r["ex_date"], r["dps"], r["type"]
            filed = notice_day(r)
            if filed and filed <= pay and (not known or filed < known):
                known, url = filed, release
            else:
                url = release + (("|" + url) if url else "")
            if r.get("total") and currency in {"IDR", "USD"}:
                unit = currency
                amount = units(number(r["total"]) * (10**9 if unit == "IDR" else 10**6))
                # Historical totals may be from a later annual report. No foreign
                # fraction or turnover exposure is inferred from them.
                basis = "none"
            note = f"Filing transcription. {kind}, ex {ex}. IDR {cash}/share."
        else:
            note = f"IDX archive. {kind}, ex {ex}."
            if len(batch) == 1 and pay >= "2026-12-28":
                note += f" IDR {cash}/share."
        if (code, pay) in articles:
            stamp, article, form, body = articles[code, pay]
            released = local_day(stamp, 7)
            if not known or released <= known:
                known, proof = released, article
                note += f" IDX {form or 'filing'} digest dated {stamp[11:19]} WIB."
        if pay >= "2026-12-06" and len(batch) == 1 and code in ksei["tickers"]:
            h = ksei["tickers"][code]
            if pay >= "2026-12-28":
                if (code, pay) not in articles:
                    raise ValueError(f"No issuer statement for {code}")
                amount, displayed = FORWARD_GROSS[code]
                if displayed not in body:
                    raise ValueError(f"Missing distribution in release for {code}")
                unit = "USD" if code == "GEMS" else "IDR"
                share = f"{number(h['f']) / h['sec']:.10f}"
                basis, metric = "gross", max(released, "2026-12-06")
                note += f" Total {displayed}. KSEI Nov 30 foreign share of registered units."
                url = article + "|" + url
            elif (code, pay) not in ref:
                amount, share, basis = ownership(cash, h["sec"], h["f"])
                # The digest validates the date. It need not include the same
                # final DPS (in particular for a USD dividend settled in IDR).
                # Require the archive observation of that exact per-share sum.
                unit, metric = "IDR", max(known, "2026-12-06", batch[0][2])
                note += f" KSEI Nov 30 foreign shares × IDR {cash}/share."
            if share:
                url += f"|{RAW}{KSEI[0]}/{KSEI[1]}/{pos_path}"
        yield event("IDR", code, pay, known, "IDX " + code + " " + kind, url, note,
                    amount=amount, unit=unit, fraction=share, basis=basis, metric_known=metric,
                    known_source=proof)


def korea(a):
    # The dated file supplies a public upper bound only for dates still ahead.
    ledger = {}
    for r in csv.DictReader(io.StringIO(a.read("kr.tsv", KOR)), delimiter="\t"):
        stamp = r["cash_dividend_payment_date"]
        if not stamp or number(r["dividend_per_share"]) <= 0:
            continue
        code = r["ticker_symbol"]
        pay = day(stamp).isoformat()
        if not re.fullmatch(r"\d{6}", code):
            continue
        ledger[code, pay] = event("KRW", code, pay, "2023-11-02", "KRX " + code, KOR,
                                  "FineAnts public payment field. Record "
                                  + day(r["allocation_base_date"]).isoformat()
                                  + f". KRW {r['dividend_per_share']}/share.")
    # The date on each DART receipt and its title must agree. The board
    # resolution date alone would not establish publication. Items 5 to 7
    # supply total consideration, record date and actual scheduled payment.
    text_archive = ("GangMo03/DArt-B_Finance_Team", "6c507e5195880ce77c083ccd6648a4dece588375",
                    "eval/classification_review/review_100/originals/{}/body_0.txt")
    xml_archive = ("mhju0/filing-footnote", "fa526f9e8b4dc3acde9e6eb56abd3a6b517bebd7",
                   "backend/tests/fixtures/events/dart/document/{}.xml")
    for receipt, code, name, issuer, location in [
        ("20230222800377", "035720", "Kakao", "카카오", text_archive),
        ("20261029800803", "017670", "SK Telecom", "SK", text_archive),
        ("20261029800101", "005930", "Samsung Electronics", "삼성전자", xml_archive),
        ("20261029800269", "005380", "Hyundai Motor", "현대자동차", xml_archive),
    ]:
        repo, sha, pattern = location
        path = pattern.format(receipt)
        url = f"{RAW}{repo}/{sha}/{path}"
        raw = a.read(f"docs/krfund/{repo}/{path}", url)
        known = day(receipt[:8]).isoformat()
        assert issuer + "/현금ㆍ현물 배당 결정/(" + known.replace("-", ".") in raw
        if name == "SK Telecom":
            assert "SK텔레콤" in raw
        txt = " ".join(re.sub("<[^>]+>", " ", raw).split())
        dps = re.search(r"1주당 배당금\(원\) 보통주식 ([\d,]+)", txt)[1]
        amount = re.search(r"배당금총액\(원\) ([\d,]+)", txt)[1].replace(",", "")
        record = re.search(r"6\. 배당기준일 (\d{4}-\d\d-\d\d)", txt)[1]
        pay = re.search(r"7\. 배당금지급 예정일자 (\d{4}-\d\d-\d\d)", txt)[1]
        note = f"DART {receipt}, items 3, 5–7. Record {record}. Common KRW {dps}/share."
        if (code, pay) in ledger:
            url += "|" + ledger[code, pay]["source"]
        if name in ("SK Telecom", "Hyundai Motor"):
            note += " Announced gross subject to final entitlement count."
        if name in ("Samsung Electronics", "Hyundai Motor"):
            assert f"종류주식 {dps}" in txt
            note += " Gross includes preferred shares at the same rate."
        if name == "Samsung Electronics":
            note += " Included in KCIF Nov 27 aggregate. Gross only, no incremental exposure."
        ledger[code, pay] = event("KRW", code, pay, known, "KRX " + code + " " + name,
                                  url, note, knowledge="exact", amount=amount, metric_known=known,
                                  basis="none" if name == "Samsung Electronics" else "gross")
    yield from ledger.values()


def japan(a):
    # The label is the start of dividend distribution. Refuse broken OCR,
    # non-dividend dates on the same line, or a different issuer's statement.
    seen = set()
    for p in a.paths(JP, JP_SHA, "jp", r"data/ocr_results/\d{4}\.json"):
        code = Path(p).stem
        url = f"{RAW}{JP}/{JP_SHA}/{p}"
        for r in json.loads(a.read("docs/jp/" + p, url)):
            body = re.sub(r"\s+", "", unicodedata.normalize("NFKC", r.get("body", "")))
            match = re.search(r"配当支払開始予定日(20\d{2})年(\d{1,2})月(\d{1,2})日", body)
            if (not match or "決算短信" not in r["title"] or "訂正" in r["title"]
                    or code not in body[:360] or not r.get("date")):
                continue
            try:
                known, dt = day(r["date"]), date(*map(int, match.groups()))
            except ValueError:
                continue
            if not 0 < (dt - known).days < 100 or dt.weekday() > 4 or (code, dt) in seen:
                continue
            seen.add((code, dt))
            yield event("JPY", code, dt.isoformat(), known.isoformat(), "TSE " + code,
                        url, "Tanshin release. OCR of scheduled dividend payment start.")


def run(archive, out):
    from dividends_records import records
    from dividends_india import additional
    from dividends_tdnet import tdnet
    rows = []
    for collect in (revised_taiwan, indonesia, thailand, korea):
        rows.extend(collect(archive))
    rows.extend(additional())
    support = list(records(archive))
    rows.extend(r for r in support if r["ccy"] != "JPY")
    other = list(japan(archive)) + [r for r in support if r["ccy"] == "JPY"]
    rows.extend(tdnet(archive, other))
    rows.sort(key=lambda r: (r["date"], r["event_id"]))
    if len({r["event_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate issuer/payment date")
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--out", type=Path, default=HERE / "dividends.csv")
    args = p.parse_args()
    run(Archive(args.cache, args.fetch), args.out)
