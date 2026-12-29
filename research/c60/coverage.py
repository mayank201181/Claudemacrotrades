"""Inspect one exported vol-data tree. No interpolation or carried quotes."""
import argparse
import base64
import csv
from datetime import date, timedelta
import gzip
import json
from pathlib import Path

LABELS = dict(zip((5, 10, 21, 42, 63, 126, 252, 504), '1W 2W 1M 2M 3M 6M 1Y 2Y'.split()))


def load(root):
    index = json.loads((root / 'vol.json').read_bytes())
    assets = {}
    for m in index['universe']:
        if m['asset_class'] == 'fx':
            s = m['symbol']
            a = json.loads((root / 'assets' / (s + '.json')).read_bytes())
            if (a['build_id'], a['as_of'], a['symbol']) != (index['build_id'], index['as_of'], s):
                raise ValueError('Mixed editions')
            a['dtcc_samples'] = m.get('dtcc_samples', {})
            assets[s] = a
    return index, assets


def inventory(assets):
    for symbol, a in sorted(assets.items()):
        for t, label in LABELS.items():
            cell = a['tenors'].get(str(t), {})
            info = cell.get('iv_info') or {}
            stamp = info.get('date')
            # Vol cuts IV ranks at the mark when current, otherwise at edition.
            # Its counter is strictly prior, so restore the boundary observation.
            current = cell.get('current', {}).get('iv_date')
            cut = current or a['as_of']
            def count(years):
                return cell['percentiles']['iv'][years]['n'] + int(stamp == cut) if cell else 0
            def edition(years):
                if not cell:
                    return 0
                boundary = date.fromisoformat(a['as_of'])
                boundary = boundary.replace(year=boundary.year-int(years[0])).isoformat()
                window = cell['percentiles']['iv'][years]
                if not window['first'] or window['first'] >= boundary:
                    return count(years)
                # The public counter can include an unknown number of additional
                # dates before the edition boundary. Never guess that number.
                if window['last'] < boundary:
                    return int(stamp >= boundary)
                if (date.fromisoformat(boundary)-date.fromisoformat(window['first'])).days == 1:
                    return count(years)-1
                return None
            n, f = info.get('n'), info.get('n_forward')
            yield dict(pair=symbol, tenor=label, first=info.get('history_start'), last=stamp,
                       days_1Y=edition('1Y'), days_2Y=edition('2Y'),
                       engine_cut=cut, engine_1Y=count('1Y'), engine_2Y=count('2Y'),
                       prints=n, age_days=(date.fromisoformat(a['as_of'])-date.fromisoformat(stamp)).days if stamp else None,
                       forward_prints=f, forward_share=round(f/n, 6) if n and f is not None else None,
                       spot_share=round(1-f/n, 6) if n and f is not None else None,
                       pool_sessions=info.get('pool_sessions'), status=info.get('status', 'no bucket'))


def observations(assets):
    """Recover only dated IVs from public month-end charts and window endpoints."""
    book = {}
    for s, a in assets.items():
        def add(t, stamp, iv, info=None):
            if not stamp or iv is None or stamp > a['as_of']:
                return
            key = (s, int(t), stamp)
            latest = a['tenors'][str(t)]['iv_info']
            ref = a['dtcc_samples'].get(str(t), {}).get('reference')
            if stamp == latest['date']:
                info = latest
            elif ref and stamp == ref['date']:
                # Only accept an integer print count reproducing the published share.
                n = ref['n']
                f = round(ref['forward_share'] * n)
                if round(f/n, 8) == ref['forward_share']:
                    info = dict(n=n, n_forward=f, pool_sessions=1 if len(ref['dates']) == 1 else None)
            if key in book and book[key]['iv'] != iv:
                raise ValueError('Conflicting public observations')
            book[key] = dict(symbol=s, tenor=int(t), date=stamp, iv=iv,
                             available_date=(date.fromisoformat(stamp)+timedelta(days=1)).isoformat(),
                             n=(info or {}).get('n'), n_forward=(info or {}).get('n_forward'),
                             pool_sessions=(info or {}).get('pool_sessions'))
        chart = json.loads(gzip.decompress(base64.b64decode(a['chart']['data'])))
        for t, _, _, _, _, _, iv, d in chart:
            if d is not None:
                add(t, (date(1970, 1, 1)+timedelta(days=d)).isoformat(), iv)
        for t, cell in a['tenors'].items():
            for key in ('current', 'provisional'):
                r = cell.get(key) or {}
                # Only the historical entry, never a provisional market reading.
                add(t, r.get('entry_iv_date'), r.get('entry_iv'))
            r = cell['current']
            add(t, r.get('iv_date'), r.get('iv'), cell['iv_info'])
    return list(book.values())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    index, assets = load(args.root)
    rows = list(inventory(assets))
    with Path(__file__).with_suffix('.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(index['as_of'], len(assets), len(rows), len(observations(assets)))
