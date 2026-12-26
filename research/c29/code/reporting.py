"""Full dated inventory, live calendar, test rankings and evidence links."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

import providers as p
from providers import OUT, WORK
from ledger import START, STOP
from panel import Panel, KEYS, CORE, WINDOWS, SHEET, records, days, ROLL
from scaling import LABELS, bins
from diagnostics import diagnostics
from market_data import TICK, CACHE, yahoo_link, symbol_name
from commodity_events import BARRELS
from study import MIN

NA = "not published"
ZIP = {"method": "gzip", "mtime": 0}
FRONT = [
    "date",
    "asset_class",
    "market",
    "ccy",
    "kind",
    "label",
    "amount",
    "unit",
    "amount_type",
    "foreign_share",
    "foreign_amount",
    "turnover_multiple",
    "size_population",
    "reaction",
    "source",
    "known_date",
    "knowledge",
    "amount_known",
    "known_source",
    "flow_status",
    "note",
    "sign",
    "event_id",
    "link_id",
    "family",
]


def write_csv(table, path):
    t = table.copy()
    for k in [
        "amount",
        "foreign_share",
        "turnover_multiple",
        "foreign_amount",
        "known_date",
        "amount_known",
    ]:
        if k in t:
            t[k] = t[k].astype(object).where(t[k].notna() & t[k].ne(""), NA)
    t.to_csv(
        path, index=False, float_format="%.10g", compression=ZIP if path.name.endswith(".gz") else None
    )


def reaction(n, q):
    return np.select(
        [(n < MIN) | pd.isna(q), q <= 0.10], ["too few cases", "moved"], default="did not move"
    )


def names(a, front):
    assert len(set(front)) == len(front)
    return a[front + [k for k in a if k not in front]]


def linked(d):
    """A link documents shared underlying principal. Never add the two lenses."""
    d["reaction_basis"] = (
        "Absolute event-day z of at least two. Missing means no clean prior normal or price."
    )
    d.loc[d.upcoming, "reaction_basis"] = "Future session pending."
    d["date_basis"] = np.select(
        [
            d.kind.isin(["buyback_start", "buyback_end"]),
            d.knowledge == "rule",
            d.knowledge == "post",
            d.knowledge == "unknown",
        ],
        ["programme boundary", "calendar", "retrospective", "release unknown"],
        default="source schedule or announcement",
    )
    d.loc[d.kind.isin(["buyback_month", "cb_purchase_month", "bond_buyback_month"]), "date_basis"] = (
        "monthly label only"
    )
    d.loc[d.kind.isin(["cb_window_start", "cb_window_end"]), "date_basis"] = "programme boundary"
    d["date_flag"] = np.where(pd.to_datetime(d.date).dt.weekday >= 5, "weekend", "")
    d["market_status"] = np.select(
        [d.upcoming, ~d.historical, d.day_z.isna()],
        ["upcoming", "after price cutoff", "unpriced or no clean normal"],
        default="observed",
    )
    d["programme_link"] = ""
    mask = d.kind.isin(["buyback_start", "buyback_end", "buyback_payment", "buyback_report"])
    d.loc[mask, "programme_link"] = d.market + "_" + d.programme_start + "_" + d.programme_end
    windows = d.kind.str.startswith("cb_window")
    d.loc[windows, "programme_link"] = d.event_id.str.replace(r"_(?:start|end)$", "", regex=True)
    mask = d.kind.str.startswith("spr_window")
    d.loc[mask, "programme_link"] = d.event_id.str.replace(r"_(?:start|end)_", "_", regex=True)
    variant = d.kind == "index_roll_variant"
    d.loc[variant, "programme_link"] = d.event_id.str[:-11] + "_" + d.programme_start
    mask = d.kind.isin(ROLL)
    d.loc[mask, "programme_link"] = d.kind + "_" + d.market + "_" + d.programme_start
    mask = d.kind.isin(["cb_buy", "cb_buy_settlement", "cb_sale", "cb_sale_settlement"])
    d.loc[mask, "programme_link"] = d.event_id.str.replace("_settlement_", "_", regex=False)
    mask = d.kind.isin(["bond_auction", "bond_settlement", "bond_buyback", "bond_buyback_settlement"])
    d.loc[mask, "programme_link"] = d.event_id.str.replace(
        "_buyback_settlement_", "_buyback_", regex=False
    ).str.replace("_settlement_", "_auction_", regex=False)
    for k in ["foreign_share", "proxy_share"]:
        d[k] = pd.to_numeric(d[k], errors="coerce")
    amount = pd.to_numeric(d.amount, errors="coerce")
    d["foreign_amount"] = np.where(
        d.scale_basis.eq("foreign"),
        amount,
        np.where(d.scale_basis.eq("gross"), amount * d.foreign_share, np.nan),
    )
    d["proxy_multiple"] = np.where(
        (
            d.proxy_known.ne("")
            & d.proxy_known.lt(d.date)
            & d.scale_basis.eq("gross")
            & d.foreign_share.isna()
        ),
        d.turnover_multiple * d.proxy_share,
        np.nan,
    )
    d["foreign_basis"] = np.select(
        [d.scale_basis.eq("foreign"), d.foreign_share.notna(), d.proxy_share.notna()],
        [
            "foreign receivable",
            "reported or estimated share × gross",
            "proxy separate, no foreign amount",
        ],
        default="",
    )
    d.loc[d.foreign_basis.eq("") & d.scale_basis.eq("estimate"), "foreign_basis"] = "source estimate"
    d["turnover_source"] = d.denominator_id.map(
        pd.read_csv(OUT / "turnover.csv").set_index("denominator_id").source
    ).fillna("")
    mask = d.asset_class.eq("equity") & d.turnover_multiple.notna()
    d.loc[mask, "turnover_source"] = d.market[mask].map(symbol_name).map(yahoo_link)
    mask = d.asset_class.eq("commodity") & d.turnover_multiple.notna()
    d.loc[mask, "turnover_source"] = yahoo_link(TICK["WTI"]) + "|" + BARRELS
    d["expected"] = np.select(
        [d.family.eq("hedge"), d.sign.eq(1), d.sign.eq(-1)],
        ["SPX month sign through T−1", "up", "down"],
        default="no direction",
    )
    return d


def attach_type(d, t):
    by = t.loc[
        (t.scope == "type") & (t.window == "day") & t.lens.isin(["usd", "local"]),
        ["asset_class", "lens", "flow", "measure", "n", "gross", "cost", "net", "hit", "q", "grade"],
    ].copy()
    by = by.rename(columns={"flow": "kind", "lens": "main_lens"})
    keys = ["asset_class", "kind", "main_lens", "measure"]
    by = by.rename(columns={k: "type_day_" + k for k in by if k not in keys})
    d["measure"] = np.where(d.unsigned, "magnitude", "direction")
    result = (
        d.merge(by, on=keys, how="left", validate="many_to_one")
        .sort_values("row")
        .reset_index(drop=True)
    )
    result["type_reaction"] = reaction(result.type_day_n.fillna(0), result.type_day_q)
    return result


def history_lookup(book, events):
    # Historical cohorts on the event date, including groups below three.
    w = KEYS.index("day")
    r = np.flatnonzero(book.dates_valid(w))
    x = book.meta.iloc[r].copy()
    x["session"] = book.anchor[r]
    x["gross"] = book.bp[r, w, 0]
    x["cost"] = book.fee[r, w]
    x["z"] = book.z[r, w, 0]
    x["size"] = book.sz[r, w]
    x["entry"] = book.a[r, w]
    x["expected_side"] = book.sign[r, w]
    # A gross ceiling is compared solely with other advance gross ceilings.
    # Size inference elsewhere always uses the stricter exposure definition.
    for k in ["size_population", "turnover_multiple", "amount_known", "known_at_outset"]:
        x[k] = events[k].values[x.row]
    gross = (
        (x.size_population == "gross ceiling")
        & x.known_at_outset
        & (days(x.amount_known.where(x.amount_known != "", "2099-01-01")) < x.entry)
    )
    x.loc[gross, "size"] = book.ceiling[r[gross.values]]
    out = {}
    keys = ["asset_class", "lens", "kind", "unsigned"]
    for depth in ["type", "market", "bucket", "market_bucket"]:
        if depth in ("bucket", "market_bucket"):
            each = (
                x[x["size"].gt(0)]
                .groupby(
                    keys + ["size_population", "market", "session", "expected_side"], as_index=False
                )
                .agg(
                    gross=("gross", "mean"), cost=("cost", "mean"), z=("z", "mean"), size=("size", "sum")
                )
            )
            each["size_bucket"] = np.array(LABELS)[bins(each["size"])]
            cols = keys + ["size_population", "size_bucket"]
            each = each.groupby(cols + ["market", "session"], as_index=False)[
                ["gross", "cost", "z"]
            ].mean()
            if depth == "market_bucket":
                cols = cols + ["market"]
        else:
            each = x.groupby(keys + ["market", "session"], as_index=False)[["gross", "cost", "z"]].mean()
            cols = keys + (["market"] if depth == "market" else [])
        each = each.groupby(cols + ["session"], as_index=False)[["gross", "cost", "z"]].mean()
        each["hit"] = np.where(each.unsigned, np.nan, (each.gross > 0).astype(float))
        each["net"] = each.gross - each.cost
        stats = (
            each.groupby(cols)
            .agg(
                n=("session", "size"),
                gross=("gross", "mean"),
                cost=("cost", "mean"),
                net=("net", "mean"),
                z=("z", "mean"),
                hit=("hit", "mean"),
                worst_net=("net", "min"),
            )
            .reset_index()
        )
        keys_out = [k for k in stats if k not in cols]
        out[depth] = (cols, stats, keys_out)
    return out


def market_results(x, t):
    """Forward pointers to existing tests. Never choose a window on later outcomes.

    The peer grade is looked up at the same horizon, even when the peer's own
    fit selected another one. A missing fit or benchmark remains missing.
    """
    tests = t[t.scope.eq("market") & t.condition.eq("all")].rename(
        columns={"flow": "kind", "lens": "main_lens"}
    )
    keys = ["asset_class", "main_lens", "market", "kind", "measure"]
    day = tests.loc[tests.window.eq("day"), keys + ["q", "grade"]]
    x = x.merge(
        day.rename(columns={"q": "market_day_q", "grade": "market_day_grade"}),
        on=keys,
        how="left",
        validate="many_to_one",
    )
    cols = "window n gross cost net hit matched q grade fit_n fit_net hold_n hold_net worst_net".split()
    picked = tests.loc[tests.fit_choice & tests.main_lens.isin(["usd", "local"]), keys + cols]
    match = tests.loc[tests.main_lens.eq("peer"), keys + ["window", "grade", "net", "n", "q"]].copy()
    match["main_lens"] = "usd"
    match = match.rename(columns={k: "peer_" + k for k in ("grade", "net", "n", "q")})
    picked = picked.merge(match, how="left", on=keys + ["window"], validate="one_to_one")
    picked = picked.rename(columns={k: "market_choice_" + k for k in picked if k not in keys})
    return x.merge(picked, on=keys, how="left", validate="many_to_one")


def enrich_upcoming(book, events, t):
    x = events[events.upcoming].copy()
    h = history_lookup(book, events)
    x["lens"] = x["main_lens"]
    for depth, prefix in [
        ("market", "market_day_"),
        ("bucket", "same_size_"),
        ("market_bucket", "market_size_"),
        ("type", "type_day_"),
        ("bucket", "fix_size_"),
        ("market_bucket", "fix_market_size_"),
        ("type", "fix_day_"),
        ("type", "peer_day_"),
    ]:
        cols, stats, values = h[depth]
        if prefix.startswith("type"):
            x = x.drop(columns=["type_day_" + k for k in values if "type_day_" + k in x])
        if prefix.startswith("fix"):
            x["lens"] = "reference"
        if prefix.startswith("peer"):
            x["lens"] = np.where(
                x.asset_class.eq("fx"),
                "peer",
                np.where(
                    x.asset_class.eq("equity"),
                    "relative",
                    np.where(x.asset_class.eq("bond"), "regional", "spread"),
                ),
            )
        y = stats.rename(columns={k: prefix + k for k in values})
        x = x.merge(y, on=cols, how="left", validate="many_to_one")
        x[prefix + "n"] = x[prefix + "n"].fillna(0).astype(int)
    x = market_results(x.drop(columns="lens"), t)
    x["peer_comparison"] = np.select(
        [
            x.asset_class.eq("fx"),
            x.asset_class.eq("equity"),
            x.asset_class.eq("commodity"),
            x.regional_market.ne(""),
        ],
        ["FX peers", "broad index", "front less second", "euro AAA"],
        default="",
    )
    x["type_day_grade"] = x.type_day_grade.fillna("C")
    x["analog_note"] = np.select(
        [
            x.kind.isin(ROLL) & ~pd.to_numeric(x.leg, errors="coerce").eq(1),
            x.size_bucket.eq(""),
            x.same_size_n.eq(0),
            x.same_size_n.lt(MIN),
            x.market_size_n.lt(MIN),
        ],
        [
            "Analogues use first roll day only",
            "No positive measured size",
            "No timely same-size day in primary panel",
            "Fewer than ten same-size dates",
            "Pooled type and size. Fewer than ten in this market",
        ],
        default="Type and size bucket",
    )
    x["reaction_basis"] = "Future session pending. Type reaction refers to matched historical dates."
    x["amount_type"] = x.amount_type.mask(x.amount_type.eq(""), x.scale_basis.replace("none", ""))
    # Keep explicit maker and timing provenance. Drop columns that have no values on this calendar.
    x = x.drop(
        columns=[
            "row",
            "upcoming",
            "historical",
            "main_lens",
            "unsigned",
            "public",
            "repeat",
            "day_sign",
            "day_test",
            "revised",
            "may_restore",
        ]
        + [k for k in x if k.endswith("_reaction") and k != "type_reaction"]
    )
    keep = FRONT + [
        "type_reaction",
        "type_day_n",
        "type_day_gross",
        "type_day_cost",
        "type_day_hit",
        "type_day_grade",
        "size_bucket",
        "same_size_n",
        "same_size_gross",
        "same_size_cost",
        "same_size_hit",
        "market_size_n",
        "market_size_gross",
        "market_size_cost",
        "analog_note",
        "market_day_n",
        "market_day_gross",
        "market_day_cost",
        "market_day_grade",
        "market_choice_window",
        "market_choice_n",
        "market_choice_net",
        "market_choice_grade",
        "market_choice_peer_grade",
        "fix_day_n",
        "fix_day_gross",
        "fix_size_n",
        "fix_size_gross",
        "fix_market_size_n",
        "fix_market_size_gross",
        "fix_market_size_cost",
    ]
    empty = [k for k in x if k not in keep and x[k].fillna("").eq("").all()]
    return names(x.drop(columns=empty), keep).sort_values(
        ["date", "asset_class", "kind", "market", "event_id"]
    )


def top(upcoming):
    best = (
        upcoming[upcoming.turnover_multiple.notna()]
        .sort_values(
            ["turnover_multiple", "date", "asset_class", "event_id"], ascending=[False, True, True, True]
        )
        .head(10)
    )
    fields = FRONT + [
        "size_bucket",
        "type_reaction",
        "market_day_n",
        "type_day_n",
        "type_day_gross",
        "type_day_cost",
        "type_day_hit",
        "same_size_n",
        "same_size_gross",
        "same_size_cost",
        "market_size_n",
        "market_size_gross",
        "market_size_cost",
        "analog_note",
        "denominator_id",
        "turnover_source",
        "turnover_date",
        "expected",
        "date_basis",
        "unit_move",
        "programme_start",
        "programme_end",
        "programme_link",
    ]

    def encode(data):
        result = []
        for j, r in enumerate(data.to_dict(orient="records"), 1):
            item = {"rank": j}
            for field in fields:
                v = r.get(field)
                item[field] = v if pd.notna(v) and v != "" else NA
            result.append(item)
        return result

    assert len(best) == 10
    doc = {
        "as_of": p.CUTOFF,
        "from": START,
        "through": STOP,
        "ranking": "Ten largest measured rows. Gross caps and unlock eligibility can exceed daily volume. "
        "Not estimates of daily execution. Related stages can repeat. See programme_link and link_id.",
        "flows": encode(best),
    }
    (OUT / "today.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def rankings(t, e):
    """Select the window from the fit only. Require the peer result at the identical horizon for FX."""
    tests = t[
        t.window.isin(CORE) & t.scope.isin(["type", "threshold"]) & t.measure.eq("direction")
    ].copy()
    train = tests[tests.fit_choice]
    choices = train[train.scope == "type"].copy()
    by_type = ["asset_class", "flow", "lens"]
    rule = t.scope.eq("threshold") & t.window.isin(CORE) & t.measure.eq("direction") & t.fit_choice
    filtered = t[rule].sort_values("fit_score", ascending=False).drop_duplicates(by_type)
    # One pre-holdout size alternative, even if ex-post another proved more rewarding.
    stages = filtered[
        by_type + ["condition", "window", "fit_n", "hold_n", "gross", "net", "cost", "grade", "q"]
    ]
    stages = stages.rename(columns={k: "size_" + k for k in stages if k not in by_type})
    keys = ["asset_class", "flow", "lens", "window", "condition"]
    peer = tests[tests.lens.isin(["peer", "ref_peer", "relative", "spread"])].copy()
    peer["lens"] = peer.lens.map(
        {"peer": "usd", "ref_peer": "reference", "relative": "local", "spread": "local"}
    )
    peer = peer[keys + ["n", "grade", "net", "hit", "q"]].rename(
        columns={k: "companion_" + k for k in ("n", "grade", "net", "hit", "q")}
    )
    assert not peer.duplicated(keys).any()
    choices = choices.merge(peer, on=keys, how="left", validate="many_to_one")
    choices = choices.merge(stages, on=by_type, how="left", validate="many_to_one")
    # Calendar-only types have no fit choice. Always retain their day description where available.
    stubs = (
        e[["asset_class", "kind", "main_lens"]]
        .drop_duplicates()
        .rename(columns={"kind": "flow", "main_lens": "lens"})
    )
    missing = stubs.merge(choices[by_type], how="left", on=by_type, indicator=True)
    miss = missing[missing._merge.eq("left_only")][by_type]
    # Prefer a signed description. When a date is inherently unsigned, give
    # the already tabled absolute change, e.g. on option and futures expiries.
    day = t[t.window.eq("day") & t.scope.eq("type")].sort_values("measure")
    day = day.drop_duplicates(by_type)
    fallback = miss.merge(day, on=by_type, how="left", validate="one_to_one")
    result = pd.concat([choices, fallback], ignore_index=True)
    result["fit_choice"] = result.fit_choice.eq(True)
    result["calendar_rows"] = result.set_index(["asset_class", "flow"]).index.map(
        e.groupby(["asset_class", "kind"]).size().to_dict()
    )
    result["grade"] = result.grade.fillna("C")
    result["appeal"] = result.appeal.fillna("The public calendar identifies dated events.")
    result["residual"] = result.residual.fillna("The dates remain in the unfiltered inventory.")
    result["break_point"] = result.break_point.fillna(
        "Fewer than three usable signed dates at the primary cut."
    )
    fx = result.asset_class.eq("fx") & result.lens.isin(["usd", "reference"])
    plain = result.grade.eq("A") & result.fit_choice & (~fx | result.companion_grade.eq("A"))
    condition = result.size_grade.eq("A") & result.fit_choice
    # At the selected threshold require the corresponding companion test as well.
    paired = set(
        (a.flow, a.lens, a.condition, a.window)
        for a in tests.itertuples()
        if a.grade == "A" and a.scope == "threshold"
    )
    for row in result[condition & fx].itertuples():
        comp = "peer" if row.lens == "usd" else "ref_peer"
        if (row.flow, comp, row.size_condition, row.size_window) not in paired:
            condition.loc[row.Index] = False
    result["conclusion"] = np.select(
        [~result.fit_choice, ~result.lens.isin(PRIMARY_LENSES), plain, condition],
        ["no fit, calendar only", "diagnostic", "works", "works only above a size"],
        default="does not clear",
    )
    result["entry"] = result.window.map({k: v[0] for k, v in WINDOWS.items()}).where(result.fit_choice)
    result["exit"] = result.window.map({k: v[1] for k, v in WINDOWS.items()}).where(result.fit_choice)
    order = ["works", "works only above a size", "does not clear", "no fit, calendar only", "diagnostic"]
    result = (
        result.assign(_rank=result.conclusion.map(order.index))
        .sort_values(["_rank", "fit_score", "asset_class", "flow"], ascending=[True, False, True, True])
        .drop(columns="_rank")
    )
    result = names(
        result,
        [
            "asset_class",
            "flow",
            "lens",
            "conclusion",
            "grade",
            "calendar_rows",
            "fit_choice",
            "entry",
            "exit",
            "unit",
            "gross",
            "cost",
            "net",
            "worst_net",
            "n",
            "fit_n",
            "fit_net",
            "hold_n",
            "hold_net",
            "hit",
            "matched",
            "q",
            "companion_grade",
            "size_condition",
            "size_grade",
        ],
    )
    result.to_csv(OUT / "ranking.csv", index=False, float_format="%.7g")
    return result


PRIMARY_LENSES = ["usd", "local"]


def coverage(d):
    # Coverage is published even for origins which contribute zero tested rows.
    sub = d.copy()
    sub["named_date"] = sub.known_date.ne("")
    sub["exact"] = sub.knowledge.eq("exact")
    sub["calendar_rule"] = sub.knowledge.eq("rule")
    sub["amount_disclosed"] = sub.amount.ne("")
    sub["share_disclosed"] = sub.foreign_share.notna()
    sub["sized"] = sub.turnover_multiple.notna()
    sub["observed"] = sub.day_z.notna()
    sub["big"] = sub.reaction.eq("moved")
    sub["no_move"] = sub.reaction.eq("did not move")
    sub["unresolved"] = sub.reaction.eq("too few cases")
    sub["early"] = sub.historical & sub.date.lt("2019")
    sub["later"] = sub.historical & sub.date.ge("2019")
    counts = [
        "upcoming",
        "historical",
        "early",
        "later",
        "named_date",
        "exact",
        "calendar_rule",
        "amount_disclosed",
        "share_disclosed",
        "sized",
        "day_test",
        "observed",
        "big",
        "no_move",
        "unresolved",
    ]
    group = sub.groupby(["asset_class", "family", "kind", "ccy"])
    summary = group[counts].sum().astype(int)
    summary.insert(0, "records", group.size())
    summary["day_clusters"] = (
        sub[sub.day_test].groupby(["asset_class", "family", "kind", "ccy"]).day_session.nunique()
    )
    summary.day_clusters = summary.day_clusters.fillna(0).astype(int)
    summary.reset_index().to_csv(OUT / "coverage.csv", index=False)


def receipts():
    names = ["fx", "rates", "shares", "equity", "commodity"]
    files = [CACHE / (k + "_receipts.csv") for k in names] + [
        WORK / (k + "_receipts.csv") for k in ["ledger", "turnover"]
    ]
    frames = [pd.read_csv(f, keep_default_na=False) for f in files]
    for name in (
        "anchors",
        "notices",
        "bond_events",
        "equity_events",
        "more_equities",
        "commodity_events",
        "rbnz",
        "expiry",
    ):
        f = WORK / (name + "_receipts.csv")
        if f.exists():
            frames.append(pd.read_csv(f, keep_default_na=False))
    r = pd.concat(frames).drop_duplicates(["url", "sha256"]).sort_values(["url", "sha256"])
    r.to_csv(OUT / "receipts.csv.gz", index=False, compression=ZIP)


def report():
    book = Panel.open()
    t = pd.read_parquet(SHEET / "tests.parquet")
    raw = records(book)
    e = attach_type(linked(raw), t)
    u = enrich_upcoming(book, e, t)
    top(u)
    write_csv(u, OUT / "upcoming.csv")
    write_csv(
        names(
            e.drop(
                columns=[
                    "row",
                    "public",
                    "repeat",
                    "historical",
                    "main_lens",
                    "unsigned",
                    "revised",
                    "may_restore",
                ]
            ),
            FRONT,
        ),
        OUT / "events.csv.gz",
    )
    e.to_parquet(SHEET / "inventory.parquet", index=False)
    u.to_parquet(SHEET / "calendar.parquet", index=False)
    coverage(e)
    rankings(t, e)
    diagnostics(book, e)
    receipts()
    t[t.scope.isin(["bucket", "curve", "threshold"])].to_csv(
        OUT / "size.csv", index=False, float_format="%.8g"
    )
    print("Calendar", len(u), "of", len(e), "rows", flush=True)


if __name__ == "__main__":
    report()
