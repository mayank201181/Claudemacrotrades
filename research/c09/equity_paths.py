"""Display the full distribution of already published US equity moves at 126 sessions."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from html import escape
from math import isclose
from statistics import fmean, median

from odds_chart import INK, MUTED, NEG, POS, ROOT, RULE, US, signed

LABEL = {
    "Q12": "IP growth",
    "Q15": "Sahm measure",
    "Q16": "ISM prices and fuel",
    "Q17": "SPX and DXY hits",
    "Q20": "ISM employment",
}


def load():
    with (ROOT/"odds_map.csv").open() as f:
        samples = {r["id"]: r for r in csv.DictReader(f)
                   if r["horizon_sessions"] == "126" and r["market"] in ("SPX", "NDX", "RUT")}
    assert list(samples) == list(LABEL) and all(r["direction"] == "down" for r in samples.values())
    events = defaultdict(list)
    with (ROOT/"odds_episodes.csv").open() as f:
        for r in csv.DictReader(f):
            k = r["id"]
            if k in samples and r["sample"] == "discovery":
                assert r["market"] == samples[k]["market"] and r["horizon"] == "126"
                events[k].append((float(r["change"]), r["decision"]))
    for k, series in events.items():
        r = samples[k]
        values = [v for v, _ in series]
        assert len(values) == int(r["n_episodes"]) and sum(v < 0 for v in values) == int(r["hits"])
        assert isclose(median(values), float(r["move_median"]), abs_tol=1e-10)
        assert isclose(fmean(values), float(r["move_mean"]), abs_tol=1e-10)
    assert len(events) == 5 and sum(map(len, events.values())) == 107
    assert all(float(r["move_median"]) < 0 for r in samples.values())
    assert {k for k, r in samples.items() if float(r["move_mean"]) > 0} == set(samples)-{"Q20"}
    assert max(events["Q12"]) == max(events["Q15"])
    assert max(events["Q12"])[1] == "1998-07-31"
    return samples, events


def locations(series):
    """Keep the exact horizontal coordinate and spread vertically only to prevent overlap."""
    placed = []
    for v, d in sorted(series):
        assert -40 <= v <= 55
        x = 590+6.65*v
        for offset in (0, 11, -11, 22, -22, 33, -33, 44, -44):
            if all((x-x0)**2+(offset-y0)**2 >= 11**2 for x0, y0 in placed):
                placed.append((x, offset))
                yield x, offset, v, d
                break
        else:
            raise AssertionError("Insufficient room")


def render():
    samples, events = load()
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="815" '
        'viewBox="0 0 1200 815" role="img" aria-labelledby="title desc">',
        '<title id="title">US equity changes after the five 126-session downside conditions</title>',
        '<desc id="desc">All five medians were negative. Mean index changes were positive after Q12, Q15, '
        'Q16 and Q17. Two extreme Nasdaq gains refer to the same July 1998 onset.</desc>',
        '<rect width="1200" height="815" fill="#ffffff"/>',
        '<g font-family="Arial, Liberation Sans, sans-serif">'
    ]

    def text(x, y, s, size=18, fill=INK, weight=400, anchor="start"):
        lines.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{escape(s)}</text>')

    def line(x1, y1, x2, y2, fill=RULE, width=1.3):
        lines.append(f'<path d="M{x1:g} {y1:g} L{x2:g} {y2:g}" stroke="{fill}" stroke-width="{width}"/>')

    def marker(x, y, value, label):
        fill = POS if value > 0 else NEG
        lines.append(f'<circle cx="{x:.3f}" cy="{y:g}" r="4.8" fill="{fill}"><title>'
                     f'{escape(label)}</title></circle>')

    text(28, 34, "C09    /    US EQUITIES     •     126-SESSION DOWNSIDE CONDITIONS", 16, POS, 700)
    text(1172, 34, "107 QUESTION-DATE PAIRS", 16, MUTED, 700, "end")
    text(28, 80, "Index gains outweighed declines in four of five samples", 37, INK, 700)
    text(28, 119, "Every median was negative. Large rallies pulled four averages above zero.", 24, US)
    text(28, 154, "Each dot is the change from the next close to session 126.", 18, MUTED)
    marker(788, 148, -1, "Index lower")
    text(802, 154, "Index lower", 18, NEG, 700)
    marker(982, 148, 1, "Index higher")
    text(996, 154, "Index higher", 18, POS, 700)
    line(20, 174, 1180, 174, width=2)
    text(28, 207, "Condition and downside hits", 17, MUTED, 700)
    for value in (-40, -30, -20, -10, 0, 10, 20, 30, 40, 50):
        x = 590+6.65*value
        text(x, 207, signed(value, 0)+"%" if value else "0%", 15, MUTED, 700, "middle")
        line(x, 217, x, 725, RULE if value else "#93a4ad", 1 if value else 2.3)
    text(1066, 207, "Median", 17, MUTED, 700, "end")
    text(1170, 207, "Mean", 17, MUTED, 700, "end")
    for i, (key, r) in enumerate(samples.items()):
        y = 268+102*i
        line(20, y-51, 1180, y-51)
        text(28, y-7, f"{key}    {LABEL[key]}", 20, INK, 700)
        text(28, y+21, f"{r['market']} down in {r['hits']}/{r['n_episodes']}", 18, MUTED)
        for x, dy, v, day in locations(events[key]):
            legend = f"{key}, {day}, {signed(v, 2)}%"
            marker(x, y+dy, v, legend)
            if v > 50:
                assert day == "1998-07-31" and dy == 0
                lines.append(f'<circle cx="{x:.3f}" cy="{y}" r="8" stroke="#916105" '
                             'stroke-width="2.2" fill="none"/>')
                text(x-2, y-20, "Jul 1998", 14, "#80560b", 700, "middle")
        for x, field in [(1066, "move_median"), (1170, "move_mean")]:
            v = float(r[field])
            text(x, y+7, signed(v, 2)+"%", 20, POS if v > 0 else NEG, 700, "end")
    line(20, 727, 1180, 727, width=2)
    text(28, 758, "The two circled dots show the same +51.90% NDX move after 31 July 1998. Other dates overlap too.", 18, INK, 700)
    text(28, 791, "Each row uses its own fresh US episodes. Mean and median refer to raw index moves, before any matched comparison.", 18, MUTED)
    lines.append("</g></svg>")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    output = ROOT/"equity_paths.svg"
    if opts.check:
        assert output.read_text() == render()
    else:
        output.write_text(render())
