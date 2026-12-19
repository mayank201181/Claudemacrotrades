"""C9 passes through the real pack into 2g once. No external reads."""
import datetime as dt

from altdata import build
from altdata.sources import customs
from scripts.bundle import bundle
from scripts.deskpack import deskpack


def test_customs_as_of_and_bundle(monkeypatch):
    sgt = customs.SGT
    released = dt.datetime(2026, 12, 8, 7, 50, tzinfo=sgt)
    expiry = dt.datetime(2027, 1, 8, 7, 50, tzinfo=sgt)
    day = dt.date(2026, 11, 20)
    latest = customs.compare(day, released, expiry, {"exports": -5}, {"exports": 0},
                             {"exports": "Exports"}, "https://www.customs.go.jp/", released)
    spec = next(s for s in build.SERIES if s["id"] == "jp_flash20")
    line = build.summary_line(dict(spec, as_of=str(day), latest=latest, max_lag=(expiry.date()-day).days,
                                   state="current", read=build.read(spec, {"latest": latest})))
    text = f"ALT DATA {released.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%MZ} (built today)\n{line}\n"
    def read(path, *args, **kwargs):
        if path == "alt-data/alt_summary.txt":
            return text
        raise OSError
    monkeypatch.setattr(deskpack, "get", read)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    out = "\n".join(bundle.deskpack(expiry - dt.timedelta(minutes=1)))
    assert out.count("Japan Customs trade, days 1–20") == 1
    assert "as of 2026-11-20 (released 2026-12-08)" in out
    assert "JPY YoY (Δ vs 2026-10-20) · Exports -5.0% (-5.0pp)" in out
    stale = "\n".join(bundle.deskpack(expiry))
    assert "STALE by 1 day, withheld" in stale and "Exports -5.0%" not in stale
    assert "unverified" in deskpack.alt_data(released - dt.timedelta(seconds=1))[0][0]
    text = text.replace("Δ vs 2026-10-20", "Δ vs 2026-10-10")
    assert "unverified" in deskpack.alt_data(released)[0][0]
