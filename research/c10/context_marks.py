"""Validate the option context from the dated source fragment or refresh from Exa text."""
import csv,json,unicodedata,re,datetime as dt
from fetch import ROOT,CUT
def context(extract=False):
    with (ROOT/'iv.csv').open() as file:
        last=list(csv.DictReader(file))[-1]
    path=ROOT/'skew.csv'
    if extract:
        raw=unicodedata.normalize('NFKC',json.loads((ROOT/'work/iv/latest.json').read_text()))
        assert last['url'] in raw
        value=re.search(r'1カ月リスクリバーサル\(25デルタ\)は、([+-]?\d+\.\d+).*?(円コール・オーバー)',raw)
        fields=['date','quoted_jst','published_jst','url','rr_one_month_25d','side','extract']
        with path.open('w',newline='') as out:
            w=csv.DictWriter(out,fieldnames=fields,lineterminator='\n')
            w.writeheader()
            w.writerow({k:last[k] for k in fields[:4]}|dict(rr_one_month_25d=value[1],side='JPY calls over',extract=value[0]))
    skew=next(csv.DictReader(path.open()))
    assert skew['rr_one_month_25d'] in skew['extract'] and skew['url']==last['url']
    assert dt.datetime.fromisoformat(skew['date']+'T'+skew['published_jst']+':00+09:00')<=CUT
    return last,skew
if __name__=='__main__':
    import sys
    print(context('--extract' in sys.argv))
