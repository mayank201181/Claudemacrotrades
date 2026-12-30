"""Recover D08's pinned prices, date evidence and cash-leg checks outside the checkout."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import pyreadr

from cash import fixed_cash, read_cash

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parents[1]
D08 = "590753c4ef3c796014085b8ae2d3c936c4069d47"
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
FREEZE = "7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834"
END = pd.Timestamp("2026-12-21")

# Require explicit next-quarter language. Preserve near-misses in the coverage ledger.
QUARTERS = {
    "2016-03-24": ("e44e948f9f5895aa", "second-quarter", True),
    "2017-09-21": ("8cbf486e7e7f4824", "Q4", True),
    "2018-03-22": ("321791999f39db46", "debt issue plans", False),
    "2019-03-21": ("133e7b92188faf22", "Q2", True),
    "2020-03-23": ("93bc4c2cf89b5c04", "debt issuance plans", False),
    "2021-09-21": ("0eb67ed2f3580490", "at year-end", False),
    "2022-03-23": ("54b6b3b73c52c344", "Q2", True),
    "2022-09-28": ("c3b24d31baf59a4b", "Debt Sales", False),
    "2023-09-26": ("b8fd8a22bffa89b2", "Fourth Quarter", True),
    "2025-03-24": ("a934af48b4ec8ee7", "2Q", True),
    "2026-03-23": ("5ec6d4d17735ed98", "Q2", True),
}


def blob(rev, path):
    return subprocess.check_output(["git", "-C", str(REPO), "cat-file", "blob", f"{rev}:{path}"])


def d08(work: Path, receipts):
    """Import only the frozen D08 functions, without checking out its branch."""
    assert blob(FREEZE, "research/d08b/rules.md") == blob(D08, "research/d08/confirm_candidates.md")
    assert (PROJECT / "rules.md").read_bytes() == blob(FREEZE, "research/d08b/rules.md")
    os.chdir(PROJECT)
    assert not work.is_relative_to(REPO)
    os.environ["D08_WORK"] = str(work)
    old = work / "pinned"
    old.mkdir(parents=True, exist_ok=True)
    for f in ["sources.py", "news.py", "t09.py", "common.py", "t09_sources.csv", "t09_events.csv"]:
        (old / f).write_bytes(blob(D08, "research/d08/code/" + f))
    (old / "fx.py").write_bytes(blob(C12, "research/c12/code/fx.py"))
    sys.path.insert(0, str(old))
    import sources
    import news
    import t09

    assert sources.END == END
    assert sources.PINS["c12"] == C12
    sources.verify()
    t09.CODE = old  # D08 evidence writes an ID ledger here, outside the checkout.
    sources.CACHE.mkdir(exist_ok=True, parents=True)
    news.CACHE = work.parent / "shared" / "cache"
    assert receipts.loc[receipts.file == "wires.zip", "sha256"].item() == news.PIN
    assert receipts.loc[receipts.file == "wires.zip", "url"].item() == news.URL

    def get(r):
        if r.file == "wires.zip":  # D08 verifies the GitHub release and its SHA.
            return
        if r.file.endswith(".pdf"):  # References only, no machine-extracted measures.
            return
        dest = sources.CACHE / r.file
        if not dest.is_file():
            assert urlsplit(r.url).hostname in ("data-api.ecb.europa.eu", "raw.githubusercontent.com")
            sources.fetch((r.file, r.url, r.sha256))
        assert sha256(dest.read_bytes()).hexdigest() == r.sha256, r.file

    if os.environ.get("D08B_OFFLINE") == "1":
        assert (news.CACHE / "wires.zip").is_file()
        assert all((sources.CACHE / f).is_file() for f in receipts.file if not f.endswith((".pdf", ".zip")))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(get, receipts.itertuples()))
    # D08's own verifier also compares the retained report fragments, plan size,
    # new 10y auction ID, ECB event dates and live marks with their source records.
    t09.acquire()
    recent = t09.evidence()
    t09.price = lambda name: None  # t09.instruments also asks for EURUSD, unused here.
    _, values, _ = t09.instruments(recent)
    return t09, values, old, sources.CACHE, news


def evidence(scan, news, old):
    """A report day is a proxy. It neither timestamps nor certifies a first official release."""
    raw = pd.read_csv(old / "t09_calendar.csv")
    wires = news.headlines(r"(?i)Finanzagentur|German|\bBunds?\b|Debt Agency|Bobl|Schatz",
                           "2000-01-01", END)
    assert str(wires.publication_day.min())[:10] == "2016-01-01"
    rows = []

    def record(month, date, status, provider="", article="", detail="", time=""):
        rows.append(dict(period=month, report_date=date, status=status, provider=provider,
                         article_id=article, evidence=detail, published_utc=time,
                         exact_status="Skip, no certified official timestamp, paired quotes or dated borrow"))

    for year in range(2016, 2027):
        for m in (3, 6, 9, 12):
            month = f"{year}-{m:02d}"
            if month == "2026-12":
                i = raw.loc[raw.article_id == "1pouo0b"].iloc[0]
                record(month, i.day, "Pending", i.provider, i.article_id, i.role, i.published_utc)
                continue
            if m == 12:
                hits = [d for d in scan.ANNOUNCEMENTS if d.startswith(month)]
                if hits:
                    label, prefix, _ = scan.ANNOUNCEMENTS[hits[0]]
                    r = raw.loc[raw.article_id.str.startswith(prefix)].iloc[0]
                    name = "Annual" if year != 2019 else "Green only"
                    record(month, r.day, name, r.provider, r.article_id, label)
                    continue
            else:
                hits = [d for d in QUARTERS if d.startswith(month)]
                if hits:
                    prefix, text, eligible = QUARTERS[hits[0]]
                    matched = wires.loc[wires.article_id.str.startswith(prefix)]
                    assert len(matched) == 1
                    row = matched.iloc[0]
                    assert str(row.publication_day)[:10] == hits[0] and text in row.headline
                    scope = "Quarterly" if eligible else "Ambiguous"
                    if year == 2026:
                        scope = "Quarterly extension"
                    record(month, hits[0], scope, row.provider, row.article_id,
                           "Quarter explicitly named" if eligible else "No explicit next-quarter statement")
                    continue
            record(month, "", "Uncovered" if month == "2026-09" else "No qualifying report")
    df = pd.DataFrame(rows)
    assert len(df) == 44 and df.period.is_unique
    df.to_csv(HERE / "coverage.csv", index=False)
    return df


def market(work):
    receipts = pd.read_csv(HERE / "sources.csv")
    scan, values, old, cache, news = d08(work, receipts)
    covers = evidence(scan, news, old)
    grid = pd.read_csv(cache / "t09_DE_10Y_PAR_DAILY.csv", parse_dates=["Date"])
    grid = pd.DatetimeIndex(grid.Date)
    assert grid.is_monotonic_increasing and grid.is_unique and grid.max() == END
    assert grid[grid >= "2016-01-01"].equals(values.index)

    def aux(name):
        df = pd.read_csv(cache / ("aux_" + name + ".csv"))
        df.index = pd.to_datetime(df.Date, format="%m/%d/%Y")
        return df.Price.reindex(grid)

    earlier = pyreadr.read_r(str(cache / "search_jessicavdberg_bonds_10y.rds"))[None]
    earlier.index = pd.to_datetime(earlier.date)
    eusa = 100 * pd.read_excel(cache / "t09_EUSA10.xlsx", header=1).set_index("Date").Taux
    df = values[["DE_10Y", "EUR_10Y"]].reindex(grid)
    pre = grid[grid < "2016-01-01"]
    df.loc[pre, "DE_10Y"] = earlier.loc[earlier.Name == "Germany_10Yr", "Bond_10Yr"].reindex(pre)
    df.loc[pre, "EUR_10Y"] = eusa.reindex(pre)
    fr = aux("FR_10Y")
    early = grid[grid < "2018-02-01"]
    fr.loc[early] = earlier.loc[earlier.Name == "France_10Yr", "Bond_10Yr"].reindex(early)
    df["DE"] = (100 * (df.EUR_10Y - df.DE_10Y)).round(8)
    df["FR"] = (100 * (df.EUR_10Y - fr)).round(8)
    df["Bobl"] = (100 * (aux("EUR_5Y") - aux("DE_5Y"))).round(8)
    df["EUSA"] = (100 * (eusa.reindex(grid) - df.DE_10Y)).round(8)
    df["trend"] = (df.DE - df.DE.rolling(20).mean()).shift(1)
    df["week"] = df.DE.diff(5).shift(1)
    fixed = fixed_cash(read_cash(cache, receipts), grid, df.EUR_10Y)
    # Compare every broad D08 outcome using the exact entry and exit dates.
    old_events = pd.read_csv(old / "t09_events.csv")
    rows = old_events.loc[(old_events.asset == "EUR10YMinusBund") &
                          old_events["sample"].str.contains("Broader")]
    assert len(rows) == 7
    for _, row in rows.iterrows():
        i = grid.get_loc(pd.Timestamp(row.event))
        for j in (0, 2, 5, 20):
            assert grid[i + j] == pd.Timestamp(row[f"exit_{j}"])
            assert np.isclose(df.DE.iloc[i + j], row[f"level_{j}"], atol=1e-8)
        assert np.isclose(df.DE.iloc[i - 1], row.level, atol=1e-8)
    assert df.DE.loc["2026-12-21"] == 11.99 and df.DE.loc["2026-12-17"] == 9.44
    return df, covers, fixed, cache
