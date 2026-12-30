"""Update the December/January packet. No refitting, price history change or look-ahead."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from acquire import repos, ready
from study import *
from template import C45, MAP, LEGS, zulu, template
from reference import REFS, LABEL, STATES
from jobs import rates

PRIMARY=['M','S','Chicago','ADP','JOLTS','NFP','U3','AHE','es','fr','de','ea','ec']
SIGNS={-1:'below',0:'none',1:'above'}
LOCK={'Dallas','M_DAL','M','S','S_DAL_revenue','S_DAL','Chicago',*LEGS}
POLL={'calendar','survey','absent'}


def ensure():
    if not ready():
        repos()


def clean(v):
    if isinstance(v,dict):
        return {str(k):clean(w) for k,w in v.items()}
    if isinstance(v,(tuple,list)):
        return [clean(w) for w in v]
    if pd.isna(v):
        return None
    if isinstance(v,pd.Timestamp):
        return v.isoformat()
    if isinstance(v,np.generic):
        return v.item()
    return v


def output(path,rows):
    path.write_text(json.dumps(clean(rows),allow_nan=False,indent=2,ensure_ascii=False)+'\n')


def timestamp(v):
    t=pd.Timestamp(v)
    if pd.isna(t) or t.tzinfo is None:
        raise ValueError(f'Time zone required for {v}')
    return t.tz_convert('UTC')


def checked(file,cut):
    ref=template().set_index('id',verify_integrity=True)
    x=pd.read_csv(file).set_index('id',verify_integrity=True)
    if set(x.columns)!=set(ref.columns) or set(x.index)!=set(ref.index):
        raise ValueError('Use the supplied inputs.csv rows and columns once each')
    for name in ('consensus','actual'):
        x[name]=pd.to_numeric(x[name],errors='raise')
        if not np.isfinite(x[name].dropna()).all():
            raise ValueError('Numbers must be finite')
    for k,r in x.iterrows():
        old=ref.loc[k]
        t=timestamp(r.time_utc)
        if r.unit!=old.unit or t.month not in (1,12) or t<timestamp(ref.at['Dallas','time_utc']) or t>pd.Timestamp('2027-01-15T23:59Z'):
            raise ValueError(f'Check {k} clock and unit')
        if k in LOCK and t!=timestamp(old.time_utc):
            raise ValueError(f'The C19 and commodity clocks are pinned for {k}')
        if pd.notna(old.actual) and r.actual!=old.actual:
            raise ValueError('The dated Dallas inputs are immutable')
        if pd.notna(r.actual) and (t>cut or pd.isna(r.print_source) or not r.print_source.strip()):
            raise ValueError(f'{k} needs a first print and source visible by cutoff')
        if r.kind not in POLL:
            raise ValueError(f'{k} kind must be absent, calendar or survey')
        if r.kind=='absent':
            if any(pd.notna(v) for v in [r.consensus,r.poll_utc,r.poll_source]) or k in PRIMARY:
                raise ValueError(f'{k} needs a labelled calendar scenario or a dated survey')
        else:
            if pd.isna(r.consensus) or pd.isna(r.poll_source) or not r.poll_source.strip():
                raise ValueError(f'{k} needs a value and named poll source')
            stamp=timestamp(r.poll_utc)
            if stamp>=t or stamp>cut:
                raise ValueError(f'{k} poll must be known by cutoff and strictly before release')
            changed=r.consensus!=old.consensus or r.kind!=old.kind or r.poll_source!=old.poll_source
            if changed and stamp<=CUT:
                raise ValueError(f'{k} needs a fresh observation after the baseline cutoff')
            if r.kind=='survey' and (r.poll_source==old.poll_source or r.poll_source.lower() in ('mfb','model','placeholder','tv26','ff28')):
                raise ValueError(f'{k} requires evidence of an independent survey')
        if k.startswith('NFP_peer') and (pd.notna(r.actual) or r.kind=='calendar'):
            raise ValueError('Payroll peers are independent median survey fields only')
        if k in COMP+['M','S','Chicago']:
            if any(not 0<=v<=100 for v in [r.actual,r.consensus] if pd.notna(v)):
                raise ValueError('Use diffusion index points')
        x.at[k,'time_utc']=zulu(t)
    for packet in [['M',*COMP[:3]],['S',*COMP[3:]],['AHE','U3','NFP'],['ea','ec','e_services']]:
        if x.loc[packet].time_utc.nunique()!=1:
            raise ValueError(f'One clock per packet required for {packet}')
    peers=x.loc[['NFP_peer1','NFP_peer2']]
    if not peers.time_utc.eq(x.at['NFP','time_utc']).all():
        raise ValueError('Payroll peers must refer to the same release')
    named=x.loc[['NFP','NFP_peer1','NFP_peer2']]
    if named[named.kind.eq('survey')].poll_source.str.strip().str.casefold().duplicated().any():
        raise ValueError('A duplicated source cannot measure dispersion')
    return x.sort_values('time_utc')


def job_run(x,cut,folder):
    form=read('c21/inputs',True)
    for i,k in form.id.items():
        r=x.loc[MAP.get(k,k)]
        form.loc[i,['time_utc','actual','consensus','poll_utc']]=[r.time_utc,r.actual,r.consensus,r.poll_utc]
        form.at[i,'source']=str(r.print_source)+' / '+str(r.poll_source)
    path=folder/'inputs21.csv'
    form.to_csv(path,index=False)
    res=subprocess.check_output([sys.executable,'-B',str(BASE/'c21/code/run_lean.py'),str(path),'--as-of',zulu(cut)])
    return json.loads(res)


def eu_run(x,cut,folder,scenario):
    form=read('c45/inputs/update',True).query("series in @C45").copy()
    for i,k in form.series.items():
        r=x.loc[k]
        form.loc[i,['time_utc','actual','consensus','poll_utc']]=[r.time_utc,r.actual,r.consensus,r.poll_utc]
        form.at[i,'source']=str(r.print_source)+' / '+str(r.poll_source)
        if k in STATES:
            form.loc[i,['consensus','poll_utc']]=np.nan
    path=folder/'inputs45.csv'
    form.to_csv(path,index=False)
    args=[sys.executable,'-B',str(BASE/'c45/code/run_lean.py'),str(path),'--release',*C45[:5],
          '--as-of',zulu(cut),'--json']
    return json.loads(subprocess.check_output(args+(['--scenario'] if scenario else [])))


def factories(x,cut):
    from dallas import DAL, input19, result, boundaries, load_state, update
    table=input19(DAL,ism=x.at['M','consensus'])
    for k,t,j in [('S','S','ISM'),('M','M','ISM'),('Chicago','both','chicago'),
                  ('S_DAL_revenue','S','DAL'),('S_DAL','S','DAL.employment')]:
        r=x.loc[k]
        match=table.target.eq(t)&table.key.eq(j)
        assert match.sum()==1
        table.loc[match,'actual']=r.actual
        table.loc[match,'consensus']=r.consensus
    state=load_state()
    main=result(table,state,cutoff=cut).to_dict('index')
    chi=update('us_chicago',survey=x.at['Chicago','consensus'],dallas=DAL['DAL'])
    # Conditional on an as-yet unknown Chicago print, with all other inputs fixed.
    flips=boundaries(table,state) if cut<timestamp(x.at['Chicago','time_utc']) else None
    return dict(ISM=main,Chicago=chi,Chicago_trigger=flips)


def component_run(x,cut):
    initial=read('C_live')
    previous=read('district_inputs').query("target=='S' and period=='2026-11'").set_index('key').actual
    output=[]
    for r in initial.itertuples():
        cutoff=timestamp(x.at[r.release,'time_utc'])
        legs=dict(zip(r.legs.split('|'),map(float,r.changes.split('|'))))
        final=True
        if r.rule=='commodities':
            final=cut>=timestamp(x.at['oil','time_utc'])
            if final:
                legs={k:x.at[k,'actual'] for k in LEGS if pd.notna(x.at[k,'actual'])}
            minimum=3
        else:
            minimum=2
            if r.release in ('S_employment','S_prices'):
                k='S_DAL' if r.release=='S_employment' else 'S_DAL_prices'
                if timestamp(x.at[k,'time_utc'])<cutoff and pd.notna(x.at[k,'actual']):
                    legs['DAL']=round(x.at[k,'actual']-previous.at['DAL.'+r.release[2:]],6)
        score=int(sum(np.sign(v) for v in legs.values()))
        vote=int(np.sign(score)) if len(legs)>=minimum else None
        adjustment=.25*r.sd*vote if vote is not None else None
        poll=x.at[r.release,'consensus']
        output.append(dict(release=r.release,rule=r.rule,n=len(legs),score=score,
                     vote=vote,mechanical=SIGNS.get(vote,'none'),effect=adjustment,sd=r.sd,
                     estimate=poll+adjustment if adjustment is not None and pd.notna(poll) else None,
                     legs=legs,final=final))
    return output


def macro_run(x,cut):
    wages=read('D1_calendar')
    poll=x.at['AHE','consensus']
    w=wages[(wages['sample']=='all')&(wages.poll.eq(str(poll)))&wages.basis.eq('published')]
    sim=rates(read('D2_changes'),poll=x.at['U3','consensus'])
    tails=read('D3_tails')
    t=tails[(tails.span=='all')&tails.bucket.str.startswith('0_100')]
    quotes=x.loc[['NFP','NFP_peer1','NFP_peer2']]
    peers=quotes[quotes.kind.eq('survey')].consensus
    spread=peers.max()-peers.min() if len(peers)>1 and 'NFP' in peers.index else None
    threshold=read('D3_dates').iloc[-1].median_before
    bucket='0_100' if spread is None else ('0_100_wide' if spread>threshold else '0_100_narrow')
    context=dict(proxy_range=spread,prior_median=threshold,selected=t[t.bucket.eq(bucket)].iloc[0].to_dict())
    national=read('E1_sources').query("first_capture and not conflict and period=='2026-11'")
    votes={}
    for r in national.itertuples():
        if r.release in x.index and r.release!='e_services':
            row=x.loc[r.release]
            if pd.notna(row.actual) and timestamp(row.time_utc)<timestamp(x.at['ec','time_utc']):
                votes[r.release]=round(row.actual-r.actual,6)
    leaders=x.loc[['es','fr','de']]
    all_in=leaders.actual.notna().all() and (utc(leaders.time_utc)<timestamp(x.at['ea','time_utc'])).all()
    flag=bool((leaders.actual>leaders.consensus).all()) if all_in else None
    return dict(wages=w.to_dict('records'),unemployment=sim.to_dict('records'),payroll=t.to_dict('records'),
                components=component_run(x,cut),national_changes=votes,three_beats=flag,spread=context,
                three_valid=bool(all_in and leaders.kind.eq('survey').all()))


def calculate(x,cut,scenario=False):
    ensure()
    with TemporaryDirectory(dir=BASE) as wd, ThreadPoolExecutor(2) as pool:
        a=pool.submit(job_run,x,cut,Path(wd))
        b=pool.submit(eu_run,x,cut,Path(wd),scenario)
        factory=factories(x,cut)
        macro=macro_run(x,cut)
        return clean(dict(as_of=zulu(cut),scenario=scenario,factory=factory,macro=macro,
                    us=a.result(),europe=b.result(),inputs=x.reset_index().to_dict('records')))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path,nargs='?',default=ROOT/'inputs.csv')
    parser.add_argument('--as-of',default=zulu(CUT))
    parser.add_argument('--scenario',action='store_true')
    parser.add_argument('--baseline',action='store_true',help='Regenerate the pinned as-of report only')
    args=parser.parse_args()
    cut=timestamp(args.as_of)
    if cut<CUT or (not args.scenario and cut>pd.Timestamp.now(tz='UTC')+pd.Timedelta('1min')):
        parser.error('Use an as-of from the packet cutoff through now, or --scenario for a future date')
    if args.baseline and (args.csv.resolve()!=ROOT/'inputs.csv' or cut!=CUT or args.scenario):
        parser.error('Baseline is reserved for the pinned file and cutoff')
    ensure()
    x=checked(args.csv,cut)
    if args.baseline:
        if args.csv.read_text()!=template().to_csv(index=False,float_format='%.9g'):
            parser.error('Use a separate CSV for updated values')
    results=calculate(x,cut,args.scenario)
    dest=ROOT if args.baseline else ROOT/('scenario' if args.scenario else 'latest')
    dest.mkdir(exist_ok=True)
    from brief import render
    records,findings,text=render(results,args.baseline)
    output(dest/'leans.json',records)
    output(dest/'codex_research.json',findings)
    output((T if args.baseline else dest)/'update_detail.json',results)
    (dest/'brief.md').write_text(text)
    for part in ['components','unemployment','wages','payroll']:
        pd.DataFrame(results['macro'][part]).to_csv((T if args.baseline else dest)/('update_'+part+'.csv'),
                                                    index=False,float_format='%.11g')
    print(dest/'brief.md')
    print(' '.join(r['release']+'='+r['lean'] for r in records if r['lean']!='none') or 'No active lean')


if __name__=='__main__':
    main()
