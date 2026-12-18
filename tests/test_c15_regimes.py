"""C15 optional desk history, including a full offline morning edition."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import sys

import pytest

from attention import catalysts, desk, forward, regime_inputs, regimes


NOW = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
OBS = "2026-12-17"
H4_KEY = "technicals|H4.stretch200|EXTREME LOW|-1|own|%|60-75"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("ATTENTION_REPLAY", raising=False)


def fixture(root, yesterday=26):
    def put(rel, value):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    x = dict(instrument="AUDJPY", frame="H4", study="stretch200", bar_end_utc=OBS + "T22:00:00Z",
             stale_after=(NOW + timedelta(hours=1)).isoformat())
    row = dict(tab="technicals", id="AUDJPY", label="AUDJPY", score=71, signal="EXTREME LOW",
               obs_date=OBS, stale=False, pctl=1, z=-3, age=0, reason="sample",
               chg_1w_sd=None, chg_1m_sd=None, x=x)
    doc = dict(built_at=NOW.isoformat(), as_of=str(NOW.date()), count=1, rows=[row])
    put("technicals-h4/attention.json", doc)
    put("scanner/attention.json", dict(doc, count=0, rows=[]))
    path = root / "scanner/history/VIX.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    # The day of the H4 signal and any later readings cannot classify this row.
    path.write_text("date,close,high,low\n" + f"2026-12-16,{yesterday},31,10\n2026-12-17,12,14,10\n")
    return desk.build(desk.collect(root), NOW)


def main(root, out, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["desk", "--root", str(root), "--out", str(out), "--now", NOW.isoformat()])
    desk.main()
    return json.loads((out / "desk_attention.json").read_text())


def test_real_desk_leaves_rank_digest_and_catalyst_rows_untouched(tmp_path, monkeypatch):
    root, out = tmp_path / "input", tmp_path / "output"
    original = fixture(root)
    assert len(original["rows"]) == 1 and "regime" not in original["rows"][0]
    decorated = main(root, out, monkeypatch)
    note = decorated["rows"][0].pop("regime")
    assert original == decorated
    assert (out / "desk_attention.txt").read_text() == desk.render(original)
    assert "regime" not in (out / "potential_trades.json").read_text()
    assert note == dict(as_of="2026-12-16", last_entry="2026-11-25", known_date=OBS, regime="VIX above 25",
                        condition="", outcome="Similar H4 rows at bar close", read="reversal", n=25,
                        dates=25, median=pytest.approx(.9795482))
    fixture(root, yesterday=25)
    assert main(root, out, monkeypatch) == original


def test_optional_editions_cannot_cost_or_contaminate_the_desk(tmp_path, monkeypatch):
    root, out = tmp_path / "input", tmp_path / "output"
    doc = fixture(root)
    def fail(*args, **kwargs):
        raise RuntimeError("optional failure")
    monkeypatch.setattr(catalysts, "publish", fail)
    assert "regime" in main(root, out, monkeypatch)["rows"][0]  # unconditional
    monkeypatch.setattr(regimes, "annotate", fail)
    assert main(root, out, monkeypatch) == doc  # no left-over good note
    assert (out / "desk_attention.txt").read_text() == desk.render(doc)


def test_table_shares_exact_c13_keys_and_rejects_corruption():
    table = regimes.decode(regimes.TABLE.read_bytes())
    assert table["cells"].keys() <= forward.load_table()["cells"].keys()
    for changed in ({"n": 10}, {"dates": 19}, {"dates": 27}, {"beats": 475}, {"beats": 501}, {"median": True},
                    {"median": float("inf")}, {"median": -1}, {"last_entry": "2028-01-01"},
                    {"read": "continuation"}, {"comparable": False}, {"test": "i2+1"}, {"untrusted": []}):
        clone = deepcopy(table)
        clone["cells"][H4_KEY][0].update(changed)
        with pytest.raises(ValueError):
            regimes.decode(json.dumps(clone).encode())
    for raw in (b'{"v":1,"v":1}', b"x"*(regimes.MAX_BYTES+1)):
        with pytest.raises(ValueError):
            regimes.decode(raw)


@pytest.mark.parametrize("change", ["stale", "bad-clock", "role", "band", "other-frame", "wrong-side",
                                    "no-forward", "missing", "malformed", "replay", "future", "earlier"])
def test_no_false_match_or_provider_call(tmp_path, monkeypatch, change):
    doc = fixture(tmp_path)
    r = doc["rows"][0]
    if change == "stale":
        r["stale"] = True
    elif change == "bad-clock":
        doc["as_of"] = OBS
    elif change == "role":
        r["fwd"]["role"] = "leg_b"
    elif change == "band":
        r["score"] = 75
    elif change == "other-frame":
        r["x"]["frame"] = "D"
    elif change == "wrong-side":
        r["fwd"]["direction"] = 1
    elif change == "no-forward":
        del r["fwd"]
    elif change == "replay":
        monkeypatch.setenv("ATTENTION_REPLAY", "1")
    elif change == "earlier":
        r["obs_date"] = "2026-12-15"
        r["x"]["bar_end_utc"] = "2026-12-15T22:00Z"
    else:
        table = tmp_path / "table"
        if change == "malformed":
            table.write_bytes(b"null")
        elif change == "future":
            t = json.loads(regimes.TABLE.read_text())
            table.write_text(json.dumps(dict(t, as_of="2026-12-19")))
        monkeypatch.setattr(regimes, "TABLE", table)
    monkeypatch.setattr(regime_inputs, "load", lambda *a: pytest.fail("Should not request a state"))
    assert regimes.annotate(doc, [], tmp_path, None, {}) is doc


def test_match_selects_one_leg_and_one_unambiguous_sample(tmp_path, monkeypatch):
    raw = dict(a="GLD", b="US2Y", adir="up", bdir="up", cohort="1Y", end=OBS, tenor=21,
               score=63, signal="joint_drop", why="sample", pj=90, px=89, dj=-.1, dex=-.06,
               win=126, neff=12, zj=-3, zx=-2)
    docs = dict(hybrid=dict(cohort="1Y", as_of=OBS, rows=[raw, dict(raw, a="SPX", b="US5Y")]))
    peers = []
    doc = desk.build(docs, NOW, peer_rows=peers)
    saved = deepcopy(doc)
    data = dict(trend={"UST2Y": dict(ma_side=1, turn=0, recent=0, peers={"UST5Y": .72}),
                        "UST5Y": dict(ma_side=-1, turn=-1, recent=-1)})
    def load(root, feeds, families, now):
        assert families == {"ratesvol"} and now == NOW
        return lambda f, day: "top" if str(day) == OBS else None
    monkeypatch.setattr(regime_inputs, "load", load)
    tagged = regimes.annotate(doc, peers, tmp_path, None, data)
    notes = [r["regime"] for r in tagged["rows"] if "regime" in r]
    assert len(notes) == 1 and notes[0]["outcome"] == "Leg B · US2Y"
    assert notes[0]["condition"] == "peer turn" and notes[0]["last_entry"] == "2019-12-09"
    assert notes[0]["median"] == pytest.approx(-1.0414736)
    assert doc == saved and regimes.annotate(doc, [], tmp_path, None, data) is doc


def test_priority_uses_support_and_suppresses_disagreement():
    table = regimes.decode(regimes.TABLE.read_bytes())
    arm = table["cells"][H4_KEY][0]
    row = {"x": {"frame": "H4"}}
    a = (arm, "own", NOW.date())
    b = (dict(arm, test="i2", n=80, dates=80, median=10), "own", NOW.date())
    c = (dict(arm, test="i3", read="continuation", median=-1), "own", NOW.date())
    assert regimes._note(row, [b, a], table["as_of"])["n"] == 25
    assert regimes._note(row, [a, c], table["as_of"]) is None
