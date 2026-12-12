"""A57. Match displayed short-minus-long levels, extracts and independent audit."""
import base64
import gzip
import json
import numpy as np
import pandas as pd
import pytest
from vol import engine, publish, sources, views, verify, audit


@pytest.fixture(scope="module")
def publication(tmp_path_factory):
    root = tmp_path_factory.mktemp("rv")
    dates = pd.bdate_range(end="2026-12-11", periods=400)
    rng = np.random.default_rng(20261212)
    moves = rng.normal(0, 0.006, len(dates))
    moves[-10:] = [0.002] * 5 + [0.02, -0.02, 0.02, -0.02, 0]
    closes = 100 * np.exp(moves.cumsum())
    frame = pd.DataFrame(dict(date=dates, close=closes, high=closes*1.01, low=closes*.99))
    private = root / "vol"
    (private / "ohlc").mkdir(parents=True)
    frame.to_csv(private / "ohlc/SPX.csv", index=False)
    meta = dict(sources.spec("SPX"), status="ok", stale=False, provider="test")
    (private / "metadata").mkdir()
    (private / "metadata/SPX.json").write_text(json.dumps(meta))
    iv = np.linspace(10, 15, len(dates))
    (private / "iv/cboe").mkdir(parents=True)
    pd.DataFrame(dict(DATE=dates.strftime("%m/%d/%Y"), CLOSE=iv)).to_csv(
        private / "iv/cboe/VIX.csv.gz", index=False)
    marks = {("SPX", 21): dict(zip(dates.strftime("%Y-%m-%d"), iv/100))}
    quotes = publish.cboe_rows(marks, [dict(symbol="SPX", session_tenor=21, index="VIX")])
    out = root / "publication"
    result = engine.build(private, [meta], quotes, "2026-12-11", out, workers=1,
                          known_on="2026-12-12", now_utc="2026-12-12T01:00Z")
    views.write_views(out, [meta], result)
    brief = publish.brief_and_coverage(out, [meta], result, "2026-12-11")[2]
    return root, out, closes, brief


def test_same_date_slopes_and_percentiles(publication):
    _, out, closes, _ = publication
    ret = np.diff(np.log(closes)) * 100
    direct = {t: np.sqrt(252*np.convolve(ret**2, np.ones(t)/t, "valid")) for t in engine.TENORS}
    checked = 0
    for group in views.GROUPS:
        doc = json.loads((out / "term" / (group + ".json")).read_bytes())
        [row] = json.loads(gzip.decompress(base64.b64decode(doc["data"])))
        _, levels, slopes = row
        for short, long, metric, value, day, ranks in slopes:
            if metric != "rv":
                continue
            x, y = (levels[doc["tenors"].index(t)] for t in (short, long))
            assert x[4] == y[4] == day
            delta = direct[short][-len(direct[long]):] - direct[long]
            assert value == pytest.approx(x[1]-y[1], abs=2e-8)
            assert value == pytest.approx(delta[-1], abs=2e-8)
            assert ranks[0] == pytest.approx(100*np.mean(delta[:-1] < delta[-1]))
            checked += 1
        assert doc["rv_basis"] == "classic_rv"
        audit.view(doc, "term", group, {"SPX"})
    assert checked == 5


def test_brief_denominator(publication):
    _, _, closes, brief = publication
    [entry] = brief["iv_rv_high"]
    rv = np.sqrt(252*np.mean((np.diff(np.log(closes[-22:]))*100)**2))
    assert entry["value"] == pytest.approx(15/rv)
    assert "IV / close-to-close RV" in entry["reading"]


def test_independent_verifier(publication):
    root, out, _, _ = publication
    rows = []
    verify.analyze(root, out, rows, selected={("SPX", 21)})
    ratios = [r for r in rows if "iv_rv" in r["metric"]]
    assert len(ratios) == 6
    assert all(r["status"] == "PASS" for r in ratios), ratios


def test_carry_does_not_reissue_legacy_slopes(publication, tmp_path):
    _, previous, _, _ = publication
    meta = dict(sources.spec("SPX"), status="missing", stale=True)
    engine.build(tmp_path, [meta], [], "2026-12-14", tmp_path, workers=1,
                 now_utc="2026-12-15T01:00Z", previous=previous)
    doc = json.loads((tmp_path / "assets/SPX.json").read_bytes())
    assert doc["status"] == "carried"
    assert {s["metric"] for s in doc["slopes"]} == {"iv"}
