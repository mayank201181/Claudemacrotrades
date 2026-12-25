"""Public Japanese events and minute observations for D06. No executable inputs."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import pandas as pd
import requests

from common import CODE, END, WORK, price
from markets import ohlc
from sources import NY

ROOT = WORK / "t12"
JST = "Asia/Tokyo"
WEEK = pd.Timedelta(days=7)
CUT = (END.tz_localize(NY) + pd.Timedelta(hours=17)).tz_convert(JST)
CLOCKS = {
    "Nankai": "2024-08-08 19:15",
    "Aomori": "2025-12-09 02:00",
    "Sanriku": "2026-04-20 19:30",
    "Hokkaido": "2026-12-19 00:15",
}
PLACES = {
    "三陸沖": "Tohoku", "茨城県沖": "Off Ibaraki", "長野県北部": "North Nagano",
    "静岡県東部": "East Shizuoka", "宮城県沖": "Off Miyagi", "福島県浜通り": "Coastal Fukushima",
    "福島県中通り": "Central Fukushima", "淡路島付近": "Awaji", "熊本県熊本地方": "Kumamoto",
    "熊本県阿蘇地方": "Aso", "内浦湾": "Uchiura Bay", "鳥取県中部": "Central Tottori",
    "茨城県北部": "North Ibaraki", "大阪府北部": "North Osaka", "胆振地方中東部": "Iburi",
    "山形県沖": "Off Yamagata", "福島県沖": "Off Fukushima", "石川県能登地方": "Noto",
    "能登半島沖": "Off Noto", "豊後水道": "Bungo Channel", "日向灘": "Hyuga-nada",
}
SEVERE = {"6弱": "6−", "6強": "6+", "7": "7"}
# The later archive is a hand-checked extension, not evidence of complete coverage.
LATER = [
    ("s32", "2025-07-03 16:13", "Tokara", "6弱", "tokara.md"),
    ("s34", "2025-12-08 23:15", "Aomori", "6強", "aomori.xml / news_20251209.md"),
    ("s58", "2026-06-25 07:30", "Iwate", "6強", "iwate.md / nhk_20260626.md"),
    ("s62", "2026-06-26 22:29", "Yamanashi", "6弱", "nhk_20260703.md"),
    ("s63", "2026-07-28 16:27", "Kumamoto", "7", "kumamoto.htm"),
]
LIVE = CODE / "t12_live_fx.csv"
LIVE_SHA = "804660ecb652a7452c7943a2776dce7e17e2faabee20f93b01af298318097368"


def inputs():
    ROOT.mkdir(exist_ok=True, parents=True)
    receipts = pd.read_csv(CODE / "t12_sources.csv")
    assert receipts.file.is_unique
    for r in receipts.itertuples():
        path = ROOT / r.file
        src = urlsplit(r.url)
        assert Path(r.file).name == r.file and src.scheme == "https"
        assert src.hostname in {"raw.githubusercontent.com", "www.mof.go.jp", "query1.finance.yahoo.com"}
        if not path.exists():
            if r.file == "usdjpy_minute.json" and LIVE.exists():
                # The minute feed rolls off. Use the dated return receipt on later replays.
                continue
            res = requests.get(r.url, timeout=60, allow_redirects=False,
                               headers={"User-Agent": "D06-public-research/1.0"})
            if res.status_code != 200:
                raise RuntimeError(f"{r.file} HTTP {res.status_code}")
            path.write_bytes(res.content)
        if src.hostname != "www.mof.go.jp":
            assert sha256(path.read_bytes()).hexdigest() == r.sha256, r.file
    # Validate the exact fields used from the two rolling ministry pages.
    require("xtks.txt", "(None, time(15))", '("2024-11-05"), time(15, 30)')
    require("jgb_qa.html", "closing time (3pm)", "9:30 a.m. on the next business day")


def require(filename, *text):
    data = (ROOT / filename).read_text()
    assert all(fragment in data for fragment in text), filename
    return data


def interventions():
    """Read MoF reported operations. Do not infer intraday intervention times."""
    dates = {}
    with (ROOT / "mof_intervention.csv").open(encoding="cp932") as f:
        rows = list(csv.reader(f))
    assert any("100 million Yen" in x[0] for x in rows if len(x))
    for row in rows:
        if len(row) < 9 or not row[5].isdigit() or not row[8].startswith("the US dollar"):
            continue
        if row[3].isdigit():
            year = row[3]
        if row[4]:
            month = row[4]
        if int(year) < 2011:
            continue
        date = pd.to_datetime(f"{year}-{month}-{row[5]}", format="%Y-%b-%d")
        sign = 1 if "Japanese yen (bought)" in row[8] else -1
        dates[date] = sign * int(row[6].replace(",", ""))
    published = pd.Series(dates).sort_index()
    assert published.at[pd.Timestamp("2011-03-18")] == -6925
    july = published.loc["2026-07-28":"2026-08-04"]
    assert july.index.strftime("%Y-%m-%d").tolist() == ["2026-07-30", "2026-07-31", "2026-08-03"]
    assert list(july) == [79756, 55523, 18714]
    return july.sum() / 10000


def calendar():
    """Intensity episodes and both kinds of named advisory form distinct lists."""
    require("shiwaku_readme.md", "1919〜2024年", "YYYYMMDDhhmmss")
    raw = json.loads((ROOT / "shiwaku_events.json").read_bytes())
    codes = pd.DataFrame(raw["events"], columns=raw["fields"])
    assert codes.id.max().startswith("20241229") and raw["minShindo"] == "3"
    codes = codes[codes.id.ge("20110101") & codes.shindo.isin(SEVERE)].sort_values("id")
    assert codes.id.is_unique
    events = []
    for r in codes.itertuples():
        t = pd.to_datetime(r.id, format="%Y%m%d%H%M%S").tz_localize(JST)
        events.append((t, PLACES[r.name], SEVERE[r.shindo], f"shiwaku_events.json {r.id}"))
    assert len(events) == 35 and events[0][0] == pd.Timestamp("2011-03-11 14:46:18", tz=JST)
    chronology = require("chronology.txt", "2024-08-08T19:15", "2025-12-09T02:00", "2026-04-20T19:30")
    tokara = require("tokara.md", "2025-07-03", "震度6弱")
    tokara = re.sub(r"<rt>.*?</rt>|<[^>]*>", "", tokara)
    assert re.search("午後4時じ?13分", tokara)
    require("news_20251209.md", "2025-12-09", "震度6強", "北海道・三陸沖後発地震注意情報")
    require("aomori.xml", "2025-12-08T23:15:00+09:00", "2025-12-09T02:00:00+09:00",
            "北海道・三陸沖後発地震注意情報を発表")
    require("iwate.md", "2026-06-25", "午前7時半", "震度6強")
    require("nhk_20260626.md", "25日岩手県沖")
    require("nhk_20260703.md", "先月26日に山梨県で最大震度6弱")
    require("kumamoto.htm", "2026年07月28日16時27分", "\n７\n")
    for key, date, place, intensity, source in LATER:
        line, = [s for s in chronology.splitlines() if f'id:"{key}"' in s]
        assert date.replace(" ", "T") in line and "震度" + intensity in line
        events.append((pd.Timestamp(date, tz=JST), place, SEVERE[intensity], source + " + " + key))
    # Assign each observation to the first seven-day window that contains it.
    # A later tremor inside a window never moves the window's end.
    rows = []
    for t, place, severity, source in events:
        if not rows or t >= start + WEEK:
            start = t
        rows.append(dict(kind="Quake", name=place, intensity=severity, trigger=t,
                         anchor=start, included=t == start, evidence=source))
    assert sum(x["included"] for x in rows) == 24
    require("nankai.html", "2024年8月8日", "巨大地震注意")
    # Read only the recorded identifier and archive time, never fetch an embedded link.
    thread = json.loads((ROOT / "nankai_thread.json").read_bytes())
    assert "巨大地震注意" in thread["title"]
    bulletin, = [s for s in thread["lines"] if "202408081915_rinji.html" in s["text"]]
    posted = pd.Timestamp(bulletin["created"], unit="s", tz="UTC")
    assert pd.Timedelta(0) < posted - pd.Timestamp(CLOCKS["Nankai"], tz=JST) < pd.Timedelta("1h")
    require("nhk_20260420.md", "20日午後4時52分", "午後7時半", "北海道・三陸沖後発地震注意情報")
    require("nhk_20261219.md", "19日午前0時15分", "北海道東方沖", "北海道・三陸沖後発地震注意情報")
    require("nhk_20261218.md", "日銀", "金融政策決定会合")
    evidence = ["nankai.html + nankai_thread.json + s27", "aomori.xml + s42", "nhk_20260420.md + s55", "nhk_20261219.md"]
    for (name, date), source in zip(CLOCKS.items(), evidence, strict=True):
        t = pd.Timestamp(date, tz=JST)
        rows.append(dict(kind="Notice", name=name, intensity="", trigger=t, anchor=t,
                         included=t + WEEK <= CUT, evidence=source))
    frame = pd.DataFrame(rows)
    assert frame.trigger.max() <= CUT and frame.loc[~frame.included & frame.kind.eq("Notice"), "name"].tolist() == ["Hokkaido"]
    frame.sort_values("trigger").to_csv(CODE / "t12_calendar.csv", index=False)
    return frame[frame.included].copy(), frame.iloc[-1]


def minute_data(t):
    file, = ROOT.glob(f"OANDA_USDJPY_USDJPY_1_{t:%Y-%m}-01*parquet")
    q = pd.read_parquet(file)
    # Minute timestamps give bar opens. All event-time marks below are BAR ENDS.
    q.index = pd.to_datetime(q.time, unit="s", utc=True).dt.tz_convert(JST) + pd.Timedelta(minutes=1)
    assert q.index.is_unique and q.index.is_monotonic_increasing
    ny = q.index.tz_convert(NY)
    last = q.close.loc[(ny.hour == 17) & (ny.minute == 0)]
    last.index = last.index.tz_convert(NY).tz_localize(None).normalize()
    match = (last - price("USDJPY")).dropna()
    assert len(match) > 19 and match.abs().max() < 1e-8
    return q


def minute_reactions(x, t):
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert (x.reindex(pd.date_range(t - pd.Timedelta("1min"), periods=63, freq="min")) > 0).all()
    def move(n, offset=0):
        a = t + pd.Timedelta(minutes=offset)
        return round(1e4 * (x.at[a+pd.Timedelta(minutes=n)] / x.at[a] - 1), 7)
    return dict(m1_bp=move(1), m15_bp=move(15), m60_bp=move(60),
                earlier60_bp=move(60, -1), later60_bp=move(60, 1))


def notice_fx():
    rows = []
    for name, stamp in CLOCKS.items():
        t = pd.Timestamp(stamp, tz=JST)
        if t + WEEK <= CUT:
            x = minute_data(t).close
            row = minute_reactions(x, t)
            row["exact_week_pct"] = 100 * (x.at[t + WEEK] / x.at[t] - 1)
        else:
            path = ROOT / "usdjpy_minute.json"
            if path.exists():
                item, = json.loads(path.read_bytes())["chart"]["result"]
                assert item["meta"]["symbol"] == "JPY=X" and item["meta"]["dataGranularity"] == "1m"
                idx = pd.to_datetime(item["timestamp"], unit="s", utc=True).tz_convert(JST)
                x = pd.Series(item["indicators"]["quote"][0]["close"], index=idx+pd.Timedelta(minutes=1))
                x = x.loc[:CUT]
                assert abs(x.at[CUT] - price("USDJPY").at[END]) < 1e-7
                row = minute_reactions(x, t)
                row["to_ny17_bp"] = round(1e4*(x.at[CUT] / x.at[t] - 1), 7)
                pd.DataFrame([dict(notice_JST=stamp, **row)]).to_csv(LIVE, index=False)
            else:
                assert sha256(LIVE.read_bytes()).hexdigest() == LIVE_SHA
                row, = pd.read_csv(LIVE).to_dict("records")
                assert row.pop("notice_JST") == stamp
        rows.append(dict(name=name, notice_JST=stamp, **row))
    results = pd.DataFrame(rows).set_index("name")
    results.to_csv(CODE / "t12_notice_fx.csv", float_format="%.9g")
    assert (results.m60_bp < 0).all() and results.exact_week_pct.gt(0).sum() == 2
    return results


def tohoku_low(t):
    """First complete post-event minute through the last complete minute by 168h."""
    q = minute_data(t)
    x = q.low.loc[t.ceil("min")+pd.Timedelta(minutes=1):t+WEEK]
    tmin = x.idxmin() - pd.Timedelta(minutes=1)
    low = x.min()
    ny_day = (tmin.tz_convert(NY).tz_localize(None) - pd.Timedelta(hours=17)).ceil("D")
    assert tmin == pd.Timestamp("2011-03-17 06:20", tz=JST)
    assert ohlc("USDJPY").at[ny_day, "low"] == low
    return 100 * (low / price("USDJPY").at[pd.Timestamp("2011-03-10")] - 1)
