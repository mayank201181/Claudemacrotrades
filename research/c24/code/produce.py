"""Fixed early-sample ranks, transparent outcomes, coverage and thin-case audit."""
from __future__ import annotations

import numpy as np
import pandas as pd

from design import (BREAK, CLASS, COST, COST_REFS, HORIZONS, MARKETS, PERIODS, ROOT,
                    SIGNALS, TABLES, TIMED, WATCH, WORK, era, save)
from luck import DATES, chance, datemean

RANK_MIN = 20
RANK_COLS = ["market", "event", "index", "horizon", "normal", "raised", "n", "lift",
             "early_normal", "early_raised", "early_n", "early_lift", "late_normal",
             "late_raised", "late_n", "late_lift", "q", "matched_lift", "grade"]
DISPLAY = {
    "us_cpi": "US CPI", "us_event": "US news", "fed": "Fed", "rv_low": "RV low",
    "rv_high": "RV high", "big1": "big last day", "big3": "big in 3", "big5": "big in 5",
    "iv_high": "high IV", "iv_rich": "IV above RV", "z21_move": "21-day stretch",
    "auction10": "10y refunding", "auction30": "30y refunding", "extreme52": "52w extreme",
    "eia_gas": "EIA storage", "own_event": "own news", "option_month": "monthly expiry",
    "option_quarter": "quarterly expiry", "golden_jp": "Japan Golden Week",
    "golden_cn": "China Golden Week", "cnh_big": "big CNH", "sox_big": "big SOX",
    "us2y_big": "big US 2y", "us10y_big": "big US 10y", "us_rates_big": "big US rates",
    "local_cb": "local CB", "local_cpi": "local CPI", "cot_high": "high COT",
    "cot_low": "low COT", "cot_tail": "COT tail", "lpr": "LPR", "boe": "BoE",
    "ecb": "ECB", "boj": "BoJ", "rba": "RBA", "msci": "MSCI", "opec": "OPEC",
}


def name(tag):
    return DISPLAY.get(tag, tag.replace("_", " "))


def early(frame):
    return frame[(frame.early_n >= RANK_MIN) & (frame.early_lift > 0)].sort_values(
        ["early_lift", "early_n", "market", "event", "index"],
        ascending=[False, False, True, True, True], kind="stable")


def ranks(tests):
    odds = tests[(tests.metric == "odds") & (tests.denominator == 21) &
                 (tests.event != "own_vs_us")][RANK_COLS].fillna({"index": ""})
    markets, events = [], []
    for h in HORIZONS:
        subset = odds[odds.horizon == h]
        single = subset[subset.market != "ALL"]
        pool = early(subset[subset.market == "ALL"])
        for m in MARKETS:
            a = single[single.market == m]
            leaders = early(a).drop_duplicates("event").head(3)
            picks = [dict(**r, selection="market through 2018") for r in leaders.to_dict("records")]
            # No rank learned from the late sample, even for new contracts.
            for f in pool.event:
                if len(picks) >= 3:
                    break
                if f in set(leaders.event):
                    continue
                cell = a[a.event == f]
                if len(cell):
                    picks.append(dict(**cell.iloc[0].to_dict(), selection="early pooled reference"))
            markets.extend(dict(**r, rank=i + 1) for i, r in enumerate(picks))
        for f in TIMED:
            a = single[single.event == f]
            leaders = early(a).head(5)
            seen = set()
            for rank, row in enumerate(leaders.to_dict("records"), 1):
                m = row["market"]
                seen.add(m)
                events.append(dict(**row, rank=rank, selection="through 2018",
                                   watch=m in WATCH[f].split()))
            for m in WATCH[f].split():
                if m in seen:
                    continue
                cell = a[a.market == m]
                if cell.empty:
                    r = dict(event=f, market=m, horizon=h)
                    selection = "not estimable"
                else:
                    r = cell.iloc[0].to_dict()
                    selection = "watch only"
                events.append(dict(**r, rank=None, selection=selection, watch=True))
    by_market = pd.DataFrame(markets)
    by_event = pd.DataFrame(events)
    for table, key in [(by_market, "by_market"), (by_event, "by_event")]:
        for pre in ["", "early_", "late_"]:
            table[pre + "no_increase"] = np.where(table[pre + "n"] >= RANK_MIN,
                                                   table[pre + "lift"] <= 0, np.nan)
        order = ["horizon", "market", "rank", "event", "index", "selection"]
        if key == "by_event":
            order = ["horizon", "event", "rank", "market", "watch", "selection"]
        save(table[order + [x for x in table if x not in order]], key + ".csv")
    ranking_notes(by_market, by_event)


def ranking_notes(markets, events):
    def pct(p):
        return f"{p:.1%}" if np.isfinite(p) else "–"
    def pretty(r, market):
        title = (name(r.event) + (f" ({r.index})" if r.index else "")) if market else r.market
        prefix = "† " if "pooled" in r.selection else ""
        return (f"{prefix}{title} {pct(r.normal)} → {pct(r.raised)} · {int(r.n)} "
                f"({r.grade})")
    lines = ["# By market · one session",
             "", "Each entry gives the eligible normal rate → flagged rate · dates (grade), over the full sample.",
             "Rank by positive **through-2018** lift, at least 20 flagged closes. † indicates a pre-2019 "
             "pooled reference for a missing rank. It makes no claim to be a winner for that market.",
             "Signals overlap. The [download](tables/by_market.csv) includes horizons 1, 3 and 5, both eras, "
             "false-discovery rates and matched contrasts. The full search is in [tests](tests.csv).",
             "", "| Market | First | Second | Third |", "|---|---|---|---|"]
    for m in MARKETS:
        cells = markets[(markets.market == m) & (markets.horizon == 1)]
        words = [pretty(r, True) for r in cells.itertuples(index=False)]
        lines.append("| " + " | ".join([m, *words, *(["—"] * (3-len(words)))]) + " |")
    (ROOT / "by_market.md").write_text("\n".join(lines) + "\n")
    lines = ["# By event · one session", "",
             "Rank by positive **through-2018** lift with at least 20 observations. Display full-sample "
             "normal → flagged rate · dates (grade). No rank where early coverage is insufficient.",
             "The last column shows pre-selected watch markets with at least 20 flags and no positive "
             "point estimate in the stated period. Absence of a measured increase does not prove zero effect. "
             "No watch name was added for poor performance.",
             "The [download](tables/by_event.csv) also covers three and five sessions, every watch name, "
             "both eras and ranks that subsequently reversed.",
             "", "| Event | Up to five in early order | No increase through 2018 / from 2019 |",
             "|---|---|---|"]
    for f in TIMED:
        a = events[(events.horizon == 1) & (events.event == f)]
        winners = [pretty(r, False) for r in a[a["rank"].notna()].itertuples(index=False)]
        misses = [" ".join(a.loc[a.watch & (a[p + "no_increase"] == 1), "market"]) or "—"
                  for p in ("early_", "late_")]
        lines.append(f"| {name(f)} | " + ("<br>".join(winners) or "—") + " | " + " / ".join(misses) + " |")
    (ROOT / "by_event.md").write_text("\n".join(lines) + "\n")


def observations(p):
    cols = ["market", "date", "state_date", "ny17", "roll", "at_floor",
            "actual_z", "actual_z250"] + [f"hit{h}" for h in HORIZONS]
    flags = [f for f in SIGNALS if f not in TIMED] + [
        f"{f}_{h}" for h in HORIZONS for f in TIMED]
    # All binary flags as 1/0/empty. Rounded z serves as an audit trail, never
    # as the basis of a classification. No close or absolute-price history.
    audit = p[cols + flags].copy()
    for col in ["actual_z", "actual_z250"]:
        audit[col] = audit[col].round(5)
    save(audit, "observations.csv.gz")
    rows = []
    for period in PERIODS:
        t = p[era(p, period)]
        for h in HORIZONS:
            a = t.dropna(subset=[f"hit{h}"])
            for label, g in [("ALL", a), *a.groupby("class"), *a.groupby("market")]:
                y = g[f"hit{h}"]
                d = DATES.get_indexer(g.date)
                rows.append(dict(market=label, horizon=h, period=period,
                                 first=g.date.min(), last=g.date.max(), unique_dates=len(np.unique(d)),
                                 cases=len(g), hits=int(y.sum()), normal=datemean(d, y.to_numpy()),
                                 aligned=g[f"exact{h}"].mean(), ny=g[f"ny{h}"].mean()))
    rates = pd.DataFrame(rows)
    save(rates, "base.csv")
    return rates


def thin_cases(panel, rates):
    """Complete the event ledger with descriptive sign diagnostics."""
    thin = pd.read_csv(ROOT / "thin.csv", keep_default_na=False)
    thin = thin[~thin.metric.str.startswith("direction")]
    thin["normal_source"] = "same test"
    for (m, period, h, length), ids in thin.loc[thin.normal.eq("")].groupby(
            ["market", "period", "horizon", "denominator"]).groups.items():
        x = panel[panel.market == m]
        y = x.loc[era(x, period), f"hit{h}" + ("_250" if length == 250 else "")]
        base = y.mean()
        thin.loc[ids, "normal"] = base
        thin.loc[ids, "normal_source"] = "market period, no unflagged control in test"
        thin.loc[ids, "chance_two_sided_iid"] = [
            chance([1] * k + [0] * (n-k), base) for k, n in zip(thin.loc[ids, "hits"], thin.loc[ids, "n"])]
    direction = pd.read_csv(TABLES / "direction.csv")
    extra = []
    for h in HORIZONS:
        raw = pd.read_pickle(WORK / f"forecast_all_{h}.pkl")
        raised = raw.neighbours >= np.maximum(raw.normal + .01, raw.normal * 1.25)
        subset = direction[(direction.horizon == h) & direction.n.between(3, 9)
                           & direction.market.isin(MARKETS)]
        for r in subset.itertuples():
            a = raised & (raw.market == r.market) & era(raw, r.period) & raw.actual.notna()
            if r.outcome == "first_big":
                a &= raw.first_z.notna()
            assert a.sum() == r.n
            sign = -1 if CLASS[r.market] == "FX" and r.market.startswith("USD") else 1
            values = sign * raw.loc[a, "first_z" if r.outcome == "first_big" else "sum_bp"]
            up = values[values != 0] > 0
            for i in raw.index[a]:
                z = [panel.at[i, f"zplus{j}"] for j in range(1, h + 1)]
                extra.append(dict(market=r.market, metric="direction_" + r.outcome,
                                  item="direction", event="raised forecast", horizon=h, denominator=21,
                                  period=r.period, n=r.n, date=raw.date.iat[i].strftime("%Y-%m-%d"),
                                  end=raw.end.iat[i].strftime("%Y-%m-%d"),
                                  signed_path_z=" / ".join(f"{v:+.3f}" for v in z),
                                  big=int(raw.actual.iat[i]), up=.5 + .5*np.sign(values.loc[i]),
                                  hits=int(up.sum()), normal=r.normal_up, normal_source="unconditional up share",
                                  chance_two_sided_iid=chance(up, r.normal_up) if len(up) else 1.,
                                  status="thin, descriptive only"))
    save(pd.concat([thin, pd.DataFrame(extra)], ignore_index=True), "thin.csv", location=ROOT)


if __name__ == "__main__":
    ranks(pd.read_csv(ROOT / "tests.csv"))
    panel = pd.read_pickle(WORK / "panel.pkl")
    rates = observations(panel)
    thin_cases(panel, rates)
