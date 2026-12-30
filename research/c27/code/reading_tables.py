"""Two compact reading views. Copy frozen results only. No new estimators."""
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def get(name,folder='tables'):
    return pd.read_csv(ROOT/folder/(name+'.csv'),dtype=str,keep_default_na=False)


def put(name,frame):
    frame.to_csv(ROOT/'tables'/(name+'.csv'),index=False,lineterminator='\n')
    print(name,len(frame),'rows')


def fx():
    x=get('fx_paths').set_index('year')
    assert x.index.tolist()==[str(y) for y in range(1985,2026)]
    seq=get('fx_turns').query("pair=='EURAUD' and sample in ['fresh','spent']").set_index('year')
    out=x[['sample','clock','entry','split','exit','sessions','ret_pct','dec_pct']].copy()
    out.insert(1,'european_leg',seq.base)
    out['jan_pct']=seq.jan_pct
    assert out.ret_pct.equals(seq.loc[out.index,'ret_pct'])
    legs=get('fx_legs').query("pair=='EURAUD'")
    for half in ['Dec','Jan']:
        z=legs[legs.half.eq(half)].set_index('year')
        out[half.lower()+'_europe_usd_log_bp']=z.base_log_bp
        out[half.lower()+'_minus_audusd_log_bp']=z.quote_log_bp
    original=get('fx_factors')
    early=get('fx_early_factors')
    out['equity_resid_log_pct']=original[original.model.eq('equity')].set_index('year').residual_log_pct
    joint=pd.concat([original.query("model=='full' and sample=='spent'"),early.query("model=='full'")])
    assert joint.year.is_unique and len(joint)==35
    out['joint_resid_log_pct']=joint.set_index('year').residual_log_pct
    out['joint_controls']=out.index.to_series().map(lambda y:'extended' if y<'2005' else 'Yahoo')
    out.loc[out.joint_resid_log_pct.isna(),'joint_controls']=''
    for key in ['close_mae_pct','close_mae_date','em_pct','close_first','range_mae_pct',
                'range_mae_date','direct_em_pct','range_first','dec_share','carry_bp','short_net_5bp']:
        out[key]=x[key]
    rank=get('state_nearest').query("design=='primary' and comparison=='pooled'").set_index('year')
    out['nearest_2026_rank']=rank['rank']
    assert out.nearest_2026_rank.notna().sum()==35
    put('euraud_years',out.reset_index())


def japan():
    notices=get('jp_events','inputs').set_index('event_id')
    coverage=get('jp_coverage','inputs').set_index('period')
    clocks=get('jp_clocks','inputs').set_index('event_id')
    events=get('jgb_windows')
    sgx=get('jgb_sgx').query("sample=='windows'").set_index('event_id')
    bucket=get('jp_maturities','inputs').set_index('date')
    stats=get('jgb_stats')
    assert len(notices)==103 and len(coverage)==85
    cols=['period','date','kind','change','delta_tn','maturity','expected','guidance','mpm','timing']
    out=notices[cols].copy()
    out.insert(0,'row_type','observation')
    out.insert(6,'nominal_change_bn',out.date.map(bucket.change_nominal_total_bn))
    out['reported_clock_jst']=clocks.clock_jst
    out['clock_type']=clocks.clock_type
    out['cash_coverage']='observed'
    cols=['5y_bp','10y_bp','20y_bp','30y_bp','10s30s_bp','usdjpy_pct','h10_pct','future_points']
    for window in ['D0','D1']:
        day=events[events.window.eq(window)].set_index('event_id').loc[out.index]
        assert day.index.is_unique and (day.date==out.date).all()
        if window=='D1':
            out.loc[day.cash_end.eq(''),'cash_coverage']='right censored'
        for k in ['cash_end','cash_clock']+cols+['future_contract','usdjpy_end','h10_end']:
            out[window+'_'+k]=day[k]
        out[window+'_sgx_points']=sgx[window+'_points']
    out['sgx_contract']=sgx.contract.where(sgx.status.eq('same_expiry_active'),'')
    out['source_id']=notices.source_id
    out['prior_id']=notices.prior_id
    out['notes']=notices.notes
    gaps=coverage[coverage.status.ne('dated schedule')].reset_index()[['period','status']]
    gaps=gaps.rename(columns={'status':'notes'}).assign(kind='schedule',row_type='missing notice')
    detail=pd.concat([out.reset_index(),gaps],ignore_index=True).fillna('')
    detail=detail.sort_values(['period','date'],kind='stable')
    detail.insert(0,'row_type',detail.pop('row_type'))
    assert len(gaps)==32 and detail.period.nunique()==85 and detail.cash_coverage.eq('right censored').sum()==1
    assert detail[detail.row_type.eq('missing notice')].D1_10y_bp.eq('').all()
    # Keep aggregates conspicuously separate from dated observations.
    summary=[]
    for group,label in [('qe_no_cut','Ordinary quarter ends'),('cut_schedule','Completed schedule cuts'),
                        ('exact_400bn','Rounded ¥400bn steps'),('near_200bn','Rounded ¥200bn steps')]:
        r=dict(row_type='median',kind=group,notes=label+'. Asset counts and dates in jgb_stats.csv.')
        for w in ['D0','D1']:
            g=stats[stats.group.eq(group)&stats.window.eq(w)].set_index('asset')
            r.update({w+'_'+k:g.at[k,'median'] for k in cols})
            r['cash_coverage']='n='+g.at['10y_bp','n']
        summary.append(r)
    put('jgb_notices',pd.concat([pd.DataFrame(summary).reindex(columns=detail.columns),detail],ignore_index=True))


if __name__=='__main__':
    fx()
    japan()
