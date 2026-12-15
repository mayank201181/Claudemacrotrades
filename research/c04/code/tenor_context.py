"""Summarize already selected equity paths for every published daily lookback.

Build after wide.render. No downloads, new selections or scoring. A row is one
symbol, one distance, one length and four medians from the same five histories.
"""
from __future__ import annotations

import argparse
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd


SYMBOLS = ("SPX", "BASKET", "NDX", "SOX", "HSI", "NKY")
NAMES = dict(SPX="SPX", BASKET="Basket SPX", NDX="Nasdaq 100", SOX="PHLX Semiconductor",
             HSI="Hang Seng", NKY="Nikkei 225")
METHODS = {"vol": "Volatility", "shape": "Shape", "dtw": "DTW"}
H = (5, 10, 20, 60)
BANDS = ((5, 19), (20, 59), (60, 119), (120, 249), (250, 504), (505, 756))
CENTER = 120
ZOOM = (CENTER - 10, CENTER + 10)
WIDTHS = np.arange(BANDS[0][0], BANDS[-1][1] + 1)
MOVES = [f"median_{h}_pct" for h in H]
ENDS = [f"end_{r}" for r in range(1, 6)]
REL = "../phase1/wide/"


def _checked(wide, name, manifest):
    p = wide / name
    if sha256(p.read_bytes()).hexdigest() != manifest["outputs"][name]:
        raise ValueError(f"{name} disagrees with the Phase 1 manifest")
    return p


def _markets(path, symbols):
    """Read just the six named symbols, even where other markets share a book."""
    html = path.read_text(encoding="utf-8")
    text = html.split('id="book">', 1)[1].split("</script>", 1)[0]
    if text.startswith("gzip:"):
        text = gzip.decompress(base64.b64decode(text[5:])).decode("utf-8")
    for sym in symbols:
        key = json.dumps(sym) + ":"
        start = text.index(key + '{"symbol":') + len(key)
        record, _ = json.JSONDecoder().raw_decode(text, start)
        if record["symbol"] != sym or record["limited"]:
            raise ValueError(f"Invalid public chart record for {sym}")
        yield sym, record


def _rows(folder, sym, market, filename, summary):
    """Verify all rank keys, dates and rounded moves against the plotted paths."""
    support = pd.read_parquet(folder / "support.parquet").sort_values("window")
    selected = pd.read_parquet(folder / "matches.parquet")
    leg = "SPX" if sym == "BASKET" else sym
    history = pd.read_parquet(folder / "episodes.parquet", filters=[("leg", "=", leg)])
    for src in (support, selected, history):
        if src.empty or not src.asset.eq(sym).all():
            raise ValueError(f"Inconsistent private inputs for {sym}")
    if not history.unit.eq("%").all() or set(selected.method) != set(METHODS):
        raise ValueError(f"Unexpected units or methods for {sym}")
    plots = market["legs"][0]
    if plots["unit"] != "%" or (sym == "BASKET" and plots["title"] != leg):
        raise ValueError(f"Incorrect chart leg for {sym}")
    dates, points = np.array(plots["d"]), np.asarray(plots["j"], dtype=int)
    np.testing.assert_array_equal(WIDTHS, support.window)
    np.testing.assert_array_equal(dates[points[-1] - WIDTHS], support.current_start)
    if not support.as_of.eq(market["last"]).all() or dates[points[-1]] != market["last"]:
        raise ValueError(f"Inconsistent latest date for {sym}")
    for i, method in enumerate(METHODS):
        ids = np.asarray(market["menu"][i], dtype=int)
        if ids.shape != (len(WIDTHS), 5) or (ids < 0).any() or ids.max() >= len(points) - 1:
            raise ValueError(f"Expected exactly five distinct histories per {sym} {method} width")
        if not support["n_" + method].eq(5).all() or (np.diff(np.sort(ids, axis=1)) == 0).any():
            raise ValueError("Check five-history coverage")
        panel = (selected.loc[selected.method.eq(method)]
                 .merge(history, on=["asset", "end"], validate="m:1")
                 .sort_values(["window", "rank"]))
        np.testing.assert_array_equal(panel.window, np.repeat(WIDTHS, 5))
        np.testing.assert_array_equal(panel["rank"], np.tile(np.arange(1, 6), len(WIDTHS)))
        match = points[ids]
        np.testing.assert_array_equal(panel.start, dates[match - WIDTHS[:, None]].ravel())
        np.testing.assert_array_equal(panel.end, dates[match].ravel())
        for h in H:
            np.testing.assert_array_equal(panel[f"expiry_{h}"], dates[match + h].ravel())
        values = panel[[f"next_{h}" for h in H]].to_numpy().reshape(len(WIDTHS), 5, len(H))
        if not np.isfinite(values).all():
            raise ValueError(f"Incomplete continuation for {sym}")
        np.testing.assert_allclose(values, np.asarray(plots["moves"])[ids], atol=.00000501, rtol=0)
        moves = np.median(values, axis=1)
        for k, h in enumerate(H):
            ref = summary.loc[(sym, leg, method, h)]
            v = moves[:, k]
            counts = [len(v), (v > 0).sum(), (v < 0).sum(), (v == 0).sum(),
                      np.count_nonzero(np.diff(np.sign(v))), panel.end.nunique()]
            np.testing.assert_array_equal(counts, ref[["full_windows", "higher", "lower", "flat",
                                                         "sign_changes", "distinct_endpoints"]].to_numpy(int))
            np.testing.assert_allclose([v.min(), v.max()], [ref.smallest_median, ref.largest_median],
                                       rtol=6e-10, atol=1e-10)
        ends = dates[match]
        previous = (ids[1:, :, None] == ids[:-1, None, :]).any(axis=2).sum(axis=1)
        rows = pd.DataFrame(dict(asset=sym, leg=leg, method=method, window=WIDTHS,
                                 current_start=support.current_start.to_numpy(),
                                 as_of=market["last"], n=ids.shape[1],
                                 shared_with_previous=pd.array([None, *previous], dtype="Int8")))
        rows[MOVES] = moves
        # With an odd count the median is an observed move. Break ties by
        # earliest rank only for displaying its date, never for the statistic.
        for k, h in enumerate(H):
            equals = values[:, :, k] == moves[:, k, None]
            rows[f"median_{h}_end"] = ends[np.arange(len(ends)), equals.argmax(axis=1)]
        rows[ENDS] = ends
        rows["overlay"] = [f"{REL}{filename}#{sym}/{w}/{method}/0" for w in WIDTHS]
        yield rows


def source(work, wide, cutoff):
    manifest = json.loads((wide / "manifest.json").read_text())
    if pd.Timestamp(manifest["as_of_utc"]) != pd.to_datetime(cutoff, utc=True):
        raise ValueError("The comparison must use the Phase 1 cutoff")
    cards = pd.read_csv(_checked(wide, "chart_index.csv", manifest)).set_index("asset").loc[list(SYMBOLS)]
    summary = pd.read_csv(_checked(wide, "sensitivity.csv", manifest)).set_index(
        ["asset", "leg", "method", "horizon"], verify_integrity=True)
    tables = {}
    for name, keys in cards.groupby("offline_file"):
        for sym, market in _markets(_checked(wide, name, manifest), keys.index):
            parts = _rows(work / "scans" / sym, sym, market, name, summary)
            for method, group in zip(METHODS, parts, strict=True):
                tables[sym, method] = group.set_index("window", drop=False)
    return {(a, m): tables[a, m] for a in SYMBOLS for m in METHODS}


def _slice(table, band):
    return table.loc[band[0]:band[1]]


def _distinct(table):
    t = table[ENDS].to_numpy()
    return len(np.unique(t)), len(set(map(tuple, np.sort(t, axis=1))))


def _amount(v):
    if v == 0:
        return "0.00%"
    digits = 2 if abs(v) >= .005 else 4
    if abs(v) < .00005:
        return f"{v:+.1e}%".replace("-", "−")
    return f"{v:+.{digits}f}%".replace("-", "−")


def _link(df, width, label=None):
    return f"[{label or width}]({df.loc[width, 'overlay']})"


def _bounds(df):
    return _link(df, df.index[0]) + "–" + _link(df, df.index[-1])


def _range(df, col):
    x = df[col]
    return _link(df, x.idxmin(), _amount(x.min())) + " to " + _link(df, x.idxmax(), _amount(x.max()))


def _count(df, col):
    x = df[col]
    pos, flat = (x > 0).sum(), (x == 0).sum()
    return f"{pos}" + (f" ({flat})" if flat else "")


def write_note(tables, output, cutoff):
    focus = SYMBOLS[:2]
    key = "median_20_pct"
    baseline = tables["SPX", "vol"]
    lo, hi = ZOOM
    count = hi - lo + 1
    top = tables["SPX", "shape"]
    alt = tables["BASKET", "vol"]
    def result(df):
        return _link(df, CENTER, _amount(df.loc[CENTER, key]))
    def sample(df):
        s = _slice(df, ZOOM)[key]
        return f"{int((s > 0).sum())}/{len(s)}"
    central = [tables[a, m].loc[CENTER, key] for a in focus for m in METHODS]
    opposite = min(central) < 0 < max(central)
    title = ("The sign of the 20-session median changes with the comparison."
             if opposite else "The 20-session medians share a direction or are flat.")
    lines = [
        "# How sensitive are the historical comparisons to lookback?",
        "",
        f"**{title}** At {CENTER} sessions the median was {result(baseline)} for the volatility-adjusted "
        f"SPX path, {result(top)} for SPX shape and {result(alt)} for the SPX leg of the volatility-adjusted basket.",
        "",
        f"Across {lo}–{hi} sessions, the +20 median was positive at **{sample(baseline)}** lengths for SPX volatility "
        f"and **{sample(top)}** for shape. Those {count} lengths used only {_distinct(_slice(baseline, ZOOM))[1]} "
        f"distinct sets of five historical endpoints for volatility and {_distinct(_slice(top, ZOOM))[1]} for shape. "
        "A long run of one colour can come from the same few dates.",
        "",
        "[Browse all lookbacks](tenor_context.html) · [Every median and dated chart link](tenor_context.csv.gz) · "
        "[Selection rules](../phase1/method.md)",
        "",
        f"Cutoff {cutoff:%d %b %Y at %H:%M UTC}. For each method and lookback, all four percentage medians use "
        "the same five histories. Counts describe how the lookup changes as its length changes. "
        "They carry no probability interpretation.",
        "",
        "![Signs of SPX medians across the full range and near 120 sessions](tenor_context.png)",
        "",
        f"## The {CENTER}-session comparison",
        "",
        "Open any method for the five dated paths. The last column identifies the historical match producing "
        "the +20 median. Exact ties show the first ranked date.",
        "",
        "| Selection | Method | +5 | +10 | +20 | +60 | +20 median date |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for a in focus:
        for m, label in METHODS.items():
            df = tables[a, m]
            row = df.loc[CENTER]
            amounts = " | ".join(_amount(row[c]) for c in MOVES)
            lines.append(f"| {NAMES[a]} | {_link(df, CENTER, label)} | {amounts} | {row.median_20_end} |")
    lines.append("")
    for a in focus:
        base, warp = tables[a, "vol"].loc[CENTER], tables[a, "dtw"].loc[CENTER]
        common = len(set(base[ENDS]) & set(warp[ENDS]))
        explanation = (f" The same {base.median_20_end} path supplies both +20 medians."
                       if base.median_20_end == warp.median_20_end else "")
        lines.append(f"- **{NAMES[a]}** uses {base.current_start} through {base.as_of}. Volatility and DTW "
                     f"share {common} of five endpoints.{explanation}")
    lines += [
        "",
        "The basket selects dates jointly using SPX, DXY, the US 10-year yield, Brent, gold and VIX. Only dates "
        "common to all six enter either the search or the subsequent SPX move. The basket also has less history. "
        "Comparing it with standalone SPX changes the clock and available history as well as the inputs.",
        "",
        f"## Every lookback from {lo} to {hi} sessions",
        "",
        f"Each horizon column counts positive medians out of {count} lengths. Parentheses count exact zeros. "
        "The range links open the first lookback at each extreme. Sets ignore rank order.",
        "",
        "| Selection | Method | +5 | +10 | +20 | +60 | +20 range | Sets |",
        "|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for (a, m), table in tables.items():
        df = _slice(table, ZOOM)
        counts = " | ".join(_count(df, c) for c in MOVES)
        lines.append(f"| {NAMES[a]} | {_link(df, CENTER, METHODS[m])} | {counts} | {_range(df, key)} "
                     f"| {_distinct(df)[1]} |")
    lines += [
        "",
        "## From one week to three trading years",
        "",
        "The first two links on each row show the shortest and longest lookbacks in the band. "
        "Each horizon counts positive medians among the complete groups in N. Parentheses count exact zeros. "
        "Subtract both counts from N for negatives. The last column counts distinct historical dates across "
        "all five ranks. Dates close together can still describe one episode.",
    ]
    for a in focus:
        lines += ["", f"### {NAMES[a]}", "",
                  "| Sessions | Method | N | +5 | +10 | +20 | +60 | +20 range | Dates |",
                  "|---|---|---:|---:|---:|---:|---:|---|---:|"]
        for band in BANDS:
            for m, label in METHODS.items():
                df = _slice(tables[a, m], band)
                counts = " | ".join(_count(df, c) for c in MOVES)
                lines.append(f"| {_bounds(df)} | {label} | {len(df)} | {counts} | {_range(df, key)} "
                             f"| {_distinct(df)[0]} |")
    lines += [
        "",
        "## Reading the files",
        "",
        "Volatility keeps the size of each swing relative to daily volatility. Shape uses correlation, "
        "which ranks matches identically to Euclidean distance on standardised paths. Dynamic time warping "
        "(DTW) allows a limited timing shift. No two method counts are combined.",
        "",
        f"The [browser](tenor_context.html) shows each band and all four horizons for every market. "
        "Keep the original folder layout when downloading the HTML files. The dated overlays are in "
        "[A–F](../phase1/wide/paths_A_F.html), [G–N](../phase1/wide/paths_G_N.html) and "
        "[O–T](../phase1/wide/paths_O_T.html). Each link selects a symbol, lookback, method and leg.",
        "",
        f"The [CSV](tenor_context.csv.gz) has {len(tables)*len(WIDTHS):,} groups with five matches each. "
        "It includes rank-ordered match dates, the number of dates shared with the previous length, "
        "each median and its match date, and a direct overlay link relative to this folder. Signs use "
        "unrounded historical moves. The builder checks every date and move against the chart books and "
        "reconciles signs, ranges and distinct dates to the [all-length summary](../phase1/wide/sensitivity.csv).",
    ]
    (output / "tenor_context.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def heatmap(tables, output):
    """One column per lookback. The right strip repeats the 21 central lengths."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Rectangle
    if __package__:
        from . import figures
    else:
        import figures

    figures.init()
    fig = plt.figure(figsize=(6.6, 10.0), dpi=212)
    ink, calm, write = figures.INK, figures.CALM, figures.txt
    palette = ("#c35b23", "#dae1e4", "#006c83")
    cmap = ListedColormap(palette)
    dates = sorted({pd.Timestamp(tables[a, "vol"].as_of.iat[0]) for a in SYMBOLS[:2]})
    figures.section(fig, "EQUITIES   /   LOOKBACK", " · ".join(t.strftime("%d %b %Y") for t in dates), .965)
    write(fig, .055, .914, "When does the sign change?", 21, ink, "bold")
    write(fig, .055, .869, "Median percentage move across five historical paths", 12, calm)
    for x, color, label in zip((.055, .375, .64), palette, ("Negative", "Flat", "Positive")):
        fig.add_artist(Rectangle((x, .818), .039, .018, transform=fig.transFigure,
                                 facecolor=color, edgecolor="none"))
        write(fig, x + .053, .827, label, 11.4, ink, "bold")
    left, full_width, right, zoom_width = .268, .454, .757, .19
    height = .255
    for asset, y in zip(SYMBOLS[:2], (.492, .127)):
        grid = np.vstack([np.sign(tables[asset, m][MOVES].to_numpy().T) for m in METHODS])
        write(fig, .055, y + height + .033, NAMES[asset], 14, ink, "bold")
        write(fig, left + full_width/2, y + height + .033, "All lookbacks", 11.3, calm, "bold", "center")
        write(fig, right + zoom_width/2, y + height + .033, "Near 120", 11.3, calm, "bold", "center")
        for i, label in enumerate(("Vol", "Shape", "DTW")):
            write(fig, .051, y + (2.5-i)*height/3, label, 11, ink, "bold")
        for i, h in enumerate(H * len(METHODS)):
            write(fig, .251, y + (11.5-i)*height/12, "+" + str(h), 10, calm, "normal", "right")
        for x, w, l, r, ticks in ((left, full_width, int(WIDTHS[0]), int(WIDTHS[-1]), [5,120,250,504,756]),
                                   (right, zoom_width, *ZOOM, [ZOOM[0], CENTER, ZOOM[1]])):
            ax = fig.add_axes((x, y, w, height))
            ax.imshow(grid[:, l-WIDTHS[0]:r-WIDTHS[0]+1], interpolation="nearest",
                      extent=(l-.5, r+.5, 12, 0), aspect="auto", cmap=cmap, vmin=-1, vmax=1)
            for line in range(1, 12):
                ax.axhline(line, color="white", lw=2.1 if line % 4 == 0 else .5)
            if l == ZOOM[0]:
                for xx in range(l, r):
                    ax.axvline(xx+.5, color="white", lw=.3, alpha=.45)
                for xx in (CENTER-.5, CENTER+.5):
                    ax.axvline(xx, color=ink, lw=.78)
            ax.set_yticks([])
            ax.set_xticks(ticks)
            ax.get_xticklabels()[0].set_ha("left")
            ax.get_xticklabels()[-1].set_ha("right")
            ax.tick_params(labelsize=9.8, pad=5)
    write(fig, .055, .067, "Columns count sessions back. Rows show sessions ahead.", 10.7, ink, "bold")
    write(fig, .055, .037, "Adjacent lengths reuse dates. The basket uses joint trading days.", 10.2, calm)
    fig.savefig(output / "tenor_context.png", dpi=265, metadata={"Software": "C04 / Matplotlib"})
    plt.close(fig)


def write_html(tables, output):
    """Offline navigation. Data are derived moves and the public chart keys."""
    data = dict(horizons=H, methods=METHODS, names=NAMES, bands=(*BANDS, ZOOM),
                markets={}, first=int(WIDTHS[0]), last=int(WIDTHS[-1]), center=CENTER)
    for sym in SYMBOLS:
        market = tables[sym, "vol"]
        info = dict(file=market.overlay.iat[0].split("#")[0],
                    date=market.as_of.iat[0], starts=market.current_start.tolist(), methods={})
        for m in METHODS:
            group = tables[sym, m]
            ends, indices = np.unique(group[ENDS].to_numpy(), return_inverse=True)
            by_rank = indices.reshape(-1, 5)
            med_dates = group[[f"median_{h}_end" for h in H]].to_numpy()
            info["methods"][m] = dict(moves=group[MOVES].to_numpy().tolist(), dates=ends.tolist(),
                                     ranks=by_rank.tolist(), mediandates=ends.searchsorted(med_dates).tolist())
        data["markets"][sym] = info
    raw = json.dumps(data, allow_nan=False, separators=(",", ":"), ensure_ascii=False).replace("<", r"\u003c")
    (output / "tenor_context.html").write_text(HTML.replace("<!--DATA-->", raw), encoding="utf-8")


HTML = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Equity lookbacks · historical medians</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:#102537;font:15px/1.45 system-ui,sans-serif}
main{max-width:760px;margin:auto;padding:22px 12px 35px}
header,section{margin-bottom:14px}section{background:white;border:1px solid #dbe4e7;padding:16px;border-radius:10px}
h1{font-size:clamp(23px,4vw,30px);line-height:1.14;letter-spacing:-.7px;margin:9px 0 11px}
h2{font-size:18px;line-height:1.3;margin:0 0 7px}p{margin:7px 0;color:#4e6472}
small,.caption{display:block;font-size:13px;color:#4e6472}strong{font-weight:680}
a{color:#005d93;text-underline-offset:3px}a:hover,a:focus{background:#e6f4fe}
.kicker{text-transform:uppercase;font-size:12px;letter-spacing:1.2px;font-weight:800;color:#00674f}
.row{display:flex;align-items:center;justify-content:space-between;gap:8px}
.controls{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 12px;margin:8px 0}
label,legend{font-size:12px;color:#526776;font-weight:650}
select,input,button{height:40px;border:1px solid #cad8dc;border-radius:6px;padding:5px 7px;
background:white;color:#102537;font-size:16px;min-width:0;width:100%;font-family:inherit}
input[type=range]{accent-color:#006c83;padding:0;margin:6px 0;height:24px}
button{cursor:pointer;font-weight:700;line-height:1;background:#f2f6f7}
button:hover{background:#e0edf1}button:disabled{opacity:.35}label select{margin-top:3px}
.step{display:grid;grid-template-columns:36px minmax(0,1fr) 36px;gap:2px;margin-top:3px}
#number{text-align:center;padding:3px;appearance:textfield}#number::-webkit-inner-spin-button{appearance:none}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums;margin:10px 0}
th,td{padding:8px 3px;text-align:right;border-bottom:1px solid #dce4e7;white-space:nowrap}
th{font-weight:600;color:#526776;font-size:12px}td:first-child,th:first-child{text-align:left}
.focus{background:#edf4f5}td.here{outline:1.5px solid #28566b;outline-offset:-1px;font-weight:bold}
.plus{color:#00637c}.minus{color:#a84014}#focuslink{display:block;margin:9px 0 3px;font-weight:650}
canvas{display:block;width:100%;height:36px;cursor:pointer;margin-top:10px;border-radius:3px;touch-action:pan-y}
.axis{display:flex;justify-content:space-between;font-size:12px;color:#526776;margin-top:3px}
#explain{margin:14px 0 4px;font-size:14px}#group tr:last-child{background:#edf4f5}
#all{display:grid;grid-template-columns:repeat(auto-fill,minmax(45px,1fr));gap:5px;margin-top:12px}
#all a{text-align:center;padding:7px 0;font-variant-numeric:tabular-nums;border:1px solid #dce4e7;border-radius:5px}
summary{cursor:pointer;font-size:14px;font-weight:650;color:#005d93}
@media(max-width:470px){main{padding:16px 8px}body{font-size:14px}section{padding:12px 9px}
table{font-size:13px}th,td{padding:9px 2px}th{font-size:11px}.controls{gap:8px}}
@media(max-width:415px){.controls{grid-template-columns:minmax(0,1fr)}}
@media(max-width:365px){table{font-size:11px}th{font-size:10px}th,td{padding:8px 1px}}
</style></head>
<body><main>
<header><div class="row"><span class="kicker">Equity paths</span><small id="date"></small></div>
<h1>Does the result depend on lookback?</h1>
<p>Each cell is the median close-to-close move of five historical matches. Tap a method to see its dated overlay.</p></header>
<section>
<div class="controls">
<label>Selection<select id="sym"></select></label>
<div><label for="number">Lookback in sessions</label>
<span class="step"><button id="less" aria-label="One fewer session">−</button>
<input type="number" id="number" inputmode="numeric" step="1">
<button id="more" aria-label="One more session">+</button></span></div></div>
<input type="range" id="slider" aria-label="Choose lookback in sessions">
<small id="span"></small>
<table><thead id="top"></thead><tbody id="out"></tbody></table>
<small id="legnote"></small>
</section>
<section>
<h2>What changes across lengths?</h2>
<div class="controls"><label>Method<select id="meth"></select></label>
<label>Sessions ahead<select id="horizon"></select></label></div>
<div class="caption"><b class="plus">Blue = positive</b> · <b class="minus">Orange = negative</b> · Grey = flat</div>
<canvas id="full" aria-label="Median sign by lookback"></canvas><div class="axis" id="fullaxis"></div>
<canvas id="local" aria-label="Median sign near 120 sessions"></canvas><div class="axis" id="localaxis"></div>
<small>Tap a strip to select a length. The lower strip magnifies 110–130 sessions.</small>
<a id="focuslink"></a><div id="explain"></div>
<table><thead><tr><th>Sessions</th><th>Up</th><th>Flat</th><th>Down</th><th>Min</th><th>Max</th></tr></thead>
<tbody id="group"></tbody></table>
<small>Counts refer to lookback lengths. A match can recur at many lengths. The shaded row repeats part of the full range.
The minimum and maximum links open the first length with that value.</small>
<details id="details"><summary id="listtitle">Every dated overlay</summary><div id="all"></div></details>
</section>
<footer><small>The percentage medians use unrounded moves. The dated overlays plot paths in daily volatility units.
Keep the phase1 and phase5 folders side by side. Adjacent lengths share observations.
These counts do not measure forecast probabilities.</small></footer>
</main>
<script type="application/json" id="data"><!--DATA--></script>
<script>
"use strict";
const by=id=>document.getElementById(id);
const db=JSON.parse(by("data").textContent), [first,last]=[db.first,db.last], zoom=db.bands.at(-1);
const clamp=w=>Math.max(first,Math.min(last,Math.round(w)));
let [asset,len,method,horizon]=location.hash.slice(1).split("/");
let w=Number.isFinite(+len)?clamp(+len):db.center;
function init(id,values,value,fallback){
 const s=by(id);
 for(const [k,label] of Object.entries(values))s.add(new Option(label,k));
 s.value=Object.hasOwn(values,value)?value:fallback;
}
init("sym",db.names,asset,"SPX");init("meth",db.methods,method,"vol");
init("horizon",Object.fromEntries(db.horizons.map(h=>[h,"+"+h])),horizon,"20");
function el(tag,text,cls){
 const v=document.createElement(tag);
 v.textContent=text;
 if(cls)v.className=cls;
 return v;
}
function link(label,url){const e=el("a",label);e.href=url;return e}
function fmt(x){
 if(!x)return "0.00%";
 let n=Math.abs(x);
 return (x<0?"−":"+") + (n<.00005?n.toExponential(1):n.toFixed(n<.005?4:2)) + "%";
}
const row=el("tr","");
for(const text of ["Overlay",...db.horizons.map(n=>"+"+n)])row.append(el("th",text));
by("top").append(row);
function paint(id,a,b,values){
 const canvas=by(id), ctx=canvas.getContext("2d");
 const cols=b-a+1, scale=Math.max(4,Math.ceil(3*canvas.clientWidth/cols));
 canvas.width=scale*cols;canvas.height=96;
 for(let i=a;i<=b;i++){
  const val=values[i-first];
  ctx.fillStyle=val>0?"#006c83":val<0?"#c35b23":"#dae1e4";
  ctx.fillRect((i-a)*scale,0,scale,96);
 }
 if(w>=a&&w<=b){
  const x=(w-a+.5)*scale, unit=canvas.width/Math.max(1,canvas.clientWidth);
  ctx.fillStyle="white";ctx.fillRect(x-unit*2.5,0,5*unit,96);
  ctx.fillStyle="#0a1f2e";ctx.fillRect(x-unit*1.25,0,2.5*unit,96);
 }
 by(id+"axis").replaceChildren(...[a,Math.round((a+b)/2),b].map(x=>el("span",x)));
 const go=e=>{const r=canvas.getBoundingClientRect();
  update(a+Math.min(cols-1,Math.floor(Math.max(0,e.clientX-r.left)*cols/r.width)))};
 canvas.onclick=go;
}
let listing="";
function update(width){
 w=clamp(width);
 by("number").value=by("slider").value=w;
 by("less").disabled=w===first;by("more").disabled=w===last;
 const a=by("sym").value,m=by("meth").value,h=+by("horizon").value,j=db.horizons.indexOf(h);
 const d=db.markets[a],q=d.methods[m],i=w-first;
 const url=(method,length)=>d.file+"#"+[a,length,method,0].join("/");
 by("date").textContent=d.date;
 by("span").textContent="Current path  ·  "+d.starts[i]+" to "+d.date;
 by("legnote").textContent=a==="BASKET"?"The basket matches six markets. Only the SPX leg is shown, using their shared dates.":
 "The same five matches supply all four horizons within each row.";
 by("out").replaceChildren();
 for(const [k,title] of Object.entries(db.methods)){
  let r=el("tr","",k===m?"focus":""),name=el("td","");
  name.append(link(title,url(k,w)));r.append(name);
  d.methods[k].moves[i].forEach((v,n)=>r.append(el("td",fmt(v),
   (k===m&&n===j?"here ":"")+(v>0?"plus":v<0?"minus":""))));
  by("out").append(r);
 }
 const values=q.moves.map(x=>x[j]);
 paint("full",first,last,values);paint("local",zoom[0],zoom[1],values);
 by("focuslink").href=url(m,w);
 by("focuslink").textContent=db.methods[m]+" · "+w+" sessions · "+fmt(values[i])+" at +"+h;
 const same=i?q.ranks[i].filter(t=>q.ranks[i-1].includes(t)).length:0;
 by("explain").textContent="The "+q.dates[q.mediandates[i][j]]+" match gives the median."+
  (i?" The "+(w-1)+"- and "+w+"-session groups share "+same+" of five match dates.":"");
 by("group").replaceChildren();
 for(let [l,r] of db.bands){
   const v=values.slice(l-first,r-first+1);
   let t=el("tr",""), name=el("td","");
   name.append(link(l,url(m,l)),"–",link(r,url(m,r)));t.append(name);
   for(const s of [1,0,-1])t.append(el("td",v.filter(x=>Math.sign(x)===s).length));
   for(const x of [Math.min(...v),Math.max(...v)]){
    const c=el("td","");c.append(link(fmt(x),url(m,l+v.indexOf(x))));t.append(c);
   }
   by("group").append(t);
 }
 const key=a+"/"+m;
 by("listtitle").textContent="All "+values.length+" overlays · "+db.names[a]+" · "+db.methods[m];
 if(key!==listing&&by("details").open){
   by("all").replaceChildren(...values.map((x,n)=>link(first+n,url(m,first+n))));
   listing=key;
 }
 try{history.replaceState(null,"","#"+[a,w,m,h].join("/"))}catch{}
}
for(const id of ["number","slider"]){by(id).min=first;by(id).max=last}
by("less").onclick=()=>update(w-1);by("more").onclick=()=>update(w+1);
by("slider").oninput=e=>update(+e.target.value);
by("number").onchange=e=>update(e.target.value?+e.target.value:w);
by("details").ontoggle=()=>update(w);
for(const id of ["sym","meth","horizon"])by(id).onchange=()=>update(w);
update(w);
</script></body></html>
"""


def build(work: Path, output: Path, cutoff: pd.Timestamp):
    """Read the immutable Phase 1 output and its archived private selections."""
    output = Path(output)
    wide = output.parent / "phase1" / "wide"
    if not (wide / "manifest.json").exists():
        wide = Path(__file__).resolve().parents[1] / "phase1" / "wide"
    stamp = pd.to_datetime(cutoff, utc=True)
    tables = source(Path(work), wide, stamp)
    output.mkdir(parents=True, exist_ok=True)
    csv = pd.concat(tables.values(), ignore_index=True)
    if not csv.overlay.is_unique:
        raise ValueError("Expected a different overlay key for every comparison")
    with (output / "tenor_context.csv.gz").open("wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=6) as zipped:
            csv.to_csv(zipped, index=False, lineterminator="\n", float_format="%.15g")
    heatmap(tables, output)
    write_html(tables, output)
    write_note(tables, output, stamp)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cutoff", required=True)
    build(**vars(cli.parse_args()))
