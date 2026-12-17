"""Draw the fixed map in its published order from the map and its regime splits."""
from __future__ import annotations

import csv
from html import escape
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
INK = "#132f42"
MUTED = "#4c6675"
US = "#324b76"
POS = "#006c68"
NEG = "#a3451a"
RULE = "#d9e3e6"
LABEL = {
    "Q01": "Philly Fed activity change",
    "Q02": "Initial claims growth",
    "Q03": "Factory hours change",
    "Q04": "Baa spread",
    "Q05": "Continuing claims growth",
    "Q06": "ISM prices and 2s10s",
    "Q07": "ISM employment and orders",
    "Q08": "Business confidence",
    "Q09": "Permits growth",
    "Q10": "Change in IP growth",
    "Q11": "Philly Fed and ISM orders",
    "Q12": "IP growth",
    "Q13": "Philly Fed orders change",
    "Q14": "Continuing claims growth",
    "Q15": "Sahm measure",
    "Q16": "ISM prices and oil products",
    "Q17": "SPX and DXY joint hits",
    "Q18": "3m10y curve",
    "Q19": "SPX and NDX hit product",
    "Q20": "ISM employment",
}


def signed(x, digits=1):
    return f"{x:+.{digits}f}".replace("-", "−") if x else "0"


def x(value):
    assert -20 <= value <= 60
    return 552 + 4.45 * (value+20)


def render(rows):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="978" '
           'viewBox="0 0 1200 978" role="img" aria-labelledby="title desc">',
           '<title id="title">US and held-market lift for the twenty fixed questions</title>',
           '<desc id="desc">Lift in percentage points above month and phase matches. '
           'Held-market bars cover the middle 90 percent of common calendar block draws. '
           'The right columns give held estimates, equal block weights and time block counts.</desc>',
           '<rect width="1200" height="978" fill="#ffffff"/>',
           '<g font-family="Arial, Liberation Sans, sans-serif" fill="#132f42">']

    def text(a, b, s, size=17, color=INK, weight=400, anchor="start"):
        out.append(f'<text x="{a}" y="{b}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def rule(a, b, c, d, color=RULE, width=1):
        out.append(f'<line x1="{a}" x2="{c}" y1="{b}" y2="{d}" stroke="{color}" stroke-width="{width}"/>')

    def us(a, b):
        out.append(f'<circle cx="{a}" cy="{b}" r="5.4" stroke="{US}" stroke-width="2.6" fill="#fff"/>')

    def foreign(a, b, color):
        out.append(f'<circle cx="{a}" cy="{b}" r="5.6" fill="{color}" stroke="#fff" stroke-width="1.2"/>')

    assert [int(r["rank"]) for r in rows] == list(range(1, 21))
    assert set(LABEL) == {r["id"] for r in rows}
    assert all(float(r["lift_pp"]) > float(r["odd_lift_pp"]) for r in rows)
    assert sum(float(r["odd_lift_pp"]) > 0 for r in rows) == 16
    original = median(float(r["lift_pp"]) for r in rows)
    held = median(float(r["odd_lift_pp"]) for r in rows)
    text(28, 33, "C09    /    GEOGRAPHIC TRANSFER", 15, POS, 700)
    text(1170, 33, "16 DEC 2026     •     20 LOCKED QUESTIONS", 15, MUTED, 700, "end")
    text(28, 75, "Lift fell abroad in all 20 cases. It stayed positive in 16.", 34, INK, 700)
    text(28, 108, f"Median lift over month and phase matches fell from {signed(original)} pp in the US "
         f"to {signed(held)} pp in the held markets.", 20, MUTED)
    us(35, 141)
    text(51, 147, "US discovery", 17, US, 700)
    rule(191, 141, 237, 141, POS, 3)
    foreign(214, 141, POS)
    text(248, 147, "Held markets and 90% range", 17, POS, 700)
    foreign(522, 141, NEG)
    text(538, 147, "Negative transfer", 17, NEG, 700)
    text(1170, 147, "Lift in percentage points", 17, MUTED, 400, "end")
    top = 202
    height = 33
    end = top+height*20
    for i in range(20):
        if rows[i]["id"] == "Q09":
            out.append(f'<rect x="19" y="{top+i*height}" width="1162" height="{height}" fill="#fff2cd"/>')
        elif i % 2:
            out.append(f'<rect x="19" y="{top+i*height}" width="1162" height="{height}" fill="#f4f7f8"/>')
    rule(20, 162, 1180, 162)
    for pos, label in [(28, "ID"), (81, "Grade"), (151, "Signal"), (398, "Target"), (482, "Days¹")]:
        text(pos, 189, label, 16, MUTED, 700)
    for pos, label in [(991, "Held"), (1097, "Equal²"), (1168, "Blocks")]:
        text(pos, 189, label, 16, MUTED, 700, "end")
    for tick in (-20, 0, 20, 40, 60):
        u = x(tick)
        text(u, 189, signed(tick, 0), 16, INK if not tick else MUTED, 700, "middle")
        rule(u, top, u, end, "#8296a0" if not tick else RULE, 1.7 if not tick else 1)
    for i, r in enumerate(rows):
        y = top + i*height + 16
        code = r["id"]
        move = float(r["odd_lift_pp"])
        color = POS if move > 0 else NEG
        start, stop = x(float(r["odd_lo90_pp"])), x(float(r["odd_hi90_pp"]))
        out.append(f'<g><title>{code} · {escape(r["condition"])}. '
                   f'US {signed(float(r["lift_pp"]))} pp, held {signed(move)} pp.</title>')
        text(28, y+6, code, 17, INK, 700)
        text(102, y+6, r["grade"], 17, color, 700, "middle")
        text(151, y+6, LABEL[code], 17, INK, 700 if code == "Q09" else 400)
        arrow = "↑" if r["direction"] == "up" else "↓"
        text(398, y+6, f'{r["market"]} {arrow}', 17, INK, 700)
        text(519, y+6, r["horizon_sessions"], 17, MUTED, 400, "end")
        rule(start, y, stop, y, color, 2.8)
        for u in (start, stop):
            rule(u, y-4, u, y+4, color, 1.6)
        foreign(x(move), y, color)
        us(x(float(r["lift_pp"])), y)
        text(991, y+6, signed(move), 17, color, 700, "end")
        text(1097, y+6, signed(float(r["odd_equal_time_lift_pp"])), 17, INK, 400, "end")
        text(1168, y+6, r["odd_n_time_blocks"], 17, MUTED, 400, "end")
        out.append("</g>")
    for line in (top, top+16*height, end):
        rule(20, line, 1180, line, "#9fb0b8", 1.35)
    text(28, 893, "Q09 was the sole provisional new onset. The original grade order is fixed. "
         "US equity styles transfer to local indices.", 17, INK)
    text(28, 921, "Dollar questions transfer to domestic effective FX. The ranges share common time shocks "
         "and omit selection uncertainty.", 17, MUTED)
    text(28, 949, "¹ Target sessions after the next close.    ² Equal weight per 270-day block, "
         "versus one vote per country episode in Held.", 17, MUTED)
    out.append("</g></svg>")
    return "\n".join(out)+"\n"


def regimes(rows, splits):
    # Tint represents comparison support. Neither a statistical nor an eligibility filter.
    names = [("pre2000", "Pre-2000"), ("2000_17", "2000–17"), ("2018plus", "2018+"),
             ("bull", "Bull"), ("bear", "Bear"), ("hiking", "Hiking"), ("cutting", "Cutting"),
             ("pause", "Pause"), ("high_vix", "High"), ("low_vix", "Low")]
    starts = [193+i*95+12*sum(i >= k for k in (3, 5, 8)) for i in range(10)]
    assert sum(int(splits[r["id"], "high_vix"]["multiyear"]) >= 5 for r in rows) == 4
    assert sum(int(r["2018plus_n_episodes"]) < 5 for r in rows) == 10
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1180" '
           'viewBox="0 0 1200 1180" role="img" aria-labelledby="title desc">',
           '<title id="title">US lift by era and by observed regime</title>',
           '<desc id="desc">Percentage point lift within each split. The small figures show how many '
           'episodes had an alternative year out of all episodes. Pale cells have fewer than five.</desc>',
           '<rect width="1200" height="1180" fill="#ffffff"/>',
           '<g font-family="Arial, Liberation Sans, sans-serif">']

    def text(a, b, label, size=17, color=INK, weight=400, align="middle"):
        out.append(f'<text x="{a}" y="{b}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{align}">{escape(str(label))}</text>')

    def box(a, b, w, h, color):
        out.append(f'<rect x="{a}" y="{b}" width="{w}" height="{h}" fill="{color}"/>')

    text(24, 31, "C09   /   US HISTORY", 15, POS, 700, "start")
    text(1174, 31, "FRESH EPISODES ONLY     •     LIFT IN PERCENTAGE POINTS", 15, MUTED, 700, "end")
    text(24, 74, "Half the questions have fewer than five cases since 2018.", 34, INK, 700, "start")
    text(24, 108, "Read each column separately. Under high VIX, only four questions had five or more "
         "episodes with another year to match.", 19, MUTED, 400, "start")
    for a, b, group in [(0, 2, "ERA"), (3, 4, "S&P 500"), (5, 7, "FED CYCLE"), (8, 9, "VIX")]:
        left, right = starts[a], starts[b]+92
        box(left, 132, right-left, 32, INK)
        text((left+right)/2, 154, group, 15, "#ffffff", 700)
    for k, (_, label) in enumerate(names):
        text(starts[k]+46, 188, label, 16, MUTED, 700)
    text(25, 188, "ID", 16, MUTED, 700, "start")
    text(79, 188, "Target", 16, MUTED, 700, "start")
    for i, r in enumerate(rows):
        y = 200 + i*44
        q = r["id"]
        box(18, y, 164, 41, "#fff2cd" if q == "Q09" else "#f0f4f5")
        text(25, y+26, q, 17, INK, 700, "start")
        arrow = "↑" if r["direction"] == "up" else "↓"
        text(79, y+26, f'{r["market"]} {arrow} {r["horizon_sessions"]}', 16, INK, 400, "start")
        for x0, (field, _) in zip(starts, names):
            part = splits[q, field]
            n, free = int(part["n_episodes"]), int(part["multiyear"])
            assert n == int(r[field + "_n_episodes"]) and 0 <= free <= n
            if not n:
                box(x0, y, 92, 41, "#f5f6f7")
                text(x0+46, y+26, "—", 17, MUTED)
                continue
            value = float(part["lift_pp"])
            assert abs(value - float(r[field + "_lift_pp"])) < 1e-8
            color = POS if value > 0 else NEG if value < 0 else MUTED
            strong = free >= 5
            shade = ("#c4e6e0" if strong else "#f0f8f7") if value > 0 else (
                ("#f8cdb6" if strong else "#fdf1eb") if value < 0 else "#eef0f1")
            box(x0, y, 92, 41, shade)
            text(x0+46, y+18, signed(value), 17, color, 700 if strong else 400)
            text(x0+46, y+35, f"{free}/{n} free", 14, INK if strong else MUTED)
    text(24, 1108, "Each cell shows lift over its own month and phase match. Free counts episodes with an alternative year out of the total.",
         17, INK, 400, "start")
    text(24, 1134, "Darker cells have five or more episodes with a spare year. A dash means no observations. The shading does not affect grades.",
         17, MUTED, 400, "start")
    text(24, 1160, "The target number counts sessions. Regime histories differ in coverage. A single observation can appear in several columns.",
         17, MUTED, 400, "start")
    out.append("</g></svg>")
    return "\n".join(out)+"\n"


if __name__ == "__main__":
    with (ROOT / "odds_map.csv").open() as source:
        order = list(csv.DictReader(source))
    with (ROOT / "odds_splits.csv").open() as source:
        parts = {(r["id"], r["sample"]): r for r in csv.DictReader(source)}
    (ROOT / "odds_chart.svg").write_text(render(order))
    (ROOT / "regime_chart.svg").write_text(regimes(order, parts))
