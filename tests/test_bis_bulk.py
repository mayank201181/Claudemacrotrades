import csv
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'countries'), str(ROOT / 'countries' / 'mod')]
import bis_bulk
import fetch_all

HEAD = ('STRUCTURE,STRUCTURE_ID,ACTION,FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,'
        'OBS_VALUE:Observation Value,UNIT_MULT:Unit Multiplier,OBS_STATUS:Observation Status,TITLE:Title\n')
ROWS = [('D: Daily', 'US: United States', '2003-12-31', '1'), ('D: Daily', 'US: United States', '2026-12-21', '3.875'),
        ('D: Daily', 'US: United States', '2026-12-18', '4'), ('D: Daily', 'US: United States', '', ''),
        ('M: Monthly', 'US: United States', '2026-11', '4'), ('D: Daily', 'GB: United Kingdom', '2026-12-21', '3.5')]
URL = 'https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.US?startPeriod=2004&format=csv'


def blob():
    text = HEAD + ''.join(f'dataflow,BIS:WS_CBPOL(1.0): Central bank policy rates,I,{f},{a},{t},{v},0: Units,A: Normal value,'
                          '"A title, with a comma\nand a line break"\n' for f, a, t, v in ROWS)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('WS_CBPOL_csv_flat.csv', text)
    return out.getvalue()


def key(url):
    return ('GET', url, '{}', 'null')


def test_every_bis_line_in_the_source_map_has_a_bulk_request():
    with (ROOT / 'countries' / 'source_map.csv').open(encoding='utf-8-sig', newline='') as f:
        urls = {r['url'] for r in csv.DictReader(f) if 'stats.bis.org' in r['url']}
    assert urls and all(bis_bulk.request(u) for u in urls)
    assert bis_bulk.request('https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.US?lastNObservations=2&format=csv') is None
    assert bis_bulk.request('https://example.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.US?format=csv') is None


def test_extract_gives_the_rows_the_key_asks_for_in_date_order():
    got = bis_bulk.extract(blob(), [('D.US', '2004'), ('.GB+FR', ''), ('D.JP', '')])
    assert set(got) == {('D.US', '2004'), ('.GB+FR', '')}
    assert got['D.US', '2004'].decode() == ('FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE,UNIT_MULT,OBS_STATUS\n'
                                            'D,US,2026-12-18,4,0,A\nD,US,2026-12-21,3.875,0,A\n')
    assert b'D,GB,2026-12-21,3.5' in got['.GB+FR', '']


def test_only_an_outage_is_answered_and_a_failed_bulk_file_changes_nothing():
    down = dict(http=503, url=URL, error='HTTP 503')
    other = 'https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.JP?startPeriod=2004&format=csv'
    refused = URL.replace('D.US', 'D.GB')
    asked = []
    def get(url):
        asked.append(url)
        return blob(), dict(http=200, url=url, fetch_utc='t')
    out = {key(URL): (b'', down), key(other): (b'', down), key(refused): (b'', dict(http=403, error='HTTP 403')),
           key('https://example.org/x'): (b'', dict(http=503, error='HTTP 503'))}
    bis_bulk.fill(out, get)
    assert asked == ['https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip']
    body, meta = out[key(URL)]
    assert b'2026-12-21,3.875' in body and meta['http'] == 200 and 'error' not in meta
    assert meta['previous_attempts'] == [down]
    assert out[key(other)][1]['error'] == 'HTTP 503' and out[key(refused)][1]['http'] == 403
    for bad in ((b'', dict(http=503, error='HTTP 503')), (b'not a zip', dict(http=200))):
        same = bis_bulk.fill({key(URL): (b'', down)}, lambda url: bad)
        assert same == {key(URL): (b'', down)}


def test_get_batches_uses_the_bulk_file_when_the_api_is_down(monkeypatch):
    monkeypatch.setattr(fetch_all, 'sleep', lambda s: None)
    def answer(k, raw=None):
        if k[1].startswith('https://data.bis.org/'):
            return blob(), dict(http=200, url=k[1], fetch_utc='t')
        return b'', dict(http=503, url=k[1], error='HTTP 503', fetch_utc='t')
    monkeypatch.setattr(fetch_all, 'request_body', answer)
    body, meta = fetch_all.get_batches([key(URL)], 2, None)[key(URL)]
    assert b'3.875' in body and not meta.get('error')
