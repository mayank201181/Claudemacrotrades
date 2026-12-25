"""Look up any published C04 daily width with no web calls or recomputation."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT=Path(__file__).resolve().parents[1]/'phase1'/'wide'


def bucket(s):
    return 'A_F' if s<='F' else 'G_N' if s<='N' else 'O_T' if s<='T' else 'U_Z'


def read(asset,window,method='vol',directory=DEFAULT):
    asset=asset.upper()
    directory=Path(directory)
    if method not in ['vol','shape','dtw','corr','euclidean']:
        raise ValueError('Use vol, shape, corr, euclidean or dtw')
    if not 5<=int(window)<=(1096 if asset=='BTCUSD' else 756):
        raise ValueError('Use an observed window from 5 through 756 (up to 3 calendar years for BTCUSD)')
    def load(name,filters):
        path=directory/'windows'/f'{name}_{bucket(asset[0])}.parquet'
        return pd.read_parquet(path,filters=[('asset','=',asset)]+filters)
    coverage=pd.read_csv(directory/'coverage.csv').set_index('asset')
    if asset not in coverage.index:
        raise KeyError(f'Unknown instrument {asset}. See coverage.csv.')
    row=coverage.loc[asset]
    if not row.matches:
        raise ValueError(f'{asset}: {row.issue}. {row.detail}')
    base='shape' if method in ('corr','euclidean') else method
    sel=[('window','=',int(window))]
    match=load('matches',sel+[('method','=',base)])
    if match.empty:
        raise ValueError(f'No clean {window}-observation match for {asset} on {row["last"]}')
    info=load('support',sel)
    hist=load('outcomes',[('end','in',match.end.unique().tolist())])
    frame=match.merge(info[['asset','window','as_of','current_start','eligible_'+base]],
        on=['asset','window'],validate='m:1').merge(hist,on=['asset','end'],validate='1:m')
    if base=='shape':
        frame['correlation']=1-frame.distance.astype(float)
        frame['z_euclidean']=np.sqrt(2*(int(window)+1)*frame.distance.astype(float))
        if method=='euclidean':
            frame['distance']=frame.z_euclidean
            frame['method']='euclidean'
    return frame.sort_values(['rank','leg']).reset_index(drop=True)


def summary(data):
    rows=[]
    for leg,z in data.groupby('leg'):
        for h in [5,10,20,60]:
            x=z[f'next_{h}'].dropna()
            u=z[f'next_{h}_vol'].dropna()
            rows.append(dict(leg=leg,horizon=h,unit=z.unit.iloc[0],n=len(x),up=int((x>0).sum()),
                         flat=int((x==0).sum()),down=int((x<0).sum()),minimum=x.min(),median=x.median(),
                         maximum=x.max(),median_vol=u.median(),min_vol=u.min(),max_vol=u.max(),
                         worst_drawdown=z[f'drawdown_{h}'].min(),largest_runup=z[f'runup_{h}'].max()))
    return pd.DataFrame(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asset')
    p.add_argument('window',type=int)
    p.add_argument('--method',default='vol')
    p.add_argument('--directory',type=Path,default=DEFAULT)
    p.add_argument('--csv',type=Path)
    opts=p.parse_args()
    data=read(opts.asset,opts.window,opts.method,opts.directory)
    if opts.csv:
        data.to_csv(opts.csv,index=False,float_format='%.8g')
    cols=['asset','leg','current_start','as_of','method','rank','start','end','distance',
          'next_5','next_10','next_20','next_60','unit','backdrop']
    print(data[cols].round(4).to_string(index=False))
    print(summary(data).round(4).to_string(index=False))


if __name__=='__main__':
    main()
