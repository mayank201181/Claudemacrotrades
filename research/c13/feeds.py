"""Replay the two public C11 feeders on completed, instrument-native sessions.

The log of which closes passed each morning's independent fetch is unavailable.
Reconstruct moves from public histories, preserving the published rounding,
threshold and daily cap. Never read the private coverage comparison. Use NY
17:00 on both sides of an FX move, including the prior volatility sample.

An ATR reading needs all three components of one daily high/low/close bar.
Measure its outcome on the same full closing calendar as the other flags.
Those returns can differ from the candle provider's changes, especially
for linked oil and gas futures, Treasury par yields and FX vendor changes.
"""
from __future__ import annotations

from collections import defaultdict
import datetime as dt
import math

import numpy as np
import pandas as pd

from attention import feeds
from attention.score import report
from scripts.angle_sweep import moves as sweep
from scripts.marketpack import marketpack
from scripts.scanner import scanner


# IDs for the same instruments in analogs-data. Keep price and yield units
# distinct. In particular XAU is not the gold future and CNY is not CNH.
ALIASES = {
    "N225": "NKY", "Gold": "GOLD", "Brent": "BRENT", "Silver": "SILVER_FUT",
    "Copper": "COPPER", "HenryHub": "NATGAS", "BTC": "BTCUSD", "IBOV": "BOVESPA",
    "MEXBOL": "MXX", "US 2s10s": "US2Y10Y", "US 5s30s": "US5Y30Y",
    **{f"UST{n}Y": f"US{n}Y" for n in (2, 5, 10, 30)},
}
TECH = {"NKY": "N225", "GOLD": "GOLD_FUT", "RUT": "RTY"}
MOVES = {k: (s.split("|")[0], kind) for k, s, kind in marketpack.ASSETS}
EXTRA = {k: (s, "px") for k, s, _ in sweep.EXTRA}
MOVES.update(EXTRA)
SCANNER = {k: (s.split("|")[0], kind) for k, s, kind, _ in scanner.ASSETS}
STUDIES = ("BB_STREAK", "STRETCH", "RSI", "Z20")
CLOSING_ONLY = {"UST2Y", *(item[0] for item in scanner.SYNTH)}


def _now(day):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(17), scanner.NY).astimezone(scanner.SGT)


def _jse_bars(bars):
    """Remove quote-scale errors before they reach the move, rank or ATR.

    The July 2025 Yahoo index has one close on a different scale and the
    same bad low on the following candle. Use only prior closes to detect
    a factor-of-ten break. A good close with a broken range still settles.
    """
    prior = bars.close.shift().rolling(20, min_periods=5).median()
    valid = prior.isna() | bars.close.between(prior / 10, prior * 10)
    checked = bars.loc[valid].copy()
    checked.loc[checked.high > 10 * checked.low, ["high", "low"]] = np.nan
    return checked


def _load(ctx):
    """Use packed closes first. The ATR metric additionally requires genuine ranges."""
    from .prices import yahoo

    keys, ranges = {}, {}
    for label, (ticker, kind) in (SCANNER | MOVES).items():
        symbol = ALIASES.get(label, label)
        if label == "MOVE":
            # history/listed_replacements.py: ^MOVE identifies an iBoxx
            # series. Keep the intended mapping but exclude that substitute.
            ctx.missing.add("Verified ICE MOVE daily history (Yahoo identity mismatch)")
            keys[label] = symbol
            continue
        tech = TECH.get(symbol, symbol)
        native = f"tech:{tech}"
        key = symbol if symbol in ctx.prices else native
        # Some public FX strips contain only a short partial chart. Prefer
        # their own complete NY roll from Technicals over a shorter strip.
        if ticker.endswith("=X") and native in ctx.prices:
            if "fix" in ctx.sources[key].lower() or len(ctx.prices[key]) < len(ctx.prices[native]):
                key = native
        bars = ctx.bars.get(tech, pd.DataFrame())
        need_range = label in SCANNER and label not in CLOSING_ONLY
        insufficient = bars.empty or len(bars.dropna(subset=["high", "low"])) < 300
        # The Technicals cleaner drops zero-range candles. Scanner accepts
        # those genuine settlements, which still contribute a gap to ATR.
        dropped = len(bars) < len(ctx.prices.get(native, []))
        if ((key not in ctx.prices or (need_range and (insufficient or dropped)))
                and not ticker.endswith("=X") and not ticker.startswith("FRED:")):
            raw = yahoo(ctx, ticker)
            if not raw.empty:
                bars = raw * 100 if kind == "yld" else raw  # Yahoo percent, ctx bp
                native = f"feeds:{symbol}"
        if not bars.empty:
            bars = bars.loc[:ctx.as_of, ["close", "high", "low"]].dropna(subset=["close"])
            if kind == "px":
                bars = bars[bars.close > 0]
            source = f"Yahoo {ticker}"
            if ticker == "^J203.JO":
                bars = _jse_bars(bars)
                source += " · exclude 10× scale breaks in closes and ranges"
            if native not in ctx.prices and not bars.empty:
                ctx.add_price(native, bars.close, scanner.unit(kind), source)
            if key not in ctx.prices:
                key = native
            if need_range:
                full = bars.dropna()
                if len(full) >= 300:
                    ranges[label] = (native, full)
        if need_range and label not in ranges:
            ctx.missing.add(f"Scanner {label} STRETCH needs 300 daily high/low bars")
        if key not in ctx.prices:
            ctx.missing.add(f"Feeds {label} missing {ticker} completed closes")
        keys[label] = key if key in ctx.prices else symbol
    for label, a, b, *_ in scanner.SYNTH:
        key = ALIASES[label]
        if key not in ctx.prices and keys[a] in ctx.prices and keys[b] in ctx.prices:
            values = (ctx.prices[keys[a]] - ctx.prices[keys[b]]).dropna()
            ctx.add_price(key, values, "bp", f"{a} minus {b} on common dates")
        keys[label] = key
    return keys, ranges


def _bars(ranges, kind):
    """Scanner yields in percent, with spreads allowed to cross zero."""
    if isinstance(ranges, pd.Series):
        ranges = pd.DataFrame(dict(close=ranges, high=ranges, low=ranges))
    if kind == "yld":
        ranges = ranges / 100
    else:
        # As in scanner.yahoo_bars, no log moves through a nonpositive close.
        ranges = ranges[ranges.close > 0]
    return [(d.date().isoformat(), c, h, lo) for d, c, h, lo in
            ranges[["close", "high", "low"]].itertuples(name=None)]


def _runs(dates, excluded=()):
    """Do not interpret an archive break as a one-day move (e.g. UST 30Y)."""
    delta = np.diff(np.asarray(dates, dtype="datetime64[D]"))
    gaps = np.flatnonzero(delta > np.timedelta64(14, "D")) + 1
    start = 0
    for stop in sorted(set(gaps).union(excluded)):
        yield slice(start, stop)
        start = stop + int(stop in excluded)
    yield slice(start, len(dates))


def _single(label, kind, bars, studies, sessions=None):
    """Native causal indicator paths. Slice the path *before* the dated C11 call."""
    for section in _runs([r[0] for r in bars]):
        if section.stop - section.start >= 300:
            yield from _scan(label, kind, bars[section], studies, sessions)


def _scan(label, kind, bars, studies, sessions):
    readings = {}
    _, _, _, flags, _ = scanner.conditions(label, dict(kind=kind, rows=bars), readings)
    stamps = [r[0] for r in bars]
    for study in studies:
        dates, values = stamps, readings[study]
        signs = np.asarray(flags[study])
        signs[:299] = 0  # scanner.load_history
        if study == "STRETCH" and sessions is not None:
            # Some outright closes have no verified range. Exclude an ATR
            # window crossing such a hole and restore the missing lag slots.
            slots = sessions[(sessions >= stamps[0]) & (sessions <= stamps[-1])]
            loc = slots.get_indexer(pd.to_datetime(stamps))
            if (loc < 0).any():
                raise ValueError("Scanner session mismatch")
            dates = slots.strftime("%Y-%m-%d").tolist()
            values, aligned = [None] * len(slots), np.zeros(len(slots), dtype=int)
            for j in np.flatnonzero(loc[20:] - loc[:-20] == 20) + 20:
                values[loc[j]], aligned[loc[j]] = readings[study][j], signs[j]
            signs = aligned
        for i in np.flatnonzero(signs):
            prefix = slice(max(0, i - 756), i + 1)
            samples = {(label, study): (dates[prefix], values[prefix])}
            # The legacy verdict is not an input to the score, nor a filter.
            flag = dict(asset=label, signal=study, dir=int(signs[i]), verdict=None)
            yield from feeds.extremes([flag], [], samples, _now(dates[i]))["rows"]


def _pair(a, b, sign, series):
    """Pre-screen a pair on contemporaneous gaps, then run the actual pair scanner.

    It needs 400 shared dates for admission and 80 bars to start recording gaps.
    The last 837 common dates reconstruct all 757 readings consumed by C11.
    """
    if a not in series or b not in series:
        return
    right = {r[0]: r for r in series[b]["rows"]}
    left = [r for r in series[a]["rows"] if r[0] in right]
    for section in _runs([r[0] for r in left]):
        if section.stop - section.start >= 400:
            yield from _pair_run(a, b, sign, series, left[section], right)


def _pair_run(a, b, sign, series, left, right):
    both = {a: left, b: [right[r[0]] for r in left]}
    moves = {leg: scanner.moves(series[leg]["kind"], [r[1] for r in rows]) for leg, rows in both.items()}
    for i in range(399, len(left)):
        xa, xb = (moves[k][i - 59:i + 1] for k in (a, b))
        ma, mb = sum(xa) / 60, sum(xb) / 60
        va, vb = sum((x - ma)**2 for x in xa) / 60, sum((x - mb)**2 for x in xb) / 60
        if va <= 0 or vb <= 0:
            continue
        za, zb = (sum(x[-20:]) / (math.sqrt(v) * math.sqrt(20)) for x, v in ((xa, va), (xb, vb)))
        if abs(za - sign * zb) < scanner.PAIR_Z:
            continue
        corr = sum((x - ma) * (y - mb) for x, y in zip(xa, xb)) / 60 / math.sqrt(va * vb)
        if corr * sign < scanner.PAIR_CORR:
            continue
        window = {k: dict(kind=series[k]["kind"], rows=rows[max(0, i - 836):i + 1])
                  for k, rows in both.items()}
        samples = {}
        flags, _ = scanner.pair_scan(window, samples)
        if flags:
            yield from feeds.extremes(flags, [], samples, _now(left[i][0]))["rows"]


def _cot(history, spec, as_of, source=""):
    """Gate on 157 weekly points as in scanner.cftc_scan, score on C11's last 156."""
    from .cftc import is_early_close, release_date

    label, dataset, code, group, price, sign = spec
    column = {"lev_money": "lev", "asset_mgr": "am", "m_money": "mm"}[group]
    key = f"{dataset}:{code}:{group}"
    weeks, raw = {}, {}
    for d, value in zip(history["d"], history.get(column, [])):
        if d > as_of or value is None or not math.isfinite(value):
            continue
        # Wednesday replaces Monday in the chart only after Wednesday arrives.
        weeks[dt.date.fromisoformat(d).isocalendar()[:2]] = value
        raw[d] = [value, 0]
        if len(weeks) < 157:
            continue
        published = release_date(d, report="disagg" if column == "mm" else "tff")
        if not published or published.isoformat() > as_of:
            continue
        if .05 < scanner.pct_rank(list(weeks.values())[-157:], value) < .95:
            continue
        # Keep both reports per week where present for the nearest-week delta.
        tail = {k: raw[k] for k in list(raw)[-314:]}
        samples = {}
        reports = scanner.cftc_scan({key: tail}, {}, samples)
        flags = [r for r in reports if r.get("flag") and r["label"] == label]
        for row in feeds.extremes([], flags, samples, _now(published.isoformat()))["rows"]:
            # NY 15:30 release. Earlier settlements and Tokyo use the next close.
            if row["stale"]:
                continue
            fx = SCANNER[price][0].endswith("=X") and price != "USDBRL" and "fix" not in source.lower()
            same_day = fx or price == "DXY" or (price in {"VIX", "SPX", "NDX"} and not is_early_close(published))
            available = published + dt.timedelta(days=int(not same_day))
            direction = (1 if row["signal"] in ("HIGH", "EXTREME HIGH", "SURGE") else -1) * sign
            yield row, published.isoformat(), available.isoformat(), direction


def _moves_for(label, symbol, kind, close):
    yld = kind == "yld"
    extra = label in EXTRA
    # The packed yield curve is rebased to zero. A fixed offset keeps
    # sweep.changes' positive-price guard from deleting a valid bp move.
    if yld:
        close = (close + 10_000) / 100
    dates = close.index.date
    changes = sweep.changes(list(zip(dates, close)), yld)
    history = [(d.isoformat(), change) for d, change in zip(dates[1:], changes)]
    for i in range(20, len(changes)):
        if dates[i + 1].weekday() >= 5 or (not extra and dates[i].weekday() >= 5):
            continue
        if not extra and i < 28:  # marketpack.price_stats requires 30 closes
            continue
        prior = slice(max(0, i - sweep.WINDOW), i)
        sd = sweep.sd(changes[prior])
        if not sd or not math.isfinite(sd):
            continue
        change = changes[i] if extra else round(changes[i], 3)
        z = change / sd
        if abs(z) >= sweep.Z_BIG:
            row = dict(label=label, sym=symbol, chg=change, session=history[i][0], citable=True,
                       z=z, src="yahoo" if extra else "closes_latest")
            yield row, history[prior]


def _move_rows(prices):
    """Rank the available public universe on each date, preserving native ties."""
    ranked = defaultdict(list)
    for label, (symbol, kind) in MOVES.items():
        # Market pack excludes the forming BTC day from its checked set.
        # Its UTC close is not known at this date's NY 17:00 comparison.
        if label not in prices or symbol.endswith("-USD"):
            continue
        close = prices[label]
        # marketpack's price path includes log returns. Do not rank a
        # crossing of zero (WTI, April 2020) as a daily percentage move.
        excluded = np.flatnonzero(close.to_numpy() <= 0) if kind == "px" else ()
        for section in _runs(close.index, excluded):
            for r, sample in _moves_for(label, symbol, kind, close.iloc[section]):
                ranked[r["session"]].append((r, sample))
    for day, rows in sorted(ranked.items()):
        rows.sort(key=lambda item: -abs(item[0]["z"]))
        top = rows[:sweep.MAX_ROWS]
        # The native MIN_ROWS fillers below Z_BIG never pass the C11 adapter.
        samples = {r["label"]: sample for r, sample in top}
        now = _now(day)
        yield from feeds.moves([r for r, _ in top], samples, now, now.isoformat(), sweep.Z_BIG)["rows"]


def _template(tab, label, study):
    return dict(tab=tab, id=label, x=dict(instrument=label, study=study))


def replay(ctx):
    from .cftc import histories

    keys, ranges = _load(ctx)
    # A fixing is usable after publication as the outcome of a positioning
    # report, never as evidence that a NY-close scanner or moves flag fired.
    prices = {label: ctx.prices[key].loc[:ctx.as_of] for label, key in keys.items()
              if label != "MOVE" and key in ctx.prices and "fix" not in ctx.sources[key].lower()}
    for label, (symbol, _) in MOVES.items():
        note = "Forming UTC day excluded from the NY ranking." if symbol.endswith("-USD") else ""
        ctx.map(_template("moves", label, "1D"), keys[label], note=note)
    for row in _move_rows(prices):
        ctx.emit(row, keys[row["id"]])

    series, grouped = {}, defaultdict(list)

    def collect(rows, key, note=""):
        for row in rows:
            grouped[row["obs_date"]].append((row, key, dict(note=note)))

    kinds = {k: v[1] for k, v in SCANNER.items()}
    kinds.update({k: kind for k, _, _, kind, _ in scanner.SYNTH})
    for label, kind in kinds.items():
        key = keys[label]
        native, frame = ranges.get(label, (None, None))
        stretch = f"STRETCH uses {ctx.sources[native]} daily ranges." if native else ""
        for study in STUDIES:
            ctx.map(_template("scanner", label, study), key, note=stretch if study == "STRETCH" else "")
        if label not in prices:
            continue
        bars = _bars(prices[label], kind)
        series[label] = dict(kind=kind, rows=bars)
        close_studies = [s for s in STUDIES if s != "STRETCH" or label in CLOSING_ONLY]
        collect(_single(label, kind, bars, close_studies), key)
        if frame is not None:
            sessions = prices[label].index
            frame = frame.loc[frame.index.isin(sessions)]
            collect(_single(label, kind, _bars(frame, kind), ["STRETCH"], sessions), key, stretch)

    for a, b, sign in scanner.PAIRS:
        pair = "__".join(sorted((a, b)))
        note = f"PAIR_DIV measures {a} relative to {b}. Scanner outcome is {a}."
        ctx.map(_template("scanner", pair, "PAIR_DIV"), keys[a], note=note)
        collect(_pair(a, b, sign, series), keys[a], note)

    history = histories(ctx)
    for spec in scanner.CFTC:
        _, _, code, _, price, sign = spec
        note = f"CFTC release, contract long means quoted {price} {'up' if sign > 0 else 'down'}"
        ctx.map(_template("scanner", price, "CFTC"), keys[price], note=note)
        if code in history:
            source = ctx.sources.get(keys[price], "")
            for row, day, available, direction in _cot(history[code], spec, ctx.as_of, source):
                row["x"]["public_day"] = day
                grouped[day].append((row, keys[price], dict(note=note, available=available, direction=direction)))
        else:
            ctx.missing.add(f"Scanner CFTC {code} net history")
    # Native strongest reading per item, then top 50. Decluster centrally.
    for day, events in sorted(grouped.items()):
        winners = report([e[0] for e in events], day)["rows"]
        for row, key, options in events:
            if row in winners:
                ctx.emit(row, key, **options)
