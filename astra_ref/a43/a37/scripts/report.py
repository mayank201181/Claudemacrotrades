"""Render the study and its numeric evidence ledgers from the frozen tables."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

R=Path(__file__).resolve().parents[1]
def read(name): return pd.read_csv(R/name)
def table(head, rows):
    return '\n'.join(['| '+' | '.join(head)+' |','|'+'|'.join(['---']*len(head))+'|']+
                     ['| '+' | '.join(map(str,row))+' |' for row in rows])
def f(x,n=2): return f'{x:,.{n}f}' if pd.notna(x) else '—'
def integer(x): return f'{int(x):,}'
def ratio(n,d): return '—' if d==0 else f'{n:,}/{d:,} ({100*n/d:.1f}%)'

def main():
    x=read('audit_cells.csv'); ranks=read('ranking_survival.csv')
    b=read('basis_summary.csv'); cohort=read('cohort_calibration_audit.csv')
    tr=read('truncation_summary.csv').set_index('tenor')
    mapping=read('data_map.csv'); ca=read('divergence_card.csv'); carries=read('carry_by_pair.csv')
    cfg=json.loads((R/'audit_config.json').read_text())
    matched=x.dropna(subset=['block_lo','block_hi','hac_lo','hac_hi','wilson_lo','wilson_hi','n_eff'])
    green=x[x.anchor_hits>=30]
    w_s=green[(green.wilson_lo>green.old_ind_hr)|(green.wilson_hi<green.old_ind_hr)]
    strict=x[x.new_rank.notna()].copy()
    in_old_top=x[x.old_rank<=10]
    surv=in_old_top[in_old_top.new_rank<=10].copy()
    supported=surv[(surv.q<=.05)&(surv.placebo==1)&(surv.new_hr>surv.wf_ind_hr)]
    regime=strict.dropna(subset=['wf_brier_gain'])
    common=ranks.common_top_n.sum(); cs=ranks.overlap_common_top10.sum()
    rich=ranks[ranks.strict_comparable>10]
    card=ca[ca.display_card==1]
    ranktest=card.dropna(subset=['card_rankwise_pass'])
    B=b.set_index(['test','metric'])
    def effect(key,which='cond',column='median_abs_pp'):
        return B.loc[(key,which+'_hr_delta_pp'),column]
    widths={k:100*(matched[k+'_hi']-matched[k+'_lo']).median() for k in ['wilson','hac','block']}
    folds=100*(x.walk_spot_hr-x.old_on_walk_dates_hr)
    findings=[]
    def add(id,weak,metric,series,severity,fix,estimand='Cond HR',basis='matched points'):
        z=pd.Series(series,dtype=float).dropna()
        findings.append(dict(id=id,weakness=weak,metric=metric,magnitude=z.abs().median(),unit='pp',p95_abs_pp=z.abs().quantile(.95),
                          max_abs_pp=z.abs().max(),n_cells=len(z),severity=severity,fix=fix,estimand=estimand,effect_type=basis))
    basis_detail=read('basis_detail.csv')
    effects=[
        ('DIR','correct_cross_orientation','Reciprocal cross shown under its inverse label','high','Normalize to quote per base before selecting direction.'),
        ('CARRY','model_forward','Spot strike on FX','high','Use the entry-date outright. Label rate-based estimates and retain missing funding.'),
        ('ASIA','lag_asian_local_session','Asian equity and other close times','med','Use verified common-clock observations. Show the native-session lag as a sensitivity.'),
        ('LON','london_fix','New York noon versus London late afternoon','low','Store provider and fixing time for both legs.'),
        ('CROSS','london_triangle','Published cross versus same-source USD triangle','low','Compare like-time quoted levels with a dimensionally checked triangle.'),
        ('ECB','ecb_direct_vs_h10_triangle','ECB published cross versus NY-noon triangle','low','Compare at a common fixing before attributing a difference to triangulation.'),
        ('BOE','direct_london_vs_h10_triangle','London published cross versus NY-noon triangle','low','Show cross and timestamp effects separately.')]
    for ident,key,name,sev,fix in effects:
        d=basis_detail[basis_detail.test==key]
        for wh in ['cond','joint']:
            add(ident+'-'+wh,name,'Median absolute change on paired windows',d[wh+'_delta_pp'],sev,fix,
                'Cond HR' if wh=='cond' else 'Joint HR')
    add('TRAIN','In-sample choice of direction and strike','Median absolute change on shared evaluation dates',folds,'high','Fit with matured training labels. Freeze the direction and strike for the next fold.')
    add('STRIKE','Legacy calibration moves away from a tested strike','Median absolute change at full-lookback target',cohort.strike_change_pp,'med','Use a reachable order statistic and recompute the hit rate at the strike actually returned.')
    add('COHORT','Recent start-cohort truncation','Recent entrants versus recent expiries at the same strike',cohort.expiry_minus_start_pp,'high','Show both cohort definitions with denominators and the last eligible start.','Cond HR','alternative cohort')
    add('UNCERTAINTY','Overlapping daily observations','Extra interval width (block minus Wilson)',100*((matched.block_hi-matched.block_lo)-(matched.wilson_hi-matched.wilson_lo)),'high','Use a paired circular block interval, HAC cross-check and effective anchor n.','CI width','inference only')
    add('SEARCH','Selecting extremes from a candidate search','Change in individual point estimates after BH',np.zeros(len(x)),'high','Test the full family before sorting, overlay rankwise placebos and label untestable cells.','Cond HR','selection only')
    add('REGIME','Historical regime joint rate vs unconditional rate','Absolute difference on identical legacy windows',100*(x.old_regime_joint_hr-x.old_joint_hr),'high','Use strictly prior states. Compare next-fold Brier scores with an unconditional forecast.','Joint HR','conditional estimand')
    findings=pd.DataFrame(findings)
    findings['sort_group']=findings.effect_type.eq('inference only').astype(int)
    findings=findings.sort_values(['sort_group','magnitude','id'],ascending=[True,False,True]).drop(columns='sort_group')
    findings.to_csv(R/'audit_findings.csv',index=False,float_format='%.10g')
    carry_hits=carries[carries.median_carry_exceeds_quarter_cells>0].sort_values(['median_cell_share_exceeding','fx_pair'],ascending=[False,True])
    topnames=supported.sort_values(['years','anchor','new_rank'])[['anchor','years','candidate','new_rank','old_rank','old_hr','new_hr','wf_ind_hr','ci_lo','ci_hi','q','placebo']]
    topnames.to_csv(R/'supported_survivors.csv',index=False,float_format='%.10g')
    evidence=dict(audit_asof=cfg['asof'],cells=len(x),mapped=len(mapping),public_assets=int((mapping.n.fillna(0)>0).sum()),
             anchors=x.anchor.nunique(),interval_comparable=len(matched),median_interval_width_pp=widths,
             median_nominal_hits=matched.anchor_hits.median(),median_effective_hits=matched.n_eff.median(),
             green=len(green),wilson_sig=len(w_s),survive_hac=int((w_s.hac_difference_significant==1).sum()),
             survive_block=int((w_s.old_block_p<.05).sum()),block_unavailable=int(w_s.old_block_p.isna().sum()),
             strict=len(strict),original_top=len(in_old_top),eligible_top=int(in_old_top.new_rank.notna().sum()),survived=len(surv),
             supported_positive=len(supported),common_top=int(common),common_overlap=int(cs),
             deep_common_top=int(rich.common_top_n.sum()),deep_overlap=int(rich.overlap_common_top10.sum()),
             schoolbook_block_length=cfg['tenors'],ui_card=len(card),card_bh_testable=int(card.div_q.notna().sum()),card_bh=int((card.div_q<=.05).sum()),
             card_own_tested=int(card.div_placebo.notna().sum()),card_own_pass=int((card.div_placebo==1).sum()),
             card_rankwise_tested=len(ranktest),card_rankwise_pass=int((ranktest.card_rankwise_pass==1).sum()),
             card_missing_recent=int(card.legacy_missing_recent_hit.sum()),regime_tested=len(regime),
             regime_improves=int((regime.wf_brier_gain>1e-12).sum()),regime_tied=int((regime.wf_brier_gain.abs()<=1e-12).sum()),
             regime_median_brier_gain=regime.wf_brier_gain.median(),training_abs_median_pp=folds.abs().median(),
             n_effective_halfwidth_defined=len(matched),funding_currency_count=int(read('basis_sources.csv').query("component=='funding' and status=='USED'").asset.nunique()),
             n_carry_pairs=len(carry_hits),placebo_resolution=1/(cfg['draws']+1),
             offsets_min=int(card.unique_block_offsets.min()),offsets_max=int(card.unique_block_offsets.max()),
             old_target_miss_med_pp=cohort.old_target_miss_pp.median(),new_target_miss_med_pp=cohort.nearest_target_miss_pp.median())
    (R/'study_metrics.json').write_text(json.dumps(evidence,indent=2,default=lambda z:z.item(),allow_nan=False)+'\n')
    e=evidence
    lines=['# Hybrid pair selection | Engine audit', '', '## Answer in ten lines','']
    lines += [f"1. The legacy conditional ranking retained **{len(surv)} of {len(in_old_top)}** top-ten places under strict fixed-engine eligibility. Only {e['eligible_top']} original places had eligible funding, clocks and data in the new ranking.",
              f"2. Re-ranking only common candidates preserves **{cs}/{common}** places. Where the common list contained more than ten candidates, the overlap was **{e['deep_overlap']}/{e['deep_common_top']}**.",
              f"3. Across {len(matched):,} comparable cells, median Wilson, block and Newey–West interval widths were **{widths['wilson']:.1f}, {widths['block']:.1f} and {widths['hac']:.1f} pp**. Median nominal anchor hits were {matched.anchor_hits.median():.0f} against {matched.n_eff.median():.1f} effective trials.",
              f"4. Of {len(w_s):,} green cells whose Wilson interval excluded the observed marginal hit rate, **{e['survive_block']:,}** passed the paired block test. On the same evaluation dates, walk-forward selection moved conditional HR by a median absolute **{folds.abs().median():.1f} pp**.",
              f"5. Fixing the reciprocal contract while holding its displayed sign and strike changed conditional HR by **{effect('correct_cross_orientation'):.1f} pp** in the median affected cell. For five correctly oriented London crosses, published versus triangulated levels gave **{effect('london_triangle'):.2f} pp**.",
              f"6. Entry-rate forward strikes moved conditional HR by **{effect('model_forward'):.2f} pp** median absolute and **{effect('model_forward',column='p95_abs_pp'):.2f} pp** at the 95th percentile. A one-session Asian equity lag moved joint HR by **{effect('lag_asian_local_session','joint'):.2f} pp** in the median cell.",
              f"7. On {len(card)} displayed divergence-card places, **{e['card_bh']}/{e['card_bh_testable']}** testable places passed within-scan BH. **{e['card_rankwise_pass']}/{len(ranktest)}** beat the 95th percentile for their rank after reselecting the card under the placebo.",
              f"8. At {int(tr.index[2])} sessions, the median recent sample held {tr.iloc[2].median_matured_starts:.0f} overlapping starts and {tr.iloc[2].median_disjoint:.0f} disjoint windows. At {int(tr.index[5])}, these counts fell to {tr.iloc[5].median_matured_starts:.0f} and {tr.iloc[5].median_disjoint:.0f}.",
              f"9. Prior-state conditioning improved the out-of-sample joint-event Brier score in **{e['regime_improves']}/{len(regime)}** strictly eligible comparisons. Median improvement was **{e['regime_median_brier_gain']:.5f}**, where positive favors the regime filter.",
              f"10. The main panel used **{e['public_assets']}/{e['mapped']}** asset slots and {x.anchor.nunique()} anchors through **{cfg['asof']}**. USD/MXN was the prespecified substitute for offshore USD/CNH. The separate CNH study uses BoE-origin London-noon observations."]
    lines+=['','## Measured changes','', 'Absolute changes are in percentage points. Each comparison holds the other stated inputs fixed. Effects can overlap and do not add.','',
           table(['Change','Affected cells','Median |Δ|','95th pct |Δ|','Outcome'],
            [(r.weakness,integer(r.n_cells),f(r.magnitude),f(r.p95_abs_pp),r.estimand) for r in findings.itertuples()
             if (r.estimand=='Cond HR' and not r.id.startswith(('BOE','SEARCH'))) or r.id in ('ASIA-joint','REGIME','UNCERTAINTY')]).replace('Median |Δ|','Median absolute Δ').replace('95th pct |Δ|','95th pct absolute Δ'),
           '', 'The reciprocal comparison keeps the user-visible side fixed. Recalibrating after inversion can select the opposite side and conceal a mislabeled payoff. The start-versus-expiry row changes the population being measured. The interval-width row changes uncertainty only. Full signed results and joint rates are in `basis_detail.csv`, `cohort_calibration_audit.csv` and `audit_findings.csv`.','',
           '## PRIOR RESEARCH','', (R/'prior_notes.md').read_text().replace('## PRIOR RESEARCH','',1).strip(),'',
           f'Our interval widths agree with the overlap literature. The observed green-to-block attrition combines serial-dependence correction with a paired test that accounts for uncertainty in the candidate marginal. On the no-clock-change comparison, the London triangle effect was small. Per-paper comparisons with this sample are recorded in `prior_research.csv`.','',
           '## Which rankings survive?','',
           'Each entry gives the count of original top-ten names still in the strict top ten, followed in parentheses by the number of original top-ten names eligible for that comparison. “Common” re-ranks both versions on the same candidate set. Short lists can mechanically retain all eligible names.','']
    rows=[]
    for a,g in ranks.groupby('anchor'):
        vals=[]
        for y in sorted(ranks.years.unique()):
            r=g[g.years==y].iloc[0]
            vals.extend([f"{r.legacy_top10_still_top10} ({r.legacy_top10_fixed_eligible})", f"{r.overlap_common_top10}/{r.common_top_n}" if r.common_top_n else '—'])
        rows.append((a,*vals))
    lines.extend([table(['Anchor','5Y retained (eligible)','5Y common','10Y retained (eligible)','10Y common'],rows),'',
                  f"**{len(supported)}** original top-ten places also remained top ten with positive conditional-minus-marginal HR, within-scan BH q ≤ {cfg['bh_alpha']:.2f} and a passed individual shift placebo. The full names are in `supported_survivors.csv`. Below are the highest fixed-ranked examples for each represented anchor and lookback.",''])
    picks=topnames.groupby(['anchor','years'],as_index=False).head(1)
    lines += [table(['Anchor / years','Candidate','Old → new rank','Old → new HR','Fixed block interval','q'],
                    [(f"{r.anchor} / {r.years}",r.candidate,f"{int(r.old_rank)} → {int(r.new_rank)}",
                      f"{100*r.old_hr:.1f}% → {100*r.new_hr:.1f}%",f"{100*r.ci_lo:.1f}–{100*r.ci_hi:.1f}%",f(r.q,3)) for r in picks.itertuples()]),'',
              'The original UI ranks conditional HR within asset class. The pooled ranks above answer the desk-wide selection question. Both pooled and class ranks are in `old_vs_new.csv`. Missing strict ranks reflect a funding or common-clock restriction, or a duplicate proxy. The same-date sensitivity is available alongside every strict result. A selected walk-forward row represents a rule that can change its side and strike at the next calibration, so its HR estimates the decision rule rather than a single historical contract.','',
              '## Inference, selection and sampling','',
              f"- {len(green):,} cells had at least thirty nominal anchor hits. {ratio(e['survive_block'],len(green))} of all green cells both excluded the marginal under Wilson and passed the paired block test. Among Wilson-significant greens, the retention rates were {ratio(e['survive_block'],len(w_s))} with the block test and {ratio(e['survive_hac'],len(w_s))} with HAC. {e['block_unavailable']} of those cells had unavailable block tests.",
              f"- Candidate-by-candidate shifts gave {ratio(e['card_own_pass'],e['card_own_tested'])} exceedances on the displayed card. Ranking anew within each placebo draw gave {ratio(e['card_rankwise_pass'],len(ranktest))}. {e['card_missing_recent']} displayed positions had no recent anchor hits. The legacy display assigned them a zero conditional HR. A comparison with an undefined denominator has no inferential flag.",
              f"- The Monte Carlo draw count was {cfg['draws']}. Discrete circular offsets numbered {e['offsets_min']}–{e['offsets_max']} per displayed candidate; repeated offsets do not increase the number of distinct histories. The minimum attainable add-one p is {e['placebo_resolution']:.4f}. Shared random offset fractions preserve alignment on common calendars, with imperfect cross-candidate synchronization on different calendars. Shifts assume approximate time-shift exchangeability; trends and breaks can violate it.",
              '- The reference card uses the full-period calibration and ranks the absolute recent-minus-full difference. Each period within one row uses the same strike. The second table performs its own recent calibration and then applies it to both histories. The divergence bootstrap imposes a stable joint process under the null. It resamples paired blocks from the full history and computes both the recent and full ratios on each path, preserving their nested relationship.',
              '- Fixed conditional intervals resample the paired anchor/candidate indicators in circular blocks as long as the tenor. HAC uses the ratio influence series on all starts with Bartlett weights through tenor minus one. Effective anchor n matches the binomial variance to the resampled ratio variance, capped at nominal anchor hits. Degenerate or poorly supported intervals are withheld. These are pointwise intervals conditional on the fitted rule path. They are not post-ranking confidence bands.',
              '- The paired null for a conditional ranking is conditional HR equal to the candidate’s marginal HR. For divergence it is recent HR equal to full HR. BH is applied before selecting names within each anchor–lookback scan, with pooled q-values for the tested audit panel. Shared legs and structural breaks limit the interpretation of nominal FDR. The panel uses the tenors of the prespecified anchors. The truncation study covers every supported tenor.',
              '',table(['Tenor (sessions)','Median recent starts','Median recent expiries','Median disjoint','Calendars with ≥20 starts'],
                      [(k,f(v.median_matured_starts,0),f(v.median_matured_expiries,0),f(v.median_disjoint,0),integer(v.meets_20_windows)) for k,v in tr.iterrows()]),'',
              'The expiry cohort includes trades opened before the start of the year. The recent-start cohort includes only trades that could have expired by the cutoff. Neither calculation borrows a future close. The table includes pair calendars with at least 180 observed recent closes; see the exact start and expiry dates in `truncation_cells.csv.gz`.','',
              '## Strike, time and regime interpretation','',
              f"- At unchanged spot and timestamps the median absolute marginal-target mismatch was {e['old_target_miss_med_pp']:.2f} pp under the old search and {e['new_target_miss_med_pp']:.3f} pp using the nearest attainable strike. The old search updated the bracket after passing tolerance, then reported the new midpoint rounded for display.",
              f"- Forward strikes use entry-available annualized rate proxies in each currency, actual elapsed days and simple covered interest parity. There are {e['funding_currency_count']} funded currencies. The approximation omits cross-currency basis, NDF-specific pricing and a matched-maturity OIS curve. Release lags reduce look-ahead exposure; the feed is a historical vintage and may include revisions. Carry exceeds one quarter of the strike at the median entry in at least one cell for {len(carry_hits)} pairs: "+', '.join(carry_hits.fx_pair)+'. Each trigger, denominator, direction and threshold is in `carry_detail.csv`.',
              '- The same-source sterling-cross test compares a separately published contract with a product of two USD legs. The publisher does not disclose whether its own vendors triangulated those quotes. Switching from H.10 to the ECB changes both construction and fixing time. BoE history establishes London late-afternoon observations; the precise historical minute is unverified.',
              '- Matched FX rows use both legs at the same ECB reference procedure, or matching H.10 noon observations where available. For other assets the fixed rank requires a documented common session/fixing class. This is a daily benchmark comparison; executable tick simultaneity is unobserved. Mixed-clock rank sensitivities and the Asian lag remain available. FRED H.10 is a New York noon buying rate. The original vendor’s exact per-asset cut remains unverified.',
              '- Predictive regime comparisons estimate joint hits on prior matched states and fall back to the training unconditional forecast on insufficient support. A positive Brier gain means a lower squared probability error. A high retrospective regime lift alone supplies no forward validation.',
              '', '## Coverage and reproduction','',
              f"The public snapshot and the later private description do not identify every one of the {len(mapping)} intended slots. {int(mapping.id.str.startswith('UNIDENTIFIED').sum())} entries remain unnamed. USD/HUF is explicit; EUR/HUF is the inferred second HUF pair. The public catalogue already has the stated number of crosses before that inferred addition. The archive retains this unresolved inventory difference in `data_map.csv`.",
              '', 'The Brent exposure is BNO; gold and silver are front-futures proxies. The original USO and WTI rows use the same ETF. The source’s Nifty and Singapore ETF proxy identities are retained. ECB fitted AAA yields proxy the German benchmarks. Results cover the observable histories of these instruments. The supplemental CNH analysis identifies the source, fallback-contributor issue and limitations on forward funding separately.',
              '', 'Historical joint and conditional hit rates are physical event frequencies. The study does not estimate a risk-neutral price, executable premium or expected trading return.',
              '', 'Run `python scripts/rebuild.py` from the extracted archive. The README gives the download mode, runtime and table definitions. `checks.csv` records tests and source verification. `manifest.json` supplies each payload file’s hash and row count.']
    qf=read('quoted_forward_check.csv').query("period=='all'").iloc[0]
    cn=read('cnh_supplement.csv')
    same=cn[cn.common_fix==True]
    pos=lines.index('## Coverage and reproduction')
    new=[
        '## Offshore CNH and quoted-forward checks','',
        f"The BoE identified offshore renminbi as its contribution to the IMF SDR basket. The supplemental panel uses its designated distribution, reconciles the basket units and restricts dates to London observation days. Exceptional contributors are not tagged per date. Of {len(cn)} spot comparisons, {len(same)} used the same basket fixing. The fixed forward result is unavailable because offshore funding is missing. The main comparative panel retains the replacement chosen before scoring.",'',
        table(['Second leg / lookback','Legacy Cond HR','Walk-forward spot HR','Block interval','q','Shift placebo'],
        [(f"{r.candidate} / {r.years}Y",f"{100*r.old_hr:.1f}%",f"{100*r.walk_spot_hr:.1f}%",
        f"{100*r.walk_spot_lo:.1f}–{100*r.walk_spot_hi:.1f}%",f(r.walk_spot_q,3),'Pass' if r.walk_spot_placebo==1 else 'Fail' if r.walk_spot_placebo==0 else '—')
        for r in same.sort_values(['candidate','years']).itertuples()]),'',
        f"Against {int(qf.n):,} Bank of England three-month GBP/USD outrights from {qf['first']} to {qf['last']}, the flat DFF/SONIA model had median absolute error {qf.median_abs_error_spot_bp:.2f} bp of spot, rising to {qf.p95_abs_error_spot_bp:.2f} bp at the 95th percentile. The check covers one historical currency pair and maturity. The full comparison is in `quoted_forward_check.csv`.",'',
        '## Application defaults','',
        'The interactive scanner retains all eligible overlapping daily windows, spot-referenced thresholds, and direction and strike chosen on the displayed lookback. It reports nominal windows, anchor-hit support and estimated effective support together. The audited ranking above is an opt-in comparison profile. Source-directory input, JSON output and independent statistical switches are documented in `dashboard.md` and `data_input.md`.',''
    ]
    lines[pos:pos]=new
    (R/'study.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__': main()
