"""G5-10/13 public aggregate checks. No vendor reports, private tapes or invented prints."""
import argparse
import csv
from datetime import date, timedelta
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

from hybrid.dtcc_weekly import S3_BASE
from vol import audit, dtcc, engine
from vol.print_mix import PrintMix, summary


def check_seed():
    # These Hybrid aggregates are single-expiry completed-hour inputs. The
    # older containing-hour samples are deliberately ineligible for this check.
    rows = []
    with Path('hybrid/dtcc_seed.csv').open() as f:
        for r in csv.DictReader(f):
            if r['timing'] != 'completed_hour':
                continue
            n, spot = int(r['n']), int(r['spot_fallback'])
            days = (date.fromisoformat(r['expiry']) - date.fromisoformat(r['date'])).days
            q = summary(dict(date=r['date'], n=n, dte_median=days, n_forward=n-spot,
                             expiry_min=r['expiry'], expiry_max=r['expiry']), [r['date']], float(r['mad'])*100)
            audit.check_mix(q, dtcc.BY_DTE[days], r['date'])
            assert abs(q['forward_share'] + spot/n - 1) <= 1e-8
            assert abs(q['mad']/100 - float(r['mad'])) <= 1e-10
            assert q['dates'] == [r['date']] and q['dte'] == days
            rows.append(q)
    assert rows
    print('G5-10 completed-hour single-expiry aggregates', len(rows), rows[0]['date'], 'to', rows[-1]['date'],
          'calendar DTE', sorted({q['dte'] for q in rows}), 'prints', sum(q['n'] for q in rows))


def check_public(index, root, empty):
    routes = dtcc.configure()
    cut = index['as_of']
    book = PrintMix(empty, [], cut, str(date.fromisoformat(cut)+timedelta(days=1)), routes)
    unsupported, stamps, stale = set(), [], 0
    pairs = 0
    for row in index['universe']:
        if row['asset_class'] != 'fx':
            continue
        pairs += 1
        symbol = row['symbol']
        asset = json.loads((root/'assets'/f'{symbol}.json').read_bytes())
        assert asset['as_of'] == cut and asset['build_id'] == index['build_id']
        for tenor, t in asset['tenors'].items():
            iv, cur = t['iv_info'], t['current']
            x = book.cell(symbol, int(tenor), iv, cur, row['stale'])
            if x['state'] == 'unsupported':
                unsupported.add(symbol)
                assert not iv['date'] and cur['iv'] is None and x == {'state':'unsupported'}
                continue
            # Public releases cannot establish zero trades or support a weekly
            # move. Apply the same rule if restoring a build without its tape.
            assert x['state']=='unverified' and x['move'] is None and x['n'] is None
            stamp = iv['date']
            if stamp:
                assert stamp == row['dtcc_last_print'][tenor] and iv['provider']==dtcc.SOURCE
                assert date.fromisoformat(iv['available_date']) == date.fromisoformat(stamp)+timedelta(days=1)
                assert 0 <= iv['n_forward'] <= iv['n'] and iv['n'] >= 3
                aged = (date.fromisoformat(cut)-date.fromisoformat(stamp)).days > engine.MAX_IV_DAYS
                assert x['stale'] == (aged or iv['status']=='carried') and (not aged or cur['iv'] is None)
                stamps.append(stamp)
                stale += int(aged)
    assert unsupported == set('EURDKK EURPLN USDCZK USDDKK USDILS USDPLN'.split())
    print('G5-13', cut, pairs, 'pairs, unsupported', sorted(unsupported))
    print('G5-10/13 last marks', len(stamps), min(stamps), 'to', max(stamps), 'over seven days old', stale)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', action='store_true', help='Also check public report availability with HEAD only')
    base = Path(os.environ['C07_CACHE'])/'vol'
    idx = json.loads((base/'vol.json').read_bytes())
    check_seed()
    with TemporaryDirectory() as tmp:
        check_public(idx, base, Path(tmp))
    if parser.parse_args().probe:
        stamp = idx['dtcc']['last_report']
        for name, prefix in [('PPD',dtcc.BASE),('S3',S3_BASE)]:
            try:
                with urlopen(Request(prefix+dtcc.raw_name(stamp),method='HEAD'),timeout=12) as reply:
                    print(name, stamp, reply.status)
            except OSError as exc:
                print(name, stamp, exc)
