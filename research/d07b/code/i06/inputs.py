"""TAIEX sources for D07b. Store retrieved payloads only in external D07_WORK/i06."""
from contextlib import chdir
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from inputs_d07 import ROOT, d07, verify
from sources import END, NY, WORK

OUT = ROOT / "i06"
WORKDIR = WORK / "i06"
CACHE = WORKDIR / "inputs"
RAW = "https://raw.githubusercontent.com/"
TWBT = RAW + "kurochu888/twbt/2ef301ccd44c6273d9b99a81066296e240b30b46/"
EARLY = RAW + "taiichiu/trading/208bb1409352e284759192f8d5f9e2ca9e7d4b5e/"
FUND = RAW + "tommyliu2009/tw-fund-flow/0e32395c86ce947aade69ba767493c7c3a92e98c/"
FUT = RAW + "optoptoptopt/taiwan-futures-daily/7916ff0cf7249e935e15a9ce94bc98393b73089e/"
STATIC = {
    "taiwan_daily.json": FUND + "data/daily.json",
    "taiwan_meta.json": FUND + "data/meta.json",
    "fundflow.py": FUND + "scripts/fetch.py",
    "chips.csv": FUT + "data/chips_daily.csv",
    "basis.csv": FUT + "data/basis_daily.csv",
    "tx_notes.md": FUT + "README.md",
    "archive.csv": TWBT + "data/source/index_daily.csv",
    "collection.py": TWBT + "twbt/data/twse_hist.py",
    "history.json": EARLY + "data/taiex_history.json",
    "provenance.py": EARLY + "scripts/collect_taiex_history.py",
    "tx_cost.js": RAW + "wannarun526/stockbacktest/935b13a3232890d893f363ecda8c0bee0b86480f/strategy7.js",
    "spec.md": RAW + "pupss91420/futures-contract-specs/fc4da85a5b3d7179a6ed99dc4e4e9f9075a4d004/README.md",
    "tick.md": RAW + "hongyincyu-design/powerlanguage-txf-backtester/37dfead19e87b0f7a45b4600dfbe7c4a848f023b/README.md",
}


def get(key, url, *, expected=None):
    """Do not follow redirects. Pin all bytes except explicitly validated rolling series."""
    assert url.startswith("https://") and urlsplit(url).hostname in {
        "query1.finance.yahoo.com", "raw.githubusercontent.com", "codeload.github.com"
    }
    assert Path(key).name == key
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / key
    meta = CACHE / f"{key}.meta"
    if not dest.exists():
        r = requests.get(url, headers={"User-Agent": "D07b-public-research/1.0"},
                         timeout=90, allow_redirects=False)
        if r.status_code != 200:
            raise RuntimeError(f"{key} HTTP {r.status_code}")
        row = dict(file=key, url=url, bytes=len(r.content),
                   fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   sha256=sha256(r.content).hexdigest())
        dest.write_bytes(r.content)
        meta.write_text(json.dumps(row, sort_keys=True))
    row = json.loads(meta.read_text())
    buf = dest.read_bytes()
    assert row["url"] == url and row["file"] == key
    assert sha256(buf).hexdigest() == row["sha256"] and len(buf) == row["bytes"]
    if expected is not None:
        assert row["sha256"] == expected, f"Changed input: {key}"
    return buf, row


def acquire():
    """Preserve original fetch receipts on subsequent validations."""
    path = OUT / "sources.csv"
    snapshots = {}
    if path.exists():
        with path.open() as f:
            snapshots = {r["file"]: r for r in csv.DictReader(f)}
    refs = pd.read_csv(BytesIO(d07("t02_sources.csv"))).set_index("file")
    data, rows = {}, []
    yahoo = refs.loc["twii.json", "url"]
    jobs = {**STATIC, "twii.json": yahoo,
            "history_twii.json": yahoo.replace("period1=1230768000", "period1=631152000")}
    items = ("2020-28031", "2023-00888", "2024-30723", "2025-00636", "2025-00711", "2026-00789")
    for name in [*(doc + ".md" for doc in items), "mh-archive-pipeline.tar.gz"]:
        jobs[name] = refs.loc[name, "url"]
    for k, url in jobs.items():
        want = snapshots.get(k, {}).get("sha256") if k in STATIC else None
        if k in refs.index and k != "twii.json":
            want = refs.loc[k, "sha256"]
        data[k], row = get(k, url, expected=want)
        rows.append(row)
    # Verify the exact TX assumptions without running a third-party backtest.
    js = data["tx_cost.js"]
    assert b"--slippage=2" in js and b"costPerTrade: 240" in js
    assert b"entryBar.close + CONFIG.slippage" in js and b"close - CONFIG.slippage" in js
    assert b"| TX | TAIEX Futures | TAIFEX | 1 | NT$200 |" in data["spec.md"]
    assert b"slippage (`1 pt`)" in data["tick.md"] and b"per contract per side" in data["tick.md"]
    return data, rows


def load_d07():
    """Import the unchanged D07 code against its two path-relative metadata files."""
    verify()
    code = WORKDIR / "code"
    code.mkdir(exist_ok=True, parents=True)
    for name in ("t02_sources.csv", "t02_calendar.csv"):
        (code / name).write_bytes(d07(name))
    with chdir(WORKDIR):
        import t02
        import t02_sources
    for mod in (t02, t02_sources, t02.c):
        assert Path(mod.__file__).read_bytes() == d07(mod.__name__ + ".py")
    return t02, t02_sources


def prices(data, rows, src):
    """Validate identical ^TWII marks against D07, then extend the same price series."""
    tapes = {}
    for key in ("twii.json", "history_twii.json"):
        buf = data[key]
        fields = src.normalized("twii.json", buf)
        field_hash = src.semantic_hash("twii.json", buf)
        next(row for row in rows if row["file"] == key)["dates_closes_sha256"] = field_hash
        if key == "twii.json":
            assert field_hash == src.RECEIPTS.loc[key, "field_sha256"]
        series = pd.Series({pd.Timestamp(d): x for d, x in fields}, name="TAIEX")
        assert len(fields) == len(series)
        tapes[key] = series
    scan, yahoo = tapes["twii.json"], tapes["history_twii.json"]
    assert scan.equals(yahoo.loc[scan.index[0]:]) and len(scan) == 4388
    raw = pd.read_csv(BytesIO(data["archive.csv"]), parse_dates=["date"])
    venue = raw.loc[raw.index_code.eq("TAIEX")].set_index("date").close
    old = pd.DataFrame(json.loads(data["history.json"])["daily"])
    old.index = pd.to_datetime(old.date)
    start = yahoo.index[0]
    assert start == pd.Timestamp("1997-07-02")
    before = venue[venue.index < start]
    assert len(before) == 2142 and old.close.equals(before)
    px = pd.concat([before, yahoo]).rename("TAIEX")
    for x in (scan, yahoo, venue, px):
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.index[-1] == END and np.isfinite(x).all() and x.min() > 0
    # Clock discrepancies remain in place. Only diagnose them, never select by return.
    shared = (yahoo - venue).dropna().abs()
    gap = shared[shared > .01]
    only_venue = venue.loc[start:].index.difference(yahoo.index)
    only_yahoo = yahoo.index.difference(venue.index)
    assert len(shared) == 7218 and (len(gap), len(only_venue), len(only_yahoo)) == (4, 125, 3)
    checks = [
        ("D07 identical Yahoo dates and marks", len(scan)),
        ("Pre-Yahoo exact archival matches", len(before)),
        ("Common dates since Yahoo inception", len(shared)),
        ("Absolute gap > 0.01 points", len(gap)),
        ("Venue only", len(only_venue)),
        ("Venue only on Saturday", (only_venue.weekday == 5).sum()),
        ("Yahoo only", len(only_yahoo)),
    ]
    return px, scan, venue, checks, gap.index


def policy(data):
    """Read the D07 universe. Verify each relevant filing and both current reports."""
    act = pd.read_csv(BytesIO(d07("t02_actions.csv")), keep_default_na=False)
    assert act.day.is_unique and act.day.is_monotonic_increasing
    assert set(act.bias) == {"Tighter", "Easier", "Mixed", "Technical", "Bill"}
    # D07 uses a 10am ET sentinel on day-only US headlines.
    tm = act.time_et.replace("", "10:00:00")
    act["et"] = pd.to_datetime(act.day + " " + tm).dt.tz_localize(NY)
    act["taipei"] = act.et.dt.tz_convert("Asia/Taipei")
    for name, buf in data.items():
        if not re.fullmatch(r"20\d{2}-\d+\.md", name):
            continue
        doc = name[:-3]
        stamp = re.search(r"\[FR Doc\. (\S+) Filed (.+?)\]", buf.decode()[-600:])
        assert stamp and stamp[1] == doc
        when = pd.Timestamp(datetime.strptime(stamp[2], "%m-%d-%y; %I:%M %p"), tz=NY)
        row, = act.loc[act.docs.str.split().str[0].eq(doc)].itertuples()
        assert when == row.et and row.clock == "FR"

    reports = {}
    with tarfile.open(fileobj=BytesIO(data["mh-archive-pipeline.tar.gz"]), mode="r|gz") as z:
        for member in z:
            if not member.name.endswith("/data/archive/2026/12/2026-12-19.json"):
                continue
            assert member.isfile() and member.size < 2_000_000
            for story in json.load(z.extractfile(member)):
                if story["guid"] in {"9901089", "9901111"}:
                    assert story["source"] == "FinancialJuice"
                    reports[story["guid"]] = story
    assert "47 entities to trade blacklist" in reports["9901089"]["headline"].lower()
    assert "Megaspeed International Indonesia" in reports["9901111"]["headline"]
    dates = [pd.Timestamp(reports[k]["published_at"]).tz_convert(NY)
             for k in ("9901089", "9901111")]
    assert min(dates) == act.et.iat[-1] and act.clock.iat[-1] == "FJ9901089 FJ9901111"
    assert [d.tz_localize(None) for d in dates] == [
        pd.Timestamp(d) for d in act.news_times_et.iat[-1].split(" / ")]
    return act


def positioning(data, px):
    """Current context only. None of these variables enters a historic signal."""
    fund = pd.DataFrame(json.loads(data["taiwan_daily.json"])).set_index("d")
    meta = json.loads(data["taiwan_meta.json"])
    assert meta["last_trading_day"] == fund.index[-1] == END.date().isoformat()
    assert pd.Timestamp(meta["daily_updated"]) < pd.Timestamp("2026-12-21T03:00Z")
    assert pd.to_datetime(fund.index).equals(px.loc["2026":].index)
    cross = pd.read_csv(BytesIO(data["chips.csv"]), index_col="日期")
    tx = fund.fut_f
    assert len(cross) == 143 and tx.loc[cross.index].eq(cross["外資台指期淨未平倉"]).all()
    basis = pd.read_csv(BytesIO(data["basis.csv"]), index_col="日期")
    assert basis.index[-1] == cross.index[-1] == fund.index[-1]
    s = basis.iloc[-1]
    assert abs(s["加權指數收盤"] - px.iloc[-1]) < .01
    assert np.isclose(s["近月13:30價"] - s["加權指數收盤"], s["13:30對齊價差"], atol=.001)
    return dict(futures_contract=int(s["近月合約"]), futures_at_cash_cut=int(s["近月13:30價"]),
                basis_points_of_index=s["13:30對齊價差"],
                basis_bp=1e4 * s["13:30對齊價差"] / s["加權指數收盤"],
                foreign_tx_net=int(tx.iat[-1]), foreign_tx_5d_change=int(tx.diff(5).iat[-1]),
                foreign_tx_rank_from_short=int(tx.rank().iat[-1]), ytd_n=tx.count(),
                tx_crosschecked_n=len(cross), investment_trust_tx_net=int(fund.fut_t.iat[-1]),
                foreign_cash_5d_twd_bn=fund.f.iloc[-5:].sum() / 10,
                positions_available_by=meta["daily_updated"])


def receipts(rows):
    frame = pd.DataFrame(rows).sort_values("file").set_index("file")
    path = OUT / "sources.csv"
    if path.exists():
        pinned = pd.read_csv(path, index_col="file").fillna("")
        for col in ("url", "dates_closes_sha256"):
            assert frame[col].fillna("").equals(pinned[col]), col
        fixed = frame.dates_closes_sha256.isna()
        assert frame.sha256[fixed].equals(pinned.sha256[fixed])
        frame.to_csv(WORKDIR / "last_fetch.csv")
    else:
        frame.to_csv(path)
