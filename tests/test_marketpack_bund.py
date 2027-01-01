"""The rates board's German yields are those of the current bond, never mixed with the zero-coupon curve."""
import datetime as dt
import importlib.util
import pathlib

P = pathlib.Path(__file__).resolve().parents[1] / "scripts/marketpack/marketpack.py"
spec = importlib.util.spec_from_file_location("marketpack_bund", P)
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)

DAYS = [(dt.date(2026, 12, 30) - dt.timedelta(days=i)).isoformat() for i in range(200)]


def run(monkeypatch, H, fail=()):
    asked = []

    def get(url, **_k):
        asked.append(url)
        if "BBSSY" not in url or any(f in url for f in fail):
            raise OSError("closed")
        n = int(url.rsplit("=", 1)[1])
        return "\n".join(["head;x"] + [f"{d};3,30;" for d in DAYS[:n]] + ["2026-12-25;.;"]).encode()
    monkeypatch.setattr(mp, "get", get)
    monkeypatch.setattr(mp, "_treasury_month", lambda *_a: {})
    monkeypatch.setattr(mp, "_te_page", lambda *_a: [])
    return [f for f in mp._r_official(H, False) if f.startswith("DE")], [u for u in asked if "BBSSY" in u]


def test_old_curve_is_replaced_whole(monkeypatch):
    H = {("gov", "DE", "10Y"): {d: (3.38, "Bundesbank") for d in DAYS + ["2026-01-05"]}}
    failed, asked = run(monkeypatch, H)
    assert not failed and all(u.endswith("=420") for u in asked)
    assert set(H[("gov", "DE", "10Y")].values()) == {(3.30, mp.BUND_SRC)}
    _f, asked = run(monkeypatch, H)
    assert all(u.endswith("=15") for u in asked)


def test_failed_tenor_keeps_its_history_and_is_named(monkeypatch):
    H = {("gov", "DE", "10Y"): {"2026-12-30": (3.38, "Bundesbank")}}
    failed, _a = run(monkeypatch, H, fail=("WT1010",))
    assert failed == ["DE 10Y Bundesbank (OSError)"]
    assert H[("gov", "DE", "10Y")] == {"2026-12-30": (3.38, "Bundesbank")}


def test_new_month_without_a_file_keeps_last_months_us_closes(monkeypatch):
    def month(_kind, ym):
        if ym == "202701":
            raise mp.urllib.error.HTTPError("u", 404, "Not Found", None, None)
        return {dt.date(2026, 12, 31): {"10YR": 5.21}}
    run(monkeypatch, {})
    monkeypatch.setattr(mp, "_treasury_month", month)
    monkeypatch.setattr(mp, "NOW", dt.datetime(2027, 1, 1, 22, tzinfo=dt.timezone.utc))
    H = {}
    assert not [f for f in mp._r_official(H, False) if f.startswith("US")]
    assert H[("gov", "US", "10Y")]["2026-12-31"][0] == 5.21
    monkeypatch.setattr(mp, "NOW", dt.datetime(2027, 1, 12, 22, tzinfo=dt.timezone.utc))
    assert [f for f in mp._r_official({}, False) if f.startswith("US")]
