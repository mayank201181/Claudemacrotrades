"""Pull Treasury official quarterly schedule, award mirrors and staged calendar."""
import hashlib
import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
from common import ROOT, INPUTS, gitfile

folder = ROOT / '.work' / '09'
folder.mkdir(parents=True, exist_ok=True)
T = ROOT / 'tables'
base = 'https://home.treasury.gov'
mirror='https://raw.githubusercontent.com/make4this/tresor-auctions/23e9133c779b9d0ab06fe9b8efdd7b960fd110ba/data/raw/'
sources = {
    'treasurydirect_upcoming.parquet':mirror+'treasurydirect_upcoming.parquet',
    'treasurydirect_recent.parquet':mirror+'treasurydirect_recent.parquet',
    'crosscheck.csv':'https://raw.githubusercontent.com/datasets/us-treasury-auctions/2119d89877e1f83b4076b3a342ce21ab4649ca7d/data/auctions.csv',
    'method.html':base+'/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value_month=202612',
    'schedule.html':base + '/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents',
    'awards.json':'https://raw.githubusercontent.com/tonyinme/treasury-rates/0750a3c55c53822a4eda57dd9e1ce3d146539d34/data/treasury_auction_cache.json',
    'october.json':'https://raw.githubusercontent.com/tonyinme/treasury-rates/e28f48ecdf3eeded857f829edbfa3a0a74a00e16/data/treasury_auction_cache.json',
    'fiscal.csv':'https://raw.githubusercontent.com/H1rshM/rm1-treasury-auctions/6ff98955d8affc0f3791134b217555fea369c440/data/raw/treasury_auctions_2026-11-24.csv',
    'tv.csv': 'us_surveys/us_calendar_tradingview_20261226.csv',
}
def fetch(item):
    k,url = item
    f = folder / k
    if not f.exists():
        if url.startswith('https:'):
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            f.write_bytes(r.content)
        else:
            f.write_bytes(gitfile(INPUTS,url))
    if not url.startswith('https:'):
        url=INPUTS+':'+url
    return dict(source=k,url=url,access_utc=dt.datetime.fromtimestamp(f.stat().st_mtime,dt.timezone.utc).isoformat(),
                sha256=hashlib.sha256(f.read_bytes()).hexdigest())

if __name__ == '__main__':
    with ThreadPoolExecutor(4) as pool:
        a=list(pool.map(fetch,sources.items()))
        menu = (folder/'schedule.html').read_text()
        s = re.search(r"(/system/files/\d+/TentativeAuctionScheduleQ([1-4])(\d{4})\.xml)", menu)
        r = re.search(r"(/news/press-releases/[\w-]+)[\"']?>\s*Policy Statement", menu)
        a+=list(pool.map(fetch, [('schedule.xml',base+s[1]),('qra.html',base+r[1])]))
    pd.DataFrame(a).to_csv(T / '09_sources.csv', index=False)
