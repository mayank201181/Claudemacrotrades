"""D08b 1. Rebuild the frozen D08 panel and the WTI transfer from public receipts.

See README.md. Prices, the full headline archive and all imported D08 files stay
outside the repository. Only the user-specified D08 and its C12 dependency run.
"""
import csv
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
HOME = HERE.parents[1]
REPO = HOME.parents[1]
WORK = Path(os.environ["D08B_OIL_WORK"]).resolve()
WIRE = Path(os.environ.get("D08B_WIRES", WORK / "cache" / "wires.zip")).resolve()
assert not WORK.is_relative_to(REPO) and not WIRE.is_relative_to(REPO)
D08 = "590753c4ef3c796014085b8ae2d3c936c4069d47"
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
FREEZE = "7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834"
END = pd.Timestamp("2026-12-21")
OTHER = WORK / "other"
CODE = WORK / "d08"
os.environ.update(D08_WORK=str(WORK), MPLBACKEND="Agg", MPLCONFIGDIR=str(WORK / "mpl"))


def git_content(rev, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{rev}:{path}"])


def d08():
    """Restore only the required pinned routines. Run from the D08b root."""
    os.chdir(HOME)
    original = git_content(D08, "research/d08/confirm_candidates.md")
    assert original in git_content(FREEZE, "research/d08b/rules.md")
    for rev, base, dest, files in [
        (D08, "d08", CODE, "common.py sources.py markets.py t05_inputs.py t05.py news.py "
         "t05_sources.csv position_check.csv"),
        (C12, "c12", WORK / "refs/research/c12/code", "fx.py early_fx.py tff.py")
    ]:
        dest.mkdir(parents=True, exist_ok=True)
        for file in files.split():
            (dest / file).write_bytes(git_content(rev, f"research/{base}/code/{file}"))
    sys.path.insert(0, str(CODE))
    import sources
    sources.CODE = CODE
    assert sources.END == END and sources.PINS["c12"] == C12
    sources.OUTPUT.mkdir(parents=True, exist_ok=True)
    import news
    import markets
    import t05
    import t05_inputs
    if not WIRE.exists():
        news.CACHE = WIRE.parent
        if WIRE != news.CACHE / "wires.zip":
            raise FileNotFoundError(WIRE)
        news.wires()
    return markets, t05_inputs, t05


def receipts():
    """No redirects. The D08 headline downloader handles its own signed release hop."""
    allowed = {"raw.githubusercontent.com", "api.github.com", "query1.finance.yahoo.com",
               "www.eia.gov", "www.cftc.gov"}
    with (HERE / "sources.csv").open() as f:
        for row in csv.DictReader(f):
            file = row["file"]
            path = WIRE if file == "wires.zip" else WORK / file
            url = urlsplit(row["url"])
            if path != WIRE:
                assert path.resolve().is_relative_to(WORK)
                assert url.scheme == "https" and url.hostname in allowed
                if not path.exists():
                    r = requests.get(row["url"], timeout=120, allow_redirects=False,
                                     headers={"User-Agent": "D08-public-research/1.0"})
                    if r.status_code != 200:
                        raise RuntimeError(f"{file}, HTTP {r.status_code}")
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(r.content)
            with path.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            if digest != row["sha256"]:
                # Yahoo metadata, CFTC YTD and EIA headers can change. Check the
                # actual dated data against normalized panel hashes and dated rows.
                if url.hostname not in ("query1.finance.yahoo.com", "www.eia.gov", "www.cftc.gov"):
                    raise ValueError(f"Source changed: {file}")
                print(f"{file}: checking dated values")


def costs():
    """Dated, illustrative one-barrel round trip. No assumption of executable quotes."""
    meta = json.loads((OTHER / "cost_commit.json").read_text())["commit"]["committer"]
    assert meta["date"].startswith("2026-11-02")
    assert "spreads_in_period.median(skipna=True) / 2.0" in (OTHER / "costs.py").read_text()
    assert "self.price_slippage * block_price_multiplier" in (OTHER / "instruments.py").read_text()
    spread = pd.read_csv(OTHER / "spreadcosts.csv", index_col=0).SpreadCost
    terms = pd.read_csv(OTHER / "instrumentconfig.csv", index_col=0)
    result = {}
    for k in ["BRENT_W", "BRENT-LAST", "CRUDE_W"]:
        t = terms.loc[k]
        assert t.Pointsize == 1000 and t.PerTrade == t.Percentage == 0 and t.Currency == "USD"
        result[k] = dict(half=spread[k], commission=t.PerBlock, size=int(t.Pointsize),
                         round_trip=2*(spread[k]+t.PerBlock/t.Pointsize))
    return result


def brent(markets, inputs, t05):
    markets.yahoo("Brent").rename_axis("date").rename("value").to_csv(markets.OUTPUT / "Brent.csv")
    p, _, checks = inputs.panel()
    e = t05.events(p)
    t05.evidence(p, e)
    dates, _ = inputs.listed()
    # Listed last trade where supplied. Earlier switches come from D08.
    expiry = dict(zip(p.loc[p.switch, "front"], p.index[p.switch]))
    expiry.update(dict(zip(dates, dates.index)))
    p["expiry"] = (p.front + 1).map(expiry)
    assert checks["sha256"] == "ed82f8165f28f3803dbfc3847d2e25375c2dbc85f535d02671504b4994105edf"
    mm = markets.disaggregated(WORK / "cache/mm2026.zip")
    pos = pd.read_csv(CODE / "position_check.csv", index_col="asset").loc["Brent"]
    a, b, oi = mm[pd.Timestamp(pos.report).date(), "06765T"]
    assert pos.released <= str(END.date()) and (a-b, oi) == (pos.net, pos.oi)
    assert (pos.report, pos.released) == ("2026-12-16", "2026-12-18")
    checks.update(net_contracts=int(a-b), net_pctile=pos.pctile, report=pos.report,
                  released=pos.released)
    return p, e, checks


def cl_expiries(dates):
    """EIA's definition, using actual CL observation days as business-day proxy."""
    notes = (OTHER / "wti_notes.htm").read_text(encoding="latin1")
    assert "third business day prior to the 25th" in notes
    # For December 2026 the 25th is closed. The preceding business day is
    # the 24th, giving 21 Dec as last trade, confirmed by the CLF27 tape.
    out = {}
    for m in dates.to_period("M").unique()[:-1]:
        d = dates[dates.to_period("M") == m]
        before = d[d.day <= 25]
        if len(before) >= 4:
            out[m+1] = before[-4]
    out[pd.Period("2027-01")] = END
    return out


def closing_json(path, symbol, previous=False):
    q, = json.loads((OTHER / path).read_text())["chart"]["result"]
    assert q["meta"]["symbol"] == symbol
    if previous:
        return round(q["meta"]["chartPreviousClose"], 2)
    ix = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    return pd.Series(q["indicators"]["quote"][0]["close"], index=ix.tz_localize(None).normalize()).round(2)


def wti(markets):
    """EIA Cushing CL1/CL2, CL archive and named-delivery tail. No synthetic gaps."""
    columns = ["CO1", "CO2"]
    x = pd.concat([pd.read_excel(OTHER / f"wti{i}.xls", sheet_name=1, header=2, index_col=0)
                   .iloc[:, 0] for i in [1, 2]], axis=1).loc["1985":"2024-04-05"]
    x.columns = columns
    y = pd.read_csv(OTHER / "CL.csv", usecols=[0, 1, 2, 3], index_col=0,
                    parse_dates=[0], date_format="%d/%m/%Y").dropna(how="all")
    y.columns = columns + ["CO3"]
    gap = (x - y[columns]).round(2).dropna()
    assert len(gap) == 4783 and gap.eq(0).all(axis=1).sum() == 4780
    # Retain EIA as primary, only supplement after the public series stops.
    later = y.loc["2024-04-06":].copy()
    repeated = later.diff().abs().max(axis=1).eq(0)
    assert later.index[repeated].tolist() == [pd.Timestamp("2026-04-03")]
    later = later.loc[~repeated, columns]
    generic = markets.quote("WTI")
    ts = pd.to_datetime(generic["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    g = pd.Series(generic["indicators"]["quote"][0]["close"],
                  index=ts.tz_localize(None).normalize()).dropna().round(2)
    g = g[g.index < END]
    assert later.CO1.eq(g.reindex(later.index)).all()
    g.loc[END] = closing_json("clf27.json", "CLF27.NYM").loc[END]
    z = g.loc["2026-09-09":].rename("CO1").to_frame()
    p = pd.concat([x.assign(source="EIA"), later.assign(source="CL1–2"),
                   z.assign(source="CL=F / named CL")])
    assert p.index.is_unique and p.index.is_monotonic_increasing
    expiries = cl_expiries(p.index)
    front = pd.Series(p.index.to_period("M")+1, index=p.index)
    roll = front.map(expiries)
    assert roll.notna().all()
    p["front"] = front.where(p.index <= roll, front+1)
    p["expiry"] = (p.front + 1).map(expiries)
    # Take M2 from a later dated snapshot, never that snapshot day's live tick.
    for date, key, month in [("10-20", "CLX26.NYM", "2026-11"), ("11-20", "CLZ26.NYM", "2026-12"),
                             ("12-21", "CLF27.NYM", "2027-01"), ("12-21", "CLG27.NYM", "2027-02")]:
        snap = json.loads((OTHER / f"cl_{date}.json").read_text())
        hist, = [c for c in snap["contractHistory"]["WTI Crude Oil (CL)"] if c["symbol"] == key]
        vals = pd.Series(hist["close"], index=pd.to_datetime(hist["dates"])).round(2)
        vals = vals.loc[vals.index < pd.Timestamp(snap["updated"][:10])]
        idx = p.index[(p.index >= z.index[0]) & (p.front + 1 == pd.Period(month)) & (p.index < END)]
        p.loc[idx, "CO2"] = vals.reindex(idx)
        # Separately verify M1 history while those named contracts were front.
        overlap = p.index[(p.index >= z.index[0]) & (p.front == pd.Period(month)) &
                          (p.index < pd.Timestamp(snap["updated"][:10]))]
        checks = (p.loc[overlap, "CO1"] - vals.reindex(overlap)).dropna().round(2)
        assert checks.eq(0).all()
    p.loc[END, "CO2"] = closing_json("clg27_prev.json", "CLG27.NYM", True)
    p.loc[END, "source"] = "named CL"
    p.index.name = "date"
    p["spread"] = (p.CO1 - p.CO2).round(2)
    p["above"] = p.spread.gt(2)
    assert p.loc["2024-04-06":, columns].notna().all().all()
    digest = sha256(p[columns + ["front", "expiry"]].to_csv(float_format="%.2f").encode()).hexdigest()
    assert digest == "a23d0fa47f4ed150ec7c0305bdfb3154d65f3aeee8f1df1663eaf93e42f0bd0c"
    return p, dict(sha256=digest, observations=len(p), incomplete_pairs=int(p.spread.isna().sum()),
                   eia_common=len(gap), eia_exact=int(gap.eq(0).all(axis=1).sum()))
