"""Holdout print, consensus, model and direction table as a self-contained SVG."""
from collections import Counter
from datetime import datetime
from decimal import Decimal as D, ROUND_HALF_UP
from html import escape

from common import expect


def number(value, places=1, signed=False):
    if value == "":
        return "–"
    y = D(value).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP)
    if not y:
        return format(abs(y), "f")
    return (("+" if signed and y > 0 else "") + format(y, "f")).replace("-", "−")


def outcome(row):
    if not row["consensus"]:
        return "n/a"
    if row["hit"] == "":
        return "–"
    if row["hit"] == "1":
        return "Hit"
    return "Flat" if not D(row["surprise"]) else "Miss"


def render(rows, scores):
    fields = {"cpi_yoy": "Headline", "core_yoy": "Core", "services_yoy": "Services"}
    monthly = {(r["month"], r["target"]): r for r in rows
               if r["split"] == "holdout" and r["target"] in fields}
    months = sorted({m for m, k in monthly})
    expect(len(months) == 34 and len(monthly) == 102, "Missing holdout print")
    stats = {r["target"]: r for r in scores if r["split"] == "holdout" and r["window"] == "all"}
    W, H = 1278, 1272
    navy, muted, grid = "#14334b", "#476476", "#c8d6dd"
    teal, amber, blue = "#006758", "#96451d", "#126294"
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="title description">',
             '<title id="title">UK CPI holdout by reference month</title>',
             '<desc id="description">Published inflation, calendar expectation, original forecast, gap, '
             'actual surprise and sign result. A dot marks a pre-release calendar capture. '
             'All underlying values and timestamps are available in monthly.csv.</desc>',
             '<g font-family="DejaVu Sans, sans-serif">']

    def rect(x, y, w, h, color, radius=0):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>')

    def label(x, y, s, size=15, color=navy, weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                     f'font-weight="{weight}" fill="{color}">{escape(s)}</text>')

    def dot(x, y):
        parts.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{blue}"/>')

    rect(0, 0, W, H, "#ffffff")
    label(22, 31, "C02b    /    UNITED KINGDOM    /    CPI YEAR OVER YEAR", 14, teal, 700)
    label(W-20, 31, "HOLDOUT     JAN 2024 – OCT 2026", 14, muted, 700, "end")
    label(22, 73, "How often did the model call the surprise?", 31, navy, 700)
    label(22, 103, "Print, consensus and model in %.   Gap = model − consensus.   Surprise = print − consensus.   Both differences in pp.", 17, muted)
    label(20, 180, "Month", 15, muted, 700)
    # The last two columns express whether the actual surprise was in the predicted direction.
    offsets = (52, 108, 176, 240, 308, 373)
    start, step = 104, 386
    for j, (key, title) in enumerate(fields.items()):
        x = start+j*step
        book = stats[key]
        check = Counter(outcome(monthly[m, key]) for m in months)
        expect(check["Hit"] == int(book["gap005_hits"]) and
               check["Hit"]+check["Miss"]+check["Flat"] == int(book["gap005_n"]), "Chart counts")
        rect(x, 120, step-4, 36, navy, 3)
        label(x+12, 145, title, 19, "#ffffff", 700)
        label(x+step-16, 144, f'{book["gap005_hits"]} hits in {book["gap005_n"]} calls',
              15, "#dceaf2", 400, "end")
        for dx, head in zip(offsets, ("Print", "Cons.", "Model", "Gap", "Surp.", "Call")):
            label(x+dx, 180, head, 14, muted, 700, "end")
    rect(18, 190, W-36, 1, grid)

    y = 193
    for i, month in enumerate(months):
        jan = month.endswith("-01")
        if jan and i:
            y += 6
            rect(18, y-4, W-36, 2, "#7895a4")
        if not i % 2:
            rect(18, y, W-36, 27, "#f2f6f8")
        label(22, y+19, datetime.strptime(month, "%Y-%m").strftime("%b %y"), 15,
              navy if jan else muted, 700 if jan else 400)
        for j, key in enumerate(fields):
            x = start+j*step
            r = monthly[month, key]
            tag = outcome(r)
            rect(x-4, y, 1, 27, grid)
            if r["timing"] == "pre_release":
                dot(x+65, y+14)
            if r["gap"] and D("0.10") <= D(r["gap"]) < D("0.20"):
                rect(x+183, y+2, 62, 23, "#deefff", 3)
            values = [number(r["actual"]), number(r["consensus"]), number(r["model"], 2),
                      number(r["gap"], 2, True), number(r["surprise"], 1, True)]
            for idx, (dx, value) in enumerate(zip(offsets, values)):
                label(x+dx, y+19, value, 15, (navy, muted, navy, blue, navy)[idx],
                      700 if idx == 0 else 400, "end")
            if tag in ("Hit", "Miss", "Flat"):
                rect(x+319, y+3, 59, 22, {"Hit": "#dcf4ed", "Miss": "#fce9df", "Flat": "#e4e9ee"}[tag], 3)
            label(x+348, y+19, tag, 14, {"Hit": teal, "Miss": amber}.get(tag, muted), 700, "middle")
        y += 28
    rect(18, y+4, W-36, 1, grid)
    dot(27, y+30)
    label(40, y+35, "Pre-release capture. Other quotes come from later archives.", 15, muted)
    rect(685, y+17, 29, 20, "#deefff", 2)
    label(725, y+35, "Model 0.10 to <0.20 pp above consensus.", 15, muted)
    label(22, y+63, "Hit = right direction.   Miss = wrong direction.   Flat = no actual surprise, counted as a miss.   Dash = gap below 0.05 pp.   n/a = no poll.", 15, muted)
    label(22, y+91, "Classification uses unrounded forecasts. Dates are reference months. See monthly.csv for full precision, timestamps and sources.", 15, muted)
    expect(y+96 < H, "Footer clipped")
    parts.extend(["</g>", "</svg>"])
    return "\n".join(parts)+"\n"
