"""Independent accounting identities for a completed C54 export. No raw files required."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from .design import (
    CAL,
    COST,
    DRAWS,
    END,
    FDR,
    LIVE_FROM,
    OUT,
    PRIMARY,
    TARGETS,
)
from .notices import load_rules

pytestmark = pytest.mark.skipif(
    not (OUT / "tests.csv").exists(),
    reason="Run the study to check the exported tables",
)


@pytest.fixture(scope="module")
def export():
    return load_rules(), pd.read_csv(OUT / "cases.csv"), pd.read_csv(OUT / "tests.csv")


def test_direction_selection_and_sample(export):
    rules, cases, tests = export
    incl = rules.loc[rules.screen.eq("included")]
    assert incl.local_direction.ne("unclear").all()
    assert incl.groupby(["ccy", "session"]).local_direction.nunique().max() == 1
    selected = set("|".join(cases.rule_ids.unique()).split("|"))
    assert selected == set(incl.loc[incl.session.le(str(END.date())), "rule_id"])
    assert cases.pair.isin(TARGETS).all()
    assert not cases.duplicated(["book", "pair", "session", "metric"]).any()
    assert not cases.loc[cases.book.eq("ny17") & cases.pair.eq("CNY"), "pool"].any()
    assert not cases.loc[cases.book.eq("reference"), "pair"].eq("CNH").any()
    assert (cases.through < cases.session).all()
    assert cases.end.dropna().le(str(END.date())).all()
    assert tests.test.is_unique and cases.net.notna().equals(
        cases.coverage.eq("measured")
    )


def test_costs_scales_and_no_future_controls(export):
    rules, cases, _ = export
    ok = cases.loc[cases.net.notna()]
    score = ok.loc[ok.unit.eq("bp")]
    np.testing.assert_allclose(score.raw_bp * score.sign, score.gross, atol=1.1e-6)
    np.testing.assert_allclose(score.gross - score.cost_bp, score.net, atol=1.6e-6)
    np.testing.assert_allclose(ok.net - ok.control_net, ok.excess, atol=1.6e-6)
    norm = score.loc[score.normal_bp.notna()]
    np.testing.assert_allclose(
        norm.z, norm.gross / norm.normal_bp, rtol=1e-6, atol=1e-6
    )
    scaled = score.loc[score.paired_net_z.notna()]
    np.testing.assert_allclose(
        scaled.paired_net_z - scaled.control_net_z, scaled.excess_z, atol=1.6e-6
    )
    assert (scaled.control_z_n <= scaled.control_n).all()
    vol = ok.loc[ok.unit.eq("vol pts")]
    np.testing.assert_allclose(vol.pre_vol - vol.post_vol, vol.net, atol=1.6e-6)
    for r in score.itertuples():
        amount = COST[r.pair]
        if r.metric.startswith("basket"):
            basket = r.peers.split("|")
            assert len(basket) == r.peer_n >= 2 and r.pair not in basket
            assert not (r.pair == "CNY" and "CNH" in basket)
            amount += np.mean([COST[p] for p in basket])
        assert abs(amount - r.cost_bp) < 1e-6
    news = {
        k: CAL.get_indexer(pd.to_datetime(g.session.unique()))
        for k, g in rules.groupby("ccy")
    }
    nums = {str(x.date()): i for i, x in enumerate(CAL)}
    for r in ok.loc[ok.control_n.gt(0)].itertuples():
        controls = [nums[v] for v in r.controls.split("|")]
        assert r.control_n == len(controls) <= 10
        assert all(64 <= nums[r.session] - d <= 756 for d in controls)
        assert (np.diff(controls) <= -21).all()
        assert np.min(np.abs(np.subtract.outer(news[r.ccy], controls))) > 20


def test_date_vote_and_randomisation(export):
    _, cases, tests = export
    p = tests.loc[tests.primary.eq(1)]
    assert len(p) == 9 * len(PRIMARY)
    assert tests.draws.eq(DRAWS).all()
    assert tests.p_ge.between(1 / (DRAWS + 1) - 1e-6, 1).all()
    assert tests.q_used.add(1e-6).ge(tests.p_ge).all()
    assert p.q_two_sided.add(1e-6).ge(p.p_two_sided).all()
    np.testing.assert_allclose(
        tests.p_two_sided,
        (2 * tests[["p_ge", "p_le"]].min(axis=1)).clip(upper=1),
        atol=1.6e-6,
    )
    assert tests.loc[tests.passes, "q_used"].le(FDR + 1e-6).all()
    assert tests.loc[tests.grade.eq("A"), ["passes", "beats", "holds"]].all().all()
    assert (
        tests.loc[
            tests.grade.isin(["C", "D"]),
            ["what_looked_good", "what_broke_it", "what_still_speaks_for_it"],
        ]
        .notna()
        .all()
        .all()
    )
    sample = cases.loc[cases.book.eq("ny17") & cases.pool & cases.net.notna()]
    expanded = sample.assign(group=sample.groups.str.split("|", regex=False)).explode(
        "group"
    )
    for period in ("all", "early", "late"):
        prefix = "" if period == "all" else period + "_"
        q = expanded if period == "all" else expanded.loc[expanded.period.eq(period)]
        bydate = q.groupby(["group", "metric", "session"]).net.mean()
        sums = bydate.groupby(level=[0, 1]).agg(["count", "mean"])
        x = p.set_index(["group", "metric"]).join(sums)
        assert (x[prefix + "n"] == x["count"].fillna(0)).all()
        np.testing.assert_allclose(
            x[prefix + "net"], x["mean"], atol=1.1e-6, equal_nan=True
        )


def test_thin_coverage(export):
    _, _, tests = export
    single = tests.loc[tests.universe.ne("pool")].set_index("test")
    thin = pd.read_csv(OUT / "thin.csv")
    assert thin.n.between(3, 9).all() and thin.session.notna().all()
    assert thin[["net", "p_ge", "p_le", "valid_shifts"]].notna().all().all()
    for k in ("all", "early", "late"):
        prefix = "" if k == "all" else k + "_"
        n = single[prefix + "n"]
        order = n.loc[n.between(3, 9)].sort_index()
        x = thin.loc[thin.period.eq(k)].groupby("test").session.nunique().sort_index()
        assert order.to_dict() == x.to_dict()


def test_current_inventory_and_receipts(export):
    rules, _, _ = export
    live = json.loads((OUT / "today.json").read_text())
    recent = rules.loc[rules.news_date.ge(LIVE_FROM)]
    all_items = live["active"] + live["other_recent"]
    assert sorted(r["rule_id"] for r in all_items) == sorted(recent.rule_id)
    for r in live["active"]:
        assert r["status"] == "active"
        for panel in r["panels"]:
            for item in panel.get("past", {}).get("details", []):
                assert item["exit"] <= panel["guard_through"] < panel["news_session"]
                assert (
                    CAL.get_loc(item["exit"]) - CAL.get_loc(item["date"])
                    == panel["completed_after_news"]
                )
    receipts = pd.read_csv(OUT / "sources.csv")
    assert receipts.file.is_unique
    assert receipts.sha256.str.fullmatch("[a-f0-9]{64}").all()
    assert receipts.url.str.startswith("https://").all()
    for path in OUT.glob("*.csv"):
        columns = pd.read_csv(path, nrows=0).columns
        assert not {
            "open",
            "high",
            "low",
            "close",
            "price",
            "spot",
            "volume",
            "iv",
        }.intersection(columns)
