"""D04 topic 7 public inputs. Raw material stays in work/t07/cache.

The paths, content digests and UTC retrieval times are for the 18 Dec cut.
The yield and FX columns are observations, not reconstructed trading prices.
"""
from datetime import date
from hashlib import file_digest
from io import BytesIO
from zipfile import ZipFile
import json
import re
import tarfile

import numpy as np
import openpyxl
import pandas as pd
import requests

from public_us import CUT, WORK, fetch

CACHE = WORK / "t07" / "cache"
SOURCES = {
    "india.xlsx": (
        "https://raw.githubusercontent.com/AnujSingho/Yield-Curve-Modelling_Indian-Bond-Market-/ba7c5802692625900ac7a215e12342521920f607/India%20Bond%20Yield%20Rate.xlsx",
        "d33d2ade3f992e4ac9359c174db8c17423bc9107118bb580bce622343beb004d", "2026-12-18T00:18:23+00:00"),
    "india_extension.csv": (
        "https://raw.githubusercontent.com/Krish-Arun/Yield_Curve_Prediction/ddab91371db54c68630d0dedae2e6a3295daaa04/data/raw/IN_2Y.csv",
        "4020e1e29a1e1fdc68dc8305daa0473d3a0e78a0325153dc4a37d92b0ff3c5b7", "2026-12-18T00:21:32+00:00"),
    "india_crosscheck.csv": (
        "https://raw.githubusercontent.com/1likepavbhaji/Mtech_phase1/369b905098c41a2b129c4d43e6f8d2d39c6644e2/data/raw/India_2Y.csv",
        "b10ada06165893a2df59f48ddc1f2dbbcc3e935a30182d40544bc4baaf005b35", "2026-12-18T00:18:23+00:00"),
    "india_snapshots.jsonl": (
        "https://raw.githubusercontent.com/AdityaGupta-08/bermuda-market-intel/5b8ee9d4c27afce041b5c90c65a3a8301354f835/data/india_history.jsonl",
        "646d725cb240d3e2a7915c291d86904ef9676a1affa47f46d8fc61d11b9a9e99", "2026-12-18T00:41:47.229214+00:00"),
    "india_method.txt": (
        "https://raw.githubusercontent.com/AdityaGupta-08/bermuda-market-intel/5b8ee9d4c27afce041b5c90c65a3a8301354f835/scripts/fetch_all.py",
        "6062a8bbc74cd7fc1a84a43efdfd0046826071dc3527501ade16979c6666c964", "2026-12-18T00:41:26.785892+00:00"),
    "india_par15.json": (
        "https://raw.githubusercontent.com/WhiteChair/tzofeh/8714cc3667167f647b4d27f884e217422bf63fa9/data/yields.json",
        "16201b547665fb54c519e225828dbc82a9588ca5d9e667482677ca820774a58d", "2026-12-18T00:41:06.287978+00:00"),
    "india_par16.json": (
        "https://raw.githubusercontent.com/WhiteChair/tzofeh/ef02c5ac80fa32c905434d3690893ce499e03e76/data/yields.json",
        "f8d88e3c579684cf487c47e203be3382696d390d0123e5215c074f852621a70c", "2026-12-18T00:41:05.477259+00:00"),
    "sun.csv": (
        "https://raw.githubusercontent.com/AsiaDecoded/Asia-vitals/dac8e5feb4356a529476150590002650864d48be/data/id/djppr/id_yield_daily.csv",
        "6894e32a76e854c854934e5300d2e5160aabde5e2de4f81996d0ee6a5bdb3f97", "2026-12-18T00:19:27+00:00"),
    "id_benchmark.json": (
        "https://raw.githubusercontent.com/black-knight-research/Dashboard/70b79db22898aab4bde0af139e3887b24df277be/indonesia/data/bench.json",
        "db2c4972f5ab41cff69b61627fc6a6c50a6fb9abaab6167cef8fb49dda96e82c", "2026-12-18T00:36:40+00:00"),
    "phei.tgz": (
        "https://codeload.github.com/leonv1602/scraping-ibpa-data/tar.gz/4f5fe2c156eaaf1c3404302f2f6ce3ddc12affd0",
        "b17b432e5cd8e82c63fb8dfc2c65f99b98478d7e601f76c43d55d57ac50e0d33", "2026-12-18T00:26:58+00:00"),
    "cfets.json": (
        "https://raw.githubusercontent.com/black-knight-research/Dashboard/70b79db22898aab4bde0af139e3887b24df277be/china/data/bonds.json",
        "2bf64511c00bb4630eacd48667bccbcdf2ea2284c1ded8875f18f2ce6065a566", "2026-12-18T00:56:26.509616+00:00"),
    "china.json": (
        "https://raw.githubusercontent.com/roll820724-crypto/bond-yield-curve/768a3d3098f6de3624c6aadb8aae7f3977577427/data_gov_ytm.json",
        "654b6812ac04e4984e20d844cf19451e4d33614cd93da23b05d343d980e9325b", "2026-12-18T00:18:56+00:00"),
    "china_check.csv": (
        "https://raw.githubusercontent.com/guido233/YieldScope/3ab74ef0b874cfc8c7c4b415f4b3faeca1e35b49/full_bond_yield_2000_2025.csv",
        "1c4e9cb09a09fcb16187f1bf0f34ab988ee9fc52c6024da23ed5567d5ca598c3", "2026-12-18T00:18:56+00:00"),
    "china_early.csv": (
        "https://raw.githubusercontent.com/AgenticUserJustin4w/china-yield-data-public/75fa78bac79f34acd0262f16d80dfe1c35b2e70b/data/china_10y_yield_combined.csv",
        "e48b887075df78d5516c7198617f44768f9a2f75281464681c7c4e01d8a41967", "2026-12-18T00:23:23+00:00"),
    "fx.csv": (
        "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+INR+CNY.EUR.SP00.A?startPeriod=2008-01-01&endPeriod=2026-12-17&format=csvdata",
        "a5e82e192e1599a1f0d06b9567670414fbddc7b17b66f5307e03bf7352db06b7", "2026-12-18T00:18:54+00:00"),
}


def checked(name):
    """Download only the listed public URL. Never follow redirects or extract a tar."""
    url, sha, _ = SOURCES[name]
    path = CACHE / name
    if not path.is_file():
        CACHE.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with requests.get(url, stream=True, timeout=180, allow_redirects=False) as r:
            if r.status_code != 200:
                raise OSError(f"{name} HTTP {r.status_code}")
            with part.open("wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        with part.open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != sha:
                raise ValueError(f"{name} changed. Inspect source before a new scan.")
        part.replace(path)
    with path.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError(f"Incorrect cache for {name}")
    return path


def india():
    """C12's weekday government-yield series with a longer dated export."""
    early = pd.read_excel(checked("india.xlsx"), usecols=["Date", "2 Year"],
                          index_col="Date")["2 Year"].dropna().sort_index()
    early = early[early.index.weekday < 5]

    def daily(file):
        return pd.read_csv(checked(file), parse_dates=["Date"], date_format="%m/%d/%Y",
                           index_col="Date").sort_index()

    new = daily("india_extension.csv")
    short = daily("india_crosscheck.csv")
    common = short.index.intersection(new.index)
    differences = (short.Price - new.Price).loc[common]
    # The older export ended on 6 Nov. Its final 'Price' is the day's low
    # in the longer history, creating a spurious exact -35 bp trigger.
    assert len(common) == 2163 and differences.ne(0).sum() == 1
    assert differences.abs().idxmax() == pd.Timestamp("2026-11-06")
    assert short.Price.iloc[-1] == new.at[short.index[-1], "Low"] == 6.654
    assert new.at[short.index[-1], "Price"] == 6.870
    new = new[new.index.weekday < 5]
    overlap = new.index.intersection(early.index)
    assert len(overlap) == 3238 and new.Price[overlap].eq(early[overlap]).all()
    y = pd.concat([early, new.Price[new.index > early.index[-1]]], verify_integrity=True)
    # Secondary count after dropping possible repeated holiday marks only
    # where a full OHLC record is available. A genuine flat is possible.
    repeat = new.High.eq(new.Low) & new.Price.diff().eq(0)
    assert repeat.sum() == 72
    return y, y.drop(new.index[repeat])


def india_snapshots():
    """Indicative snapshots only. Nothing here feeds a signal, state or endpoint."""
    rows = [json.loads(line) for line in checked("india_snapshots.jsonl").read_text().splitlines()][-4:]
    assert [r["date"] for r in rows] == [f"2026-12-{day}" for day in range(14, 18)]
    assert all(r["source"] == "Investing.com / TradingEconomics / FRED / cache" for r in rows)
    assert rows[0]["_fetched"] == "2026-12-14T05:41:40.553823Z"
    assert rows[-1]["_fetched"] == "2026-12-17T22:06:11.845721Z"
    marks = [r["yields"][r["tenors"].index("2Y")] for r in rows]
    assert marks == [6.834, 6.830, 6.810, 6.830]
    assert round(100 * (marks[-1] - marks[0]), 2) == -.4
    # Read the public provider's collection method as text only.
    method = checked("india_method.txt").read_text()
    assert "held = {} if rows else hold_spikes(current, tenors, last)" in method
    assert "threshold_bp=25, calm_bp=8, max_holds=3" in method
    # A separate semiannual par curve. Compare dates, never combine levels.
    for day, y in ((15, 6.43), (16, 6.58)):
        archive = json.loads(checked(f"india_par{day}.json").read_bytes())
        row, = [r for r in archive["countries"] if r["code"] == "IN"]
        assert row["source"] == "Financial Benchmarks India G-Sec par yield curve"
        assert row["method"] == "Par yield, semi-annual YTM, percent per annum"
        assert row["asOf"] == f"2026-12-{day}" and row["yields"]["2Y"] == y


def indonesia():
    """DJPPR SUN is the signal. PHEI local 2y is a state variable.

    Keep the separate PHEI fitted 10y for the current cross-check. Never
    splice its different basis into the SUN series, even at the right edge.
    """
    sun = pd.read_csv(checked("sun.csv"), index_col="date", parse_dates=["date"]).y10
    months = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
    pattern = re.compile(r"/Scrape PHEI/[^/]+/Yield-Curve-((\d{1,2})-(\w+)-(\d{4}))\.xlsx$")
    obs = {}
    with tarfile.open(checked("phei.tgz"), "r|gz", bufsize=1 << 20) as tar:
        for member in tar:
            m = pattern.search(member.name)
            if not m or not member.isfile():
                continue
            if member.size > 1_000_000:
                raise ValueError("Unexpected PHEI workbook size")
            day = date(int(m[4]), months.index(m[3]) + 1, int(m[2]))
            raw = tar.extractfile(member).read()
            wb = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
            try:
                rows = wb[m[1]].values
                assert next(rows)[:3] == ("Tenor Year", "IBPA Yield", "Spot-Rate")
                # IBPA yield is a fraction. Spot-Rate is a different column.
                y = {int(r[0]): 100 * float(r[1]) for r in rows if r[0] in (2, 10)}
                assert len(y) == 2 and all(0 < v < 30 for v in y.values())
                if obs.setdefault(pd.Timestamp(day), y) != y:
                    raise ValueError(f"Conflicting Indonesian marks on {day}")
            finally:
                wb.close()
    phei = pd.DataFrame.from_dict(obs, orient="index").sort_index()
    assert len(phei) == 753 and len(sun.index.intersection(phei.index)) == 749
    assert (phei[10] - sun).median().round(4) == .0549
    assert phei.index[-1] == CUT and sun.index[-1] == pd.Timestamp("2026-12-11")
    assert phei.index[-4] == pd.Timestamp("2026-12-14")
    assert phei[10].iloc[-1].round(4) == 8.1236 and phei[10].iloc[-4].round(4) == 8.0337
    assert (phei[10].diff(3).iloc[-1] * 100).round(2) == 8.99
    return sun, phei


def indonesia_marker(sun):
    """Separate benchmark for the dated reading and state. Never extend SUN."""
    raw = json.loads(checked("id_benchmark.json").read_bytes())
    assert raw["updated"] == "2026-12-17T18:00:24.902Z"
    assert "Refinitiv via Naver Finance" in raw["source"]
    quotes = raw["c"]["10Y"]
    assert quotes["last"] == "2026-12-17T08:53:59+07:00"
    ref = pd.Series(quotes["c"], index=pd.to_datetime(quotes["d"]))
    assert len(ref) == 613 and ref.index.is_unique and ref.index.is_monotonic_increasing
    assert quotes["d"][-5:] == ["2026-12-11", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"]
    assert quotes["c"][-5:] == [7.976, 7.976, 7.977, 8.134, 8.135]
    assert ref.diff(3).mul(100).round(1).iloc[-3:].tolist() == [0.1, 15.8, 15.9]
    assert ref.diff().mul(100).round(1).iloc[-1] == .1
    # Both the current and initial date must match to compare a 3-session move.
    basis = (ref - sun).dropna().mul(100)
    assert len(basis) == 608 and round(basis.abs().median(), 2) == 2.1
    starts = ref.index.to_series().shift(3).eq(sun.index.to_series().shift(3))
    moves = pd.DataFrame({"ref": ref.diff(3), "sun": sun.diff(3)}).dropna().mul(100).round(6)
    moves = moves.loc[starts.reindex(moves.index)]
    assert len(moves) == 599 and moves.ge(15).sum().tolist() == [31, 31]
    assert moves.ge(15).all(axis=1).sum() == 16
    return ref


def china():
    """ChinaBond government YTM and a conservative pre-2006 record hurdle."""
    data = json.loads(checked("china.json").read_bytes())
    curve = pd.DataFrame(data["rows"], columns=data["terms"], index=pd.to_datetime(data["dates"]))
    # C12 removes these two non-trading year ends only, retaining make-up sessions.
    repeat = curve.diff().eq(0).all(axis=1)
    assert curve.index[repeat].strftime("%Y-%m-%d").tolist() == ["2017-12-31", "2018-12-31"]
    curve = curve.loc[~repeat, ["2Y", "10Y"]]
    independent = pd.read_csv(checked("china_check.csv"), parse_dates=["日期"], index_col="日期")
    other = independent.loc[independent["曲线名称"].eq("中债国债收益率曲线"), "10年"].dropna()
    overlap = (other - curve["10Y"]).dropna()
    assert len(overlap) == 4288 and overlap.abs().max() < .008
    y = pd.concat([other[other.index < curve.index.min()], curve["10Y"]], verify_integrity=True)
    # The old export repeats a flat number before its first varying observation.
    # Do not count those padded dates as sessions. A hurdle, never a splice.
    old = pd.read_csv(checked("china_early.csv"), index_col="date", parse_dates=["date"]).value
    floor = old.loc["2002-06-06":"2006-02-28"].min()
    assert floor == 2.414 and old.loc["2002-06-07"] == 2.418
    assert y.index[-1] == CUT and y.iloc[-1] == y.min() == 1.4908
    # Check the closest dated cash issue without treating individual bonds as the curve.
    cash = json.loads(checked("cfets.json").read_bytes())
    assert cash["asOf"] == "2026-12-17" and cash["source"].startswith("CFETS cash bond")
    cgbs = [r for r in cash["reg"].values() if r.get("cat") == "CGB" and
            r.get("date") == cash["asOf"] and r.get("ttm") is not None]
    bond = min(cgbs, key=lambda r: abs(r["ttm"] - 10))
    assert (bond["code"], bond["ttm"], bond["mat"]) == ("260023", 9.91, "2036-11-13")
    assert (bond["y"], bond["t"]) == (1.4825, "2026-12-17 17:06:35")
    assert (bond["prevY"], bond["prevDate"]) == (1.5045, "2026-12-16")
    return y, curve["2Y"], floor


def currencies():
    """USD per local unit via synchronous EUR crosses at the ECB reference time."""
    marks = pd.read_csv(checked("fx.csv"), usecols=["TIME_PERIOD", "CURRENCY", "OBS_VALUE"],
                        parse_dates=["TIME_PERIOD"])
    q = marks.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE").dropna()
    assert set(q.columns) == {"USD", "INR", "IDR", "CNY"} and q.gt(0).all().all()
    assert len(q) == 4856 and q.index[-1] == CUT
    return q.USD.to_numpy()[:, None] / q[["INR", "IDR", "CNY"]]


def check_tff():
    """Check C12's onshore exclusion against all annual futures-only market names."""
    names = set()
    for year in range(2010, CUT.year + 1):
        with ZipFile(fetch(f"tff{year}.zip")) as z:
            with z.open(z.namelist()[0]) as f:
                data = pd.read_csv(f, usecols=[0], encoding="latin-1")
                names.update(data.iloc[:, 0].str.strip().str.upper())
    asian = {s for s in names if re.search(r"CHIN|INDIA|INDON|RENMIN|YUAN|RUP(E|I)|\b(INR|IDR|CNY|CNH)\b", s)}
    assert len(asian) == 2 and all("CNH" in s or "OFFSHORE" in s for s in asian)


def load():
    check_tff()
    india_snapshots()
    in2, screened = india()
    sun, phei = indonesia()
    cn10, cn2, floor = china()
    fx = currencies()
    for s in (in2, screened, sun, phei[2], phei[10], cn10, cn2):
        assert s.index.is_unique and s.index.is_monotonic_increasing and s.index[-1] <= CUT
        assert s.between(0, 30).all() and np.isfinite(s).all()
    return {"INR": (in2, in2), "IDR": (sun, phei[2]), "CNY": (cn10, cn2)}, fx, floor, screened
