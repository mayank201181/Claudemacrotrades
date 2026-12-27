"""Post-run reporting and reconciliation. No hypothesis, feature or grade is chosen here."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from . import acquire, archive
from .design import END, HOME, OUT, PRIMARY, WINDOWS, frame
from .features import read_terms

EVIDENCE = OUT / "evidence"
CHECK = HOME / "check"


def table(name):
    return pd.read_csv(OUT / f"{name}.csv", low_memory=False)


def official_coverage():
    """Reconcile the four primary windows to the announcement list one row at a time."""
    periods = table("stages")
    w = periods[periods["sample"].eq("scheduled") & periods.stage.isin(WINDOWS)].copy()
    w["outcome"] = w.reason.fillna("included")
    for mask, why in [
        (w.news_in_flow, "news in flow"),
        (w["first"] < w.news_ny, "before news"),
        (w.period.eq("crosses"), "crosses split"),
    ]:
        w.loc[mask & w.outcome.eq("included"), "outcome"] = why
    included = w[w.outcome.eq("included")]
    keys = ["id", "book", "stage", "first", "last"]
    events = table("events")
    observed = events[~events.test.str.startswith("NO.")]
    assert not w.duplicated(["id", "book", "stage"]).any()
    assert set(map(tuple, included[keys].values)) == set(map(tuple, observed[keys].values))
    groups = ["currency", "book", "stage"]
    counts = w.groupby(groups + ["outcome"]).size().unstack("outcome", fill_value=0)
    counts.insert(0, "announcements", counts.sum(axis=1))
    counts.insert(
        1, "included_dates", included.groupby(groups)["first"].nunique().reindex(counts.index, fill_value=0)
    )
    counts.columns = counts.columns.str.replace(" ", "_")
    counts.reset_index().to_csv(OUT / "stage_coverage.csv", index=False)
    return events


def check_design(events):
    """Check clock boundaries, all match sets and the list of thin cells against the saved outputs."""
    s = table("tests")
    for key in PRIMARY:
        rows = events[events.test.eq(key.removeprefix("exNO_"))]
        if key.startswith("exNO_"):
            rows = rows[rows.currency.ne("NOK")]
        for item in s[s.test.eq(key)].itertuples():
            group = rows if item.period == "all" else rows[rows.period.eq(item.period)]
            values = group.groupby("first")[["gross_bp", "net_bp"]].mean()
            assert (len(values), len(group)) == (item.n, item.tickets)
            assert (values.gross_bp.gt(0).sum(), values.net_bp.gt(0).sum()) == (item.right, item.beats_cost)
            np.testing.assert_allclose(values.net_bp.mean(), item.mean_net_bp, atol=0.0001)
    controls = table("controls").sort_values(["test", "id", "first"])
    groups = controls.groupby(["test", "id"])
    assert groups.size().between(3, 5).all()
    assert controls["last"].lt(controls.known_before).all()
    prior_end = groups["last"].shift()
    assert (prior_end.isna() | (prior_end < controls["first"])).all()
    news = table("programmes").set_index("id")
    no = (
        controls[controls.currency.eq("NOK")]
        if "currency" in controls
        else controls[controls.comparator.notna()]
    )
    assert no.comparator.map(news.delta_nok_m).eq(0).all()
    assert no.comparator.map(news.release_class).eq("monthly").all()
    assert no["last"].lt(no.id.map(news.news_ny)).all()
    mean_controls = groups.net_bp.mean().rename("computed")
    paired = events[events.matches.gt(0)].set_index(["test", "id"])
    assert set(mean_controls.index) == set(paired.index)
    np.testing.assert_allclose(mean_controls.loc[paired.index], paired.control_net_bp, atol=0.0005)
    keys = ["group", "currency", "book", "stage", "split"]
    thin = table("thin")
    markets = table("markets")
    cells = markets[markets.n.between(3, 9)].set_index(keys)
    assert set(cells.index) == set(thin.groupby(keys).groups)
    np.testing.assert_array_equal(cells.n, thin.groupby(keys)["first"].nunique().loc[cells.index])
    assert thin.p.between(1 / 2001, 1).all() and thin.coin_p.between(0, 1).all()
    positions = table("features")
    assert positions["through"].lt(positions.news_ny).all()
    observed = positions[positions.cot_released.notna()]
    cutoff = pd.to_datetime(observed.through + " 17:00").dt.tz_localize("America/New_York")
    assert (pd.to_datetime(observed.cot_released, utc=True) < cutoff).all()
    print(f"{len(controls)} matched paths and {len(cells)} thin cells checked")
    return s


def dated_cases(events, tests):
    """Expose pooled thin windows, their shift p from tests.csv and the two grade-B cells."""
    records = []
    for result in tests.itertuples():
        if not (3 <= result.n <= 9 or result.grade == "B"):
            continue
        sub = events[events.test.eq(result.test.removeprefix("exNO_"))]
        if result.test.startswith("exNO_"):
            sub = sub[sub.currency.ne("NOK")]
        if result.period != "all":
            sub = sub[sub.period.eq(result.period)]
        for r in sub.itertuples():
            records.append(
                dict(
                    test=result.test,
                    split=result.period,
                    n=result.n,
                    right=result.right,
                    beats_cost=result.beats_cost,
                    p=result.p,
                    q=result.q,
                    coin_p=binomtest(result.right, result.n, 0.5, alternative="greater").pvalue,
                    id=r.id,
                    currency=r.currency,
                    news_ny=r.news_ny,
                    first=r.first,
                    last=r.last,
                    sign=r.sign,
                    n_days=r.n_days,
                    gross_bp=r.gross_bp,
                    z=r.z,
                    cost_bp=r.cost_bp,
                    net_bp=r.net_bp,
                    net_z=r.net_z,
                    worst_bp=r.worst_bp,
                    worst_date=r.worst_date,
                    control_net_bp=r.control_net_bp,
                    excess_bp=r.excess_bp,
                )
            )
    pd.DataFrame(records).sort_values(["test", "split", "first", "id"]).to_csv(
        OUT / "cases.csv", index=False, float_format="%.7g"
    )


def check_quotes():
    """Independent vendor/side check of the year-end move. No change to any dated return."""
    fx, _ = acquire.loaders()
    rx = fx.Receipts(True)
    yahoo = {leg: fx.yahoo(rx, leg).close for leg in ("EUR", "NOK", "SEK")}
    direct = {}
    for pair in ("EURSEK", "EURNOK"):
        bid = acquire.duka_history(fx, rx, pair)
        ask = acquire.duka_history(fx, rx, pair, "ASK")
        bid, ask = bid.align(ask, join="inner")
        direct[pair] = (0.5 * (bid + ask)).where(ask > bid)
        direct[pair + "_spread"] = (10000 * np.log(ask / bid)).where(ask > bid)
    yh = {
        "EURSEK": yahoo["EUR"] * yahoo["SEK"],
        "USDSEK": yahoo["SEK"],
        "NOKSEK": yahoo["SEK"] / yahoo["NOK"],
    }
    mids = {"EURSEK": direct["EURSEK"], "NOKSEK": direct["EURSEK"] / direct["EURNOK"]}
    out = []
    for r in table("current").itertuples():
        if r.stage not in {"news", "after_close", "inclusive"}:
            continue

        def bp(series):
            return 10000 * np.log(series.get(r.last, np.nan) / series.get(r.base, np.nan))

        out.append(
            dict(
                stage=r.stage,
                pair=r.pair,
                base=r.base,
                last=r.last,
                primary_bp=r.quoted_pair_bp,
                yahoo_active_17ny_bp=bp(yh[r.pair]),
                dukascopy_eur_crosses_mid_bp=bp(mids[r.pair]) if r.pair in mids else np.nan,
                eursek_end_spread_bp=direct["EURSEK_spread"].get(r.last, np.nan),
                eurnok_end_spread_bp=direct["EURNOK_spread"].get(r.last, np.nan),
            )
        )
    pd.DataFrame(out).to_csv(OUT / "current_audit.csv", index=False, float_format="%.7g")


def run_independent():
    """Re-create the agent's isolated inputs, then run its original standalone program."""
    CHECK.mkdir(exist_ok=True, parents=True)
    terms = read_terms()
    f = CHECK / "announcements.csv"
    with f.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(terms[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(terms)
    assert hashlib.sha256(f.read_bytes()).hexdigest() == (EVIDENCE / "list.sha256").read_text().split()[0]
    for src, dest in [
        ("frozen.md", "design.md"),
        ("costs.csv", "assumptions.csv"),
        ("evidence/norway_input.csv", "bank.csv"),
        ("evidence/norway_notes.md", "norway.md"),
    ]:
        shutil.copyfile(OUT / src, CHECK / dest)
    subprocess.run([sys.executable, str(EVIDENCE / "independent.py")], cwd=CHECK, check=True)
    # Compare observations by ID and window, never in input order.
    other = pd.read_csv(CHECK / "independent_events.csv")
    other = other[other.issue.isna() & other.test.isin(["NO.news", "NO.month", "exNO_basket.first20"])]
    main = table("events")
    main = main[
        main.test.isin(["NO.news", "NO.month"]) | (main.test.eq("basket.first20") & main.currency.ne("NOK"))
    ].copy()
    main["test"] = main.test.replace({"basket.first20": "exNO_basket.first20"})
    keys = ["test", "id", "first", "last"]
    a, b = (x.set_index(keys).sort_index() for x in (main, other))
    assert a.index.equals(b.index)
    for field in ("gross_bp", "net_bp", "normal_bp"):
        np.testing.assert_allclose(a[field], b[field], rtol=6e-7, atol=1e-5)
    all_controls = table("controls")
    expected = all_controls[all_controls.test.eq("NO.news")]
    pairs = pd.read_csv(CHECK / "independent_control_pairs.csv").rename(
        columns={"control_id": "comparator", "control_date": "first"}
    )
    keys = ["id", "comparator", "first"]
    a, b = (x.set_index(keys).sort_index() for x in (expected, pairs))
    assert a.index.equals(b.index)
    np.testing.assert_allclose(a.net_bp, b.control_net_bp, rtol=6e-7, atol=1e-5)
    assert (CHECK / "independent_summary.csv").read_bytes() == (
        EVIDENCE / "independent_summary.csv"
    ).read_bytes()
    print(f"{len(other)} non-singleton event paths and {len(b)} individual NO.news controls reconciled")


def reconcile():
    tests = table("tests").query("period == 'all'").set_index("test")
    live = table("current").query("stage == 'after_close' and pair == 'EURSEK'").iloc[0]
    se = table("sweden").query("stage == 'full_execution' and book == 'EUR'").iloc[0]
    record = {
        "EURSEK.2026": live.quoted_pair_bp,
        "SEKvsEUR.2023": se.gross_bp,
        **{k: tests.at[k, "mean_net_bp"] for k in ("NO.news", "NO.month", "exNO_basket.first20")},
        "NO.news.matched_excess": tests.at["NO.news", "excess_bp"],
    }
    raw = pd.read_csv(EVIDENCE / "independent_summary.csv").set_index("test")
    assert set(raw.index) == set(record)
    result = pd.DataFrame(dict(saved_bp=pd.Series(record), blind_bp=raw.mean_bp))
    result["saved_minus_blind_bp"] = result.saved_bp - result.blind_bp
    assert result.saved_minus_blind_bp.abs().max() < 0.00005
    return result


def inventory(events):
    """Reader's index only. Copy the most recent evidence and paths as a unit, never mix vintages."""

    def rows(name):
        with (OUT / f"{name}.csv").open() as handle:
            return list(csv.DictReader(handle))

    original = {r["id"]: r for r in rows("programmes")}
    archived = {r["id"]: r for r in rows("archive_programmes")}
    pinned = archive.read_notices(read_terms())
    assert {r["id"] for r in pinned} == archived.keys()
    for source in pinned:
        assert all(archived[source["id"]][k] == v for k, v in source.items())
    assert {k for k, r in original.items() if r["archive_source"]} == original.keys() & archived.keys()
    for key in original.keys() & archived.keys():
        assert all(original[key]["archive_" + k] == archived[key][k] for k in archive.LINK_FIELDS)
    evidence = original | archived
    tests = events.groupby("id").test.agg("|".join).to_dict()
    fields = (
        "id currency kind sign sample news hour zone news_ny start plan_end end "
        "total pace prior_bis prior_pct same_year_pct news_year_pct"
    ).split()
    references = (
        "authority motive expected stopped_early start_status time_basis original source sentence notes"
    )
    output = {}
    for key, r in evidence.items():
        vintage = (
            "revisited" if key in archived and key in original else "added" if key in archived else "frozen"
        )
        output[key] = dict(
            vintage=vintage,
            **{k: r[k] for k in fields},
            frozen_sample=original.get(key, {}).get("sample", ""),
            frozen_tests=tests.get(key, ""),
        )
    for name, late in [("stages", False), ("archive_stages", True)]:
        for v in rows(name):
            key, stage, book = v["id"], v["stage"], v["book"]
            if stage not in WINDOWS or late != (key in archived):
                continue
            row = output[key]
            assert v["news_ny"] == row["news_ny"] and v["sign"] == row["sign"]
            if stage == "news":
                row[book + "_cost_bp"] = v["cost_bp"]
                if book == "main":
                    row["main_pair"] = v["pair"]
            if book == "main" and stage == "first20":
                row["news_in_flow"] = v["news_in_flow"]
            for field in ("gross_bp", "net_bp", "z", "worst_bp", "reason"):
                col = f"{stage}_{book}_{field}"
                assert col not in row
                row[col] = v[field]
    for key, row in output.items():
        assert sum(k.endswith("_gross_bp") for k in row) == 2 * len(WINDOWS)
        row.update({k: evidence[key][k] for k in references.split()})
    frame("inventory", sorted(output.values(), key=lambda r: (r["currency"], r["news"], r["id"])))


def catalogue(events, tests):
    """Use the 17-date grade-B comparison. The baseline is the control mean hit rate by date."""
    r = tests[tests.test.eq("exNO_basket.first20") & tests.period.eq("all")].iloc[0]
    sub = events[(events.test == "basket.first20") & events.currency.ne("NOK")]
    controls = sub.groupby("first").control_net_bp.mean()
    assert controls.notna().all() and len(controls) == r.n
    assert sub.n_days.eq(20).all() and sub.matches.eq(5).all()
    meta = dict(
        topic="C51 | When do currencies respond to announced official FX programmes?",
        headline=(
            f"Outside Norway, currencies moved with official demand against peers on {r.right} of {r.n} starts, "
            f"averaging {r.mean_net_bp:+.0f} bp after costs over the first 20 sessions. "
            "None of the 18 timing tests cleared the 10% false-discovery cut."
        ),
        n=int(r.n),
        base_rate=float(controls.gt(0).mean()),
        caveat=(
            f"Grade {r.grade} applies to this window only. {r.beats_cost} of {r.n} dates covered costs. "
            f"The mean of five earlier matched outcomes covered costs on {controls.gt(0).sum()} of the same {r.n} dates. "
            "The evidence is limited to four currencies and three later dates."
        ),
        assets=["FX"],
        as_of=str(END.date()),
        grade=r.grade,
        why_rejected=(
            f"Adjusted p was {r.q:.3f}. Removing the two strongest years, both Swedish starts, "
            "left a slightly negative score after scaling by volatility and duration. No grade A."
        ),
    )
    (OUT / "codex_research.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw", action="store_true", help="Rebuild blind estimates and verify current quotes offline."
    )
    args = parser.parse_args()
    if args.raw:
        run_independent()
        check_quotes()
    events = official_coverage()
    tests = check_design(events)
    dated_cases(events, tests)
    inventory(events)
    print(reconcile().to_string())
    catalogue(events, tests)


if __name__ == "__main__":
    main()
