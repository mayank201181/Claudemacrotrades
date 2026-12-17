"""Public inputs for the C14 meeting check. No event from this reconstruction
is used to infer a historical Attention calendar. See meetings.md for gaps.
"""
from __future__ import annotations

import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd

from research.c13.model import external

CUT = "2026-12-16"
NY = "America/New_York"
# C03/C12 -> the names in the event library, migration 016.
G10 = {
    "US_FED": "Fed", "EA_ECB": "ECB", "GB_BOE": "BoE", "CA_BOC": "BoC",
    "JP_BOJ": "BoJ", "NZ_RBNZ": "RBNZ", "AU_RBA": "RBA", "SE_RIKS": "Riksbank",
    "NO_NORGES": "Norges", "CH_SNB": "SNB",
}
BANK = {
    **G10, "KR_BOK": "BoK", "ID_BI": "BI", "TH_BOT": "BoT", "IN_RBI": "RBI",
    "MY_BNM": "BNM", "CN_LPR": "LPR", "TW_CBC": "CBC", "SG_MAS": "MAS", "PH_BSP": "BSP",
}
LIBRARY = {"US_FED": "US_FOMC_DECISION", "EA_ECB": "EZ_ECB", "GB_BOE": "UK_BOE",
           "SE_RIKS": "SE_RIKSBANK"}
BROKER = {
    "BoE": "GBPUSD", "ECB": "EURUSD", "BoJ": "USDJPY", "RBA": "AUDUSD",
    "BoC": "USDCAD", "RBNZ": "NZDUSD", "SNB": "USDCHF", "Norges": "USDNOK",
    "Riksbank": "USDSEK", "MAS": "USDSGD", "BoT": "USDTHB", "LPR": "USDCNH",
}
ECB = {"BI": "IDR", "BSP": "PHP", "BoK": "KRW", "RBI": "INR", "BNM": "MYR"}
PINS = Path(__file__).with_name("meetings_pins.csv")


def fetch(work, online=False):
    """Validate the local cache. Download only the published pins on request."""
    work = external(work)
    work.mkdir(exist_ok=True, parents=True)
    with PINS.open() as f:
        for item in csv.DictReader(f):
            path = work / item["name"]
            url = item["url"]
            if online and not path.exists():
                import requests
                r = requests.get(url, timeout=120, allow_redirects=False,
                                 headers={"User-Agent": "C14 public markets research"})
                if r.status_code != 200:
                    raise ValueError(f"{path.name} unavailable, HTTP {r.status_code}")
                path.write_bytes(r.content)
            if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                if url.startswith("https://raw.githubusercontent.com/"):
                    raise ValueError(f"Commit-pinned source changed: {path.name}")
                # Publishers can add dates or change response metadata.
                warnings.warn(f"{path.name} updated, compare results with archived CSVs")
    return work


def _yahoo(work, pair):
    obj, = json.loads((work / f"{pair}.json").read_text())["chart"]["result"]
    symbol = "DX-Y.NYB" if pair == "DXY" else (pair[3:] if pair.startswith("USD") else pair) + "=X"
    assert obj["meta"]["symbol"] == ("USDCHF=X" if pair == "USDCHF" else symbol)
    ts = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert(NY)
    x = pd.Series(obj["indicators"]["quote"][0]["close"], index=ts).dropna()
    if pair != "DXY":
        x = x[(x.index.hour == 16) & (x.index.minute == 0)]
    x.index = x.index.tz_localize(None).normalize()
    return x[x.index.weekday < 5].loc[:CUT]


def _broker(work, pair):
    """C12 convention. The daily parquet timestamp is the NY bar open."""
    files = sorted(work.glob(f"OANDA_{pair}_{pair}_D_*.parquet"))
    raw = pd.concat([pd.read_parquet(f, columns=["time", "close"]) for f in files],
                    ignore_index=True).sort_values("time")
    t = pd.to_datetime(raw.time, unit="s", utc=True).dt.tz_convert(NY)
    assert (t.dt.hour == 17).all() and (t.dt.minute == 0).all()
    days = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    x = pd.Series(raw.close.to_numpy(), index=days).dropna()
    x = x[x.index.weekday < 5].loc[:CUT]
    if pair not in {"USDCNH", "USDSGD", "USDTHB"}:
        y = _yahoo(work, pair)
        overlap = x.index.intersection(y.index)
        assert len(overlap) >= 4 and (x[overlap] / y[overlap] - 1).abs().max() < .005
        assert y.index.equals(pd.bdate_range("2026-12-02", CUT))
        x = pd.concat([x[x.index < y.index[0]], y])
    if pair.startswith("USD"):
        return pair[3:] + "USD", 1 / x
    return pair, x


def prices(work):
    """USD per home unit, or DXY. Return series and the observation clock."""
    out = {"Fed": ("DXY", _yahoo(work, "DXY"), NY, "17:00", "DXY daily proxy")}
    for bank, pair in BROKER.items():
        symbol, x = _broker(work, pair)
        out[bank] = symbol, x, NY, "17:00", "NY 17"
    # ECB reference date, 14:15 Frankfurt indicative fixing convention.
    raw = pd.read_csv(work / "ecb-all.csv", usecols=["TIME_PERIOD", "CURRENCY", "OBS_VALUE"])
    frame = raw.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    frame.index = pd.to_datetime(frame.index)
    for bank, ccy in ECB.items():
        x = (frame.USD / frame[ccy]).loc[:CUT].dropna()
        out[bank] = ccy + "USD", x, "Europe/Berlin", "14:15", "ECB cross"
    h10 = (work / "h10_ta.htm").read_text()
    assert "Historical Rates for the New Taiwan" in h10
    rows = re.findall(r"<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)", h10)
    days, values = zip(*rows)
    x = pd.Series(1 / np.asarray(values, float), index=pd.to_datetime(days, format="%d-%b-%y"))
    out["CBC"] = "TWDUSD", x.sort_index().loc[:CUT], NY, "12:00", "H10 noon"
    assert set(out) == set(BANK.values())
    for _, x, *_ in out.values():
        assert x.index.is_monotonic_increasing and x.index.is_unique
        assert np.isfinite(x).all() and x.gt(0).all() and x.index[-1] <= pd.Timestamp(CUT)
    return out


def _investing(work):
    """UTC+8 timestamps. Ignore month-only backfills and future placeholders."""
    out = {}
    for year in range(2014, 2027):
        with (work / f"calendar-{year}.csv").open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                event = {"MYR": "MY_BNM", "TWD": "TW_CBC", "CNY": "CN_LPR"}.get(row["Cur."])
                if not event or not row["Actual"] or row["Date"].endswith("-01"):
                    continue
                if not row["Event"].startswith("PBoC Loan Prime Rate" if event == "CN_LPR"
                                                else "Interest Rate"):
                    continue
                key = event, row["Date"]
                assert key not in out
                actual = float(row["Actual"].rstrip("%"))
                move = round(100 * (actual - float(row["Previous"].rstrip("%"))), 4)
                surprise = (round(100 * (actual - float(row["Forecast"].rstrip("%"))), 4)
                            if row["Forecast"] else np.nan)
                stamp = pd.Timestamp(row["Date"] + "T" + row["Time"] + "+08:00").tz_convert("UTC")
                out[key] = move, surprise, stamp.isoformat()
    return out


def _supplements(work, policy):
    """Additional meeting dates, giving archive names alongside every record.
    Never turn effective dates or rate changes into an inferred meeting list.
    """
    # Scheduled-meeting indicators in Weiland & Yeo's replication data.
    # For RBI the early file only covers quarterly reviews and can miss dates.
    for event, tag, stop in (("TH_BOT", "bot", "2011"), ("IN_RBI", "rbi", "2007-04")):
        src = f"boes0-{tag}_meeting_dates.csv"
        items = pd.read_csv(work / src)
        keep = items[f"{tag}_meeting_date_indicator"].eq(1)
        if tag == "bot":
            keep &= items.bot_non_scheduled_meeting_indicator.eq(0)
        for day in items.date[keep]:
            if "2005" <= day < stop:
                yield event, day, src
    for event, name, end in (
        ("PH_BSP", "central_bank_of_the_philippines", "2012"),
        ("CH_SNB", "swiss_national_bank", "2009"),
        ("KR_BOK", "bank_of_korea", "2011"),
    ):
        years = json.loads((work / f"{name}.json").read_text())
        for year, items in years.items():
            if "2005" <= year < end:
                for item in items:
                    day = datetime.strptime(item["end_date"], "%d-%m-%Y").date().isoformat()
                    yield event, day, name + ".json"
    for entry in pd.read_csv(work / "kr6-minutes_tones.csv", sep="|", usecols=["mdate"]).mdate:
        if "2005" <= entry < "2010":
            yield "KR_BOK", entry[:10], "kr6-minutes_tones.csv"
    # Original quarterly statements, plus mid-quarter dates explicitly
    # announced in their closing sections. No inferred meetings in gaps.
    mid = {"100727": "2010-09-16", "101102": "2010-12-16", "110125": "2011-03-17",
           "110503": "2011-06-16", "110726": "2011-09-16", "111025": "2011-12-16",
           "120124": "2012-03-15"}
    for filename in policy:
        dt = datetime.strptime(filename[3:9], "%d%m%y")
        yield "IN_RBI", dt.date().isoformat(), filename
        if dt.strftime("%y%m%d") in mid:
            yield "IN_RBI", mid[dt.strftime("%y%m%d")], filename
    corpus = pd.read_parquet(work / "cbtone.parquet", columns=["bank", "date", "language"])
    for r in corpus[corpus.language == "en"].itertuples():
        if r.bank not in {"mas", "bnm"} or str(r.date) < "2005":
            continue
        # MAS held two regular statements a year through 2023.
        if r.bank == "mas" and str(r.date) in {"2015-01-28", "2022-01-25", "2022-07-14"}:
            continue
        yield ("SG_MAS" if r.bank == "mas" else "MY_BNM"), str(r.date), "cbtone.parquet"
    cal = (work / "macrodrive.yaml").read_text()
    for event, title, start in (("SG_MAS", "MAS Monetary Policy Statement", "2026-07"),
                                ("MY_BNM", "Bank Negara Malaysia Rate Decision", "2026-11"),
                                ("CN_LPR", "PBoC Loan Prime Rate (LPR) Fixing", "2026-07")):
        for line in cal.splitlines():
            if title in line:
                day = line.split('date: "')[1][:10]
                if start <= day <= CUT:
                    if event == "CN_LPR":
                        news = json.loads((work / f"fj-{day[5:]}.json").read_text())
                        assert any("loan prime rate" in r["headline"].lower() for r in news)
                    yield event, day, "macrodrive.yaml"
    # China moved to the monthly one-year LPR pricing regime on this date.
    yield "CN_LPR", "2019-08-20", "bis.csv inception"


def decisions(work):
    """Build the event census before reading any FX data."""
    rows = {}

    def add(event, date, source, release="", delta=np.nan, survey=np.nan,
            market=np.nan, survey_timing="", d03=False):
        key = event, date
        if key in rows or not "2005-01-01" <= date <= CUT:
            raise ValueError(f"Unexpected meeting {key}")
        action = "unknown" if pd.isna(delta) else "hike" if delta > 0 else "cut" if delta < 0 else "hold"
        rows[key] = dict(event=LIBRARY.get(event, event), bank=BANK[event], date=date,
                         source=source, release_utc=release, action=action,
                         delivered_bp=delta, survey_bp=survey, survey_timing=survey_timing,
                         market_bp=market, d03_hike=bool(d03))

    c12 = pd.read_csv(work / "c12.csv", low_memory=False, usecols=[
        "event", "kind", "date", "release_utc", "delivered_bp", "surprise_bp", "d03_passes",
        "fx_pre_date", "fx_5d_pct", "fx_1_pct", "fx_1_date", "fx_5_pct", "fx_5_date"])
    c12 = c12[(c12.kind == "decision") & (c12.date >= "2005")]
    c03 = pd.read_csv(work / "c03.csv", usecols=[
        "event", "release_local_date", "release_utc", "unscheduled", "timing", "actual", "surprise"])
    c03 = c03[c03.event.isin(BANK)].sort_values("release_local_date")
    matched = {(r.event, r.release_local_date): r for r in c03.itertuples() if not r.unscheduled}
    for r in c12.itertuples():
        s = matched.get((r.event, r.date))
        add(r.event, r.date, "C12", r.release_utc, r.delivered_bp, s.surprise if s else np.nan,
            r.surprise_bp, s.timing if s else "", r.d03_passes == 1)
    rates = pd.read_csv(work / "bis.csv").dropna()
    levels = rates.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE").ffill()
    levels.index = pd.to_datetime(levels.index)
    changes = levels.diff().mul(100).round(4)

    def effective_move(event, day):
        """Classify only an independently dated decision via a nearby effective change."""
        t = pd.Timestamp(day)
        dx = changes[event[:2]].loc[t:t + pd.Timedelta(days=1)]
        return dx.sum(min_count=1)

    # Keep unscheduled observations when calculating prior policy levels only.
    c03["move"] = c03.groupby("event").actual.diff().mul(100).round(4)
    for r in c03.itertuples():
        if r.unscheduled or r.event in set(c12.event):
            continue
        date, delta = r.release_local_date, r.move
        if pd.isna(delta):
            delta = effective_move(r.event, date)
        if (r.event, date) in {("PH_BSP", "2016-06-23"), ("ID_BI", "2016-08-19")}:
            delta = np.nan  # change of instrument
        if (r.event, date) in {("NO_NORGES", "2012-03-14"), ("SE_RIKS", "2012-02-16")}:
            delta = -25  # preceding archive gap, BIS effective change
        add(r.event, date, "C03", r.release_utc, delta, r.surprise, survey_timing=r.timing)

    # Scheduled announcement dates in the Foresight Saga replication files.
    # Leave vendor discrepancies on overlapping dates with C03.
    for event, tag, stop in (("NO_NORGES", "norges", "2010-05"), ("SE_RIKS", "riks", "2010")):
        src = f"fx1-policy-meetings-{tag}.csv"
        for item in pd.read_csv(work / src).itertuples():
            day = item.date_announcement[:10]
            fill = event == "SE_RIKS" and day in {"2011-10-27", "2011-12-20"}
            if item.is_scheduled and ("2005" <= day < stop or fill):
                stamp = pd.Timestamp(item.date_announcement).tz_convert("UTC").isoformat()
                add(event, day, src, stamp, round(100*item.rate_change, 4))
    for r in pd.read_csv(work / "irdrates.csv").itertuples():
        if r.bank == "norges" and "2011-07" <= r.date < "2012":
            add("NO_NORGES", r.date, "irdrates.csv", r.time_utc, r.change_bp)
        if r.bank == "riksbank" and r.date == CUT:
            add("SE_RIKS", r.date, "irdrates.csv", r.time_utc, r.change_bp)
    for r in pd.read_csv(work / "forward.csv").itertuples():
        if r.event == "ID_BI" and r.local_date == CUT:
            add("ID_BI", r.local_date, "C03 calendar")
    quotes = _investing(work)
    with PINS.open() as f:
        statements = [p["name"] for p in csv.DictReader(f) if p["name"].startswith("in_")]
    for event, date, src in _supplements(work, statements):
        if event == "SG_MAS" or (event, date) == ("CN_LPR", "2019-08-20"):
            add(event, date, src)
            continue
        delta = effective_move(event, date)
        option = quotes.pop((event, date), None)
        if option is not None:
            move, miss, time = option
            assert np.isclose(move, delta), (date, move, delta)
            add(event, date, src, time, delta, miss, survey_timing="retrospective")
        else:
            add(event, date, src, delta=delta)
    for (event, date), (move, surprise, time) in quotes.items():
        if event == "MY_BNM":
            continue  # statement calendar has priority over vendor-only dates
        add(event, date, "Investing", time, move, surprise, survey_timing="retrospective")
    tw = (work / "taka-TW.json").read_text()
    assert "Discount rate held at 2% at the 17 Sep 2026 meeting" in tw
    add("TW_CBC", "2026-09-17", "taka-TW.json", delta=0)
    return pd.DataFrame(rows.values()).sort_values(["date", "bank"]).reset_index(drop=True), c12
