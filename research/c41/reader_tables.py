"""Exact Markdown tables in the verdict. Source rows selected by the protocol."""
import pandas as pd
from config import FOCUS, HS, SCHEDULE
from publish import ledger_table

NAMES = {"NFP": "Payrolls", "AHE": "Hourly earnings", "RETAIL": "Retail sales", "ISM_M": "ISM mfg",
         "ISM_S": "ISM services", "CPI": "Core CPI", "PCE": "Core PCE"}
STATES = {
    "yield_agrees": "10y yield agrees",
    "big_day": "Day ≥2z",
    "move_ge_surprise_units": "|Day z| ≥ surprise in cut units",
    "surprise_twice_cut": "Surprise ≥2 cuts",
    "large_gap_small_move": "Day <1z given ≥2 cuts",
    "large_move_small_gap": "Day ≥1z given <2 cuts",
    "fed_0_10": "Fed in 0–10 sessions",
    "fed_half_step": "≥12.5 bp priced",
    "priced_in_news_direction": "Those priced with news",
    "month_up": "Prior month up",
    "with_trend": "Day follows month",
    "yen_net_short": "CFTC net short yen",
    "high_vol": "High realised vol",
    "close_with_news": "Day follows surprise",
    "year_turn": "25 Dec–7 Jan",
    "january": "January",
    "opposite_jobs_u3": "Jobs disagree with U3",
    "two_month_offset": "Two revisions oppose",
    "two_month_cancels": "Two revisions erase",
    "one_month_offset": "Last revision opposes",
    "one_month_cancels": "Last revision erases",
}


def row(*items):
    return "| " + " | ".join(str(i).replace("|", "&#124;").replace("<", "&lt;") for i in items) + " |"


def table(head, body):
    return "\n".join([row(*head), row("---", *["---:"] * (len(head) - 1)), *body])


def pct(v):
    return f"{v:.1%}" if pd.notna(v) else "—"


def gap(v):
    return f"{100*v:+.1f}" if pd.notna(v) else "—"


def tables(t):
    def one(group="new", h=5, basis="close", what="fade", market="USDJPY"):
        return t.loc[f"{market}/{group}/{basis}/{h}/{what}"]

    horizons = []
    for h in HS:
        a = one(h=h)
        horizons.append(row(f"+{h}", f"{a.hits:.0f}/{a.n}", pct(a.rate), pct(a.matched), pct(a.early_rate), pct(a.late_rate),
                            pct(a.kept), pct(a.base_kept), pct(a.early_kept), pct(a.late_kept), f"{a.p:.3f}"))
    yield "horizons", table(["Sessions", "Reversals", "Rate", "Match", "Early", "Late", "Kept", "Match", "Early", "Late", "p"], horizons)
    sides = []
    for kind in [*SCHEDULE, "PCE"]:
        for direction, sign in [("above", "↑"), ("below", "↓")]:
            key = kind + "_" + direction
            a, b, c = one(key), one(key, what="kept"), one(key, basis="pre", what="touch")
            sides.append(row(NAMES[kind] + " " + sign, a.n, pct(a.rate), pct(a.matched), pct(a.kept), pct(a.base_kept),
                             pct(a.early_kept), pct(a.late_kept), f"{c.hits:.0f}/{c.n}", pct(c.rate),
                             f"{a.grade}/{b.grade}/{c.grade}"))
    yield "sides", table(["Print", "n", "Rev.", "Match", "Kept", "Match", "Early", "Late", "Touches", "Rate", "R/K/T"], sides)
    states = []
    for tag, label in STATES.items():
        a = one(tag)
        states.append(row(label, f"{a.n}/{a.ref_n:.0f}", pct(a.rate), pct(a.ref_rate), pct(a.kept), pct(a.ref_kept),
                          gap(a.edge), gap(a.early_edge), gap(a.late_edge), f"{a.p:.3f}", a.grade))
    yield "states", table(["State", "n in/out", "Rev. in", "Out", "Kept in", "Out", "Gap pp", "Early", "Late", "p", "Grade"], states)
    markets = []
    for m in [*FOCUS, "ALL"]:
        a = one(market=m)
        b = one(market=m, what="kept")
        markets.append(row("Equal date" if m == "ALL" else m, a.n, pct(a.kept), pct(a.base_kept), pct(a.early_kept),
                           pct(a.late_kept), f"{pct(a.rate)} / {pct(a.matched)}", f"{a.fee_z:.3f}", f"{a.net_z:+.3f}",
                           f"{a.grade}/{b.grade}"))
    yield "markets", table(["Market", "n", "Kept", "Match", "Early", "Late", "Rev. / match", "Cost z", "Net z", "R/K"], markets)
    paths = []
    for h in (5, 10):
        a, b = one(h=h, basis="pre", what="touch"), one(h=h, basis="pre", what="walk")
        paths.append(row(f"+{h}", f"{a.hits:.0f}/{a.n}", pct(a.rate), pct(a.matched), pct(a.walk),
                         f"{a.p:.3f} / {b.p:.3f}", pct(a.early_rate), pct(a.late_rate),
                         f"{a.median_day:.0f}", f"{a.m1_hit_low_z:.2f}", f"{a.m1_low_z:.2f}"))
    yield "paths", table(["By", "Touches", "Rate", "Match", "Walk", "p vs M / W", "Early", "Late", "Day", "Run on hits", "All runs"], paths)


if __name__ == "__main__":
    for key, text in tables(ledger_table()):
        print(key, text, "", sep="\n")


def market_table():
    from config import HERE, CLASS
    m = pd.read_csv(HERE / "markets.csv").set_index("market")
    av = pd.read_csv(HERE / "audit/availability.csv").set_index(["market", "era"])
    partial_range = set(pd.read_csv(HERE / "audit/partial_ranges.csv").market)
    rows = []
    for name, asset in CLASS.items():
        a = m.loc[name]
        e, l = (av.loc[(name, x), "n_5"] for x in ("early", "late"))
        why = []
        if a.aux_ohlc_dates:
            why.append(f"{a.aux_ohlc_dates} separate ranges, unknown cut")
        elif name in partial_range:
            why.append(f"{a.n_ny17} active or verified NY marks, partial ranges")
        elif a.n_ohlc < a.n:
            count = a.n - a.n_ohlc
            why.append(f"{count} missing or filtered " + ("range" if count == 1 else "ranges"))
        if name == "USDIDR":
            why.append("One complete release window, no match")
        if name == "USDCNH":
            why.append("No Yahoo daily comparison")
        if a.last_age_hours:
            why.append(f"Last print {a.last_age_hours}h old, excluded")
        if a.stale_calendar_days >= 2:
            why.append(f"Stale by {a.stale_calendar_days} days")
        status = "partial" if why else "done"
        if not why:
            why.append("OHLC from first clean session")
        rows.append(row(name, status, a["first"], a.last_observation_by_snapshot,
                        f"{a.n_ohlc}/{a.n}", f"{a.january_utc} / {a.july_utc}",
                        f"{a.floor:g} / {a.round_trip:g}", f"{e}/{l}", ". ".join(why)))
    return table(["Market", "Status", "First", "Last by cutoff", "OHLC / rows", "Jan / Jul UTC", "Floor / cost", "+5 E/L", "Why"], rows)
