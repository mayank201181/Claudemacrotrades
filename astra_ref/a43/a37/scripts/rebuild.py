"""Run the numerical pipeline from frozen inputs, or refresh public data first."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
GENERATED='''audit_cells.csv audit_config.json old_vs_new.csv divergence_card.csv ranking_survival.csv
basis_detail.csv basis_summary.csv carry_detail.csv carry_by_pair.csv truncation_summary.csv truncation_cells.csv.gz
cohort_calibration_audit.csv cnh_supplement.csv cnh_source.csv replica_conditional.csv.gz replica_comovers.csv.gz
replica_calendar_years.csv.gz replica_audit_parity.csv independent_checks.csv parity_checks.csv audit_findings.csv
study_metrics.json study.md supported_survivors.csv sources.csv checks.csv dashboard_example.json dashboard_compact.json'''.split()

def make_sources():
    rows=[]
    def collect(file,key,link,section,detail):
        for rec in pd.read_csv(ROOT/file,keep_default_na=False).to_dict('records'):
            if not rec.get(link):continue
            rows.append(dict(kind=section,instrument_or_title=rec.get(key,''),url=rec[link],source_detail=rec.get(detail,''),evidence_file=file))
    collect('data_sources.csv','key','url','price','status')
    collect('basis_sources.csv','asset','url','funding/fixing','detail')
    collect('prior_research.csv','title','URL','literature/code','open_status')
    collect('quoted_forward_check.csv','asset','url','quoted forward validation','benchmark')
    rows.extend(dict(kind=k,instrument_or_title=v,url=u,source_detail=d,evidence_file=file) for k,v,u,d,file in [
        ('code','Original scanner','https://github.com/mayank201181/hybrid-pair-selection-package/tree/6f3e201eefcffe685360d5f588d53746b6077451/client/src/lib','Pinned reference','tests/reference/README.md'),
        ('CNH','BoE London-noon offshore quote','https://www.bankofengland.co.uk/markets/market-notices/2016/exchange-rate-information-for-calculation-of-the-sdr-october-2016','Primary contributor notice','cnh_source.csv'),
        ('CNH','BoE-designated IMF distribution','https://www.imf.org/external/np/fin/data/rms_sdrv.aspx','Basket conversion input. Unlabelled exceptional contributors.','cnh_source.csv')])
    pd.DataFrame(rows).to_csv(ROOT/'sources.csv',index=False,lineterminator='\n')

def run(args):
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',
             PYTHONPATH=os.pathsep.join([str(ROOT),os.environ.get('PYTHONPATH','')]))
    p=subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,env=env,text=True,capture_output=True)
    if p.returncode:
        print(p.stdout);print(p.stderr,file=sys.stderr);raise SystemExit(p.returncode)
    return p.stdout

def audit_checks(test_output):
    ntests=int(re.search(r'(\d+) passed',test_output).group(1))
    checks=[]
    def add(key,passed,detail):
        checks.append(dict(check=key,status='PASS' if passed else 'FAIL',detail=detail))
    p=pd.read_csv(ROOT/'parity_checks.csv');live=pd.read_csv(ROOT/'live_rereads.csv');ind=pd.read_csv(ROOT/'independent_checks.csv')
    emp=pd.read_csv(ROOT/'replica_audit_parity.csv');a=pd.read_csv(ROOT/'audit_cells.csv');s=pd.read_csv(ROOT/'data_map.csv')
    add('pytest',ntests>0,f'{ntests} passed; includes hand-worked terminal cases, strike selection, BH, HAC, circular resampling, calendar tests, fixing/carry logic and look-ahead checks.')
    add('30 prices re-read live at collection',len(live)==30 and live.status.eq('PASS').all(), f'{len(live)} independently requested publisher prices matched; largest absolute error {live.abs_difference.max():.10g}. Offline mode preserves the dated source receipt.')
    add('Node TypeScript versus Python',len(p)==5 and p.status.eq('PASS').all(),f'{len(p)} cases, {p.compared_fields.sum()} field comparisons, max absolute error {p.max_abs_error.max():.10g}, tolerance 1e-9. Unchanged pinned TS computational code.')
    n=ind[['anchor','candidate','years']].drop_duplicates().shape[0]
    add('Independent five-cell recomputation',n==5 and ind.status.eq('PASS').all(), f'{n} prespecified cells and {len(ind)} independently reconstructed fields; includes both hit counts, Wilson and HAC.')
    add('All historical legacy cell comparison',not emp.mismatches.any(),f'{len(emp)} comparisons of fields and universes across both baseline reporting pipelines; {emp.mismatches.sum()} discrepancies.')
    public=json.loads((ROOT/'dashboard_example.json').read_text())
    required={'cond_hr','joint_hr','individual_hr','n','n_windows','n_eff','p25','median','p75'}
    candidates=[r for k in ('table1','table2','comovers') for r in public[k]]
    add('Dashboard JSON default contract',bool(candidates) and all(required<=set(r) for r in candidates),
        f'{len(candidates)} default conditional and co-mover records include HRs, overlap counts, effective support and signed quantiles; source-format integration covered by pytest.')
    add('Asset inventory',len(s)==109 and s.id.is_unique,f'{len(s)} distinct ledger slots; {s.id.str.startswith("UNIDENTIFIED").sum()} private identities unresolved; {s.availability.eq("available").sum()} priced.')
    x=a.loc[a.new_rank.notna()]
    add('Rank quality gates',x.matched_clock.eq(1).all() and a.duplicated(['anchor','candidate','years']).sum()==0,
        f'{len(x)} strict estimates have a matched fixing/session; mixed-clock sensitivity fields kept separately.')
    ab=pd.read_csv(ROOT/'cohort_calibration_audit.csv').merge(a,on=['anchor','candidate','years'])
    discrep=(ab.old_cond_hr-ab.old_hr).abs().max()
    add('Cohort ablation baseline identical',discrep<1e-8,f'{len(ab)} matched legacy conditional hit rates, max delta {discrep:.4g}.')
    add('Twelve scored anchors in both lookbacks',a.groupby(['anchor','years']).ngroups==24,f'{a.anchor.nunique()} anchors and {a.groupby(["anchor","years"]).ngroups} groups; supplemental CNH spot results reported separately.')
    receipt=ROOT/'offline_rebuilds.json'
    if receipt.exists():
        v=json.loads(receipt.read_text())
        same=v['matched'] and all((ROOT/name).exists() and hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected
                                  for name,expected in v['files'].items())
        detail=(f"{v['files_compared']} regenerated numerical/report files byte-identical in independent folders. Digest {v['result_set_sha256']}."
                if same else "Frozen receipt differs from this build. Regenerate with python scripts/verify_offline.py.")
        add('Two independent offline rebuilds',same,detail)
    pd.DataFrame(checks).to_csv(ROOT/'checks.csv',index=False,lineterminator='\n')
    if any(row['status']=='FAIL' for row in checks):
        raise SystemExit('QA failure; inspect checks.csv')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--online',action='store_true',help='Renew publisher inputs and source receipts; may change the vintage.')
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--zip',action='store_true',help='Build the manifest and single deterministic archive.')
    args=p.parse_args();start=time.monotonic()
    if args.online:
        (ROOT/'offline_rebuilds.json').unlink(missing_ok=True)
        for script in [('fetch_data.py','--refresh'),('fetch_basis.py',),('check_alternative_feeds.py',)]:
            run(['scripts/'+script[0],*script[1:]])
    def perform(script,*flags):
        print(script,flush=True);return run(['scripts/'+script,*flags])
    perform('run_audit.py','--workers',args.workers)
    cfg=json.loads((ROOT/'audit_config.json').read_text())
    perform('run_basis.py',*(['--refresh-boe-counts'] if args.online else []))
    if args.online:perform('check_quoted_forward.py')
    perform('cnh_supplement.py',*(['--refresh'] if args.online else []))
    perform('replica_tables.py','--jobs',args.workers)
    perform('truncation.py','--asof',cfg['asof'])
    perform('cohort_audit.py')
    perform('check_ts_parity.py')
    perform('independent_check.py')
    run(['-m','hps','--prices','data/prices.csv','--anchor','EURUSD','--direction','below','--move','2','--tenor','63','--years','5','--as-of',cfg['asof'],'--scanner','both','--json','--output','dashboard_example.json'])
    from hps.compact import compact
    from hps.dashboard import dumps
    full=json.loads((ROOT/'dashboard_example.json').read_text())
    (ROOT/'dashboard_compact.json').write_text(dumps(compact(full))+'\n')
    perform('literature_results.py')
    perform('report.py')
    make_sources()
    test_output=run(['-m','pytest','-q','-p','no:cacheprovider'])
    print(test_output.strip().splitlines()[-1],flush=True)
    audit_checks(test_output)
    if args.zip:perform('package.py')
    print(f'Completed in {time.monotonic()-start:.1f} seconds',flush=True)
if __name__=='__main__':main()
