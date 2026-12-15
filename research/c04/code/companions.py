"""Cross-market paths conditional on the realised SPX case.

Run after scenarios.build(). The four sets are overlapping views of a single
date ledger. Only derived changes, coverage and dated overlays leave the work
directory. No downloads, fitted rules, ranking, probabilities or forecasts.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import json

import numpy as np
import pandas as pd

if __package__:
    from . import chartbook
else:
    import chartbook


CASES = {"Rebound": "Stabilise or rebound", "Continue": "Keep falling", "Worse": "Much worse"}
SETS = {"CORE": "Core", "WIDER": "Wider", "BOTH": "Both", "DROP": "Raw"}
MARKETS = ("SPX NDX SOX BKX SPXEW RUT EEM N225 KOSPI TAIEX HSI DAX SX5E DXY "
           "EURUSD AUDUSD AUDJPY GBPUSD USDJPY USDCNH VIX HYG_LQD US2Y US10Y "
           "US2Y10Y BRENT COPPER GOLD_FUT").split()
FX = set("DXY EURUSD AUDUSD AUDJPY GBPUSD USDJPY USDCNH".split())
RATES = {"US2Y", "US10Y", "US2Y10Y"}
LABEL = {"N225": "Nikkei", "HYG_LQD": "HYG/LQD", "US2Y10Y": "US 2s10s", "GOLD_FUT": "Gold"}
WIDE = set("SOX BKX SPXEW RUT EEM HYG LQD".split())
SHORT = (1, 3, 5, 10, 20)
BOOK = "companions.html"
RANGE = 60
LAG = 3
DAYS_PER_MONTH = 365.2425 / 12


def iso(date):
    return pd.Timestamp(date).date().isoformat()


def unit(asset):
    return "bp" if asset in RATES else "pts" if asset == "VIX" else "%"


def label(asset):
    return LABEL.get(asset, asset)


def horizons(clock):
    return {**{str(h): h for h in SHORT}, "final": int(clock["sessions"])}


def read_tape(work, asset, cutoff):
    """Use already screened Phase 1 dates. Do not re-time them to a common UTC close."""
    if asset == "HYG_LQD":
        # Common dates first. No independent as-of joins between ETF legs.
        paired = pd.concat([read_tape(work, a, cutoff) for a in ("HYG", "LQD")],
                           axis=1, join="inner").dropna()
        if not paired.gt(0).all().all():
            raise ValueError("Nonpositive fund quotation")
        return (paired.HYG / paired.LQD).rename(asset)
    file = work / ("wide" if asset in WIDE else "core") / "bars" / (asset + ".csv")
    df = pd.read_csv(file, parse_dates=["date"], float_precision="round_trip",
                     usecols=lambda c: c in {"date", "close", "cut_utc", "available_utc"})
    # Censor to the refresh cutoff. Historical dates are still market labels,
    # including predecessor series and retrospectively reconstructed values.
    dated = df.date <= cutoff.tz_localize(None).normalize()
    for key in ("cut_utc", "available_utc"):
        if key in df:
            stamp = pd.to_datetime(df[key], utc=True, format="mixed")
            dated &= stamp.isna() | (stamp <= cutoff)
    s = df.loc[dated].dropna(subset=["close"]).set_index("date").close.rename(asset)
    if not (len(s) and s.index.is_unique and s.index.is_monotonic_increasing and np.isfinite(s).all()):
        raise ValueError(f"Bad or missing Phase 1 tape for {asset}")
    return s


def date_ledger(output, spx, clock):
    """Carry through the desk's classifications, never infer a leg's own case."""
    raw = pd.read_csv(output / "scenarios.csv", keep_default_na=False)
    collections = {k: raw.loc[raw[k.lower()].eq("Keep") if k in ("CORE", "WIDER")
                              else raw.lens.eq(k)].copy() for k in SETS}
    picks = pd.concat([df.assign(collection=k) for k, df in collections.items()], ignore_index=True)
    rows = []
    for match, same in picks.groupby("match", sort=True):
        if same.session.nunique() != 1 or same.scenario.nunique() != 1 or same.through.nunique() != 1:
            raise ValueError("Conflicting SPX case for " + match)
        first = same.iloc[0]
        i = int(first.session)
        if iso(spx.index[i]) != match or first.scenario not in CASES:
            raise ValueError("Input does not agree with the SPX tape")
        rec = dict(match=match, scenario=first.scenario,
                   sources=" ".join(sorted(same.lens.unique())),
                   source_clocks=" ".join(sorted(same.original_clock.unique())))
        for key in SETS:
            item = same.loc[same.collection == key]
            rec[key.lower()] = not item.empty
            rec["source_" + key.lower()] = " ".join(sorted(item.lens.unique()))
            rec["spx_figure_" + key.lower()] = "" if item.empty else item.figure.iat[0]
        for key, h in horizons(clock).items():
            rec["spx_" + key] = iso(spx.index[i + h])
            value = 100 * (spx.iloc[i + h] / spx.iloc[i] - 1)
            col = key if key == "final" else "next_" + key
            np.testing.assert_allclose(same[col].astype(float), value, rtol=0, atol=1e-9)
        if rec["spx_final"] != first.through:
            raise ValueError("Terminal SPX date mismatch")
        rows.append(rec)
    result = pd.DataFrame(rows)
    if result.empty:
        raise ValueError("Generate the core comparisons before building companions")
    return result.sort_values("match", ascending=False).reset_index(drop=True)


@dataclass
class Tape:
    asset: str
    days: pd.DatetimeIndex
    prices: np.ndarray
    breaks: np.ndarray
    gap: int

    @classmethod
    def make(cls, series):
        gap = 7 if series.name in FX else 14
        days = series.index
        gaps = np.diff(days.to_numpy(dtype="datetime64[D]").astype(np.int64))
        return cls(series.name, days, series.to_numpy(dtype=float),
                   np.r_[0, np.flatnonzero(gaps > gap) + 1, len(days)], gap)

    def bounds(self, i):
        p = np.searchsorted(self.breaks, i, side="right")
        return int(self.breaks[p-1]), int(self.breaks[p] - 1)

    def locate(self, target, prior=None):
        """The most recent actual close no more than three days before the SPX date."""
        t = pd.Timestamp(target)
        i = int(self.days.searchsorted(t, side="right")) - 1
        if i < 0:
            return None, "before_history"
        if (t - self.days[i]).days > LAG:
            return None, "older_than_3d"
        if prior is not None:
            if i <= prior:
                return None, "no_fresh_close"
            if i > self.bounds(prior)[1]:
                return None, "gap"
        return i, "ok"

    def moves(self, base, values):
        changes = values - self.prices[base]
        return changes if unit(self.asset) != "%" else changes * (100.0 / abs(self.prices[base]))

    def curve(self, base, stop, title, note=""):
        first = max(self.bounds(base)[0], base - RANGE)
        if first >= base or stop > self.bounds(base)[1]:
            raise ValueError("Cannot illustrate a broken or empty path")
        dates = self.days[first:stop+1]
        y = self.moves(base, self.prices[first:stop+1])
        x = (dates - self.days[base]).days.to_numpy() / DAYS_PER_MONTH
        return chartbook.curve(title, dates, y, base - first, x=x, months=True, note=note)

    def compare(self, item, steps, current):
        row = {k: item[k] for k in ("match", "scenario", *(k.lower() for k in SETS))}
        base, status = self.locate(item["match"])
        if base is not None:
            if self.prices[base] == 0 and unit(self.asset) == "%":
                base, status = None, "zero_base"
        row.update(asset=self.asset, unit=unit(self.asset), current=current["end"],
                   base_status=status, local_match="" if base is None else iso(self.days[base]),
                   lag_days=None if base is None else (pd.Timestamp(item["match"]) - self.days[base]).days,
                   start="", through="", figure="", slot=None)
        last_valid = None
        for key in steps:
            idx, state = ((None, status) if base is None else self.locate(item["spx_" + key], base))
            val = np.nan if idx is None else self.moves(base, self.prices[idx])
            row[key if key == "final" else "next_" + key] = val
            row["date_" + key] = "" if idx is None else iso(self.days[idx])
            row["status_" + key] = state
            if idx is not None:
                last_valid = max(idx, last_valid or 0)
        if last_valid is None:
            return row, None
        # Plot every observed local close up to the final US date when possible.
        # A stale quote or a gap can truncate a path. Neither enters that median.
        final_bound = max(item["spx_final"], item["spx_20"])
        last = int(self.days.searchsorted(pd.Timestamp(final_bound), side="right")) - 1
        stop = min(last, self.bounds(base)[1])
        if stop < last_valid or stop >= self.days.get_loc(pd.Timestamp(current["end"])):
            raise ValueError("Historical continuation crosses a gap or the current comparison")
        tags = [SETS[c] for c in SETS if row[c.lower()]]
        close = pretty(row["final"], row["unit"])
        text = (f"SPX match {item['match']} · SPX endpoint {item['spx_final']} · "
                f"local terminal move {close} · " + ", ".join(tags))
        if row["status_final"] != "ok":
            text += " · Terminal comparison unavailable. Last plotted date may be earlier."
        path = self.curve(base, stop, "/".join(tags), text)
        row.update(start=path["start"], through=path["through"])
        return row, path


def pretty(x, u, digits=None):
    if not np.isfinite(x):
        return "—"
    n = digits if digits is not None else (1 if u == "bp" else 2)
    if x and round(abs(x), n) == 0:
        s = f"{x:+.4f}".replace("-", "−") if abs(x) >= .00005 else "≈0"
    else:
        s = f"{x:+.{n}f}".replace("-", "−") if x else f"{x:.{n}f}"
    return s + (u if u == "%" else " " + u)


def assemble(work, dates, clock, cutoff):
    memberships = dates.to_dict("records")
    steps = horizons(clock)
    records, coverage, pages = [], [], []
    for asset in MARKETS:
        tape = Tape.make(read_tape(work, asset, cutoff))
        current = int(tape.days.searchsorted(pd.Timestamp(clock["spx_close"]), side="right") - 1)
        if current < 1:
            raise ValueError(f"No current comparator for {asset}")
        now = tape.curve(current, current, "Current")
        current_age = (pd.Timestamp(clock["spx_close"]) - tape.days[current]).days
        by_case = {c: [] for c in CASES}
        rows = []
        for item in memberships:
            rec, curve = tape.compare(item, steps, now)
            rows.append(rec)
            if curve is not None:
                by_case[item["scenario"]].append((rec, curve))
        for case, pairs in by_case.items():
            for i in range(0, len(pairs), 5):
                chunk = pairs[i:i+5]
                page = f"{asset}-{case}-{i//5+1}"
                for slot, (rec, line) in enumerate(chunk, 1):
                    rec.update(figure=BOOK + "#" + page, slot=slot)
                    line["label"] = f"#{slot} · " + line["label"]
                subtitle = (f"SPX outcome at +{clock['sessions']} US sessions. "
                            f"Page {i//5+1} of {(len(pairs)+4)//5} for this case.")
                if current_age:
                    subtitle += f" Current local print is {current_age} calendar days earlier."
                notes = ("Tap a date to see its SPX reference and terminal move. "
                         "Black ends at the current local close. Each past line uses up to 60 prior local changes.")
                if asset == "HYG_LQD":
                    notes += " ETF price ratio including duration exposure. No spread observations."
                foot = ("The grouping uses the subsequent SPX result. Clocks differ. Earlier market closes "
                        "can precede the US target by up to three days. A truncated path may lack a terminal comparison.")
                pages.append(chartbook.page(page, f"{label(asset)} · {CASES[case]}", subtitle,
                    f"Change from local match ({unit(asset)})", now, [p for _, p in chunk],
                    category=f"Cross-market paths · {asset}", clock="Months from local match",
                    description=notes, foot=foot))
        records.extend(rows)
        frame = pd.DataFrame(rows)
        n_ok = frame.base_status.eq("ok")
        coverage.append(dict(asset=asset, unit=unit(asset), first=iso(tape.days[0]), last=iso(tape.days[current]),
            current_start=now["start"], current_age_days=current_age, current_changes=now["zero"],
            source=("HYG and LQD, common dates" if asset == "HYG_LQD" else "Phase 1 " +
                    ("wide" if asset in WIDE else "core")),
            gap_limit_days=tape.gap, historical_breaks=len(tape.breaks)-2, candidate_dates=len(frame),
            mapped=int(n_ok.sum()), earlier_close=(frame.lag_days > 0).sum(),
            before_history=frame.base_status.eq("before_history").sum(),
            stale_anchor=frame.base_status.eq("older_than_3d").sum(),
            plotted=frame.figure.ne("").sum(), shorter_prehistories=sum(
                line["zero"] < RANGE for pairs in by_case.values() for _, line in pairs),
            **{"n_" + k: frame["status_" + k].eq("ok").sum() for k in steps},
            terminal_too_old=(n_ok & frame.status_final.eq("older_than_3d")).sum(),
            terminal_gap=(n_ok & frame.status_final.eq("gap")).sum()))
    panel = pd.DataFrame(records)
    panel[["lag_days", "slot"]] = panel[["lag_days", "slot"]].astype("Int64")
    return panel, pd.DataFrame(coverage), pages


def summarize(panel, clock):
    rows = []
    for collection in SETS:
        flag = panel[collection.lower()]
        for case in CASES:
            case_rows = panel[flag & panel.scenario.eq(case)]
            for asset in MARKETS:
                df = case_rows[case_rows.asset.eq(asset)]
                end = df.dropna(subset=["final"])
                record = dict(collection=collection, scenario=case, asset=asset, unit=unit(asset),
                              horizon=clock["sessions"], n_spx=len(df),
                              n_anchor=df.base_status.eq("ok").sum())
                for k in horizons(clock):
                    y = df["next_" + k if k != "final" else k].dropna()
                    record["n_" + k] = len(y)
                    record["median_" + k] = y.median() if len(y) else np.nan
                record.update(min_final=end.final.min(), max_final=end.final.max(),
                              terminal_matches=" ".join(end.match),
                              figures=" ".join(df.loc[df.figure.ne(""), "figure"].unique()),
                              details=f"companions_index.html#{collection}/{case}/{asset}")
                rows.append(record)
    return pd.DataFrame(rows)


def cards(output, stats, clock):
    """Three phone tables with the native units and actual N on each cell."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    if __package__:
        from . import figures as f
    else:
        import figures as f
    f.init()
    data = stats.set_index(["scenario", "asset", "collection"])
    stops = {"SPX", "N225", "DXY", "VIX", "US2Y", "BRENT"}
    xs = np.linspace(.325, .883, len(SETS))
    for case, heading in CASES.items():
        fig = plt.figure(figsize=(7.15, 11.15))
        f.section(fig, "SPX OUTCOME   /   HISTORICAL", f.when(clock["spx_close"]), .967)
        f.txt(fig, .055, .920, heading, 22, f.INK, "bold")
        f.txt(fig, .055, .88, f"Median move after {clock['sessions']} US sessions. Count in parentheses.",
              11.7, f.CALM)
        f.txt(fig, .055, .835, "Market", 11.2, f.INK, "bold")
        for x, group in zip(xs, SETS):
            f.txt(fig, x, .835, SETS[group], 11.4, f.INK, "bold", "center")
        y = .804
        for i, asset in enumerate(MARKETS):
            if asset in stops:
                y -= .007
                f.line(fig, y + .017)
            if i % 2 == 0:
                fig.add_artist(Rectangle((.047, y-.01195), .91, .0239, transform=fig.transFigure,
                                         facecolor="#f4f7f8", edgecolor="none", zorder=0))
            u = unit(asset)
            tag = label(asset) + ({"%":"", "bp":" bp", "pts":" pts"}[u])
            f.txt(fig, .055, y, tag, 11, f.INK, "bold" if asset == "SPX" else "normal")
            for x, group in zip(xs, SETS):
                line = data.loc[case, asset, group]
                n, v = line.n_final, line.median_final
                s = "—"
                if n:
                    dec = 0 if u == "bp" and abs(v - round(v)) < 1e-8 else 1
                    if abs(v) < .05:
                        dec = 2
                    if abs(v) < .005:
                        val = "≈0"
                    else:
                        val = f"{v:+.{dec}f}".replace("-", "−")
                    s = f"{val} ({n})"
                color = "#005d80" if v > .005 else "#ab461a" if v < -.005 else f.CALM
                f.txt(fig, x, y, s, 10.8, color, "bold" if asset == "SPX" else "normal", "center")
            y -= .024
        f.line(fig, y+.002)
        f.txt(fig, .055, y-.022, "Moves are % unless marked. HYG/LQD is an ETF price ratio.", 10.4, f.INK)
        f.txt(fig, .055, y-.048, "Blue = higher   ·   Orange = lower   ·   Dash = no eligible close", 10, f.CALM)
        f.txt(fig, .055, y-.074, "SPX outcomes define the groups after the fact. The sets overlap.", 10, f.CALM)
        fig.savefig(output / f"companions_{case}.png", dpi=170, metadata={"Software":"C04 / Matplotlib"})
        plt.close(fig)


def directory(output, panel, dates, coverage, stats, clock):
    """Keep the dates underlying each median one tap from the dated overlays."""
    keys = list(horizons(clock))
    vals = ["next_" + k if k != "final" else k for k in keys]
    packets = {}
    for a, df in panel.groupby("asset", sort=False):
        focus = df.set_index("match").loc[dates.match]
        packet = focus[["local_match", "figure", "slot"]].rename(
            columns={"local_match": "d", "figure": "f", "slot": "i"}).copy()
        for prefix, cols in [("v", vals), ("last", ["date_" + k for k in keys]),
                             ("status", ["status_" + k for k in keys])]:
            packet[prefix] = focus[cols].values.tolist()
        packets[a] = json.loads(packet.to_json(orient="records", double_precision=12))
    sums = {}
    for row in stats.to_dict("records"):
        name = "/".join(row[k] for k in ["collection", "scenario", "asset"])
        sums[name] = [[row["n_" + k], pretty(row["median_" + k], row["unit"])] for k in keys]
    info = dict(sets=SETS, outcomes=CASES, names={a:label(a) for a in MARKETS},
                units={a:unit(a) for a in MARKETS}, horizons=list(horizons(clock).values()), keys=keys,
                current=coverage.set_index("asset")["last"].to_dict(), packets=packets, sums=sums,
                dates=[dict(date=d["match"], scenario=d["scenario"],
                            groups=[c for c in SETS if d[c.lower()]],
                            cutoffs=[d["spx_" + k] for k in keys],
                            origins={k:d["spx_figure_" + k.lower()] for k in SETS})
                       for d in dates.to_dict("records")])
    blob = json.dumps(info, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    (output / "companions_index.html").write_text(INDEX.replace("<!--DATA-->", blob), encoding="utf-8")


INDEX = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cross-market paths by SPX outcome</title>
<style>
*{box-sizing:border-box}body{background:#f3f6f7;margin:0;font:15px/1.45 system-ui,sans-serif;color:#102537}
main{max-width:700px;margin:auto;padding:20px 12px 30px}header{display:flex;justify-content:space-between;align-items:center}
header b{font-size:12px;text-transform:uppercase;letter-spacing:1px;color:#00674f}h1{font-size:clamp(23px,4.5vw,30px);line-height:1.17;letter-spacing:-.5px}
h1,p{margin:10px 0}small,p,footer{color:#506578}small{font-size:13px}
a{color:#005c8c;text-underline-offset:3px}section{background:white;border:1px solid #d9e4e9;border-radius:11px;padding:14px 16px;margin:14px 0}
#control{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px}
label{font-size:12px;font-weight:650;color:#526776;min-width:0}
select{display:block;color:#102537;font-size:16px;background:white;border:1px solid #cbd9dc;border-radius:6px;
width:100%;min-width:0;margin-top:3px;padding:4px 8px;height:40px}
#totals{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:12px 0 8px}
button{text-align:center;cursor:pointer;background:#f1f5f7;border:1px solid transparent;border-radius:7px;padding:6px 0;
color:#183247;font:13px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
button em{display:block;font-size:15px;font-style:normal;font-weight:720}button[aria-pressed=true]{border-color:#096184;background:#eaf6f9}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{text-align:left;vertical-align:top;font-size:14px;padding:9px 2px;border-bottom:1px solid #dbe4e7}
td:last-child,th:last-child{text-align:right}th{font-size:12px;color:#526776}td small{display:block}
#info{font-size:14px;color:#122a40;margin:10px 0}#count{font-weight:650;color:#102537}
#missing{vertical-align:middle}footer{font-size:13px}details{margin-top:10px}summary{cursor:pointer;color:#005c8c}
@media(max-width:460px){main{padding:16px 8px}section{padding:13px 9px}body{font-size:14px}td,td small{font-size:12px}
#control{gap:6px 8px}select{padding:4px;font-size:15px}#totals{gap:4px}button em{font-size:14px}}
@media(max-width:370px){#control{grid-template-columns:minmax(0,41fr) minmax(0,59fr)}}
@media(max-width:340px){td,td small,th{font-size:11px}select{font-size:14px}button em{font-size:13px}}
</style></head><body><main>
<header><b>Cross-market paths</b><small id="now"></small></header>
<h1>What moved alongside SPX?</h1>
<p>The subsequent SPX close defines the outcome. It was unknown at the match. The same date can appear in multiple sets.</p>
<section><div id="control">
<label>Date set<select id="set"></select></label>
<label>SPX outcome<select id="case"></select></label>
<label>Market<select id="asset"></select></label>
<label>US sessions ahead<select id="h"></select></label></div>
<p id="info"></p>
<small>Tap a median to inspect the underlying dates.</small>
<div id="totals"></div>
<small id="units"></small>
<details><summary>Sets and timing</summary>
<p>Core uses the five reference comparisons. Wider also includes the supplementary comparisons.
Both requires declines at least as large over five and twenty sessions in percentage and volatility terms.
Raw uses percentages alone. These last two sets are absent if either current span has no loss.</p>
<p>Rebound includes unchanged closes. Worse means a loss of at least one historical horizon standard deviation.
Continue covers the other negative finishes. US dates determine the horizons. A local close must be on or up to
three calendar days before its US date, with a fresh print after the local anchor. The dates are market labels.
Publication times can differ.</p></details></section>
<section><div id="count"></div>
<label><input type="checkbox" id="missing"> Include dates without an eligible move</label>
<table><thead><tr><th>SPX dates</th><th>Local dates</th><th>Move</th></tr></thead><tbody id="rows"></tbody></table>
<p><small>First line = match. Second = end. Select an SPX date for its original set, or the move for the local overlay.
The line number identifies the local path on that page.</small></p>
</section>
<footer>Use the files in their original folders. The local overlays use elapsed months around the actual market date.
The chart continues to the last US comparison date where possible, even when the table shows an earlier move.
Counts refer to historical dates with valid closes.</footer>
</main><script type="application/json" id="db"><!--DATA--></script>
<script>
"use strict";
const $=id=>document.getElementById(id), data=JSON.parse($("db").textContent);
const query=location.hash.slice(1).split("/");
function fill(id,items,value,fallback){
 const sel=$(id);for(const [k,v] of Object.entries(items))sel.add(new Option(v,k));
 sel.value=Object.hasOwn(items,value)?value:fallback;sel.onchange=show;
}
fill("set",data.sets,query[0],"WIDER");fill("case",data.outcomes,query[1],"Rebound");
fill("asset",data.names,query[2],"SPX");
fill("h",Object.fromEntries(data.horizons.map((h,i)=>[data.keys[i],"+"+h+(i===5?" · end":"")])),query[3],"final");
const reasons={no_fresh_close:"No new close",gap:"Break in series",before_history:"Before history",
 older_than_3d:"Stale close",zero_base:"Zero base"};
function make(tag,text){let e=document.createElement(tag);e.textContent=text;return e}
function link(url,text){let e=make("a",text);e.href=url;e.target="_blank";e.rel="noopener";return e}
function show(){
 const collection=$("set").value,code=$("case").value,a=$("asset").value,h=data.keys.indexOf($("h").value);
 const key=[collection,code,a].join("/"),summary=data.sums[key];
 const current=data.current[a],span=data.horizons[h],u=data.units[a];
 $("now").textContent="Current "+current;
 $("info").textContent=data.names[a]+" · "+data.sets[collection]+" · "+data.outcomes[code];
 $("units").textContent=a==="HYG_LQD"?"HYG/LQD is a ratio of common-date ETF prices with duration exposure. It has no OAS observations.":
   u==="pts"?"VIX moves use index points.":u==="bp"?"Changes are in basis points. A positive 2s10s change means steepening.":
   "Positive means the quoted market rose. For FX, the first currency strengthened.";
 $("totals").replaceChildren();
 summary.forEach(([n,v],j)=>{
  let b=make("button","+"+data.horizons[j]+(j===5?" end":""));b.setAttribute("aria-pressed",j===h);
  b.append(make("em",v),make("span","n = "+n));b.onclick=()=>{$("h").value=data.keys[j];show()};$("totals").append(b);
 });
 const box=$("rows");box.replaceChildren();let total=0;
 data.dates.forEach((d,j)=>{
   if(!d.groups.includes(collection)||d.scenario!==code)return;
   total++;const item=data.packets[a][j],val=item.v[h],ok=val!==null;
   if(!ok&&!$("missing").checked)return;
   const row=make("tr",""),spx=make("td",""),local=make("td",item.d||"—"),amount=make("td","");
   spx.append(link(d.origins[collection],d.date),make("small",d.cutoffs[h]));
   local.append(make("small",item.last[h]||"—"));
   if(ok){
     let digits=u==="bp"?1:2;
     if(Math.abs(val)<.005&&val!==0)digits=4;
     let s=(val>0?"+":val<0?"−":"")+Math.abs(val).toFixed(digits)+(u==="%"?u:" "+u);
     amount.append(link(item.f,s),make("small","Line "+item.i));
   }else{
     amount.append(make("small",reasons[item.status[h]]||"Unavailable"));
     if(item.f)amount.append(link(item.f,"Other horizons"));
   }
   row.append(spx,local,amount);box.append(row);
 });
 $("count").textContent=summary[h][0]+" of "+total+" dates at +"+span;
 try{history.replaceState(null,"","#"+key+"/"+data.keys[h])}catch{}
}
$("missing").onchange=show;show();
</script></body></html>
"""


def report(output, dates, panel, coverage, summary, clock, n_pages):
    h = clock["sessions"]
    refs = summary.set_index(["collection", "scenario", "asset"])
    def cell(group, case, asset, key="final"):
        info = refs.loc[group, case, asset]
        amount = pretty(info["median_" + key], info.unit)
        n = info["n_" + key]
        return f"[{amount} ({n})]({info.details}/{key})"
    def triad(asset, group):
        return ", ".join(cell(group, case, asset) for case in CASES)

    core_tail = dates[dates.core & dates.scenario.eq("Worse")]
    lines = [
        "# Cross-market paths by SPX outcome", "",
        "**The groups use the subsequent SPX close.** The market changes below describe what happened alongside "
        "each outcome. They cannot identify that outcome in advance.",
        "",
        f"At +{h} US sessions the wider sample’s VIX medians were {triad('VIX', 'WIDER')} "
        "for rebound, continued decline and a much worse decline, respectively. The numbers in parentheses count "
        "dates with an eligible VIX close.",
        "",
        f"US 10-year yields in the same order moved {triad('US10Y', 'WIDER')} in the wider sample." +
        (f" Requiring both the raw and scaled loss thresholds gives {triad('US10Y', 'BOTH')}."
         if dates.both.any() else " The current query produced no dates meeting both loss tests."),
        "",
        "[Browse by date set, SPX outcome, market and horizon](companions_index.html) · "
        "[Dated overlays](companions.html) · [All medians](companions_summary.csv) · "
        "[Observation dates](companions_dates.csv) · [Coverage](companions_coverage.csv)",
        "",
        "In the full release, download the [cross-market book](companions.html) and tap **Compare two dates**. "
        "Choose a pair and switch between markets where both have a path. Each date keeps the actual local "
        "observation. The indicator panel separates the reference date from the date of availability. "
        "The [starting example](two_dates.png) is a retrospective comparison.",
        "",
        f"The current SPX close is dated **{clock['spx_close']}**. The {h}-session clock runs to "
        f"**{clock['through']}** on the [current calendar](clock.json). Each historical comparison ends "
        f"after the same number of observed US sessions. The [source ledger](scenarios.csv) supplies every classification.",
        "",
        "## Which dates enter?", "",
        "| Date set | Rebound | Continue | Worse | Distinct dates | First to last SPX match |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for group, title in SETS.items():
        g = dates[dates[group.lower()]]
        counts = []
        for case in CASES:
            info = refs.loc[group, case, "SPX"]
            counts.append(f"[{info.n_final}]({info.details})")
        span = f"{g.match.min()} to {g.match.max()}" if len(g) else "No qualifying dates"
        lines.append(f"| {title} | " + " | ".join(counts) + f" | {len(g)} | {span} |")
    memberships = int(dates[[k.lower() for k in SETS]].sum().sum())
    lines += [
        "",
        f"The {memberships} memberships refer to {len(dates)} distinct SPX match dates. Each contributes once per "
        "set and market. Nearby episodes and different sets overlap. Changing a market can also change the era "
        "and the denominator. Compare matched dates in the browser before attributing a difference to the market.",
        "",
        "- **Core** uses the five reference comparisons. **Wider** also includes the supplementary comparisons. "
        "Within each set, the scenario study takes matches in rank order across methods, at least sixty SPX sessions apart.",
        "- **Both** requires five- and twenty-session declines at least as large as the current declines in percentage "
        "and own-volatility terms. **Raw** uses percentage declines alone. Each screen keeps its own sixty-session spacing. "
        "Neither screen operates if one current interval lacks a loss.",
        "- **Rebound** includes an unchanged finish. **Worse** requires a loss of at least one historical horizon "
        f"standard deviation, using the match’s trailing 60-session daily return deviation times √{h}. "
        "**Continue** means a smaller negative finish. The classification ignores the path to that finish.",
    ]
    if len(core_tail) == 1:
        match = core_tail.match.iat[0]
        plot = panel.loc[panel.asset.eq("SPX") & panel.match.eq(match), "figure"].iat[0]
        lines += ["", f"**Only [{match}]({plot}) enters the core Worse group.** Each reported core change there "
                  "is a single observation."]
    lines += ["", "## Terminal changes", ""]
    for case, title in CASES.items():
        lines += [f"[![{title}, median moves and counts](companions_{case}.png)]"
                  f"(companions_index.html#WIDER/{case}/SPX)", ""]
    lines += ["## The first five US sessions", "",
              "Each cell links to the dates behind the wider sample median. Check the count in parentheses before "
              "comparing it with the terminal observation. All dates stay grouped by the **terminal** SPX result.",
              "",
              "| Market | Rebound | Continue | Worse |", "|---|---:|---:|---:|"]
    for asset in MARKETS:
        vals = [cell("WIDER", case, asset, "5") for case in CASES]
        lines.append(f"| {label(asset)} | " + " | ".join(vals) + " |")
    lines += [
        "",
        "## Dates, units and availability", "",
        f"- The [market ledger](companions.csv) records {len(panel):,} market/date pairs, including unavailable "
        f"histories. {coverage.plotted.sum():,} have at least one valid continuation. "
        f"{coverage.n_final.sum():,} have an eligible +{h} close. The [chart index](companions_charts.csv) links "
        f"to every historical line across {n_pages:,} pages. A repeated current path is the comparator for that page.",
        "- The starting date is the SPX **match** in the scenario ledger. The originating macro or policy date can "
        "differ. Use the same or most recent earlier local close, up to three calendar days old, at the start and "
        "at +1, +3, +5, +10, +20"+(f" and +{h}" if h!=20 else "")+" SPX sessions. "
        +(f"The supplemental +20 observation extends past the +{h} scenario endpoint. " if h<20 else "")+
        "A horizon needs a fresh print after the local start. "
        "A holiday without one stays blank. Two horizons may use the same print. No interpolation.",
        "- A gap exceeding seven calendar days for FX including DXY, or fourteen elsewhere, breaks the history. "
        "Early valid horizons remain when a later one fails. A chart can end at the last observed close before a "
        "gap or stale endpoint. Only eligible closes enter the medians.",
        "- Each line shows up to sixty local changes before its match, followed by observed local closes through "
        "the later of the US endpoint and the 20th close. Months on the axis are elapsed calendar days divided by 365.2425/12 from the local "
        "match. The black line stops at the latest local comparison. Tap a historical line for its SPX dates.",
        "- US yields and the 10Y less 2Y slope are in bp. VIX is in index points. Other changes are percentages "
        "of the absolute anchor price. A higher FX quote means a stronger first currency. HYG/LQD is the ratio "
        "of ETF closing prices on common dates. It includes duration, distribution and fund-price effects. "
        "It does not measure option-adjusted spreads.",
        "- This is a market-date alignment. Asian closes generally precede the US close. The 17:00 New York FX "
        "roll comes later, and US yield publication can follow the equity close. Earlier H.15 releases have "
        "uncertain timestamps. Historical observations can "
        "include later backfills and predecessor series. No claim is made about information then available or "
        "synchronous execution. DAX includes reinvestment. Commodity futures can contain roll effects.",
        "",
        "[Phase 1 coverage](../phase1/wide/coverage.csv) · [Cash and futures](../cash_notes.md) · "
        "[FX](../fx_notes.md) · [Treasury fixes](../rates_notes.md) · [SPX scenario book](scenarios.html)",
    ]
    (output / "companions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def validate(panel, pages, dates, stats, clock):
    """Guard denominator, chart and group consistency on every weekly refresh."""
    if len(panel) != len(dates) * len(MARKETS) or panel.duplicated(["match", "asset"]).any():
        raise ValueError("Expected one row per SPX date and local market")
    keys = {BOOK + "#" + p["key"]: p for p in pages}
    if len(keys) != len(pages):
        raise ValueError("Nonunique chart identifier")
    if panel.figure.ne("").sum() != sum(len(p["lines"]) - 1 for p in pages):
        raise ValueError("Unindexed path")
    targets = dates.set_index("match")
    for r in panel[panel.figure.ne("")].to_dict("records"):
        path = keys[r["figure"]]["lines"][r["slot"]]
        if [path["start"], path["end"], path["through"]] != [r["start"], r["local_match"], r["through"]]:
            raise ValueError("Incorrect local overlay dates")
        for k in horizons(clock):
            if r["status_" + k] != "ok":
                continue
            target = pd.Timestamp(targets.at[r["match"], "spx_" + k])
            date = pd.Timestamp(r["date_" + k])
            anchor = pd.Timestamp(r["local_match"])
            if not (date > anchor and 0 <= (target - date).days <= LAG):
                raise ValueError("Market observation outside the date rule")
            pos = path["x"].index(round((date - anchor).days / DAYS_PER_MONTH, 5))
            value = r["next_" + k if k != "final" else k]
            if abs(path["y"][pos] - value) > .00000501:
                raise ValueError("Plotted change inconsistent with market ledger")
    if len(stats) != len(SETS)*len(CASES)*len(MARKETS):
        raise ValueError("Missing summary rows")
    for k in horizons(clock):
        if (stats["n_" + k] > stats.n_anchor).any():
            raise ValueError("Invalid denominator")


def build(work: Path, output: Path, cutoff: pd.Timestamp):
    """Use existing current comparisons and screened daily inputs. No web access."""
    work, output = Path(work), Path(output)
    cutoff = pd.to_datetime(cutoff, utc=True)
    clock = json.loads((output / "clock.json").read_text())
    if pd.Timestamp(clock["as_of_utc"]) != cutoff:
        raise ValueError("Scenarios and market tapes must share a cutoff")
    spx = read_tape(work, "SPX", cutoff)
    if iso(spx.index[-1]) != clock["spx_close"]:
        raise ValueError("Inconsistent SPX comparator")
    dates = date_ledger(output, spx, clock)
    panel, coverage, pages = assemble(work, dates, clock, cutoff)
    summary = summarize(panel, clock)
    validate(panel, pages, dates, summary, clock)
    chartbook.save_book(output / BOOK, "Historical SPX outcomes · other markets", pages=pages)
    chartbook.write_index(output / "companions_charts.csv", pages, BOOK)
    for name, df in [("companions", panel), ("companions_dates", dates),
                     ("companions_coverage", coverage), ("companions_summary", summary)]:
        df.to_csv(output / (name + ".csv"), index=False, lineterminator="\n", float_format="%.12g")
    directory(output, panel, dates, coverage, summary, clock)
    report(output, dates, panel, coverage, summary, clock, len(pages))
    cards(output, summary, clock)
    return panel, summary, coverage


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "phase5")
    args = cli.parse_args()
    stamp = pd.Timestamp((args.work / "core" / "as_of.txt").read_text().strip())
    build(args.work, args.output, stamp)
