"""Input-only FX state construction. The special-event tapes are frozen before scoring."""
from __future__ import annotations

from functools import lru_cache
from types import SimpleNamespace
import argparse
import numpy as np
import pandas as pd
import exchange_calendars as xc

from panel import DAY, LOCAL, policy, wide
from positioning import FX
from snapshots import CACHE, END, ROOT, stage

CURRENCIES = dict(zip(FX, "USA EMU JPN GBR AUS NZL CAN CHE KOR TWN CHN IND SGP IDN THA EMU AUS EMU".split(),strict=True))
CALNAMES = ["month_last3","month_first2","quarter_last3","dec_last14","jan_first7","march","march_last3","us_tax"]
C01_LABELS = {
    "growth_us": ("up","down"), "growth_oecd": ("up","down"),
    "inflation": ("up","down"), "dollar": ("up","down"),
    "vix": ("above","below"), "fed": ("hiking","cutting","hold")}
CENTRAL = ("hiking","cutting","pause")
CROWD = ("long90","short10","long_exit","short_exit")
TAX_SRC = "https://www.irs.gov/pub/irs-drop/n-11-17.pdf"
# Dated exceptions to the normal IRS schedule. Statutory deadline before local relief.
EXTENSIONS = {
    2020: ((7,15),"https://www.irs.gov/newsroom/tax-day-now-july-15-treasury-irs-extend-filing-deadline-and-federal-tax-payments-regardless-of-amount-owed"),
    2021: ((5,17),"https://home.treasury.gov/news/press-releases/jy0065")}


@lru_cache(None)
def axis():
    return pd.bdate_range(wide("fx").index.min(),END,name="date")


def tax_dates():
    rows = []
    for year in range(axis()[0].year,END.year+1):
        deadline, source = pd.Timestamp(year,4,15), TAX_SRC
        dc = pd.Timestamp(year,4,16)
        dc += {5:-1,6:1}.get(dc.weekday(),0)*DAY
        while deadline.weekday() >= 5 or (year >= 2007 and deadline == dc):
            deadline += DAY
        if year in EXTENSIONS:
            (month, day),source = EXTENSIONS[year]
            deadline = pd.Timestamp(year,month,day)
        if year == 2007:
            source = "https://www.irs.gov/pub/irs-news/ir-07-015.pdf"
        # Use the scheduled nationwide filing day, never a later outage concession.
        rows.append(("USA","calendar","IRS","us_tax",deadline,deadline,source))
    return pd.DataFrame(rows,columns=["economy","family","instrument","event","date","known","source"])


def calendar(dates, freq):
    sessions = xc.get_calendar("XNYS",start=f"{axis()[0].year-1}-01-01",
                               end=f"{END.year+1}-01-01").sessions
    order = sessions.to_series().groupby(sessions.to_period("M"))
    last = order.cumcount(ascending=False) < 3
    first = order.cumcount() < 2
    frame = pd.DataFrame(index=axis())
    frame["month_last3"] = frame.index.isin(sessions[last])
    frame["month_first2"] = frame.index.isin(sessions[first])
    frame["quarter_last3"] = frame.month_last3 & (frame.index.month%3 == 0)
    frame["dec_last14"] = (frame.index.month == 12) & (frame.index.day >= 18)
    frame["jan_first7"] = (frame.index.month == 1) & (frame.index.day <= 7)
    frame["march"] = frame.index.month == 3
    frame["march_last3"] = frame.march & frame.month_last3
    frame["us_tax"] = frame.index.isin(tax_dates().date)
    if freq == "W":
        frame = frame.resample("W-FRI").max()
    return frame.reindex(dates).astype(float)


def ny17(idx):
    return (pd.DatetimeIndex(idx) + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")


def c01_regimes():
    """Use the original C01 joins, labels, segmentation and expiries with the extended cut."""
    stage()
    import features as f
    events = {}
    for key in f.MACRO:
        q = pd.read_csv(CACHE / "c01_macro" / (key + ".csv"), parse_dates=["release","reference"])
        q["available_utc"] = f.times(q.available_utc)
        events[key] = q.sort_values("available_utc",kind="stable")
    for key, sym, source in (("vix","VIX","markets"), ("dollar","DXY","fx")):
        price = wide(source)[sym].dropna()
        x = price.rename("close").rename_axis("date").reset_index()
        part = x.groupby(f.segmented(x.date)).close
        z = part.diff(63) if key == "dollar" else x.close - part.transform(lambda s:s.rolling(252).median())
        events[key] = x.assign(reference=x.date, release=x.date, available_utc=ny17(x.date),
                               value=z, status="completed_session", source=sym)
    labels = f.History.regime(SimpleNamespace(events=events),
                              pd.DataFrame({"date":axis(),"cut_utc":ny17(axis())}))
    for key in events:
        stamps = labels[key+"_available_utc"]
        assert (stamps.isna() | (stamps <= labels.cut_utc)).all()
    fields = ["date"] + list(events) + [k+"_available_utc" for k in events]
    labels[fields].to_csv(CACHE / "c01_regimes.csv",index=False)
    print("C01 labelled sessions", {k:int(labels[k].ne("").sum()) for k in events})


@lru_cache(None)
def common():
    return pd.read_csv(CACHE/"c01_regimes.csv",parse_dates=["date"],index_col="date",keep_default_na=False)


def asof(frame, days, limit):
    return frame.sort_index().reindex(days,method="ffill",tolerance=limit*DAY)


@lru_cache(None)
def positions():
    return pd.read_csv(CACHE/"positions.csv",parse_dates=["report_date","release_date","available"])


@lru_cache(None)
def crowded(pair, trader):
    p = positions()
    g = p[(p.asset==pair) & (p.group==trader)].sort_values("available")
    # Asia has no sufficient domestic futures history in this archive. The
    # aggregate is a USD state only. Never present it as a domestic position.
    if g.percentile.notna().sum()==0 and pair.startswith("USD") and pair!="USD7":
        return crowded("USD7", trader)
    if g.empty:
        raise ValueError((pair, trader))
    assert (g.available>g.release_date).all()
    q = asof(g.set_index("available"),axis(),14)
    valid = ((q.index-q.report_date).dt.days <= 14) & q.percentile.notna()
    result = pd.DataFrame(index=q.index)
    result["rank"] = q.percentile.where(valid)
    for sign, name in [(1,"long_exit"),(-1,"short_exit")]:
        days = pd.DatetimeIndex(g.loc[(g.unwind==sign) & g.percentile.notna(),"available"])
        last = pd.Series(days,index=days).reindex(q.index,method="ffill",tolerance=41*DAY)
        result[name] = last.notna().astype(float).where(valid)
    result["long90"] = (q.percentile > .90).astype(float).where(valid)
    result["short10"] = (q.percentile < .10).astype(float).where(valid)
    result["basis"] = g.basis.iloc[0]
    return result


@lru_cache(None)
def stabs():
    q = pd.read_csv(ROOT/"events/equity.csv",parse_dates=["date","known"])
    q = q[(q.family=="equity10") & (q.event=="stabilisation")].copy()
    assert q.date.eq(q.known).all()
    q["decline"] = q.peak_to_trough_sessions.between(21,42)
    rank = crowded("USD7","lev")["rank"]
    q["rank"] = asof(rank,pd.DatetimeIndex(q.date),3).to_numpy()
    q["joint"] = q.decline & (q["rank"] > .8)
    return q


def freeze_special():
    tax_dates().to_csv(ROOT/"events/tax.csv",index=False)
    q = stabs()
    q = q[q.joint].copy()
    q["family"],q["event"] = "crowded","stabilisation"
    q["position_source"] = "https://publicreporting.cftc.gov/resource/gpe5-46if.csv"
    q[["economy","family","instrument","event","date","known","source","episode",
       "peak_to_trough_sessions","position_source"]].to_csv(ROOT/"events/crowded.csv",index=False)


def label(r, bucket):
    return r.eq(bucket).astype(float).where(r.notna() & r.ne(""))


def percentile_flags(s, lookback=252):
    cut = s.shift(1).rolling(lookback).quantile(.80)
    ok = s.notna() & cut.notna()
    return (s > cut).astype(float).where(ok), (s <= cut).astype(float).where(ok)


def drawdown(index):
    px = wide("markets")[index].dropna()
    x = pd.DataFrame(index=px.index)
    x["dd"] = (px <= .9*px.cummax()).astype(float)
    m = stabs()
    m = m[m.instrument==index]
    for key, days in [("stab",m.date),("joint",m.loc[m.joint,"date"])]:
        offsets = np.arange(len(x))
        ids = x.index.get_indexer(days)
        assert (ids >= 0).all()
        # The recognised event only enters the following session.
        since = offsets - np.maximum.accumulate(np.where(np.isin(offsets,ids),offsets,-100000))
        if key=="stab":
            x["stab1"] = ((since>=1)&(since<=21)).astype(float)
            x["stab2"] = ((since>=22)&(since<=42)).astype(float)
        else:
            x["joint"] = ((since>=1)&(since<=42)).astype(float)
            dates = crowded("USD7","lev")["rank"].dropna().index
            # Keep follow-up to an observed event even across later reporting gaps.
            x["joint"] = x.joint.where((x.index.isin(dates)) | x.joint.eq(1))
    return x


@lru_cache(None)
def equity_states(index):
    return drawdown(index)


def focal_change(pair,freq):
    p = wide("fx")[pair].reindex(axis())
    if freq=="W":
        p = p[p.index.weekday==4]
    return np.log(p).diff()


def states(pair, freq):
    """State matrix. NaN denotes unobservable labels, not the low bucket."""
    code = CURRENCIES[pair]
    ret = focal_change(pair,freq)
    dates = ret.index
    x = pd.DataFrame(index=dates)
    m = wide("markets")
    v = m.VIX.dropna()
    vh,vl = percentile_flags(v)
    x["vix_hi"], x["vix_lo"] = asof(vh,dates,4),asof(vl,dates,4)
    p = wide("fx")[pair].dropna()
    dif = np.log(p.reindex(axis())).diff().reindex(p.index)
    # Trading-day windows permit isolated exchange holidays. A seven-day
    # break resets both the return window and the trailing reference set.
    rv = dif.rolling(21,min_periods=18).std().where(p.index.to_series().diff(21).dt.days.le(40))
    prior = rv.shift(1).rolling(252,min_periods=200).quantile(.80)
    ok = rv.notna() & prior.notna() & p.index.to_series().diff(252).dt.days.le(420)
    epoch = p.index.to_series().diff().dt.days.gt(7).cumsum()
    ok &= epoch.eq(epoch.shift(273))
    x["rv_hi"] = rv.gt(prior).astype(float).where(ok)
    x["rv_lo"] = rv.le(prior).astype(float).where(ok)
    iv = pd.read_csv(CACHE/"iv.csv",parse_dates=["available","ref"])
    iv = iv[iv.symbol==pair].set_index("available")
    q = asof(iv,dates,30)
    ready = q.cut.notna() & q.iv.notna() & ((q.index-q.ref).dt.days<=45)
    x["iv_hi"] = (q.iv>q.cut).astype(float).where(ready)
    x["iv_lo"] = (q.iv<=q.cut).astype(float).where(ready)
    for name, idx in [("sp","SPX"),("local",LOCAL[code][1])]:
        z = asof(equity_states(idx),dates,4)
        for k in z:
            if name=="local" and idx=="SPX":
                continue
            x[name+"_"+k] = z[k]
    labels = common().reindex(dates)
    for key, buckets in C01_LABELS.items():
        for bucket in buckets:
            x[key+"_"+bucket] = label(labels[key],bucket)
    ph = policy()
    ph = ph[(ph.economy==code) & (ph.eligible==1)].set_index("date").phase
    for b in CENTRAL:
        x["local_"+b] = label(ph.reindex(dates),b)
    x = x.join(calendar(dates,freq))
    for group in ("nc","lev","am"):
        pos = crowded(pair,group).reindex(dates)
        for b in CROWD:
            x[group+"_"+b] = pos[b]
    w = 252 if freq=="D" else 52
    sig = ret.shift(1).rolling(w,min_periods=w//2).std(ddof=1)
    sig = sig.where(ret.expanding().count().shift(1).ge(w//2)
                    & (dates >= p.index.min()+365*DAY))
    x["big_move"] = ret.abs().gt(2*sig).astype(float).where(sig.gt(0) & ret.notna())
    return x.loc[ret.notna()]


def build_labels():
    for pair in FX:
        for freq in ("D","W"):
            x = states(pair,freq)
            assert x.isin([0.,1.,np.nan]).all().all()
            x.to_csv(CACHE/"states"/f"{pair}_{freq}.csv",float_format="%.0f",index_label="date")


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("c01","special","states"))
    opt = p.parse_args()
    (CACHE/"states").mkdir(exist_ok=True)
    {"c01":c01_regimes,"special":freeze_special,"states":build_labels}[opt.step]()
