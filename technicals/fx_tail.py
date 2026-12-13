"""Complete validated NY sessions without changing the frozen indicator kernel."""

from pathlib import Path

import pandas as pd

from hybrid import cnh_repair, duka_guard, ny_fx

from . import data


def offshore(coverage, root, now, *, refresh):
    """Apply the private CNH ledger after all sibling inputs have arrived.

    Keep raw native bars separate. Chart and study readers prefer the states
    overlay, just as for the TRY supplement. A close-only repair is available
    in Hybrid and Vol, never a synthetic range in the Technicals candle panel.
    """
    changed = False
    root = Path(root)
    for row in coverage:
        symbol = row["asset"]
        if symbol not in cnh_repair.SYMBOLS:
            continue
        state = root / "states" / (symbol + ".csv")
        if not row["last"]:
            state.unlink(missing_ok=True)
            continue
        target, week = data.clock(symbol, now)
        end = target.date().isoformat()
        with duka_guard.record(root, symbol) as events:
            path = root / "bars" / (symbol + ".csv")
            native = ny_fx._canonical_rows(path, end, row)
            if not events:
                state.unlink(missing_ok=True)
                continue
            fixed = cnh_repair.load(root, symbol, events, refresh=refresh)
            for event in events:
                day = event["date"]
                native.pop(day, None)
                values = fixed.get(day)
                if values and values[0] is not None and day <= end:
                    source = ny_fx.DUKA if event["action"] == "verified_bi5" else ny_fx.YAHOO
                    native[day] = ny_fx.Bar(*values, source)
        if not native:
            state.unlink(missing_ok=True)
            row.update(state_first="", state_last="", state_rows=0, last="", first="", rows=0,
                       status="unavailable", reason="Offshore sessions quarantined")
        else:
            frame = pd.DataFrame.from_dict(native, orient="index", columns=ny_fx.Bar._fields)
            frame = frame.sort_index().rename_axis("date")
            data.atomic_csv(frame, state, index=True)
            latest = frame.index[-1]
            row.update(state_first=frame.index[0], state_last=latest, state_rows=len(frame),
                       status="fresh" if latest == end else "stale")
            if latest == end:
                row["last_week"] = week.date().isoformat()
            tag = " (verified BI5 or Yahoo 60m exceptions in private ledger)"
            if not row["source"].endswith(tag):
                row["source"] += tag
        changed = True
    if changed:
        data.atomic_csv(pd.DataFrame(coverage), root / "coverage.csv")


def complete(coverage, root, now):
    offshore(coverage, root, now, refresh=True)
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
