"""Supplemental audit of disputed regional release clocks. Generates evidence only."""

import csv
import datetime as dt
from hashlib import sha256
import json
from urllib.parse import quote
from zoneinfo import ZoneInfo

from evidence import FACTORY, QDEC, QFX, read, save, source

CHINA = ZoneInfo("Asia/Shanghai")
INDIA = ZoneInfo("Asia/Kolkata")
NEWS = ("Jessica-Zhangyj/dlquant", "6b245fa09cb628f3bcb812f0662bfef520e65fb4")
SINA = ("peter678007/json01", "c5aba578bb0f5bfcb30ad4ed9e6113037384b717")
XAU = ("yiyousiow000814/XAUUSD-Calendar-Agent", "ae0ec72cdc79430b0e806a719496c33c7fded4a3")
MARKET = ("krishanggupta/MarketAnalysis", "35ee534a0dad559ca0aa868f621583dfb3a37969")
FX168 = ("txtcn/data", "01779c64c4bc5e7aac827b0a24de0f37345c5276")
TRADEX = ("kartspar/tradeX", "bf4b8ff492c349302c806ad72b018b911aa694ca")


def utc(value, zone):
    wall_time = dt.datetime.fromisoformat(value).replace(tzinfo=zone)
    return wall_time.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def audit():
    rows = []

    def add(src, line, event, kind, stamp, actual="", forecast="", prior="", snapshot="", check=()):
        data = read(*src)
        raw = data.decode("utf-8-sig").split("\n")[line - 1]
        assert all(part in raw for part in check), (src, line, check)
        rows.append(dict(event=event, evidence=kind, clock_utc=stamp,
                         actual=actual, forecast=forecast, previous=prior, snapshot_utc=snapshot,
                         source=source(*src), line=line, sha256=sha256(data).hexdigest()))

    src = *FACTORY, "forex_factory_history.csv"
    for n in (61977, 70296, 70647, 81932, 86903):
        text = read(*src).decode().split("\n")[n - 1]
        ts, currency, impact, event, actual, survey, prior = next(csv.reader([text]))
        assert currency == "USD" and event in ("Chicago PMI", "Richmond Manufacturing Index")
        add(src, n, event, "Forex Factory calendar", utc(ts, dt.timezone.utc),
            actual, survey, prior, check=("+00:00",))

    for year, numbers in [(2020, [15331]), (2022, [10135, 11665]),
                          (2024, [20303]), (2025, [20227, 20228])]:
        src = *XAU, f"data/Economic_Calendar/{year}/{year}_calendar.csv"
        for n in numbers:
            text = read(*src).decode().split("\n")[n - 1]
            day, _, tm, country, _, event, actual, survey, prior = next(csv.reader([text]))
            name = event.partition("(")[0].strip()
            assert country == "USD" and name in ("Chicago PMI", "Richmond Manufacturing Index")
            add(src, n, name, "second calendar", utc(day + " " + tm, CHINA), actual, survey, prior)

    src = *MARKET, "Input_data/EconomicEventsSheet_sheets_combined.csv"
    for n in [14355, 29370]:
        ts = read(*src).decode().split("\n")[n - 1].partition(",")[0]
        add(src, n, "Chicago PMI", "event schedule", utc(ts, INDIA), check=("Chicago PMI",))

    # The archived commentary dates the article in the body. No claim about the exact minute.
    src = *FX168, quote("mt.sohu.com/FX168财经/18535")
    assert "9月30日" in read(*src).decode().split("\n")[565]
    add(src, 584, "Chicago PMI", "30 Sep 2020 FX168 commentary", "", "62.4",
        check=("提前两个小时发布了芝加哥商业景气指数", "62.4"))

    for stem, n, tag, result, expected, prior in [
        ("20220629", 516, "里奇蒙德联储制造业指数录得-19", "-19", "", ""),
        ("20220727", 431, "里奇蒙德联储制造业指数为0，预期-14，前值-11", "0", "-14", "-11"),
        ("20241128", 415, "MNI芝加哥商业景气指数报40.2，预估45.0", "40.2", "45.0", ""),
        ("20241130", 184, "芝加哥采购经理人指数(PMI)为40.2，预估为44.0", "40.2", "44.0", ""),
        ("20251127", 279, "MNI芝加哥商业景气指数报36.3，预估43.6", "36.3", "43.6", ""),
    ]:
        src = *NEWS, f"data/news/{stem}.csv"
        ts = read(*src).decode().split("\n")[n - 1].partition(",")[0]
        name = "Chicago PMI" if "芝加哥" in tag else "Richmond Manufacturing Index"
        add(src, n, name, "news report, upper bound", utc(ts, CHINA),
            result, expected, prior, check=(tag,))

    src = *SINA, "sina_news_txt/daily/2022-06-29.txt"
    add(src, 70, "Richmond Manufacturing Index", "June 2022 news, unreliable clock",
        "", "-19", "-5", "-9", check=("美国6月里奇蒙德联储制造业指数 -19，预期-5，前值-9",))
    src = *SINA, "sina_news_txt/daily/2025-11-26.txt"
    add(src, 22, "Chicago PMI", "Beijing agenda", utc("2025-11-26 22:45", CHINA),
        check=("以下均为北京时间", "22:45 美国11月芝加哥PMI"))
    src = *TRADEX, "formatted_economic_calendar_2025.txt"
    add(src, 487, "Chicago PMI", "additional calendar", "2025-11-26T14:45:00Z",
        "36.3", "44.3", "43.8",
        check=("November 26, 2025", "14:45 US Chicago PMI  (Nov) 36.3", "44.3", "43.8"))

    for key, rev in [("mfb_318664", "7b3332904f8b13250bacd0080c7b42a222f25690"),
                     ("mfb_318756", "9c25ec4257f06e4faa527120ceba71f12b96be22")]:
        for pin in (rev, QDEC):
            src = QFX, pin, "output/myfxbook_21days.json"
            data = read(*src).decode()
            obj = json.loads(data)
            event, = [e for e in obj["events"] if e["id"] == key]
            assert (obj["updated_at"] < event["datetime"]) == (event["actual"] == "") == (pin == rev)
            assert event["forecast"] == event["consensus"] == ("9.5" if key == "mfb_318664" else "-8")
            add(src, data[:data.index(key)].count("\n") + 1, event["title"], "Myfxbook " + key,
                event["datetime"], event["actual"], event["forecast"], event["previous"],
                obj["updated_at"], check=(key,))
    save("clocks", rows)


if __name__ == "__main__":
    audit()
