"""Check endpoint accuracy against other instruments or providers. No second selection run."""
from study import *
from windows import TS, change
import prices as px

CHECKS={'EURGBP':('EURGBP',.45,1.5),'EURCHF':('EURCHF',.50,2.2),'EURJPY':('EURJPY',50,260),
        'USB02YUSD':('TU',60,160),'USB10YUSD':('TY',60,200),'SPX500USD':('SPCFD',400,15000)}


def audit():
    windows=read('windows')
    windows.time_utc=utc(windows.time_utc)
    intended=read('clocks')
    stamps=utc(intended.time_utc)
    checks=[]
    panels=[]
    coverage=[]
    tapes=CHECKS.copy()
    if len(list((M/'charts').glob('USDJPY*')))>100:
        tapes.update({'USDJPY_Duka':('USDJPY',50,250),'DXproxy_Duka':('DollarCFD',60,170)})
    for tape,(asset,lo,hi) in tapes.items():
        if tape.endswith('_Duka'):
            px.us.CACHE=M/'charts'
            data=px.us.duka(tape.split('_')[0],lo,hi)
            bad=dups=0
        else:
            px.eu.LIMITS[tape]=(lo,hi)
            data,bad,dups=px.eu.parquet_spot(tape)
        clock='15:00' if asset in ['TU','TY'] else '16:00' if asset=='SPCFD' else '17:00'
        b=px.save(asset,tape+'_check',data,5,clock)
        coverage.append(dict(**b,bad=bad,dups=dups))
        p=windows[windows.asset.eq(asset)&windows.time_utc.isin(stamps)]
        # Do not validate an OANDA gap-fill against itself.
        if asset=='SPCFD':
            p=p[p.m60_src.eq('Duka')].copy()
        times=pd.DatetimeIndex(p.time_utc)
        q=change(asset,pd.DataFrame([b]),times)
        w=p.merge(q,on=['time_utc','asset'],suffixes=('','_other'))
        w=w[['time_utc','asset',*[k+s for k in ['pre',*HORIZONS,'after_close','after_next'] for s in ('','_other')]]]
        w['check']=tape
        for suffix in ('','_other'):
            for h in ['close','next']:
                w['follow_'+h+suffix]=np.sign(w['m15'+suffix])*w['after_'+h+suffix]-UNITS[asset][2]
        panels.append(w)
        eu_days=set(utc(intended.loc[intended.packet.str.contains('ea'),'time_utc']))
        for k in ['pre',*HORIZONS,'follow_close','follow_next']:
            for sample,g in [('all',w),('euro_late',w[w.time_utc.isin(eu_days)&(w.time_utc.dt.year>=2019)])]:
                g=g.dropna(subset=[k,k+'_other'])
                if not len(g):
                    continue
                left=g[k].round(7)
                right=g[k+'_other'].round(7)
                checks.append(dict(asset=asset,check=tape,horizon=k,sample=sample,n=len(g),
                      correlation=left.corr(right) if len(g)>2 else None,median_abs_difference=(left-right).abs().median(),
                      identical_sign=(np.sign(left)==np.sign(right)).sum(),
                      primary_pos=(left>0).sum(),alternative_pos=(right>0).sum(),mean=left.mean(),other_mean=right.mean()))
    save('cross_checks',checks)
    save('cross_dates',pd.concat(panels),True)
    save('cross_coverage',coverage)


if __name__=='__main__':
    audit()
