"""Post-run release checks. Reads only committed evidence plus local study cache."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from design import (BREAK, CLASS, CLASSES, COST, DRAWS, END, HORIZONS, ITEM, LAST, MARKETS,
                    NAMES, ROOT, TABLES, TIMED, WORK)
from luck import grade


def main(final):
    p = pd.read_pickle(WORK / "panel.pkl")
    tests = pd.read_csv(ROOT / "tests.csv", keep_default_na=True)
    thin = pd.read_csv(ROOT / "thin.csv", low_memory=False)
    key = ["metric", "event", "index", "horizon", "denominator", "market"]
    assert not tests.duplicated(key).any()
    assert set(ITEM).issubset(tests.event), set(ITEM) - set(tests.event)
    assert set(tests.item) == set(range(1, 8))
    assert tests.groupby("item").horizon.nunique().eq(3).all()
    assert set(tests.market) == set(MARKETS) | {"ALL"}
    assert not tests[["n", "normal", "raised", "lift", "q", "grade"]].isna().any().any()
    for name, field in [("annual", "q"), ("global", "q_global")]:
        vals = tests["p_" + name]
        np.testing.assert_allclose(false_discovery_control(vals), tests[field], atol=1e-8)
        np.testing.assert_allclose(vals * (DRAWS+1), np.rint(vals * (DRAWS+1)), atol=2e-6)
        assert tests[name + "_paired_draws"].between(0, DRAWS).all()
    np.testing.assert_allclose(tests.raised - tests.normal, tests.lift, atol=1e-5)
    np.testing.assert_allclose(tests.global_shift0, tests.lift, atol=1e-6)
    assert tests.n.eq(tests.early_n + tests.late_n).all()
    assert tests.loc[tests.n < 10, "grade"].isin(["C", "D"]).all()
    assert tests.loc[tests.grade.isin(["C", "D"]),
                     ["what_looked_good", "what_broke", "what_remains"]].notna().all().all()
    assert tests.grade.equals(pd.Series([grade(r)[0] for r in tests.itertuples()]))
    assert all("no_" + c in tests for c in CLASSES)
    assert thin.n.between(3, 9).all()
    assert thin.chance_two_sided_iid.between(0, 1).all()
    assert thin.signed_path_z.notna().all()
    assert not thin.duplicated(key + ["period", "date"]).any()
    counts = thin.groupby(key + ["period"], dropna=False).size().reset_index(name="count")
    counts = counts.merge(thin[key + ["period", "n"]].drop_duplicates(),
                          on=key + ["period"], validate="one_to_one")
    assert counts["count"].eq(counts.n).all()
    for period, col in [("all", "n"), ("early", "early_n"), ("late", "late_n")]:
        cells = tests.loc[(tests.market != "ALL") & tests[col].between(3, 9), key + [col]]
        a = cells.merge(counts.loc[counts.period == period, key + ["count"]], on=key,
                        how="left", validate="one_to_one")
        assert a[col].eq(a["count"]).all()
    assert len(p.market.unique()) == 56 and p.date.max() <= END
    assert p.cut_utc.max() <= LAST and not (p.state_known > p.cut_utc).any()
    fx = p[p["class"] == "FX"]
    assert fx.clock.eq("17:00").all() and fx.zone.eq("America/New_York").all()
    assert not p.duplicated(["market", "date"]).any()
    for h in HORIZONS:
        resolved = p[p[f"hit{h}"].notna()]
        assert (resolved[f"resolved{h}"] <= LAST).all()
        assert ((resolved.year < BREAK) == (resolved[f"end{h}"].dt.year < BREAK)).all()
        path = resolved[[f"zplus{i}" for i in range(1, h+1)]]
        assert path.notna().all().all()
        assert (path.abs().max(axis=1) >= 2).eq(resolved[f"hit{h}"]).all()
        for m in MARKETS:
            assert len(resolved[resolved.market == m])
    forecasts = json.loads((ROOT / "today.json").read_text())
    current = forecasts["markets"]
    assert len(current) == len(MARKETS) == len(set(t["market"] for t in current))
    assert forecasts["as_of"] == "2026-12-24"
    assert all(0 < t["normal"] < 1 and 0 < t["probability"] < 1 and t["reason"] and
               isinstance(t["holiday_thinned"], bool) and t["last_price_known_utc"] <= t["close_utc"]
               and len(t["target_sessions"]) == 5 and t["target_sessions"][0] > t["close"]
               for t in current)
    assert all(a["probability"] >= b["probability"] for a, b in zip(current, current[1:]))
    fits = pd.read_csv(TABLES / "fits.csv")
    assert (pd.to_datetime(fits.last_label_known).dt.year < fits.year).all()
    loss = pd.read_csv(TABLES / "brier.csv")
    bins = pd.read_csv(TABLES / "calibration.csv")
    cols = ["sample", "horizon", "period", "block"]
    compare = bins.groupby(cols)[["observations", "mass"]].sum().join(
        loss.set_index(cols)[["observations", "dates"]], rsuffix="_total")
    assert compare.observations.eq(compare.observations_total).all()
    np.testing.assert_allclose(compare.mass, compare.dates, rtol=1e-7)
    assert set(loss[loss["sample"] == "all"].block) == {"normal", *NAMES}
    pricing = pd.read_csv(TABLES / "implied.csv")
    assert not pricing.duplicated(["market", "index", "event", "horizon", "period"]).any()
    assert pricing.cost_reference.notna().all()
    assert (pricing.round_trip_bp == pricing.market.map(COST)).all()
    np.testing.assert_allclose(pricing.mean_net_bp + pricing.mean_short_bp,
                               -2*pricing.total_cost_bp, atol=2e-5)
    np.testing.assert_allclose(pricing.avg_abs_bp-pricing.implied_abs_bp-pricing.total_cost_bp,
                               pricing.mean_net_bp, atol=2e-5)
    assert pricing[pricing["index"] == "VIX1D"].cut.eq("post-close only").all()
    assert (pricing[pricing.cut == "strict"].iv_median_age_hours >= 0).all()
    ranks = pd.read_csv(TABLES / "by_market.csv")
    assert len(ranks) == len(MARKETS) * 3 * 3
    assert ranks.groupby(["horizon", "market"]).size().eq(3).all()
    winners = ranks[ranks.selection == "market through 2018"]
    assert winners.early_n.ge(20).all() and winners.early_lift.gt(0).all()
    names = pd.read_csv(TABLES / "by_event.csv")
    assert set(names.event) == set(TIMED)
    assert names["rank"].dropna().between(1, 5).all()
    assert len(list((ROOT / "charts").glob("*.png"))) == 3
    for csv in [*ROOT.glob("*.csv"), *TABLES.glob("*.csv*")]:
        hdr = set(pd.read_csv(csv, nrows=0))
        forbidden = {"open", "high", "low", "close", "price", "settle", "settlement",
                     "raw_price", "spot", "iv", "move", "net"}
        assert not (hdr & forbidden), (csv, hdr & forbidden)
    if final:
        for name in ["prior_research.csv", "tests.csv", "thin.csv", "completeness.md",
                     "frozen.md", "today.json", "codex_research.json", "verdict.md"]:
            assert (ROOT / name).stat().st_size > 10
        report = (ROOT / "verdict.md").read_text()
        assert len(report.splitlines()) <= 200
        assert all(x.strip() for x in report.splitlines()[:5])
        assert "Pending" not in (ROOT / "prior_research.csv").read_text()
        for item in current[:10] + current[-10:]:
            assert item["market"] in report
        obj = json.loads((ROOT / "codex_research.json").read_text())
        assert set(obj) == {"topic", "headline", "n", "base_rate", "caveat", "assets",
                            "as_of", "grade", "why_rejected"}
        assert obj["grade"] in "ABCD" and 0 <= obj["base_rate"] <= 1 and obj["n"] > 0
        for md in ROOT.glob("*.md"):
            for path in re.findall(r"\]\(([^)]+)\)", md.read_text()):
                if path.startswith(("https://", "http://", "#")):
                    continue
                assert (ROOT / path.split("#")[0]).exists(), (md, path)
    print(f"Validated {len(p):,} starts, {len(tests):,} contrasts, {len(thin):,} thin rows,"
          f" {len(pricing):,} pricing summaries and {len(current)} forecasts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", action="store_true")
    main(parser.parse_args().final)
