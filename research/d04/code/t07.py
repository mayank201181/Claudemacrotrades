"""Asia rates scan, D04, 17 December 2026 close.

python code/t07.py           # rebuild from public inputs, then render
python code/t07.py --replay  # render only, using the committed event ledger

The ledger has no raw time series. Its Y_ and FX_ columns preserve common.state
names, including the C12 names fx_*d_pct and from_*_pct. Y_ changes and
distances from extrema are in bp. FX_ changes are % home currency vs USD.
Rows labelled 'curve_only' enable the homogeneous ChinaBond sensitivity.
The three 'marker' rows have no subsequent outcomes. Only the IDR marker
uses Refinitiv via Naver. IDR signal dates and endpoints always use SUN.
"""
import argparse
from pathlib import Path
import json

import numpy as np
import pandas as pd

from common import BLOCKS, _target, appendix, fmt, state, table
from public_us import CUT, WORK
from t07_sources import SOURCES, indonesia_marker, load
from t07_chart import chart

HERE = Path(__file__).resolve().parent
OUT = WORK / "t07"
LEDGER = HERE / "t07_events.csv"
CHART = HERE.parent / "charts" / "t07_asia.png"
LABELS = {"INR": "India 2y", "IDR": "Indonesia 10y", "CNY": "China 10y"}
RULES = {"INR": "≤ −35bp over 3 sessions", "IDR": "≥ +15bp over 3 sessions", "CNY": "new low"}
METRICS = {"d5_bp": "Yield bp · +5", "fx5_pct": "FX % · +5", "d20_bp": "Yield bp · +20", "fx20_pct": "FX % · +20"}
FEATURES = [key for block, fields in BLOCKS.items() if block != "position" for key in fields]
FEATURES += ["pre_date", "y2_date", "fx_5d_start", "fx_21d_start"]
BRIEF = "../../astra_tasks/D04_daily_2026-12-18.md"


def episodes(cc, y, fx, floor):
    """Signal on t. End on the h-th subsequent observation of the same local yield."""
    days = y.index.to_series()
    panel = pd.DataFrame(index=y.index)
    move = y.diff(3).mul(100).round(8)
    if cc == "CNY":
        # Previous running minimum only. Check the earlier vendor floor too.
        prior = y.cummin().shift()
        all_hits = y.lt(prior)
        hits = all_hits & y.lt(floor)
        panel["trigger_start"] = days.where(y.lt(prior) | prior.isna()).ffill().shift()
        panel["change_bp"] = (y - prior.clip(upper=floor)).mul(100).round(8)
        # The old hurdle has a different source. Do not attribute its date to a CGB print.
        panel.loc[prior.gt(floor), "trigger_start"] = pd.NaT
    else:
        hits = move.le(-35) if cc == "INR" else move.ge(15)
        all_hits = hits
        panel["trigger_start"] = days.shift(3)
        panel["change_bp"] = move
    panel["role"] = np.where(hits, "signal", "curve_only")
    panel["clear20"] = hits & hits.shift().rolling(20).sum().eq(0)
    panel["second"] = hits & hits.shift(fill_value=False) & ~hits.shift(2, fill_value=False)
    local_fx = fx.reindex(y.index)
    for n in [5, 20]:
        panel[f"end{n}"] = days.shift(-n)
        panel[f"d{n}_bp"] = (y.shift(-n) - y).mul(100).round(8)
        # Require an actual same-date ECB cross on BOTH dates. No carried FX.
        panel[f"fx{n}_pct"] = (local_fx.shift(-n) / local_fx - 1) * 100
        if panel[f"end{n}"].dropna().gt(CUT).any():
            raise ValueError("Future endpoint")
    out = panel.loc[all_hits & (y.index.year >= 2010) & (y.index < CUT)].copy()
    assert out.index.is_unique and out.index.is_monotonic_increasing
    assert out.end5.dropna().gt(out.end5.dropna().index.to_series()).all()
    return out


def panel(cc, y, y2, fx, floor):
    p = episodes(cc, y, fx, floor)
    p.loc[CUT, "role"] = "marker"
    p["ccy"] = cc
    if cc == "IDR":
        marker = indonesia_marker(y)
        p.at[CUT, "trigger_start"] = marker.index[-4]
        p.at[CUT, "change_bp"] = round(100 * (marker.iloc[-1] - marker.iloc[-4]), 2)
        p.at[CUT, "second"] = True
    # A separate FX panel keeps 16 Dec comparison points even when the
    # directly observed rate history ends early. No yield gap is filled.
    for prefix, s in (("Y_", y), ("FX_", fx)):
        raw = state(s, y2=y2, is_yield=(prefix == "Y_"))
        dates = p.index[p.index < CUT]
        # Pick the row whose PREVIOUS mark was the last before t. E.g. for a
        # Sunday CGB quote, the Monday state contains only Friday's ECB data.
        positions = raw.index.searchsorted(dates, side="left")
        past = raw.iloc[positions][FEATURES].copy()
        past.index = dates
        past = past.reindex(p.index)
        snapshot = _target(raw, CUT)
        if cc == "IDR" and prefix == "Y_":
            snapshot = _target(state(marker, y2=y2, is_yield=True), CUT)
        for key in FEATURES:
            past.at[CUT, key] = snapshot[key]
        assert past.pre_date.lt(past.index.to_series()).all()
        assert (past.y2_date.isna() | past.y2_date.le(past.pre_date)).all()
        p = p.join(past.add_prefix(prefix))
    return p.rename_axis("day0")


def rebuild():
    data, fx, floor, screened = load()
    panels = [panel(cc, y, y2, fx[cc], floor) for cc, (y, y2) in data.items()]
    # Possible holiday repeats affect some endpoints but not the main signal set.
    reduced = episodes("INR", screened, fx.INR, floor)
    assert reduced.index.equals(panels[0].index[:-1])
    assert reduced.d5_bp.median() == 30.5 and reduced.d20_bp.median() == 29.4
    pd.concat(panels).to_csv(LEDGER, date_format="%Y-%m-%d", float_format="%.12g")


def read_panel():
    cols = pd.read_csv(LEDGER, nrows=0).columns
    dates = [c for c in cols if c.endswith(("_date", "_start")) or c in ["day0", "end5", "end20"]]
    data = pd.read_csv(LEDGER, parse_dates=dates, index_col="day0")
    data["clear20"] = data.clear20.eq(True)
    data["second"] = data.second.eq(True)
    assert set(data.ccy) == set(LABELS)
    for cc, p in data.groupby("ccy"):
        assert p.index.is_unique and p.index.is_monotonic_increasing
        assert p.role.eq("marker").sum() == 1 and p.at[CUT, "role"] == "marker"
        assert p.loc[CUT, list(METRICS)].isna().all()
        assert (p.Y_pre_date < p.index).all() and (p.FX_pre_date < p.index).all()
        assert p.at[CUT, "FX_pre_date"] == pd.Timestamp("2026-12-16")
        hist = p.loc[p.role.eq("signal")]
        if cc == "INR":
            assert hist.change_bp.le(-35).all() and len(hist) == 7
            assert hist.Y_above_50.eq(1).all() and hist.Y_above_200.eq(1).all()
            assert hist.Y_rv_ratio.gt(1).all() and hist.d5_bp.gt(0).sum() == 6
        elif cc == "IDR":
            assert hist.change_bp.ge(15).all() and len(hist) == 446
            assert hist.change_bp.eq(15).any()
            assert p.at[CUT, "trigger_start"] == pd.Timestamp("2026-12-14")
            assert p.at[CUT, "change_bp"] == 15.9 and p.at[CUT, "second"]
            assert p.at[CUT, "Y_pre_date"] == pd.Timestamp("2026-12-16")
            assert p.at[CUT, "Y_fx_5d_pct"] == 15.9 and p.at[CUT, "Y_fx_21d_pct"] == 52.7
        else:
            assert hist.change_bp.lt(0).all() and len(hist) == 56
            assert p.role.eq("curve_only").sum() == 9
        for n in (5, 20):
            end = p[f"end{n}"]
            assert (end.dropna() <= CUT).all()
            assert end.isna().equals(p[f"d{n}_bp"].isna())
            assert p.loc[end.isna(), f"fx{n}_pct"].isna().all()
    return data


def details(p, cc, use_fx=False):
    prefix = "FX_" if use_fx else "Y_"
    frame = p[[prefix + key for key in FEATURES]].rename(columns=lambda c: c.removeprefix(prefix))
    frame.attrs.update(unit="%" if use_fx else "bp", rate="local 2y")
    name = f"{cc} FX" if use_fx else f"{LABELS[cc]} yield"
    date = frame.at[CUT, "pre_date"]
    title = f"{name} through {date:%d %b} · splits and closest prior signals"
    if cc == "IDR" and not use_fx:
        title = "Indonesia 10y · Refinitiv through 16 Dec vs earlier SUN signals"
    if (CUT - date).days > 1:
        title = f"{name} · stale by {(CUT - date).days} days · historical comparison only"
    h = p[p.role == "signal"]
    note = appendix(frame, h, CUT, METRICS, n=7, ends=h.end20, title=title)
    if (CUT - date).days > 1:
        note = note.replace(f"| {CUT:%Y-%m-%d} | Marker |", f"| {date:%Y-%m-%d} | Stale state |")
    return note


def summary_row(s, label):
    return [label, *[f"{fmt(s[c].median())} ({s[c].count()})" for c in METRICS]]


def signal_rows(data):
    return {cc: data.loc[data.ccy.eq(cc) & data.role.eq("signal")] for cc in LABELS}


def sources(data, samples):
    def link(name, title):
        return f"[{title}]({SOURCES[name][0]})"

    rows = [summary_row(h[h.clear20], f"{LABELS[cc]} · first after 20 clear") for cc, h in samples.items()]
    rows.append(summary_row(samples["IDR"].loc[samples["IDR"].second], "Indonesia · second consecutive hit"))
    homogeneous = data.loc[data.ccy.eq("CNY") & data.role.ne("marker")]
    rows.append(summary_row(homogeneous, "China · 2006 curve history alone"))
    rows.append(summary_row(samples["INR"].loc[samples["INR"].index.year != 2021], "India · excluding 2021"))
    phei = ("https://github.com/leonv1602/scraping-ibpa-data/tree/"
            "4f5fe2c156eaaf1c3404302f2f6ce3ddc12affd0/Scrape%20PHEI")
    return "\n\n".join([
        "<details>\n<summary>Overlap, source clocks and curve checks</summary>",
        "The first three rows require **no signal in the prior 20 local observations**. "
        "Second consecutive means a miss at t−2, then two hits. "
        "The last two change the sample only as labelled. Each column shows a median (n) "
        "from signal close to the indicated subsequent local observation.",
        table(["Sensitivity", *METRICS.values()], rows),
        f"**India** · {link('india.xlsx', 'C12 benchmark archive')} and "
        f"{link('india_extension.csv', 'longer export')} match on all 3,238 common weekdays. "
        "Use the former through 11 Apr 2025 and append only later weekdays. "
        f"The {link('india_crosscheck.csv', 'shorter export')} ends on 6 Nov 2026 at 6.654%, "
        "the low in the longer history. Its later 6.870% close removes an apparent −35bp signal. "
        "The closing hour and benchmark rolls are unidentified. Dropping 72 possible flat holiday repeats "
        "from the available OHLC history leaves the same seven dates and both median yield changes.",
        f"**India on 14–17 Dec** · The {link('india_snapshots.jsonl', 'mixed-source snapshots')} were fetched "
        "at 05:41:40 UTC on 14 Dec, before the local close, and 22:06:11 UTC on 17 Dec, after it. "
        f"The {link('india_method.txt', 'provider’s collection code')} can carry forward a prior yield "
        "when one tenor jumps more than 25bp and the rest of the curve is quiet. "
        f"Separate FBIL semiannual par yields of {link('india_par15.json', '6.43% on 15 Dec')} and "
        f"{link('india_par16.json', '6.58% on 16 Dec')} also differ from the snapshots at 6.83% and 6.81%. "
        "Both checks are excluded from the benchmark history and state comparisons.",
        f"**Indonesia** · {link('sun.csv', 'DJPPR benchmark SUN')} runs 20 Mar 2007–11 Dec 2026. "
        "It supplies all historical signals, states and outcomes for the 10y. "
        "Refinitiv via Naver Finance supplies only the 16 Dec state and the 17 Dec reading. "
        "The 11–16 Dec move was already +15.8bp. "
        "The median absolute gap was 2.10bp across 608 common dates from 4 Jun 2024 to 11 Dec 2026. "
        "Of 599 three-session windows with "
        "matching endpoints, each series hit the threshold 31 times and only 16 hits coincided. "
        f"[PHEI]({phei}) supplies local 2y from 23 Oct 2023, covering "
        f"{samples['IDR'].Y_y2_5_bp.count()}/{len(samples['IDR'])} one-week pre-event changes. "
        "The fitted 10y was a median 5.49bp above SUN on 749 shared dates. Keep their histories separate.",
        f"**China** · {link('china_check.csv', 'Government curve from 1 Mar 2006')} and "
        f"{link('china.json', 'ChinaBond YTM from 2 Jan 2008')} differ by at most 0.77bp on 4,288 shared dates. "
        "Use the latter throughout its range including make-up sessions, dropping two non-trading year-end repeats. "
        "Each new low must beat every earlier observation and "
        f"the {link('china_early.csv', 'earlier vendor low')} of 2.414% over 6 Jun 2002–28 Feb 2006. "
        "That series repeats a flat value before its first change and may use a different benchmark. "
        "Using only the 2006-onward curve admits nine extra dates. "
        "The cash issue with the closest remaining maturity to ten years on 17 Dec was 260023 "
        "(13 Nov 2036). Its 17:06:35 print was 1.4825%, down 2.20bp from 1.5045% on 16 Dec. "
        "The record test uses the curve throughout.",
        f"**FX** · {link('fx.csv', 'ECB EXR')} USD per EUR divided by local units per EUR, "
        "around 14:15 Frankfurt each date, after the local rates close. Both endpoints must exist. "
        "State comparisons stop at the last available pre-event observation in the named series. "
        "The INR and IDR FX panels use the 16 Dec fix. "
        "Indonesia uses PHEI 2y only where available. The stale Indian 2y drops out of the 16 Dec FX match. "
        "CFTC [2010–26 TFF futures-only archives](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) "
        "have no matching local sovereign, INR, IDR or onshore CNY contract. Offshore CNH is excluded.",
        "[Dated inputs and hashes](code/t07_sources.py) · [Event dates, endpoints and states](code/t07_events.csv) · "
        "[Calculation](code/t07.py)",
        "</details>"
    ])


def render(data):
    ss = signal_rows(data)
    india, indo, china = ss["INR"], ss["IDR"], ss["CNY"]
    target = data.loc[data.role.eq("marker")].set_index("ccy")
    in_month = target.at["INR", "FX_fx_21d_pct"]
    assert target.at["INR", "FX_fx_21d_start"] == pd.Timestamp("2026-11-17")
    assert in_month > india.FX_fx_21d_pct.max()
    joint = (india.d5_bp.gt(0) & india.fx5_pct.lt(0)).sum()
    assert joint == 5 and india.fx5_pct.lt(0).sum() == 6
    assert target.at["CNY", "Y_rv_ratio"] <= 1
    calm = china.loc[china.Y_rv_ratio.le(1), "d20_bp"].dropna()
    high = china.loc[china.Y_rv_ratio.gt(1), "d20_bp"].dropna()
    first = indo.loc[indo.clear20, "d20_bp"].dropna()
    second = indo.loc[indo.second]
    assert len(second) == second.fx20_pct.count() == 116 and second.d20_bp.median() == -8.5
    terms = [summary_row(h, f"{LABELS[cc]} · {RULES[cc]}") for cc, h in ss.items()]
    chart(CHART, ss)
    parts = [
        "## 7. Asia rates fast moves",
        f"**India 2y rose in 6/7 from the trigger close to +5.** INR weakened in 6/7, with both moves on {joint}/7. "
        "All seven prior closes had elevated yield volatility and yields above both moving averages. "
        f"INR’s {fmt(in_month)}% from 17 Nov to 16 Dec (21 ECB observations) exceeds the strongest historical run-up "
        f"({fmt(india.FX_fx_21d_pct.max())}%). I’d wait for confirmation of the current 2y move before fading it.",
        f"**14–17 Dec** · The [brief’s]({BRIEF}) India 2y −42bp remains unverified. "
        f"[Indicative snapshots]({SOURCES['india_snapshots.jsonl'][0]}) show 6.834% to 6.830% (−0.4bp) "
        "at different hours. The benchmark ends 11 Nov, stale by 36 days. "
        f"[Indonesia 10y on Refinitiv]({SOURCES['id_benchmark.json'][0]}) rose 15.9bp from 7.976% to 8.135%, "
        "a second consecutive trigger. Only 0.1bp came on 17 Dec, with the last mark at 08:53:59 Jakarta. "
        "PHEI’s fitted 10y rose 8.99bp to 8.1236%, below the trigger. "
        f"**17 Dec** · [Cash CGB 260023]({SOURCES['cfets.json'][0]}) printed 1.4825%. "
        "The ChinaBond 10y curve made a record low at 1.4908%.",
        "Since 2010 · Medians (n) from trigger close to +5 and +20 subsequent local yield observations. "
        "India and Indonesia compare t with t−3. FX uses same-date ECB fixes, positive for local strength vs USD.",
        table(["Trigger", *METRICS.values()], terms),
        f"**Overlap matters.** After a second consecutive hit in Indonesia’s SUN history, +20 medians were "
        f"{fmt(second.d20_bp.median())}bp and IDR {fmt(second.fx20_pct.median())}% (n={len(second)}). "
        f"The yield median after 20 clear days was {fmt(first.median())}bp (n={len(first)}). "
        f"China’s 20-day yield volatility through 16 Dec was "
        f"{target.at['CNY', 'Y_rv_ratio']:.2f}× its trailing median. At or below median, the +20 yield change was "
        f"{fmt(calm.median())}bp (n={len(calm)}) versus {fmt(high.median())}bp above (n={len(high)}). "
        f"{china.loc[china.index.year == 2024, 'd20_bp'].count()}/{china.d20_bp.count()} windows came from 2024.",
        "![Yield and currency changes at five and twenty local observations with medians and quartiles](charts/t07_asia.png)",
        sources(data, ss)
    ]
    for cc in LABELS:
        subset = data.loc[data.ccy.eq(cc)]
        parts.extend(details(subset, cc, fx) for fx in (False, True))
    digest = dict(topic="Asia rates fast moves",
                  headline="After India 2y fell ≥35bp in three sessions, yields rose in 6/7 "
                           f"from that close to +5 local observations (median {fmt(india.d5_bp.median(), 1)}bp). "
                           f"INR weakened in 6/7 (median {fmt(india.fx5_pct.median())}% on same-date ECB fixes).",
                  n=len(india),
                  caveat="India’s 14–17 Dec −42bp is unverified. Mixed-hour snapshots show 6.834% to 6.830% "
                         f"(−0.4bp). The benchmark archive ends 11 Nov. INR’s "
                         f"{fmt(in_month)}% over 21 fixes through 16 Dec exceeded all seven prior moves.",
                  assets=["India 2y", "INR", "Indonesia 10y", "IDR", "China 10y", "CNY"],
                  as_of=CUT.date().isoformat())
    wanted = ("- **Asia rates (7).** Indian benchmark 2y after 11 Nov, Indonesian DJPPR SUN 10y after 11 Dec, "
              "longer Indonesian 2y and a consistent pre-2006 Chinese curve. Stooq India 2y returned 404, "
              "Yahoo ticker search returned 429. Trading Economics, FBIL, PHEI and AsianBondsOnline direct feeds "
              "are outside the allowlist. India’s −42bp remains unverified against mixed-hour snapshots "
              "(−0.4bp on 14–17 Dec). Indonesia’s 17 Dec benchmark "
              "last updated at 08:53:59 Jakarta.")
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "section.md").write_text("\n\n".join(parts) + "\n")
    (OUT / "digest.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2) + "\n")
    (OUT / "wanted.md").write_text(wanted + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Use the derived ledger, without network calls")
    if not parser.parse_args().replay:
        rebuild()
    render(read_panel())
