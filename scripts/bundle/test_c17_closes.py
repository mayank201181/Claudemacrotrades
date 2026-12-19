"""Bundle 2g must keep the dated check once and withhold expired readings."""
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from scripts.deskpack import deskpack
from scripts.bundle import bundle


def test_ny17_line(monkeypatch):
    seed = datetime.strptime("20261219", "%Y%m%d").replace(tzinfo=UTC)
    day = str(seed.date() - timedelta(days=1))
    source = dict(checked_utc=seed.isoformat(), ny17=dict(status="warn", session=day, alerts=1,
                  pairs=[dict(id="USDJPY", status="wide")], complete=True, change_1w=1))
    monkeypatch.setattr(deskpack, "get", lambda path, **kw: source)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: SimpleNamespace(
        main=lambda now: print("- " + deskpack.close_health_line(now))))
    out = "\n".join(bundle.deskpack(seed))
    assert out.count("NY17 FX close check") == 1 and day in out and "+1 vs 1w" in out and "USDJPY" in out
    for offset in (-1, 121):
        out = "\n".join(bundle.deskpack(seed+timedelta(minutes=offset)))
        assert "withheld" in out and "USDJPY" not in out
    source["ny17"]["pairs"][0]["id"] = "not a symbol"
    assert "unavailable" in deskpack.close_health_line(seed)
