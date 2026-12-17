"""C13 outcome tapes and pre-event price features. Keep raw inputs outside git."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import Replay, external
from research.c13.outcomes import GAP, change

AS_OF = "2026-12-16"


def _context(work):
    work = external(work)
    return Replay(work / "inputs", work / "cache", AS_OF)


def _save(ctx):
    # One atomic file so readers cannot mix a tape with another edition's metadata.
    meta = [[s, ctx.units[s], ctx.sources[s]] for s in sorted(ctx.prices)]
    data = {str(i): [ctx.prices[s].index.to_numpy("datetime64[D]").astype(int),
                     ctx.prices[s].to_numpy()] for i, (s, _, _) in enumerate(meta)}
    path = ctx.cache / "daily.npz"
    tmp = path.with_suffix(".partial.npz")
    np.savez(tmp, meta=json.dumps(meta), as_of=ctx.as_of, **data)
    tmp.replace(path)


def load(work):
    """Load the daily C13 tapes from scratch, keyed by mapping.csv outcome."""
    ctx = _context(work)
    with np.load(ctx.cache / "daily.npz", allow_pickle=False) as data:
        if str(data["as_of"]) != ctx.as_of:
            raise ValueError("Wrong price cutoff")
        for i, (symbol, unit, source) in enumerate(json.loads(str(data["meta"]))):
            dates, values = data[str(i)]
            index = dates.astype("datetime64[D]").astype("datetime64[ns]")
            ctx.add_price(symbol, pd.Series(values, index=index), unit, source)
    return ctx


def _books(ctx):
    from research.c13 import cftc, hybrid, prices, technical_prices
    prices.analogs(ctx)
    technical_prices.rates(ctx)
    prices.supplement(ctx)
    for key, _, _, asset, *_ in cftc.MARKETS:
        cftc._target(ctx, key, asset)
    hybrid._crosses(ctx, {"EURBRL", "EURKRW", "EURINR"})
    if "DBA" not in ctx.prices:
        frame = prices.yahoo(ctx, "DBA")
        if not frame.empty:
            ctx.add_price("DBA", frame.close, "%", "Yahoo DBA")


def _market_map(c13):
    m = pd.read_csv(c13 / "mapping.csv", usecols=["outcome", "source", "unit", "sessions", "first", "last"])
    return m.dropna(subset=["sessions"]).drop_duplicates().set_index("outcome", verify_integrity=True)


def prepare(work, c13):
    """Use the same pinned unrestricted Analogs books and public providers as C13."""
    from research.c13 import feeds, technical_prices, trend
    os.environ["ATTENTION_REPLAY"] = "1"
    ctx = _context(work)
    if not ctx.inputs.exists():
        from research.c13.build import fetch
        pins = Path(__file__).parents[1] / "c13" / "editions.json"
        fetch(ctx.inputs, json.loads(pins.read_bytes()))
    _books(ctx)
    technical_prices.exchanges(ctx)
    table = _market_map(c13)
    spots(ctx, table)
    list(trend._frames(ctx))
    feeds._load(ctx)
    clip(ctx, table)
    _save(ctx)
    return ctx


def spots(ctx, table):
    # Recover only the spot sources actually used by C13. Never supplement a
    # missing NY-roll candle with a daily Yahoo FX mark or different provider.
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from research.c13 import technical_prices
    stop, skip_duka = Event(), Event()
    skip_duka.set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = []
        for asset, (group, _) in technical_prices.feeds.assets().items():
            key = "tech:" + asset
            if key not in table.index or asset == "DXY":
                continue
            if group.startswith("FX") or asset in technical_prices.feeds.FX_METALS:
                use = stop if table.at[key, "source"].startswith("Dukascopy") else skip_duka
                jobs.append(pool.submit(technical_prices._spot, ctx, asset, group, use))
        for job in jobs:
            job.result()


def clip(ctx, table):
    for symbol, row in table.iterrows():
        if symbol not in ctx.prices:
            continue
        if (ctx.units[symbol], ctx.sources[symbol]) != (row.unit, row.source):
            raise ValueError(f"Different source for {symbol}")
        ctx.prices[symbol] = ctx.prices[symbol].loc[row["first"]:row["last"]]
        if symbol.startswith("tech:") and symbol[5:] in ctx.bars:
            ctx.bars[symbol[5:]] = ctx.bars[symbol[5:]].loc[row["first"]:row["last"]]


@lru_cache(maxsize=None)
def _released(region: str, day: date):
    """First local publication date for the close, including within-batch observations."""
    from analogs import rates
    from scripts.freshness import is_session

    if region == "H10":
        # C13 enters at the first fixing strictly after the Fed's weekly release.
        when = day + timedelta(days=7 - day.weekday())
        while not is_session("XFED", when):
            when += timedelta(days=1)
        return when + timedelta(days=1)
    for wait in range(1, 60):
        when = day + timedelta(days=wait)
        if region == "EU":
            if is_session("XECB", when):
                return when
        elif rates._published(region, pd.Timestamp(when, tz=rates.CLOSE[region][0])
                              + pd.Timedelta(hours=17)) >= day:
            return when
    raise ValueError(f"Missing release date for {region} {day}")


def release_days(ctx, symbol):
    """First usable market dates, array parallel to the original close index."""
    index = ctx.prices[symbol].index
    code = symbol.split(":")[-1]
    region = "JP" if code.startswith("US_JP_") else code[:2]
    if "Fed H.10" in ctx.sources[symbol]:
        region = "H10"
    elif ctx.units[symbol] != "bp" or region not in ("JP", "UK", "AU", "EU"):
        return index.to_numpy("datetime64[D]")
    return np.array([_released(region, d) for d in index.date], dtype="datetime64[D]")


def momentum(series, unit):
    """Signed MA5 cross and continuous five-session move in trailing 20d risk units."""
    dates = series.index.to_numpy("datetime64[D]").astype(int)
    values = series.to_numpy(dtype=float)
    segment = np.r_[0, np.cumsum(np.diff(dates) > GAP)]
    cross = np.full(len(values), np.nan)
    run5 = np.full(len(values), np.nan)
    if len(values) >= 6:
        means = np.lib.stride_tricks.sliding_window_view(values, 5).mean(axis=1)
        gap = values[4:] - means
        # Rebased rate books can introduce floating point dust on an exact tie.
        signs = np.where(np.isclose(gap, 0., rtol=0., atol=1e-12), 0, np.sign(gap))
        switch = (signs[1:] != signs[:-1]) & (segment[5:] == segment[:-5])
        cross[5:] = np.where(segment[5:] != segment[:-5], np.nan, signs[1:] * switch)
    if len(values) >= 21:
        daily = change(values[:-1], values[1:], unit)
        with np.errstate(all="ignore"):
            risk = np.std(np.lib.stride_tricks.sliding_window_view(daily, 20), axis=1, ddof=1)
            moves = change(values[15:-5], values[20:], unit) / (risk * np.sqrt(5))
        ok = (segment[20:] == segment[:-20]) & (risk > 1e-12) & np.isfinite(moves)
        run5[20:] = np.where(ok, moves, np.nan)
    return cross, run5


_EPOCH = date(1970, 1, 1).toordinal()


@lru_cache(maxsize=65000)
def _anchors(day):
    """Same calendar day, last completed ISO week and its predecessor in each prior year."""
    from seasonality.core import shift_year

    anchor = date.fromordinal(_EPOCH + day)
    sunday = anchor - timedelta(days=(anchor.weekday() + 1) % 7)

    def prior_week(end, offset):
        year, week, _ = end.isocalendar()
        try:
            return date.fromisocalendar(year - offset, week, 7).toordinal() - _EPOCH
        except ValueError:
            return -1_000_000  # ISO week 53 is absent in most years.

    return tuple((shift_year(anchor, j).toordinal() - _EPOCH,
                  prior_week(sunday, j), prior_week(sunday - timedelta(days=7), j))
                 for j in range(1, 11))


def _strong(moves):
    """At least 5 valid years. A 70% majority also determines the median sign."""
    n = np.isfinite(moves).sum(axis=1)
    up = 10 * (moves > 0).sum(axis=1) >= 7 * n
    down = 10 * (moves < 0).sum(axis=1) >= 7 * n
    return np.where(n >= 5, up.astype(int) - down.astype(int), np.nan)


def seasonal_states(series, unit, released, anchors):
    """Replay seasonality.core.windows and calendar_years in the fixed C13 quote.

    No window's exit may be later than the observation cut. Fixing the unit
    in advance avoids selecting a history-wide transformation from future data.
    """
    days = series.index.to_numpy("datetime64[D]").astype(int)
    values = series.to_numpy(dtype=float)
    published = np.asarray(released, dtype="datetime64[D]").astype(int)
    cut = np.asarray(anchors, dtype="datetime64[D]").astype(int)
    targets, last, previous = np.array([_anchors(int(d)) for d in cut]).transpose(2, 0, 1)
    scale = 10 if unit == "bp" else 100

    def prior(target, slack):
        i = days.searchsorted(target, side="right") - 1
        ix = np.maximum(0, i)
        return ix, (i >= 0) & (target - days[ix] <= slack)

    def measured(a, b, valid):
        moves = np.rint(change(values[a], values[b], unit) * scale)
        ok = valid & np.isfinite(moves) & (published[b] <= cut[:, None])
        return np.where(ok, moves, np.nan)

    def forward(h):
        a, valid = prior(targets, 6)
        b = np.minimum(a + h, len(days) - 1)
        valid &= (a + h < len(days)) & (days[b] - days[a] <= h * 2 + 12)
        return _strong(measured(a, b, valid))

    def week(end):
        a, ok = prior(end - 7, 4)
        b, final = prior(end, 4)
        return measured(a, b, ok & final & (b > a))

    one = week(last)
    return _strong(one), forward(5), _strong(one + week(previous)), forward(10)


def seasonal_shift(states, side):
    """Either horizon changes strength/sign, or a strong forward sign opposes the signal."""
    flags = []
    for prev, upcoming in (states[:2], states[2:]):
        shift = np.isfinite(prev) & (prev != upcoming)
        opposed = upcoming * side < 0
        known = np.isfinite(upcoming) & (np.isfinite(prev) | opposed)
        flags.append(np.where(known, shift | opposed, np.nan))
    return _either(*flags)


def _one(ctx, symbol, cut, side):
    price = ctx.prices[symbol]
    dates = price.index.to_numpy("datetime64[D]")
    release = release_days(ctx, symbol)
    if not np.all(release[1:] >= release[:-1]):
        raise ValueError(f"Non-monotone publication dates for {symbol}")
    i = release.searchsorted(cut, side="right") - 1
    idx = np.maximum(0, i)
    ok = (i >= 0) & (cut - release[idx] <= np.timedelta64(7, "D"))
    cross, run = momentum(price, ctx.units[symbol])
    cross = np.where(ok, cross[idx], np.nan)
    run = np.where(ok, run[idx], np.nan)
    anchors, positions = np.unique(cut, return_inverse=True)
    states = seasonal_states(price, ctx.units[symbol], release, anchors)
    shift = seasonal_shift([s[positions] for s in states], side)
    return dict(price_date=np.where(ok, dates[idx], np.datetime64("NaT")),
                ma_cross=cross, run5_sd=run, seasonal=shift,
                turn=np.where((side != 0) & np.isfinite(cross), side * cross < 0, np.nan),
                runup=np.where((side != 0) & np.isfinite(run), side * run >= 1.5 - 1e-12, np.nan))


def _either(a, b):
    """Positive if either observed positive. Negative needs both observed negative."""
    return np.where((a == 1) | (b == 1), 1., np.maximum(a, b))


FIELDS = ("price_date", "ma_cross", "run5_sd", "seasonal", "turn", "runup")


def features(ctx, events, maps, joints):
    """One row per observation. Joint flags use each leg's signed market direction."""
    if events.event.duplicated().any() or joints.event.duplicated().any():
        raise ValueError("Duplicate event ID")
    events = events.set_index("event")
    mapping = maps.set_index("map", verify_integrity=True)
    joint = joints.set_index("event")
    ids = events.index[events["map"].map(mapping.role) == "joint"]
    if set(ids) != set(joint.index):
        raise ValueError("Missing or extra joint definitions")
    single = events.drop(index=ids)
    parts = [
        single[["map", "direction"]].assign(leg=""),
        *(pd.DataFrame({"map": joint["map_" + leg], "direction": joint["side_" + leg],
                        "leg": "_" + leg}) for leg in ("a", "b"))
    ]
    work = pd.concat([p for p in parts if not p.empty])
    if not work.direction.isin([-1, 0, 1]).all():
        raise ValueError("Missing or invalid direction")
    group = work["map"].map(mapping.outcome)
    if group.isna().any():
        raise ValueError("Unknown outcome map")
    cuts = pd.to_datetime(events.known_date).to_numpy("datetime64[D]")
    intraday = events.bar_utc.fillna("").ne("").to_numpy()
    cuts = cuts - intraday.astype("timedelta64[D]")
    index = events.index.get_indexer(work.index)
    dest = {k: np.full(len(work), np.nan) for k in FIELDS if k != "price_date"}
    dest["price_date"] = np.full(len(work), np.datetime64("NaT"), dtype="datetime64[D]")
    for symbol, loc in work.groupby(group, sort=False).indices.items():
        if symbol in ctx.prices:
            vals = _one(ctx, symbol, cuts[index[loc]], work.direction.to_numpy()[loc])
            for key, values in vals.items():
                dest[key][loc] = values
    result = pd.DataFrame(index=events.index)
    for leg in ("", "_a", "_b"):
        keep = work.leg.to_numpy() == leg
        for key in FIELDS:
            result[key + leg] = pd.Series(dest[key][keep], index=work.index[keep])
    # A known positive for either leg suffices. A negative needs both assessed.
    for key in ("seasonal", "turn", "runup"):
        a, b = (result.loc[ids, key + suffix] for suffix in ("_a", "_b"))
        result.loc[ids, key] = _either(a, b)
    return result.reset_index()


def read_events(c13, overlay, changes=None):
    """Only pre-event columns enter the tagger, never forward prices or outcomes."""
    from .sample import cutoffs

    cols = ["event", "map", "obs_date", "entry_date", "bar_utc"]
    events = pd.read_csv(c13 / "events.csv", usecols=cols + ["cell"], dtype={"bar_utc": str})
    table = pd.read_csv(c13 / "forward_table.csv", usecols=["cell", "direction"]).drop_duplicates()
    events["direction"] = events.cell.map(table.set_index("cell", verify_integrity=True).direction)
    releases = pd.read_csv(overlay, usecols=["event", "release_date"], dtype={"release_date": str})
    events["release_date"] = events.event.map(releases.set_index("event", verify_integrity=True).release_date)
    if changes:
        extra = pd.read_csv(changes, usecols=cols + ["direction", "release_date"], dtype={"bar_utc": str})
        events = pd.concat([events, extra], ignore_index=True)
    maps = pd.read_csv(c13 / "mapping.csv")
    known = cutoffs(events.set_index("event"), maps.set_index("map"))
    events["known_date"] = events.event.map(known)
    joints = pd.read_csv(c13 / "joint_events.csv", usecols=["event", "map_a", "map_b", "side_a", "side_b"])
    return events, maps, joints


def coverage(ctx, c13):
    """Audit source calendars and pre-event volatility, independent of the tagger."""
    from research.c13.outcomes import Tape

    m = pd.read_csv(c13 / "mapping.csv", usecols=["map", "role", "outcome"])
    e = pd.read_csv(c13 / "events.csv", usecols=["map", "entry_date", "sd60", "bar_utc"],
                    dtype={"bar_utc": str})
    e = e.merge(m[m.role != "joint"], on="map", validate="m:1")
    groups = e.groupby("outcome").indices
    rows = []
    for symbol, ref in _market_map(c13).iterrows():
        part = e.iloc[groups.get(symbol, [])]
        out = dict(outcome=symbol, source=ref.source, unit=ref.unit,
                   c13_first=ref["first"], c13_last=ref["last"], c13_sessions=int(ref.sessions),
                   n=len(part), date_matched=0, risk_matched=0)
        if symbol in ctx.prices:
            s = ctx.prices[symbol]
            days = s.index.to_numpy("datetime64[D]").astype(int)
            tape = Tape(days, s.to_numpy(), ctx.units[symbol])
            idx = s.index.get_indexer(pd.to_datetime(part.entry_date))
            risk = idx - part.bar_utc.notna().astype(int).to_numpy()
            same = (risk >= 0) & np.isclose(tape.sd[np.maximum(0, risk)], part.sd60, rtol=1e-7, atol=1e-10)
            out.update(first=str(s.index[0].date()), last=str(s.index[-1].date()), sessions=len(s),
                       date_matched=int((idx >= 0).sum()), risk_matched=int(same.sum()))
        rows.append(out)
    return pd.DataFrame(rows)


def joint_coverage(ctx, c13):
    """Recheck C13's signed, strike-normalized minimum at the original joint entries."""
    from research.c13.outcomes import Outcomes, RISK

    book = Outcomes(ctx)
    maps = pd.read_csv(c13 / "mapping.csv", usecols=["map", "outcome"], index_col="map")
    terms = pd.read_csv(c13 / "joint_events.csv", index_col="event")
    entries = pd.read_csv(c13 / "events.csv", usecols=["event", "entry_date", "sd60"], index_col="event")
    joint = terms.join(entries, validate="1:1")
    joint["day"] = pd.to_datetime(joint.entry_date).to_numpy("datetime64[D]").astype(int)
    dates_matched = risk_matched = 0
    for (a, b), part in joint.groupby([joint.map_a.map(maps.outcome), joint.map_b.map(maps.outcome)]):
        if a not in ctx.prices or b not in ctx.prices:
            continue
        days, quotes = book.pair(a, b)
        if len(days) <= RISK:
            continue
        i = days.searchsorted(part.day.to_numpy())
        ok = (i >= RISK) & (i < len(days))
        i = np.clip(i, RISK, len(days) - 1)
        ok &= days[i] == part.day.to_numpy()
        dates_matched += int(ok.sum())
        history = i[:, None] - np.arange(RISK, 0, -1)
        paths = []
        for symbol, leg, x in zip((a, b), ("a", "b"), quotes):
            daily = change(x[:-1], x[1:], ctx.units[symbol])
            factors = 100 * part["side_" + leg].to_numpy() / part["strike_" + leg].to_numpy()
            paths.append(daily[history] * factors[:, None])
        weak = np.minimum(*paths)
        weak[np.abs(weak - 100) < 1e-9] = 100
        risk = weak.std(axis=1, ddof=1)
        risk_matched += int((ok & np.isclose(risk, part.sd60, rtol=1e-7, atol=1e-10)).sum())
    return dict(n=len(joint), date_matched=dates_matched, risk_matched=risk_matched)


def digest_check(ctx, c13, seasonality):
    """Compare same-cut public and replay states. Only direct, exact-name mappings."""
    meta = json.loads((seasonality / "meta.json").read_bytes())
    if meta["asof"] != ctx.as_of or meta["entries"][0] != ctx.as_of:
        raise ValueError("Seasonality check needs the same public edition date")

    def matched(name):
        raw = (seasonality / name).read_bytes()
        if sha256(raw).hexdigest() != meta["sha256"][name]:
            raise ValueError("Mixed Seasonality editions")
        return json.loads(raw)

    upcoming = matched("upcoming.json")
    weekly = {}
    for group in meta["groups"]:
        file = Path(group["file"])
        if file.name != str(file) or not file.name.startswith("calendar_") or file.suffix != ".json":
            raise ValueError("Unexpected calendar file")
        weekly.update(matched(file.name))
    day = date.fromisoformat(ctx.as_of)
    sunday = day - timedelta(days=(day.weekday() + 1) % 7)

    def week(symbol, when):
        year, number, _ = when.isocalendar()
        weeks = weekly[symbol]["w"]
        return np.array([weeks[str(year - j)][number - 1] for j in range(1, 11)], dtype=float)

    counts = np.zeros(4, dtype=int)
    n = 0
    for symbol in _market_map(c13).index:
        if symbol not in upcoming or symbol not in ctx.prices:
            continue
        one = week(symbol, sunday)
        two = one + week(symbol, sunday - timedelta(days=7))
        five, ten = (upcoming[symbol][0][meta["horizons"].index(h)][:10] for h in (5, 10))
        public = _strong(np.array([one, five, two, ten], dtype=float))
        replay = np.array(seasonal_states(ctx.prices[symbol], ctx.units[symbol],
                                          release_days(ctx, symbol), [day])).ravel()
        if np.isfinite(public).all() and np.isfinite(replay).all():
            n += 1
            counts += replay == public
    return dict(complete_series=n, states=4 * n, matched=int(counts.sum()), by_window=counts.tolist())


def _write(frame, path):
    path = external(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".partial.csv")
    frame.to_csv(temp, index=False, float_format="%.9g")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--c13", required=True, type=Path, help="C13 CSV directory")
    parser.add_argument("--work", required=True, type=Path, help="scratch outside git")
    parser.add_argument("--prepare", action="store_true", help="rebuild tapes from public sources")
    parser.add_argument("--changes", type=Path, help="extra change observations")
    parser.add_argument("--overlay", type=Path, help="changes_overlay.csv with CFTC release dates")
    parser.add_argument("--seasonality", type=Path, help="optional public same-cut Seasonality checkout")
    parser.add_argument("--out", type=Path, help="price_features.csv outside git")
    parser.add_argument("--coverage", type=Path, help="price_coverage.csv outside git")
    args = parser.parse_args()
    if not (args.prepare or args.out or args.coverage or args.seasonality):
        parser.error("Specify --prepare, --out, --coverage or --seasonality")
    if args.out and not args.overlay:
        parser.error("Feature generation requires --overlay for release dates")
    ctx = prepare(args.work, args.c13) if args.prepare else load(args.work)
    if args.out:
        _write(features(ctx, *read_events(args.c13, args.overlay, args.changes)), args.out)
    if args.coverage:
        counts = coverage(ctx, args.c13)
        _write(counts, args.coverage)
        print("Non-joint", counts[["n", "date_matched", "risk_matched"]].sum().to_dict())
        print("Joint", joint_coverage(ctx, args.c13))
    if args.seasonality:
        print(digest_check(ctx, args.c13, args.seasonality))


if __name__ == "__main__":
    main()
