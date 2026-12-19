import gzip
import json

import pandas as pd
import pytest

from hybrid import collect, ny_fx
from technicals import data, fx_tail, publish


SYMBOL = "USDTRY"
FRIDAY = pd.Timestamp("2026-12-04T22:01:00Z")
MONDAY = pd.Timestamp("2026-12-07T22:01:00Z")


def raw(root, *, monday=False, native_friday=False, bad=None):
    starts = ["2026-12-02T22:00Z", "2026-12-03T22:00Z"]
    if monday:
        starts.append("2026-12-06T22:00Z")
    dukas, stamps = [], []
    quotes = {k: [] for k in data.OHLC}
    for j, start in enumerate(starts):
        for i, stamp in enumerate(pd.date_range(start, periods=24, freq="h")):
            price = 10 + .02 * j + i * .001
            ohlc = [price, price + .01, price - .02, price + .005]
            if (j != 1 or i or native_friday) and (bad != "overlap" or i < 8):
                dukas.append([stamp.value // 10**6, *ohlc, 9])
            stamps.append(stamp.value // 10**9)
            for k, value in zip(data.OHLC, ohlc):
                quotes[k].append(None if bad == "quiet" and (j, i) == (1, 0)
                                 else value * (1.13 if bad == "basis" and j == 1 else 1.0001))
    reply = {"chart": {"result": [{"meta": {"symbol": "EURTRY=X" if bad == "pair" else "USDTRY=X",
                                              "exchangeTimezoneName": "UTC"},
                                   "timestamp": stamps, "indicators": {"quote": [quotes]}}]}}
    for dirname, blob in (("duka", "a45(" + json.dumps(dukas) + ");"),
                          ("yahoo_hour", json.dumps(reply))):
        folder = root / "raw" / dirname / SYMBOL
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "fixture.json.gz").write_bytes(gzip.compress(blob.encode()))


def test_friday_persists_until_its_observed_native_replacement(tmp_path, monkeypatch):
    # USDTRY left the desk universe on 19 Dec 2026 (collect.DROPPED); the supplement path is kept and
    # tested with the pair restored, so bringing it back needs no code change.
    monkeypatch.setattr(collect, "DROPPED", set())
    raw(tmp_path)
    # Even when a Hybrid vault is adjacent, its noon or derived rates can
    # never supply the private Technicals session.
    ny_fx._write_panel(tmp_path, SYMBOL, {"2026-12-04": ny_fx.Bar(None, None, None, 1., ny_fx.H10)})
    row, _ = data.get(SYMBOL, tmp_path, FRIDAY, "replay")
    native = tmp_path / "bars" / f"{SYMBOL}.csv"
    original = native.read_bytes()
    assert row["last"] == "2026-12-03"
    result = fx_tail.complete([row], tmp_path, FRIDAY)
    assert result == {"asset": SYMBOL, "last": "2026-12-04", "source": ny_fx.YAHOO,
                      "supplemented_sessions": 1}
    assert native.read_bytes() == original
    assert row["last"] == "2026-12-03" and row["state_last"] == "2026-12-04"
    day = publish.load_frames(tmp_path, row)["D"]
    assert len(day) == 2
    expected = [10.02, 10.053, 10., 10.048]
    assert day.iloc[-1].values == pytest.approx([v * 1.0001 for v in expected])
    assert fx_tail.complete([row], tmp_path, FRIDAY) == result

    raw(tmp_path, monday=True)
    (tmp_path / "raw" / "yahoo_hour" / SYMBOL / "fixture.json.gz").unlink()
    row, _ = data.get(SYMBOL, tmp_path, MONDAY, "replay")
    result = fx_tail.complete([row], tmp_path, MONDAY)
    assert result["source"] == ny_fx.DUKA and result["supplemented_sessions"] == 1
    next_day = publish.load_frames(tmp_path, row)["D"]
    assert next_day.loc["2026-12-04"].equals(day.iloc[-1])
    assert next_day.index[-1] == pd.Timestamp("2026-12-07")

    raw(tmp_path, monday=True, native_friday=True)
    row, _ = data.get(SYMBOL, tmp_path, MONDAY, "replay")
    assert fx_tail.complete([row], tmp_path, MONDAY) == {}
    assert not (tmp_path / "states" / f"{SYMBOL}.csv").exists()
    assert publish.load_frames(tmp_path, row)["D"].loc["2026-12-04"].values == pytest.approx(expected)


@pytest.mark.parametrize("bad", ["quiet", "pair", "basis", "overlap", "before-close"])
def test_provisional_requires_all_actual_hours_matching_pair_and_overlap(tmp_path, bad):
    raw(tmp_path, bad=bad)
    stamp = FRIDAY - pd.Timedelta(minutes=2) if bad == "before-close" else FRIDAY
    # Request the supplemental path independently of the frozen whole-file switch.
    bars, _ = ny_fx._hourly_panels(SYMBOL, tmp_path, stamp, {ny_fx.YAHOO}, observed_session="2026-12-04")
    assert "2026-12-04" not in bars
