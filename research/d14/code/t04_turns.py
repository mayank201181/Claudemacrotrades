"""Extract all US and local year-crossing windows from the event paths for review."""
import pandas as pd
from t04_verify import T,save
def run():
    a=pd.read_csv(T/'04_paths.csv')
    b=pd.read_csv(T/'04_linked_paths.csv')
    rows=[]
    for d in a.to_dict('records'):
        for k in ['week','hit','fwd']:
            if k=='week' and d['h']==20:continue
            if pd.isna(d[k+'_turn']):continue
            for asset,col in [(d['chip'],'chip'),('^GSPC','spx'),(d['chip']+'/SPX','rel')]:
                rows.append(dict(signal=d['date'],group=d['group'],asset=asset,
                         start=d['start'] if k=='week' else d['date'],turn=d[k+'_turn'],end=d[k+'_end'],
                         window='formation' if k=='week' else k+' by +'+str(d['h']),
                         to_dec_pct=d[k+'_'+col+'_dec'],from_dec_pct=d[k+'_'+col+'_jan']))
    for d in b.to_dict('records'):
        for k in ['formation','h1','h2','h3','h5','h10','h20']:
            if pd.isna(d[k+'_turn']):continue
            rows.append(dict(signal=d['date'],group=d['groups'],asset=d['asset'],
                      start=d['start'] if k=='formation' else d['anchor'],turn=d[k+'_turn'],end=d[k+'_end'],
                      window=k,to_dec_pct=d[k+'_dec'],from_dec_pct=d[k+'_jan']))
    save(pd.DataFrame(rows).sort_values(['signal','asset','group','window']),'turns')
if __name__=='__main__':run()
