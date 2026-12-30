"""Run the pinned C19 and C20 updaters verbatim. Only scenario input files change."""
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

from acquire import BASE, T

sys.path.insert(0, str(BASE/'c19/code'))
sys.path.insert(1, str(BASE/'c20/code'))
from live import calculate, load_state
from update_week import update

CUT = pd.Timestamp('2026-12-28T15:40Z')
DAL = {'DAL':-1.9, 'DAL.production':20.2, 'DAL.orders':5.1, 'DAL.employment':8.0,
       'DAL.deliveries':8.7, 'DAL.inventories':4.9}


def input19(values, poll=None, ism=55.):
    x = pd.read_csv(BASE/'c19/inputs.csv')
    for k, v in values.items():
        mask=(x.target=='M') & (x.key==k)
        assert mask.sum()==1
        x.loc[mask,'actual']=v
        x.loc[mask,'source']='TMOS 28 Dec, C58 packet'
    x.loc[(x.target=='M')&(x.key=='DAL'),'consensus']=poll if poll is not None else np.nan
    x.loc[(x.target=='M')&(x.key=='ISM'),'consensus']=ism
    return x


def result(x, saved, chi=None, cutoff=CUT):
    z=x.copy()
    if chi is not None:
        z.loc[z.key=='chicago','actual']=chi
    out=calculate(z,saved,cutoff,scenario=(chi is not None))
    return out.query('vintage=="first" and model=="ridge"').set_index('target')


def boundaries(x, saved):
    result1=result(x,saved,55.9).loc['M']
    slope=result(x,saved,56.9).loc['M','forecast']-result1.forecast
    assert slope>0
    limits=55.9+(np.array([-1,1])*result1.threshold-result1.forecast)/slope
    low=(np.ceil(10*limits[0])-1)/10
    high=(np.floor(10*limits[1])+1)/10
    for value,side in [(low,-1),(low+.1,0),(high-.1,0),(high,1)]:
        assert result(x,saved,value).loc['M','side']==side
    return dict(chi_slope=slope,lower=limits[0],upper=limits[1],last_below=low,first_above=high)


def run():
    saved=load_state()
    rows=[]
    for case,values,poll,ism in [('before',{},None,55.),('after',DAL,None,55.),
                                  ('6.5 as poll stress',DAL,6.5,55.),
                                  ('55.5 as poll stress',DAL,None,55.5)]:
        x=input19(values,poll,ism)
        if case in ('before','after'):
            path=BASE/(case+'.csv')
            x.to_csv(path,index=False)
            subprocess.run([sys.executable,'-B',str(BASE/'c19/code/run_lean.py'),str(path),'--as-of',CUT.isoformat()],check=True)
            cmd=[sys.executable,'-B',str(BASE/'c20/code/update_week.py'),'us_chicago']
            subprocess.run(cmd+(['--dallas','-1.9'] if values else []),check=True)
        data=result(x,saved).loc['M']
        chicago=update('us_chicago',dallas=values.get('DAL'))
        rule=next(i for i in chicago['rules'] if i['model']=='late')
        rows.append(dict(case=case,dallas=values.get('DAL'),dallas_poll=poll,**data.to_dict(),
                         **boundaries(x,saved),chicago_poll=chicago['survey'],
                         **{'chicago_'+k:v for k,v in rule.items()}))
    # Calendar alternatives change both the Chicago update and its ISM
    # innovation. Keep them separate from the pinned before/after.
    for chi in (56.1,56.6):
        for label,values in [('before',{}),('after',DAL)]:
            x=input19(values)
            x.loc[x.key=='chicago','consensus']=chi
            data=result(x,saved).loc['M']
            chicago=update('us_chicago',survey=chi,dallas=values.get('DAL'))
            rule=next(i for i in chicago['rules'] if i['model']=='late')
            rows.append(dict(case=f'{label} Chicago {chi}',dallas=values.get('DAL'),dallas_poll=None,
                         **data.to_dict(),**boundaries(x,saved),chicago_poll=chi,
                         **{'chicago_'+k:v for k,v in rule.items()}))
    pd.DataFrame(rows).to_csv(T/'dallas_replay.csv',index=False,float_format='%.10g')


if __name__=='__main__':
    run()
