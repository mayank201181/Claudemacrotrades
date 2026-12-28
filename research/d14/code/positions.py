"""Summarise the latest public futures-only TFF observation for contracts already used."""
import pandas as pd
import numpy as np
from common import ROOT,tff_panel,tff
from condition import TFF

D=ROOT/'tables'
POSITION=pd.Timestamp('2026-12-21')
RELEASE=pd.Timestamp('2026-12-23')


def run():
    reports=tff_panel()
    reports=reports.loc[reports.release<=RELEASE]
    rows=[]
    for code in sorted(set(TFF.values())):
        available=reports.loc[reports.code==code].sort_values('position')
        if available.empty:
            continue
        s=available.iloc[-1]
        recent=available.loc[available.position>POSITION-pd.DateOffset(years=3)]
        current=s.position==POSITION and s.release==RELEASE
        if current:
            z=tff(code).loc[RELEASE]
            assert z.net==s.net
            mid=100*((recent.net<z.net).sum()+.5*(recent.net==z.net).sum())/len(recent)
            assert len(recent)>=52 and np.isclose(mid,z.pctile)
        rows.append(dict(cftc_code=code,contract=s.Market_and_Exchange_Names.strip(),
            last_position=s.position,published=s.release,current=current,
            longs=s.Lev_Money_Positions_Long_All if current else '',
            shorts=s.Lev_Money_Positions_Short_All if current else '',
            net=int(s.net) if current else '',week_change=int(z.change) if current and pd.notna(z.change) else '',
            first_recent=recent.position.min(),n_3y=len(recent),median_net=recent.net.median(),
            rank_3y=mid if current else '',last_observed_position_window='(2023-12-21, 2026-12-21]',
            source='https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip' if current else ''))
    df=pd.DataFrame(rows)
    assert len(df)==23 and df.current.sum()==22
    df.to_csv(D/'tff_snapshot.csv',index=False,date_format='%Y-%m-%d',float_format='%.9g')
    print(df[['cftc_code','contract','net','week_change','n_3y','median_net','rank_3y']].to_string(index=False))


if __name__=='__main__':
    run()
