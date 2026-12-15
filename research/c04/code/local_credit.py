"""Internal only. Render the private daily credit selections after a default --wide.

    python -B research/c04/code/local_credit.py WORK
    python -B research/c04/code/local_credit.py WORK --verify-only

Or call build(work, cutoff) and verify(work). Open WORK/local_credit/overlays.html
locally. links.csv indexes every selected window and method in both chart units.
The fragment is #SYMBOL/WINDOW/METHOD/UNIT, with 0 for daily volatility and 1
for bp. Each PNG uses the broad scan's standard 120-session volatility selection
or its longest shorter available window. The HTML includes every saved rank.

All inputs are local. No source refresh, search, fitting or re-ranking occurs.
Private charts include changes in ICE and Moody's series. Never publish, serve,
copy to a checkout or redistribute the folder. Source terms continue to apply.
"""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

import chartbook
from paths import HORIZONS, METHODS, Tape, bars
from wide import LIMITED


TITLE = "INTERNAL ONLY · Credit spreads"
NAMES = {
    "USIG": "ICE BofA US investment-grade OAS",
    "USHY": "ICE BofA US high-yield OAS",
    "BAA_AAA": "Moody’s Baa minus Aaa",
    "BAA10Y": "Moody’s Baa minus US 10Y",
    "BAA20Y": "Moody’s Baa minus US 20Y",
}
SCALE = 1_000_000  # Integer display increments per bp. No origin levels.
LINKS = ["asset", "window", "method", "matches", "volatility", "bp"]
HTML = "overlays.html"
MANIFEST = "manifest.json"
HERE = Path(__file__).resolve()


def _require(ok, detail):
    if not ok:
        raise ValueError(detail)


def _checkout(root):
    marker = root / ".git"
    if not os.path.lexists(marker):
        return False
    # Some cloud roots reserve this name with an empty, read-only mount.
    # Real checkouts have a populated directory or a worktree pointer file.
    return not (marker.is_dir() and marker.is_mount() and not marker.is_symlink()
                and not os.access(marker, os.W_OK) and not any(marker.iterdir()))


def _location(work):
    """There is intentionally no output argument or checkout exception."""
    work = Path(work).resolve(strict=True)
    dest = work / "local_credit"
    if (dest.is_symlink() or dest.resolve() != dest or
            dest.is_relative_to(HERE.parents[3]) or
            any(_checkout(p) for p in (dest, *dest.parents))):
        raise ValueError("Private credit output is forbidden in a checkout or linked directory")
    if dest.exists():
        _require(dest.is_dir(), "Private output must be a directory")
        for entry in dest.iterdir():
            _require(not entry.is_symlink() and entry.is_file() and entry.stat().st_nlink == 1,
                     "Unsafe existing private output entry")
        _require(not any(dest.iterdir()) or (dest / MANIFEST).is_file(),
                 "Use a dedicated private local_credit directory")
    return work, dest


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _inventory(work, cutoff=None):
    clocks = [work / name / "as_of.txt" for name in ("raw", "core")]
    if (work / "wide/as_of.txt").is_file():
        clocks.append(work / "wide/as_of.txt")
    stamp = pd.Timestamp(clocks[0].read_text().strip()).tz_convert("UTC")
    _require(all(pd.Timestamp(f.read_text().strip()) == stamp for f in clocks) and
             (cutoff is None or stamp == pd.Timestamp(cutoff)), "Mixed credit input clocks")
    # The first private build predates the wide/as_of.txt marker. The source
    # ledger independently names the UTC snapshot for every credit capture.
    ledger = work / "wide/sources_credit.csv"
    receipts = pd.read_csv(ledger, usecols=["path"])
    _require(len(receipts) and receipts.path.str.startswith(stamp.strftime("%Y%m%dT%H%M%SZ/")).all(),
             "Credit snapshot receipts disagree with the cutoff")
    coverage = work / "wide/coverage_credit.csv"
    status = work / "scans/status.csv"
    cov = pd.read_csv(coverage).set_index("asset", verify_integrity=True)
    counts = pd.read_csv(status).set_index("asset", verify_integrity=True)
    _require(set(NAMES) == set(LIMITED) and set(NAMES) <= set(cov.index) & set(counts.index),
             "Expected all five daily credit scan statuses")
    files = clocks + [ledger, coverage, status]
    active = {}
    for a in NAMES:
        if not counts.at[a, "matches"]:
            continue
        _require(cov.at[a, "unit"] == "bp" and cov.at[a, "asset_class"] == "Credit",
                 "Unexpected credit instrument or units")
        files.append(work / "wide/bars" / (a + ".csv"))
        files.extend(work / "scans" / a / (name + ".parquet")
                     for name in ("support", "matches", "episodes"))
        active[a] = (cov.loc[a], int(counts.at[a, "matches"]))
    _require(all(f.resolve().is_relative_to(work) for f in files), "Inputs must be inside WORK")
    return stamp.isoformat(), active, {str(f.relative_to(work)): _digest(f) for f in files}


def _source(work, a, cov, count):
    """Recover the existing episode references and the exact observed-date clock."""
    folder = work / "scans" / a
    t = Tape.make(bars(work / "wide", a), rates=(True,))
    days = t.dates.strftime("%Y-%m-%d").to_numpy()
    _require(len(days) == cov["n"] and days[-1] == cov["last"] and t.look == 60 and
             tuple(HORIZONS) == (5, 10, 20, 60) and tuple(METHODS) == ("vol", "shape", "dtw"),
             "Credit bars, coverage and viewer clocks disagree")
    m = pd.read_parquet(folder / "matches.parquet",
                        columns=["asset", "method", "window", "rank", "start", "end"])
    s = pd.read_parquet(folder / "support.parquet").set_index("window", verify_integrity=True)
    ep = pd.read_parquet(folder / "episodes.parquet").set_index("end", verify_integrity=True)
    _require(len(m) == count and m.asset.eq(a).all() and m.method.isin(METHODS).all()
             and m["rank"].between(1, 5).all() and m.window.ge(5).all()
             and not m.duplicated(["method", "window", "rank"]).any()
             and not m.duplicated(["method", "window", "end"]).any()
             and set(m.end) == set(ep.index) and ep.leg.eq(a).all()
             and ep.asset.eq(a).all() and ep.unit.eq("bp").all(), "Invalid saved credit selection")
    _require(s.asset.eq(a).all() and s.as_of.eq(days[-1]).all() and m.window.isin(s.index).all()
             and np.array_equal(days[t.t - s.index.to_numpy(int)], s.current_start),
             "Mismatched current credit window")
    for method in METHODS:
        n = m[m.method.eq(method)].groupby("window").size().reindex(s.index, fill_value=0)
        _require(np.array_equal(n, s["n_" + method]), "Credit support counts disagree")
    end = t.dates.get_indexer(pd.to_datetime(m.end))
    widths = m.window.to_numpy(int)
    _require((end >= widths).all() and (end + t.look < t.t - np.maximum(widths, t.rv)).all()
             and np.array_equal(days[end - widths], m.start)
             and np.array_equal(t.segment[end - widths], t.segment[end + t.look])
             and t.usable(int(widths.max())), "Credit selection has a missing date or gap")
    loc = t.dates.get_indexer(pd.to_datetime(ep.index))
    _require(np.allclose(ep.daily_vol, t.sigma[loc, 0], atol=1e-10, rtol=0),
             "Saved credit scaling disagrees with the bars")
    for h in HORIZONS:
        _require(np.array_equal(days[loc + h], ep[f"expiry_{h}"]) and
                 np.allclose(t.values[loc + h, 0] - t.values[loc, 0], ep[f"next_{h}"],
                             atol=1e-9, rtol=0), "Saved credit continuation disagrees with the bars")
    return t, m, ep, days


def _pack(a, cov, source):
    t, m, ep, days = source
    w = int(m.window.max())
    ends = m.groupby("end").window.max()
    ep = ep.loc[ends.index]
    ids = np.full((len(METHODS), w - 4, 5), -1, dtype=int)
    ids[pd.Index(METHODS).get_indexer(m.method), m.window - 5, m["rank"] - 1] = ends.index.get_indexer(m.end)
    j = np.r_[t.dates.get_indexer(pd.to_datetime(ends.index)), t.t]
    starts = j - np.r_[ends.to_numpy(int), w]
    stops = np.r_[j[:-1] + t.look, t.t]
    # Mask unused sessions and jumps between disjoint chart spans.
    def union(offset):
        counts = np.zeros(len(days) + 1, dtype=int)
        np.add.at(counts, starts + offset, 1)
        np.add.at(counts, stops + 1, -1)
        return np.cumsum(counts[:-1]) > 0

    increments = np.diff(np.rint(t.values[:, 0] * SCALE), prepend=0)
    increments[~union(1)] = 0
    _require(np.abs(increments).sum() < 2**52, "Credit display increments exceed browser precision")
    base = dict(d=np.where(union(0), days, "").tolist(), j=j.tolist(), unit="bp",
                z=increments.astype(np.int64).tolist(),
                moves=ep[[f"next_{h}" for h in HORIZONS]].to_numpy().tolist())
    # The two displays share the exact same endpoints, continuations and ranks.
    vols = np.r_[ep.daily_vol.to_numpy(), t.sigma[-1, 0]]
    legs = [dict(base, title=NAMES[a] + " · daily vol", display="Daily volatility units",
                 f=(1 / (SCALE * vols)).tolist()),
            dict(base, title=NAMES[a] + " · bp", display="Spread change in basis points",
                 f=[1 / SCALE] * len(j))]
    return dict(symbol=a, group="Internal only", name=NAMES[a], last=days[-1], limited=True,
                stale=max(0, (pd.Timestamp(cov.expected) - t.dates[-1]).days),
                max=w, menu=ids.tolist(), legs=legs)


def _phone(a, source, folder):
    t, m, _, days = source
    candidates = m[m.method.eq("vol") & m.window.le(120)]
    if candidates.empty:
        return
    window = int(candidates.window.max())
    rows = candidates[candidates.window.eq(window)].sort_values("rank")

    def line(i, label, forward=0):
        return chartbook.curve(label, days[i - window:i + forward + 1],
                               t.normalized(i, window, forward), window)

    history = [line(t.dates.get_loc(r.end), "#" + str(r.rank), t.look) for r in rows.itertuples()]
    page = chartbook.page(a, NAMES[a], f"{window} sessions · Volatility similarity. "
                          "Each path is zero at its own endpoint. Higher means wider.",
                          "Daily volatility units", line(t.t, "Current"), history,
                          category="Internal only · Credit", clock="Sessions from match",
                          foot="No redistribution. Each scale uses the last 60 daily spread changes "
                          "in bp through the match. Shading covers the next 60 observed sessions.")
    chartbook.png(page, folder / (a + ".png"))


def _links(a, m):
    for (w, method), group in m.groupby(["window", "method"], sort=True):
        prefix = f"{HTML}#{a}/{w}/{method}/"
        yield [a, str(w), method, str(len(group)), prefix + "0", prefix + "1"]


def _book(folder, markets):
    f = folder / HTML
    if not markets:
        f.write_text(f"<!doctype html><title>{TITLE}</title><h1>{TITLE}</h1>"
                     "<p>No eligible daily spread episodes in this scan.</p>")
        return
    chartbook.save_book(f, TITLE, markets=markets)
    # Keep the public template and public alternative leg unchanged on disk.
    text = f.read_text()
    start = text.index("const label=m.limited?")
    stop = text.index("const key=[a,w,", start)
    text = text[:start] + (
        "const label='Internal only. No redistribution. ICE Data Indices, Moody’s and the "
        "Federal Reserve via FRED. Positive means wider. Volatility uses 60 daily bp changes "
        "through each endpoint. The bp table uses the saved spread episodes.';\n "
    ) + text[stop:]
    _require(text.count("unit:'Daily volatility units'") == 1, "Unexpected overlay template")
    text = text.replace("unit:'Daily volatility units'", "unit:l.display")
    text = text.replace('aria-label="Basket leg"', 'aria-label="Display units"')
    text = text.replace("<title>Historical paths</title>", f"<title>{TITLE}</title>")
    text = text.replace('id="title">Historical paths', f'id="title">{TITLE}')
    f.write_text(text)


def _decode(folder, active):
    text = (folder / HTML).read_text()
    _require(TITLE in text, "Missing internal credit label")
    if not active:
        _require("No eligible daily spread episodes" in text, "Invalid empty credit book")
        return {}
    raw = text.split('id="book">', 1)[1].split("</script>", 1)[0]
    if raw.startswith("gzip:"):
        raw = gzip.decompress(base64.b64decode(raw[5:], validate=True))
    book = json.loads(raw)
    _require(book["title"] == TITLE and set(book["markets"]) == set(active)
             and "unit:l.display" in text and "No redistribution" in text,
             "Incorrect private credit book")
    return book["markets"]


def _verify(folder, work, cutoff=None):
    stamp, active, inputs = _inventory(work, cutoff)
    meta = json.loads((folder / MANIFEST).read_text())
    outputs = {f.name: _digest(f) for f in folder.iterdir() if f.name != MANIFEST}
    _require(meta["label"] == TITLE and meta["inputs"] == inputs and
             meta["outputs"] == outputs and meta["cutoff"] == stamp,
             "Private credit inputs or outputs have changed")
    markets = _decode(folder, active)
    expected_links = [LINKS]
    for a, (cov, count) in active.items():
        t, m, ep, days = _source(work, a, cov, count)
        expected_links.extend(_links(a, m))
        menu = np.asarray(markets[a]["menu"], dtype=int)
        _require((menu >= 0).sum() == count and
                 (np.diff((menu >= 0).astype(int), axis=2) <= 0).all(), "Invalid private menu")
        for method, block in m.groupby("method"):
            n = METHODS.index(method)
            ix = menu[n, block.window - 5, block["rank"] - 1]
            _require((ix >= 0).all(), "Missing saved rank in the private viewer")
            for leg in markets[a]["legs"]:
                d, j = np.asarray(leg["d"]), np.asarray(leg["j"])
                k = j[ix]
                _require(np.array_equal(d[k], block.end) and
                         np.array_equal(d[k - block.window.to_numpy(int)], block.start) and
                         np.array_equal(d[k + t.look], ep.loc[block.end, "expiry_60"]),
                         "Private date legend or rank mismatch")
        _require(len(markets[a]["legs"]) == 2, "Missing credit display scale")
        for unit, leg in enumerate(markets[a]["legs"]):
            d, j = np.asarray(leg["d"]), np.asarray(leg["j"])
            moves = ep.loc[d[j[:-1]], [f"next_{h}" for h in HORIZONS]]
            _require(j[-1] == t.t and d[-1] == cov["last"] and leg["unit"] == "bp" and
                     np.array_equal(leg["moves"], moves.to_numpy()), "Private spread table mismatch")
            z = np.asarray(leg["z"], dtype=np.int64).cumsum()
            widths = m.groupby("end").window.max()
            for q, endpoint in enumerate(j):
                i = endpoint - int(m.window.max() if endpoint == t.t else widths.at[d[endpoint]])
                span = slice(i, endpoint + 1 + (0 if endpoint == t.t else t.look))
                plotted = (z[span] - z[endpoint]) * leg["f"][q]
                native = t.values[span, 0] - t.values[endpoint, 0]
                expected = native if unit else native / t.sigma[endpoint, 0]
                _require(np.array_equal(d[span], days[span]) and
                         np.allclose(plotted, expected, atol=1e-5, rtol=0),
                         "Private spread path differs from original bars")
    with (folder / "links.csv").open(newline="") as h:
        _require(list(csv.reader(h)) == expected_links, "Private credit links are incomplete")
    return True


def verify(work: Path) -> bool:
    """Recheck the complete decoded book against the original private selections."""
    work, dest = _location(work)
    return _verify(dest, work)


def build(work: Path, cutoff=None) -> Path:
    """Create and verify the private viewer. No public output argument is accepted."""
    work, out = _location(work)
    stamp, active, inputs = _inventory(work, cutoff)
    out.mkdir(mode=0o700, exist_ok=True)
    out.chmod(0o700)
    prior = {}
    if (out / MANIFEST).exists():
        prior = json.loads((out / MANIFEST).read_text())
        _require(prior.get("label") == TITLE, "Not a private credit folder")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        markets = {}
        links = [LINKS]
        for a, (cov, count) in active.items():
            source = _source(work, a, cov, count)
            markets[a] = _pack(a, cov, source)
            links.extend(_links(a, source[1]))
            _phone(a, source, folder)
        with (folder / "links.csv").open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(links)
        _book(folder, markets)
        files = {f.name: _digest(f) for f in folder.iterdir()}
        meta = dict(label=TITLE, cutoff=stamp, inputs=inputs, outputs=files)
        (folder / MANIFEST).write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
        _verify(folder, work, cutoff)
        for a in NAMES:
            png = out / (a + ".png")
            if png.exists() and png.name not in files:
                _require(prior.get("outputs", {}).get(png.name) == _digest(png),
                         "Unexpected file in private credit folder")
                png.unlink()
        for name in [*files, MANIFEST]:
            (folder / name).chmod(0o600)
            os.replace(folder / name, out / name)
    return out / HTML


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        verify(args.work)
    else:
        build(args.work)
    print("PASS  Internal credit book verified. Keep the files private.")
