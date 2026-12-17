"""A one-page reading of three separately published Q09 regime splits."""

from __future__ import annotations

import argparse
from datetime import date
from math import isclose

from control_dates import HERE, rows
from odds_chart import INK, MUTED, NEG, POS, RULE, US, signed
from selection_chart import Page


def label(s):
    d = date.fromisoformat(s)
    return "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[d.month - 1] + " " + str(d.year)


def chart():
    def roster(name):
        return [r for r in rows(name + ".csv") if r["id"] == "Q09"]

    dates = {r["date"]: r for r in rows("control_dates.csv.gz") if r["id"] == "Q09"}
    terms = [r for r in roster("regime_cases") if r["regime"] == "high_vix"]
    support = {r["regime"]: r for r in roster("regime_support")}
    splits = {r["sample"]: r for r in roster("odds_splits")}
    assert [r["decision"] for r in terms] == [
        "1998-08-31",
        "2000-11-30",
        "2011-08-31",
        "2020-02-28",
        "2022-04-29",
    ]
    assert [r["different_dates"] for r in terms] == ["1997-08-29", "", "2007-08-31", "", ""]
    assert all(r["trend"] == "bear" for r in terms)
    assert [r["contribution_pp"] for r in terms] == ["10", "0", "10", "0", "0"]
    assert {r["fed"] for r in terms if r["different_dates"]} == {"pause"}
    assert [r["decision"] for r in terms if r["fed"] == "hiking"] == ["2022-04-29"]
    assert support["high_vix"]["lift_pp"] == support["high_vix"]["turn_only_pp"] == "20"
    for t in ("1997-08-29", "2007-08-31"):
        assert tuple(dates[t][k] for k in ("trend", "state", "releases", "hit")) == ("bull", "0", "1", "0")
    assert all(isclose(float(support[k]["lift_pp"]), float(splits[k]["lift_pp"])) for k in support)
    page = Page(
        "Two comparisons account for the high-VIX lift in Q09",
        "Four of five high-VIX episodes ended with SPX lower. Only August 1998 and August 2011 had different outcomes from comparison dates. Both comparison dates were bull months outside a drawdown with permits upturns. The case matching all three current states in April 2022 had no spare comparison in its high-VIX group.",
        850,
    )
    text, bar = page.text, page.bar
    text(30, 34, "C09    /    Q09     •     PERMITS GROWTH UP AND SPX IN A 10% DRAWDOWN", 15, POS, 700)
    text(1170, 34, "21 SESSIONS    /    16 DEC 2026", 15, MUTED, 700, "end")
    text(30, 78, "Only two comparisons explain the high-VIX lift", 35, INK, 700)
    text(
        30,
        112,
        "SPX fell in four of five episodes. Only the two August pools had outcomes in both directions.",
        20,
        MUTED,
    )
    text(30, 159, "US regime", 16, MUTED, 700)
    text(307, 159, "SPX fell", 16, MUTED, 700, "end")
    text(433, 159, "Matched", 16, MUTED, 700, "end")
    text(501, 159, "Lift in percentage points", 16, MUTED, 700)
    text(1166, 159, "Variable / total", 16, MUTED, 700, "end")
    bar(30, 170, 1140, 1, RULE)
    selected = ("all", "bull", "bear", "hiking", "high_vix")
    for i, (k, caption) in enumerate(
        zip(selected, ("All fresh cases", "Bull", "Bear", "Fed hiking", "High VIX"), strict=True)
    ):
        r = splits[k]
        y = 199 + 37 * i
        if k == "high_vix":
            bar(30, y - 23, 1140, 33, "#e8f5f2")
        tint = POS if k == "high_vix" else US
        value = float(r["lift_pp"])
        n = int(r["n_episodes"])
        text(39, y, caption, 18, INK, 700)
        text(307, y, f"{r['hits']}/{n}   {100 * float(r['hit_rate']):.1f}%", 18, INK, 400, "end")
        text(433, y, f"{100 * float(r['matched']):.1f}%", 18, INK, 400, "end")
        assert 0 < value < 35
        bar(502, y - 14, 10.4 * value, 14, tint)
        text(515 + 10.4 * value, y, signed(value), 18, tint, 700)
        if k == "all":
            var = sum(int(r["all_variable"]) for r in rows("control_support.csv") if r["id"] == "Q09")
        else:
            var = int(support[k]["variable"])
        text(1156, y, f"{var} / {n}", 18, tint, 700, "end")
    text(
        30,
        395,
        "Variable means a different year could change the matched count. Each regime is matched separately.",
        17,
        MUTED,
    )
    text(30, 439, "The five high-VIX dates", 24, INK, 700)
    for x, txt in [
        (39, "Decision"),
        (219, "Fed"),
        (356, "SPX"),
        (471, "Other matched months"),
        (797, "SPX fell in pool"),
    ]:
        text(x, 475, txt, 16, MUTED, 700)
    text(1156, 475, "Lift contribution", 16, MUTED, 700, "end")
    bar(30, 488, 1140, 1, RULE)
    for i, r in enumerate(terms):
        y = 518 + 39 * i
        val = float(r["contribution_pp"])
        if val:
            bar(30, y - 24, 1140, 34, "#e8f5f2")
        text(39, y, label(r["decision"]), 18, INK, 700)
        text(219, y, r["fed"].title(), 18)
        text(356, y, "Down" if r["hit"] == "1" else "Up", 18, INK if r["hit"] == "1" else NEG, 700)
        label_list = [label(d) for d in r["other_dates"].split("|") if d]
        text(471, y, ", ".join(label_list) if label_list else "None", 18, INK if label_list else MUTED)
        text(854, y, r["pool_hits"] + " / " + r["pool_n"], 18, INK, 400, "middle")
        text(1156, y, (signed(val, 0) if val else "0") + " pp", 18, POS if val else MUTED, 700, "end")
    bar(30, 694, 1140, 1, RULE)
    text(
        30,
        725,
        "Both contributing comparisons had the same permits upturn condition but no 10% drawdown.",
        20,
        INK,
        700,
    )
    text(
        30,
        755,
        "SPX was above its 200-session average in August 1997 and 2007, below it in August 1998 and 2011.",
        17,
        MUTED,
    )
    text(
        30,
        781,
        "April 2022 alone shared the bear, hiking and high-VIX readings at the cut. Its high-VIX pool contained only itself.",
        17,
        MUTED,
    )
    text(
        30,
        819,
        "Each pool includes its case. VIX history before September 2003 is backfilled. No joint probability is estimated.",
        16,
        MUTED,
    )
    return page.end()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    opts = p.parse_args()
    svg = chart()
    path = HERE / "regime_q09.svg"
    if opts.write:
        path.write_text(svg)
    else:
        assert path.read_text() == svg


if __name__ == "__main__":
    main()
