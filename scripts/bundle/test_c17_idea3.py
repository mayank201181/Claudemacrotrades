"""The shared Drivers read reaches bundle 2g once, with stale and future cuts gated."""
import datetime as dt
from io import StringIO

from scripts.bundle import bundle
from scripts.deskpack import deskpack


NOW = dt.datetime.strptime("20261219", "%Y%m%d").replace(tzinfo=dt.timezone.utc)
END = NOW.date()-dt.timedelta(days=1)
NEXT = NOW+dt.timedelta(days=2, hours=22)


def fixture():
    d = str(END)
    ref = str(END-dt.timedelta(days=7))
    rmb = dict(as_of=d, basis=-1, pct=0, n=60, first=str(END-dt.timedelta(days=110)),
               last=str(END-dt.timedelta(days=1)), next_close=NEXT.isoformat(), w1=dict(base=ref, cnh=-1, cny=0),
               fix=dict(d=d, base=ref, cnh=0, cny=1, cnh_change=-4, cny_change=2))
    return dict(built_at=NOW.isoformat(), input_dates={"USDCNH": d, "USDCNY": d}, rmb=rmb,
                targets=[dict(key="USDCNH"), dict(key="USDCNY")])


def test_rmb_forwards_in_the_embedded_deskpack(monkeypatch):
    doc = fixture()

    def get(path, *args, **kwargs):
        if path == "drivers-data/drivers.json":
            return doc
        raise OSError

    monkeypatch.setattr(deskpack, "get", get)
    monkeypatch.setattr(deskpack, "open", lambda *args: StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    line = deskpack.rmb_line(doc, NOW)
    assert str(END) in line and "− USDCNY" in line and "-1.0 pips P0.0 vs 60 prior" in line
    assert "PBoC" in line and "+0.0/+1.0 pips" in line and "Δ1w -4.0/+2.0" in line and len(line) <= 180
    assert bundle.deskpack(NOW).count("- " + line) == 1


def test_gaps_and_basis_age_independently():
    doc = fixture()
    assert "unavailable" in deskpack.rmb_line(doc, NOW-dt.timedelta(seconds=1))
    future = dict(doc, input_dates={**doc["input_dates"], "USDCNH": str(NEXT.date())})
    assert "unavailable" in deskpack.rmb_line(future, NOW)
    late = deskpack.rmb_line(doc, NEXT)
    assert "STALE by 1" in late and "pips" not in late
    assert "PBoC" in deskpack.rmb_line(doc, NEXT-dt.timedelta(seconds=1))
    doc["rmb"]["fix"]["base"] = str(END)
    line = deskpack.rmb_line(doc, NOW)
    assert "PBoC gap unavailable" in line and "-1.0 pips" in line
    for k, value in (("n", 59), ("basis", True), ("pct", float("nan")), ("as_of", str(NOW.date()))):
        bad = dict(doc, rmb={**doc["rmb"], k: value})
        assert "pips" not in deskpack.rmb_line(bad, NOW)
