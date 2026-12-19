"""Exercise the actual isolated deskpack and its one inclusion in bundle 2g."""
import datetime as dt
import io

import pytest

from asiaflows import context as C
from scripts.bundle import bundle


MON = dt.date.fromisoformat("20261219") + 2 * C.DAY
BUILT = dt.datetime.combine(MON, dt.time(14, 58), C.SGT)


def observation(key, values):
    clock = C.schedule(key, BUILT)
    return C.compare(clock, {clock["expected"]: values, clock["compared_to"]: {k: 1 for k in values}})


def snapshot():
    tx = observation("tx", {"contracts": -1234})
    eq = observation("in_equity", {"secondary": 3.5, "primary": 0})
    debt = observation("in_debt", {"far": 0, "general": -7, "vrr": 2})
    return dict(built_at=BUILT.isoformat(), series=[
        dict(id="tw_foreign", context=[tx]),
        dict(id="hk_southbound", context=[observation("hk_balance", {"hkd_bn": 201.345}),
                                           observation("hibor_sofr", {"bp": -12.5}),
                                           observation("hibor_sofrai", {"bp": 3})]),
        dict(id="in_fpi_equity", as_of=eq["as_of"], expected=eq["expected"], overdue=0, last=3.5, context=[eq]),
        dict(id="in_fpi_debt", as_of=debt["as_of"], expected=debt["expected"], overdue=0, last=-5, context=[debt]),
    ])


def test_one_fetch_one_shared_line(monkeypatch):
    mod = bundle._deskpack_module()
    doc, calls = snapshot(), []
    def get(path, **kwargs):
        if path == "asiaflows-data/asiaflows.json":
            calls.append(path)
            return doc
        raise OSError

    monkeypatch.setattr(mod, "get", get)
    monkeypatch.setattr(mod, "open", lambda *args: io.StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: mod)
    line = mod.asia_cash(MON, BUILT)
    assert len(line) < 700 and "net OI contracts" in line and "-1,234 (-1,235)" in line
    assert "201.345 (+200.345)" in line and "O/N SOFR" in line and "30d compounded SOFR" in line
    assert "primary & others 0.00 (-1.00)" in line and "FAR 0.00 (-1.00)" in line and "VRR 2.00 (+1.00)" in line
    assert line.count(" vs ") == 6
    assert bundle.deskpack(BUILT).count(line) == 1 and len(calls) == 2
    expired = "\n".join(bundle.deskpack(BUILT + dt.timedelta(minutes=2)))
    assert "-1,234" not in expired and "withheld" in expired and "201.345" in expired
    for age in (-1, 720):
        outputs = mod.asia_cash(MON, BUILT + dt.timedelta(minutes=age))
        assert "withheld" in outputs and "201.345" not in outputs


@pytest.mark.parametrize("field,wrong", [("available_at", str(BUILT + C.DAY)), ("expires_at", str(BUILT)),
                                         ("expected", str(MON)), ("status", "unavailable"),
                                         ("as_of", str(MON)), ("compared_to", str(MON)), ("metrics", None),
                                         ("metrics", {"contracts": dict(value=1, change=float("nan"))})])
def test_per_publication_withholding(monkeypatch, field, wrong):
    mod = bundle._deskpack_module()
    doc = snapshot()
    doc["series"][0]["context"][0][field] = wrong
    doc["series"][-1]["last"] = -7  # missing VRR from the parent total
    monkeypatch.setattr(mod, "get", lambda *a, **kw: doc)
    out = mod.asia_cash(MON, BUILT)
    assert "201.345" in out and "withheld" in out
    assert "-1,234" not in out and "FAR 0.00" not in out
