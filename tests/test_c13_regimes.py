"""Integrate C13 replays, publication checks, optional lookup and nested roles."""
from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analogs import publish
from attention import forward
from research.c13 import aggregate, model, regimes, verify
from tests.test_analogs_regimes import _tapes, _book
from tests.test_c13_forward import row, table


def _context(root):
    as_of = "2025-01-31"
    ctx = model.Replay(root / "inputs", root / "cache", as_of)
    (ctx.inputs / "hybrid-data").mkdir(parents=True)
    (ctx.inputs / "hybrid-data" / "hybrid.json").write_text('{"universe":[]}')
    directory = ctx.inputs / "analogs-data"
    (directory / "assets").mkdir(parents=True)
    idx = dict(universe=[], as_of=as_of, cutoff=as_of+"T23:00:00Z")
    for symbol, s in _tapes().items():
        book = _book(s)
        raw = publish.encode(dict(cutoff=idx["cutoff"], data=book, id="assets/"+symbol, schema=1))
        (directory / "assets" / (symbol+".json")).write_bytes(raw)
        idx["universe"].append(dict(symbol=symbol, rev=sha256(raw).hexdigest(), n=len(s),
                                    first=str(s.index[0].date()), last=as_of, expected=as_of, packed=True,
                                    projected=False, windows=list(book["groups"])))
    (directory / "index.json").write_bytes(publish.encode(idx))
    return ctx


def test_replay_roundtrip_regime_n_median_and_unfinished_outcomes(tmp_path, monkeypatch):
    ctx = _context(tmp_path)
    dates = pd.bdate_range("2022-01-03", "2025-02-28")
    n = int(dates.searchsorted(ctx.as_of, side="right"))
    tape = 1+np.arange(len(dates)) % 13 * .01
    # Supplied data past the cutoff must never complete the last paths.
    tape[n:] *= 9
    ctx.add_price("XYZ", pd.Series(tape, index=dates), "%", "Synthetic")
    r = dict(row(), obs_date=ctx.as_of)
    monkeypatch.setattr(aggregate, "editions", lambda path: [("trend", [r])])
    for i in range(n-4, 63, -11):
        ctx.emit(dict(r, obs_date=str(dates[i].date())), "XYZ")
    ctx.save("one")
    out = tmp_path / "results"
    data = aggregate.build(ctx, ["one"], out, check_coverage=False)
    verify.verify(out)
    decoded = forward._decode((out / "forward_table.json").read_bytes())
    assert decoded == data
    f = forward.lookup(r, decoded, as_of=ctx.as_of)
    split = f["regimes"]["paths"]
    assert f["h2"]["n"] == f["h5"]["n"]+1 == f["h10"]["n"]+1
    cases = pd.read_csv(out / "events.csv")
    assert cases.entry_date.max() == str(dates[n-4].date())
    for i, h in enumerate(forward.HORIZONS):
        for axis, offset in (("vix_tercile", 0), ("rates_tercile", 6)):
            assert 0 < sum(split[i][offset:offset+6:2]) < f[f"h{h}"]["n"]
            for k in (1, 2, 3):
                group = cases[(cases[axis] == k) & cases[f"r{h}"].notna()]
                n0, med = split[i][offset+2*k-2:offset+2*k]
                assert n0 == len(group)
                assert med == pytest.approx(np.median(group[f"r{h}"] / group.sd60 / np.sqrt(h)), abs=.00051)
    # A future increase in group count must not break the pooled publication.
    with monkeypatch.context() as limits:
        limits.setattr(forward, "MAX_BYTES", (out / "forward_table.json").stat().st_size - 1)
        small = tmp_path / "budget"
        fallback = aggregate.build(ctx, ["one"], small, check_coverage=False)
        assert "regimes" not in fallback and fallback["cells"] == data["cells"]
        verify.verify(small)
    data["regimes"]["cells"][next(iter(data["cells"]))][1][1] += 1
    (out / "forward_table.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="regime median"):
        verify.verify(out)


def test_source_check_degrades_one_axis_at_a_time(tmp_path):
    ctx = _context(tmp_path)
    root = ctx.inputs / "analogs-data" / "assets"
    (root / "VIX.json").write_text("{}")
    assert set(regimes.calendar(ctx)["observed"]) == {"US10Y"}
    (root / "US10Y.json").write_text("{}")
    assert regimes.calendar(ctx) is None


def test_release_before_entry_roll_and_actual_h4_bar_clock():
    e = SimpleNamespace(public_day="2025-01-10", available="2025-01-13", stamp="")
    assert regimes.known(e) == e.public_day  # public Friday, entry after weekend
    e.public_day = e.available
    e.stamp = "2025-01-13T01:00:00+00:00"
    assert regimes.known(e) == "2025-01-12"  # Sunday night NY, no Monday close
    e.stamp = "2025-01-13T01:00:00"
    assert regimes.known(e) is None
    e.public_day = "2025-01-15"
    assert regimes.known(e) is None


def _base():
    doc = table()
    label, = doc["cells"]
    paths = [[5, 0., 5, -.1, 10, .2, 0, None, 26, 0., 1, .3] for _ in range(3)]
    doc["regimes"] = dict(observed=dict(VIX=doc["as_of"], US10Y=doc["as_of"]), cells={label:paths})
    return forward.validate_table(doc)


@pytest.mark.parametrize("i, value", [(0, 45), (0, -1), (0, True), (0, 6), (1, None), (3, float("nan")), (7, 1.)])
def test_reject_invalid_counts_future_or_extra_field(i, value):
    doc = _base()
    f = forward.lookup(row(), doc)
    assert f["regimes"]["paths"][1][:2] == [5, 0.]
    nested = deepcopy(f)
    nested["role"] = "equity"
    f["others"] = [nested]
    forward.validate(f)
    nested["regimes"]["paths"][1][i] = value
    with pytest.raises(ValueError):
        forward.validate(f)
    doc["regimes"]["observed"]["VIX"] = "2025-11-10"
    with pytest.raises(ValueError):
        forward.validate_table(doc)
    doc = _base()
    doc["regimes"]["levels"] = [1.]
    with pytest.raises(ValueError):
        forward.validate_table(doc)
    assert "regimes" not in forward.lookup(row(), table())


def test_cot_tab_and_scanner_stop_on_release_even_after_a_settlement_roll(tmp_path):
    from research.c13.outcomes import select

    ctx = model.Replay(tmp_path/"input", tmp_path/"cache", "2025-01-31")
    dates = pd.bdate_range("2024-07-01", "2025-01-31")
    ctx.add_price("XYZ", pd.Series(np.arange(len(dates)), index=dates), "bp", "Synthetic")
    for tab, meta in (("cftc", {"group": "lev"}), ("scanner", {"study": "CFTC"})):
        r = row(tab=tab, **meta)
        r.update(obs_date="2025-01-07")
        r["x"]["public_day"] = "2025-01-10"
        ctx.emit(r, "XYZ", available="2025-01-11")
    ctx.save("cot")
    selected = list(select(ctx, "cot", set(), set()))
    assert len(selected) == 2
    assert all(e.available == "2025-01-13" and regimes.known(e) == "2025-01-10" for e in selected)
