"""Synthetic observations only, using publisher field names and report layout."""
import datetime as dt

import pytest

from asiaflows import build as B, sources as S

TODAY = dt.date.fromisoformat("20261219")
END = TODAY - dt.timedelta(days=1)
WEEK = dt.timedelta(weeks=1)


def fpi(day=END, primary="(1)", general="3", far="(5)", vrr="0", fund=73):
    # A Mutual Funds / Debt schemes line must not attach to the bond bucket.
    cells = [day.strftime("%d-%b-%Y"), "Equity", "Stock Exchange", 20, 0, 20, 2, "Rs.100",
             "Primary market &amp; others", 0, 10, "(10)", primary, "Sub-total", 20, 10, 10, 1,
             "Debt-General Limit", "Sub-total", 30, 0, 30, general,
             "Debt-VRR", "Sub-total", 0, 0, 0, vrr,
             "Debt-FAR", "Sub-total", 0, 50, "(50)", far,
             "Mutual Funds", "Debt schemes", 0, 0, 0, 0,
             "Equity schemes", fund*10, 0, fund*10, fund, "Sub-total", fund*10, 0, fund*10, fund,
             "Total", 50+fund*10, 60, fund*10-10, fund-1]
    return "".join(f"<td>{v}</td>" for v in cells)


def test_nsdl_route_reconciliation_and_funds_classification():
    row = S.parse_nsdl(fpi())[str(END)]
    assert (row["equity"], row["debt"], row["debt_inr"], row["total"]) == (1, -2, -20, 72)
    assert row["_equity"] == dict(secondary=2, primary=-1)
    assert row["_debt"] == dict(general=3, far=-5, vrr=0)
    assert S.parse_nsdl(fpi(fund=103))[str(END)]["debt"] == -2
    assert S.parse_nsdl(fpi() + fpi()) == {}
    assert "_equity" not in S.parse_nsdl(fpi(primary="(10)"))[str(END)]
    assert "_equity" not in S.parse_nsdl(fpi().replace("Stock Exchange", "Other"))[str(END)]
    with pytest.raises(ValueError):
        S.parse_nsdl("<td>Reporting Date</td><td>Net Investment (USD bn)</td>" + fpi())


@pytest.mark.parametrize("bad", ["", "--", "na", "nan", "Inf", "(-1)", "3e5"])
def test_nsdl_bad_leg_never_becomes_zero(bad):
    row = S.parse_nsdl(fpi(general=bad))[str(END)]
    assert row["debt"] is row["debt_inr"] is None and "_debt" not in row
    assert row["equity"] == 1 and "_equity" in row
    assert "_equity" not in S.parse_nsdl(fpi(primary=bad))[str(END)]


def test_legacy_carry_never_in_debt_rank_or_window():
    spec = next(s for s in B.SERIES if s["id"] == "in_fpi_debt")
    raw = {str(END-WEEK): {"equity": 1, "debt": 999}, **S.parse_nsdl(fpi())}
    amounts = B.to_usd(spec, {"nsdl": raw}, {})
    assert amounts == [(str(END), -2)]
    rows, gaps = B.align(spec, amounts, set(), raw)
    assert rows == [(str(END-WEEK), None), (str(END), -2)] and gaps == 1
    stats = B.stats(spec, rows, {}, TODAY)
    assert stats["n_obs"] == 1 and stats["hist_start"] == str(END)
    assert stats["sum_short"] is stats["ytd"] is None


def test_legacy_month_rechecked_after_fresh_reports(monkeypatch):
    months = [END.replace(month=m, day=1) for m in range(1, 13)]
    calls = []
    raw = {str(m): {"equity": 1, "debt": 999} for m in months}
    monkeypatch.setattr(B, "START", months[0])
    monkeypatch.setattr(B.time, "sleep", lambda *_: None)
    monkeypatch.setattr(S, "nsdl_latest", lambda: S.parse_nsdl(fpi() + fpi(TODAY)))
    def fetch(d, recheck=False):
        calls.append((d.month, recheck))
        return S.parse_nsdl(fpi(d.replace(day=1)))

    monkeypatch.setattr(S, "nsdl_month", fetch)
    done = {str(m)[:7] for m in months}
    B.nsdl_fill(raw, END, done)
    assert calls[:2] == [(12, False), (11, False)]
    assert [m for m, old in calls if old] == [10, 9, 8, 7]
    assert str(TODAY) not in raw and raw[str(END)]["debt"] == -2
    B.nsdl_fill(raw, END, done)
    assert [m for m, old in calls if old][-4:] == [6, 5, 4, 3]
    assert raw[str(months[0])]["debt"] == 999 and raw[str(months[2])]["debt"] == -2
