"""Offline test of closes.py with a stub market pack (no network)."""
import datetime as dt
import json
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import closes  # noqa: E402

SGT = dt.timezone(dt.timedelta(hours=8))


def stub():
    mp = types.SimpleNamespace(FILLED=set())
    mp.NOW = dt.datetime(2026, 12, 14, 22, 4, tzinfo=dt.timezone.utc)
    mp.SGT = SGT
    mp.ASSETS = [("DXY", "DX-Y.NYB", "px"), ("EURUSD", "EURUSD=X", "px"), ("UST10Y", "^TNX", "yld"), ("Brent", "BZ=F", "px"),
                 ("CSI300", "000300.SS|000001.SS", "px"), ("BTC", "BTC-USD", "px")]
    d1, d0, sun = dt.date(2026, 12, 14), dt.date(2026, 12, 11), dt.date(2026, 12, 13)
    mp.A_CHECK = [("DXY", "px", "DX-Y.NYB", "day", d0, dt.date(2026, 12, 10), 0.1, 99.1, 99.0),
                  ("EURUSD", "px", "EURUSD=X", "fx60", d1, d0, 0.2, 1.08, 1.0778),
                  ("UST10Y", "yld", "^TNX", "day", d1, d0, -4.6, 4.883, 4.929),
                  ("Brent", "px", "BZG27.NYM", "fut", sun, d0, -1.8, 83.2, 84.7),
                  ("Silver", "px", "SIH27.CMX", "fut5", d1, d0, -1.2, 41.76, 42.285),
                  ("WTI", "px", "CLG27.NYM", "fut5", dt.date(2026, 12, 24), dt.date(2026, 12, 23), 0.3, 84.7, 84.5),
                  ("CSI300", "px", "000001.SS", "day", d1, d0, -0.6, 3629.1, 3652.7)]
    mp.section_a = lambda: ([
        "DXY | 99.100 | 11 Dec close | 1d +0.10% [0.3] | 1w x | 1m x | up | ext 0.1 | z10 0.1 | run +1 | rv 1.00 | "
        "stale by 1 d (last bar 2026-12-11; holiday or late data)",
        "EURUSD | 1.08000 | 15 Dec 06:00 | 1d +0.20% [0.5] | 1w x | 1m x | up | ext 0.1 | z10 0.1 | run +1 | rv 1.00 | "
        "market closed 2026-12-25: last session 2026-12-14, 20d HIGH",
        "A status: 5/6 assets"], 5)
    mp.self_check = lambda: (["SELF-CHECK FAIL UST10Y: 1d -4.60bp in the row, -2.00bp from the 5-day fetch"], 4)
    mp._ny_cut = lambda d: dt.datetime(d.year, d.month, d.day, 22, 0, tzinfo=dt.timezone.utc).timestamp()
    mp._half_day = lambda cal, d: cal == "US" and (d.month, d.day) == (12, 24)
    mp.section_k = lambda: (["## K. FACTS BLOCK", "K1 line"], "curve to 2026-12-14")
    return mp


def test_normal_day():
    mp = stub()
    days = [dt.date(2026, 11, 1) + dt.timedelta(d) for d in range(23)]
    fx = [1.0, 2.0]  # an old jump outside the last 20 sessions does not count
    while len(fx) < 23:
        fx.append(fx[-1] * 1.01)
    mp.FXNY = {"EURUSD": {d.isoformat(): c for d, c in zip(days, fx)}}
    mp.BARS = {"UST10Y": [(0, 0, 0, 0, 4 + 0.05 * (i % 2)) for i in range(30)], "Silver": [(0, 0, 0, 0, 40.0)] * 12,
               "WTI": [(0, 0, 0, 0, 80 + 0.8 * (i % 2)) for i in range(30)]}
    mp.BARS["CSI300"] = mp.BARS["WTI"]  # bars of another index do not stand for it
    parts = closes.build(mp)
    normal = closes.normal_days(mp, parts[1])
    assert normal == {"EURUSD": 1.0, "UST10Y": 5.0, "WTI": 1.0}  # silver has too few bars
    text = closes.render(*parts, len(mp.ASSETS), normal)
    assert "EURUSD 1.0% · UST10Y 5.0bp · WTI 1.0%" in text.splitlines()
    assert "## NORMAL DAY" not in closes.render(*parts, len(mp.ASSETS))


def test_render():
    mp = stub()
    parts = closes.build(mp)
    text = closes.render(*parts, len(mp.ASSETS))
    lines = text.splitlines()
    row = {ln.split(" | ")[0]: ln.split(" | ") for ln in lines if " | " in ln and ln.split(" | ")[0] in
           ("DXY", "EURUSD", "UST10Y", "Brent", "Silver", "WTI", "CSI300")}
    assert row["EURUSD"][1] == "1.08000" and row["EURUSD"][9] == "agree" and row["EURUSD"][3] == "2026-12-15 06:00 SGT"
    # a holiday row stays citable and carries the reason (22 Dec 2026)
    assert "market closed 2026-12-25: last session 2026-12-14" in row["EURUSD"][10] and "20d HIGH" not in row["EURUSD"][10]
    assert row["UST10Y"][1] == "4.883" and row["UST10Y"][6] == "-4.6bp" and row["UST10Y"][9] == "MISMATCH"
    assert row["Brent"][9] == "MISMATCH" and "WEEKEND" in row["Brent"][10] and "contract BZG27" in row["Brent"][10]
    # a contract at 17:00 New York says it is no settlement (22 Dec 2026: silver -1.2% against -2.3%)
    assert row["Silver"][3] == "2026-12-15 06:00 SGT" and row["Silver"][7] == "17:00 New York price from 5-minute bars, not the settlement"
    assert row["Silver"][9:] == ["agree", "contract SIH27"]
    assert row["WTI"][10] == "contract CLG27; 2026-12-24 closed early: its price is the day's last quote or settlement, not a 17:00 price"
    assert "PROXY" in row["CSI300"][10]
    assert row["DXY"][9] == "MISMATCH" and "stale by 1 d (last bar 2026-12-11; holiday or late data)" in row["DXY"][10]
    assert "(of which 1 stale)" in lines[0]
    assert "## NOT IN THIS FILE (fetch failed or live 24h market): BTC" in lines
    assert "K1 line" in lines and lines[-1] == "END CLOSES 20261215"
    data = json.loads(lines[-2])
    assert [r["check"] for r in data["rows"] if r["label"] == "DXY"] == ["MISMATCH"]
    assert len(data["rows"]) == 7 and data["missing"] == ["BTC"]


if __name__ == "__main__":
    test_render()
    test_normal_day()
    print("ok")
