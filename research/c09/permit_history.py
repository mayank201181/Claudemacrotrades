"""Read the existing Q09, 63-session and 126-session discovery cells on their common dates.

The chart joins their signed terminal paths. No new signal, sample or grade is scored.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date
import gzip
from hashlib import sha256
from html import escape
import io
import struct

from odds_chart import ROOT, INK, MUTED, NEG, POS, RULE, US, signed


def records(file):
    path = ROOT/file
    with (gzip.open(path, "rt") if file.endswith(".gz") else path.open()) as source:
        yield from csv.DictReader(source)


def flag(s):
    assert s in ("True", "False")
    return s == "True"


def shared():
    horizons = (21, 63, 126)
    timing = {r["decision"]: r for r in records("turn_attribution.csv")
              if r["id"] == "Q09" and r["sample"] == "discovery"}
    source = {r["decision"]: r for r in records("odds_episodes.csv")
              if r["id"] == "Q09" and r["sample"] == "discovery"}
    assert timing.keys() == source.keys() and len(source) == 22
    dates = sorted(source)
    encoded = b"".join(struct.pack("<H", (date.fromisoformat(d)-date(1900, 1, 1)).days) for d in dates)
    universe = {int(v["horizon"]): v for v in records("neighbour_cells.csv") if
                v["id"] == "Q09" and v["window"] == "30-270"}
    assert sorted(universe) == list(horizons)
    assert all(v["calendar_sha256"] == sha256(encoded).hexdigest() for v in universe.values())
    assert all(int(v["n"]) == len(dates) and v["signal"] == "2378" and v["target"] == "SPX"
               for v in universe.values())
    assert [int(universe[h]["cell"]) for h in horizons] == [6663717, 6663719, 6663721]
    # The positive-orientation target file records the actual sign. Both
    # orientations of a given horizon share those signed endpoints.
    targets = {r["target"]: int(r["horizon"]) for r in records("targets.csv")
               if r["instrument"] == "SPX" and r["sign"] == "1" and r["mode"] == "forward"}
    assert sorted(targets.values()) == list(horizons)
    paths = {}
    for r in records("market_signs.csv.gz"):
        if r["target"] not in targets:
            continue
        d = date.fromisoformat(r["date"]).isoformat()
        if d in source:
            k = d, targets[r["target"]]
            assert k not in paths and r["sign"] in ("1", "-1")
            paths[k] = (date.fromisoformat(r["end"]).isoformat(), int(r["sign"]))
    table = []
    for d in dates:
        record, t = source[d], timing[d]
        assert t["state_code"] == "1" and t["prior_state_code"] in {"0", "1"}
        assert not flag(t["prior_active"]) and flag(t["prior_covered"])
        drawdown = flag(t["unchanged"])
        assert (t["prior_state_code"] == "0") == flag(t["prior_fit"]) == drawdown
        assert record["turn_1"] == t["turn_1"]
        assert record["end"] == paths[d, 21][0] and flag(record["hit"]) == (paths[d, 21][1] < 0)
        assert float(record["change"]) * paths[d, 21][1] > 0
        assert int(t["last_side_1"]) == (-1 if flag(t["last_sign_opposite"]) else 1)
        assert t["turn_1"] <= t["last_nonzero_1"] <= d < record["entry"]
        assert 30 <= (date.fromisoformat(d)-date.fromisoformat(t["turn_1"])).days <= 270
        recent = flag(t["recent_only"])
        if recent:
            assert flag(t["last_sign_opposite"])
            assert 0 <= (date.fromisoformat(d)-date.fromisoformat(t["last_nonzero_1"])).days < 30
        row = dict(decision=d, entry=record["entry"], upturn=t["turn_1"],
                   first_print_path=flag(t["quality_1"]), trigger="drawdown" if drawdown else "permits",
                   latest_turn=t["last_nonzero_1"], latest_side=t["last_side_1"], recent_reversal_only=recent,
                   trend=record["trend"], fed=record["fed"], vix=record["vix"], matched_21=record["matched"],
                   move_21_pct=record["change"])
        for n in horizons:
            row[f"end_{n}"], row[f"sign_{n}"] = paths[d, n]
        assert d < row["entry"] < row["end_21"] < row["end_63"] < row["end_126"]
        table.append(row)
    for n in horizons:
        assert sum(r[f"sign_{n}"] < 0 for r in table) == int(universe[n]["hits"])
    return table


def render(table):
    lower = [r for r in table if r["sign_21"] < 0]
    assert len(lower) == 17 and sum(r["sign_63"] > 0 for r in lower) == 9
    assert sum(r["sign_126"] > 0 for r in lower) == 11
    assert sum(r["sign_63"] == r["sign_126"] == -1 for r in lower) == 5
    assert [r["first_print_path"] for r in table] == [False]*11+[True]*11
    assert sum(r["trigger"] == "drawdown" for r in table) == 10
    assert not any(r["trigger"] == "drawdown" and r["recent_reversal_only"] for r in table)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1116" '
           'viewBox="0 0 1200 1116" role="img" aria-labelledby="title desc">',
           '<title id="title">S&amp;P 500 outcomes after the 22 historical Q09 onsets</title>',
           '<desc id="desc">The index was below the same starting close in 17 cases at 21 sessions, '
           'ten at 63 and seven at 126. Only five ended lower at all three horizons. '
           'The first eleven rows rely on revised permits data and an assumed release lag.</desc>',
           '<rect width="1200" height="1116" fill="#ffffff"/>',
           '<g font-family="Arial, Liberation Sans, sans-serif">']

    def text(x, y, s, size=18, color=INK, weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>')

    def rect(x, y, w, h, c):
        out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}"/>')

    text(27, 34, "C09    /    Q09     •     US BUILDING PERMITS AND SPX", 16, POS, 700)
    text(1173, 34, "22 US ONSETS    /    1971–2023", 16, MUTED, 700, "end")
    text(27, 80, "Only five episodes ended lower at all three horizons", 37, INK, 700)
    text(27, 119, "Of 17 initial declines, nine were gains at session 63 and 11 were gains at session 126.", 23, US)
    text(27, 153, "Each horizon compares SPX with the same next-session close. The longer columns show direction only.", 19, MUTED)
    rect(20, 175, 1160, 2, RULE)
    for x, label in [(28, "Decision"), (172, "Upturn date"), (320, "Trigger"), (456, "Latest turn")]:
        text(x, 205, label, 17, MUTED, 700)
    for x, label in [(773, "21 sessions"), (987, "63 sessions"), (1114, "126 sessions")]:
        text(x, 205, label, 17, MUTED, 700, "middle")
    for i, r in enumerate(table):
        j = i % 11
        top = 216 + 395*(i//11)
        if j == 0:
            rect(20, top, 1160, 32, "#e7edf4")
            heading = ("REVISED PERMITS     /     60-DAY PUBLICATION ASSUMPTION" if not i
                       else "FIRST-PRINT PERMITS     /     DATED ALFRED ISSUES")
            text(28, top+22, heading, 15, US, 700)
        y = top+32+j*33
        if j % 2:
            rect(20, y, 1160, 33, "#f5f8f9")
        text(28, y+23, r["decision"], 18, INK, 700)
        text(172, y+23, r["upturn"], 18, MUTED)
        text(320, y+23, r["trigger"].capitalize(), 18)
        latest = "Down <30d" if r["recent_reversal_only"] else ("Down" if r["latest_side"] == "-1" else "Up")
        text(456, y+23, latest, 18, NEG if latest.startswith("Down") else MUTED)
        value = float(r["move_21_pct"])
        origin = 765
        width = max(1.6, abs(value)*11.5)
        color = NEG if value < 0 else POS
        assert -17 < value < 7
        rect(origin-0.7, y, 1.4, 33, "#91a5b1")
        rect(origin-width if value < 0 else origin, y+10, width, 13, color)
        text(922, y+23, signed(value, 2)+"%", 17, color, 700, "end")
        for n, x in ((63, 987), (126, 1114)):
            down = r[f"sign_{n}"] < 0
            rect(x-54, y+2, 108, 29, "#fcebe1" if down else "#e3f3f0")
            text(x, y+23, "Lower" if down else "Higher", 17, NEG if down else POS, 700, "middle")
    rect(20, 1006, 1160, 2, RULE)
    text(28, 1035, "The drawdown triggered the flag when an upturn already qualified. In other cases the permits upturn qualified last.", 18, MUTED)
    text(28, 1065, "Latest turn includes reports issued too recently to count. Down <30d marks a reversal in that interval.", 18, MUTED)
    text(28, 1095, "The provisional 16 December 2026 flag combines a drawdown trigger with that recent reversal. No row has both.", 18, INK, 700)
    out.append("</g></svg>")
    return "\n".join(out)+"\n"


def outputs():
    observations = shared()
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=observations[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(observations)
    return {"permit_history.csv": f.getvalue(), "permit_history.svg": render(observations)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, content in outputs().items():
        if args.check:
            assert (ROOT/name).read_text() == content
        else:
            (ROOT/name).write_text(content)
