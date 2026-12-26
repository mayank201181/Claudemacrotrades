"""Point-in-time evening snapshots on the US cash calendar. Private levels stay in memory."""
from hashlib import sha256

import numpy as np
import pandas as pd

from capture import CACHE, END, NY, OUT
from name_day import CLASS
from technicals.feeds import fx_closed

MARKETS = [*CLASS, "REAL10"]
COL = {m: j for j, m in enumerate(MARKETS)}
HORIZONS = (1, 5, 20)
CUT = "18:30"
FINAL = pd.Timestamp(END+" "+CUT, tz=NY).tz_convert("UTC")
BREAK = pd.Timestamp("2019-01-01", tz=NY).tz_convert("UTC")
DELAYED = {"DE2Y", "DE10Y", "GB10Y", "JP10Y", "AU10Y"}


def clock(day, time, zone):
    stamp = pd.DatetimeIndex(day + pd.to_timedelta(time + ":00"))
    return stamp.tz_localize(zone).tz_convert("UTC").as_unit("ns")


def observations(m, a, floor):
    """Compute economic moves and scales. Reject stale FX and unidentified roll links."""
    days = a.index
    assert days.is_unique and days.is_monotonic_increasing and a.zone.nunique() == 1
    zone = a.zone.iat[0]
    bell = clock(days, a.cut, zone)
    pub = clock(days + pd.to_timedelta(a.lag, unit="D"), a.pub_cut, zone)
    assert (pub >= bell).all() and bell.is_monotonic_increasing
    pub = pd.to_datetime(np.maximum.accumulate(pub.asi8), utc=True)
    evening = clock(days, CUT, NY)
    valid = a.segment.eq(a.segment.shift()) & days.to_series().diff().dt.days.le(10)
    if CLASS.get(m) == "FX":
        strict = a.fx_ny.eq(1) & a.age_hours.eq(0) & a.cut.eq("17:00")
        scheduled = pd.bdate_range(days[0], days[-1])
        scheduled = scheduled[~fx_closed(scheduled)]
        idx = pd.Series(scheduled.get_indexer(days), index=days)
        valid &= strict & strict.shift(fill_value=False) & idx.diff().eq(1)
    previous = a.close.shift() + a.prev_adjust
    move = (a.close - previous).where(valid)
    if CLASS.get(m, "rates") != "rates":
        move = move * 1e4 / previous.abs().replace(0., np.nan)
    ready = np.flatnonzero(np.isfinite(move))
    # Only moves preceding the economic date, published by that evening. A batch
    # release cannot sneak a later observation into a historical denominator.
    n = np.minimum(np.searchsorted(ready, np.arange(len(a))),
                   pub[ready].searchsorted(evening, side="right"))
    mean = move.iloc[ready].abs().rolling(21).mean() * 1.2533
    scale = np.full(len(a), np.nan)
    ok = n >= 21
    if ok.any():
        ok[ok] &= (days[ok] - days[ready[n[ok]-21]]).days <= 93
        scale[ok] = mean.to_numpy()[n[ok]-1]
    floored = scale < floor
    scale = np.maximum(scale, floor)
    a = a.assign(bell=bell, pub=pub, move=move, scale=scale, floored=floored)
    a["z"] = move / scale
    a["feature"] = a.z.where(pub <= evening)
    if CLASS.get(m) == "FX":
        assert (a.loc[a.z.notna(), "fx_ny"] == 1).all()
    return a


def paths(a, h, delay=0, opening=False):
    """Return path in units of the original normal day, its release time and last date."""
    move = a.move
    total = move.rolling(h, min_periods=h).sum().shift(-h-delay)
    if opening:
        if delay:
            raise ValueError("Use the first subsequent cash open only")
        total = total - move.shift(-1) + (a.close / a.open - 1).shift(-1) * 1e4
    end = a.pub.shift(-h-delay)
    final_day = a.index.to_series().shift(-h-delay)
    # Cut the entire path at its assigned era boundary, including release lags.
    valid = (end <= FINAL) & ((a.index.year >= 2019) | (end < BREAK))
    if delay:
        valid &= move.shift(-1).notna()
    return (total / a.scale).where(valid), end, final_day


def read_asset(m, ref):
    path = CACHE / f"bars/{m}.csv"
    if sha256(path.read_bytes()).hexdigest() != ref.tape_sha256:
        raise ValueError("Unexpected cache for "+m)
    x = pd.read_csv(path, index_col="date", parse_dates=True, float_precision="round_trip")
    return observations(m, x, ref.floor)


def usual(zone, local, month):
    return pd.Timestamp(f"2026-{month}-15 {local}", tz=zone).tz_convert("UTC").strftime("%H:%M")


class Panel:
    """Rows are primary sessions. Horizons advance independently on each market."""
    def __init__(self):
        meta = pd.read_csv(CACHE/"specs.csv", index_col="market")
        assert set(meta.index) == set(MARKETS)
        spx = read_asset("SPX", meta.loc["SPX"])
        self.days = spx.index
        self.close = pd.DatetimeIndex(spx.bell)
        self.cut = clock(self.days, CUT, NY)
        self.early = self.days.year.to_numpy() < 2019
        self.year = self.days.year.to_numpy()
        self.n = len(self.days)
        self.split = int(self.early.sum())
        self.z, self.bp, self.latest, self.cost = [self.empty() for _ in range(4)]
        self.y, self.delayed, self.opened, self.known, self.end_year, self.delay_year = [
            {h: self.empty() for h in HORIZONS} for _ in range(6)]
        aux = pd.read_csv(OUT / "yield_ranges.csv")
        audit = []
        for k, j in COL.items():
            ref = meta.loc[k]
            a = spx if k == "SPX" else read_asset(k, ref)
            # Lagged curves enter as targets only. Never pass their previous
            # published observation off as a contemporaneous input to the name.
            b = a.reindex(self.days)
            self.z[:, j] = b.feature
            self.bp[:, j] = b.move.where(b.feature.notna())
            self.cost[:, j] = ref.round_trip / b.scale
            self.latest[:, j] = b.feature
            if k in DELAYED:
                pos = pd.DatetimeIndex(a.pub).searchsorted(self.cut, side="right") - 1
                good = (pos >= 0) & ((self.days-a.index[pos]).days <= 7)
                self.latest[good, j] = a.z.to_numpy()[pos[good]]
                assert np.isnan(self.z[:, j]).all()
            for h in HORIZONS:
                y, end, final_day = paths(a, h)
                self.y[h][:, j] = y.reindex(self.days)
                self.known[h][:, j] = self.cut.searchsorted(pd.DatetimeIndex(end.reindex(self.days)))
                self.end_year[h][:, j] = final_day.dt.year.reindex(self.days)
                delayed, _, later = paths(a, h, 1)
                self.delayed[h][:, j] = delayed.reindex(self.days)
                self.delay_year[h][:, j] = later.dt.year.reindex(self.days)
                if k in ("KOSPI", "TAIEX"):
                    self.opened[h][:, j] = paths(a, h, opening=True)[0].reindex(self.days)
            if k in DELAYED:
                # A receipt at D+1 or later cannot change the size filter on D.
                # The following Tokyo morning can still be the same NY date.
                assert (a.pub > clock(a.index, CUT, NY)).all()
            strict = a.fx_ny.eq(1) if CLASS.get(k) == "FX" else pd.Series(True, index=a.index)
            ohlc = int((a.high.notna() & strict).sum()) if "high" in a else 0
            dates = a.index[(a.pub <= FINAL) & strict]
            usable = a.index[a.z.notna() & a.pub.le(FINAL)]
            allowed = b.feature.notna()
            audit.append(dict(market=k, group=ref["class"], basis=ref.basis, zone=ref.zone,
                              local=ref.cut, jan_utc=usual(ref.zone, ref.cut, "01"),
                              jul_utc=usual(ref.zone, ref.cut, "07"), pub_local=ref.pub_cut,
                              min_lag_days=a.lag.min(), max_lag_days=a.lag.max(),
                              first=dates[0].date(), last=dates[-1].date(), n_strict=len(dates),
                              stale_at_cut_days=(pd.Timestamp(END)-dates[-1]).days,
                              final_close_utc=a.at[dates[-1],"bell"].isoformat(),
                              final_public_utc=a.at[dates[-1],"pub"].isoformat(),
                              rejected_fx_age=int((~strict).sum()), n_ohlc=ohlc,
                              separate_ohlc_max=int(aux.loc[aux.market.eq(k),"n_ohlc"].max()
                                                   if k in set(aux.market) else 0),
                              n_z=len(usable), first_z=usable.min(), last_z=usable.max(),
                              early_inputs=int((allowed & self.early).sum()),
                              late_inputs=int((allowed & ~self.early).sum()),
                              role="split only" if k=="REAL10" else "delayed target" if k in DELAYED else "same evening",
                              n_floor=int((a.floored & a.z.notna()).sum()), floor=ref.floor,
                              round_trip=ref.round_trip, units=ref.units, basis_for_cost=ref.cost_basis,
                              cost_grid=ref.cost_grid, cost_context=ref.source_context,
                              tape_sha256=ref.tape_sha256))
        self.coverage = pd.DataFrame(audit).sort_values(["jan_utc","market"])
        for season in ("jan","jul"):
            # Equal UTC clocks have the same rank. Actual sessions use the
            # native dates, not these illustrative winter/summer schedules.
            self.coverage[season+"_order"] = self.coverage[season+"_utc"].rank(method="dense").astype(int)
        self.coverage.to_csv(OUT/"markets.csv", index=False, date_format="%Y-%m-%d")
        assert self.days[-1] == pd.Timestamp(END) and self.cut[-1] == FINAL

    def empty(self):
        return np.full((self.n, len(MARKETS)), np.nan)
