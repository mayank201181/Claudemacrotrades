"""A series whose publisher does not answer keeps its last published value, dated; flash releases never do."""
import datetime as dt

from altdata import build
from altdata.sources import moea_orders

TODAY = dt.date(2026, 12, 28)


def boom():
    raise RuntimeError("403")


def spec(**kw):
    return dict(dict(id="x", name="X", group="G", country="US", kind="level", unit="u", better="up", max_lag=10,
                     source="s", url="http://x", why="w", fetch=boom), **kw)


def prior(day="2026-12-20", **kw):
    return dict(dict(id="x", kind="level", unit="u", url="http://x", latest={"date": day}, hist=[], read="old read",
                     state="current", age_days=0), **kw)


def run(monkeypatch, s, p):
    monkeypatch.setattr(build, "SERIES", [s])
    return build.build(TODAY, {"x": p} if p else None)


def test_keeps_last_value_and_ages_it(monkeypatch):
    doc, txt = run(monkeypatch, spec(), prior())
    p = doc["series"][0]
    assert p["as_of"] == "2026-12-20" and p["age_days"] == 8 and p["state"] == "current" and "error" not in p
    assert doc["errors"] == ["x"] and "publisher did not answer" in txt
    again, _ = run(monkeypatch, spec(), p)
    assert again["series"][0]["read"] == p["read"]  # the note is not repeated


def test_kept_value_goes_stale(monkeypatch):
    doc, _ = run(monkeypatch, spec(), prior("2026-12-01"))
    assert doc["series"][0]["state"] == "STALE by 17 days"


def test_no_usable_prior_stays_an_error(monkeypatch):
    for p in (None, prior(error="x"), prior(unit="other"), prior("2027-01-05"), {"id": "x"}):
        doc, _ = run(monkeypatch, spec(), p)
        assert doc["series"][0]["error"] == "RuntimeError: 403" and "as_of" not in doc["series"][0]


def test_flash_is_never_kept(monkeypatch):
    doc, _ = run(monkeypatch, spec(kind="flash", fetch=lambda cutoff: boom()), prior(kind="flash"))
    assert "error" in doc["series"][0]


def test_newer_of_seed_and_prior_wins(monkeypatch):
    orders = next(s for s in build.SERIES if s["id"] == "tw_orders")
    s = dict(orders, id="x", fetch=boom)
    old = prior("2026-10-31", unit=s["unit"], url=s["url"])
    doc, _ = run(monkeypatch, s, old)
    seeded = max(moea_orders.parse(moea_orders.SEED.read_bytes()).index).isoformat()
    assert doc["series"][0]["as_of"] == seeded >= "2026-11-30"
    newer = prior("2026-12-20", unit=s["unit"], url=s["url"])
    assert run(monkeypatch, s, newer)[0]["series"][0]["as_of"] == "2026-12-20"
