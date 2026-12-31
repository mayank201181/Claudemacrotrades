"""Current CFTC context. Never used to form, select or reweight study cases."""
from common import AUDIT, CACHE, D, END, fetch
import json
import re
import pandas as pd

ROOT = 'https://www.cftc.gov/'
REPORTS = {'121626':'2026-12-18','122126':'2026-12-23','122826':'2026-12-30'}
CODES = {'13874A':'E-mini S&P 500','209742':'Nasdaq mini','240743':'Nikkei JPY (CME)',
         '1170E1':'VIX','043602':'10y T-note','343603':'10y Eris SOFR'}
FIELDS = ['Asset_Mgr','Lev_Money']


def main():
    refs = [fetch(f'tff{yr}.zip',ROOT+f'files/dea/history/fut_fin_txt_{yr}.zip') for yr in range(2023,2027)]
    prices = pd.concat([pd.read_csv(p,encoding='latin-1',dtype=str) for p in refs])
    prices['code'] = prices.CFTC_Contract_Market_Code.str.strip()
    prices['date'] = pd.to_datetime(prices.As_of_Date_In_Form_YYMMDD.str.strip(),format='%y%m%d')
    prices = prices[prices.code.isin(CODES) & (prices.date<='2026-12-28')].sort_values('date')
    assert prices.FutOnly_or_Combined.str.strip().eq('FutOnly').all()
    assert not prices.duplicated(['date','code']).any()
    prices['OI'] = prices.Open_Interest_All.astype(int)
    for name in FIELDS:
        prices[name] = (prices[name+'_Positions_Long_All'].astype(int)
                        - prices[name+'_Positions_Short_All'].astype(int))
        prices[name+'_pct'] = 100*prices[name]/prices.OI
    records = []
    for f,release in REPORTS.items():
        when = pd.to_datetime(f,format='%m%d%y')
        pub = pd.Timestamp(release)
        assert when<pub<=END
        path = fetch('tffd'+f+'.htm',ROOT+'sites/default/files/files/dea/cotarchives/2026/futures/financial_lf'+f+'.htm')
        refs.append(path)
        html = path.read_text(encoding='latin-1')
        assert 'Updated '+pub.strftime('%B %d, %Y') in html
        assert 'as of '+when.strftime('%B %d, %Y') in html
        for code,label in CODES.items():
            x = prices.loc[(prices.code==code) & (prices.date<=when) &
                           (prices.date>when-pd.DateOffset(years=3))]
            t = x.iloc[-1]
            assert t.date==when
            block = html.split('CFTC Code #'+code)[1].split('Changes from:')[0]
            oi = int(re.search(r'Open Interest is\s+([\d,]+)',block)[1].replace(',',''))
            values = [int(z.replace(',','')) for z in block.split('Positions')[1].split()]
            assert (t.OI,t.Asset_Mgr,t.Lev_Money)==(oi,values[3]-values[4],values[6]-values[7])
            row = dict(instrument=label,code=code,as_of=when,release=pub,
                       calendar_days_stale=(END-when).days,oi=oi,
                       prior_as_of=x.date.iloc[-2],window_first=x.date.min(),n=len(x))
            for name in FIELDS:
                y = x[name+'_pct']
                rank = ((y<y.iloc[-1]).sum()+.5*(y==y.iloc[-1]).sum())/len(y)
                row.update({name+'_net':t[name],name+'_change':t[name]-x[name].iloc[-2],
                            name+'_pct_oi':t[name+'_pct'],name+'_rank_pct':100*rank})
            records.append(row)
    out = D/'cases'
    pos = pd.DataFrame(records)
    pos.to_csv(out/'positions.csv',index=False,float_format='%.5f')
    audit = []
    for d in AUDIT:
        pub = pos.loc[pos.release<=d,'release'].max()
        for r in pos[pos.release==pub].itertuples():
            audit.append(dict(calendar_day=d,code=r.code,instrument=r.instrument,as_of=r.as_of,
                              released=r.release,status='new report' if d==pub else 'no new report',
                              stale_calendar_days=(d-r.as_of).days))
    pd.DataFrame(audit).to_csv(out/'positions_audit.csv',index=False)
    pd.DataFrame([json.loads((CACHE/(p.name+'.meta')).read_text()) for p in refs]).to_csv(
        out/'positions_sources.csv',index=False)
    print(pos.tail(len(CODES)).round(2).to_string(index=False))


if __name__=='__main__':
    main()
