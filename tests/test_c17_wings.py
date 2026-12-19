"""Synthetic public-schema DTCC archives only. No downloaded options in fixtures."""
import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from math import exp, sqrt
from statistics import NormalDist
import time
from zipfile import ZipFile

import pytest

from hybrid import dtcc_tape as tape
from vol import dtcc, verify_fx_options

DAY = date.fromisoformat("20261219") - timedelta(days=1)
STAMP = datetime.combine(DAY, datetime.min.time(), timezone.utc) + timedelta(hours=15)
NORMAL = NormalDist()


def option(pair, spot, fwd, delta, vol, dte, invert, base_premium):
    """Solve K from signed forward delta, then independently price in quote per base."""
    sign = 1 if delta > 0 else -1
    width = vol * sqrt(dte / 365)
    d1 = sign * NORMAL.inv_cdf(abs(delta))
    k = fwd * exp(width * (width / 2 - d1))
    cost = sign * (fwd * abs(delta) - k * NORMAL.cdf(sign * (d1 - width)))
    base, quote = pair[:3], pair[3:]
    call, put = (base, quote) if sign == 1 else (quote, base)
    return dict(action="NEWT", event="TRAD", exec=STAMP.isoformat(), product="FX Option Vanilla",
                style="EURO", expiry=str(DAY + timedelta(days=dte)), call_currency=call, put_currency=put,
                ccy1=base, ccy2=quote, n1="1000", n2=str(k * 1000), strike_pair=quote + base if invert else pair,
                strike=str(1 / k if invert else k), premium_ccy=base if base_premium else quote,
                premium=str(1000 * cost / (spot if base_premium else 1)))


def archive(root, rows):
    path = root / dtcc.raw_name(str(DAY))
    stream = StringIO()
    writer = csv.writer(stream)
    # Match the native first four fields used by the independent verifier.
    fields = list(tape.FIELDS)
    fields.insert(1, "original dissemination identifier")
    writer.writerow([tape.FIELDS.get(name, (name,))[0] for name in fields])
    for i, row in enumerate(rows, 1):
        writer.writerow([dict({"id": str(i)}, **row).get(k, "") for k in fields])
    with ZipFile(path, "w") as z:
        z.writestr(path.stem + ".csv", stream.getvalue())
    return path


@pytest.mark.parametrize("pair,spot", [("USDJPY", 110.), ("EURUSD", 1.2)])
@pytest.mark.parametrize("use_forward", [True, False])
def test_signed_delta_inversion_and_separation(tmp_path, monkeypatch, pair, spot, use_forward):
    dtcc.configure()
    fwd = spot * (1.005 if use_forward else 1)
    before = (STAMP - timedelta(minutes=1)).isoformat()
    after = (STAMP + timedelta(minutes=1)).isoformat()
    # An earlier completed spot is required even for prior outright references.
    lookup = dtcc.spot_lookup({pair: {STAMP.timestamp()-3600: spot, STAMP.timestamp(): spot}})
    monkeypatch.setattr(dtcc, "_WORKER_LOOKUP", lookup)
    forwards = [dict(action="NEWT", event="TRAD", exec=before if i < 3 else after, product="FX Forward",
                     expiry=str(DAY+timedelta(days=28)), ccy1=pair[:3], ccy2=pair[3:], basis=pair,
                     ex_rate=str(fwd if i < 3 else spot * .97))
                for i in range(0 if use_forward else 3, 9)]
    inputs = [(.25,.11), (-.25,.09), (.50,.095), (-.50,.095), (.18,.11), (-.32,.09)]
    trades = [option(pair, spot, fwd, delta, vol, 28, i % 2, i < 2) for i, (delta, vol) in enumerate(inputs)]
    bad = [dict(trades[0], **x) for x in (
        {"id": str(len(forwards)+1)}, {"package": "Y"}, {"n1": "1000+"}, {"action": "CORR"},
        {"premium_ccy": "ZZZ"}, {"exec": str(DAY) + "T23:59:00-07:00"}, {"product": "FX Knock-In Barrier"})]
    path = archive(tmp_path, forwards + trades + bad)
    dest = tmp_path / "day.json.gz"
    assert not dtcc.reprocess((path, str(DAY), dest))[-1]
    doc = dtcc.read_json(dest)
    assert not doc["spot_gaps"] and doc["source_sha256"]
    assert len(doc["atm"][pair]) == len(doc["wings"][pair]) == 2
    for v, (delta, iv) in zip(doc["wings"][pair] + doc["atm"][pair], inputs):
        assert v == pytest.approx([iv * 100, 28, 0, int(use_forward), delta], abs=1e-5)
    bars = {pair: {int(STAMP.timestamp()-3600): spot, int(STAMP.timestamp()): spot}}
    assert verify_fx_options.compare(path, DAY, bars) == {"calls": 1, "puts": 1}
    assert all(tape.wing_25(d) for d in (.20, -.30, .25))
    assert not any(tape.wing_25(d) for d in (.199, -.301, .35, .5))


@pytest.mark.parametrize("fails", [False, True])
def test_legacy_backfill_bounded_and_never_replaces_atm(tmp_path, monkeypatch, fails):
    class Inline:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def map(self, fn, rows): return map(fn, rows)
    labels = dtcc.weekdays(str(DAY))[-36:]
    root = tmp_path / "vol/dtcc"
    legacy = {}
    for day in labels:
        p = root / "days" / (day + ".json.gz")
        dtcc.gzip_json(p, dict(version=1, date=day, raw=12, atm={"EURUSD": [[10, 30, 0, 1]] * 3}))
        legacy[p] = p.read_bytes()
    calls = []
    def download(url, **kw):
        calls.append(url[-14:-4].replace("_", "-"))
        if fails and calls[-1] in labels[:-5]:
            raise TimeoutError
        return b"fixture"
    def parse(job):
        _, day, target = job
        dtcc.gzip_json(target, dict(version=1, date=day, raw=12, atm={}, wings={}, spot_gaps=[]))
        return day, 12, 0, None
    monkeypatch.setattr(dtcc, "weekdays", lambda _: labels)
    monkeypatch.setattr(dtcc, "ProcessPoolExecutor", Inline)
    monkeypatch.setattr(dtcc, "ThreadPoolExecutor", Inline)
    monkeypatch.setattr(dtcc, "refresh_bars", lambda *a: {})
    monkeypatch.setattr(dtcc, "get_bytes", download)
    monkeypatch.setattr(dtcc, "reprocess", parse)
    result = dtcc.refresh(tmp_path, str(DAY), workers=1, force=True)
    assert result["complete"] and result["refreshed"] == 5 and result["errors"] == 0
    assert len(calls) == 28 and calls[:5] == labels[-5:][::-1]
    assert all(p.read_bytes() == data for p, data in list(legacy.items())[:-5])
    assert len(list((root / "wing_replay").glob("*.json.gz"))) == (0 if fails else 23)
    state = dtcc.read_state(root / "state.json")
    assert set(state["wing_attempts"]) == set(calls[5:])
    state.update(attempt_time=time.time()-7200, week=[])
    dtcc.put_state(root / "state.json", state)
    dtcc.refresh(tmp_path, str(DAY), workers=1)
    assert calls[33:41] == labels[:8][::-1]
