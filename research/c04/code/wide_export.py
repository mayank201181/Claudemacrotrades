"""Export compact path dictionaries and public follow-through data by asset."""
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
import numpy as np
import pandas as pd
from atlas import table, working_tape
from paths import MAIN, HORIZONS, alias, day
from read_windows import bucket
from wide import info, tape, LOADERS, EXTRA_FEEDS, write_pq


def pack(core,wide,temp,output):
    """Publish selected episodes, with rank lookup separated from repeated moves."""
    src=info(core,wide)
    check=pd.read_csv(temp/'status.csv').fillna('')
    src=src.merge(check,on='asset',how='left',validate='1:1')
    assert src.matches.notna().all()
    plans,outs,availability,explore=[],[],[],[]
    narrow=[]
    for k,row in src.iterrows():
        a=row.asset
        here=temp/a
        if not row.matches:
            continue
        for name,value in json.loads((here/'run.json').read_text()).items():
            src.at[k,name]=value
        supp=pd.read_parquet(here/'support.parquet')
        match=pd.read_parquet(here/'matches.parquet')
        episode=pd.read_parquet(here/'episodes.parquet')
        assert len(match)==row.matches
        assert not match.duplicated(['asset','window','method','rank']).any()
        assert not episode.duplicated(['asset','leg','end']).any()
        assert set(episode.end)==set(match.end)
        public=match.copy()
        # Do not publish licensed credit price paths, levels or index statistics.
        # Preserve dates, context and independent SPX returns from that date.
        if row.restricted:
            public.distance=np.nan
            episode=independent_equity(core,episode)
        # Rankings were computed on float64. Store distances at display precision.
        public['distance']=public.distance.astype('float32')
        plans.append(public)
        availability.append(supp)
        outs.append(episode)
        w=120 if (match.window==120).any() else min(120,int(src.at[k,'max_width']))
        src.at[k,'chart_window']=w
        chosen=public[(public.window==w)&(public.method=='vol')].sort_values('rank')
        view=chosen.merge(episode,on=['asset','end']).merge(supp,on=['asset','window'])
        narrow.append(view)
        v=episode.loc[(episode.leg=='SPX') if (row.restricted or a=='BASKET')
                      else episode.leg.eq(a)].set_index('end')
        # Weekly outcomes for many windows often share an endpoint. Retain one
        # row per distinct endpoint and a compact reference per selection.
        explore.append((a,row['name'],row.asset_class,row['last'],bool(row.restricted),
                        v,match,supp))
    output.mkdir(parents=True,exist_ok=True)
    archive=output/'windows'
    archive.mkdir(exist_ok=True)
    # Partition by sorted symbol. Rows are stable across builds and are well
    # below the per-file size limit. Split again if a later universe expands.
    parts={'matches':plans,'outcomes':outs,'support':availability}
    for label,tables in parts.items():
        frame=pd.concat(tables,ignore_index=True)
        if label=='outcomes':
            for c in frame.select_dtypes('float').columns:
                frame[c]=frame[c].astype('float32')
        for key,df in frame.groupby(frame.asset.str[:1].map(bucket),sort=True):
            filename=f'{label}_{key}.parquet'
            dest=archive/filename
            write_pq(df,dest,quality=13)
            if dest.stat().st_size>=20_000_000:
                raise ValueError('Partition exceeds 20 MB. Repartition '+filename)
    cols=['asset','asset_class','name','feed','rate','source','unit','status','first','last','n',
          'expected','stale_days','current_run','gap_count','age','kind','matches','widths','full_widths',
          'shape_widths','max_width','n_distinct','evaluated','chart_window','restricted','issue','detail']
    table(src[cols],output/'coverage.csv','%.12g')
    snapshot=pd.concat(narrow,ignore_index=True)
    table(snapshot,output/'analogs_now.csv')
    receipts=[]
    for label in (*LOADERS,*EXTRA_FEEDS):
        path=(wide if label in LOADERS else wide.parent/label)/('sources_'+label+'.csv')
        if path.is_file():
            df=pd.read_csv(path,dtype=str)
            df['group']=label
            receipts.append(df)
    if receipts:
        df=pd.concat(receipts,ignore_index=True)
        keys=[z for z in ['group','asset','key','url','fetched_utc','retrieved_utc','status','sha256','body_sha256'] if z in df]
        (output/'sources.csv.gz').write_bytes(gzip.compress(df[keys].to_csv(index=False).encode(),mtime=0))
    return src,snapshot,explore



def independent_equity(core,episode):
    """A credit pattern can be compared to subsequent equity moves separately."""
    p=working_tape(core,'SPX')
    out=[]
    for r in episode.itertuples():
        i=int(p.dates.searchsorted(pd.Timestamp(r.end),side='right'))-1
        note=r.backdrop.rsplit(' | ',1)[0] if 'over 20 sessions' in r.backdrop else r.backdrop
        info=dict(asset=r.asset,leg='SPX',end=r.end,unit='%',backdrop=note,url=r.url)
        if i>=60 and i+60<=p.t and (pd.Timestamp(r.end)-p.dates[i]).days<=5:
            info.update(p.forward(i))
            info['equity_origin']=day(p.dates[i])
            info.update({f'expiry_{h}':day(p.dates[i+h]) for h in HORIZONS})
        out.append(info)
    return pd.DataFrame(out)


def card_data(core,wide,r,chosen,window):
    """Recreate any individual distance view at native daily resolution."""
    a=r['asset']
    t=tape(core,wide,r)
    w=int(window)
    unit='bp' if r['rate'] else '%'
    keep=chosen.sort_values('rank')
    end_ix=t.dates.get_indexer(pd.to_datetime(keep.end))
    assert len(end_ix) and np.min(end_ix)>=w
    return dict(asset=a,name=r['name'],group=r['asset_class'],unit=unit,w=w,
        as_of=day(t.dates[-1]),current_start=day(t.dates[t.t-w]),
        stale_days=r['stale_days'],path=t.normalized(t.t,w),
        matches=[dict(start=day(t.dates[i-w]),end=day(t.dates[i]),path=t.normalized(i,w,60),
                      moves=t.native_moves(i,60)[list(HORIZONS)]) for i in end_ix])


def make_card(task):
    import figures
    core,wide,output,r,chosen=task
    a=r['asset']
    if a in {alias(c) for c in MAIN}|{'BASKET'} or r['restricted']:
        return
    data=card_data(core,wide,r,chosen,r['chart_window'])
    figures.card(data,output/'charts'/(a+'.png'),r['first'],dpi=120)


def charts(core,wide,output,src,snapshot,jobs):
    (output/'charts').mkdir(exist_ok=True)
    args=[(core,wide,output,row,snapshot[snapshot.asset==row['asset']]) for row in
          src[src.matches>0].to_dict('records')]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(make_card,args))
