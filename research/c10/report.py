"""Render narratives strictly from tables and dated excerpts."""
from data import *
from context_marks import context
def csvfile(name):
    return pd.read_csv(ROOT/(name+'.csv'))
def one(t,**keys):
    for key,val in keys.items():t=t.loc[t[key].eq(val)]
    assert len(t)==1,keys
    return t.iloc[0]
def odds(row):
    return ' / '.join(f'{row["p"+str(h)]:.2%}' for h in (1,5,10))
def render():
    t=json.loads((ROOT/'today.json').read_text())
    proof=csvfile('curve_bound')
    assert not one(proof,horizon=5).crosses_25 and not one(proof,horizon=5).crosses_50
    t['continuous_check']=proof.to_dict(orient='records')
    t['threshold_note']='No five-session crossing on the full upward ray under A. Mathematical extrapolation beyond observed levels.'
    d=read('daily.csv')
    t['maximum_sample_close']=float(d.close.max())
    (ROOT/'today.json').write_text(json.dumps(t,indent=2,allow_nan=False)+'\n')
    last=d.iloc[-1]
    ep=read('episodes.csv')
    modern=ep.loc['2022':]
    split=csvfile('episode_splits')
    moves=one(split,period='2022-2026',split='all')
    now=t['now']
    scenarios=t['scenarios']
    main=t['models']['A_full']
    b=t['models']['B_full']['scenarios'][0]
    quarterly=t['models']['published_B_full']['scenarios'][0]
    scores=csvfile('model_oos')
    def score(u,h,k='full',sample='instant'):
        return one(scores,fold='pooled',universe=u,horizon=h,model=k,sample=sample)
    a=score('A',5)
    base=score('A',5,'base')
    level=score('A',5,'level')
    placebo=csvfile('placebo').query('draw==0')
    bp=one(placebo,era='modern',metric='boj_share')
    lp=one(placebo,era='modern',metric='near_minus_other_5s')
    first=one(csvfile('redteam_scores'),clock='primary',scenario='instant_first_only',period='2022+',horizon=5)
    pub=one(csvfile('redteam_scores'),clock='primary',scenario='B_public_with_line',period='2022+',horizon=5)
    pubA=one(csvfile('redteam_scores'),clock='primary',scenario='public',period='2022+',horizon=5)
    loo=csvfile('redteam_curve_loo').query('horizon==5')
    delete=loo.loc[loo.dropped_hits.idxmax()]
    rv=csvfile('redteam_curve').query('horizon==5')
    peak=rv[rv.five_session_peak].iloc[0]
    high=rv.loc[rv.close.idxmax()]
    cal=csvfile('calibration')
    bin1=one(cal,horizon=5,universe='A',subset='all',p_low_inclusive=.10,p_high_exclusive=.20)
    only=one(csvfile('current_sensitivity'),universe='A',horizon=5,analysis='modern_only',close=t['close'])
    w=one(csvfile('warning_hits'),universe='A',basis='trailing_5',tier='3',horizon=5,series='MoF/FSA proxy')
    evidence=csvfile('verbal_evidence').query("term==term").iloc[-1]
    note=csvfile('desk_bridge')
    note=note.loc[(note.source=='Yahoo')&note.weekday_carry&note.exclude_buys&note["tail"].eq('quiet_end')&(note.sd_multiplier>1)].set_index('bucket')
    def ratio(r):return f'{int(r.hits)}/{int(r.origins)}'
    def comp(key):
        r=note.loc[key]
        return f'{int(r.hits)}/{int(r.origins)} vs {int(r.desk_hits)}/{int(r.desk_origins)}'
    orig=one(csvfile('desk'),feed='Yahoo',strict_prior=False,end_rule='complete',sd_multiplier=1.)
    dsk=note.loc['all']
    sales=csvfile('yen_selling').iloc[-1]
    sample=t['models']['A_full']['fit']['5']
    lines=[]
    for u in ('A','B'):
        for h in (1,5,10):
            m=score(u,h)
            pair=lambda v:f'{v.brier:.5f} / {v.logloss:.4f}'
            lines.append(f'| {u} · {h} | {m.hits}/{m.origins} | {m.n_hit_episodes}/{m.n_episode_blocks} | {pair(score(u,h,"base"))} | {pair(score(u,h,"level"))} | {pair(m)} |')
    p=csvfile('us_positioning').iloc[0]
    opt,rr=context()
    ts=(dt.datetime.strptime(opt['quoted_jst'],'%H:%M')-dt.timedelta(hours=1)).strftime('%H:%M')
    pr=csvfile('boj_pricing_cells')
    bpct=re.search(r'(\d+)%',pr.iloc[1].excerpt).group(1)
    poll=re.search(r'All (\d+)',pr.iloc[0].excerpt).group(1)
    hike=re.search(r'(\d+) basis points to ([\d.]+%)',pr.iloc[0].excerpt)
    pricing=f"[Money markets]({pr.iloc[1].url}) implied {bpct}% for a hike by the 17 Dec 15:26 Singapore preview. [All {poll} surveyed]({pr.iloc[0].url}) expected +{hike[1]} bp to {hike[2]}."
    var=score('A',5,'warning','transcript')
    first_date=pd.Timestamp(t['horizons']['1'][0]).strftime('%d %b')
    ends=' / '.join(pd.Timestamp(t['horizons'][str(k)][-1]).strftime('%d') for k in [1,5,10])
    x=main['scenarios']
    sections=[f"""# Japan | When the MoF buys yen

**{odds(now)} in 1 / 5 / 10 sessions** from the {t['bar_date']} 17:00 New York bid of **{t['close']:.3f}**. Five-session odds peak at **{t['peak_p5']:.2%} near {t['peak_close']:.2f}**. I would use the level to rank risk and discount the absolute odds. In regime A, the model forecast {a.mean_probability:.2%} on average against {a.rate:.2%} realised. [Today and all scenarios](today.md)

## PRIOR RESEARCH

[Ito and Ito–Yabu](prior_research.csv) find both pace and deviations from a long-run reference matter. Frenkel et al. link large operations to implicit targets. Neither validates a rolling maximum as a defended strike. Fatum–Hutchison group operations. Chen–Watanabe–Yabu address intraday endogeneity, while Beine et al. and Kim–Le study secrecy. BIS and IMF flag carry and rates confounds. NLI reads spring 2026 as slow level defence. Esaka–Fujii find greater persistence after coordinated summer action. The New York Fed confirms US Treasury participation.

## Where the risk sits

- Spot is {abs(last.gap_pct):.2f}% below **{t['line']:.3f}**, the highest pre-purchase mark in two years. The five-session move of {last.move5_pct:+.2f}% is {last.move5_sd:.2f} daily standard deviations at {last.rv20:.2f}% realised vol. A slow-looking move qualifies as fast under the literal rule.
- **The hump is mechanical.** Replacing only the last mark raises annualised vol from {peak.rv20:.2f}% at the peak to {high.rv20:.2f}% at {high.close:.1f}. Its negative coefficient outweighs the price effect. The local level slope remains positive. No reason to reduce tail protection above the peak. [Decomposition](redteam_curve.csv)
- {pricing} [USDJPY at {ts} Singapore]({opt['url']}) showed {opt['usdjpy_1wk_pct']} one-week vol and {float(rr['rr_one_month_25d']):+.2f} one-month 25Δ risk reversal favouring JPY calls.
- [CME leveraged funds]({p.archive_url}) sold a net {abs(p.delta_net):,} contracts to reach {abs(p.net_jpy_contracts):,} short JPY on {p.as_of}, released 17 Dec. Net was more long JPY than {p.pctile_net_3y:.1f}% of three-year readings. This is fresh selling without an extreme short. A yen selloff on weak guidance would test the line. Sustained yen strength would remove that setup.

## Desk reconciliation and timing

**{ratio(dsk)} recovered** by carrying every weekday, excluding purchase-day origins and counting the unfinished tail as quiet. Literal observed Yahoo gives {orig.all_hits}/{orig.all_n}, including {int(orig.all_hits-dsk.hits)} purchase-day hits. With weekly √5 scaling, the carried version gives near {comp('near')}, near-fast {comp('near_fast')}, near-slow {comp('near_slow')} and fast away from the line {comp('fast_far')}. The original price tape and exact treatment of speed are unknown. [Convention bridge](desk_bridge.csv) · [Exact independent match on {len(d):,} sessions](reconciliation.csv)

On certified NY observations since 2022, near is **{lp.near_hits}/{lp.near_origins}** against **{lp.other_hits}/{lp.other_origins}** elsewhere. First-day-only near hits reduce to {first.near_hits} overlapping windows around **{first.near_hit_episodes} starts**. The gap exceeds all {int(lp.draws):,} shuffled histories. BoJ ±2 captures {bp.boj_hits}/{bp.n_boj_eligible_episodes} starts against {bp.null_mean:.1%} shuffled, upper-tail p={bp.upper_tail_p_plus_one:.3f}. These are timing associations. [Placebo](placebo.csv) · [Buckets](buckets.csv)

## Annual walk-forward | 2011–26

A covers each purchase close and the following 365 calendar days. B includes every session. A has no eligible test rows before 2022. Each cell gives Brier / log loss, lower is better. **n = episodes**, shown as hit blocks / all blocks. Day counts overlap.

| Sample · sessions | Hits/days | n | Base | Level | Full |
|---|---:|---:|---:|---:|---:|
"""+'\n'.join(lines),f"""
- **Five sessions in A.** Time since purchase is USEFUL over level. Both speeds, realised vol, BoJ and US dates are COIN FLIP. Each gap alone is COIN FLIP against base in A. The standardised distance is USEFUL in B. The full A change in Brier versus level has a 90% block range of [{a.brier_delta_p05:+.4f}, {a.brier_delta_p95:+.4f}]. [All verdicts](verdicts.csv)
- **Calibration is fragile.** In the 10–20% forecast band, {bin1.hits}/{bin1.origins} windows hit, all from one episode. Dropping one block at a time gives {loo.current_p.min():.2%}–{loo.current_p.max():.2%} now. Fitting only 2022 onward gives {only.probability:.2%} with {int(only.n_hit_episodes)} hit episodes. {pd.Timestamp(delete.dropped_episode):%B %Y} alone contributes {delete.dropped_hits}/{sample['hits']} positive training windows. [Calibration](calibration.csv) · [Refits](current_sensitivity.csv)
- **Publication matters.** A assumes prompt recognition. Waiting for quarterly dates leaves zero hits across {pubA.near_days+pubA.far_days} windows. Published-date B gives {quarterly['p5']:.2%} today and loses to base out of sample. On B days with a disclosed line the near advantage remains {pub.spread_pp:.2f} points. [Red team](redteam.md)
- **Warnings.** GDELT was inaccessible. [Katayama on {pd.Timestamp(evidence.date):%d %b}]({evidence.url}) puts the separate MoF/FSA proxy in tier 3. Its five-session A hit rate was {w.hits}/{w.n_origins} ({w.n_hit_episodes} episodes), yet adding it to level scored {var.verdict} on matched data. [Coverage](coverage.csv) · [Warning leads](warning_hits.csv)

## After intervention

[Six modern episodes](episodes.csv) had median day-one, five- and ten-session lows of {moves.median_low1_pct:.2f}%, {moves.median_low5_pct:.2f}% and {moves.median_low10_pct:.2f}%. Median closes at 5/10/20 were {moves.median_close5_pct:.2f}% / {moves.median_close10_pct:.2f}% / {moves.median_close20_pct:.2f}%. Day ten retained {moves.median_retained_close1_at10_pct:.0f}% of the first close move and {moves.median_retained_low1_at10_pct:.0f}% of the first trough. There was only one firmer-guidance episode and no nearby hike, leaving no direct hike comparison. [Splits](episode_splits.csv) · [Intraday clocks](intraday.csv)

[MoF](operations.csv) bought on {d.buy.sum()} days across {len(ep)} episodes. [1991–2011 selling](yen_selling.csv) covered {sales.n_sell_days} days, {sales.n_episodes} episodes and ¥{sales.sell_100m/1e4:.2f}tn. H.10 noon marks precede 2015, then NY 17:00 bars. Two 1992 lows use separately flagged, approximate supplemental ranges. [Protocol](definitions.md) · [Replay and limitations](README.md)"""]
    (ROOT/'study.md').write_text('\n'.join(sections)+'\n')
    # Start from the model's structured output for a deterministic short edition.
    today=f"""# Yen intervention risk | 17 Dec 2026, 17:54 Singapore

**{odds(now)}** for **1 / 5 / 10 sessions** from **{t['close']:.3f}** on 16 Dec, 17:00 New York (Dukascopy bid). Windows end **{ends} Dec**. The first is already underway. The 18 Dec BoJ decision falls inside the five- and ten-session windows.

| USDJPY close | 1 session | 5 sessions | 10 sessions |
|---:|---:|---:|---:|
"""+'\n'.join(f'| **{r["close"]:.3f}** | {r["p1"]:.2%} | {r["p5"]:.2%} | {r["p10"]:.2%} |' if i==0 else f'| {r["close"]:.1f} | {r["p1"]:.2%} | {r["p5"]:.2%} | {r["p10"]:.2%} |' for i,r in enumerate(x))+f"""

**Peak {t['peak_p5']:.2%} at {t['peak_close']:.2f}**. Neither 25% nor 50% is reached at any higher close in this [fitted equation](curve_bound.csv). The two-year reference is {t['line']:.3f}. Closes above {d.close.max():.2f} exceed the observed range. Only the final close changes, BoJ on. The calculated speed and volatility change too. Higher volatility pulls the curve down above the peak. That decline says little about MoF tolerance.

**Use as a risk zone.** The regime fit spans {len(ep)} episodes ({sample['episodes']} with positive five-session windows). Leaving one out gives {loo.current_p.min():.2%}–{loo.current_p.max():.2%} now. Out of sample it averaged {a.mean_probability:.2%} against {a.rate:.2%} realised, with just {a.n_hit_episodes} hit episodes. All-day B gives {odds(b)}. Using disclosed operations only gives B {quarterly['p5']:.2%} at five sessions and leaves A without positive examples.

Assumes no undisclosed purchase after {t['certified_through']}. No GDELT observations. [Official transcript tier {int(last.verbal)}]({evidence.url}) is a separate check. [Study](study.md) · [Inputs and scenario fits](today.json) · [Red team](redteam.md)
"""
    (ROOT/'today.md').write_text(today)
if __name__=='__main__':render()
