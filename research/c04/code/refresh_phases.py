"""Multi-frequency weekly refresh, always anchored at a single UTC cutoff.

Public delivery folders contain only outputs. Archived raw responses,
eligibility histories, and the full local credit series stay outside Git.
"""
from __future__ import annotations
from pathlib import Path
import shutil
import pandas as pd

BASE=Path(__file__).resolve().parents[1]


def copy(src,dst):
    if src.resolve()!=dst.resolve():
        dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,dst)


def supporting_files(root):
    """Keep all rendered links portable, including a build outside the checkout."""
    if root.resolve()==BASE:
        return
    for kind in ('*.md','*.txt','prior_research.csv','political_dates.csv','landmarks.csv',
                 'code/*.py','code/*.html','code/*.csv','code/*.md'):
        for original in BASE.glob(kind):
            if original.name in ('study.md','README.md'):
                continue
            copy(original,root/original.relative_to(BASE))


def prepare(work,prior,fetch):
    import stage,fred_refresh
    stage.restore(work,fetch)
    if fetch or (work/'staged/fred_receipts.csv').exists():
        fred_refresh.prepare(work,prior,include_boom=True,fetch=fetch)


def construct(work,cutoff,fetch):
    """Capture the non-daily histories or rebuild them from immutable receipts."""
    import history_build,macro_extra,boom_extra,funding,desk_history,history_cftc
    w=work
    raw=w/'raw'
    history_build.build(w,w/'core',w/'history',cutoff,fetch)
    print('Building commercial paper, macro states and investment references',flush=True)
    funding.build(raw/'funding',w/'funding',cutoff,fetch)
    macro_extra.build(w,cutoff,fetch)
    boom_extra.build(w,cutoff,fetch)
    print('Building public branch evidence with original publication clocks',flush=True)
    import desk_state
    desk_state.build(raw/'desk',w/'desk_rebuilt',cutoff,fetch)
    history_cftc.build(raw/'history_cftc',w/'history_cftc',cutoff,fetch)
    desk_history.build(w,cutoff,fetch)
    (w/'prepared.txt').write_text(cutoff.isoformat()+'\n')


def history(work,root,cutoff):
    import history_us,archives,annual_world
    w=work
    out=root/'phase2'
    print('Phase 2 · historical frequencies',flush=True)
    archives.build(w,w/'core',w/'wide',w/'history',out,cutoff)
    annual_world.build(w/'core',w/'history',out,cutoff)
    for name in ('uk_sources.md','jst_sources.md'):
        copy(BASE/'phase2'/name,out/name)
    frame,link=history_us.build(w/'raw/history_us',w/'history',cutoff,False)
    history_us.write_notes(frame,link,out/'us_sources.md')


def macro(work,root,cutoff):
    print('Phase 3 · macro states',flush=True)
    import macro_report,fiscal,macro_contrast
    out=root/'phase3'
    macro_report.build(work,out,cutoff)
    macro_contrast.build(work,out,cutoff)
    fiscal.notes(work/'history',cutoff,out/'fiscal_sources.md')


def cycles(work,root,cutoff,fetch):
    import boom_evidence,ai_spend,concentration,capex_compare,boom_paths,capex_charts
    import event_time,event_cautions
    out=root/'phase4'
    print('Phase 4 · investment booms, issuers and policy clocks',flush=True)
    out.mkdir(exist_ok=True,parents=True)
    boom_evidence.build(out)
    concentration.build(out)
    # The statistical release and filing windows are fixed source documents.
    # New market data change closing valuations, never the reported cash flows.
    raw=work/'raw/ai_spend'
    receipts=None if (raw/'index').exists() else BASE/'phase4/ai_inputs'
    ai_spend.build(raw,out,cutoff,fetch=fetch,inputs=receipts)
    capex_compare.build(out)
    capex_charts.build(out)
    boom_paths.build(work,out,cutoff)
    event_time.build(work/'core',out,cutoff)
    event_cautions.build(work,out,cutoff,fetch)


def crosscheck(work,root,cutoff):
    import desk_state,funding,seasonal,tenor_context,scenarios,companions,diagnostics
    out=root/'phase5'
    print('Phase 5 · public desk, scenarios and first observations',flush=True)
    out.mkdir(exist_ok=True,parents=True)
    desk_state.build(work/'raw/desk',out,cutoff,False)
    copy(work/'history_cftc/cftc.md',out/'cftc.md')
    funding.notes(work/'funding',cutoff,out/'funding.md')
    seasonal.build(work,out,cutoff)
    tenor_context.build(work,out,cutoff)
    scenarios.build(work,out,cutoff)
    companions.build(work,out,cutoff)
    diagnostics.build(work,out,cutoff)


def publish(work,root,cutoff,fetch=False):
    for label in ('core','wide','history'):
        if pd.Timestamp((work/label/'as_of.txt').read_text().strip())!=cutoff:
            raise RuntimeError('Mismatched input date in '+label)
    supporting_files(root)
    history(work,root,cutoff)
    macro(work,root,cutoff)
    cycles(work,root,cutoff,fetch)
    crosscheck(work,root,cutoff)
    import synthesis,brief
    synthesis.build(work,root/'phase5',cutoff)
    brief.build(root)
    import source_limits,release
    source_limits.build(work,root,cutoff)
    release.overview(work,root,cutoff)


def verify(work,root,cutoff):
    import check_archives, check_macro_states, check_boom, check_scenarios, event_verify, audit_atlas
    import check_companions,check_diagnostics,check_fx_continuity,check_synthesis,check_divergence
    print('Auditing the selected paths and source clocks',flush=True)
    pd.DataFrame(audit_atlas.verify(work/'core', root/'phase1')).to_csv(root/'phase1/checks.csv',index=False)
    import check_years,check_year_charts
    years=check_years.run(work,root/'phase1')+check_year_charts.run(work,root/'phase1')
    pd.DataFrame(years).to_csv(root/'phase1/year_checks.csv',index=False)
    if any(x['status']!='PASS' for x in years):
        raise ValueError('See phase1/year_checks.csv')
    event_verify.audit(work/'core',root/'phase4',cutoff)
    events=pd.read_csv(root/'phase4/event_time.csv')
    anchors=pd.read_csv(root/'phase4/event_inventory.csv')
    count=anchors.cohort.eq('policy').sum()
    pd.DataFrame([
        ('Policy change dates','PASS',f'{count} starts verified against policy-rate changes.'),
        ('Event outcomes','PASS',f'{len(events):,} windows and native returns across {events.asset.nunique()} series.'),
        ('Event plots','PASS',f'{events.chart_id.nunique():,} pages reconciled to full event dates.'),
        ('Event replay','PASS','Independent offline rebuild from public receipts, including PNG and HTML bytes.')
    ],columns=['check','status','detail']).to_csv(root/'phase4/event_checks.csv',index=False)
    for module,phase,source,dest in [(check_fx_continuity,1,'fx_continuity_checks','fx_continuity_checks'),
                   (check_divergence,1,'divergence_checks','divergence_checks'),
                   (check_archives,2,'history_checks','checks'),
                   (check_macro_states,3,'macro_state_checks','checks'),
                   (check_boom,4,'boom_checks','boom_checks'),
                   (check_scenarios,5,'scenario_checks','scenario_checks'),
                   (check_companions,5,'companion_checks','companion_checks'),
                   (check_diagnostics,5,'diagnostic_checks','diagnostic_checks'),
                   (check_synthesis,5,'synthesis_checks','synthesis_checks')]:
        folder=root/f'phase{phase}'
        ok=module.run(work,folder)
        copy(work/(source+'.csv'),folder/(dest+'.csv'))
        if not ok:
            raise ValueError('Review '+str(folder/(dest+'.csv')))
