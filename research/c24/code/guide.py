"""Presentation only. Print frozen estimates, ranks and snapshot state values."""
import json
import numpy as np
import pandas as pd

from design import (CLASS, COST, HORIZONS, MARKETS, ROOT, SIGNALS, TABLES, WORK, save)
from reader import LABELS


def name(tag):
    return LABELS.get(tag, tag.replace("_", " ").capitalize())


def signals():
    tests = pd.read_csv(ROOT / "tests.csv")
    t = tests[(tests.market == "ALL") & tests.metric.eq("odds")]
    save(t, "pooled.csv")
    sections = ["Scheduled news", "Flows and holidays", "Quiet conditions",
                "Already volatile", "Stretched", "Neighbours"]
    rows = ["# All pooled signals · one vote per entry date", "",
            "Cells read **normal → flagged probability (%) · dates · grade**. The last columns give "
            "one-session lifts in percentage points. The [pooled CSV](tables/pooled.csv) adds split samples, "
            "class exclusions, calendar checks and failure reasons at each horizon.",
            "Each normal uses the flagged markets’ own eligible histories. A positive point difference alone "
            "does not establish predictability. Signals overlap. The main adjustment covers 10,151 comparisons, "
            "including the [instrument-level tests](tests.csv). An em dash means no observed comparison.",
            "A clears the 10% timing cut, both periods and matching. B clears two gates. C is descriptive. "
            "D reversed. The 250-day rows alter only the target. [Definitions and restrictions](frozen.md).",
            "The own-only comparison below uses own or US news as its base. For a direct comparison, "
            "use [the two exclusive arms](tables/own_vs_us.csv). [Announcement-date clustering](tables/announcement_dates.csv) "
            "addresses news crossing different markets’ session boundaries."]
    def point(x):
        return "—" if pd.isna(x) else f"{x*100:+.2f}"
    def display(r):
        return f"{r.normal*100:.2f} → {r.raised*100:.2f} · {int(r.n):,} · {r.grade}"
    for i, header in enumerate(sections, 1):
        rows.extend(["", f"## {i}. {header}", "",
                     "| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |",
                     "|---|---|---|---|---:|---:|---:|---:|"])
        cut = t[t.item == i]
        for tag in (*SIGNALS, "own_vs_us"):
            g = cut[cut.event == tag]
            for den, cell in g.groupby("denominator"):
                a = cell.set_index("horizon")
                r = a.loc[1]
                label = name(tag) + (" · 250d" if den == 250 else "")
                cells = [display(a.loc[h]) for h in HORIZONS]
                rows.append("| " + " | ".join([label, *cells, point(r.early_lift), point(r.late_lift),
                                                point(r.matched_lift), f"{r.q:.3f}"]) + " |")
    rows.extend(["", "## 7. Option prices", "",
                 "A probability lift and an option payoff answer different questions. "
                 "[Premium comparisons](tables/implied.csv) are instrument-specific. Prices in yield bp "
                 "and price bp cannot be pooled. See the [cash-close SPX comparison](tables/spx_strip.csv), "
                 "[forecasts with IV](tables/iv_increment.csv) and [timing limits](options.md)."])
    (ROOT / "signals.md").write_text("\n".join(rows) + "\n")


def snapshot():
    latest = pd.read_pickle(WORK / "panel.pkl").groupby("market").tail(1).set_index("market")
    cards = json.loads((ROOT / "today.json").read_text())["markets"]
    rows = []
    for rank, card in enumerate(cards, 1):
        m = card["market"]
        t = latest.loc[m]
        assert t.date.strftime("%Y-%m-%d") == card["close"]
        detail = card["log_odds_vs_market_training_mean"]
        rows.append(dict(rank=rank, market=m, origin=card["close"], state_date=card["last_price_state"],
                         last_age_hours=card["last_quote_age_hours"], end=card["target_sessions"][-1],
                         holiday_thinned=card["holiday_thinned"], estimate=card["probability"],
                         normal=card["normal"], n=card["normal_n"], ratio21_250=np.exp(t.slow_ratio),
                         rv_rank=t.rv_rank, driver1=detail[0]["feature"], driver2=detail[1]["feature"],
                         reason=card["reason"]))
    assert len(rows) == len(MARKETS)
    save(pd.DataFrame(rows), "snapshot.csv")


if __name__ == "__main__":
    signals()
    snapshot()
