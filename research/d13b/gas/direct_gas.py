"""Pre-specified supplementary vendor check, independent of the grade.

Use the first published trading-date row on/after each frozen event for the
venue-specific outcome. Preserve individual chains and quote clocks. Never
combine the two TTF instruments into a longer series. Append the same NBP
instrument only past the original file end. The UKG=F vote remains fixed.
"""
from io import BytesIO
import hashlib
import json
import numpy as np
import pandas as pd
from inputs import BASE, common
from cases import move, years, reference, save, excursions

EARLY = 'https://raw.githubusercontent.com/moja7/Dissertation/5011c3358ad0ba62a6f4b6efc96074043c5bc9f0/'
RECENT = ('https://raw.githubusercontent.com/poctave/gas-bund-curve/'
          '51f2fe11001e19edb531f1ccfdde3f0b813bc9d6/data/raw/')
FILES = {
    'NBP1':(EARLY,'NBP-c1-GBp:Thrm-1997.xlsx','NGLNMc1',
            'a072fbd51b9c06b850030c469572fdea095be9c5c127232d89410bfffdc5c4d0'),
    'NBP2':(EARLY,'NBP-c2-GBp:Thrm-1997.xlsx','NGLNMc2',
            'ca1c53a57a3791d432f9f5c5c3a5655d9e75628fa14b3ee27a558af5f461bc2e'),
    'NBPlate':(RECENT,'lseg_nbp_NGLNMc1.xlsx','NGLNMc1',
               '6a9c74481fbf4708981319b21b63cefca89b7f0a243d6fb86e2939e7cce7f6b4'),
    'TTF1':(EARLY,'TTF-c1-mwh-euro-2005.xlsx','TRNLTTFMc1',
            '2292af78519de81a899fdd41a327c902795f5044cb3f71ad85cb8aaf5a03271d'),
    'TTF2':(EARLY,'TTF-c2-mwh-euro-2005.xlsx','TRNLTTFMc2',
            '3c6b3da0c5ce40ee36de9a6ac390248192ee81329accaec6d1e6aaac75fc2259'),
    'TFM':(RECENT,'lseg_ttf_TFMBMc1.xlsx','TFMBMc1',
           'a8c67fa14bdfb685448b29f3d4c850f9c87bb6b23934fe8e00bd33d32c4fce85'),
    'HH1':(EARLY,'HH-c1-btu-dollar-1990.xlsx','NGc1',
           '0debec2c31bd556a31d223831a10036aca77f8b26b8fa56ef5414298f7884996'),
    'HH2':(EARLY,'HH-c2-btu-dollar-1990.xlsx','NGc2',
           'c1affca10fef40a1e238f288a1c4aeee874b1b86000ac38b1a3e6cbc3df4eefc'),
    'Brent':(EARLY,'Brent-c1-bbl-dollar-1990.xlsx','LCOc1',
             'dfbc3d883ea95c43798982c388184a69f3d06d6e07747f0162c844fb326d52f1')
}


def load():
    tapes, receipts = {}, []
    for label,(root,name,ric,sha) in FILES.items():
        data=common.get(root+name,name)
        assert hashlib.sha256(data).hexdigest()==sha
        source=pd.read_excel(BytesIO(data),header=None)
        assert source.iat[3,0]==ric
        offset=source.index[source[0]=='Exchange Date'].item()
        q=source.iloc[offset+1:].copy()
        q.columns=source.iloc[offset]
        q.index=pd.to_datetime(q['Exchange Date'])
        q=q[['Close','High','Low']].astype(float).sort_index()
        q.columns=['close','high','low']
        assert q.index.is_unique
        meta=json.loads((common.CACHE/(name+'.json')).read_text())
        receipts.append(dict(label=label,ric=ric,first=q.index[0],last=q.index[-1],
                             n=len(q),closes=q.close.count(),positive_ranges=int((q.high>q.low).sum()),**meta))
        tapes[label]=q
    a,b=tapes['NBP1'],tapes['NBPlate']
    differences=(a.close-b.close).dropna().abs()
    receipts[2].update(overlap=len(differences),differing=int((differences>1e-6).sum()),
                       max_abs=differences.max())
    tapes['NBP1']=pd.concat([a,b.loc[b.index>a.index[-1]]],verify_integrity=True)
    save(receipts,'direct_sources')
    return tapes


def main():
    tapes=load()
    data=pd.read_csv(BASE/'ledger.csv',parse_dates=['effective'])
    book=[]
    paths=[]
    totals=[]
    for label,second,ref,unit in [('NBP1','NBP2','UKG=F','p/therm'),('TTF1','TTF2','TTF','EUR/MWh'),
                                 ('TFM',None,'TTF','EUR/MWh'),('HH1','HH2','NG=F','USD/MMBtu'),
                                 ('Brent',None,'Brent','USD/bbl')]:
        x=tapes[label]
        d=x.index
        c=x.close
        comparator=reference(c).dropna()
        sample=data[data.asset.eq(ref)].copy()
        original=data[(data.asset=='TTF') & data.counted].effective
        for row in sample.itertuples():
            t=d.searchsorted(row.effective)
            ident=dict(ric=FILES[label][2],unit=unit,event=row.event,group=row.group,
                       effective=row.effective,grouped=bool(row.effective in set(original) and row.group=='advance'))
            if t<21 or t+1>=len(d):
                book.append(dict(**ident,status='outside history'))
                continue
            for h in range(3):
                if t+h>=len(d):
                    continue
                start=t-1
                end=t+h
                for i,j,leg in years(d,start,end):
                    change,pct=move(c,i,j)
                    first=c.iat[i]
                    next_start=tapes[second].close.get(d[i],np.nan) if second else np.nan
                    # No contract identifiers in a continuous series. Report
                    # the bridge conditional on exactly one roll, separately.
                    if i==j or pd.isna(change):
                        next_start=np.nan
                    bridge=next_start-first
                    book.append(dict(**ident,d0=d[t],start=d[i],end=d[j],endpoint=h,leg=leg,
                                     change=change,pct=pct,roll_if_switched=bridge,
                                     fixed_if_switched=change-bridge,
                                     status='missing price' if pd.isna(change) else 'observed',
                                     **excursions(x,i,j)))
            if t+10<len(d):
                for off in range(-10,11):
                    i,j,leg=years(d,t-10,t+off)[-1]
                    change,pct=move(c,i,j)
                    paths.append(dict(**ident,offset=off,day=d[j],start=d[i],leg=leg,change=change,pct=pct,
                                      scope='reaction' if 0<=off<=2 else 'background'))
        frame=pd.DataFrame(book)
        one=frame[(frame.ric==FILES[label][2])&(frame.endpoint==1)&(frame.start!=frame.end)].dropna(subset=['change'])
        assert not one.duplicated(['effective','event']).any()
        for g,group in [('all advance', one[one.group=='advance']),
                        ('grouped advance', one[one.grouped]),
                        ('grouped since 2017',one[one.grouped & (one.effective.dt.year>=2017)]),
                        ('grouped before 2017',one[one.grouped & (one.effective.dt.year<2017)]),
                        *[(k,one[one.group==k]) for k in ('NO planned','NO unplanned','policy','outage','planned')]]:
            if group.empty:
                continue
            totals.append(dict(ric=FILES[label][2],sample=g,n=len(group),hits=int((group.change<0).sum()),
                        median_pct=group.pct.median(),range_n=group.range20.count() if 'range20' in group else 0,
                        base_n=len(comparator),base_lower=int((comparator<0).sum())))
    save(book,'direct_windows')
    save(paths,'direct_paths')
    save(totals,'direct_results')
    print(pd.DataFrame(totals).to_string(index=False))


if __name__=='__main__':
    main()
