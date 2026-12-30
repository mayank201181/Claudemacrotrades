"""Reuters dated text index. Parse ASCII lines only, never deserialize the archive."""
import re
from t09_inputs import *
REV='f364f74ff3ac1652f16ac9127405684d000230b7'
BASE=RAW+'mike0sv/Reuters-full-data-set/'+REV+'/data/'
REGION=r'\b(?:s\.?\s*korea|germany|korea|italy|britain|UK|UKDMO|Indonesia|India|German|Italian|British|gilts?|Korean|Indonesian|India.n?)\b'
TERM=r'issuance|borrowing plan|to borrow|to issue|to sell|gilt sales?|bonds? program|financing plan|debt sales?|funding plan|debt office|debt agency|debt plan|issu.*bonds?|bond supply|bond sales?|gilts?.*sell|debt issuance|auction calendar|issue plan|bond plan|remit'


def one(day):
    name=day.strftime('%Y%m%d')
    if name=='20151231':return [],[name,None,None,None]  # public archive 404
    p=get('rn'+name+'.txt',BASE+name+'.pkl')
    hits=[]
    if not p:return hits, [name,None,None,None]
    lines=p.read_text(encoding='ascii',errors='replace').splitlines()
    url=clock=''
    n=0
    for j,s in enumerate(lines):
        if not s.startswith(('S\'','S"')):continue
        line=s[2:-1]
        if 'reuters.com/' in line:url=line
        elif re.match(r'20\d{6}\\x',line):clock=line.replace('\\xc2\\xa0',' ')
        elif line and line not in ('ts','title','href'):
            n+=1
            if re.search(REGION,line,re.I) and re.search(TERM,line,re.I):
                hits.append([name,j+1,clock,url.split('-id')[-1],line])
    return hits,[name,n,len(hits),sha256(p.read_bytes()).hexdigest()]


def main():
    days=[d for d in pd.date_range('2010-01-01','2016-08-16') if
          ((d.month==12 and d.day>=9) or (d.month==3 and d.day>=10) or
           (d.month==2 and d.day>=25) or (d.month==8 and 13<=d.day<=19)) and d.weekday()<5]
    with ThreadPoolExecutor(5) as pool:
        raw=list(pool.map(one,days))
    pd.DataFrame([t for a,_ in raw for t in a],columns=['file','line','clock','id','headline']).to_csv(C/'reuters.csv',index=False)
    pd.DataFrame([r for _,r in raw],columns=['day','rows','hits','sha256']).to_csv(O/'t09_early.csv',index=False)


if __name__=='__main__':main()
