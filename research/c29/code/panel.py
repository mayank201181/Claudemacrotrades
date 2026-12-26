"""Statement-date aware, same-clock event windows and common-month alternatives."""

from __future__ import annotations

from functools import lru_cache
import gc
import re

import numpy as np
import pandas as pd

from providers import WORK, OUT, ASOF, G10
from market_data import load, CACHE, TICK, FX, FX_COST, FX_FLOORS, ISSUER_CLOCK
from scaling import days, iso, MISSING, dates_known, turnover, scale, known

# The endpoints are price observations. The left-hand price is not a return.
WINDOWS = {
    "pre10": (-11, -1),
    "pre5": (-6, -1),
    "pre2": (-3, -1),
    "day": (-1, 0),
    "post2": (0, 2),
    "post5": (0, 5),
    "post10": (0, 10),
    "roll5": (-1, 4),
    "into_fix": (-1, 0),
    "after_fix": (-1, 0),
    "early_less_late": (-11, 10),
    "after_notice": (1, 5),
}
CORE = list(WINDOWS)[:7]
KEYS = list(WINDOWS)
NWIN = len(KEYS)
NF = 23  # maximum Mon–Fri count in a month
SEED = 2901227
DRAWS = 2000
PEERS = {
    "EUR": "GBP CHF",
    "GBP": "EUR CHF",
    "CHF": "EUR GBP",
    "JPY": "CHF EUR",
    "AUD": "NZD CAD",
    "NZD": "AUD CAD",
    "CAD": "AUD NZD",
    "SEK": "NOK EUR",
    "NOK": "SEK CAD",
    "CNH": "KRW SGD",
    "KRW": "TWD SGD",
    "TWD": "KRW SGD",
    "SGD": "MYR THB",
    "THB": "MYR SGD",
    "MYR": "THB SGD",
    "IDR": "THB SGD",
    "PHP": "THB SGD",
    "INR": "THB SGD",
    "BRL": "MXN ZAR",
    "MXN": "BRL ZAR",
    "ZAR": "BRL MXN",
    "DKK": "EUR SEK",
    "CZK": "PLN HUF",
    "RON": "PLN HUF",
    "PLN": "HUF CZK",
    "HUF": "PLN CZK",
    "HKD": "SGD TWD",
    "ARS": "BRL MXN",
    "COP": "MXN BRL",
    "CLP": "MXN BRL",
    "VND": "THB SGD",
    "NGN": "ZAR BRL",
    "ILS": "EUR ZAR",
}
# Auxiliary official series remain separate in every output. Never substitute in NY.
FED = set("KRW TWD MYR INR THB BRL SGD JPY MXN".split())
ECB = set("PHP IDR CZK RON PLN HUF ILS".split())
BIS = set("ARS COP CLP NGN VND".split())
REFERENCE = FED | ECB | BIS
ROLL = {"gsci_roll", "bcom_roll"}
SHEET = WORK / "windows"
SHEET.mkdir(exist_ok=True)


def write_grid():
    """Each column rotates by that many *weekdays* within the observed month.

    Column 0 is always the real date. All assets use these identical shifts.
    Missing exchange holidays in a permutation are left missing.
    """
    dates = pd.bdate_range("1999-12-01", "2027-03-31")
    m = dates.to_period("M").asi8
    start = days(dates[0])
    length = int(days(dates[-1]) - start) + 1
    all_days = np.full((length, NF), MISSING, "i4")
    series = np.full(length, -1, "i4")
    rng = np.random.default_rng(SEED)
    shifts = []
    for j, k in enumerate(np.unique(m)):
        d = days(dates[m == k])
        n = len(d)
        assert n <= NF
        all_days[d - start, :n] = d[(np.arange(n)[:, None] + np.arange(n)) % n]
        shifts.append(rng.integers(1, n, size=DRAWS, dtype=np.int16))
        series[d - start] = j
    return int(start), all_days, series, np.array(shifts)


GRID_START, GRID, MONTH, DATESHIFT = write_grid()


def baseline(move, floor):
    return (move.abs().shift().rolling(21, min_periods=21).mean() * 1.2533).clip(lower=floor)


def frame(move, cost, floor):
    assert move.index.is_monotonic_increasing and move.index.is_unique
    t = pd.DataFrame({"move": move, "cost": cost})
    t["normal"] = baseline(move, floor)
    return t


def active_mean(series, n=1):
    data = pd.concat(series, axis=1)
    return data.mean(axis=1).where(data.count(axis=1) >= n)


def reference(ccy):
    return "fed" if ccy in FED else "ecb" if ccy in ECB else "bis" if ccy in BIS else None


@lru_cache(maxsize=8)
def fx_set(clock):
    if clock == "ny":
        return {c: load(c)[["move", "cost", "normal"]] for c in FX}
    f = load(clock)
    sets = {}
    # Reference observations use their own fixing's calendar. Holiday gaps
    # do not license a stale fill, even within an otherwise matched series.
    for c in set(f.columns).intersection(FX):
        s = f[c]
        if clock == "bis":
            s = s.dropna()
        move = np.log(s).diff() * 1e4
        move = move.mask(move.index.to_series().diff() > pd.Timedelta(days=7))
        sets[c] = frame(move, FX_COST.get(c, 3), FX_FLOORS.get(c, 5))
    return sets


def basket(quotes, keys, n):
    legs = [quotes[k] for k in keys if k in quotes]
    if not legs:
        return None, None
    moves = active_mean([x.move for x in legs], n)
    costs = active_mean([x.cost.where(x.move.notna()) for x in legs], n)
    return moves, costs


@lru_cache(maxsize=96)
def fx_pair(ccy, clock="ny"):
    quotes = fx_set(clock)
    if ccy == "USD":
        # USD strength against the nine G10 legs and separately against liquid majors.
        broad, bc = basket(quotes, G10, 6)
        near, nc = basket(quotes, ["EUR", "GBP", "JPY", "CHF"], 3)
        return frame(-broad, bc, 5), frame(-near, nc, 5)
    if ccy not in quotes:
        return None, None
    x = quotes[ccy]
    peers, cost = basket(quotes, PEERS[ccy].split(), 1)
    if peers is None:
        return x, None
    v = peers.reindex(x.index)
    return x, frame(x.move - v, x.cost + cost.reindex(x.index), FX_FLOORS.get(ccy, 5))


@lru_cache(maxsize=24)
def index_base(symbol):
    if (CACHE / (symbol + ".parquet")).exists():
        return load(symbol)


def issuer_benchmark(symbol):
    return ISSUER_CLOCK.get(symbol.split(".")[-1], "SPX")


def euro_comparison(market):
    m = re.fullmatch(r"(?:DE|ES|FR|IT|EU|ESM|EFSF|NL|BE|GR|AT|IE|FI|SI|LT|SK)([0-9]+[YWM])", market)
    if m:
        n = {"3M": "13W", "6M": "26W", "12M": "1Y", "52W": "1Y"}.get(m[1], m[1])
        if (CACHE / ("EZ" + n + ".parquet")).exists():
            return "EZ" + n


def views(asset, market):
    if asset == "fx":
        a, b = fx_pair(market)
        yield "usd", a
        yield "peer", b
        if reference(market):
            a, b = fx_pair(market, reference(market))
            yield "reference", a
            yield "ref_peer", b
    elif market and (CACHE / (market + ".parquet")).exists():
        x = load(market)
        yield "local", x
        if asset == "equity" and market not in TICK:
            r = index_base(issuer_benchmark(market))
            if r is not None:
                yield (
                    "relative",
                    frame(x.move - r.move.reindex(x.index), x.cost + r.cost.reindex(x.index), 10),
                )
        if asset == "commodity" and (CACHE / ("spread_" + market + ".parquet")).exists():
            curve = load("spread_" + market)
            yield "spread", frame(curve.move, 2 * x.cost.reindex(curve.index), 10)

    if asset == "bond" and (other := euro_comparison(market)):
        yield "regional", load(other)


def lenses(asset, market):
    if asset == "fx":
        return ["usd", "peer"] + (["reference", "ref_peer"] if reference(market) else [])
    if asset == "bond" and euro_comparison(market):
        return ["local", "regional"]
    if asset == "equity" and market and market not in TICK:
        return ["local", "relative"]
    if asset == "commodity" and (CACHE / ("spread_" + market + ".parquet")).exists():
        return ["local", "spread"]
    return ["local"]


def hedge_sign(asof, actual):
    """Equal-length SPX signal for real and pseudo anchors, available before the FX mark.

    asof[:,0] is the real signal date. The prior calendar month end at that
    entry defines the real lookback. Each rotated signal preserves that length.
    """
    x = index_base("SPX").close.dropna()
    dn = days(x.index)
    obs = dn.searchsorted(asof, side="right") - 1
    month = actual.astype("datetime64[D]").astype("datetime64[M]").astype("datetime64[D]").astype("i4")
    prev = dn.searchsorted(month) - 1
    span = obs[:, 0] - prev
    j = obs - span[:, None]
    ok = (
        (j >= 0)
        & (obs > j)
        & (asof - dn[obs] <= 5)
        & (span[:, None] > 0)
        & (month[:, None] - dn[prev, None] <= 6)
    )
    sign = np.sign(x.values[obs] - x.values[j.clip(0)])
    return np.where(ok, sign, 0).astype("i1")


def align(index, targets, max_gap=7):
    """Real events roll to the first open within seven days. A pseudo date must be exact."""
    dn = days(index)
    j = dn.searchsorted(targets)
    ok = (j < len(dn)) & (dn[j.clip(max=len(dn) - 1)] - targets <= max_gap)
    dates = np.where(ok, dn[j.clip(max=len(dn) - 1)], MISSING)
    refs = GRID[(dates - GRID_START).clip(0, len(GRID) - 1)]
    ii = dn.searchsorted(refs).clip(0, len(dn) - 1)
    mask = ok[:, None] & (dn[ii] == refs)
    return dates, ii, mask


def cumulative(move):
    return (np.r_[0.0, np.cumsum(np.nan_to_num(move))], np.r_[0, np.cumsum(~np.isfinite(move))])


def interval(values, start, end):
    total, count = values
    return np.where(count[end + 1] == count[start + 1], total[end + 1] - total[start + 1], np.nan)


def inspect_window(ii, mask, left, right, series, norm, dn, hedge, sign, contrast=False):
    a = ii + left
    b = ii + right
    ok = mask & (a >= 0) & (b < len(dn))
    a = a.clip(0, len(dn) - 1)
    b = b.clip(0, len(dn) - 1)
    # A shifted late-December exit may not contaminate training. Similarly
    # censor New Year controls whose entry would precede a held-out sample.
    split = int(days("2019-01-01"))
    training = (dn[ii[:, 0]] < split) & (dn[b[:, 0]] < split)
    testing = (dn[ii[:, 0]] >= split) & (dn[a[:, 0]] >= split)
    ok &= (~training[:, None] | (dn[b] < split)) & (~testing[:, None] | (dn[a] >= split))
    gross = interval(series, a, b)
    if contrast:
        # Same complete path. Remove day 0 from both legs.
        gross = np.where(
            np.isfinite(gross), interval(series, a, (ii - 1).clip(0)) - interval(series, ii, b), np.nan
        )
    gross = np.where(ok, gross, np.nan)
    normal = norm[(a + 1).clip(max=len(dn) - 1)]
    s = np.broadcast_to(sign[:, None], ii.shape).copy()
    if hedge.any():
        # Hold T−1 information fixed on the date and subsequently.
        h = (ii[hedge] + min(left, -1)).clip(0, len(dn) - 1)
        s[hedge] = hedge_sign(dn[h], dn[h[:, 0]])
    return (
        gross,
        normal,
        s,
        np.where(ok[:, 0], dn[a[:, 0]], MISSING),
        np.where(ok[:, 0], dn[b[:, 0]], MISSING),
    )


def selected_market(k):
    # Batch files were generated by the market builder, one independent receipt list per process.
    return pd.read_csv(CACHE / (k + "_manifest.csv"), keep_default_na=False, dtype={"market": str})


def ordered_clocks(records):
    """Rank the UTC instants corresponding to the same local market date.

    A late American reporting label can fall on the next UTC day. Ranking the
    HH:MM strings alone would put these diagnostic archives before Asia.
    """
    for season, month in [("jan", 1), ("jul", 7)]:
        date = f"2026-{month:02}-15"
        times = {}
        for clock in records.mark_clock.unique():
            wall, zone = clock.split()
            times[clock] = pd.Timestamp(f"{date} {wall}", tz=zone).tz_convert("UTC")
        utc = records.mark_clock.map(times)
        assert (utc.dt.strftime("%H:%M") == records["utc_" + season]).all()
        records["utc_day_offset_" + season] = (utc - pd.Timestamp(date, tz="UTC")).dt.days
        records["order_" + season] = utc.rank(method="dense").astype(int)
    return records


def market_summary():
    records = pd.concat(
        [selected_market(k) for k in ["fx", "equity", "rates", "commodity", "shares"]], ignore_index=True
    )
    assert records.market.is_unique
    records = ordered_clocks(records)
    records.sort_values(["order_jan", "market"]).to_csv(
        OUT / "markets.csv", index=False, float_format="%.7g"
    )
    aux = pd.DataFrame(
        [dict(market=c, other_legs=PEERS[c], reference=reference(c) or "") for c in FX]
        + [dict(market="USD", other_legs="G10 broad | EUR GBP JPY CHF", reference="")]
    )
    aux.to_csv(OUT / "peers.csv", index=False)
    return records


class Panel:
    """Candidate matrices kept outside git. Data shape [event × view, window, weekday rotation]."""

    def __init__(self, meta, fresh=False):
        self.meta = meta
        n = len(meta)

        def array(name, tail, dtype, value):
            path = SHEET / (name + ".npy")
            if fresh:
                x = np.lib.format.open_memmap(path, "w+", dtype=dtype, shape=(n, *tail))
                x[:] = value
            else:
                x = np.load(path, mmap_mode="r")
            assert x.shape == (n, *tail)
            return x

        self.bp = array("bp", (NWIN, NF), "f4", np.nan)
        self.z = array("z", (NWIN, NF), "f4", np.nan)
        self.sign = array("sign", (NWIN,), "i1", 0)
        self.fee = array("fee", (NWIN,), "f4", np.nan)
        self.norm = array("norm", (NWIN,), "f4", np.nan)
        self.a = array("entry", (NWIN,), "i4", MISSING)
        self.b = array("exit", (NWIN,), "i4", MISSING)
        self.anchor = array("anchor", (), "i4", MISSING)
        self.path = array("path", (22,), "f4", np.nan)
        self.sz = array("size", (NWIN,), "f8", np.nan)
        self.ceiling = array("ceiling_day", (), "f8", np.nan)

    @classmethod
    def open(cls):
        return cls(pd.read_parquet(SHEET / "meta.parquet"))

    def populate(self, d, ii, lens, x):
        """Populate actual observations and counterfactual responses on the same grid."""
        if x is None or len(x) < 23:
            return
        if not x.index.is_monotonic_increasing or not x.index.is_unique:
            raise ValueError("invalid grid")
        x = x.loc[x.index.weekday < 5]
        if len(x) < 23:
            return
        dn = days(x.index)
        t = days(d.date.values[ii])
        dat, pos, valid = align(x.index, t)
        self.anchor[ii] = dat
        series = cumulative(x.move.to_numpy(float))
        norm = x.normal.to_numpy(float)
        fees = x.cost.to_numpy(float)
        hedge = d.family.values[ii] == "hedge"
        if lens in ("reference", "ref_peer"):
            # Only NY 17:00 is later than the SPX close supplying the signal.
            valid[hedge] = False
            self.anchor[ii[hedge]] = MISSING
        fixed = d.sign.values[ii].astype("i1")
        unsigned = (fixed == 0) & ~hedge
        for w, (key, (left, right)) in enumerate(WINDOWS.items()):
            if key in ("into_fix", "after_fix"):
                if lens != "usd" or not hedge.any():
                    continue
                mark = load("fix_" + d.market.values[ii[0]]).reindex(x.index)
                col = mark["into" if key == "into_fix" else "after"]
                temp = cumulative(col.to_numpy(float))
                denominator = baseline(col, 1).to_numpy(float)
                subset = hedge
            else:
                temp = series
                denominator = norm
                if key == "roll5":
                    subset = np.isin(d.kind.values[ii], list(ROLL))
                elif key == "after_notice":
                    subset = (d.known_date.values[ii] == d.date.values[ii]) & np.isin(
                        d.knowledge.values[ii], ["exact", "by"]
                    )
                else:
                    subset = np.ones(len(ii), dtype=bool)
            if not subset.any():
                continue
            actual = ii[subset]
            sel = pos[subset]
            vals, vol, sign, start, stop = inspect_window(
                sel,
                valid[subset],
                left,
                right,
                temp,
                denominator,
                dn,
                hedge[subset],
                fixed[subset],
                key == "early_less_late",
            )
            raw = np.where(
                unsigned[subset, None], np.abs(vals), np.where(sign != 0, vals * sign, np.nan)
            )
            self.bp[actual, w] = raw
            self.z[actual, w] = raw / vol
            self.a[actual, w] = start
            self.b[actual, w] = stop
            self.sign[actual, w] = sign[:, 0]
            self.fee[actual, w] = fees[(sel[:, 0] + left + 1).clip(0, len(dn) - 1)]
            self.norm[actual, w] = vol[:, 0]
        # Use a single signal as of −11 throughout each timing path.
        i0 = pos[:, 0]
        ok = valid[:, 0] & (i0 >= 11) & (i0 + 10 < len(dn))
        indices = (i0[:, None] + np.arange(-11, 11)).clip(0, len(dn) - 1)
        path = interval(series, indices[:, :1], indices)
        ok = ok & np.isfinite(path).all(axis=1)
        self.path[ii[ok]] = path[ok] * self.sign[ii[ok], 0, None]

    def dates_valid(self, w):
        return (
            (self.meta["public"].values < self.a[:, w])
            & (self.a[:, w] > 0)
            & (
                (self.meta["inventory_reason"].values == "")
                | (self.meta["may_restore"].values & (self.meta["revised"].values >= self.a[:, w]))
            )
            & self.meta["historical"].values
            & np.isfinite(self.z[:, w, 0])
            & ((self.sign[:, w] != 0) | self.meta.unsigned.values)
        )

    def day_tape(self):
        # Unsigned cases store absolute response for their magnitude tests.
        # Reconstruct the actual day return from the separately saved tape.
        return pd.read_parquet(SHEET / "day.parquet")


def prepare():
    market_summary()
    src = pd.read_parquet(WORK / "ledger.parquet")
    src["row"] = np.arange(len(src))
    src["public"] = dates_known(src)
    src["historical"] = src.date.le(ASOF)
    # A later cancellation must not exclude a deadline known at the time of entry.
    src["may_restore"] = src.inventory_reason.eq("cancelled") & src.revision_date.ne("")
    src["revised"] = known(src.revision_date)
    before_change = {
        "buyback_end": -1,
        "blackout_start": -1,
        "blackout_end": 1,
        "share_auction": -1,
        "lock_end": -1,
    }
    original = src.kind.map(before_change).fillna(0).astype(int)
    src.loc[src.may_restore, "sign"] = original[src.may_restore]
    src["unsigned"] = src.sign.eq(0) & src.family.ne("hedge")
    src["main_lens"] = np.where(src.asset_class.eq("fx"), "usd", "local")
    ix, labels = [], []
    for (asset, m), rows in src.groupby(["asset_class", "market"]).indices.items():
        for name in lenses(asset, m):
            ix.extend(rows)
            labels.extend([name] * len(rows))
    cols = "row event_id asset_class family kind ccy market sign public inventory_reason date known_date knowledge origin historical unsigned main_lens may_restore revised".split()
    src.to_parquet(SHEET / "dated.parquet", index=False)
    d = src.iloc[ix][cols].reset_index(drop=True)
    d["lens"] = labels
    d["primary"] = d.lens == d.main_lens
    d["reference_clock"] = d.ccy.map(reference).fillna("")
    d["available"] = d.primary
    for k in REFERENCE:
        use = (d.asset_class == "fx") & (d.ccy == k) & d.family.ne("hedge")
        d.loc[use, "available"] = d.loc[use, "lens"].eq("reference")
    assert d.primary.sum() == d.available.sum() == len(src)
    d.to_parquet(SHEET / "meta.parquet", index=False)
    book = Panel(d, True)
    day = np.full(len(d), np.nan)
    z = np.full(len(d), np.nan)
    fees = np.full(len(d), np.nan)
    indexes = d.groupby(["asset_class", "market", "lens"]).indices
    for j, (asset, m) in enumerate(d.groupby(["asset_class", "market"]).indices):
        if j % 250 == 0:
            print("building event windows", j, asset, m, flush=True)
        for name, panel in views(asset, m):
            r = indexes[(asset, m, name)]
            if panel is None or len(panel) < 23:
                continue
            book.populate(d, r, name, panel)
            ok = book.anchor[r] > 0
            ix = r[ok]
            if len(ix):
                ii = days(panel.index).searchsorted(book.anchor[ix])
                day[ix] = panel.move.values[ii]
                z[ix] = day[ix] / panel.normal.values[ii]
                fees[ix] = panel.cost.values[ii]
        if j % 250 == 249:
            gc.collect()
    tape = pd.DataFrame({"day_bp": day, "day_z": z, "day_cost": fees})
    tape.to_parquet(SHEET / "day.parquet", index=False)
    table = turnover()
    print("calculating prior sizes", flush=True)
    for name in d.lens.unique():
        r = np.flatnonzero(d.lens == name)
        s = src.iloc[d.row.values[r]].reset_index(drop=True)
        info, sz, ceiling = scale(s, book.a[r], table)
        book.ceiling[r] = ceiling[:, KEYS.index("day")]
        book.sz[r] = sz
        if name in ("usd", "local"):
            info["row"] = s.row
            info.to_parquet(SHEET / (name + "_display.parquet"), index=False)
    # Endpoints retain source and completeness even when the price series ends.
    return book


def records(book):
    """Event-level, unsigned actual moves and disclosure coverage. No raw marks."""
    src = pd.read_parquet(SHEET / "dated.parquet")
    display = pd.concat([pd.read_parquet(SHEET / (k + "_display.parquet")) for k in ["usd", "local"]])
    display = display.sort_values("row").reset_index(drop=True)
    assert np.array_equal(display.row, np.arange(len(src)))
    d = book.meta
    r = np.flatnonzero(d.primary.values)
    r = r[np.argsort(d.row.values[r])]
    w = KEYS.index("day")
    tape = book.day_tape()
    main = tape.iloc[r].reset_index(drop=True)
    main["day_session"] = iso(book.anchor[r])
    main["day_test"] = book.dates_valid(w)[r]
    main["day_sign"] = book.sign[r, w]
    main["reaction"] = np.select(
        [main.day_z.isna(), main.day_z.abs() >= 2], ["too few cases", "moved"], default="did not move"
    )
    for lens in ("peer", "reference", "ref_peer", "relative", "spread", "regional"):
        loc = np.flatnonzero(d.lens.values == lens)
        it = d.row.values[loc]
        main.loc[it, lens + "_bp"] = tape.day_bp.values[loc]
        main.loc[it, lens + "_z"] = tape.day_z.values[loc]
        main.loc[it, lens + "_cost"] = tape.day_cost.values[loc]
        if lens == "regional":
            main["regional_market"] = ""
            main.loc[it, "regional_market"] = d.market.iloc[loc].map(euro_comparison).values
        if lens == "reference":
            main[lens + "_source"] = ""
            main.loc[it, lens + "_source"] = d.reference_clock.values[loc]
            main[lens + "_date"] = ""
            main.loc[it, lens + "_date"] = iso(book.anchor[loc])
    for other in ("reference", "peer", "ref_peer", "relative", "spread", "regional"):
        other_z = main[other + "_z"]
        main[other + "_reaction"] = np.select(
            [other_z.isna(), other_z.abs() >= 2], ["too few cases", "moved"], default="did not move"
        )
        main.loc[
            ~src.asset_class.eq(
                {
                    "reference": "fx",
                    "peer": "fx",
                    "ref_peer": "fx",
                    "relative": "equity",
                    "spread": "commodity",
                    "regional": "bond",
                }[other]
            ),
            other + "_reaction",
        ] = ""
    main["unit_move"] = np.where(src.asset_class.eq("bond"), "rally bp", "price bp")
    # Per-row future amounts and the price reaction are deliberately independent.
    return pd.concat([src, display.drop(columns="row"), main], axis=1)


if __name__ == "__main__":
    prepare()
