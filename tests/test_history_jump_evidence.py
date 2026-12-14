"""Generated unit-free controls only. No saved observations."""
from datetime import date, timedelta
import json

import pytest

from history import accuracy, accuracy_sample
from history.jump_evidence import CORRA, EFFR, INDEX, MEAN, MODE
from history.review_evidence import Evidence


def make(key, feed, symbol, dates, values, asset="FX", **extra):
    spec = dict(id=key, asset_class=asset, feed=feed, symbol=symbol,
                unit="price" if asset == "FX" else "bp", **extra)
    return accuracy.Book({key: spec}, {key: {}}, {key: dict(d=dates, c=values)})


def controls(monkeypatch, book, files):
    reads = []
    def fetch(url, timeout):
        reads.append(url)
        if url not in files:
            raise OSError()
        return files[url]
    monkeypatch.setattr(accuracy_sample, "_download", fetch)
    book.ecb_controls = {}
    return Evidence(book, remote=True), reads


def decide(proof, key, day):
    return proof.decide(key, "jumps", day, "unconfirmed_move")


def test_iorb_needs_both_target_bounds_and_traded_rate_even_on_latest_date(monkeypatch):
    key = "IORB"
    days = ["2024-03-07", "2024-03-08"]
    values = [len(key), len(key)**2]
    fields = ["targetRateFrom", "targetRateTo", "percentRate"]
    rows = [dict(type="EFFR", effectiveDate=d, **dict.fromkeys(fields, v/100))
            for d, v in zip(days, values)]
    b = make(key, "fred", key, days, values, "Rates")
    def check():
        proof, seen = controls(monkeypatch, b, {EFFR: json.dumps(dict(refRates=rows))})
        verdict = decide(proof, key, days[-1])
        assert decide(proof, key, days[-1]) == verdict
        assert seen == [EFFR]
        return verdict
    assert check() == ("EXPLAINED", "official_move")
    for field in fields:
        old = rows[-1][field]
        rows[-1][field] = rows[0][field]
        assert not check()
        rows[-1][field] = old
    rows.append(rows[0])
    assert not check()
    rows.pop()
    rows.pop()
    assert not check()


def test_corra_index_accrues_friday_through_monday_and_needs_peer_moves(monkeypatch):
    days = ["2024-03-07", "2024-03-08", "2024-03-11"]
    key = "CORRA"
    values = [len(key), len(key)**2]
    index = len(key)
    rows = []
    for stamp, span, value in zip(days, [1, 3], values):
        rows.append({"d": stamp, INDEX: {"v": index},
                     **{k: {"v": value/100} for k in ("AVG.INTWO", MEAN, MODE)}})
        index *= 1 + value*span/(365*10000)
    rows.append({"d": days[-1], INDEX: {"v": index}})
    b = make(key, "countries", "CA.overnight_fix", days[:2], values, "Rates")
    def check():
        proof, _ = controls(monkeypatch, b, {CORRA: json.dumps(dict(observations=rows))})
        return decide(proof, key, days[1])
    assert check() == ("EXPLAINED", "official_move")
    rows[-1]["d"] = "2024-03-12"
    assert not check()
    rows[-1]["d"] = days[-1]
    for field in (INDEX, MEAN, MODE, "AVG.INTWO"):
        old = rows[1][field]
        rows[1][field] = rows[0][field]
        assert not check()
        rows[1][field] = old
    b.meta[key]["unit"] = "%"
    assert not check()


@pytest.mark.parametrize("key,leg1,leg2", [("EURJPY", "EURUSD", "USDJPY"),
                                         ("USDJPY", "EURUSD", "EURJPY")])
def test_two_raw_opposite_venue_legs_only_no_fills_or_synthetic_loops(key, leg1, leg2):
    days = ["2024-03-07", "2024-03-08"]
    x = len(days)
    values = [x, x*x]
    basis = [v*v for v in values]
    b = make(key, "duka", key, days, values)
    b.specs.update({k: dict(feed="duka") for k in (leg1, leg2)})
    def tape(seq):
        return {"c": dict(zip(days, seq))}
    b.fx_evidence = {key: {"duka": tape(values)}, leg1: {"nyhour": tape(basis)},
                     leg2: {"nyhour": tape([a/z if key == "EURJPY" else a*z
                                            for a, z in zip(values, basis)])}}
    def result():
        return decide(Evidence(b), key, days[-1])
    assert result() == ("EXPLAINED", "related_move")
    b.specs[leg1]["feed"] = "cross"
    assert not result()
    b.specs[leg1]["feed"] = "duka"
    b.fx_evidence[leg1] = {"duka": tape(basis)}
    assert not result()
    b.fx_evidence[leg1]["nyhour"] = tape([basis[0], None])
    assert not result()
    b.fx_evidence[leg1]["nyhour"] = tape(basis)
    b.record(key, "secondary", days[-1], x, reason="close_mismatch")
    assert not result()


def test_fed_context_requires_matched_currency_dates_follow_through_and_native_window(monkeypatch):
    from hybrid.fx_sources import FRED
    start = date(2024, 2, 1)
    days = [str(d) for i in range(50) if (d := start + timedelta(days=i)).weekday() < 5]
    key = "EURJPY"
    x = len(key)
    values = [x]*(len(days)-2) + [x*x]*2
    b = make(key, "duka", key, days, values, prefix="Fed H.10", primary_first=days[0])
    def leg(code, seq):
        return "DATE," + code + "\n" + "".join(f"{d},{v}\n" for d, v in zip(days, seq))
    eu, jp = "DEXUSEU", "DEXJPUS"
    files = {FRED+"id="+eu: leg(eu, [x]*len(days)).encode(),
             FRED+"id="+jp: leg(jp, [v/x for v in values]).encode()}
    proof, seen = controls(monkeypatch, b, files)
    assert decide(proof, key, days[-2]) == ("EXPLAINED", "official_move")
    assert set(seen) == set(files)
    b.meta[key]["primary_first"] = "2024-05-01"
    assert not decide(proof, key, days[-2])
    b.meta[key]["primary_first"] = days[0]
    files[FRED+"id="+jp] = leg(jp, [v/x for v in values[:-1]]).encode()
    assert not decide(controls(monkeypatch, b, files)[0], key, days[-2])
    assert not decide(controls(monkeypatch, b, {})[0], key, days[-2])
