"""Compare already published episode and first-release denominators and three end dates.

No raw market series, probability estimation, signal generation or window changes.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from math import isclose

from control_dates import encode
from odds_chart import INK, MUTED, NEG, POS, RULE, US
from selection_chart import Page
from turn_attribution import HERE, rows

LEADS = {
    "L1": ("PMI up → IP growth trough", "6 economies"),
    "L2": ("2s10s steeper → SPX stabilises", "Early US curve"),
    "L3": ("IP growth down → DXY peak", "4 economies"),
}
LEGS = {
    "US2Y": ("L1", "US 2y yield higher", "up"),
    "US10Y-US2Y": ("L1", "2s10s steeper", "up"),
    "SP500TR": ("L2", "S&P total return higher", "up"),
    "SPX_RV63": ("L2", "SPX realised vol lower", "down"),
    "DXY": ("L3", "Dollar index lower", "down"),
}
HORIZONS = (21, 63, 126)


def classify(r):
    """Unavailable and unmatched are separate from a zero move or a miss."""
    if r["role"] == "missing":
        assert not r["in_direction"]
        return "M"
    assert r["in_direction"] in ("1", "0")
    if r["role"] == "insufficient":
        return "U"
    assert r["role"] == "case"
    return "Y" if r["in_direction"] == "1" else "N"


def paths():
    """Match the existing directional indicators by exact first release and market."""
    data = defaultdict(dict)
    for r in rows("alarm_moves.csv"):
        leg = r["leg"]
        lead, _, side = LEGS[leg]
        assert (r["lead"], r["direction"]) == (lead, side)
        key = (lead, leg, r["release"])
        h = int(r["sessions"])
        assert h in HORIZONS and h not in data[key]
        data[key][h] = r
    calendar = {(r["lead"], r["first_release"]): r for r in rows("alarm_dates.csv")}
    assert len(calendar) == 137
    assert len(data) == sum(sum(v[0] == k[0] for v in LEGS.values()) for k in calendar) == 213
    for (lead, leg, d), group in data.items():
        ordered = [group[h] for h in HORIZONS]
        alarm = calendar[lead, d]["alarm"]
        assert all(r["alarm"] == alarm for r in ordered)
        code = "".join(map(classify, ordered))
        if "Y" in code or "N" in code:
            assert alarm in ("hit", "false")
        starts = {r["first"] for r in ordered if r["first"]}
        assert len(starts) <= 1 and all(entry > d for entry in starts)
        yield dict(
            lead=lead,
            leg=leg,
            release=d,
            alarm=alarm,
            s21=code[0],
            s63=code[1],
            s126=code[2],
            complete=int(set(code) <= {"Y", "N"}),
        )


def collect():
    """Reconcile all 639 terminal records before displaying their overlap."""
    items = list(paths())
    forward = {}
    totals = {}
    for r in rows("forward.csv"):
        leg, h = r["leg"], int(r["sessions"])
        assert (leg, h) not in forward and r["lead"] == LEGS[leg][0]
        forward[leg, h] = r
        subset = [x for x in items if x["leg"] == leg]
        assert len(subset) == int(r["n_fresh"])
        assert sum(x["alarm"] == "hit" for x in subset) == int(r["n_alarm_hits"])
        assert sum(x["alarm"] == "false" for x in subset) == int(r["n_false_alarms"])
        assert int(r["n_alarms"]) == int(r["n_alarm_hits"]) + int(r["n_false_alarms"])
        key = f"s{h}"
        counter = Counter(x[key] for x in subset)
        assert counter["M"] == int(r["n_missing_market"])
        assert counter["U"] == int(r["n_unmatched"])
        for status, label in ((None, "matched"), ("false", "false_matched")):
            used = [x for x in subset if x[key] in ("Y", "N") and (status is None or x["alarm"] == status)]
            assert len(used) == int(r["n_" + label])
            assert isclose(
                sum(x[key] == "Y" for x in used) / len(used),
                float(r[label + "_directional_share"]),
                abs_tol=1e-12,
            )
    for leg in LEGS:
        for status in ("hit", "false"):
            complete = [x for x in items if x["leg"] == leg and x["alarm"] == status and x["complete"]]
            together = sum(all(x[f"s{h}"] == "Y" for h in HORIZONS) for x in complete)
            totals[leg, status] = together, len(complete)
    return items, forward, totals


def margin(r):
    return 100 * (float(r["matched_directional_share"]) - float(r["control_directional_share"]))


def display(value):
    return f"{float(value):+.1f}".replace("-", "−")


def chart(forward, totals):
    primaries = {r["lead"]: r for r in rows("results.csv")}
    assert set(LEADS) == primaries.keys()
    assert sum(margin(r) > 0 for r in forward.values()) == 2
    assert totals["SPX_RV63", "hit"] == (0, 15) and totals["DXY", "hit"] == (2, 14)
    page = Page(
        "Three primary leads from the event and from the release",
        "All three retrospective US lifts were positive and all three assigned transfer lifts were negative. Two of fifteen forward comparisons beat their matched directional rates.",
        1012,
    )
    text, bar = page.text, page.bar

    def delta(x, y, value):
        color = POS if float(value) > 0 else NEG
        text(x, y, display(value), 19, color, 700, "middle")

    text(24, 34, "C09    /    THREE ORIGINAL LEADS", 15, POS, 700)
    text(1176, 34, "GRADE C FOR EACH    •    THROUGH 16 DEC 2026", 15, MUTED, 700, "end")
    text(24, 78, "The three leads gave little guidance on the next move", 31, INK, 700)
    text(
        24,
        114,
        "US event coverage was about 80% for all three leads. Each lost its advantage on the assigned transfer sample.",
        20,
        MUTED,
    )

    text(24, 165, "1     Starting from the event", 21, INK, 700)
    text(1175, 165, "A release had to precede the event by 30–270 days.", 17, MUTED, 400, "end")
    bar(16, 182, 1168, 43, "#e8f0f4")
    text(27, 209, "Lead and event", 16, INK, 700)
    for x, s in (
        (439, "US hits"),
        (551, "Base"),
        (656, "Lift pp"),
        (821, "Transfer"),
        (974, "Hits"),
        (1112, "Lift pp"),
    ):
        text(x, 209, s, 16, INK, 700, "middle")
    for i, (key, (name, location)) in enumerate(LEADS.items()):
        r = primaries[key]
        assert r["retrospective_grade"] == "C" and r["legacy_label"] == "NO EDGE"
        y = 253 + i * 40
        if i == 1:
            bar(16, y - 26, 1168, 37, "#f4f7f9")
        text(27, y, key, 17, US, 700)
        text(72, y, name, 17)
        text(439, y, r["hits"] + "/" + r["n_episodes"], 18, INK, 700, "middle")
        text(551, y, f"{float(r['matched']):.1%}", 17, MUTED, 400, "middle")
        delta(656, y, r["lift_pp"])
        text(821, y, location, 17, INK, 400, "middle")
        text(974, y, r["transfer_hits"] + "/" + r["transfer_n_episodes"], 18, INK, 700, "middle")
        delta(1112, y, r["transfer_lift_pp"])
    bar(718, 182, 1, 161, RULE)

    text(24, 389, "2     Starting from the first release", 21, INK, 700)
    text(1175, 389, "Only completed 30–270 day windows count here.", 17, MUTED, 400, "end")
    for i, (key, leg) in enumerate((("L1", "US2Y"), ("L2", "SP500TR"), ("L3", "DXY"))):
        r = forward[leg, 21]
        x = 17 + i * 393
        bar(x, 410, 380, 102, "#edf5f4")
        text(x + 15, 438, key, 18, US, 700)
        text(x + 61, 438, f"{r['n_alarm_hits']}/{r['n_alarms']} followed by the event", 18, INK, 700)
        text(x + 15, 475, f"{r['n_false_alarms']} false alarms", 21, NEG, 700)
        text(x + 15, 499, f"Median wait on hits   {r['lag_median_days']} days", 16, MUTED)

    text(24, 564, "3     Starting from the next market close", 21, INK, 700)
    text(1175, 564, "Only 2 of 15 directional shares beat the matched rate.", 17, MUTED, 400, "end")
    bar(16, 582, 1168, 67, "#e8f0f4")
    text(27, 623, "Market move", 17, INK, 700)
    text(510, 606, "DIRECTIONAL LIFT VS CONTROL  ·  PP", 15, US, 700, "middle")
    text(938, 606, "MOVE AT ALL THREE CLOSES", 15, US, 700, "middle")
    for x, s in (
        (382, "21 sessions"),
        (510, "63 sessions"),
        (638, "126 sessions"),
        (832, "Event followed"),
        (1058, "False alarm"),
    ):
        text(x, 636, s, 16, INK, 700, "middle")
    for i, (leg, (lead, name, _)) in enumerate(LEGS.items()):
        y = 680 + i * 42
        if i % 2:
            bar(16, y - 28, 1168, 41, "#f4f7f9")
        text(27, y, lead, 17, US, 700)
        text(72, y, name, 17)
        for j, h in enumerate(HORIZONS):
            delta(382 + j * 128, y, margin(forward[leg, h]))
        for x, status in ((832, "hit"), (1058, "false")):
            count, n = totals[leg, status]
            text(x, y, f"{count}/{n}", 18, INK, 700, "middle")
    bar(718, 582, 1, 279, RULE)
    bar(16, 871, 1168, 1, RULE)
    text(
        24,
        900,
        "Of 15 calls followed by SPX stabilisation, none had lower realised vol at all three closes. Five of 12 false alarms did.",
        17,
        INK,
        700,
    )
    text(
        24,
        929,
        "The last two columns count releases with matches at all three endpoints. The indicated move must hold at each endpoint.",
        16,
        MUTED,
    )
    text(
        24,
        955,
        "The event outcome is known only later. Market histories and controls differ by leg. The early US test uses 10y less 1y through May 1976.",
        16,
        MUTED,
    )
    text(
        24,
        981,
        "The three original leads earned NO EDGE on the initial checklist. Grade C describes their retrospective consistency.",
        16,
        MUTED,
    )
    return page.end()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    records, forward, totals = collect()
    for filename, data in (
        ("alarm_sequences.csv", encode(records)),
        ("primary_readout.svg", chart(forward, totals).encode()),
    ):
        dest = HERE / filename
        if args.check:
            assert data == dest.read_bytes()
        else:
            dest.write_bytes(data)
