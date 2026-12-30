"""Local government yields. C12 rates.py conventions, original rows retained."""
from t10_freeze import *
from common import CUT,audit
import openpyxl,datetime,zipfile
import numpy as np
from markets import price
from functools import lru_cache
PINS=pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/code/rates_pins.csv'))).set_index('file').url
def pin(k):
    return io.BytesIO(get(PINS[k],'t10_'+k))
def gilts():
    out={}
    for k in ['ukglc.zip','uknew.zip']:
        with zipfile.ZipFile(pin(k)) as z:
            for f in z.namelist():
                if not f.startswith('GLC Nominal') or not f.endswith('.xlsx') or re.search('1979|1985|1990',f): continue
                book=openpyxl.load_workbook(io.BytesIO(z.read(f)),read_only=True,data_only=True)
                sh=book[next(n for n in book.sheetnames if 'spot curve' in n.lower())]
                valid=False
                for row in sh.iter_rows(max_col=5,values_only=True):
                    if row[0]=='years:':
                        valid=row[4]==2
                    if isinstance(row[0],datetime.datetime):
                        assert valid
                        out[row[0]]=row[4]
                book.close()
    return pd.to_numeric(pd.Series(out),errors='coerce')
@lru_cache(None)
def yields():
    ca=pd.read_csv(pin('CAD_NOM_2Y.csv'),index_col='Date',parse_dates=['Date']).Value
    eu=pd.read_csv(pin('eu2.csv'),index_col='TIME_PERIOD',parse_dates=['TIME_PERIOD']).OBS_VALUE
    new=pd.read_csv(pin('f2.csv'),skiprows=10,index_col=0)
    new.index=pd.to_datetime(new.index,format='%d-%b-%Y')
    old=pd.read_excel(pin('f2hist.xls'),sheet_name='Data',header=10,index_col=0)
    old.index=pd.to_datetime(old.index,errors='coerce')
    au=pd.concat([old[old.index<new.index.min()],new])
    au=pd.to_numeric(au.FCMYGBAG2D,errors='coerce')
    kr=pd.read_csv(io.BytesIO(get(kr_url+'ktb_3y.csv','t10_ktb_3y.csv')),parse_dates=['date'],index_col='date').value
    base=pd.read_csv(io.BytesIO(get(kr_url+'base_rate.csv','t10_base_rate.csv')),parse_dates=['date'],index_col='date').value
    out=dict(BoE=gilts(),BoK=kr,Fed=price('2y'),RBA=au,BoC=ca,ECB=eu)
    orig={'BoE':'ukglc.zip + uknew.zip nominal spot curve 2y','BoK':kr_url+'ktb_3y.csv','Fed':'US Treasury daily CMT 2y','RBA':'f2hist.xls + f2.csv FCMYGBAG2D','BoC':PINS['CAD_NOM_2Y.csv'],'ECB':PINS['eu2.csv']}
    ind='https://raw.githubusercontent.com/khatuaryan10-ops/gsec-duration-engine/037207735d9f621cf0cdf5bebef6a570bba57f9f/data/'
    def india(name):
        return pd.read_csv(io.BytesIO(get(ind+name,'t10_in_'+name)),parse_dates=['date'],index_col='date')
    curve, pars=india('A_key_rates.csv'),india('B_ns_params.csv')
    u=2/pars.tau
    a=-np.expm1(-u)/u
    model=pars.b0+a*pars.b1+(a-np.exp(-u))*pars.b2
    assert curve.index.equals(pars.index) and len(model)==630 and np.allclose(model,curve.r2,rtol=0,atol=5.1e-7)
    # October 10 is absent in the archive. Keep an unknown slot after the Oct 9 meeting.
    out['RBI']=curve.r2.reindex(curve.index.union(pd.DatetimeIndex(['2024-10-10'])))
    orig['RBI']=ind+'A_key_rates.csv (fitted 2y via published CCIL Nelson–Siegel parameters)'
    auditlist=[audit('BoK base',base,kr_url+'base_rate.csv','ECOS calendar day','t10_policy_kr')]
    for bank,x in out.items():
        x=x.sort_index().loc[:CUT]
        assert x.index.is_unique
        auditlist.append(audit(bank+(' 3y' if bank=='BoK' else ' 2y'),x,orig[bank],'local observation date','t10_curve_'+bank))
        out[bank]=x.loc[x.first_valid_index():]
    pd.DataFrame(auditlist).to_csv(T/'10_rates.csv',index=False)
    return out
if __name__=='__main__':
    for k,x in yields().items(): print(k,x.first_valid_index(),x.last_valid_index(),x.isna().sum())
