"""Next-meeting Fed pricing for the D06 core PCE scan. No decision outcomes enter."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import re
from urllib.parse import urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from sources import CACHE, CODE, END, NY, PINS, WORK, read_git
from common import price
import rates  # C12, pinned by sources.py and on sys.path via common


DIR = WORK / "t04"
DUE = pd.Timestamp("2026-12-23 13:30:00Z")
JAN = pd.Timestamp("2027-01-27")
DAY = pd.Timedelta(days=1)
ZQ = ("ZQF27", "ZQG27")
FRIDAY = CODE / "t04_friday.csv"


def inputs():
    """Check pinned public inputs. Market history and H.15 use the shared receipts."""
    DIR.mkdir(exist_ok=True, parents=True)
    for row in pd.read_csv(CODE / "t04_sources.csv").itertuples():
        path = DIR / row.file
        host = urlparse(row.url).hostname
        assert path.parent == DIR and row.url.startswith("https://")
        assert host in {"raw.githubusercontent.com", "codeload.github.com",
                        "www.federalreserve.gov", "query1.finance.yahoo.com"}
        if row.source.startswith("C03"):
            name = row.url.split("/" + PINS["c03"] + "/")[1]
            assert name.startswith("research/c03/")
            path.write_bytes(read_git(PINS["c03"], name))
        elif not path.exists():
            # Historical Yahoo responses cannot recover old regularMarketTime
            # metadata after it rolls. Keep the original derived spread receipt.
            if host == "query1.finance.yahoo.com" and FRIDAY.exists():
                continue
            r = requests.get(row.url, allow_redirects=False, timeout=120,
                             headers={"User-Agent": "D06 public macro research/1.0 (FF futures daily)"})
            assert r.status_code == 200, (row.file, r.status_code)
            path.write_bytes(r.content)
        if host != "www.federalreserve.gov":  # rolling HTML checked for the actual schedule below
            assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.file


def forecast():
    sched = pd.read_csv(DIR / "calendar_schedule.csv")
    due = sched[(sched.event == "US_CORE_PCE") & (sched.release_utc == DUE.isoformat().replace("+00:00", "Z"))]
    assert len(due) == 1 and due.status.iat[0] == "scheduled"
    te = json.loads((DIR / "te.json").read_text())
    assert END.date() == pd.Timestamp(te["generatedAt"]).date() and te["timezone"] == "UTC"
    row, = [e for e in te["sheets"]["Next Week"] if e["CountryCode"] == "US"
            and e["Event"] == "Core PCE Price Index MoM" and not e["Actual"]]
    assert pd.to_datetime(row["Date"] + " " + row["Time"], format="%Y-%m-%d %I:%M %p", utc=True) == DUE
    for file, key in (("forexfactory", "ff_148238"), ("myfxbook", "mfb_319261")):
        cal = json.loads((DIR / (file + ".json")).read_text())
        assert END.date() == pd.Timestamp(cal["updated_at"]).date()
        releases = {r["id"]: r for r in cal["events"] if r["country"] == "USD"
                    and pd.Timestamp(r["datetime"]) == DUE and not r["actual"]}
        assert releases[key]["consensus"] == row["Consensus"]
        if file == "forexfactory":
            assert releases["ff_148313"]["title"] == "Final GDP q/q"
            assert releases["ff_148177"]["title"] == "Durable Goods Orders m/m"
    return row["Consensus"], row["Forecast"]


def friday():
    """Reprice from both fields where the original dated replies are cached."""
    if all((DIR / (sym + ".json")).exists() for sym in ZQ):
        marks = {"last": {}, "daily": {}}
        ticks = []
        for sym in ZQ:
            q, = json.loads((DIR / (sym + ".json")).read_text())["chart"]["result"]
            info = q["meta"]
            t = pd.Timestamp(info["regularMarketTime"], unit="s", tz="UTC").tz_convert(NY)
            assert info["symbol"] == sym + ".CBT" and t.date() == END.date()
            assert t.strftime("%H:%M") == "16:59"
            dates = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert(NY)
            assert dates[-1].date() == END.date()
            ticks.append(t.strftime("%H:%M:%S"))
            marks["last"][sym] = 100 - info["regularMarketPrice"]
            marks["daily"][sym] = 100 - round(q["indicators"]["quote"][0]["close"][-1], 4)
        rows = []
        for name, values in marks.items():
            data = {k: pd.Series([v], index=[END]) for k, v in values.items()}
            step = rates.future_strip(data, END, "Fed", JAN)["priced_bp"]
            spread = 100 * (values["ZQG27"] - values["ZQF27"])
            rows.append([END.date(), name, *(ticks if name == "last" else ["", ""]),
                         spread, step, 100 * step / 25])
        pd.DataFrame(rows, columns=["date", "field", "jan_et", "feb_et", "feb_less_jan_rate_bp",
                                   "priced_bp", "hike_pct"]).to_csv(FRIDAY, index=False, float_format="%.10g")
    data = pd.read_csv(FRIDAY, index_col="field", parse_dates=["date"])
    assert data.date.eq(END).all() and np.allclose(data.priced_bp, data.feb_less_jan_rate_bp * 31 / 27)
    assert np.allclose(data.hike_pct, 4 * data.priced_bp) and data.hike_pct.between(70, 100).all()
    return data


def symbol(month):
    return f"ZQ{'FGHJKMNQUVXZ'[month.month - 1]}{month.year % 100:02}"


def ff_rates():
    # C12 H.15 business-day effective funds field, in percent.
    with ZipFile(CACHE / "h15.zip") as f:
        body = f.read("H15_data.xml")
    raw = body.split(b'SERIES_NAME="RIFSPFF_N.B"', 1)[1].split(b"</kf:Series>", 1)[0]
    pairs = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', raw)
    return pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in pairs}).sort_index().loc[:END]


def schedule(events):
    """Use only dates. Price the original March 2020 schedule before the emergencies."""
    assert "March 17-18 (Tuesday-Wednesday)" in (DIR / "20190517.htm").read_text()
    future = (DIR / "20261112.htm").read_text()
    assert "January 26-27 (" in future and "March 16-17 (" in future
    dates = events.loc[(events.event == "US_FED") & events.unscheduled.eq(0), "release_local_date"]
    dates = pd.DatetimeIndex(dates).union(pd.to_datetime(["2020-03-18", JAN, "2027-03-17"]))
    assert dates.to_period("M").is_unique and dates[dates.searchsorted(END)] == JAN
    return dates


def method(pre, meeting, busy):
    """Choose the clean adjacent month giving least leverage where possible."""
    m = meeting.to_period("M")
    before = m - 1 not in busy and m - 1 >= pre.to_period("M")
    after = m + 1 not in busy
    d, r = meeting.day, meeting.days_in_month - meeting.day
    if after and d >= 4 and (not before or d >= r):
        return "post", [m, m + 1]
    if before and r >= 4:
        return "pre", [m - 1, m]
    assert r >= 4
    return ("MTD" if pre.to_period("M") == m else "EFFR"), [m]


def step_bp(kind, k, meeting, leg, effr):
    d, days = meeting.day, meeting.days_in_month
    if kind in ("pre", "post"):
        return 100 * (leg[1] - leg[0]) * days / (d if kind == "post" else days - d)
    if kind == "MTD":
        data = {"ZQ": pd.Series(leg, index=[k]), "ff": effr}
        return rates.fed_strip(data, k, meeting)["priced_bp"]
    # Meeting month has not started. Extrapolate the latest already published EFFR.
    known = effr.loc[:k - DAY]
    assert kind == "EFFR" and k - known.index[-1] <= 5 * DAY and k < meeting.replace(day=1)
    return 100 * (leg[0] - known.iat[-1]) * days / (days - d)


def archive_prob(row):
    """Use all target intervals, including hikes larger than one step."""
    probs = json.loads(row.aggregated_ranges)
    start = int(row.current_target.split("-")[0])
    scale = {"page_asof": 1, "settlement_export": 100}[row.time_basis]
    mass = {int(label.split("-")[0]) - start: value * scale for label, value in probs.items()}
    assert abs(sum(mass.values()) - 100) < .05
    prob = sum(p for shift, p in mass.items() if shift > 0)
    if row.time_basis == "page_asof":
        assert abs(row.agg_p_hike_pct - prob) < .05
    return sum(shift * p / 100 for shift, p in mass.items()), prob


def price_meetings(events, dates):
    """As of last US 2y mark before each print, never using subsequent delivery."""
    schedule_dates = schedule(events)
    busy = set(schedule_dates.to_period("M"))
    curve = pd.read_parquet(DIR / "zq_bars.parquet")
    curve = curve.pivot(index="session_end_date", columns="delivery", values="px")
    curve.index = pd.to_datetime(curve.index)
    chain = [pd.read_parquet(DIR / f"ZQ.c.{i}.parquet") for i in range(3)]
    archive = pd.read_csv(DIR / "fwstay.csv", parse_dates=["us_trade_date", "meeting_date"])
    effr = ff_rates()
    two = price("US2Y")
    positions = two.index.searchsorted(dates) - 1
    meetings = schedule_dates[schedule_dates.searchsorted(dates)]
    rows = []
    with ZipFile(DIR / "pyfedwatch.zip") as book:
        @lru_cache(maxsize=None)
        def contract(sym):
            path, = [f for f in book.namelist() if f.endswith("/contracts/" + sym + ".xlsx")]
            bars = pd.read_excel(BytesIO(book.read(path)), index_col="Date")
            assert bars.index.is_unique and bars.Symbol.eq(sym).all()
            return bars.loc[bars.Volume.gt(0), "Close"]

        for event, i, meeting in zip(dates, positions, meetings):
            pre = two.index[i]
            assert pre < event < meeting
            kind, months = method(pre, meeting, busy)
            symbols = [symbol(m) for m in months]
            k = pre
            if pre < pd.Timestamp("2023-09-15"):
                src = "pyfedwatch"
                prices = [contract(s).at[k] for s in symbols]
            elif pre < pd.Timestamp("2024-08-26"):
                # A UTC day ends after NY close. Take only bars already complete.
                src = "ZQ.c"
                k = pre - DAY
                offsets = [m.ordinal - k.to_period("M").ordinal for m in months]
                assert k.weekday() < 5 and min(offsets) >= 0 and max(offsets) < len(chain)
                prices = [chain[j].at[k, "close"] for j in offsets]
            elif pre < pd.Timestamp("2026-07-29"):
                src = "aistatcharts"
                prices = [curve.at[k, str(m)] for m in months]
            else:
                src = "FedWatch"
                r, = archive.loc[(archive.us_trade_date == pre) & (archive.meeting_date == meeting)].itertuples()
                bp, pct = archive_prob(r)
                kind, symbols = r.time_basis, []
            if src != "FedWatch":
                implied = 100 - np.asarray(prices)
                assert np.isfinite(implied).all()
                bp = round(step_bp(kind, k, meeting, implied, effr), 8)
                pct = np.clip(4 * bp, 0, 100)
            rows.append(dict(event=event, y5_start=two.index[i - 5], y5_end=pre,
                             y5_bp=round(100 * (two.iat[i] - two.iat[i - 5]), 8),
                             meeting=meeting, quote_date=k, source=src, method=kind,
                             contracts=" + ".join(symbols), priced_bp=bp, hike_pct=pct,
                             over70=bool(pct > 70)))
    return pd.DataFrame(rows).set_index("event")
