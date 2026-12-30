"""Verified plan amounts. No price history is read at this stage."""
from zipfile import ZipFile
from io import BytesIO
import re
import subprocess
from t09_japan import DATES, JPLINK
from t09_inputs import *
KDI='8e1c81d79c931d425c7ebafb2bfcd51fb01aa4fb'
KBASE=RAW+'kwonmw11/bond-schedule-data/'+KDI+'/'
INDO='1a59bd7c79db3320390afa13f14432593bf46ae2'

# Fiscal year, MOF legal total, refunding (JPY bn), calendar market total and
# scheduled plain-vanilla 20/30/40-year auctions (JPY tn). First row for the lag.
JP=[
 (2010,162413.9,102610.9,144.3,13.2,4.8,1.2),
 (2011,169594.3,111296.3,144.9,13.2,5.6,1.6),
 (2012,174231.3,112305.0,149.7,14.4,5.6,1.6),
 (2013,170545.2,112180.6,156.6,14.4,6.8,1.6),
 (2014,181538.8,122149.5,155.1,14.4,8.0,1.6),
 (2015,170024.1,116298.6,152.6,14.4,9.6,2.0),
 (2016,162202.8,109114.4,147.0,13.2,9.6,2.4),
 (2017,153963.3,106079.0,141.2,12.0,9.6,3.0),
 (2018,149885.6,103237.1,134.2,12.0,8.4,2.4),
 (2019,148728.6,103140.4,129.4,10.8,8.4,2.4),
 (2020,153462.1,107981.8,128.8,10.8,8.4,3.0),
 (2021,236008.2,147192.9,221.4,14.4,10.8,3.6),
 (2022,215038.0,152940.4,198.6,14.4,10.8,4.2),
 (2023,205780.3,157551.3,190.3,14.4,10.8,4.2),
 (2024,181495.6,135515.4,171.0,12.0,10.8,4.2),
 (2025,176858.7,136223.1,172.3,12.0,9.6,3.0),
 (2026,180692.0,135758.6,168.5,8.4,7.2,1.8),
 (2027,189027.0,135469.3,168.5,8.4,7.2,1.8)]


# Same calendars. Vanilla 2/5/10 for an alternative denominator less sensitive to bills.
SHORT=[(31.2,28.8,26.4),(31.2,28.8,26.4),(32.4,30.,27.6),(34.8,32.4,28.8),
       (32.4,32.4,28.8),(30.,30.,28.8),(27.6,28.8,28.8),(26.4,26.4,27.6),
       (25.2,24.,26.4),(24.,22.8,25.2),(24.,22.8,25.2),(36.,30.,31.2),
       (33.6,30.,32.4),(34.8,30.,32.4),(31.2,27.6,31.2),(31.2,28.8,31.2),
       (33.6,30.,31.2),(31.2,30.,31.2)]


def japan():
    rows=[]
    for dt,(fy,total,refund,cal,x,y,z) in zip(DATES,JP,strict=True):
        day=pd.to_datetime(dt,format='%y%m%d')
        assert fy==day.year+int(day.month==12)
        index=(C/('jp_index.html' if fy>=2025 else 'jp_archive.html')).read_text()
        fs=[p for p in C.glob('*'+dt+'*.txt') if not p.name.startswith('second')]
        cash,=[p for p in fs if 'issuanceplan' in p.name or (fy in [2010,2013] and 'overview' in p.name)]
        issues,=[p for p in fs if 'calend' in p.name]
        assert cash.with_suffix('.pdf').name in index and issues.with_suffix('.pdf').name in index
        def check(p,field,value):
            lines=p.read_text().lower().splitlines()
            assert any(re.search(r'^\s*'+field,r) and f'{value:,.1f}' in r for r in lines),(p,field,value)
        check(cash,'total',total)
        check(cash,'refunding bonds',refund)
        check(issues,'total',cal)
        for t,n in zip([20,30,40],[x,y,z]):check(issues,f'{t}-year',n)
        short=SHORT[fy-2010]
        for t,n in zip([2,5,10],short):check(issues,f'{t}-year',n)
        rows.append(dict(country='JP',y2=short[0],y5=short[1],y10=short[2],
                         vanilla_pct=100*(x+y+z)/(x+y+z+sum(short)),date=day.date().isoformat(),fy=fy,unit='JPY tn',gross=total/1000,
                         refinancing=refund/1000,net=(total-refund)/1000,
                         net_basis='MOF legal total less Refunding Bonds, non-refunding proxy',
                         market=cal,y20=x,y30=y,y40=z,long_amount=x+y+z,long_pct=100*(x+y+z)/cal,
                         terms='20/30/40 vanilla divided by calendar market issuance',quality='plan',
                         source=cash.with_suffix('.pdf').name,source2=issues.with_suffix('.pdf').name))
    j=pd.DataFrame(rows)
    for col in ['net','gross','market','long_pct','long_amount','vanilla_pct']:
        j['prior_'+col]=j[col].shift()
        j['change_'+col]=j[col].diff().round(7)
    j.to_csv(O/'t09_japan.csv',index=False,float_format='%.8g')
    return j.iloc[1:].copy()


def korea():
    file=get('kdi.zip','https://codeload.github.com/kwonmw11/bond-schedule-data/zip/'+KDI)
    announcements={}
    with ZipFile(file) as z:
        names=[n for n in z.namelist() if '/announcements/kdi_' in n and n.endswith('.json')]
        assert len(names)==218
        for nm in names:
            t=json.loads(z.read(nm))
            if re.search(r'\d{4}년 국고채 발행계획|국고채 발행계획 및 국채시장|연간 국고채 발행계획',
                         t['body'][:270]+' '.join(a.get('text','') for a in t['attachments'])[:250]):
                a=t['attachments'][0]
                raw=z.read('bond-schedule-data-'+KDI+'/'+a['saved'])
                text=subprocess.run(['pdftotext','-layout','-','-'],input=raw,capture_output=True,check=True).stdout.decode()
                announcements[t['num']]=(a['saved'],re.sub(r'\s','',text))
    assert sorted(announcements)==['275397','292260']
    rows=[]
    for no,fy,date,g,ref,net,longpct,tests in [
      ('275397',2026,'2025-12-26',225.7,116.2,109.4,35,['2025.12.26.','17:00','225.7조원','109.4조원','116.2조원','35%±5%']),
      ('292260',2027,'2026-12-29',219.8,128.6,91.3,30,['2026.12.29.','17:00','16:00','219.8조원','91.3조원','128.6조원',
         '△17.1조원','△12.4조원','20·30·50년)30%','55~60%','±5%p','216.0조원'])]:
        name,string=announcements[no]
        assert all(s in string for s in tests),[s for s in tests if s not in string]
        rows.append(dict(country='KR',date=date,fy=fy,unit='KRW tn',gross=g,refinancing=ref,net=net,
                         net_basis='Ministry initial annual net KTB plan',long_amount=g*longpct/100,
                         long_pct=longpct,terms='20/30/50 guidance midpoint, +/- 5pp',quality='plan',
                         release_local='17:00 KST',source=KBASE+name,source2='KDI '+no))
    k=pd.DataFrame(rows)
    for col in ['gross','net','long_amount','long_pct']:
        k['prior_'+col]=k[col].shift()
        k['change_'+col]=k[col].diff().round(7)
    k['low']=k.gross*(k.long_pct-5)/100
    k['high']=k.gross*(k.long_pct+5)/100
    k['outturn_prior_gross']=[226.2,216.0]
    k['outturn_prior_net']=[112.2,91.3+12.4]
    k['implicit_prior_net']=[None,91.3+17.1]
    k.to_csv(O/'t09_korea.csv',index=False,float_format='%.8g')
    return k


if __name__=='__main__':
    print(japan()[['date','net','long_pct','change_long_pct']].round(3).to_string(index=False))
    print(korea()[['date','gross','net','long_pct','change_long_pct']].to_string(index=False))
