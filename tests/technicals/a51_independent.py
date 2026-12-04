"""Independent scalar references for A51 check c. No production formula is imported.

The tested API is evaluated only when comparing results. Reference calculations
use chronological loops and explicit trailing intervals, including the displaced
cloud. The oracle keeps its own event/state memory.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def midpoint(high, low, end, size):
    if end < size - 1:
        return np.nan
    start = end - size + 1
    return (max(high[start : end + 1]) + min(low[start : end + 1])) / 2


def scalar_atr(high, low, close, length):
    atr = np.full(len(close), np.nan)
    initial = []
    for i in range(1, len(close)):
        tr = max(
            high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])
        )
        if len(initial) < length:
            initial.append(tr)
            if len(initial) == length:
                atr[i] = sum(initial) / length
        else:
            atr[i] = ((length - 1) * atr[i - 1] + tr) / length
    return atr


def cloud_lines(hi, lo):
    result = {
        key: np.full(len(hi), np.nan)
        for key in ["tenkan", "kijun", "lead_a", "lead_b", "cloud_a", "cloud_b"]
    }
    for t in range(len(hi)):
        fast, slow = midpoint(hi, lo, t, 9), midpoint(hi, lo, t, 26)
        result["tenkan"][t] = fast
        result["kijun"][t] = slow
        result["lead_a"][t] = (fast + slow) / 2
        result["lead_b"][t] = midpoint(hi, lo, t, 52)
        # Reconstruct the two cloud lines visible on bar t directly from the
        # historic source ranges. Skip Chikou look-ahead chart projections.
        origin = t - 26
        result["cloud_a"][t] = (
            midpoint(hi, lo, origin, 9) + midpoint(hi, lo, origin, 26)
        ) / 2
        result["cloud_b"][t] = midpoint(hi, lo, origin, 52)
    return result


def crossed(fast0, slow0, fast1, slow1):
    if not np.isfinite([fast0, slow0, fast1, slow1]).all():
        return 0
    if fast0 <= slow0 and fast1 > slow1:
        return 1
    if fast0 >= slow0 and fast1 < slow1:
        return -1
    return 0


def channel_values(close, high, low, window):
    position = np.full(len(close), np.nan)
    ceiling = np.full(len(close), np.nan)
    floor = np.full(len(close), np.nan)
    for t in range(window, len(close)):
        start = t - window
        ceiling[t], floor[t] = max(high[start:t]), min(low[start:t])
        width = ceiling[t] - floor[t]
        if width:
            position[t] = 100 * (close[t] - floor[t]) / width
    return position, ceiling, floor


class Comparator:
    """Collect errors in each independently specified component, state and event."""

    def __init__(self):
        self.rows = []
        self.events = []

    def numbers(self, tag, family, field, expected, actual, target, also_history=False):
        expected = np.asarray(expected, dtype=np.float64)
        actual = np.asarray(actual, dtype=np.float64)
        left = expected[: target + 1]
        right = actual[: target + 1]
        history = np.isclose(left, right, rtol=1e-8, atol=1e-10, equal_nan=True)
        at_target = bool(
            np.isclose(
                expected[target], actual[target], rtol=1e-8, atol=1e-10, equal_nan=True
            )
        )
        if also_history:
            ok = at_target and history.all()
        else:
            ok = at_target
        self.rows.append(
            dict(
                **tag,
                study=family,
                comparison=field,
                passed=bool(ok),
                target_pass=at_target,
                history_tested=len(history) if also_history else 0,
                history_mismatches=int((~history).sum()) if also_history else 0,
            )
        )

    def flags(self, tag, family, actual, expected, t, mask=None):
        if set(actual) != set(expected):
            raise ValueError(
                f"{family} catalogue differs: {set(actual) ^ set(expected)}"
            )
        for key in expected:
            left = np.asarray(expected[key], dtype=bool)[: t + 1]
            right = np.asarray(actual[key], dtype=bool)[: t + 1]
            live = (
                np.ones(len(left), bool)
                if mask is None
                else np.asarray(mask, dtype=bool)[: t + 1]
            )
            diff = (left != right) & live
            self.rows.append(
                dict(
                    **tag,
                    study=family,
                    comparison=key,
                    passed=bool(not diff.any()),
                    target_pass=bool(left[t] == right[t]),
                    history_tested=int(live.sum()),
                    history_mismatches=int(diff.sum()),
                )
            )
            positive = np.flatnonzero(left & live)
            self.events.append(
                dict(
                    **tag,
                    study=family,
                    event=key,
                    expected=len(positive),
                    observed=int(np.sum(right & live)),
                    last_expected_age=int(t - positive[-1]) if len(positive) else None,
                )
            )


def scalar_td(high, low, close):
    """Enumerate completed setups and a countdown ledger; consuming rows only."""
    n = len(close)
    setup_buy = np.full(n, np.nan)
    setup_sell = setup_buy.copy()
    count_buy = np.full(n, np.nan)
    count_sell = count_buy.copy()
    events = {key: np.zeros(n, bool) for key in ("buy9", "sell9", "buy13", "sell13")}
    reading = np.full(n, np.nan)
    state = np.full(n, np.nan)
    true_high = np.maximum(high, np.r_[close[0], close[:-1]])
    true_low = np.minimum(low, np.r_[close[0], close[:-1]])
    consecutive = 0
    setup_side = 0
    active = 0
    qualifying = []
    ceiling = floor = 0.0
    for t in range(5, n):
        setup_buy[t] = setup_sell[t] = count_buy[t] = count_sell[t] = 0.0
        side = int(np.sign(close[t - 4] - close[t]))  # buy = positive
        prior = int(np.sign(close[t - 5] - close[t - 1]))
        if side and side == setup_side:
            consecutive += 1
        elif side and side == -prior:
            setup_side = side
            consecutive = 1
        else:
            consecutive = setup_side = 0
        if setup_side == 1:
            setup_buy[t] = min(9, consecutive)
        if setup_side == -1:
            setup_sell[t] = min(9, consecutive)
        completed = setup_side if consecutive == 9 else 0
        if completed:
            events["buy9" if completed > 0 else "sell9"][t] = True
        invalidated = (active == 1 and true_low[t] > ceiling) or (
            active == -1 and true_high[t] < floor
        )
        observed = np.isfinite(high[t]) and np.isfinite(low[t])
        if not observed or invalidated or (completed and completed == -active):
            active = 0
            qualifying = []
        # A setup 22 may recycle a still-incomplete countdown on that side.
        if completed or (consecutive == 22 and active and setup_side == active):
            new_ceiling = np.max(true_high[t - 8 : t + 1])
            new_floor = np.min(true_low[t - 8 : t + 1])
            old_width = ceiling - floor
            new_width = new_ceiling - new_floor
            recycle = active == setup_side and (
                consecutive == 22 or old_width <= new_width <= 2 * old_width
            )
            if np.isfinite(new_width) and (not active or recycle):
                active = setup_side
                ceiling, floor = new_ceiling, new_floor
                qualifying = []
        was_active = bool(active)
        if active:
            ordinary = (
                close[t] <= low[t - 2] if active == 1 else close[t] >= high[t - 2]
            )
            if ordinary:
                qualifies13 = len(qualifying) != 12 or (
                    low[t] <= close[qualifying[7]]
                    if active == 1
                    else high[t] >= close[qualifying[7]]
                )
                if qualifies13:
                    qualifying.append(t)
            counts = count_buy if active == 1 else count_sell
            counts[t] = len(qualifying)
            if len(qualifying) == 13:
                events["buy13" if active == 1 else "sell13"][t] = True
                active = 0
                qualifying = []
        if was_active:
            reading[t] = count_buy[t] - count_sell[t]
        else:
            reading[t] = min(9, setup_buy[t]) - min(9, setup_sell[t])
        state[t] = int(events["buy9"][t] or events["buy13"][t]) - int(
            events["sell9"][t] or events["sell13"][t]
        )
    return (
        {
            "td_setup_buy": setup_buy,
            "td_setup_sell": setup_sell,
            "td_count_buy": count_buy,
            "td_count_sell": count_sell,
        },
        reading,
        state,
        events,
    )


def scalar_supertrend(hi, lo, cl, atr10, atr14):
    top = bottom = float("nan")
    direction = 0
    line = np.full(len(cl), np.nan)
    sides = line.copy()
    up = np.zeros(len(cl), bool)
    down = up.copy()
    for t in range(len(cl)):
        if not np.isfinite(atr10[t]):
            direction = 0
            continue
        center = (hi[t] + lo[t]) / 2
        bands = (center + 3 * atr10[t], center - 3 * atr10[t])
        old = direction
        if not old:
            direction = -1
            top, bottom = bands
        else:
            top = bands[0] if cl[t - 1] > top else min(top, bands[0])
            bottom = bands[1] if cl[t - 1] < bottom else max(bottom, bands[1])
            if old == -1 and cl[t] > top:
                direction = 1
                up[t] = True
            if old == 1 and cl[t] < bottom:
                direction = -1
                down[t] = True
        sides[t] = direction
        line[t] = bottom if direction == 1 else top
    return line, sides, (cl - line) / atr14, {"flip_up": up, "flip_down": down}


def independent_draw(com, tag, bars, target, parts, tapes):
    h, l, c = (bars[x].to_numpy(float) for x in ("high", "low", "close"))
    n = len(c)
    atr14 = scalar_atr(h, l, c, 14)
    atr10 = scalar_atr(h, l, c, 10)
    lines = cloud_lines(h, l)

    def validate(study, reading, state, flags):
        tape = tapes[study]
        com.numbers(tag, study, "reading", reading, tape.reading, target, True)
        com.numbers(tag, study, "state", state, tape.state, target, True)
        com.flags(tag, study, tape.flags, flags, target)

    def component(study, name, values):
        com.numbers(tag, study, name, values, parts[name], target, True)

    for name, values in lines.items():
        component("ichimoku", name, values)
    reading = np.full(n, np.nan)
    state = reading.copy()
    flags = {
        key: np.zeros(n, bool)
        for key in (
            "tk_up",
            "tk_down",
            "cloud_up",
            "cloud_down",
            "twist_up",
            "twist_down",
        )
    }
    a, b = lines["cloud_a"], lines["cloud_b"]
    ten, ki = lines["tenkan"], lines["kijun"]
    lead1, lead2 = lines["lead_a"], lines["lead_b"]
    for i in range(1, n):
        tk = crossed(ten[i - 1], ki[i - 1], ten[i], ki[i])
        twist = crossed(lead1[i - 1], lead2[i - 1], lead1[i], lead2[i])
        flags["tk_up"][i] = tk == 1
        flags["tk_down"][i] = tk == -1
        flags["twist_up"][i] = twist == 1
        flags["twist_down"][i] = twist == -1
        if np.isfinite([a[i], b[i]]).all():
            top = max(a[i], b[i])
            bot = min(a[i], b[i])
            distance = max(c[i] - top, 0) + min(c[i] - bot, 0)
            if atr14[i] > 0:
                reading[i] = distance / atr14[i]
            state[i] = int(c[i] > top and ten[i] > ki[i] and c[i] > c[i - 26]) - int(
                c[i] < bot and ten[i] < ki[i] and c[i] < c[i - 26]
            )
            if np.isfinite([a[i - 1], b[i - 1]]).all():
                flags["cloud_up"][i] = c[i] > top and c[i - 1] <= max(
                    a[i - 1], b[i - 1]
                )
                flags["cloud_down"][i] = c[i] < bot and c[i - 1] >= min(
                    a[i - 1], b[i - 1]
                )
    validate("ichimoku", reading, state, flags)
    for win in (20, 55):
        pos, upper, lower = channel_values(c, h, l, win)
        pos = np.clip(pos, 0, 100)
        states = np.sign(c - (upper + lower) / 2)
        validate(
            "donchian" + str(win),
            pos,
            states,
            {"new_high": h > upper, "new_low": l < lower},
        )
    outside = np.full(n, np.nan)
    inside = np.zeros(n, bool)
    nr4 = inside.copy()
    nr7 = inside.copy()
    spreads = h - l
    for t in range(1, n):
        outside[t] = int(l[t] < l[t - 1] and c[t] > h[t - 1]) - int(
            h[t] > h[t - 1] and c[t] < l[t - 1]
        )
        inside[t] = h[t] < h[t - 1] and l[t] > l[t - 1]
        for size, mask in ((4, nr4), (7, nr7)):
            if t >= size - 1:
                mask[t] = all(spreads[t] < spreads[t - j] for j in range(1, size))
    validate(
        "outside",
        outside,
        outside,
        {"outside_up": outside == 1, "outside_down": outside == -1},
    )
    validate(
        "contraction",
        spreads / atr14,
        np.r_[np.nan, np.zeros(n - 1)],
        {"inside_bar": inside, "nr4": nr4, "nr7": nr7},
    )
    td, reading, state, events = scalar_td(h, l, c)
    for field, values in td.items():
        component("td", field, values)
    validate("td", reading, state, events)
    line, direction, reading, flags = scalar_supertrend(h, l, c, atr10, atr14)
    component("supertrend", "supertrend", line)
    component("supertrend", "supertrend_dir", direction)
    validate("supertrend", reading, direction, flags)


def check_missing_td_extrema(draw):
    """Mask a candle in an observed, active countdown while keeping its close."""
    from technicals.indicators import evaluate

    row, tf, frame, target = draw
    frame = frame.iloc[: target + 1]
    hi, lo, cl = (frame[key].to_numpy() for key in ("high", "low", "close"))
    complete = scalar_td(hi, lo, cl)[0]
    tally = complete["td_count_buy"] + complete["td_count_sell"]
    candidates = (
        np.flatnonzero((tally[1:] >= 2) & (tally[1:] <= 10) & (tally[:-1] >= 2)) + 1
    )
    if not len(candidates):
        raise ValueError("missing active countdown for gap test")
    t = int(candidates[0])
    broken = frame.copy()
    broken.loc[frame.index[t], ["high", "low"]] = np.nan
    fields, reading, state, events = scalar_td(
        broken.high.to_numpy(), broken.low.to_numpy(), cl
    )
    parts, tapes = evaluate(broken, tf)
    pairs = [(v, parts[k]) for k, v in fields.items()]
    pairs.extend([(reading, tapes["td"].reading), (state, tapes["td"].state)])
    pairs.extend([(v, tapes["td"].flags[k]) for k, v in events.items()])
    same = all(np.allclose(a, b, equal_nan=True, atol=0, rtol=0) for a, b in pairs)
    setup_preserved = all(
        np.array_equal(fields[k], complete[k], equal_nan=True)
        for k in ["td_setup_buy", "td_setup_sell"]
    )
    return {
        "asset": row.asset,
        "timeframe": tf,
        "date_with_extrema_removed": str(frame.index[t].date()),
        "count_was_active": bool(tally[t - 1] >= 2),
        "gap_cancelled_countdown": bool(
            fields["td_count_buy"][t] + fields["td_count_sell"][t] == 0
        ),
        "close_based_setup_preserved": bool(setup_preserved),
        "all_fields_and_events_match": bool(same),
    }


def main(root, output):
    from a51_indicator_checks import SEED, draw_histories
    from technicals.indicators import evaluate

    comparator = Comparator()
    draws = draw_histories(root)
    for row, tf, frame, target in draws:
        bars = frame.iloc[: target + 1]
        parts, tapes = evaluate(bars, tf)
        independent_draw(
            comparator,
            {"asset": row.asset, "timeframe": tf, "date": str(bars.index[-1].date())},
            bars,
            target,
            parts,
            tapes,
        )
    gap = check_missing_td_extrema(draws[0])
    table = pd.DataFrame(comparator.rows)
    events = pd.DataFrame(comparator.events)
    output.mkdir(exist_ok=True, parents=True)
    table.to_csv(output / "c_independent_comparisons.csv", index=False)
    events.to_csv(output / "c_independent_events.csv", index=False)
    summary = {
        "seed": SEED,
        "draws": len(draws),
        "studies": sorted(table.study.unique()),
        "masked_candle_regression": gap,
        "comparisons": len(table),
        "passed": int(table.passed.sum()),
        "historical_values_or_flags_tested": int(table.history_tested.sum()),
        "historical_mismatches": int(table.history_mismatches.sum()),
        "positive_reference_events": {
            f"{s}.{e}": int(v)
            for (s, e), v in events.groupby(["study", "event"]).expected.sum().items()
        },
    }
    (output / "c_independent_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    print(json.dumps(summary))
    gap_ok = all(
        gap[k]
        for k in [
            "count_was_active",
            "gap_cancelled_countdown",
            "close_based_setup_preserved",
            "all_fields_and_events_match",
        ]
    )
    if (
        not gap_ok
        or not table.passed.all()
        or any(v == 0 for v in summary["positive_reference_events"].values())
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    main(args.private, args.work)
