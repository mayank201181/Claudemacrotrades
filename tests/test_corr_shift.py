import math
import numpy as np
from hybrid import corr_shift


def test_window_corr_matches_numpy():
    rng=np.random.default_rng(1);x=rng.normal(size=300);y=.5*x+rng.normal(size=300)
    prefix=np.vstack((np.zeros(5),np.column_stack((x,y,x*x,y*y,x*y)).cumsum(axis=0)))
    r,n=corr_shift._window_corr(prefix,280,300)
    assert n==20 and abs(r-np.corrcoef(x[280:],y[280:])[0,1])<1e-9
    r,n=corr_shift._window_corr(prefix,30,280)
    assert n==250 and abs(r-np.corrcoef(x[30:280],y[30:280])[0,1])<1e-9


def test_p_value():
    assert abs(corr_shift._p_two_sided(1.959964)-.05)<1e-4


def test_pegged_and_managed_fx_excluded():
    from hybrid import corr_shift as c
    for s in ("USDTRY", "USDHKD", "EURTRY", "USDSAR", "USDAED", "EURDKK", "USDCNY"):
        assert c.excluded(s), s
    for s in ("USDCNH", "USDKRW", "AUDJPY", "KOSPI", "EU2Y", "DXY", "USDIDR"):
        assert not c.excluded(s), s
    rows = [dict(a="USDTRY", b="KOSPI"), dict(a="USDKRW", b="KOSPI")]
    assert [r["a"] for r in c._spread(rows, False)] == ["USDKRW"]


def test_split_joint_into_legs_and_correl():
    r = dict(jf=0.10, jr=0.65, exf=0.01, exr=-0.02)
    assert corr_shift._split(r) == "joint 10% to 65% (+55.0pp) = legs +58.0pp + correl -3.0pp"
    assert corr_shift._split(dict(full=0.1, recent=0.2)) == ""


def test_email_lines_carry_split_and_attention_section(tmp_path):
    import json
    ranks = tmp_path / "evolving" / "ranks"; ranks.mkdir(parents=True)
    row = dict(a="XAGUSD", adir="down", amove=5, b="US2Y", bdir="up", bmove=16.4, full=0.1, recent=0.65, delta=0.55,
               sig=True, end="2026-12-16", jf=0.10, jr=0.65, exf=0.01, exr=-0.02)
    for name in ("21_3M_excess", "21_3M_joint", "21_1Y_excess"):
        (ranks / f"{name}.json").write_text(json.dumps({"unrelated": {"strengthening": [row], "breaking_down": []}}))
    att = tmp_path / "evolving" / "attention"; att.mkdir()
    arow = dict(row, signal="joint_surge", signals=["joint_surge", "extreme"], score=99.2, tenor=63, rf=-0.10, rr=-0.15,
                ac="commodities", bc="rates")
    (att / "1Y.json").write_text(json.dumps({"rows": [arow, dict(arow, a="OVX", ac="vol")]}))
    out = corr_shift.email(str(tmp_path), {"unrelated": []})
    assert [s["title"][:2] for s in out] == ["1.", "2.", "3.", "4.", "5."]
    assert "legs +58.0pp + correl -3.0pp" in out[2]["lines"][0]
    assert len(out[4]["lines"]) == 1 and out[4]["lines"][0].startswith("Joint surge + Extreme, score 99, 63d tenor: XAGUSD")
    assert len(corr_shift.email(str(tmp_path), {"unrelated": []}, attention=False)) == 4


def test_attention_line_with_unavailable_rho(tmp_path):
    import json
    att = tmp_path / "evolving" / "attention"; att.mkdir(parents=True)
    row = dict(a="XAGUSD", adir="down", amove=5, b="US2Y", bdir="up", bmove=16.4, end="2026-12-16", jf=0.1, jr=0.65,
               exf=0.01, exr=-0.02, signal="joint_surge", signals=["joint_surge"], score=90.0, tenor=63, rf=None, rr=0.2,
               ac="commodities", bc="rates")
    (att / "1Y.json").write_text(json.dumps({"rows": [row]}))
    lines = corr_shift._attention_lines(str(tmp_path))
    assert lines and lines[0].endswith("rho n/a through 2026-12-16")


def test_yield_against_stocks_says_which_way_the_hedge_works():
    # 22 Dec 2026: +0.73 on DE10Y / SX5E was printed as "bonds do not hedge"; a yield moves against its bond.
    assert "bonds HEDGE equities" in corr_shift._plain(dict(a="DE10Y", b="SX5E", r20=0.73))
    assert "bonds DO NOT hedge" in corr_shift._plain(dict(a="SPX", b="US10Y", r20=-0.5))
    assert corr_shift._plain(dict(a="DE10Y", b="SX5E", r20=0.1)) == ""
    assert corr_shift._plain(dict(a="USDJPY", b="US10Y", r20=0.7)) == ""
    assert corr_shift._plain(dict(a="TLT", b="SPX", r20=0.7)) == ""
