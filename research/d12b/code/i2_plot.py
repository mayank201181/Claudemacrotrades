"""Single chart for the primary ISM rule. Native units, distinct matched controls."""
from html import escape
from math import ceil, isfinite

from shared import CHARTS


def chart(m, pairs):
    w, h = 1080, 269 + 67 * len(pairs)
    dark, slate, green, blue = "#112E44", "#456176", "#006C60", "#8D5315"
    doc = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
           '<title id="title">US 10-year cash yield into the first hour after ISM manufacturing</title>',
           '<desc id="desc">Each qualifying miss is paired with an ordinary release matched on the '
           'prior week. Horizontal strokes give the range from entry and dots show 11 am changes.</desc>',
           f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>',
           '<g font-family="Arial, Helvetica, sans-serif">']

    def text(x, y, label, size=15, color=dark, weight=400, align="start"):
        doc.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{align}" fill="{color}">{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, colour, width=1):
        doc.append(f'<line x1="{x1:.2f}" y1="{y1}" x2="{x2:.2f}" y2="{y2}" '
                   f'stroke="{colour}" stroke-linecap="round" stroke-width="{width}"/>')

    text(32, 37, "US 10-year yield in the first hour after ISM manufacturing", 26, dark, 700)
    text(32, 66, "Change from the last completed bar before 10:00 New York   ·   basis points", 17, slate)
    text(32, 102, "●   Miss of at least 1 SD", 16, green, 700)
    text(270, 102, "●   Matched ordinary release", 16, blue, 700)
    text(590, 102, "Line shows excursion range including entry. Dot marks 11:00.", 15, slate)
    left, right = 212, 862
    bound = max(2, ceil(pairs[["miss_adverse_bp", "miss_favourable_bp",
                               "ordinary_adverse_bp", "ordinary_favourable_bp"]].max().max()))
    step = max(1, ceil(bound / 5))
    bound = ceil(bound / step) * step

    def x(value):
        return left + (right - left) * (bound + value) / (2 * bound)

    for j in range(len(pairs)):
        y = 155 + j * 67
        if j % 2 == 0:
            doc.append(f'<rect x="18" y="{y}" width="1044" height="67" fill="#F3F7F9"/>')
    for value in range(-bound, bound + 1, step):
        text(x(value), 140, f"{value:+}" if value else "0", 14, slate, 600, "middle")
        line(x(value), 150, x(value), 155 + 67 * len(pairs),
             "#8798A7" if value == 0 else "#DDE6EB", 1.5 if value == 0 else 1)
    text(32, 140, "Release date", 14, slate, 600)
    text(952, 140, "11:00", 14, slate, 600, "end")
    text(1045, 140, "Prior 5d", 14, slate, 600, "end")
    for j, row in pairs.iterrows():
        for key, color, yoff in (("miss", green, 22), ("ordinary", blue, 47)):
            y = 155 + j * 67 + yoff
            if not row.matched and key == "ordinary":
                text(32, y + 5, "No eligible match", 15, slate)
                continue
            text(32, y + 5, row[key + "_release"], 16, color, 600)
            line(x(-row[key + "_favourable_bp"]), y, x(row[key + "_adverse_bp"]), y, color, 3)
            change = row[key + "_bp60"]
            doc.append(f'<circle cx="{x(change):.2f}" cy="{y}" r="6" fill="{color}" '
                       'stroke="white" stroke-width="1.4"/>')
            text(952, y + 5, f"{change:+.2f}", 16, color, 600, "end")
            prior = f"{row[key + '_week_bp']:+.0f}"
            if isfinite(row[key + "_week_to_year_end"]):
                before, after = row[key + "_week_to_year_end"], row[key + "_week_from_year_end"]
                prior = f"{before:+.0f} / {after:+.0f}"
            text(1045, y + 5, prior, 16, color, 600, "end")
    y = 155 + 67 * len(pairs)
    line(20, y, 1060, y, "#C3D2DC")
    text(32, y + 31, "Matches minimize the difference in prior five-close yield changes, with no reuse and a 5 bp limit.", 15, slate)
    text(32, y + 57, "Prior 5d shows the yield move into the release. A slash separates the December and January legs.", 15, slate)
    text(32, y + 83, "Sources   ForexFactory consensus, TradingView US10Y, Yahoo Finance ^TNX and US Treasury constant maturities.", 14, slate)
    doc.append("</g></svg>")
    (CHARTS / "i2.svg").write_text("\n".join(doc) + "\n")
