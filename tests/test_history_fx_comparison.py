"""FX spot badges must be contemporaneous. The receipt still audits every overlap."""
from datetime import date, timedelta

import pytest

from history import catalog
from history.engine import compare, merge, normal

END = "2026-12-11"
PRIOR = "2026-12-10"
SPECS = {row["id"]: row for row in catalog.universe()}


def row(day, gap_bp=0):
    # Synthetic close. The sign and magnitude of the relative gap are the test input.
    return [day, None, None, None, 100 * (1 + gap_bp / 10000)]


def snapshot(symbol, primary, secondary, end=END):
    return merge(SPECS[symbol], None, dict(primary=primary, secondary=secondary), end, full=True)


def test_old_breach_no_current_badge_and_no_price_replacement():
    item, data, audit = snapshot("AUDCAD", [row(PRIOR), row(END)], [row(PRIOR, 12), row(END, 8)])
    assert item["status"] == "ok" and item["checked"] == SPECS["AUDCAD"]["second"]
    assert data["c"] == [row(PRIOR)[-1], row(END)[-1]]
    assert audit["overlap"] == 2 and audit["mismatches"] == 1
    assert audit["dates"] == [PRIOR]
    assert audit["same_cut"] and audit["current_overlap"] == 1 and audit["current_mismatches"] == 0


@pytest.mark.parametrize("symbol", ["AUDCAD", "EURTWD"])
@pytest.mark.parametrize("bp", [10, -10, 10.001, -10.001])
def test_same_cut_bid_or_cross_keeps_ten_bp_threshold(symbol, bp):
    item, data, audit = snapshot(symbol, [row(END)], [row(END, bp)])
    expected = abs(bp) > 10
    assert item["status"] == ("mismatch" if expected else "ok")
    assert item["checked"] and audit["current_mismatches"] == audit["mismatches"] == int(expected)
    assert audit["tolerance"] == .001 and data["c"] == [row(END)[-1]]


@pytest.mark.parametrize("symbol", ["AUDINR", "EURHUF", "USDCLP", "USDPEN"])
def test_reference_fixing_is_diagnostic_even_with_same_date(symbol):
    item, _, audit = snapshot(symbol, [row(END)], [row(END, 24)])
    assert not item["checked"] and item["status"] == "ok"
    assert not audit["same_cut"] and audit["current_overlap"] == audit["current_mismatches"] == 0
    assert audit["mismatches"] == 1 and audit["dates"] == [END] and audit["convention"]


@pytest.mark.parametrize("stale", ["primary", "secondary", "both"])
def test_no_check_claim_if_either_observation_is_stale(stale):
    p = [row(PRIOR)] + ([row(END)] if stale == "secondary" else [])
    s = [row(PRIOR, 16)] + ([row(END, 16)] if stale == "primary" else [])
    item, _, audit = snapshot("AUDCAD", p, s)
    assert item["status"] == "ok" and not item["checked"]
    assert audit["same_cut"] and audit["current_date"] == END and audit["current_overlap"] == 0
    assert audit["mismatches"] == 1 and audit["current_mismatches"] == 0


def test_append_revising_old_breach_preserves_raw_receipt_and_current_result():
    dates = sorted((date.fromisoformat(END)-timedelta(days=n)).isoformat() for n in range(42))
    spec = SPECS["AUDCAD"]
    before = dict(primary=[row(d) for d in dates[:-1]], secondary=[row(d, 20) for d in dates[:-1]])
    old, shard, _ = merge(spec, None, before, dates[-2], full=True)
    batch = dict(primary=[*before["primary"], row(END)], secondary=[*before["secondary"], row(END)])
    item, updated, audit = merge(spec, shard, batch, END, prior_meta=old)
    assert old["status"] == "mismatch" and item["status"] == "ok"
    assert audit["mismatches"] == 41 and audit["dates"] == dates[-31:-1]
    assert updated["c"][:-1] == shard["c"] and audit["current_mismatches"] == 0
    raw = compare(spec, normal(batch["primary"], END), normal(batch["secondary"], END))
    assert all(audit[k] == v for k, v in raw.items())


def test_fx_index_is_outside_spot_rule():
    item, _, audit = snapshot("DXY", [row(PRIOR), row(END)], [row(PRIOR, 11), row(END)])
    assert item["status"] == "mismatch" and audit["mismatches"] == 1
    assert "current_mismatches" not in audit
