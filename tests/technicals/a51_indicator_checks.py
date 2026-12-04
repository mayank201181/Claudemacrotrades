"""Reproduce A51 checks b, d and e on a private A49 cache. Python TA-Lib is test-only.

Run from the repository root with its requirements plus TA-Lib==0.6.8 and pandas-ta-classic==0.3.54.
This script emits compact diagnostics. It does not export input prices.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd
import talib
from technicals import data, feeds

SEED = 20261206
OHLC = ["open", "high", "low", "close"]


def load_bars(root, row, tf):
    symbol = row.asset
    frame = pd.read_csv(
        root / "bars" / f"{symbol}.csv", parse_dates=["date"]
    ).set_index("date")
    frame.attrs.update(asset=symbol, asset_class=row.asset_class)
    if tf == "W":
        frame = data.weekly_bars(
            frame, row.last_week if pd.notna(row.last_week) else ""
        )
    return frame[OHLC]


def draw_histories(root):
    """Twenty draws, balanced D/W; dates sampled without regard to the readings."""
    cov = pd.read_csv(root / "coverage.csv").sort_values("asset")
    cov = cov[cov.bar_type.eq("ohlc") & cov.rows.gt(400)]
    random = np.random.default_rng(SEED)
    seen, seen_dates, draws = set(), set(), []
    classes = sorted(cov.asset_class.unique())
    for draw_id in range(20):
        tf = "D" if draw_id % 2 == 0 else "W"
        # Rotate starting class to cover each native unit and trading calendar.
        group = classes[(draw_id // 2 + draw_id % 2) % len(classes)]
        rows = list(cov[cov.asset_class == group].itertuples(index=False))
        rows = [rows[i] for i in random.permutation(len(rows))]
        for row in rows:
            if (row.asset, tf) in seen:
                continue
            bars = load_bars(root, row, tf)
            if len(bars) < 340 or bars.isna().any().any():
                continue
            possible = [
                i
                for i in range(300, len(bars) - 1)
                if str(bars.index[i].date()) not in seen_dates
            ]
            if not possible:
                continue
            t = int(random.choice(possible))
            seen.add((row.asset, tf))
            seen_dates.add(str(bars.index[t].date()))
            draws.append((row, tf, bars, t))
            break
        else:
            raise ValueError(
                f"Insufficient complete data for {group} {tf} draw {draw_id + 1}"
            )
    return draws


def strict_equal(actual, expected):
    return bool(
        np.isclose(actual, expected, rtol=1.0e-6, atol=1.0e-12, equal_nan=False)
    )


def talib_reference(bars):
    high, low, close = (
        np.ascontiguousarray(bars[name], dtype="float64")
        for name in ["high", "low", "close"]
    )
    macd, msig, hist = talib.MACD(close, 12, 26, 9)
    upper, middle, lower = talib.BBANDS(close, 20, 2.0, 2.0, 0)
    k, d = talib.STOCH(high, low, close, 14, 3, 0, 3, 0)
    ref = {
        "rsi14": talib.RSI(close, 14),
        "macd": macd,
        "macd_signal": msig,
        "macd_hist": hist,
        "bb_upper": upper,
        "bb_mid": middle,
        "bb_lower": lower,
        "stoch_k": k,
        "stoch_d": d,
        "adx14": talib.ADX(high, low, close, 14),
        "plus_di": talib.PLUS_DI(high, low, close, 14),
        "minus_di": talib.MINUS_DI(high, low, close, 14),
        "cci20": talib.CCI(high, low, close, 20),
        "willr14": talib.WILLR(high, low, close, 14),
        "sar": talib.SAR(high, low, 0.02, 0.2),
    }
    ref.update({f"atr{n}": talib.ATR(high, low, close, n) for n in [10, 14, 20]})
    ref.update({f"sma{n}": talib.SMA(close, n) for n in [5, 35, 50, 200]})
    ref.update({f"ema{n}": talib.EMA(close, n) for n in [20, 50]})
    return ref


def extra_references(frame, tf, tal):
    """Reference the actual sort readings as well as the underlying lines."""
    import pandas_ta_classic as pta

    hi, lo, cl = (frame[key] for key in ["high", "low", "close"])
    close = cl.to_numpy()
    band = tal["bb_upper"] - tal["bb_lower"]
    cloud, _ = pta.ichimoku(
        hi, lo, cl, tenkan=9, kijun=26, senkou=52, include_chikou=False
    )
    reference = {
        ("part", "cloud_a"): cloud["ISA_9"].to_numpy(),
        ("part", "cloud_b"): cloud["ISB_26"].to_numpy(),
        ("part", "tenkan"): cloud["ITS_9"].to_numpy(),
        ("part", "kijun"): cloud["IKS_26"].to_numpy(),
    }

    def divide(top, bot):
        return np.divide(
            top,
            bot,
            out=np.full(len(close), np.nan),
            where=np.isfinite(bot) & (bot != 0),
        )

    high_cloud = np.maximum(reference["part", "cloud_a"], reference["part", "cloud_b"])
    low_cloud = np.minimum(reference["part", "cloud_a"], reference["part", "cloud_b"])
    roc_len = 252 if tf == "D" else 52
    readings = {
        "rsi": tal["rsi14"],
        "macd": divide(tal["macd_hist"], tal["atr14"]),
        "bollinger": divide(close - tal["bb_lower"], band),
        "sma50200": divide(tal["sma50"] - tal["sma200"], tal["atr14"]),
        "sma535": divide(tal["sma5"] - tal["sma35"], tal["atr14"]),
        "ema2050": divide(tal["ema20"] - tal["ema50"], tal["atr14"]),
        "stretch200": divide(close - tal["sma200"], tal["atr14"]),
        "keltner": divide(close - tal["ema20"], tal["atr10"]),
        "cci": tal["cci20"],
        "willr": tal["willr14"],
        "stochastic": tal["stoch_k"],
        "adx": tal["adx14"],
        "sar": divide(close - tal["sar"], tal["atr14"]),
        "momentum12": np.sign(talib.MOM(close, roc_len)),
        "ichimoku": divide(
            np.maximum(close - high_cloud, 0) + np.minimum(close - low_cloud, 0),
            tal["atr14"],
        ),
    }
    for n in (20, 55):
        dc = pta.donchian(hi, lo, n, n, offset=1)
        lower = dc[f"DCL_{n}_{n}"].to_numpy()
        upper = dc[f"DCU_{n}_{n}"].to_numpy()
        readings[f"donchian{n}"] = np.clip(
            divide(100 * (close - lower), upper - lower), 0, 100
        )
    reference.update({("reading", key): series for key, series in readings.items()})
    # SAREXT encodes the falling regime by returning the negative of the
    # ordinary stop line. Comparing to SAR also works with negative yields.
    signed = talib.SAREXT(hi.to_numpy(), lo.to_numpy())
    direction = np.where(
        tal["sar"] == 0, np.nan, np.where(signed == tal["sar"], 1.0, -1.0)
    )
    direction[~np.isfinite(signed)] = np.nan
    reference["state", "sar"] = direction
    return reference


def prefix_matches(full, prefix):
    return bool(
        np.allclose(
            full.iloc[: len(prefix)], prefix, rtol=1e-12, atol=1e-12, equal_nan=True
        )
    )


def library_and_prefix(draws, output):
    from technicals.indicators import evaluate

    lib_rows, prefix_rows, sar_rows = [], [], []
    for row, tf, frame, t in draws:
        parts, tapes = evaluate(frame, tf)
        clipped_parts, clipped_tapes = evaluate(frame.iloc[: t + 1], tf)
        key = {
            "asset": row.asset,
            "timeframe": tf,
            "date": str(frame.index[t].date()),
            "history": t + 1,
        }
        tal = talib_reference(frame)
        extras = extra_references(frame, tf, tal)
        ext = {("talib", key): values for key, values in tal.items()}
        ext.update(extras)
        for (source, field), reference in ext.items():
            target = float(reference[t])
            if source in ("part", "talib"):
                actual = float(parts[field].iloc[t])
            else:
                actual = float(getattr(tapes[field], source).iloc[t])
            error = abs(actual - target)
            lib_rows.append(
                dict(
                    **key,
                    component=source + "." + field,
                    absolute_error=error,
                    relative_error=error / abs(target) if target else None,
                    passed=strict_equal(actual, target),
                )
            )
        directions = extras["state", "sar"][: t + 1]
        previous = np.r_[np.nan, directions[:-1]]
        valid = np.isfinite(directions) & np.isfinite(previous)
        for flag, sign in [("flip_up", 1.0), ("flip_down", -1.0)]:
            reference = (directions == sign) & (previous == -sign)
            actual = tapes["sar"].flags[flag].iloc[: t + 1].to_numpy(dtype=bool)
            sar_rows.append(
                dict(
                    **key,
                    flag=flag,
                    positive=int(reference[valid].sum()),
                    mismatches=int(np.count_nonzero(reference[valid] != actual[valid])),
                )
            )
        for field, series in parts.items():
            passed = prefix_matches(series, clipped_parts[field])
            prefix_rows.append(dict(**key, field="component." + field, passed=passed))
        for name, original in tapes.items():
            prefix = clipped_tapes[name]
            reading = prefix_matches(original.reading, prefix.reading)
            state = prefix_matches(original.state, prefix.state)
            # All historic flags/ages before the check-date must also be unchanged.
            flags = set(original.flags) == set(prefix.flags) and all(
                np.array_equal(
                    np.asarray(series.iloc[: t + 1]), np.asarray(prefix.flags[f])
                )
                for f, series in original.flags.items()
            )
            prefix_rows.append(
                dict(
                    **key,
                    field="study." + name,
                    passed=bool(reading and state and flags),
                )
            )
    lib = pd.DataFrame(lib_rows)
    prefix = pd.DataFrame(prefix_rows)
    lib.to_csv(output / "b_talib_comparisons.csv", index=False)
    prefix.to_csv(output / "d_prefix_checks.csv", index=False)
    pd.DataFrame(sar_rows).to_csv(output / "b_sar_flips.csv", index=False)
    return lib, prefix


def aggregate(frame):
    return np.asarray(
        [frame.open.iloc[0], frame.high.max(), frame.low.min(), frame.close.iloc[-1]]
    )


def week_proof(root, row, friday, daily, weekly):
    monday = friday - pd.Timedelta(days=4)
    full_week = daily.loc[monday:friday]
    fx = row.instrument_type == "spot_fx"
    if fx:
        if row.source.startswith("Dukascopy"):
            hourly = feeds.duka_frame(row.asset, root)
        elif "Yahoo" in row.source:
            hourly = feeds.yahoo_frame(row.asset, root, True)[0]
        else:
            raise ValueError(f"Unknown FX source for {row.asset}: {row.source}")
        # Construct boundaries directly in the local timezone. No production FX grouping.
        start = (monday - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(
            "America/New_York"
        )
        end = (friday + pd.Timedelta(hours=17)).tz_localize("America/New_York")
        native = hourly.sort_index()
        native = native[~native.index.duplicated(keep="last")]
        native = native.loc[(native.index >= start) & (native.index < end), OHLC]
        slots = pd.date_range(start, end, freq="h", inclusive="left").tz_convert("UTC")
        valid = (
            native[OHLC].notna().all(axis=1)
            & native.low.gt(0)
            & native.low.le(native[["open", "close"]].min(axis=1))
            & native.high.ge(native[["open", "close"]].max(axis=1))
        )
        dates_ok = (
            len(native) == 120
            and valid.all()
            and native.index.equals(slots)
            and full_week.index.equals(pd.bdate_range(monday, friday))
        )
        evidence = {
            "provider": row.source.split(" ->")[0],
            "source_rows": len(native),
            "first_local": start.isoformat(),
            "end_local_exclusive": end.isoformat(),
            "first_session": monday.date(),
            "last_session": friday.date(),
            "closed_for_holiday": False,
        }
    else:
        calendar_name = data.WEEK_CALENDARS[row.asset]
        cal = xc.get_calendar(
            calendar_name,
            start=monday - pd.Timedelta(days=20),
            end=friday + pd.Timedelta(days=20),
        )
        expected = cal.sessions_in_range(monday, friday)
        if expected.tz is not None:
            expected = expected.tz_localize(None)
        native = full_week
        dates_ok = expected.equals(native.index)
        evidence = {
            "provider": calendar_name,
            "source_rows": len(native),
            "first_local": None,
            "end_local_exclusive": None,
            "first_session": native.index[0].date(),
            "last_session": native.index[-1].date(),
            "closed_for_holiday": len(expected) < 5,
        }
    expected_ohlc = aggregate(native)
    actual = weekly.loc[friday, OHLC].to_numpy(float)
    px_ok = np.allclose(actual, expected_ohlc, rtol=5.0e-12, atol=1.0e-12)
    return dict(
        asset=row.asset,
        week_ending=friday.date(),
        **evidence,
        max_relative_error=float(
            np.max(
                abs(actual - expected_ohlc) / np.maximum(abs(expected_ohlc), 1.0e-12)
            )
        ),
        passed=bool(dates_ok and px_ok),
    )


def weeks(root, output):
    cov = pd.read_csv(root / "coverage.csv").sort_values("asset")
    rng = np.random.default_rng(SEED)
    results = []
    cov = cov.loc[cov.bar_type.eq("ohlc") & cov.rows.gt(400)]
    for fx in [True, False]:
        g = cov.loc[
            cov.instrument_type.eq("spot_fx") if fx else cov.asset.isin(data.EXCHANGES)
        ]
        picks = list(g.itertuples(index=False))
        for index in rng.permutation(len(picks)):
            if len(results) == (5 if fx else 10):
                break
            row = picks[index]
            daily = load_bars(root, row, "D")
            weekly = load_bars(root, row, "W")
            choices = weekly.index[weekly.index >= pd.Timestamp("2015-01-01")]
            if fx and len(results) in (0, 1):
                # Show both offset regimes of the 17:00 NY close.
                months = (12, 1, 2) if not results else (6, 7, 8)
                choices = choices[choices.month.isin(months)]
            if not fx and len(results) == 5:
                # Draw a shortened week where Friday itself was closed and the
                # last available close belongs to an earlier scheduled session.
                sizes = daily.close.resample("W-FRI").size().reindex(choices)
                choices = choices[sizes.eq(4) & ~choices.isin(daily.index)]
            if len(choices) == 0:
                continue
            fri = choices[int(rng.integers(len(choices)))]
            results.append(week_proof(root, row, fri, daily, weekly))
    out = pd.DataFrame(results)
    out.to_csv(output / "e_weekly_bars.csv", index=False)
    return out


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    draws = draw_histories(root)
    lib, prefix = library_and_prefix(draws, output)
    weekly = weeks(root, output)
    sar = pd.read_csv(output / "b_sar_flips.csv")
    result = {
        "sar_history_mismatches": int(sar.mismatches.sum()),
        "sar_positive_events": int(sar.positive.sum()),
        "seed": SEED,
        "talib_wrapper": talib.__version__,
        "talib_c": talib.__ta_version__.decode(),
        "draws": len(draws),
        "reference_components": lib.component.nunique(),
        "reference_comparisons": len(lib),
        "reference_passed": int(lib.passed.sum()),
        "max_relative_error": float(lib.relative_error.max()),
        "max_absolute_error": float(lib.absolute_error.max()),
        "prefix_comparisons": len(prefix),
        "prefix_passed": int(prefix.passed.sum()),
        "weekly_draws": len(weekly),
        "weekly_passed": int(weekly.passed.sum()),
    }
    (output / "bde_summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    if not (
        sar.mismatches.sum() == 0
        and lib.passed.all()
        and prefix.passed.all()
        and len(weekly) == 10
        and weekly.passed.all()
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    run(args.private, args.work)
