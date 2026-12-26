"""Offline presentation only. Consume the exported cells and the frozen ranks."""
import csv
import json
from pathlib import Path

from design import ROOT, TABLES, CLASS, HORIZONS, MARKETS, save

LABELS = {
    "all": "All eligible closes", "us_cpi": "US CPI", "payrolls": "US payrolls", "fed": "Fed",
    "ecb": "ECB", "lpr": "China LPR", "boj": "BoJ", "rba": "RBA", "boe": "BoE",
    "local_cpi": "Domestic CPI", "local_cb": "Domestic central bank",
    "us_event": "US news", "own_event": "Domestic news", "own_vs_us": "Own-only vs mixed base",
    "eia_gas": "EIA gas storage", "opec": "OPEC", "auction10": "10y refunding",
    "auction30": "30y refunding", "msci": "MSCI effective date", "option_month": "US monthly expiry",
    "option_quarter": "US quarterly expiry", "local_expiry": "Local monthly expiry",
    "local_quarterly": "Local quarterly expiry", "golden_jp": "Japan Golden Week",
    "golden_cn": "China Golden Week", "tight_range": "Bottom-decile range",
    "rv_low": "One-year RV low", "rv_high": "Top-decile RV", "big1": "Big last session",
    "big3": "Big in last three", "big5": "Big in last five", "extreme52": "52-week extreme",
    "z21_move": "Stretched 21-day move", "cot_tail": "CFTC tail", "cot_low": "CFTC low",
    "cot_high": "CFTC high", "us2y_big": "Big US 2y move", "us10y_big": "Big US 10y move",
    "us_rates_big": "Big US rates move", "cnh_big": "Big CNH move", "sox_big": "Big SOX move",
    "brent_big": "Big Brent move", "copper_big": "Big copper move", "iv_high": "High IV",
    "iv_rich": "IV above 1.25× normal", "pre_roll": "Session before roll",
    "post_holiday": "Post-holiday reopening", "lunar_new_year": "Lunar New Year"
}


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def packed(rows, keys):
    text = {"event", "market", "index", "grade", "period", "cut", "basis", "selection",
            "what_looked_good", "what_broke", "what_remains", "best_two"}
    def cell(k, val):
        if k in text:
            return val
        if not val:
            return None
        x = float(val)
        return int(x) if x.is_integer() else x
    fields = keys.split()
    return [fields] + [[cell(k, r[k]) for k in fields] for r in rows]


def display_ranks():
    """Collapse literal duplicate labels only in the reading copy.

    The locked by_market.csv and by_event.csv are unchanged. Never use a
    validation-period outcome to decide which label to show.
    """
    import pandas as pd
    from produce import RANK_COLS, early, ranking_notes
    market = pd.read_csv(TABLES / "by_market.csv").fillna({"index": ""})
    event = pd.read_csv(TABLES / "by_event.csv").fillna({"index": ""})
    tests = pd.read_csv(ROOT / "tests.csv").fillna({"index": ""})
    country = pd.read_csv(ROOT / "coverage.csv").set_index("market").country
    policy = {"US": "fed", "EU": "ecb", "DE": "ecb", "GB": "boe",
              "JP": "boj", "AU": "rba", "CN": "lpr"}
    replacements = []
    for (symbol, h), g in market.groupby(["market", "horizon"], sort=False):
        cc = country[symbol]
        aliases = {"local_cb": policy.get(cc), "local_cpi": "us_cpi" if cc == "US" else None}
        present = set(g.event)
        omit = [k for k, v in aliases.items() if k in present and v in present]
        if not omit:
            replacements.append(g)
            continue
        for k in omit:
            # Identity is by definition for the given country.
            ref = g.loc[g.event == aliases[k]].iloc[0]
            same = g.loc[g.event == k].iloc[0]
            assert (ref.early_n, ref.early_lift) == (same.early_n, same.early_lift)
        eligible = tests[(tests.market == symbol) & (tests.horizon == h) &
                         (tests.denominator == 21) & (tests.metric == "odds") &
                         (~tests.event.isin(["own_vs_us", *omit]))]
        new = early(eligible).drop_duplicates("event").head(3)[RANK_COLS].copy()
        assert len(new) == 3
        new["rank"] = [1, 2, 3]
        new["selection"] = "market through 2018"
        for pre in ("", "early_", "late_"):
            new[pre + "no_increase"] = ((new[pre + "lift"] <= 0).astype(float)
                                           .where(new[pre + "n"] >= 20))
        replacements.append(new[market.columns])
    display = pd.concat(replacements, ignore_index=True)
    assert len(display) == len(MARKETS) * len(HORIZONS) * 3
    save(display, "distinct_by_market.csv")
    ranking_notes(display, event)
    path = ROOT / "by_market.md"
    path.write_text(path.read_text().replace(
        "Signals overlap. The [download](tables/by_market.csv)",
        "A named central bank and its identical domestic label share one slot in this view. "
        "The [original ranking](tables/by_market.csv) preserves every label. Other signals can overlap. "
        "The [distinct-label download](tables/distinct_by_market.csv)"))
    # If history cannot support a rank, display the fixed watch list in
    # its original order. This includes LPR, launched after the split.
    from produce import name
    path = ROOT / "by_event.md"
    text = path.read_text()
    for f, group in event[event.horizon == 1].groupby("event"):
        if group["rank"].notna().any():
            continue
        items = [f"{r.market} {r.normal:.1%} → {r.raised:.1%} · {int(r.n)} ({r.grade})"
                 for r in group[group.watch].itertuples() if pd.notna(r.n)]
        text = text.replace(f"| {name(f)} | — |", f"| {name(f)} | Unranked watch list<br>" +
                            "<br>".join(items) + " |")
    path.write_text(text)


def run():
    display_ranks()
    data = {"labels": LABELS, "assets": CLASS,
            "snapshot": json.loads((ROOT / "today.json").read_text())["markets"]}
    tests = csv_rows(ROOT / "tests.csv")
    data["odds"] = packed([r for r in tests if r["metric"] == "odds"],
        "item market event index horizon denominator n normal raised lift early_n early_lift late_n late_lift "
        "matched_n matched_lift q q_global grade best_two drop_best drop_crises calendar_exact "
        "what_looked_good what_broke what_remains")
    data["prices"] = packed([r for r in csv_rows(TABLES / "implied.csv") if r["cut"] == "strict"],
        "market event index horizon period n avg_abs_bp implied_abs_bp gross_bp round_trip_bp extra_cost_bp "
        "total_cost_bp mean_net_bp mean_short_bp q_long q_short median_net_bp double_cost_long_bp "
        "double_cost_short_bp long_95_low long_95_high iv_median_age_hours")
    data["gaps"] = packed([r for r in tests if r["metric"] == "net_gap"],
        "market event index horizon normal lift early_lift late_lift q grade "
        "what_looked_good what_broke what_remains")
    data["paired"] = packed(csv_rows(TABLES / "matched_iv.csv"),
        "market event index horizon period paired raised controls")
    data["cost"] = {r["market"]: r["source_context"] for r in csv_rows(TABLES / "costs.csv")}
    data["basis"] = {r["index"]: r["basis"] for r in csv_rows(TABLES / "implied.csv")}
    data["mr"] = packed(csv_rows(TABLES / "distinct_by_market.csv"),
                        "market event index horizon rank selection")
    data["er"] = packed(csv_rows(TABLES / "by_event.csv"), "market event horizon rank")
    data["watch"] = {r["event"] + "/" + r["market"]: True for r in
                     csv_rows(TABLES / "by_event.csv") if r["watch"] == "True"}
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    raw = raw.replace("<", r"\u003c").replace("\u2028", r"\u2028").replace("\u2029", r"\u2029")
    tpl = Path(__file__).with_name("reader.html.in").read_text()
    assert tpl.count("%%DATA%%") == 1
    (ROOT / "reader.html").write_text(tpl.replace("%%DATA%%", raw))
    print("Reader uses existing table rows only", len(data["odds"])-1, len(data["prices"])-1)


if __name__ == "__main__":
    run()
