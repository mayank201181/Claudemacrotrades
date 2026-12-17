"""Public data only. Run from the repo root with the countries-data directory and optionally --live."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('public', type=Path)
parser.add_argument('--live', action='store_true', help='Check official sites over HTTPS')
args = parser.parse_args()
snap = json.loads((args.public / 'snapshot.json').read_bytes())
series = snap['series']
rows = feeds.read_map()

if args.live:
    uk = [r for r in rows if r['module'] == 'detail_boe_survey']
    today = datetime.now(ZoneInfo('Asia/Singapore')).date().isoformat()
    checked, _ = feeds.refresh(uk, snap, today, 2, None, feeds.utc())
    for r in uk:
        key = r['country'] + '/' + r['indicator']
        actual = checked['series'][key]
        assert actual['state'] == 'ok', actual.get('error')
        assert actual['survey']['published'] <= today and actual['survey']['link'] == actual['source_url']
        if actual['observation_date'] == series[key]['observation_date']:
            assert abs(series[key]['value'] - actual['value']) < 1e-6
    print('G4-25', len(uk), 'survey definitions verified', actual['survey'])
