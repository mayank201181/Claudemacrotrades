"""Prospective dates only. No forward observations used."""
import exchange_calendars as xc
import pandas as pd

from common import D, END


def schedule():
    turn = pd.Timestamp("2026-12-31")
    cut = pd.Timestamp("2027-03-31")
    dates = xc.get_calendar("XNYS", start="2026-12-20", end="2027-04-30").sessions
    rows = []
    for tag, t in [("SPX breakout", pd.Timestamp("2026-12-24")),
                   ("last observed", END), ("year-end anchor", turn)]:
        start = dates.get_loc(t)
        for n in sorted({1, 2, 5, 10, 21, 42, 63, dates.get_loc(cut) - start}):
            end = dates[start+n]
            legs = [(t, turn), (turn, end)] if t < turn < end else [(t, end)]
            for k, (a, b) in enumerate(legs, 1):
                rows.append(dict(calendar="XNYS", reference=tag, anchor=t, horizon_sessions=n,
                                 end=end, inside_requested_end=end <= cut, leg=k, from_close=a,
                                 to_close=b, sessions=dates.get_loc(b)-dates.get_loc(a),
                                 outcome="known" if b <= END else "pending"))
    q = pd.DataFrame(rows)
    assert (q.groupby(["reference", "horizon_sessions"]).sessions.sum().reset_index()
            .eval("sessions == horizon_sessions").all())
    q.to_csv(D / "cases" / "forward_clock.csv", index=False)


if __name__ == "__main__":
    schedule()
