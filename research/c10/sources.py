"""Build unified source register from release, article, market, and schedule evidence."""
from data import *
from freeze import digest
import urllib.parse
def coverage():
    out=[]
    def add(source,url,start='',end='',rows=None,notes='',detail=''):
        out.append(dict(source=source,url=url,start=start,end=end,rows=rows,notes=notes,detail=detail))
    o=operations()
    y=yahoo()
    ny=read('work/redteam/ny.csv')
    q=releases()
    st,en=boundaries()
    d=read('daily.csv')
    f=h10()
    def meta(key):
        return json.loads((CACHE/(key+'.meta')).read_text())
    add('Japan MoF operations, daily',meta('mof.csv')['url'],st.date(),q.loc[q.zero_month.eq(0),'period_end'].max().date(),len(o),
        'Original cp932 CSV. 100 million JPY. Split Japanese yen bought and sold. Foreign crosses excluded.', 'operations.csv')
    add('MoF daily + monthly zero extensions', 'https://www.mof.go.jp/english/policy/international_policy/reference/feio/index.html',st.date(),en.date(),int(d.certified.sum()),
        'Targets end with last contiguous official zero window. Later sessions are unlabelled.', 'redteam_disclosures.csv')
    add('Board H.10 RXI_N.B.JA',meta('h10.zip')['url'],f.index.min().date(),f.index.max().date(),len(f),
        'USDJPY noon NY. Primary pre-2015 and independent clock check. Publicly observable proxy, not real-time H.10 publication.', 'fred_check.csv')
    fred=pd.read_csv(ROOT/'fred_check.csv').iloc[0]
    add(fred.source,fred.url,fred.start,fred.end,fred.rows,fred.notes+f'. {fred.price_mismatches} mismatched values, {fred.date_mismatches} unmatched dates.', 'dexjpus.csv.gz')
    add('Yahoo JPY=X daily',meta('yahoo.json')['url'],y.index.min().date(),y.index.max().date(),len(y),
        'London date, observed weekday bars. Desk replication, range fallback, H.10 event-date gaps. Exclude partial bar.','desk.csv')
    for x in ['duka1m.bi5','dukaNY.bi5']:
        add('Dukascopy NY bid check',meta(x)['url'],LAST,LAST,1,'Final tick and 1-minute close, UTC start times.','redteam_close_check.csv')
    for tag,g in d.groupby('source'):
        url=meta('h10.zip')['url'] if tag.startswith('H10') else meta('yahoo.json')['url'] if tag.startswith('Yahoo event') else meta('redteam_fixed.json')['url'] if tag=='Yahoo hourly' else 'https://github.com/dalakrue/fx-data/releases/download/fxdata-10y-backup/FXDATA_10Y_3TF.zip' if tag=='Dukascopy archive' else 'https://datafeed.dukascopy.com/datafeed/USDJPY/' if tag=='Dukascopy direct' else meta('h10.zip')['url']
        add('Model marks | '+tag,url,g.index.min().date(),g.index.max().date(),len(g),'Distinct session marks. See source and low_source in the panel. Carried event marks are disclosed stale fills.','daily.csv')
    for name in ['boj.csv','us_dates.csv','verbal_proxy.csv','verbal.csv']:
        w=read(name)
        if name=='boj.csv':url='https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm'
        elif name=='us_dates.csv':url='https://www.bls.gov/schedule/'
        elif name=='verbal_proxy.csv':url='https://www.mof.go.jp/public_relations/conference/index.html'
        else:url='https://api.gdeltproject.org/api/v2/doc/doc'
        if 'tier' in w:w=w[w.tier.notna()]
        add('Summary | '+name,url,str(w.index.min().date()) if len(w) else '',str(w.index.max().date()) if len(w) else '',len(w),
            'Observed rows. Dates can include preannounced meetings and releases. Missing GDELT is unknown. Transcript days are an alternative proxy.',name)
    for source in sorted(ROOT.glob('*_coverage.csv')):
        for r in pd.read_csv(source,keep_default_na=False).itertuples():
            add(r.source,r.url,r.start,r.end,r.rows,r.notes,source.name)
    for name in ['iv.csv','verbal_evidence.csv','verbal_officials.csv','prior_research.csv','redteam_disclosures.csv','us_positioning.csv','intraday.csv','boj.csv','boj_stance.csv']:
        v=pd.read_csv(ROOT/name,keep_default_na=False)
        used=set()
        for _,row in v.iterrows():
            for key,value in row.items():
                if not any(k in key.lower() for k in ['url','source','files','public_report']):continue
                for url in re.findall(r'https?://[^\s|]+',str(value)):
                    url=url.rstrip('.,)')
                    if url in used:continue
                    used.add(url)
                    date=row.get('date',row.get('as_of',row.get('mof_date','')))
                    add(name.split('.')[0]+' | '+key,url,date,date,'','Source-level evidence in '+name+'. Dates here are the first listed observation or publication. See the underlying register for scope.',name)
    # Keep failed routes for inputs explicitly requested, not arbitrary discovery probes.
    for key in ['fred.csv','fredalt.csv','alfred.csv','jyvix.csv','vxyen.csv','cboefxy.csv','cboevxjyn.csv','fxYVOL.json','fxYVIX.json','fxYVIXalt.json']:
        item=CACHE/(key+'.error')
        if item.exists():
            record=json.loads(item.read_text())
            add('Attempted | '+key,record['url'],'','',0,record['error'],'alternate.py / fetch.py')
    frame=pd.DataFrame(out).drop_duplicates()
    frame.to_csv(ROOT/'coverage.csv',index=False)
    print('Sources',len(frame),'unlinked',frame.url.eq('').sum())
if __name__=='__main__':coverage()
