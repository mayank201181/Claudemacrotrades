"""Supplement a missing USD/TRY NY close with a validated, single-vendor FX candle."""

from pathlib import Path

import pandas as pd

from hybrid import ny_fx

from . import data


def complete(coverage, root, now):
    symbol = "USDTRY"
    row = next((r for r in coverage if r["asset"] == symbol), None)
    if not row or not row["last"]:
        return {}
    root = Path(root)
    target, week = data.clock(symbol, now)
    day = target.date().isoformat()
    ledger = root / "fx-supplements"
    recorded = ny_fx.read_panel(ledger, symbol)
    # Only the current completed session can enter the sparse private ledger.
    # Require actual hourly OHLC and sufficient same-pair cross-provider overlap.
    if (row["last"] < day and day not in recorded
            and row["source"].startswith("Dukascopy BID hourly -> 17:00")):
        panel, _ = ny_fx._hourly_panels(
            symbol, root, now, {ny_fx.YAHOO}, observed_session=day
        )
        if day in panel:
            recorded[day] = panel[day]
            ny_fx._write_panel(ledger, symbol, recorded)
    if not recorded:
        return {}
    # Keep original native files and native coverage intact. Studies and charts
    # already prefer states/. A newly completed native session wins every overlap.
    native = ny_fx._canonical_rows(root / "bars" / f"{symbol}.csv", day, row)
    if not native or max(native) != row["last"]:
        raise ValueError(f"{symbol}: native coverage and private bars disagree")
    missing = {d: bar for d, bar in recorded.items() if d <= day and d not in native}
    state = root / "states" / f"{symbol}.csv"
    if not missing:
        state.unlink(missing_ok=True)
        return {}
    merged = {**native, **missing}
    frame = pd.DataFrame.from_dict(merged, orient="index", columns=ny_fx.Bar._fields)
    frame = frame.sort_index().rename_axis("date")
    data.atomic_csv(frame, state, index=True)
    latest = frame.index[-1]
    row.update(state_first=frame.index[0], state_last=latest, state_rows=len(frame))
    if latest == day:
        row.update(status="fresh", last_week=week.date().isoformat())
    data.atomic_csv(pd.DataFrame(coverage), root / "coverage.csv")
    return {"asset": symbol, "last": latest, "source": merged[latest].source,
            "supplemented_sessions": len(missing)}
