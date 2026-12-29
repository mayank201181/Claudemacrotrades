"""Replay the dated archives. Review local excerpts manually. No downloaded code or pickle execution."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
import urllib.request
from pathlib import Path
from common import D
import pandas as pd

CACHE = D/'.cache/t06'


def source(r):
    p = CACHE/r.name
    if not p.exists():
        req = urllib.request.Request(r.url,headers={'User-Agent':'D15 public study / 2026-12-29','Accept':'*/*'})
        with urllib.request.urlopen(req,timeout=65) as f:
            b = f.read()
        assert sha256(b).hexdigest()==r.sha256, r.name
        p.write_bytes(b)
    assert sha256(p.read_bytes()).hexdigest()==r.sha256, r.name


import re, zipfile, io, glob, pandas as pd, json
from pathlib import Path
def docs():
 for k in ['mex','tr','tr2','br6','kr1','kr2']:
  z=zipfile.ZipFile(k+'.zip')
  for n in z.namelist():
   f=n.split('/')[-1]
   if k=='mex' and re.fullmatch(r'\d{4}-\d\d-\d\d.md',f):
    yield k,f[:10],n,z.read(n).decode('utf-8','ignore')
   if k=='br6' and re.fullmatch(r'\d\d-\d\d-\d{4}.*\.txt',f) and 1997<=int(f[6:10])<=2026:
    yield k,f[6:10]+'-'+f[:5],n,z.read(n).decode('utf-8','ignore')
   if k=='tr' and re.fullmatch(r'nayn\.co-\d{4}.csv',f):
    q=pd.read_csv(io.BytesIO(z.read(n)),engine="python",on_bad_lines="skip").fillna('')
    for r in q.itertuples():yield k,str(r.Date)[:10],str(r.id),str(r.Title)+' '+str(r.Content)
   if k=='tr2' and '/raw/' in n and f.endswith('.json'):
    for r in json.loads(z.read(n))['items']:yield k,str(r['date'])[:10],r['doc_id'],str(r['title'])+' '+str(r['content'])
   if k=='kr1' and re.fullmatch(r'(?:edaily|yeonhap|infomax)_201[67]\.csv',f):
    frame=pd.read_csv(io.BytesIO(z.read(n)),engine="python",on_bad_lines="skip").fillna('')
    for r in frame.itertuples(): yield k,str(r.date)[:10],f+'#'+str(r.Index),str(r.title)+' '+str(r.content)
   if k=='kr2' and f=='minutes_df.csv':
    q=pd.read_csv(io.BytesIO(z.read(n)))
    for r in q.itertuples(): yield k,str(r.dates)[:10],f+'#'+str(r.Index),str(r.docs)
 q=pd.read_csv('bi.csv').fillna('')
 for d,sub in q[q.lang.eq('id')].groupby('date'):
  yield 'id',d,str(sub.code.iloc[0]),' '.join(sub.heading+' '+sub.text)
 for f in sorted(glob.glob('mex_*.csv')):
  q=pd.read_csv(f)
  yield 'mex2',f"2020-{int(q.Mes.iloc[0]):02}-{int(q.Dia.iloc[0]):02}",f,' '.join(q.Texto.dropna().astype(str))
terms={
 'mex':(r'\bel peso\b|nuestra moneda|tipo de cambio|se depreció el peso|peso mexicano|recuperación del peso',r'recuperar|fortaleciendo|fortalecer|fortalezca|fortalece el peso|subvaluad|infravalorad|va a (?:bajar|regresar|volver)|se apreciará'),
 'tr':(r'türk lirası|türk lira|döviz kuru|lira[nm]\w*|dolar.?[ıi]n|türk paras[ıi]|\btl\b',r'değer kazanacak|değerini bulacak|güçlenecek|toparlanacak|düşük değerli|değerinin altında|hak ettiği|gerileyecek|düşecek|değerlenecek|değer kazanacağ|düşeceğ|güçleneceğ'),
 'br6':(r'o real\b|nossa moeda|\bcâmbio\b|\bo dólar\b|a moeda brasileira|moeda nacional',r'subvalorizad|subavaliad|vai (?:se )?(?:valorizar|fortalecer|subir|cair|voltar|recuperar|baixar)|se apreciará|vai ficar mais forte|voltará a|se fortalecerá|recuperará'),
 'kr1':(r'원화|원/달러|원·달러|원달러|원-달러',r'저평가|강세로|강세를|회복할|절상될|가치가 오를|하락할 것|강해질'),
 'id':(r'rupiah',r'akan menguat|akan kembali menguat|undervalued|terlalu rendah|berpotensi menguat|dinilai rendah|kembali menguat|diprakirakan menguat')}
terms['mex2']=terms['mex'];terms['tr2']=terms['tr'];terms['kr2']=terms['kr1']
def local():
 records=[];hits=[]; seen=set()
 for k,d,name,t in docs():
  if (k,name) in seen:continue
  seen.add((k,name))
  cur,signal=terms[k]
  txt=' '.join(re.sub('<[^>]{1,300}>',' ',t).split())
  found=0;last=-999
  for m in re.finditer(cur,txt,re.I):
   window=txt[max(0,m.start()-130):m.end()+160]
   if m.start()-last<130 or not re.search(signal,window,re.I): continue
   found+=1;last=m.start()
   hits.append((k,d,name,window))
  records.append((k,d,name,found))
 pd.DataFrame(hits,columns=['archive','date','ref','snippet']).to_csv('localhits.csv',index=False)
 q=pd.DataFrame(records,columns=['archive','date','ref','hits'])
 q.to_csv('localrecords.csv',index=False)
 print(q.groupby('archive').date.agg(['size','min','max','nunique']))
 print(q.groupby('archive').hits.sum())

from pathlib import Path
import re,pandas as pd,glob
code = re.compile(r'(?:\b(?:rupiah|rupia|won|pesos?|ringgit|rupees?|yen|baht|lira|renminbi|yuan|taka|dong|real brasilei\w*|d[oó]lar|currency|exchange rate|peso filipino|real exchange rate|our dollar|sol|real|kur|türk lirası|won)\b|환율|원화|원\/달러|자국 통화|moneda|moeda)',re.I)
attr = re.compile(r'(?:undervalued|under-valued|under valued|undervaluation|below (?:its|their|the)? ?(?:equilibrium|fair|fundamental|intrinsic)|weaker than (?:is|its|implied)|(?:will|expected to|going to|likely to|should|expect [^.]{1,50}?to|confident[^.]{0,40}?) (?:continue to |further |be able to |eventually |soon )?(?:recover|strengthen|rebound|gain in value|appreciate|regain|bounce back)|(?:menguat|kembali pulih|dinilai rendah)|değer kazanacak|değersiz|güçlenecek|toparlanacak|düşük değerli|저평가|강세로|강세를|회복할|절상될|subvaluad|infravalorad|fortalecerá|se fortalecer|se recuperar|está deprecia|subvalorizad|subavaliad|vai se valorizar|vai se fortalecer|vai recuperar|vai subir|se apreciar|vai se recuperar)',re.I)
geos = re.compile(r'korea|indonesia|japan|mexico|colombia|uruguay|bolivia|taiwan|brazil|argentina|malaysia|philippin|hong kong|indian|india|pakistan|bangladesh|china|turkey|türk|turk|thailand|israel|sri lanka|vietnam|singapore|peru|chile|guatemala|uzbek|cambodia|armenia|azerbaijan|georgia|mongolia|kazakh|nepal|dominican|saudi|qatar|bahrain|kuwait|lebanon|russia|indon[eé]sia|m[eé]xico|brasil|venezuel|financ[iae] minister|prime minister|turkiye|asian',re.I)
def scan(q):
 out=[]
 for r in q.fillna('').itertuples():
  if not geos.search(str(r.description)+' '+str(r.title)): continue
  text=' '.join(str(r.text).split())
  for m in attr.finditer(text):
   if not code.search(text[max(0,m.start()-130):m.end()+80]): continue
   out.append(dict(date=r.date[:10],url=r.url,author=r.author,description=r.description[:150],context=text[max(0,m.start()-150):m.end()+130]))
 return pd.DataFrame(out)


def run():
    CACHE.mkdir(exist_ok=True, parents=True)
    os.chdir(CACHE)
    sources=pd.read_csv(D/'t06_sources.csv')
    eligible=sources[sources.status=='ok']
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(source,eligible.itertuples(index=False)))
    speech,coverage=[],[]
    for path in sorted(glob.glob('sp*.zip')):
        q=pd.read_csv(path,compression='zip')
        hits=scan(q)
        speech.append(hits)
        coverage.append(dict(archive='BIS speeches',file=path,n=len(q),start=q.date.min()[:10],
                             end=q.date.max()[:10],snippets=len(hits)))
    assert len(coverage)==30
    pd.concat(speech).to_csv('hits.csv',index=False)
    local()
    records=pd.read_csv('localrecords.csv',dtype=str)
    for k,g in records.groupby('archive'):
        dates=pd.to_datetime(g.date,format='mixed',errors='coerce')
        coverage.append(dict(archive=k,file='see t06_sources.csv',n=len(g),
                             start=dates.min().date() if dates.count() else None,
                             end=dates.max().date() if dates.count() else None,
                             snippets=g.hits.astype(int).sum()))
    # C33 wire archive, protocol-0 plain literal lines only. Never unpickle.
    wire=[]
    currencies=re.compile(rb'ringgit|rupee|rupiah|\bpeso\b|won\b|lira\b|currency|brazil.{0,15}real',re.I)
    terms_wire=re.compile(rb'undervalu|recover|appreciat|rebound|strengthen|too weak|fair value',re.I)
    files=sorted(glob.glob('*.pkl'))
    assert len(files)==295
    for path in files:
        for i,line in enumerate(Path(path).read_bytes().splitlines()):
            if line.startswith(b'S') and currencies.search(line) and terms_wire.search(line):
                wire.append((path,i+1,line.decode('latin1')))
    pd.DataFrame(wire,columns=['file','line','literal']).to_csv('wire.csv',index=False)
    coverage.append(dict(archive='Selected Reuters days',file='see t06_sources.csv',n=len(files),
                         start=files[0][:8],end=files[-1][:8],snippets=len(wire)))
    assert b"Peso 'undervalued,'" in Path('20160122.pkl').read_bytes()
    assert b"Mexico central bank says sells $200 mln in auction" in Path('20160126.pkl').read_bytes()
    pd.DataFrame(coverage).to_csv(D/'t06_archives.csv',index=False)


if __name__=='__main__':
    run()
