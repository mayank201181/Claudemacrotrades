"""Core PCE sources and next-meeting pricing. D06 t04_pricing.py at c1de7ecf, extended to 21 Dec."""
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
import rates  # Pinned C12 module on sys.path via common

DIR = WORK / "t01"
DUE = pd.Timestamp("2026-12-23 13:30:00Z")
JAN = pd.Timestamp("2027-01-27")
DAY = pd.Timedelta(days=1)
C03 = PINS["c03"]


def inputs():
    """Check dated public snapshots. The two CBOT quotes have rolling metadata."""
    DIR.mkdir(exist_ok=True, parents=True)
    for row in pd.read_csv(CODE / "t01_sources.csv").itertuples():
        path = DIR / row.file
        host = urlparse(row.url).hostname
        assert path.parent == DIR and row.url.startswith("https://")
        assert host in {"raw.githubusercontent.com", "codeload.github.com",
                        "www.federalreserve.gov", "query1.finance.yahoo.com"}
        if row.source == "C03 public ledger":
            name = row.url.split("/" + C03 + "/")[1]
            assert name.startswith("research/c03/")
            path.write_bytes(read_git(C03, name))
        elif not path.exists():
            other = WORK / "t17" / row.file
            if other.exists() and sha256(other.read_bytes()).hexdigest() == row.sha256:
                path.write_bytes(other.read_bytes())
            else:
                r = requests.get(row.url, allow_redirects=False, timeout=120,
                                 headers={"User-Agent": "D08 public macro research/1.0"})
                assert r.status_code == 200, (row.file, r.status_code)
                path.write_bytes(r.content)
        if host not in {"www.federalreserve.gov", "query1.finance.yahoo.com"}:
            assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.file


def forecast():
    sched = pd.read_csv(DIR / "calendar_schedule.csv")
    due = sched[(sched.event == "US_CORE_PCE") & (sched.release_utc == DUE.isoformat().replace("+00:00", "Z"))]
    assert len(due) == 1 and due.status.iat[0] == "scheduled"
    te = json.loads((DIR / "te_until.json").read_text())
    close = END.tz_localize(NY) + pd.Timedelta(hours=17)
    assert pd.Timestamp(te["generatedAt"]) <= close and te["timezone"] == "UTC"
    row, = [e for e in te["sheets"]["This Week"] if e["CountryCode"] == "US"
            and e["Event"] == "Core PCE Price Index MoM" and not e["Actual"]]
    assert pd.to_datetime(row["Date"] + " " + row["Time"], format="%Y-%m-%d %I:%M %p", utc=True) == DUE
    co = {}
    for file, key in (("forexfactory", "ff_148238"), ("myfxbook", "mfb_319261")):
        cal = json.loads((DIR / f"live_{file}_21days.json").read_text())
        assert pd.Timestamp(cal["updated_at"]) <= close
        releases = {r["id"]: r for r in cal["events"] if r["country"] == "USD"
                    and pd.Timestamp(r["datetime"]) == DUE and not r["actual"]}
        assert releases[key]["consensus"] == row["Consensus"]
        if file == "forexfactory":
            for k, label in (("ff_148313", "Final GDP q/q"), ("ff_148177", "Durable Goods Orders m/m")):
                assert releases[k]["title"] == label
                co[label] = releases[k]["consensus"]
        else:
            co["myfxbook_yy"] = releases["mfb_319265"]["consensus"]
    tv = json.loads((DIR / "global.json").read_text())
    assert pd.Timestamp(tv["fetched"], unit="s", tz="UTC") <= close
    quotes = {e["id"]: e for e in tv["events"] if pd.Timestamp(e["date"]) == DUE and e["actual"] is None}
    assert float(row["Consensus"].rstrip("%")) == quotes["1001653914807"]["forecast"]
    co["tv_yy"] = f'{quotes["1001653914805"]["forecast"]:.1f}%'
    return row["Consensus"], row["Forecast"], co


def live_step():
    """The 16:00 NY bar ends at 17:00. The last-trade field has rolled into Tuesday."""
    data = {}
    for sym in ["ZQF27", "ZQG27"]:
        q, = json.loads((DIR / (sym + ".CBT_1h.json")).read_text())["chart"]["result"]
        assert q["meta"]["symbol"] == sym + ".CBT"
        dates = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert(NY)
        t = END.tz_localize(NY) + pd.Timedelta(hours=16)
        assert dates.is_unique and t in dates
        bar = pd.DataFrame(q["indicators"]["quote"][0], index=dates).loc[t]
        assert 0 < bar.low <= bar.close <= bar.high and bar.volume > 0
        data[sym] = pd.Series([100 - round(bar.close, 4)], index=[END])
    spread = (data["ZQG27"] - data["ZQF27"]).iat[0] * 100
    step = rates.future_strip(data, END, "Fed", JAN)["priced_bp"]
    assert np.isclose(spread * 31 / 27, step)
    assert np.isclose(spread, 18.5), "Dec 21 implied spread changed"
    return spread, step, np.clip(4 * step, 0, 100)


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
                assert all(chain[j].at[k, "volume"] > 0 for j in offsets)
                prices = [chain[j].at[k, "close"] for j in offsets]
            elif pre < pd.Timestamp("2026-07-29"):
                src = "aistatcharts"
                prices = [curve.at[k, str(m)] for m in months]
            else:
                src = "FedWatch"
                r, = archive.loc[(archive.us_trade_date == pre) & (archive.meeting_date == meeting)].itertuples()
                # The historical archive sometimes has a stale target. Check these five
                # base ranges against the latest already announced FOMC upper bound.
                prior = events.loc[events.event.eq("US_FED") &
                                   (events.release_local_date <= str(pre.date()))]
                assert int(r.current_target.split("-")[1]) == round(100 * prior.actual.iloc[-1])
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
