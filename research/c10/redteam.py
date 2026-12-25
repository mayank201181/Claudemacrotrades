"""Adversarial checks for the near-line statistic.

No tuning. The clocks, information sets and exclusions below are sensitivity
tests, not additional predictors. Do not promote the future-line control or
a forward-shifted Yahoo mark to a real-time input.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

from fetch import ROOT
from redteam_sources import acknowledgements

HORIZONS = (1,5,10)
GAP = 20
DAYS = 365
RATIO = 0.99
SEED = 20261217


@dataclass
class Record:
    dates: pd.DatetimeIndex
    buy: np.ndarray
    censor: pd.Timestamp
    horizon: int

    def __post_init__(self):
        assert self.horizon in HORIZONS
        assert self.dates.is_monotonic_increasing and self.dates.is_unique
        self.pos = np.arange(len(self.dates))
        self.events = np.flatnonzero(self.buy)
        self.edates = self.dates[self.events]
        self.first = np.r_[True,np.diff(self.events)>GAP]
        self.starts = self.events[self.first]
        self.within = self.dates <= self.censor
        self.trailing = self.dates - pd.DateOffset(years=2)
        # Use the nearest episode start, with a midpoint tie assigned left.
        # Positive leads always follow the next operation's episode.
        midpoint=(self.starts[1:]+self.starts[:-1])//2
        self.cluster=np.searchsorted(midpoint,self.pos,side='left')
        self.age = self.pos - np.maximum.accumulate(np.where(self.buy,self.pos,-10**6))
        self.truth = self.leads(self.events)
        self.launch = self.leads(self.starts)
        following=np.searchsorted(self.events,self.pos[self.truth],side='right')
        self.cluster[self.truth]=(np.cumsum(self.first)-1)[following]
        assert (self.cluster>=0).all() and (self.cluster<len(self.starts)).all()
        self.valid = self.pos+self.horizon < self.within.sum()
        # Quarterly release day or the disclosed conservative proxy for older material.
        d = pd.read_csv(ROOT/'redteam_disclosures.csv',parse_dates=['period_start','period_end','date'])
        q = d[d.zero_month==0].set_index('period_end')
        self.released = pd.DatetimeIndex(q.date.reindex(self.edates.to_period('Q').to_timestamp('Q')))
        assert not self.released.hasnans
        assert (self.released>self.edates).all()
        self.early = list(self.released)
        for date, published, _, _ in acknowledgements():
            i = self.edates.get_loc(pd.Timestamp(date))
            assert self.early[i] > pd.Timestamp(published)
            self.early[i] = pd.Timestamp(published)

    def leads(self, events):
        # t excluded. Incomplete tails are dropped separately by self.valid.
        return (np.searchsorted(events,self.pos+self.horizon,side='right') >
                np.searchsorted(events,self.pos,side='right'))

    def state(self, marks, public=False, first_only=False, future=False, last=False, lag=0):
        """Date-ordered, single-pass update. Never back-fill an unknown line."""
        benchmark = marks.shift(1).iloc[self.events].to_numpy()
        reg = np.zeros(len(self.pos),dtype=bool)
        line = np.full(len(self.pos),np.nan)
        for k in range(len(self.events)):
            date = self.edates[k]
            seen = (self.early[k] if public=='confirmed' else self.released[k]) if public else date
            start = self.dates.searchsorted(seen)+lag
            end = self.dates.searchsorted(date+pd.Timedelta(days=DAYS),side='right')
            reg[start:end] = True
            if first_only and not self.first[k]:
                continue
            if future:  # Negative control, no change to the at-risk set.
                start = max(0,start-self.horizon)
            stop = self.trailing.searchsorted(date,side='right')
            if last:
                line[start:stop]=benchmark[k]
            else:
                line[start:stop]=np.fmax(line[start:stop],benchmark[k])
        return reg,line


def summarize(record, universe, near, y):
    idx = np.flatnonzero(universe)
    block = record.cluster[idx]
    assert (block>=0).all()
    a,b = near[idx],y[idx]
    near_count,far_count = int(a.sum()),int((~a).sum())
    near_hits,far_hits = int(b[a].sum()),int(b[~a].sum())

    def rate(hits,n):
        return hits/n if n else np.nan

    def n_ep(selector):
        return len(np.unique(block[selector]))

    loo = []
    dropped=[]
    # Cluster deletion leaves the historical reference series fixed.
    for c in np.unique(block):
        keep = block!=c
        near_stat,far_stat = keep & a,keep & (~a)
        if near_stat.any() and far_stat.any():
            loo.append(b[near_stat].mean()-b[far_stat].mean())
            dropped.append(record.dates[record.starts[c]].date())
    return dict(episodes=n_ep(np.ones(len(idx),dtype=bool)), hit_episodes=n_ep(b),
                near_episodes=n_ep(a), near_hit_episodes=n_ep(a&b),
                far_episodes=n_ep(~a), far_hit_episodes=n_ep((~a)&b),
                near_days=near_count, near_hits=near_hits, far_days=far_count, far_hits=far_hits,
                near_rate=rate(near_hits,near_count), far_rate=rate(far_hits,far_count),
                spread_pp=100*(rate(near_hits,near_count)-rate(far_hits,far_count)),
                valid_deletions=len(loo), loo_min_pp=100*min(loo,default=np.nan),
                loo_max_pp=100*max(loo,default=np.nan),
                omit_for_min=dropped[int(np.argmin(loo))] if dropped else '',
                inference='descriptive. Delete one episode block at a time, keeping lines fixed')


def cases(record,marks,clock,primary):
    """Test definitions fixed in advance. Keep the opportunity set explicit."""
    marks=marks.reindex(record.dates)
    assert marks.index.equals(record.dates)
    instant,line=record.state(marks)
    public,published=record.state(marks,public=True)
    clean=record.age>=GAP
    normal=record.truth
    launch=record.launch
    all_rows=np.ones(len(marks),dtype=bool)
    tests=[
        ('instant',instant,line,normal),
        ('public',public,published,normal),
        ('public_first_only',public,published,launch),
        ('instant_first_only',instant,line,launch),
    ]
    if primary:
        known,recognized=record.state(marks,public='confirmed')
        one,line_one=record.state(marks,lag=1)
        five,line_five=record.state(marks,lag=5)
        tests += [
            ('one_session_lag',one,line_one,normal),
            ('five_session_lag',five,line_five,normal),
            ('confirmed',known,recognized,normal),
            ('confirmed_first_only',known,recognized,launch),
            ('instant_on_public_dates',public & np.isfinite(published),line,normal),
            ('A_actual_days_public_line',instant,published,normal),
            ('B_instant_with_line',all_rows,line,normal),
            ('B_public_with_line',all_rows,published,normal),
            ('B_public_first_only',all_rows,published,launch),
            ('excluding_buy_close',instant & (~record.buy),line,normal),
            ('first_trigger',instant,record.state(marks,first_only=True)[1],normal),
            ('latest_trigger',instant,record.state(marks,last=True)[1],normal),
            ('future_trigger_invalid',instant,record.state(marks,future=True)[1],normal),
            ('clean_launch',instant & clean,line,launch),
            ('clean_launch_public',public & clean,published,launch),
        ]
    for name,risk,trigger,outcome in tests:
        elig=record.valid & np.isfinite(marks.to_numpy()) & risk & np.isfinite(trigger)
        near=marks.to_numpy()>=RATIO*trigger
        periods=[('2022+',record.dates.year>=2022)]
        if primary:
            periods+= [('full',all_rows),('pre_disclosure_era',record.dates.year<2001),
                       ('post_disclosure_era',record.dates.year>=2002)]
        for period,sub in periods:
            sample=elig&sub
            no_line=record.valid & risk & np.isfinite(marks.to_numpy()) & (~np.isfinite(trigger)) & sub
            yield dict(no_line_days=int(no_line.sum()),no_line_hits=int((no_line & outcome).sum()),
                       no_line_hit_episodes=len(np.unique(record.cluster[no_line & outcome])),horizon=record.horizon,period=period,clock=clock,scenario=name,
                       first=record.dates[sample].min().date() if sample.any() else '',
                       last=record.dates[sample].max().date() if sample.any() else '',
                       **summarize(record,sample,near,outcome))


def clock_inputs(refresh=False):
    """Dimensionless close indices preserve relative distances under rescaling.

    Keep the whole weekday grid for the timing shifts. Reindex to the
    primary opportunity set only after moving the Yahoo labels. Daily marks
    outside the maximum two-year modern lookback cannot enter these tests.
    """
    path=ROOT/'redteam_clock_inputs.csv'
    if refresh:
        from redteam_clock import h10, yahoo_date
        from fetch import LAST
        weekdays=pd.bdate_range('2020-01-01',LAST,name='date')
        raw=pd.DataFrame({'H10_noon':h10(), 'Yahoo_D':yahoo_date().close}).reindex(weekdays)
        index=raw.apply(lambda x:x/x.dropna().iloc[0])
        index.to_csv(path)
    data=pd.read_csv(path,parse_dates=['date'],index_col='date',float_precision='round_trip')
    assert data.index.equals(pd.bdate_range(data.index.min(),data.index.max()))
    return data


def audit(record,primary_marks):
    """Hold the primary session grid fixed while replacing only the mark."""
    alternate=clock_inputs()
    yd=alternate.Yahoo_D
    inputs={'primary':primary_marks,'H10_noon':alternate.H10_noon,'Yahoo_D':yd,
            'Yahoo_D_minus_1':yd.shift(1),'Yahoo_D_plus_1_invalid':yd.shift(-1)}
    rows = [r for clock,marks in inputs.items() for r in cases(record,marks,clock,clock=='primary')]
    # Compare clocks on exactly the same set of forecast origins. The raw
    # columns also report results on each clock's maximal available sample.
    comparisons={}
    common=record.valid & (record.dates.year>=2022)
    for clock,marks in inputs.items():
        aligned=marks.reindex(record.dates)
        risk,line=record.state(aligned)
        common &= risk & np.isfinite(line) & np.isfinite(aligned.to_numpy())
        comparisons[clock]=aligned.to_numpy()>=RATIO*line
    for clock,near in comparisons.items():
        rows.append(dict(no_line_days=0,no_line_hits=0,no_line_hit_episodes=0,horizon=record.horizon,period='2022+',clock=clock,scenario='matched_clock_dates',
                         first=record.dates[common].min().date(),last=record.dates[common].max().date(),
                         **summarize(record,common,near,record.truth)))
    return pd.DataFrame(rows)


def curve_check():
    """Check whether the displayed turning point survives episode deletion."""
    from redteam_curve import run as independent_fit
    curve=independent_fit()
    five=curve[curve.horizon==5]
    peak=five.loc[five.five_session_peak].iloc[0]
    upper=five.loc[five.close.idxmax()]
    rest=upper.log_odds_from_peak-upper.delta_rv20
    deleted=pd.read_csv(ROOT/'redteam_curve_loo.csv').query('horizon==5')
    assert deleted.first_above_25.isna().all()
    return f"""## The apparent ceiling comes from recomputing volatility

An [independent Newton fit](redteam_curve.csv) reproduces the headline curve. Moving only the last close from {peak.close:.2f} to {upper.close:.2f} raises annualized realized volatility from {peak.rv20:.2f}% to {upper.rv20:.2f}%. The direct volatility term cuts five-session log odds by {abs(upper.delta_rv20):.3f}, outweighing {rest:+.3f} from both gap and both speed terms combined. The partial effect of level remains positive at {upper.close:.2f} with speeds and volatility fixed. **Do not infer that officials tolerate higher levels.**

[Refitting without each episode block](redteam_curve_loo.csv) puts current five-session estimates at {deleted.current_p.min():.2%}–{deleted.current_p.max():.2%}. The fitted peaks span {deleted.peak_close.min():.2f}–{deleted.peak_close.max():.2f} and {deleted.peak_p.min():.2%}–{deleted.peak_p.max():.2%}. No deletion reaches 25% within the scan. These sensitivity ranges hold later signal history fixed and omit model-selection uncertainty."""


def render(table):
    """Source every figure from the audit run and the recorded clock checks."""
    s=table[table.horizon==5]
    modern=s[s.period=='2022+'].set_index(['clock','scenario'])
    current=modern.loc['primary']
    base=current.loc['instant']
    public=current.loc['public']
    broad=current.loc['B_public_with_line']
    allbase=current.loc['B_instant_with_line']
    early_ack=current.loc['confirmed']
    launch=current.loc['instant_first_only']
    no_buy=current.loc['excluding_buy_close']
    early=s[(s.clock=='primary') & (s.period=='pre_disclosure_era')].set_index('scenario')
    pre=early.loc['instant']
    allq=table.loc[(table.period=='full') & (table.scenario=='public') & (table.clock=='primary')]
    assert (allq.near_hits+allq.far_hits).eq(0).all()
    episodes=pd.read_csv(ROOT/'redteam_attribution.csv',parse_dates=['episode'])
    hits=episodes[(episodes.scenario=='confirmed') & (episodes.horizon==5) &
                  ((episodes.near_hits+episodes.far_hits)>0)]
    confirmed_dates=', '.join(hits.episode.dt.strftime('%b %Y'))
    align=pd.read_csv(ROOT/'redteam_alignment.csv',parse_dates=['first','last'])
    align=align[(align.span=='through last available') & (align['first'].dt.year==2022)]
    noon=align[align.benchmark=='H10 NY noon'].set_index('daily_label_minus_benchmark_sessions')
    duka=align[align.benchmark=='Dukascopy NY 17'].set_index('daily_label_minus_benchmark_sessions')
    n0,n1=noon.loc[0],noon.loc[1]
    dx,dy=duka.loc[0],duka.loc[1]
    clocks=modern.xs('matched_clock_dates',level='scenario')
    common=clocks.loc['primary']
    assert (clocks.near_days+clocks.far_days).nunique()==1

    def count(d):
        return int(d.near_days+d.far_days)

    def row(label,case):
        d=current.loc[case]
        diff=f'{d.spread_pp:+.2f}' if d.hit_episodes else '—'
        deletion=f'{d.loo_min_pp:+.2f} to {d.loo_max_pp:+.2f}' if d.hit_episodes and d.valid_deletions else '—'
        return (f'| {label} | {d.near_hits}/{d.near_days} | {d.far_hits}/{d.far_days} | '
                f'{diff} | {d.near_hit_episodes}/{d.episodes} | {deletion} |')
    shown=[
        ('A · Actual dates known at close','instant'),
        ('A · Omit closes on buying days','excluding_buy_close'),
        ('A · First-day targets only','instant_first_only'),
        ('A · First day after 20 quiet sessions','clean_launch'),
        ('A · Latest trigger instead of highest','latest_trigger'),
        ('A · Recognized one session later','one_session_lag'),
        ('A · Recognized five sessions later','five_session_lag'),
        ('A · Quarterly disclosure only','public'),
        ('A · Disclosure plus two official confirmations','confirmed'),
        ('B · All dates with an actual line','B_instant_with_line'),
        ('B · All dates with a quarterly disclosed line','B_public_with_line'),
        ('B · Disclosed line, first-day targets','B_public_first_only'),
    ]
    body='\n'.join(row(label,case) for label,case in shown)
    return f"""# Red team | A useful ranking needs a visible line

**The near-line advantage survives changing clocks, but its size depends on when traders recognize an operation.** In 2022–26, the five-session gap is {base.spread_pp:.2f} percentage points in regime A. Across all B dates with a two-year reference, it falls from {allbase.spread_pp:.2f} points with immediate recognition to {broad.spread_pp:.2f} using quarterly disclosures. With no public reference, {broad.no_line_hits}/{broad.no_line_days} windows hit ({broad.no_line_hits/broad.no_line_days:.1%}, {broad.no_line_hit_episodes} episodes), slightly above the {broad.near_rate:.1%} near-line rate in B. A missing line offers no reassurance.

**The 365-day filter is the main failure.** Requiring quarterly disclosure to enter A leaves {count(public)} eligible five-session windows and removes every hit. This holds at all three horizons, so quarterly-only A cannot establish a hazard rate. Adding [two earlier confirmations](redteam_announcements.txt) restores {early_ack.near_hits+early_ack.far_hits} positive windows, all from {confirmed_dates}. The one- and five-session lags below assume perfect recognition after a delay.

{curve_check()}

## Five-session tests, 2022–26

Hits over eligible closes are descriptive. Inference uses **episode blocks**. The episodes column gives near-hit episodes over represented blocks. The final column deletes one block at a time, preserving subsequent reference history. Dashes mean no hit episode. Controls belong to the nearest first day, positive windows to their next operation’s episode.

| Sample and timing | Near | Far | Gap, pp | Episodes | Delete-one gap, pp |
|---|---:|---:|---:|---:|---:|
{body}

- **Overlap.** The {launch.near_hits} near first-day hits represent {launch.near_hit_episodes} starts. Removing purchase closes gives {no_buy.near_hits+no_buy.far_hits} total hits in {count(no_buy)} windows. Only the aggregate hit count matches the desk note under that exclusion. The quiet filter excludes origins with a buy in the last 20 sessions, including today. [Episode contributions](redteam_attribution.csv)
- **Hindsight.** An intentionally invalid line looking ahead five sessions gives {current.loc['future_trigger_invalid'].spread_pp:.2f} pp. Restricting reference updates to first days gives {current.loc['first_trigger'].spread_pp:.2f} pp. The pre-2001 immediate gap is {pre.spread_pp:.2f} pp on {count(pre)} origins, with {count(early.loc['public'])} meeting the public filter. [Takagi, introductory note 1](https://doi.org/10.6000/1929-7092.2014.03.07) dates the backfill to July 2001. [Publication windows](redteam_disclosures.csv)
- **Date labels.** On {count(common)} common dates, the immediate gap is {common.spread_pp:.2f} pp at 17 NY, {clocks.loc['H10_noon'].spread_pp:.2f} pp at noon and {clocks.loc['Yahoo_D'].spread_pp:.2f} pp using Yahoo labels. The same-label Yahoo return correlates {dx.return_corr:.2f} with Dukascopy’s NY close versus {dy.return_corr:.2f} one weekday forward. The latter uses hindsight. The same-label range contains {int(n0.inside):,}/{int(n0.valid_ranges):,} noon marks versus {n1.inside_rate:.1%} one weekday forward, so keep the original range date. [Clock checks](redteam_alignment.csv) and [last quote](redteam_close_check.csv)

Run `python redteam.py` from this folder to reproduce [all horizon checks](redteam_scores.csv) offline. [Rebased daily marks](redteam_clock_inputs.csv) preserve relative distances. Clock tests keep the primary session grid. The desk replication uses each feed’s own calendar.
"""


def attribution(record,prices):
    """Organize positive origin counts by actual episode rather than trading day."""
    rows=[]
    for mode,label in [(False,'instant'),(True,'public'),('confirmed','confirmed')]:
        reg,line=record.state(prices,public=mode)
        valid=record.valid & reg & np.isfinite(line)
        near=prices.to_numpy()>=RATIO*line
        for ep,start in enumerate(record.starts):
            group=(record.cluster==ep) & valid
            hits=group & record.truth
            launch=group & record.launch
            rows.append(dict(horizon=record.horizon,scenario=label,episode=record.dates[start].date(),
                             near_days=int((group&near).sum()),far_days=int((group&~near).sum()),
                             near_hits=int((hits&near).sum()),far_hits=int((hits&~near).sum()),
                             near_launch_hits=int((launch&near).sum()),far_launch_hits=int((launch&~near).sum()),
                             inference='one episode per row. Counts are overlapping origin dates'))
    return pd.DataFrame(rows)


def compare_panel(record,prices,panel):
    """Independently reconstructed state must agree with all published columns."""
    for flag,prefix in [(False,''),(True,'public_')]:
        risk,line=record.state(prices,public=flag)
        expected={prefix+'regime':risk,prefix+'line':line,
                  prefix+'near':(prices.to_numpy()>=RATIO*line)}
        for col,x in expected.items():
            if col in panel:
                np.testing.assert_allclose(panel[col],x,rtol=0,atol=1e-10,equal_nan=True,err_msg=col)
    if 'episode' in panel:
        np.testing.assert_array_equal(np.flatnonzero(panel.episode),record.starts)
    if 'certified' in panel:
        np.testing.assert_array_equal(panel.certified.astype(bool),record.within)


def run(prices, events, censor, panel=None):
    """prices is a close Series, events carries a boolean for each trading day."""
    assert prices.index.equals(events.index)
    assert isinstance(prices.index,pd.DatetimeIndex)
    assert not events.isna().any() and events.isin([0,1]).all()
    frames=[]
    parts=[]
    for horizon in HORIZONS:
        record = Record(prices.index,events.astype(bool).to_numpy(),pd.Timestamp(censor),horizon)
        verify_information_sets(record,prices)
        if panel is not None:
            compare_panel(record,prices,panel)
        parts.append(attribution(record,prices))
        frames.append(audit(record,prices))
    scores=pd.concat(frames,ignore_index=True)
    assert not scores.duplicated(['clock','scenario','period','horizon']).any()
    assert (scores.near_hits <= scores.near_days).all() and (scores.far_hits <= scores.far_days).all()
    assert (scores.near_hit_episodes <= scores.episodes).all()
    detail=pd.concat(parts,ignore_index=True)
    for (h,name),group in detail.groupby(['horizon','scenario']):
        row=scores.loc[(scores.horizon==h)&(scores.period=='full')&(scores.clock=='primary')&
                       (scores.scenario==name)].iloc[0]
        for col in ['near_days','far_days','near_hits','far_hits']:
            assert group[col].sum()==row[col], (h,name,col)
    detail.to_csv(ROOT/'redteam_attribution.csv',index=False)
    scores.to_csv(ROOT/'redteam_scores.csv',index=False,float_format='%.8f')
    (ROOT/'redteam.md').write_text(render(scores))
    return scores


def verify_information_sets(record,prices):
    """Compare the update loop to a direct historical mask at each boundary."""
    options=(False, True, 'confirmed')
    population=record.pos[record.valid]
    rng=np.random.default_rng(SEED)
    random_days=rng.choice(population,min(500,len(population)),replace=False)
    boundaries=np.r_[record.events,record.dates.searchsorted(record.released),
                     record.dates.searchsorted(record.early),
                     record.dates.searchsorted(record.edates+pd.Timedelta(days=DAYS)),
                     record.dates.searchsorted(record.edates+pd.DateOffset(years=2))]
    checks=np.unique(np.r_[random_days,boundaries-1,boundaries,boundaries+1])
    checks=checks[(checks>0)&(checks<len(record.dates))]
    prior=prices.shift(1).iloc[record.events].to_numpy()
    for method in options:
        public_dates={False:record.edates, True:record.released, 'confirmed':pd.DatetimeIndex(record.early)}[method]
        risk,line=record.state(prices,public=method)
        for i in checks:
            t=record.dates[i]
            eligible=(public_dates<=t) & (record.edates<=t)
            active=eligible & (record.edates>=t-pd.Timedelta(days=DAYS))
            references=eligible & (record.edates>=t-pd.DateOffset(years=2))
            marks=prior[references]
            expected=np.nanmax(marks) if np.isfinite(marks).any() else np.nan
            assert active.any()==risk[i]
            assert np.isclose(expected,line[i],rtol=0,atol=1e-10,equal_nan=True), (method,t)
    for i in random_days:
        future=record.buy[i+1:i+record.horizon+1]
        assert bool(future.any())==record.truth[i]


def verified_through():
    """Only a contiguous extension of quarter-end labels can prove later zeros."""
    df=pd.read_csv(ROOT/'redteam_disclosures.csv',parse_dates=['period_start','period_end','date'])
    final=df.loc[df.zero_month==0,'period_end'].max()
    for month in df.loc[df.zero_month==1].sort_values('period_start').itertuples():
        if month.period_start<=final+pd.Timedelta(days=1):
            final=max(month.period_end,final)
    return final


def main():
    import argparse
    from hashlib import sha256
    digest=sha256((ROOT/'definitions.md').read_bytes()).hexdigest()
    assert digest in (ROOT/'manifest.json').read_text(), 'definitions hash does not match the manifest'
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--panel',default=ROOT/'daily.csv',help='CSV with date,close,buy on the primary session grid')
    args.add_argument('--refresh-clocks',action='store_true',help='Rebuild alternate mark indices from original H.10 and Yahoo downloads')
    options=args.parse_args()
    panel=pd.read_csv(options.panel,parse_dates=['date'],index_col='date',float_precision='round_trip')
    if options.refresh_clocks:
        clock_inputs(refresh=True)
    report=run(panel.close,panel.buy,verified_through(),panel)
    print(report.loc[(report.horizon==5)&(report.period=='2022+'),
                     ['clock','scenario','episodes','near_hits','near_days','far_hits','far_days','spread_pp']].to_string(index=False))


if __name__=='__main__':
    main()
