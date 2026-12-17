"""The two standalone deskpacks and the three bundled readers see the same single line."""
import datetime as dt
import types

from scripts.bundle import bundle
from scripts.deskpack import deskpack


def test_shared_analogs(monkeypatch):
    now = dt.datetime(2026,12,17,0,tzinfo=dt.timezone.utc)
    data = {
        "cutoff":(now-dt.timedelta(days=1)).isoformat(),
        "universe":[{"symbol":"BASKET","clock":"US","last":"2026-12-14"}],
        "clocks":{"US":[[now.timestamp()-1,"2026-12-16"],[now.timestamp()+1,"2026-12-17"]]},
        "analog_context":{"appearances":60,"distinct":40,"adjacent":13,
                          "broad":{"day":"2026-12-15","oldest":"2026-12-11","base":5,"low":1,"high":4,"blocks":8}}
    }
    monkeypatch.setattr(deskpack,"get",lambda path,timeout:data)
    line = deskpack.analog_line(now)
    assert len(line)<=280 and "40 dates from 60" in line and "13/39 adjacent" in line
    assert "stale by 2d" in line and "1–4/5 dates" in line and "2026-12-11" in line
    fake = types.SimpleNamespace(main=lambda:print("T TA SUMMARY\nignored\nR DESK REFERENCE\n"+line))
    loader = types.SimpleNamespace(exec_module=lambda mod:None)
    monkeypatch.setattr(bundle.importlib.util,"module_from_spec",lambda spec:fake)
    monkeypatch.setattr(bundle.importlib.util,"spec_from_file_location",lambda *a:types.SimpleNamespace(loader=loader))
    assert bundle.deskpack().count(line) == 1
    assert "unavailable" in deskpack.analog_line(now+dt.timedelta(days=36))
    data["analog_context"]["distinct"] = 80
    assert "unavailable" in deskpack.analog_line(now)
