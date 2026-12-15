"""Attention scanner (15 Dec 2026): signal rules, legs/correl split, balanced shortlist, publication schema."""
import json

from hybrid import attention, audit_dependence as dep


def cell(n, a, c, j, eff=20.0, rho=0.1, **kw):
    base = dict(n=n, a=a, c=c, j=j, effJ=eff, effC=eff, rho=rho, stale=0, jointlo=None, jointhi=None,
                exclo=None, exchi=None, side=1, move=1.0, end=20801)
    base.update(kw)
    return base


def test_joint_surge_splits_into_legs_and_correl():
    full = cell(1000, 300, 300, 90)                       # joint 9%, independent 9%, excess 0
    recent = cell(200, 160, 160, 130, jointlo=.25, jointhi=.6, exclo=-.1, exchi=.2)
    r = attention.evaluate("A", 1, "B", 0, full, recent)
    assert r["signal"] == "joint_surge"
    assert abs(r["dj"] - (r["dleg"] + r["dex"])) < 1e-6   # joint change = legs + correl
    assert 0 <= r["score"] <= 100


def test_correl_sign_flip_and_rho_flip():
    full = cell(1000, 300, 300, 120, rho=.3)               # excess +3pp
    recent = cell(200, 60, 60, 4, rho=-.4, jointlo=-.2, jointhi=-.01, exclo=-.12, exchi=-.03)
    r = attention.evaluate("A", 1, "B", 0, full, recent)
    assert r["signal"] == "correl_fall" and "rho_flip" in r["signals"]


def test_thin_or_stale_rows_never_qualify():
    full = cell(1000, 300, 300, 90)
    assert attention.evaluate("A", 1, "B", 0, full, cell(200, 160, 160, 130, eff=5, jointlo=.2, jointhi=.6)) is None
    assert attention.evaluate("A", 1, "B", 0, full, cell(200, 160, 160, 130, stale=1, jointlo=.2, jointhi=.6)) is None
    assert attention.evaluate("A", 1, "B", 0, full, cell(200, 60, 60, 18, jointlo=-.1, jointhi=.1)) is None


def test_balanced_caps_assets():
    rows = [dict(a="X", b=f"P{i}", signal="joint_surge", score=99 - i) for i in range(10)]
    rows += [dict(a=f"Q{i}", b=f"R{i}", signal="correl_fall", score=50 - i) for i in range(10)]
    out = attention.balanced(rows, 6)
    assert sum(r["a"] == "X" for r in out) == 2 and len(out) == 6


def test_percentile_ties_and_minimum_history():
    assert attention._percentile([.1] * 10, .1) is None
    assert attention._percentile(list(range(100)), 99) == 99.5


def test_published_document_passes_audit(tmp_path):
    stage = tmp_path
    (stage / "evolving").mkdir()
    from hybrid import scanner
    rows = [[0, 0, 0, 1, 1.0, .3, 20801, 1000, 300, 300, 90, 30., 30., .1, 1000] + [None] * 12 + [0],
            [0, 0, 2, 1, 1.0, .3, 20801, 200, 160, 160, 130, 20., 20., .2, 250] + [None] * 6 + [.1, -.1, .2, .5, .25, .6, 0]]
    doc = dict(v=1, as_of="2026-12-14", anchor="AUDUSD", direction="up", unit="%", anchor_move=5,
               candidates=["USDJPY"], candidate_status=[dict(status="current", end="2026-12-14")],
               tenors=[21, 63, 126], cohorts=["full", "2Y", "1Y", "6M", "3M"], columns=attention_cols(),
               codec="gzip+base64+json", data=scanner._encode(rows))
    (stage / "evolving" / "AUDUSD_up.json").write_text(json.dumps(doc))
    meta = {"AUDUSD": {"asset_class": "fx"}, "USDJPY": {"asset_class": "fx"}}
    summary = attention.build(stage, meta, {}, "2026-12-14")
    assert summary["1Y"] == 1
    for cohort in ("2Y", "1Y", "6M", "3M"):
        out = json.loads((stage / "evolving" / "attention" / f"{cohort}.json").read_text())
        dep.attention_doc(out, cohort, {"AUDUSD", "USDJPY"})


def attention_cols():
    from hybrid.evolving import COLS
    return COLS


def test_brief_audit_accepts_missing_attention():
    from hybrid.audit_output import fields
    keys = 'as_of build_id stale_series anchors unusual_now patterns strengthening breaking_down implied_gaps'
    fields({k: [] for k in keys.split()}, keys + ' attention', keys.split(), keys.split() + ['attention'])
