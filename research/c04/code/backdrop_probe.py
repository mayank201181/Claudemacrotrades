"""Optional source discovery for the historical macro backdrop."""
from pathlib import Path
from zipfile import ZipFile
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET
from datetime import datetime, timezone
from hashlib import sha256
import re
import requests
import pandas as pd

URLS = {
   'usrec_ose':'https://raw.githubusercontent.com/OpenSourceEcon/DeficitParty/main/data/recession_data.csv',
   'usrec_bde':'https://raw.githubusercontent.com/bdecon/econ_data/master/APIs/rec_dates.csv',
   'ny_discount':'https://fred.stlouisfed.org/data/M13009USM156NNBR',
   'usrec_fred':'https://fred.stlouisfed.org/data/USREC',
   'nber':'https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions',
   'nber_macro':'https://www.nber.org/research/data/nber-macrohistory-xiii-interest-rates',
   'nber_rates':'https://www.nber.org/databases/macrohistory/contents/chapter13.html',
   'fred_daily':'https://fred.stlouisfed.org/data/INTDSRUSM193N.txt',
   'fred_discount':'https://fred.stlouisfed.org/graph/fredgraph.csv?id=INTDSRUSM193N',
   'fred_disc_series':'https://fred.stlouisfed.org/series/INTDSRUSM193N',
   'fred_cycle':'https://fred.stlouisfed.org/graph/fredgraph.csv?id=USREC',
   'h15_history':'https://www.federalreserve.gov/releases/h15/data.htm',
   'h15_full':'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip',
   'ecb':'https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata',
   'fed_older':'https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm',
   'fed_latest':'https://www.federalreserve.gov/monetarypolicy/openmarket.htm',
}

def fetch(folder):
    folder.mkdir(exist_ok=True,parents=True)
    def get(item):
        name,url=item
        p=folder/name
        if p.is_file():
            return pd.read_csv(folder/(name+'.csv')).iloc[0].to_dict()
        try:
            response=requests.get(url,timeout=50)
            status=response.status_code
            body=response.content
        except requests.RequestException as exc:
            status=type(exc).__name__
            body=b''
        p.write_bytes(body)
        info=dict(name=name,url=url,sha256=sha256(body).hexdigest(),status=status,
                  bytes=len(body),retrieved_utc=datetime.now(timezone.utc).isoformat())
        pd.DataFrame([info]).to_csv(folder/(name+'.csv'),index=False)
        return info
    with ThreadPoolExecutor(2) as pool:
        print(pd.DataFrame(list(pool.map(get,URLS.items())))[['name','status','bytes']])

def summary(folder):
    with ZipFile(folder/'h15_full') as z, z.open('H15_data.xml') as inp:
        for _,node in ET.iterparse(inp):
            if not node.tag.endswith('}Series'):
                continue
            code=node.get('SERIES_NAME')
            obs=[i.get('TIME_PERIOD') for i in node.findall('{*}Obs') if i.get('OBS_STATUS')=='A']
            if obs and (obs[0]<'1960' or 'DISC' in code):
                print(code,obs[0],obs[-1])
            node.clear()
    for fn in ('nber','nber_macro','nber_rates','h15_history'):
        print(fn)
        for row in (folder/fn).read_text(errors='replace').splitlines():
            if re.search(r'discount rate|federal reserve bank|\.xlsx|\.csv|recession dates',row,re.I):
                print(row[:350])
if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('folder',type=Path)
    cli.add_argument('--fetch',action='store_true')
    args=cli.parse_args()
    if args.fetch:
        fetch(args.folder)
    summary(args.folder)
