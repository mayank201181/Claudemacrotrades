"""Compare completed historical paths at fixed ages after public events.

All event labels and target dates are established before prices after those
dates are read. Neither membership nor date alignment depends on the moves.
"""
from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass
import argparse

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HORIZONS = (5,10,20,30,60)
BANKS = ("Fed","ECB","BoE","BoJ","RBA","BoC")
EVENTS = ("first_hike","first_cut","hawkish")
GROUPS = {
    "Equities": "SPX NDX DJI RUT SOX SX5E FTSE N225 HSI KOSPI TAIEX ASX200 TSX",
    "Credit": "LQD HYG",
    "Rates": "US2Y US10Y US2Y10Y UK10Y JP10Y AU10Y",
    "FX": "DXY EURUSD GBPUSD USDJPY AUDUSD USDCAD USDCNH USDKRW",
}
LABELS = {"first_hike":"first hike","first_cut":"first cut","hawkish":"hawkish turn",
          "inauguration":"inauguration","tariff":"tariff increase"}


def _period(start,end):
    """Calendar-month age followed by the residual calendar days."""
    months = (end.year-start.year)*12+end.month-start.month
    if start+pd.DateOffset(months=months)>end:
        months -= 1
    return months, (end-(start+pd.DateOffset(months=months))).days


def _policy_rows(panels, today):
    core = pd.read_csv(panels/"policy.csv",parse_dates=["date"]).assign(segment=0)
    more = pd.read_csv(panels/"policy_extra.csv",parse_dates=["date"])
    tables = pd.concat([core,more],ignore_index=True)
    coverage = pd.concat([pd.read_csv(panels/f"coverage_{name}.csv")
                          for name in ("backdrop","event_policy")]).set_index("asset")
    rows, banks = [], []
    for bank in BANKS:
        bank_rates = tables[(tables.bank==bank) & (tables.date<=today)].sort_values("date")
        source = coverage.loc[bank+" policy"]
        if bank_rates.empty or bank_rates.date.duplicated().any():
            raise ValueError("Invalid effective dates for "+bank)
        banks.append(dict(bank=bank,first=bank_rates.date.min(),last=pd.Timestamp(source["last"]),
                          source=source.source,segments=int(bank_rates.segment.nunique())))
        for segment, changes in bank_rates.groupby("segment",sort=False):
            # The first level of a segment only seeds the comparison. A
            # prehistory direction is never inferred from the starting rate.
            previous = previous_date = last_cut = None
            last_side = 0
            for item in changes.itertuples():
                if previous is None:
                    previous = item.rate
                    continue
                difference = round(100*(item.rate-previous),8)
                previous = item.rate
                if difference==0:
                    continue
                side = np.sign(difference)
                events = []
                if previous_date is not None:
                    if side != last_side or (item.date-previous_date).days>=180:
                        events.append("first_hike" if side>0 else "first_cut")
                if side<0:
                    last_cut = item.rate
                elif last_cut is not None and round(100*(item.rate-last_cut),8)>=25:
                    events.append("hawkish")
                    last_cut = None
                for label in events:
                    rows.append(dict(clock=bank,event=label,cohort="policy",anchor_date=item.date,
                                     description=bank+" "+LABELS[label],interrupted=False,
                                     source=source.source,segment=segment,
                                     current_segment=segment==bank_rates.segment.iloc[-1]))
                previous_date, last_side = item.date, side
    return rows, pd.DataFrame(banks)


def inventory(panels, today, cutoff):
    rows,banks = _policy_rows(panels,today)
    political = pd.read_csv(ROOT/"political_dates.csv",parse_dates=["date"]).sort_values("date")
    visible = political[(political.date<=today) & (pd.to_datetime(political.available_utc,utc=True)<=cutoff)]
    last_name = None
    for item in visible.itertuples():
        repeat = item.group=="return"
        interrupted = repeat and last_name != item.description
        rows.append(dict(clock="US",event=item.event,cohort=item.group,anchor_date=item.date,
                         description=item.description,interrupted=interrupted,source=item.url,
                         segment=0,current_segment=True))
        if item.event=="inauguration":
            last_name = item.description
    frame = pd.DataFrame(rows)
    clocks = ["clock","event"]
    if frame.duplicated(clocks+["anchor_date"]).any():
        raise ValueError("Repeated event date")
    latest = frame.loc[frame.current_segment].groupby(clocks).anchor_date.max()
    frame = frame.merge(latest.rename("current_anchor"),left_on=clocks,right_index=True,how="left")
    frame["is_current"] = frame.anchor_date.eq(frame.current_anchor)
    frame["age_days"] = (today-frame.current_anchor).dt.days.astype("Int64")
    return frame,banks


def alignments(events,today):
    """Create absolute match dates independently of the price panels."""
    rows = []
    for (clock,kind),group in events.groupby(["clock","event"],sort=False):
        group = group.sort_values("anchor_date")
        for r in group.itertuples(index=False):
            tags = {"event":r.anchor_date+pd.Timedelta(days=1)}
            if pd.notna(r.current_anchor) and not r.is_current:
                tags["elapsed_days"] = r.anchor_date+pd.Timedelta(days=int(r.age_days))
                if kind=="inauguration":
                    months,days = _period(r.current_anchor,today)
                    tags["calendar_age"] = r.anchor_date+pd.DateOffset(months=months)+pd.Timedelta(days=days)
            for basis,target in tags.items():
                # Keep each historical implementation. A later implementation
                # by this age is reported explicitly, never screened ex post.
                later = group.anchor_date.gt(r.anchor_date) & group.anchor_date.le(target)
                row = dict(clock=clock,event=kind,cohort=r.cohort,interrupted=r.interrupted,
                           basis=basis,current_anchor=r.current_anchor,age_days=r.age_days,as_of=today,
                           anchor_date=r.anchor_date,align_date=target,
                           later_same_events=int(later.sum()),is_current=r.is_current)
                rows.append(row)
                if r.interrupted and basis in ("elapsed_days","calendar_age"):
                    special = "interrupted_days" if basis=="elapsed_days" else "interrupted_calendar"
                    rows.append(dict(row,basis=special))
    return pd.DataFrame(rows)


@dataclass
class Market:
    name: str
    group: str
    dates: pd.DatetimeIndex
    price: np.ndarray
    segment: np.ndarray

    @property
    def unit(self):
        return "bp" if self.group=="Rates" else "%"

    def row(self,item):
        # Use the previous available close for a holiday at a matched age.
        # The immediate window begins at the first full close after the event.
        if item.basis=="event":
            p = self.dates.searchsorted(item.align_date)
        else:
            p = self.dates.searchsorted(item.align_date,side="right")-1
        if p<0 or p>=len(self.dates):
            return "outside_history",None
        end = self.dates[p]
        if abs((end-item.align_date).days)>7 or end<=item.anchor_date:
            return "no_nearby_close",None
        q = p+max(HORIZONS)
        if q>=len(self.dates):
            return "incomplete_60",None
        if self.segment[q]!=self.segment[p]:
            return "interrupted_history",None
        prices = self.price[p+np.array(HORIZONS)]
        base = self.price[p]
        moves = prices-base
        if self.unit=="%":
            if base==0:
                return "zero_base",None
            moves *= 100/abs(base)
        row = dict(**item._asdict(),asset=self.name,asset_class=self.group,end_date=end,unit=self.unit)
        for h,move in zip(HORIZONS,moves):
            row["next_"+str(h)] = move
            row["through_"+str(h)] = self.dates[p+h]
        return "complete",row


def _predecessor(panels,today):
    # The linked series includes railways before the industrial series. It
    # never fills SPX or DJI. Only a separate interrupted term row uses it.
    path = panels.parent/"history"/"daily"/"USH_DOW_D.csv"
    if not path.is_file():
        return None
    frame = pd.read_csv(path,parse_dates=["date"])
    frame = frame[frame.date<=today]
    dates = pd.DatetimeIndex(frame.date)
    assert dates.is_unique and dates.is_monotonic_increasing and np.isfinite(frame.close).all()
    segment = np.r_[0,np.cumsum(np.diff(dates.to_numpy(dtype="datetime64[D]").astype(int))>7)]
    return Market("USH_DOW_D","Equities",dates,frame.close.to_numpy(dtype=float),segment)


def markets(panels,cutoff):
    today = None
    for category,names in GROUPS.items():
        for name in names.split():
            paths = [p/"bars"/(name+".csv") for p in (panels,panels.parent/"wide")]
            path = next((p for p in paths if p.is_file()),None)
            if path is None:
                yield name,None
                continue
            frame = pd.read_csv(path,parse_dates=["date"],float_precision="round_trip")
            for c in ("cut_utc","available_utc"):
                if c in frame:
                    stamp = pd.to_datetime(frame[c],utc=True)
                    frame = frame[stamp.isna() | (stamp<=cutoff)]
            frame = frame.dropna(subset=["close"])
            if frame.empty:
                yield name,None
                continue
            if name=="SPX":
                today = frame.date.max()
            frame = frame[frame.date<=today]
            dates = pd.DatetimeIndex(frame.date)
            if not dates.is_unique or not dates.is_monotonic_increasing or not np.isfinite(frame.close).all():
                raise ValueError("Invalid market data "+name)
            segment = np.r_[0,np.cumsum(np.diff(dates.to_numpy(dtype="datetime64[D]").astype(int))>14)]
            yield name,Market(name,category,dates,frame.close.to_numpy(dtype=float),segment)


def summarize(rows):
    output = []
    keys = ["clock","event","cohort","basis","asset","unit"]
    for tags,g in rows.groupby(keys,sort=False):
        g = g.sort_values("end_date")
        independent,done = 0,None
        for r in g.itertuples():
            if done is None or r.end_date>done:
                independent += 1
                done = r.through_60
        meta = dict(zip(keys,tags),n=len(g),n_nonoverlap=independent,
                    as_of=g.as_of.iloc[0],current_anchor=g.current_anchor.iloc[0],age_days=g.age_days.iloc[0],
                    first_end=g.end_date.iloc[0],last_end=g.end_date.iloc[-1],
                    label="Narrative only" if independent<5 else "Descriptive")
        for h in HORIZONS:
            series = g["next_"+str(h)]
            meta[f"up_{h}"] = int(series.gt(0).sum())
            meta[f"down_{h}"] = int(series.lt(0).sum())
            meta[f"flat_{h}"] = int(series.eq(0).sum())
            for stat in ("median","min","max"):
                meta[f"{stat}_{h}"] = getattr(series,stat)()
        output.append(meta)
    return pd.DataFrame(output)


def build(panels: Path, target: Path, cutoff: str):
    panels,target = Path(panels),Path(target)
    target.mkdir(exist_ok=True,parents=True)
    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        cutoff = cutoff.tz_localize("UTC")
        if cutoff==cutoff.normalize():
            cutoff += pd.Timedelta(days=1,seconds=-1)
    cutoff = cutoff.tz_convert("UTC")
    series = dict(markets(panels,cutoff))
    today = series["SPX"].dates[-1]
    events,banks = inventory(panels,today,cutoff)
    schedule = alignments(events,today)
    previous = {"USH_DOW_D":_predecessor(panels,today)}
    rows,missing = [],[]
    for item in schedule.itertuples(index=False):
        out = item._asdict()
        subset = previous if item.basis.startswith("interrupted_") else series
        for name,market in subset.items():
            status,row = market.row(item) if market is not None else ("asset_missing",None)
            if row is not None:
                rows.append(row)
            else:
                out.setdefault(status,[]).append(name)
        missing.append({k:" ".join(v) if isinstance(v,list) else v for k,v in out.items()})
    history = pd.DataFrame(rows)
    coverage = pd.DataFrame(missing)
    assert not history.duplicated(["clock","event","anchor_date","basis","asset"]).any()
    assert (history.end_date>history.anchor_date).all() and (history.through_60<=today).all()
    if __package__:
        from . import event_figures
    else:
        import event_figures
    return event_figures.finish(panels,target,events,banks,history,coverage,today,
                                {**series,**previous},summarize)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("panels",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("cutoff")
    args = parser.parse_args()
    result = build(**vars(args))
    print(result.groupby(["clock","event","basis"]).size().to_string())
