"""Rebuild the tables and SVG for the pinned December 2026 note from saved aggregates.

No raw data reads, calibration or forecast calls. The text around the marked
tables is editorial commentary on this vintage, retained in results.md.
"""
from __future__ import annotations

import argparse
import json
from math import hypot, isfinite
from pathlib import Path
import re
from xml.sax.saxutils import escape

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
TARGET = {
    "awe_whole_3m": "Regular pay · whole, 3m",
    "awe_whole_1m": "Regular pay · whole, Oct",
    "awe_private_3m": "Regular pay · private, 3m",
    "awe_private_1m": "Regular pay · private, Oct",
    "unemployment": "Unemployment · 3m",
    "paye_flash": "PAYE · Nov flash (k)¹",
    "paye_revision": "PAYE · Oct revision (k)¹",
    "claimant_change": "Claimant change · Nov (k)",
    "cpi_yoy": "Headline y/y",
    "cpi_mom": "Headline m/m",
    "core_yoy": "Core y/y",
    "core_mom": "Core m/m",
    "services_yoy": "Services y/y",
    "services_mom": "Services m/m",
    "goods_yoy": "Goods y/y",
    "goods_mom": "Goods m/m",
    "paye_revised_proxy": "Revised PAYE proxy (k)",
    "awe_whole_latest": "Latest whole pay, 3m",
    "awe_private_latest": "Latest private pay, 3m",
}
# Public calendar snapshots, with exact URLs and dates cited in results.md.
CALENDAR = {
    "awe_whole_3m": "3.4", "unemployment": "4.6", "paye_flash": "−20 / −10",
    "claimant_change": "+25.3", "cpi_yoy": "3.7", "cpi_mom": "−0.1", "core_yoy": "2.9",
    "core_mom": "−0.1", "services_yoy": "3.8",
}
BENCH = {"rw": "Last", "ar1": "AR(1)", "seasonal_mean": "Basket", "pay_carry": "Carry",
         "zero": "Zero", "seasonal_rw": "Lag 12"}
DIVISIONS = ["Food and soft drinks", "Alcohol and tobacco", "Clothing and footwear",
             "Housing and utilities", "Household goods and services", "Health", "Transport",
             "Communication", "Recreation and culture", "Education", "Restaurants and hotels",
             "Other goods and services"]


def table(header, rows, left=(0,)):
    def line(values):
        assert len(values) == len(header)
        return "| " + " | ".join(str(v) for v in values) + " |"
    return "\n".join([line(header), line(["---" if i in left else "---:" for i in range(len(header))]),
                      *(line(r) for r in rows)])


def fmt(x, n=3, sign=False):
    if not isfinite(x):
        return "—"
    if round(float(x), n) == 0:
        return f"{0:.{n}f}"
    s = f"{x:+.{n}f}" if sign else f"{x:.{n}f}"
    return s.replace("-", "−")


def pval(x):
    return "&lt;0.0001" if x < .0001 else fmt(x, 4)


def pct(x):
    return f"{100*x:.1f}%" if isfinite(x) else "—"


def point(k, x):
    if k.endswith("_mom"):
        return fmt(x, 3, True)
    counts = "(k)" in TARGET[k]
    return fmt(x, 1 if counts else 2, counts)


def loss(k, x):
    return fmt(x, 2 if "(k)" in TARGET[k] else 3)


def event(calls):
    rows = []
    for k, r in calls.iterrows():
        rows.append([TARGET[k], f"**{point(k, r.value)}**", f"{point(k, r.lo68)} to {point(k, r.hi68)}",
                     CALENDAR.get(k, "—"), BENCH[r.best_benchmark] + " " + point(k, r.benchmark_forecast),
                     r.holdout_n, loss(k, r.holdout_rmse) + " / " + loss(k, r.benchmark_rmse),
                     pval(r.dm_p), "**EDGE**" if r.label == "EDGE" else (r.label + " · thin" if r.holdout_n < 24 else r.label)])
    return table(["Target", "Call", "68% range", "Calendar", "Best now", "n", "RMSE M / B", "DM p", "Label"],
                 rows, (0, 8))


def history(scores):
    rows = []
    for k, group in scores[scores.role.eq("primary")].groupby("target", sort=False):
        line = [TARGET[k].rstrip("¹")]
        for split in ("full", "full_ex"):
            row = group[group.split.eq(split)].iloc[0]
            line += [row.n, BENCH[row.best], loss(k, row.rmse) + " / " + loss(k, row.best_rmse),
                     pval(row.dm_p)]
        rows.append(line)
    return table(["Target", "n", "Best", "Full M / B", "p", "n ex", "Best ex", "Ex M / B", "p ex"], rows)


def holdout(h):
    rows = []
    for r in h[h.role.eq("primary")].itertuples():
        k = r.target
        ref = h[h.target.eq(k) & h.model.eq(r.best)].iloc[0]
        rows.append([TARGET[k].rstrip("¹"), loss(k, r.mae) + " / " + loss(k, ref.mae),
                     pct(r.hit) + " / " + pct(ref.hit), loss(k, r.bias), pct(r.coverage68),
                     fmt(r.dm, 2), fmt(r.bh_q), f"{int(r.loo_wins)}/{r.n}"])
    return table(["Target", "MAE M / B", "Hit M / B", "Bias", "Coverage", "DM", "BH q", "Wins after deletion"],
                 rows)


def secondary(h, variants):
    forecasts = variants.set_index(["target", "model"]).forecast
    rows = []
    for r in h[h.role.isin(["secondary", "diagnostic"])].itertuples():
        k = r.target
        rows.append([TARGET[k], "`" + r.model + "`", point(k, forecasts.loc[k, r.model]),
                     BENCH[r.best], loss(k, r.rmse) + " / " + loss(k, r.best_rmse), loss(k, r.mae),
                     pct(r.hit), pval(r.dm_p), r.label])
    return table(["Target", "Variant", "Now", "Best", "RMSE M / B", "MAE", "Hit", "DM p", "Label"], rows,
                 (0, 1, 8))


def time_slices(frame):
    rows = []
    for k in ("cpi_yoy", "core_yoy", "services_yoy", "goods_yoy"):
        cuts = frame[frame.target.eq(k) & frame.model.eq("drivers")].set_index("subset")
        row = [TARGET[k]]
        for key in ("quarterly_reset", "between_resets", "novembers_2012_on", "novembers_ex_pause"):
            x = cuts.loc[key]
            row.append(fmt(x.rmse) + " / " + fmt(x.seasonal_rmse))
        rows.append(row)
    return table(["Target", "Reset months (12)", "Other months (22)", "Nov only (14)", "Nov ex (12)"], rows)


def revision_risks(wages, detail):
    rows = []
    for key in ("awe_whole", "awe_private"):
        d = detail["vintage"][key]
        pair = wages[wages.model.eq("pay_bridge")].set_index("series")
        latest, early = (pair.loc[key + suffix, "rmse"] for suffix in ("_latest", "_3m"))
        r = d["latest_minus_first_rms"]
        rows.append([TARGET[key + "_3m"], d["test_n"], fmt(early), fmt(latest), pct(1-latest/early),
                     fmt(d["latest_minus_first_bias"], 3, True), fmt(r), fmt(hypot(latest, r))])
    return table(["Matched sample", "n", "First RMSE", "Latest RMSE", "Apparent cut", "Mean rev.",
                  "RMS rev.", "Illustrative scale"], rows)


def breakdown(classes, parts):
    rows = []
    by_div = classes.groupby(classes.coicop.str[:2], sort=True)
    for code, items in by_div:
        rows.append([code + " " + DIVISIONS[int(code)-1], fmt(items.weight.sum(), 2),
                     *(fmt(items[c].sum(), 4, True) for c in ["monthly_pp", "now_pp", "base_pp", "delta_pp"])])
    rows.append(["Link and precision", "—", "—", "—", "—", fmt(parts.iloc[-1].delta_pp, 4, True)])
    rows.append(["**Total**", "1,000", *(f"**{fmt(parts[c].sum(), 4, True)}**"
                                         for c in ["monthly_pp", "now_pp", "base_pp", "delta_pp"])])
    return table(["COICOP division", "Wt ‰", "m/m pp", "New pp", "Base out pp", "Δ y/y pp"], rows)


def class_table(classes, parts):
    rows = []
    for r in classes.itertuples():
        rows.append([r.coicop, r.name, fmt(r.weight, 3), fmt(r.seasonal_mom, 2, True), fmt(r.mom, 2, True),
                     fmt(r.base_mom, 2, True), *(fmt(x, 4, True) for x in (r.now_pp, r.base_pp, r.delta_pp))])
    rows.append(["—", "Link and precision", *["—"]*6, fmt(parts.iloc[-1].delta_pp, 4, True)])
    rows.append(["—", "**All items**", "1,000", "—", "—", "—", *(fmt(parts[c].sum(), 4, True)
                 for c in ["now_pp", "base_pp", "delta_pp"])])
    return table(["COICOP", "Class", "Wt ‰", "Season %", "Nov 26 %", "Nov 25 %", "New pp", "Base out pp",
                  "Δ y/y pp"], rows, (0, 1))


def scenario_table(classes, calls, detail):
    cpi = detail["cpi"]
    factors = cpi["aggregation"]["factors"]
    gauges = {"cpi": classes, "core": classes[classes.core == 1],
              "services": classes[classes.sector.eq("services")], "goods": classes[classes.sector.eq("goods")]}
    air_beds = classes.index_cdid.isin(["D7EH", "D7CX"])
    fuel = cpi["fuel"]
    pump = classes.index_cdid.eq("D7EC")
    smoke = classes.index_cdid.eq("D7CB")
    scenarios = {
        "Frozen forecast": 0.*classes.mom,
        "Air and accommodation repeat Nov 2025": (classes.base_mom-classes.mom)*air_beds,
        "Clothing and household goods each 1pp softer": -1.*classes.coicop.str[:2].isin(["03","05"]),
        "No further tobacco duty pass-through": -cpi["tobacco"]["current_impulse_pp"]*smoke,
        "Fuel collection 10 Nov instead of 17 Nov": fuel["current_date_stress"]["class_delta_pp"]*pump,
        "Fuel collection 20 Oct instead of 13 Oct": fuel["prior_date_stress"]["class_delta_pp"]*pump,
    }
    rows = []
    for name, shock in scenarios.items():
        shift = {k: factors[k]*(members.share*shock.loc[members.index]).sum()/members.share.sum()
                 for k, members in gauges.items()}
        rows.append([name, fmt(shift["cpi"], 3, True),
                     *(fmt(calls.at[k+"_yoy", "value"]+shift[k], 3) for k in gauges)])
    return table(["Isolated input change", "Δ headline pp", "Headline %", "Core %", "Services %", "Goods %"],
                 rows)


def sensitivity(calls, detail):
    rows = []
    for k, a in detail["cpi"]["anchors"].items():
        level = calls.at[k+"_mom", "value"]
        bounds = [(100+level)*(a["prior_index"]-j)/(a["base_index"]+j)-100 for j in [.05, -.05]]
        rows.append([TARGET[k+"_yoy"], a["prior_yoy"], a["prior_index"], a["base_index"],
                     fmt(calls.at[k+"_yoy", "value"], 3), *(fmt(x) for x in bounds)])
    return table(["Basket", "Oct y/y %", "Oct 26 index", "Nov 25 index", "Call %", "Low %", "High %"], rows)


def chart(classes, parts):
    """Two aligned, common-scale bar plots plus a signed net column (all in pp)."""
    co = classes.coicop.str[:2]
    groups = {"Motor fuel & lubricants": classes.index_cdid.eq("D7EC"),
              "Airfares": classes.index_cdid.eq("D7EH"),
              "Accommodation": classes.index_cdid.eq("D7CX"),
              "Food & soft drinks": co.eq("01"),
              "Clothing & footwear": co.eq("03"),
              "Household goods & services": co.eq("05"),
              "Tobacco": classes.index_cdid.eq("D7CB"),
              "Rents": classes.index_cdid.eq("D7CE")}
    count = sum(groups.values())
    assert count.max() == 1
    groups["Other classes"] = count.eq(0)
    data = [(name, *(classes.loc[mask, col].sum() for col in ("now_pp", "base_pp", "delta_pp")))
            for name, mask in groups.items()]
    data += [("Index link & rounding", None, None, parts.iloc[-1].delta_pp)]
    assert abs(sum(item[3] for item in data)-parts.delta_pp.sum()) < 1e-8
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1110" height="632" viewBox="0 0 1110 632" '
           'role="img" aria-labelledby="title desc">',
           '<title id="title">November 2026 UK CPI contribution bridge</title>',
           '<desc id="desc">Airfares fall less than a year ago, adding 0.055 percentage points to the annual '
           'rate. Motor fuel subtracts 0.131 points. The net increase is 0.272 points.</desc>',
           '<rect width="1110" height="632" fill="#ffffff"/>']
    ink, muted, rule = "#142f45", "#456074", "#d9e3e9"
    pos, neg = "#007767", "#b24928"
    out.append('<g font-family="Arial, Liberation Sans, sans-serif" font-size="17" fill="#142f45">')

    def label(x, y, text, size=17, colour=ink, anchor="start", bold=False):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{700 if bold else 400}" fill="{colour}">{escape(text)}</text>')

    def line(x1, y1, x2, y2, colour=rule):
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{colour}"/>')

    def box(x, y, w, h, fill):
        out.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{fill}"/>')

    label(24, 28, "UK CPI     /     NOVEMBER 2026", 15, muted, bold=True)
    label(24, 66, "Flat monthly prices still lift annual inflation", 30, bold=True)
    label(24, 94, "Contributions to the change from October’s 3.6% annual rate, in percentage points", 18, muted)
    centres = (390, 720)
    for x, title in zip(centres, ("November 2026 prices", "November 2025 drops out")):
        label(x+30, 136, title, 18, anchor="middle", bold=True)
    label(1078, 136, "Net change", 18, anchor="end", bold=True)
    label(24, 136, "Component", 18, bold=True)
    line(24, 148, 1086, 148, ink)
    for i in range(0, 10, 2):
        box(17, 151+38*i, 1076, 38, "#f3f7fa")
    for x in centres:
        line(x, 152, x, 491, "#98acba")
    line(603, 152, 603, 531)
    line(936, 152, 936, 531)
    for i, (name, now, old, total) in enumerate(data):
        y = 176+38*i
        label(24, y, name)
        for x, z in zip(centres, (now, old)):
            if z is None:
                label(x+186, y, "—", colour=muted, anchor="end")
                continue
            w = z*780
            assert abs(w) < 110
            box(x+min(0, w), y-16, abs(w), 18, pos if z > 0 else neg)
            label(x+186, y, fmt(z, 3, True), anchor="end")
        label(1078, y, fmt(total, 3, True), 18, pos if total > 0 else neg, "end", True)
    box(17, 534, 1076, 46, ink)
    label(24, 564, "Change in annual CPI", 18, "#ffffff", bold=True)
    for x, col in zip((576, 906, 1078), ("now_pp", "base_pp", "delta_pp")):
        label(x, 564, fmt(parts[col].sum(), 3, True), 19, "#ffffff", "end", True)
    label(24, 612, "Sources  ·  ONS MM23, DESNZ and model estimates. Bars share a zero-centred scale. Totals use unrounded values.",
          15, muted)
    out.extend(["</g>", "</svg>"])
    return "\n".join(out) + "\n"


def render(data):
    def read(name):
        return pd.read_csv(data / (name + ".csv"), float_precision="round_trip")

    now = pd.DataFrame(json.loads((data / "nowcast.json").read_text())).set_index("target")
    if set(now.as_of) != {"2026-12-14T16:06:00Z"} or len(now) != 16:
        raise ValueError("The editorial text only applies to the original December forecast")
    scores = read("scores")
    h = scores[scores.split.eq("holdout")]
    parts = pd.read_csv(data / "components.csv", dtype={"coicop": str})
    classes = parts[parts.coicop.ne("Residual")]
    detail = json.loads((data / "details.json").read_text())
    if len(h) != 86 or len(classes) != 85 or not parts.coicop.is_unique:
        raise ValueError("Incomplete model or CPI component set")
    for k, a in detail["cpi"]["anchors"].items():
        column = ("" if k == "cpi" else k+"_") + "delta_pp"
        assert abs(parts[column].sum()+a["prior_yoy"]-now.at[k+"_yoy", "value"]) < 1e-8
    sections = {
        "labour": event(now[now.release_utc.str.startswith("2026-12-15")]),
        "cpi": event(now[now.release_utc.str.startswith("2026-12-16")]),
        "history": history(scores), "test": holdout(h),
        "other": secondary(h, read("variants")), "slices": time_slices(read("cpi_slices")),
        "revisions": revision_risks(read("wage_slices"), detail),
        "divisions": breakdown(classes, parts), "classes": class_table(classes, parts),
        "scenarios": scenario_table(classes, now, detail), "anchors": sensitivity(now, detail),
    }
    note = (ROOT / "results.md").read_text()
    for key, body in sections.items():
        start, end = f"<!-- begin {key} -->", f"<!-- end {key} -->"
        note, n = re.subn(re.escape(start)+".*?"+re.escape(end),
                          lambda _: f"{start}\n\n{body}\n\n{end}", note, flags=re.S)
        if n != 1:
            raise ValueError(f"Missing or duplicated {key} table")
    return {"results.md": note, "cpi_bridge.svg": chart(classes, parts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT, help="Directory with evaluation summaries")
    parser.add_argument("--out", type=Path, help="Destination for the note and figure, defaults to --work")
    parser.add_argument("--check", action="store_true", help="Compare with committed tables without writing")
    args = parser.parse_args()
    for filename, content in render(args.work).items():
        if args.check:
            if (ROOT / filename).read_text() != content:
                raise ValueError(f"Stale content in {filename}")
            print(f"Checked {filename}")
        else:
            (args.out or args.work).mkdir(parents=True, exist_ok=True)
            ((args.out or args.work) / filename).write_text(content)
