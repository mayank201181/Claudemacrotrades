"""Pull initial Japan plans only, including their printed prior-year comparisons."""
import re,subprocess
from t09_inputs import *

JPLINK=MOF+'debt_management/plan/'
DATES='091225 101224 111224 130129 131224 150114 151224 161222 171222 181221 191220 201221 211224 221223 231222 241227 251226 261225'.split()


def files():
    links=[]
    for name,loc in [('jp_index.html','index.htm'),('jp_archive.html','historical_jgb.htm')]:
        p=get(name,JPLINK+loc)
        links += [a.get('href','').replace('./','') for a in BeautifulSoup(p.read_bytes(),'html.parser').select('a')]
    for dt in DATES:
        todo=[f for f in set(links) if dt in f and re.search('issuanceplan|calend[ae]r|overview|highlight|reference',f,re.I) and 'jggb' not in f.lower() and '3rd' not in f]
        assert todo
        for name in sorted(todo):
            yield name


def fetch_pdf(name):
    p=get(name,JPLINK+name)
    if p:
        subprocess.run(['pdftotext','-layout',str(p),str(p.with_suffix('.txt'))],check=True)


if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch_pdf,files()))
