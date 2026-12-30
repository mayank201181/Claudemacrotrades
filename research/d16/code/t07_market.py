"""Clock and coverage checks only. Rates and spreads as percentage points."""
from zipfile import ZipFile
import re
import numpy as np
import pandas as pd
import pandas_market_calendars as pmc
from common import tff,y2,y10,treasury,END,AUDIT,CACHE
from t07_inputs import OUT,ROOT,json

ALL=pmc.get_calendar('SIFMA_US').valid_days('1996-12-01','2027-01-31').tz_localize(None)
I=ALL[ALL<=END]
FEED='DTCC Public Price Dissemination, CFTC cumulative rates reports (pddata.dtcc.com)'
CACHE_FILE=ROOT/'prices.pkl'
CODES={'Y10':'043602','Y30':'020604','Curve':'020604','Baa':None,'Aaa':None,'IG':None,
       'LIB10':'043602','LIB30':'020604','OIS10':'043602','OIS30':'020604'}


def col(f):
    a=pd.read_csv(ROOT/f,index_col=0,parse_dates=True,na_values='.').iloc[:,0]
    assert a.index.is_unique
    return a.sort_index().reindex(I)


def h15rates():
    frames=[]
    for f in sorted(CACHE.glob('par-yield-curve-rates-*.csv')):
        df=pd.read_csv(f,index_col=0)
        df.index=pd.to_datetime(df.index,format='%m/%d/%Y')
        df.columns=df.columns.str.lower()
        frame=df[['2 yr','5 yr','10 yr','20 yr','30 yr']].astype(float)
        frames.append(frame)
    treasury=pd.concat(frames).sort_index().reindex(I)
    treasury.columns=['Y2','Y5','Y10','Y20','Y30direct']
    fed=pd.read_csv(CACHE/'fed.csv',skiprows=5,index_col=0,parse_dates=True,na_values='ND')
    obs=fed['RIFLGFCY10_N.B'].dropna().loc[I.min():END]
    assert obs.index.equals(I[I<=obs.index.max()])
    h15=fed[[f'RIFLGFCY{n:02d}_N.B' for n in [2,5,10,20,30]]].reindex(I)
    h15.columns=treasury.columns
    for c in treasury:
        both=(treasury[c]-h15[c]).dropna().abs()
        print(c,'matches',len(both),'diff>1bp',both.gt(.011).sum(),'ND',treasury[c].isna().sum())
        assert both.lt(.011).mean()>.996
    z=treasury.copy()
    factor=pd.read_csv(ROOT/'extrap.csv',index_col=0)
    factor.index=pd.to_datetime(factor.index,format='%m/%d/%Y')
    factor=factor.reindex(I)
    missing=z.Y30direct.isna()
    extra=(factor.iloc[:,-2]+factor.iloc[:,-1]).where(missing)
    z['Y30']=z.Y30direct.combine_first(extra)
    z['Y30fed']=z.Y30direct.combine_first(h15.Y30direct)
    z['CurveFed']=z.Y30fed-z.Y5
    assert extra.count()==994
    print('Factor vs H15, MAE, p95 bp',((extra-z.Y30fed)*100).abs().mean(),((extra-z.Y30fed)*100).abs().quantile(.95))
    assert (factor.iloc[:,-2]-z.Y20).where(missing).abs().max()<.011
    z['Curve']=z.Y30-z.Y5
    assert (z.Y10-y10().reindex(I)).abs().max()<.001
    print('30 extrapolation',extra.count(),extra.first_valid_index(),extra.last_valid_index())
    assert not z[['Y2','Y5','Y10','Y20','Y30']].isna().any(axis=None)
    return z


def irs(z):
    raw=ZipFile(ROOT/'H15.zip').read('H15_data.xml').decode()
    lib=pd.read_excel(ROOT/'swap.xlsx',sheet_name='LIBOR')
    sofr=pd.read_excel(ROOT/'swap.xlsx',sheet_name='SOFR',index_col=0)
    assert sofr.index.is_unique
    ledger=pd.concat(pd.read_csv(ROOT/f'dtcc_{yr}.csv',comment='#',parse_dates=['date_utc']) for yr in [2024,2025,2026])
    checks=[]
    for n,j in [(10,5),(30,7)]:
        block=raw.split(f'SERIES_NAME="RIFLDIY{n}_N.B"')[1].split('</kf:Series>')[0]
        obs=re.findall(r'OBS_VALUE="([.0-9]+)" TIME_PERIOD="([0-9-]+)"',block)
        older=pd.Series({pd.Timestamp(k):float(v) for v,k in obs}).sort_index().reindex(I)
        recent=lib.set_index(f'Date.{j}')[f'IRS_{n}y_LIBOR'].dropna().astype(float).sort_index()
        assert recent.index.is_unique and not recent.index.hasnans
        recent=recent.reindex(I)
        ois=sofr[f'IRS_{n}yrs_SOFR'].astype(float).reindex(I)
        dtcc=ledger[(ledger.measure=='swap_spread')&ledger.tenor_y.eq(str(n))]
        dtcc=dtcc[dtcc.status.eq('ok')&dtcc.n.ge(10)].set_index('date_utc').spread_quoted_bp.reindex(I)/100
        for name,x,y in [('LIBOR',older,recent),('OIS · '+FEED,dtcc+z['Y'+str(n)],ois)]:
            over=(100*(x-y)).abs().dropna()
            print(n,name,len(over),over.quantile(.95),over.mean(),over.index.min(),over.index.max(),flush=True)
            checks.append([name,n,over.index.min(),over.index.max(),len(over),over.mean(),over.quantile(.95)])
        base=z['Y'+str(n)]
        z['LIB'+str(n)]=older.where(I<='2016-10-28',recent)-base
        z['OIS'+str(n)]=ois-base
        z['F15_'+str(n)]=older-base
        z['evirtz_'+str(n)]=recent-base
        z['DTCC_'+str(n)]=dtcc
    pd.DataFrame(checks,columns=['comparison','tenor','first','last','n','mean_abs_bp','p95_abs_bp']).to_csv(
        OUT/'t07_swap_check.csv',index=False,float_format='%.4g')


def credit(z):
    b0=col('BAA10Y.csv')
    b1=col('issu2_fred_baa10y.csv')
    print('BAA overlap',len((b0-b1).dropna()),(b0-b1).abs().max())
    assert (b0-b1).abs().max()<.011
    z['Baa']=b0.combine_first(b1)
    z['Aaa']=col('AAA10Y.csv')
    old,new=col('ig3.csv'),col('ig0.csv')
    current=pd.DataFrame(json.loads((ROOT/'credit.json').read_text())['history'])
    current.index=pd.to_datetime(current.date)
    mark=current.ig_oas.reindex(I)/100
    check=col('issu1_IG_OAS.csv')
    diff=(mark-new).dropna().abs()
    print('OAS overlaps',len(diff),diff.max(),len((mark-check).dropna()),(mark-check).abs().max())
    assert len(diff)>500 and diff.max()<.011
    z['IG']=mark.combine_first(check).combine_first(new).combine_first(old)


def audit(z):
    rows=[]
    for a,x in z.items():
        first,last=x.first_valid_index(),x.last_valid_index()
        window=x.loc[first:last]
        gap=window[window.isna()]
        print(a,first.date(),last.date(),'gaps',len(gap),'sample',list(gap.index.strftime('%Y%m%d')[:4]))
        for d in AUDIT:
            status=('closed' if d not in I else 'unavailable' if pd.isna(x[d]) else 'observed')
            source=FEED if a.startswith('DTCC') else ''
            rows.append([a,d,x.get(d),status,first,last,window.isna().sum(),source])
    for code in sorted((set(CODES.values())|{'044601','246602'})-{None}):
        r=tff(code)
        for d in AUDIT:
            if code=='246602':
                rows.append(['TFF '+code,d,None,'retired',r.index.min(),r.index.max(),None,None])
                continue
            v=r.loc[:d].iloc[-1]
            rows.append(['TFF '+code,d,v.pos,'released' if d in r.index else 'last released',
                         r.index.min(),r.index.max(),None,str(v.obs.date())])
    pd.DataFrame(rows,columns=['market','date','value_pct_or_contracts','status','first','last',
                  'blanks_inside_history','source_or_position_date']).to_csv(
        OUT/'t07_audit.csv',index=False,float_format='%.7g')
    miss=z.isna().groupby(z.index.year).sum()
    miss.insert(0,'sessions',z.groupby(z.index.year).size())
    miss.to_csv(OUT/'t07_blanks.csv',index_label='year')
    matches=[]
    for a,x in z.items():
        valid=x.loc[x.first_valid_index():x.last_valid_index()]
        m=valid.isna()
        for _,g in valid[m].groupby((~m).cumsum()):
            matches.append((a,g.index.min(),g.index.max(),len(g)))
    pd.DataFrame(matches,columns=['series','blank_first','blank_last','absent_sessions']).to_csv(OUT/'t07_gaps.csv',index=False)
    receipts=[json.loads(f.read_text()) for f in sorted(CACHE.glob('*.meta')) if re.match(
        'par-yield|fed.csv|tff|back.zip|dec16.html|dec21.html',f.name)]
    pd.DataFrame(receipts).to_csv(OUT/'t07_shared.csv',index=False)


if __name__=='__main__':
    z=h15rates()
    irs(z)
    credit(z)
    audit(z)
    z.to_pickle(CACHE_FILE)
