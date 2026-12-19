"""2g receives the same dated risk lines as the two direct desk-pack readers."""
import datetime as dt

from scripts.bundle import bundle
from scripts.deskpack import deskpack

D, PRIOR = "2026-12-21", "2026-12-14"
RELEASE = dt.datetime.fromisoformat("2026-12-23T20:30:00+00:00")
NEXT = dt.datetime.fromisoformat("2026-12-30T20:30:00+00:00")
UST = "UST2 UST5 UST10 ULTRA10 BOND ULTRA".split()
FX = "EUR JPY GBP CHF CAD AUD NZD MXN BRL ZAR".split()


def fixture():
    x = {"d": D, "from": PRIOR,
         "usd": {"lev": {"G10": {"usd": -2000000000, "chg": 500000000},
                         "EM": {"usd": 0, "chg": -1000000000}, "missing": [],
                         "total": {"usd": -2000000000, "chg": -500000000}}},
         "ust": {"lev": {k: {"dv01": -1e6, "dv01_chg": 2e6, "ty": -3e3, "ty_chg": 4e3}
                         for k in UST + ["total"]}},
         "wedge": {k: {"lev": {"net": 0, "chg": -42}} for k in ("EUR", "JPY", "UST10")}}
    return {"meta": {"report_date": D, "expected_report": D, "generated": RELEASE.isoformat(),
                     "expected_release_utc": RELEASE.isoformat(), "next_release_utc": NEXT.isoformat(),
                     "exposures": x},
            "rows": [{"key": k, "report": "tff", "d": D, "g": {"lev": {"net": 0}}} for k in UST+FX]}


def test_bundle_forwards_once_with_clock_gate(monkeypatch):
    doc = fixture()

    def get(path, **kwargs):
        if path == "cftc-data/cftc.json":
            return doc
        raise OSError("offline")

    monkeypatch.setattr(deskpack, "get", get)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    expected = deskpack.cftc_line(RELEASE).splitlines()
    risk = [line for line in expected if line.startswith(("C USD ·", "C UST ·", "C WEDGE ·"))]
    assert len(risk) == 3 and all(D in s and PRIOR in s and "Δ" in s and len(s) <= 240 for s in risk)
    assert "G10 -2.00 (Δ +0.50)" in risk[0] and "total -2.00 (Δ -0.50)" in risk[0]
    assert "$m/bp -1.00 (Δ +2.00)" in risk[1] and "TY k (6½y proxy) -3.00 (Δ +4.00)" in risk[1]
    assert "EUR" in risk[2] and "Δ -42" in risk[2] and "—" not in risk[2]
    for now in (RELEASE, NEXT-dt.timedelta(seconds=1)):
        edition = bundle.deskpack(now)
        assert all(edition.count(line) == 1 for line in risk)
    for now in (RELEASE-dt.timedelta(seconds=1), NEXT):
        text = "\n".join(bundle.deskpack(now))
        assert "stale or unverified release" in text
        assert not any(line in text for line in risk)
    doc["meta"]["exposures"]["from"] = "2026-12-16"
    assert "comparisons withheld" in deskpack.cftc_line(RELEASE)


def test_incomplete_baskets_late_rows_invalid_numbers_and_older_publication(monkeypatch):
    doc = fixture()
    monkeypatch.setattr(deskpack, "get", lambda *args, **kwargs: doc)
    doc["meta"]["exposures"]["usd"]["lev"]["missing"] = ["BRL"]
    next(r for r in doc["rows"] if r["key"] == "UST10")["d"] = PRIOR
    doc["meta"]["exposures"]["wedge"]["EUR"]["lev"]["net"] = float("nan")
    line = deskpack.cftc_line(RELEASE)
    assert "G10 -2.00" in line and "EM —" in line and "total —" in line
    assert "EUR —" in line and "UST10 —" in line and "-1.00 (Δ +2.00)" not in line
    doc["meta"].pop("exposures")
    legacy = deskpack.cftc_line(RELEASE)
    assert legacy.startswith("C CFTC · ") and "C USD · " not in legacy
