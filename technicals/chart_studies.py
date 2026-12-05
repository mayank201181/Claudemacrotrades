"""Private chart series indexed by the same completed bars as the A51 release."""

import numpy as np

from .indicators import CATALOG, evaluate


# For oscillators whose plotted line is the published reading, the reader uses
# "reading" directly. The remaining entries give price levels or additional lines.
LINES = {
    "rsi": (),
    "macd": ("macd", "macd_signal", "macd_hist"),
    "bollinger": ("bb_lower", "bb_mid", "bb_upper"),
    "donchian20": ("lower", "upper"),
    "donchian55": ("lower", "upper"),
    "sma50200": ("sma50", "sma200"),
    "sma535": ("sma5", "sma35"),
    "ichimoku": ("tenkan", "kijun", "cloud_a", "cloud_b"),
    "outside": (),
    "stochastic": ("stoch_d",),
    "adx": ("plus_di", "minus_di"),
    "td": (),
    "sar": ("sar",),
    "supertrend": ("supertrend",),
    "ema2050": ("ema20", "ema50"),
    "stretch200": ("sma200",),
    "highlow52": ("prior_year_high", "prior_year_low"),
    "keltner": ("keltner_lower", "ema20", "keltner_upper"),
    "cci": (),
    "willr": (),
    "contraction": (),
    "reversal": (),
    "momentum12": (),
}


def _levels(series):
    values = series.to_numpy(dtype=float)
    return np.where(np.isfinite(values), np.round(values, 9).astype(object), None).tolist()


def _readings(series):
    # Match A51 _latest_cell: Python round, including its tie behavior and
    # public magnitude limit. Component lines have no such magnitude limit.
    return [round(v, 6) if abs(v) <= 1_000_000 else None for v in series.tolist()]


def build_chart_studies(frame, timeframe):
    """Evaluate the complete native history before selecting any chart window.

    Every numeric column aligns one-to-one with the archive's bar dates.
    Event lists contain indices into that same history, including simultaneous
    events even when the study's normalized reading is unavailable.
    """
    if frame is None or frame.empty:
        return {info["id"]: {
            "reading": [], "lines": {name: [] for name in LINES[info["id"]]},
            "events": {flag: [] for flag in info["flags"]},
        } for info in CATALOG}

    # JSON-restored close-only history can have all-null object columns. A51
    # normally reads those candle fields from CSV as floating NaNs.
    bars = frame[["high", "low", "close"]].astype(float, copy=False)
    components, tapes = evaluate(bars, timeframe)
    # A51 uses the prior channel for Donchian and EMA20 ± two ATR10 for Keltner.
    # Reuse the evaluated components without introducing any new lookback/seed.
    components["keltner_lower"] = components["ema20"] - 2 * components["atr10"]
    components["keltner_upper"] = components["ema20"] + 2 * components["atr10"]
    studies = {}
    for study, tape in tapes.items():
        lines = {}
        if study in ("donchian20", "donchian55"):
            period = study.removeprefix("donchian")
            lines["upper"] = _levels(components["hi" + period].shift())
            lines["lower"] = _levels(components["lo" + period].shift())
        else:
            lines = {name: _levels(components[name]) for name in LINES[study]}
        if study == "keltner":
            # A close-only EMA is available to the EMA study. The channel itself
            # has no center to draw until its true-range bands are available.
            lines["ema20"] = _levels(components["ema20"].where(components["atr10"].notna()))
        studies[study] = {
            "reading": _readings(tape.reading),
            "lines": lines,
            "events": {flag: np.flatnonzero(series).tolist() for flag, series in tape.flags.items()},
        }
    return studies


def validate_published_frame(studies, card_rows, frame, asset):
    """Check every available chart's final reading and events against its A51 card."""
    if studies.keys() != LINES.keys() or studies.keys() != card_rows.keys():
        raise ValueError(f"{asset} {frame}: chart and published study sets disagree")
    lengths = {len(study["reading"]) for study in studies.values()}
    if len(lengths) != 1:
        raise ValueError(f"{asset} {frame}: inconsistent study history lengths")
    size = lengths.pop()
    # Some retained cards lack a recoverable native chart; no historic point
    # can be compared then. A null value inside an available history IS checked.
    if size == 0:
        return 0
    for sid, study in studies.items():
        cell = card_rows[sid][frame]
        current_flags = {flag for flag, positions in study["events"].items()
                         if positions and positions[-1] == size - 1}
        if study["reading"][-1] != cell[0] or current_flags != set(cell[2]):
            raise ValueError(f"{asset} {frame} {sid}: chart and published reading or flags disagree")
    return len(studies)
