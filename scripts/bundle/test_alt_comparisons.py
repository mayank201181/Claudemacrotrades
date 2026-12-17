"""Section A already reaches 2g. Keep each new comparison once, with its own freshness."""
import datetime as dt
from types import SimpleNamespace
from unittest.mock import mock_open

from altdata import build, releases
from scripts.bundle import bundle
from scripts.deskpack import deskpack


def test_dated_comparisons_in_embedded_pack(monkeypatch):
    today = dt.date.fromisoformat(str(20261217))
    stamp = dt.datetime.combine(today, dt.time(0), dt.timezone.utc)
    d = str(today)
    route = dict(as_of=d, max_lag=12, rows={"all vessels":{"Suez":{"relative":.1}, "World":{"relative":-.2}}})
    w = dict(distinct=26, anchor="Trial", mapped=.03, weekday=.02, aligned=.01)
    p = dict(id="demo", name="Demo", as_of=d, max_lag=1, state="current", latest={"alignment":{"28d":w}})
    lines = ["ALT DATA "+d, build.corridor_line(route, today),
             build.release_line(releases.update({}, {}, stamp), today), *build.calendar_lines([p])]
    cash = [dict(end=d, windows=[dict(days=5, valid=7, possible=8, share=-.01, pct=25)])]
    panel = dict(id="tw_foreign", as_of=d, expected=d, overdue=0, cash_share=cash,
                 cash_expires_at=(stamp+dt.timedelta(hours=4)).isoformat())
    def fetch(path, **kwargs):
        if path == "alt-data/alt_summary.txt":
            return "\n".join(lines)
        if path == "asiaflows-data/asiaflows.json":
            return dict(built_at=str(stamp), series=[panel])
        raise OSError("offline")
    monkeypatch.setattr(deskpack, "get", fetch)
    monkeypatch.setattr(deskpack, "sgt_today", lambda: today)
    load = deskpack.asia_cash
    monkeypatch.setattr(deskpack, "asia_cash", lambda t: load(t, stamp))
    monkeypatch.setattr("builtins.open", mock_open())
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda mod:None))
    monkeypatch.setattr(bundle.importlib.util, "spec_from_file_location", lambda *a:spec)
    monkeypatch.setattr(bundle.importlib.util, "module_from_spec", lambda spec:deskpack)
    body = bundle.deskpack()
    assert any(f"{len(lines)-1} summary lines, 0 dated lines past their publication lag" in line for line in body)
    for key in ("Demo calendar", "world export tonnes -20.0%", "US release checks", "TWSE "+d+" -1.000%"):
        hits = [line for line in body if key in line]
        assert len(hits)==1 and d in hits[0] and len(hits[0]) < 360
    assert deskpack.alt_data(today+dt.timedelta(days=13))[1] == 3
