"""Shared C08 identifiers, event groups, usable lead histories and cycle matching."""
from __future__ import annotations

from functools import lru_cache
import hashlib

import numpy as np
import pandas as pd

from positioning import FX
from snapshots import CACHE, ROOT, END, SEED

LOCAL = {
    "USA": ("DXY", "SPX", "US2Y"), "EMU": ("EURUSD", "SX5E", "EU2Y"),
    "DEU": ("EURUSD", "DAX", "DE2Y"), "GBR": ("GBPUSD", "FTSE", "UK2Y"),
    "JPN": ("USDJPY", "NKY", "JP2Y"), "CAN": ("USDCAD", "TSX", "CA2Y"),
    "CHE": ("USDCHF", "SMI", "CH2Y"), "AUS": ("AUDUSD", "ASX200", "AU2Y"),
    "NZL": ("NZDUSD", "NZX50", "NZ2Y"), "NOR": ("USDNOK", "OSEBX", ""),
    "SWE": ("USDSEK", "OMX30", ""), "KOR": ("USDKRW", "KOSPI", "KR2Y"),
    "TWN": ("USDTWD", "TAIEX", ""), "CHN": ("USDCNH", "CSI300", "CN2Y"),
    "HKG": ("USDHKD", "HSI", ""), "IND": ("USDINR", "NIFTY", "IN2Y"),
    "SGP": ("USDSGD", "STI", "SG2Y"), "IDN": ("USDIDR", "JKSE", "ID2Y"),
    "MYS": ("", "KLSE", ""), "PHL": ("USDPHP", "PSEI", ""),
    "THA": ("USDTHB", "SET", ""), "VNM": ("", "VNINDEX", ""),
    "ZAF": ("USDZAR", "JSE40", ""), "MEX": ("USDMXN", "MXX", ""),
    "BRA": ("USDBRL", "BOVESPA", ""), "CHL": ("USDCLP", "IPSA", ""),
    "NLD": ("EURUSD", "AEX", "EU2Y"), "ESP": ("EURUSD", "IBEX", "EU2Y"),
    "FRA": ("EURUSD", "CAC", "EU2Y"), "ITA": ("EURUSD", "FTSEMIB", "EU2Y"),
    "IRL": ("EURUSD", "", "EU2Y"), "WLD": ("", "", ""),
}
EURO = ("DEU", "NLD", "FRA", "ITA", "ESP", "IRL")
# Only pre-specified exposed markets for globally labelled inputs. No pooled outcomes.
EXPOSED = {
    "pw_exp_wld": ("AUS", "KOR", "TWN"),
    "pw_cp_hormuz": ("IND", "JPN", "KOR"), "pw_cp_bab": ("EMU",),
    "pw_cp_suez": ("EMU",), "pw_cp_panama": ("USA",),
    "pw_cp_malacca": ("SGP", "MYS"), "pw_cp_taiwan": ("TWN", "CHN"),
    "pw_cp_cape": ("ZAF",), "baltic": ("AUS", "CHN", "KOR"),
    "copper_gold": ("USA", "AUS", "CHN", "CHL"),
}
DAY = pd.Timedelta(days=1)
KEY = ["economy", "family", "instrument", "event"]


def rng(*parts):
    """Stable per-cell PCG64. Parallel work and output order cannot change the draws."""
    label = "|".join(map(str, [SEED, *parts]))
    return np.random.default_rng(int.from_bytes(hashlib.sha256(label.encode()).digest()[:8], "little"))


def activity_sign(instrument, event):
    """+1 expects improving activity. FX orientation follows the domestic currency."""
    if event in ("first_cut", "second_cut", "last_hike", "penultimate_hike", "peak"):
        direction = -1
    elif event in ("first_hike", "second_hike", "last_cut", "penultimate_cut", "trough", "stabilisation"):
        direction = 1
    else:
        raise ValueError(f"Unknown event {event}")
    if instrument in FX and instrument.startswith("USD"):
        direction *= -1
    return direction


@lru_cache(None)
def wide(name):
    return pd.read_csv(CACHE / (name + ".csv"), index_col="date",
                       parse_dates=["date"], low_memory=False, float_precision="round_trip").sort_index().loc[:END]


@lru_cache(None)
def read_all():
    frames = []
    for stem in ("policy", "equity", "fx", "macro"):
        q = pd.read_csv(ROOT / f"events/{stem}.csv", parse_dates=["date", "known"])
        if "eligible" not in q:
            q["eligible"] = 1
        q["eligible"] = q.eligible.astype(int)
        # Match national readings to the common monetary decision, retaining
        # a separate outcome population for each national series.
        frames.append(q)
        if stem in ("policy", "fx"):
            zone = q[q.economy == "EMU"]
            if stem == "fx":
                zone = zone[zone.instrument == "EURUSD"]
            frames.extend(zone.assign(economy=iso) for iso in EURO)
    result = pd.concat(frames, ignore_index=True).sort_values(KEY + ["date", "known"])
    assert result.date.le(result.known).all() and result.known.le(END).all()
    assert not result.duplicated(KEY + ["date"]).any()
    return result.reset_index(drop=True)


def event_groups():
    for key, frame in read_all().groupby(KEY, sort=True, observed=True):
        yield (*key, frame.copy())


@lru_cache(None)
def policy():
    q = pd.read_csv(CACHE / "policy.csv", parse_dates=["date"], keep_default_na=False)
    assert not q.duplicated(["date", "economy"]).any()
    return q


@lru_cache(None)
def macro():
    return pd.read_csv(CACHE / "macro.csv", parse_dates=["date", "available"])


@lru_cache(None)
def lead_frame():
    return pd.read_csv(CACHE / "lead_panel.csv", parse_dates=["month", "available"],
                       float_precision="round_trip")


@lru_cache(None)
def by_economy(economy):
    histories = {}
    data = lead_frame()
    shared = [series for series, recipients in EXPOSED.items() if economy in recipients]
    for key, x in data[(data.economy == economy) | data.series.isin(shared)].groupby("series"):
        one = x.set_index("month").sort_index()
        assert one.index.is_unique and one.available.notna().all()
        histories[key] = one
    return histories


def activities(economy):
    yield from by_economy(economy).items()


@lru_cache(None)
def span(economy, family, instrument, known=True):
    """Observable support of the target, not just the first-to-last positive event."""
    if family == "policy":
        q = policy()
        zone = "EMU" if economy in EURO and instrument in eu_instruments() else economy
        g = q[(q.economy == zone) & (q.instrument == instrument)]
        if known:
            g = g[g.eligible == 1]
        if g.empty:
            raise ValueError((zone, instrument))
        return g.date.min(), g.date.max()
    if family in ("equity10", "equity15", "fx"):
        x = wide("fx" if family == "fx" else "markets")[instrument].dropna()
        return x.index.min() + (365*DAY if family == "fx" else 0*DAY), x.index.max()
    if family == "macro":
        q = macro()
        g = q[q.series == instrument]
        if known:
            g = g[g.eligible == 1]
        if not g.empty:
            field = g.available if known else g.date
            return field.min(), field.max()
        r = read_all()
        subset = r[(r.instrument == instrument) & (r.economy == economy) & (r.family == family)]
        if known:
            subset = subset[subset.eligible == 1]
        if subset.empty:
            return END, END
        # Committee announcements are sporadic. Trial support begins at the
        # first dated announcement rather than before that archive.
        return (subset.known if known else subset.date).min(), END
    raise ValueError(family)


@lru_cache(None)
def eu_instruments():
    q = policy()
    return frozenset(q.instrument[q.economy == "EMU"])


def policy_owner(economy, dates):
    """National policy continues only until the euro takes over."""
    d = pd.DatetimeIndex(dates)
    if economy not in EURO:
        return np.full(len(d), economy, dtype="U3")
    q = policy()
    return np.where(d >= q.date[q.economy == "EMU"].min(), "EMU", economy)


@lru_cache(None)
def cycle(economy):
    """As-of country activity, then observed local equity, then policy. No future label."""
    index = pd.date_range("1900-01-01", END, freq="D")
    labels = pd.Series("", index=index)
    inputs = macro()
    for kind in ("CLI", "IP", "PMI"):
        q = inputs[(inputs.series == kind+"_"+economy) & (inputs.eligible == 1)].copy()
        if q.empty:
            continue
        q = q[q.freq == "M"]
        if q.empty:
            continue
        q = q.sort_values("date")
        ix = pd.PeriodIndex(q.date, freq="M")
        values = pd.Series(q.value.to_numpy(), index=ix)
        prior = values.reindex(ix-3).to_numpy()
        x = np.sign(values.to_numpy() - prior)
        release = pd.Series(x, index=q.available).sort_index(kind="stable")
        release = release[~release.index.duplicated(keep="last")]
        r = release.reindex(index, method="ffill", tolerance=75*DAY)
        mask = labels.eq("") & r.notna() & r.ne(0)
        labels.loc[mask] = np.where(r[mask] > 0, kind+"+", kind+"-")
    _, eq, _ = LOCAL[economy]
    if eq:
        x = wide("markets")[eq].dropna()
        dates = pd.to_datetime(wide("markets_available")[eq].reindex(x.index))
        valid = ((x.index.to_series().diff(126).dt.days <= 220)
                 & dates.notna() & (dates >= x.index) & (dates <= x.index + 7*DAY))
        r = pd.Series(np.sign(x.diff(126)[valid]).to_numpy(), index=dates[valid])
        r = r[~r.index.duplicated(keep="last")].sort_index().reindex(index, method="ffill", tolerance=10*DAY)
        mask = labels.eq("") & r.notna() & r.ne(0)
        labels.loc[mask] = np.where(r[mask] > 0, "EQ+", "EQ-")
    q = policy()
    for owner in np.unique(policy_owner(economy,index)):
        p = q[(q.economy == owner) & (q.eligible == 1)].set_index("date").phase.reindex(index)
        mask = (labels.eq("") & p.isin(["hiking","cutting","pause"])
                & (policy_owner(economy,index) == owner))
        labels.loc[mask] = "CB_" + p[mask]
    return labels


def phase(economy, dates):
    """One full day of separation from every matching covariate."""
    ix = pd.DatetimeIndex(dates).normalize() - DAY
    return cycle(economy).reindex(ix, fill_value="").to_numpy(dtype=str)

CALENDAR = pd.date_range("1900-01-01", END)
COMMITTEES = {"NBER", "EABCN"}


@lru_cache(None)
def macro_windows():
    return pd.read_csv(CACHE/"macro_support.csv", parse_dates=["date","known"])


@lru_cache(None)
def fx_support(instrument):
    """Possible extreme dates before testing the sign or size of any move."""
    q = wide("fx")[instrument].dropna()
    x = np.log(q.asfreq("B"))
    sig = x.diff().rolling("365D", min_periods=126).std()
    ok = (x.index >= x.index[0]+365*DAY) & (sig>0)
    epoch = q.index.to_series().diff().dt.days.gt(7).cumsum().reindex(x.index)
    impulse = pd.Series(False, index=x.index)
    for h in (21,42,63):
        dense = x.notna().rolling(h+1).sum() >= np.ceil(.8*(h+1))
        impulse |= dense & ok.shift(h,fill_value=False) & epoch.eq(epoch.shift(h))
    # At a known date a previous qualifying window must exist in the same epoch.
    can_reverse = pd.Series(False,index=x.index)
    for k in range(1,22):
        can_reverse |= impulse.shift(k,fill_value=False) & epoch.eq(epoch.shift(k))
    return x.index[impulse], x.index[can_reverse & epoch.notna()]


def connected(dates, max_gap):
    """Boolean calendar support between actual observations, with hard outage breaks."""
    dates = pd.DatetimeIndex(dates).dropna().unique().sort_values()
    t = dates.to_numpy(dtype="datetime64[D]").astype("i8")
    grid = CALENDAR.to_numpy(dtype="datetime64[D]").astype("i8")
    if not len(t):
        return pd.Series(False, index=CALENDAR)
    i = np.searchsorted(t,grid)
    lo, hi = t[np.maximum(0,i-1)], t[np.minimum(len(t)-1,i)]
    return pd.Series((grid==hi) | ((lo<grid) & (grid<hi) & (hi-lo<=max_gap)),index=CALENDAR)


@lru_cache(None)
def support(economy, family, instrument, event, known=True):
    """Dates with an observable outcome. The monthly calendar is not filled with values."""
    if family == "policy":
        q = policy()
        owner = "EMU" if economy in EURO and instrument in eu_instruments() else economy
        g = q[(q.economy == owner) & (q.instrument == instrument)]
        if known:
            g = g[g.eligible == 1]
        ok = pd.Series(CALENDAR.isin(g.date),index=CALENDAR)
        if not known and event.startswith(("last_", "penultimate_")):
            # The end of a calendar cannot identify a final move.
            end = g.groupby("segment").date.transform("max")
            window = g.date + pd.DateOffset(months=6)
            if event.startswith("penultimate_"):
                window += pd.DateOffset(months=6)
            keep = window <= end
            ok &= CALENDAR.isin(g.date[keep])
        return ok
    if family == "fx":
        x = fx_support(instrument)[int(known)]
        return connected(x,7)
    if family in ("equity15","equity10"):
        return connected(wide("markets")[instrument].dropna().index,30)
    if instrument in COMMITTEES:
        q = read_all()
        q = q[q.instrument == instrument]
        if known:
            q = q[q.eligible == 1]
        first = q["known" if known else "date"].min()
        return pd.Series(CALENDAR>=first,index=CALENDAR)
    q = macro_windows()
    q = q[q.series == instrument]
    if known:
        q = q[q.eligible == 1]
    freq = macro().loc[macro().series==instrument,"freq"]
    allowed = 150 if (len(freq) and freq.iloc[0]=="Q") else (125 if instrument=="IP_CHN" else 75)
    return connected(q["known" if known else "date"], allowed)


def complete(mask, left, right):
    """Test inclusive intervals against the actual observable-day grid."""
    x = np.r_[0,np.cumsum(~mask.to_numpy(dtype=bool))]
    i = np.asarray((pd.DatetimeIndex(left)-mask.index[0]).days)
    j = np.asarray((pd.DatetimeIndex(right)-mask.index[0]).days)+1
    return ((i>=0) & (j<=len(mask)) & (j>i)
            & (x[np.clip(j,0,len(mask))]==x[np.clip(i,0,len(mask))]))
