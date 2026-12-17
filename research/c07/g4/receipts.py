"""Print the source manifest for the two verified publication files. No raw series."""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3] / 'countries'
sys.path.insert(0, str(ROOT))
from decisions import FED, BOE, RBA, archive

files = {}
short = {FED: 'US', BOE: 'UK', 'Euro area': 'Euro', 'New Zealand': 'NZ'}
times = {BOE: 'GBtime', 'Brazil': 'BRtime', 'Canada': 'CanadaNow', 'Euro area': 'EAclock', 'Mexico': 'MXtime',
         'New Zealand': 'NZeffective', 'South Africa': 'ZAclock', 'Thailand': 'THtime'}
effective = {FED: 'USimpl', BOE: 'UKhistory', RBA: 'RBAhistory', 'Brazil': 'BRstatus', 'Canada': 'CAhistory',
             'Philippines': 'PHpolicy', 'South Korea': 'KReffective', 'Indonesia': 'IDsettle', 'New Zealand': 'NZb2'}
files['NZimplementation'] = ('https://www.rbnz.govt.nz/financial-markets/domestic-markets/domestic-markets-media-releases-listing-page/'
                             '2026/reserve-bank-financial-markets-statement-december-2026')
files['IDdefinition'] = 'https://www.bi.go.id/en/fungsi-utama/moneter/bi-rate/default.aspx'
files['IDpriorsettle'] = 'https://www.bi.go.id/id/publikasi/lelang/operasi-moneter/Pages/Hasil-Lelang-RR-SBN-9-Desember-2026.aspx'
policy = archive({})
for c, p in policy.items():
    files['CAmeeting' if c == 'Canada' else c] = p['link']
    if c != 'Philippines':
        files[short.get(c, c.replace(' ', ''))+'Prior'] = p['prior_link']
    if c in times:
        files[times[c]] = p['time_source']
    if c in effective:
        files[effective[c]] = p['evidence']
    if p.get('news_link'):
        files[{'South Korea':'KRnews', 'Taiwan':'TWnews', 'Philippines':'PHnews'}[c]] = p['news_link']
        files[{'South Korea':'KRschedule', 'Taiwan':'TWbriefing', 'Philippines':'PHschedule'}[c]] = p['reference_url']

names = {'Japan': ('jp', 'jpp', 'jpTiming'), 'South Africa': ('za', 'zas', ''),
         'Canada': ('Canada building permits', 'caPdf', ''), 'New Zealand': ('nzn', 'nzJun', ''),
         'Indonesia': ('Indonesia cpi yoy', 'idOct', ''), 'Mexico': ('MXrelease', 'mxOct', 'MXcal'),
         'United Kingdom': ('United Kingdom construction output', 'ukSept', 'onsTime')}
with (ROOT / 'release_notices.csv').open() as f:
    notices = list(csv.DictReader(f))
for r in notices:
    now, before, time = names[r['key'].split('/')[0]]
    files[now], files[before] = r['link'], r['prior_link']
    if time:
        files[time] = r['time_source']
    if r['forecast_link']:
        keys = {'Japan':'jpPoll', 'New Zealand':'nzPreview', 'United Kingdom':'ukPreview',
                'South Africa':'zaPoll', 'Canada':'caPreview', 'Indonesia':'idPoll'}
        files[keys[r['key'].split('/')[0]]] = r['forecast_link']
files['MXschedule'] = 'http://sil.gobernacion.gob.mx/Archivos/Documentos/2026/07/asun_5109538_20260715_1784125495.pdf'

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--transport', action='store_true', help='Test direct HTTPS for current statements and notices')
args = parser.parse_args()
if args.transport:
    from fetch_all import request_body
    for r in [*policy.values(), *notices]:
        url = r['link']
        _, meta = request_body(('GET', url, '{}', 'null'))
        fallback = 'proxy 403' if '403 Forbidden' in meta.get('error', '') else 'transport failure'
        print(meta.get('http') or fallback, url)
else:
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('file', 'url'))
    for name, url in sorted(files.items()):
        writer.writerow(('exa'+name.replace(' ', '_')+'.txt', url))
