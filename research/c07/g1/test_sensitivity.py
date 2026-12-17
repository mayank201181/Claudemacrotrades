"""Rebuild the raw vote separately from family counts and flags."""
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import mock_open

from scripts.bundle import bundle
from scripts.deskpack import deskpack
from technicals.h4_digest import matched, render, h4_line
from technicals.indicator_publish import confluence
from technicals.indicators import CATALOG

STAMP = datetime.strptime(str(20261217), "%Y%m%d").replace(tzinfo=timezone.utc)
DAY = str(STAMP.date())


def votes(values):
    cells = {s["id"]: {"D":[1, values.get(s["id"], "neutral"), [], []]} for s in CATALOG}
    # An unrelated flag need not be a state vote.
    cells["rsi"]["D"][2] = [next(iter(catalogue("rsi")["flags"]))]
    return confluence(cells, "D")


def catalogue(key):
    return next(s for s in CATALOG if s["id"] == key)


def test_study_neutral_ties_and_missing_direction():
    assert set(votes({})["without_family"].values()) == {None}
    assert h4_line("Flat", {"confluence":votes({})}).startswith("Flat . 0/0")
    assert votes({"rsi":"bear"})["without_family"]["momentum"] is None
    values = {"rsi":"bear", "cci":"bear", "sma535":"bull"}
    result = votes(values)
    assert result["strength"] == -33.3 and result["net"] != -2
    assert result["without_family"]["momentum"] == [1, 100]
    assert result["without_family"]["trend"] == [-2, -100]
    values["sma50200"] = "bull"
    tied = votes(values)
    assert tied["strength"] == 0 and tied["without_family"]["exhaustion"] == [0, 0]


def test_matched_contracts_and_digest_once(monkeypatch):
    vote = votes({"rsi":"bear", "cci":"bear", "sma535":"bull"})
    earlier = (STAMP - timedelta(hours=4)).isoformat()
    day = dict(daily=DAY, weeklySession=None, status="fresh", weeklyStatus="unavailable")
    a = dict(current=True, last_bar_end_utc=STAMP.isoformat(), confluence=vote,
             underlying="A", calendar_year={"disagrees":True})
    rows = dict(A=a, AA=a, B=dict(a,underlying="B",calendar_year={"disagrees":False}),
                D=dict(a,underlying="D",last_bar_end_utc=earlier), Q=dict(a,underlying="Q",current=False))
    diag = matched(rows)
    assert not matched({"A":a}, earlier)
    assert "4H not current: A" in render(dict(assets={"A":a}, generated_utc=earlier), {})
    assert "2 distinct" in diag and "differ 1/2" in diag and "one family 2/2" in diag
    assert "1 distinct" in matched({**rows, "AA":dict(a,last_bar_end_utc=earlier)})
    conflict = dict(vote, without_family={"momentum":[0,0]})
    for alias in [dict(a,confluence=conflict), dict(a,calendar_year={"disagrees":False})]:
        assert "1 distinct" in matched({**rows, "AA":alias})
    text = render(dict(assets=rows,generated_utc=STAMP.isoformat()), {})
    assert text.count(diag) == 1 and len(text.encode()) < 14_000
    index = dict(as_of=DAY, snapshot_utc=STAMP.isoformat(), assets=[dict(day,id=s,underlying=r["underlying"]) for s,r in rows.items()],
                 confluence={"D":{s:vote for s in rows}})
    def get(path, **kwargs):
        if path == "technicals-data/indicators.json":
            return index
        if path.endswith("h4_digest.txt"):
            return text
        raise OSError("offline")
    monkeypatch.setattr(deskpack, "get", get)
    monkeypatch.setattr(deskpack, "sgt_today", lambda: STAMP.date())
    monkeypatch.setattr(bundle, "get_text", get)
    assert "4/4" in deskpack.technical_checks(STAMP.date(), STAMP)
    index["snapshot_utc"] = (STAMP + timedelta(hours=1)).isoformat()
    assert "STALE" in deskpack.technical_checks(STAMP.date(), STAMP)
    index["snapshot_utc"] = STAMP.isoformat()
    assert "STALE" in deskpack.technical_checks(STAMP.date() + timedelta(days=5))
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda mod:None))
    monkeypatch.setattr(bundle.importlib.util,"spec_from_file_location",lambda *args:spec)
    monkeypatch.setattr(bundle.importlib.util,"module_from_spec",lambda spec:deskpack)
    monkeypatch.setattr("builtins.open",mock_open())
    body = "\n".join(bundle.deskpack(STAMP) + bundle.h4_digest(now=STAMP))
    assert body.count(diag) == 1 and body.count("Raw sign reversals") == 1
    assert "Raw sign reversals" not in "\n".join(bundle.deskpack(STAMP - timedelta(seconds=1)))
    for state in (bundle._h4_state, deskpack._h4_state):
        assert "STALE" in state(text, STAMP + timedelta(hours=4)).split(";")[0]
        assert "STALE" in state(text, STAMP - timedelta(hours=1)).split(";")[0]
