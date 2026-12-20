"""Read the dated SPX/VIX, ICE BofA OAS and Markit CDX HY archives for D06."""
import csv
from hashlib import file_digest
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from common import CODE, WORK, price
from sources import END, verify

ROOT = WORK / "t10"
SERIES = {"bb": "BAMLH0A1HYBB", "b": "BAMLH0A2HYB", "ccc": "BAMLH0A3HYC"}
LAST = pd.Timestamp("2026-12-17")


def inputs():
    """Download immutable public files only. Keep all raw files outside the report."""
    verify()
    ROOT.mkdir(parents=True, exist_ok=True)
    pins = pd.read_csv(CODE / "t10_sources.csv")
    assert len(pins) == pins.file.nunique() == 19
    for r in pins.itertuples():
        url, path = urlsplit(r.url), ROOT / r.file
        assert url.scheme == "https" and url.hostname == "raw.githubusercontent.com"
        assert re.fullmatch(r"/[^/]+/[^/]+/[0-9a-f]{40}/.+", url.path)
        assert Path(r.file).name == r.file
        if not path.is_file():
            response = requests.get(r.url, timeout=180, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError(f"{r.file}: HTTP {response.status_code}")
            path.write_bytes(response.content)
        with path.open("rb") as f:
            assert file_digest(f, "sha256").hexdigest() == r.sha256, r.file


def match(a, b, n):
    """Require exact OAS equality on all common complete dates and partial columns."""
    diff = a - b
    assert len(diff.dropna()) == n
    assert (diff.abs().max() == 0).all()


def oas():
    """OAS in bp. Reindex to SPX dates before differencing so month-ends add no days."""
    ids = list(SERIES.values())
    old = pd.read_csv(ROOT / "mattdburke_fredgraph.csv", index_col=0, parse_dates=[0],
                      na_values=["."])[ids]
    middle = pd.concat([pd.read_parquet(ROOT / f"johnluo92-fred_{k}.parquet") for k in ids], axis=1)
    current = json.loads((ROOT / "ckamonkoson-cloud_credit.json").read_text())
    assert current["asOf"] == str(LAST.date()) and pd.Timestamp(current["fetchedAt"]) < END.tz_localize(
        "America/New_York") + pd.Timedelta(hours=17)
    d = current["daily"]
    assert all(current["ids"]["oas." + key] == k for key, k in SERIES.items())
    new = pd.DataFrame({k: d["series"]["oas." + key] for key, k in SERIES.items()},
                       index=pd.to_datetime(d["dates"]))
    legacy = {}
    for k in ids:
        f = ROOT / f"fagan2888_{k}.txt"
        text = f.read_text(encoding="latin1").splitlines()
        assert text[1].strip().endswith(k)
        start = next(i for i, v in enumerate(text) if v.split() == ["DATE", "VALUE"])
        legacy[k] = pd.read_csv(f, skiprows=start, sep=r"\s+", index_col=0, parse_dates=[0],
                                encoding="latin1", na_values=["."]).VALUE
    recent = pd.concat([pd.read_csv(ROOT / f"{k}.csv", index_col=0, parse_dates=[0],
                                    na_values=["."]) for k in ids], axis=1)
    match(old, pd.DataFrame(legacy), 5229)
    match(old, middle, 4630)
    match(middle, new, 635)
    match(new, recent, 775)
    checks = json.loads((ROOT / "AdityaGupta-08_credit.json").read_text())["spreads"]
    for key, k in dict(SERIES, hy="BAMLH0A0HYM2").items():
        r = checks[key]
        assert r["series_id"] == k and r["date"] == current["asOf"] and r["prior_date"] == "2026-12-16"
        assert np.allclose(np.array(d["series"]["oas." + key][-2:]) * 100, [r["prior"], r["spread"]])
    panel = pd.concat([old, middle.loc["2022-07-07":"2023-12-18"], new])
    assert panel.index.is_unique and panel.index.is_monotonic_increasing
    assert panel.index[0] == pd.Timestamp("1996-12-31") and panel.index[-1] == LAST
    bp = panel * 100
    assert np.allclose(bp, bp.round(), equal_nan=True)
    bp.columns = list(SERIES)
    return bp.round()


def market_panel():
    """Independent SPX/VIX checks and early warm-up. Shared daily closes from 1998."""
    path = ROOT / "ganraw.csv"
    with path.open(encoding="utf-8-sig") as f:
        head = [next_row for _, next_row in zip(range(6), csv.reader(f))]
    assert [head[3][k] for k in (361, 381)] == ["SPX Index", "IBOXHYAE CBIN Curncy"]
    assert all(head[5][k] == "PX_LAST" for k in (361, 381))
    assert "IBOXHYAE CBIN Curncy,MARKIT CDX HY,USD," in (ROOT / "gandesc.csv").read_text(encoding="latin1")
    panel = pd.read_csv(path, skiprows=6, header=None, usecols=[0, 361, 381],
                        index_col=0, parse_dates=[0], date_format="%m/%d/%Y").sort_index()
    assert panel.index.is_unique
    check_spx = panel[361].dropna()
    check_vix = pd.read_csv(ROOT / "cboe_vix.csv", index_col=0, parse_dates=[0],
                            date_format="%m/%d/%Y").CLOSE
    fred = pd.read_csv(ROOT / "fpanel_vix.csv", index_col=0, parse_dates=[0],
                       na_values=["."]).VIXCLS
    diff = (check_vix - fred).dropna()
    assert len(diff) == 9154 and (diff == 0).all()
    spx = pd.concat([check_spx.loc["1995":"1997"], price("SPX")]).round(2)
    vix = pd.concat([check_vix.loc["1995":"1997"], price("VIX")]).round(2)
    for s in [spx, vix]:
        assert s.index.is_unique and s.index.is_monotonic_increasing
        assert s.index[-1] == END and s.min() > 0
    assert spx.loc["1998":].index.difference(vix.index).empty
    return spx, vix, check_spx, check_vix, panel[381].dropna()


def cdx_pairs(frame, generic):
    """Wider CDX HY means a lower price. Require matched tenors across roll windows."""
    result = pd.DataFrame(index=frame.index)
    spreads = pd.read_csv(ROOT / "cdxhistory.csv", index_col=0, parse_dates=[0]).Close
    info = pd.read_csv(ROOT / "cdx info.csv", index_col=0).iloc[:, :4]
    prices = pd.read_csv(ROOT / "cdx price.csv", header=[0, 1], index_col=0, parse_dates=[0]).iloc[:, :4]
    assert set(prices.columns.get_level_values(1)) == {"PX_MID"}
    prices.columns = prices.columns.droplevel(1)
    assert prices.columns.equals(info.columns)
    assert list(prices.columns) == [f"CDX HY CDSI S{i} 5Y PRC Corp" for i in (34, 33, 32, 31)]
    assert info.loc["Name"].str.startswith("MARKIT CDX.NA.HY.").all()
    assert info.loc["CRNCY"].eq("USD").all()
    assert generic.index[-1] == pd.Timestamp("2026-02-06")
    assert spreads.index[-1] == pd.Timestamp("2024-12-31")
    for series, k in [(generic, "generic_px_change"), (spreads, "generic_spread_bp")]:
        result[k] = (series.reindex(frame.index).to_numpy() - series.reindex(frame.start).to_numpy()).round(4)
    # Flag the entire Mar/Sep 20–27 interval conservatively. Pick the newest
    # series actually marked at both endpoints. No roll splicing or filling.
    changes = prices.reindex(frame.index) - prices.reindex(frame.start).set_axis(frame.index)
    for event, row in frame.iterrows():
        dates = pd.date_range(row.start, event)
        roll = any(t.month in (3, 9) and 20 <= t.day <= 27 for t in dates)
        result.at[event, "roll_window"] = roll
        same = changes.loc[event].dropna()
        if len(same):
            result.at[event, "named_series"] = same.index[0].split()[3]
            result.at[event, "named_px_change"] = round(same.iloc[0], 4)
    gen = result.generic_px_change
    direct = result.generic_spread_bp
    named = result.named_px_change
    use = gen.where(~result.roll_window.astype(bool), named)
    result["cdx_wider"] = use.lt(0).where(use.notna()).astype("boolean")
    assert gen.count() == 38 and named.count() == 9 and direct.count() == 20
    assert (np.sign(gen[direct.notna()]) == -np.sign(direct.dropna())).all()
    assert (np.sign(gen[named.notna()]) == np.sign(named.dropna())).all()
    assert gen.min() > 0 and result.cdx_wider.count() == 37 and not result.cdx_wider.any()
    return result
