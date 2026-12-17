"""Public G5-11/12 replay. Uses C07_CACHE and public Treasury/Yahoo data in memory only."""
import csv
from datetime import date, timedelta
import json
import math
import os
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import numpy as np
from scipy.special import erfc
from scipy.stats import false_discovery_control

from hybrid import audit_dependence, corr_shift, evolving, market_sources, mechanical, transport

SEED = 20261217


def block_stress(changes, size, draws=499):
    """Resample complete joint return vectors under a pooled stationary null, never individual legs."""
    panel = np.asarray(changes)
    assert len(panel) >= 270 and 270 % size == 0 and np.isfinite(panel).all()
    rng = np.random.default_rng(SEED)
    offsets = rng.integers(len(panel) - size + 1, size=(draws, 270 // size))
    indices = (offsets[:, :, None] + np.arange(size)).reshape(draws, 270)
    left, right = np.triu_indices(panel.shape[1], k=1)
    def transforms(sample):
        rho = np.corrcoef(sample.T)[left, right]
        return np.arctanh(np.clip(rho, -.999999, .999999))
    tests = []
    for ix in indices:
        z = (transforms(panel[ix[-20:]]) - transforms(panel[ix[:-20]])) / math.sqrt(1/17 + 1/247)
        # Constant draw loses its test, not its place in the multiplicity denominator.
        tests.append(np.nan_to_num(erfc(abs(z) / math.sqrt(2)), nan=1.0))
    counts = [(np.array(tests) < .05).sum(axis=1)]
    for method in ('bh', 'by'):
        counts.append((false_discovery_control(tests, axis=1, method=method) < .05).sum(axis=1))
    return np.column_stack(counts)


def load(cut):
    values = {s: {} for s in ('US2Y', 'US5Y', 'US10Y', 'US30Y')}
    url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml'
           '?data=daily_treasury_yield_curve&field_tdr_date_value=')
    start = cut - timedelta(days=825)
    for year in range(start.year, cut.year + 1):
        root = ElementTree.fromstring(transport.get_bytes(url + str(year)))
        for node in root.findall('.//{*}properties'):
            row = {c.tag.split('}')[-1]: c.text for c in node}
            day = row['NEW_DATE'][:10]
            for sym in values:
                level = row.get('BC_' + sym[2:-1] + 'YEAR')
                if level and start.isoformat() <= day <= cut.isoformat():
                    values[sym][day] = float(level)
    for sym in ('SPX', 'NDX', 'ASX200', 'DAX', 'MOVE'):
        source, _ = market_sources._yahoo(market_sources.INDEX[sym][1], start, cut)
        values[sym] = {d: x for d, x in source.items() if start.isoformat() <= d <= cut.isoformat()}
    return values


def check_lags(scan, r, moves, stop):
    from scripts.freshness import _sessions, VENUE
    a, b = r['a'], r['b']
    dates = sorted(i for i in moves[a].keys() & moves[b].keys() if i[1]<=stop)[-270:]
    assert [scan['calendar'][i] for i in r['intervals']] == [
        [evolving.scanner._iso(int(d)) for d in pair] for pair in dates]
    for sample, suffix in ((dates[-20:], '20'), (dates[:-20], '250')):
        x, y = (np.array([moves[s][i] for i in sample]) for s in (a, b))
        assert round(np.corrcoef(x, y)[0, 1], 4) == r['r'+suffix]
        # Build each leg's session calendar independently. Break a lag on
        # either side of a missing open session, including a gap in both tapes.
        def expected(sym):
            first = date.fromisoformat(evolving.scanner._iso(int(sample[0][0])))
            last = date.fromisoformat(evolving.scanner._iso(int(sample[-1][1])))
            cal = 'XSIF' if sym.startswith('US') else VENUE[sym]
            return {evolving._day(d) for y in range(first.year,last.year+1) for d in _sessions(cal,y)}
        open_days = expected(a) | expected(b)
        gaps = [k for k,(start,end) in enumerate(sample) if not open_days.isdisjoint(range(start+1,end))]
        assert gaps == r['lag'+suffix]['gaps']
        j = [i for i in range(1, len(sample)) if sample[i-1][1] == sample[i][0] and i not in gaps and i-1 not in gaps]
        assert len(j) == r['lag'+suffix]['n']
        for key, left, right in [('same',x[j],y[j]), ('a_leads',x[np.array(j)-1],y[j]),
                                 ('b_leads',x[j],y[np.array(j)-1])]:
            rho = round(np.corrcoef(left, right)[0, 1], 4) if len(j) >= 8 else None
            assert rho == r['lag'+suffix][key]


def main():
    root = Path(os.environ['C07_CACHE']) / 'hybrid'
    index = json.loads((root/'hybrid.json').read_bytes())
    cut = date.fromisoformat(index['as_of'])
    catalog = {r['symbol']: r for r in index['universe']}
    shared = mechanical.shared_components(catalog)
    with open('hybrid/original_catalog.csv') as f:
        legs = {r['id']: {r['leg1'], r['leg2']} for r in csv.DictReader(f) if r['compute_method'] == 'spread'}
    overlaps = {}
    for folder in ('ranks', 'attention'):
        seen = []
        for path in sorted((root/'evolving'/folder).glob('*.json')):
            doc = json.loads(path.read_bytes())
            assert doc['build_id'] == index['build_id']
            rows = doc['rows'] if folder == 'attention' else sum(doc['unrelated'].values(), [])
            for r in rows:
                a, b = r['a'], r['b']
                common = legs.get(a, {a}) & legs.get(b, {b})
                assert sorted(common) == shared.get(mechanical.key(a, b), [])
                seen.append(bool(common))
        overlaps[folder] = [sum(seen), len(seen)]
    print('G5-12', cut, 'shared / retained unrelated rows', overlaps, flush=True)

    raw = load(cut)
    print('Endpoints', {k:max(v, default=None) for k,v in raw.items()})
    books, moves = {}, {}
    for sym, levels in raw.items():
        labels = sorted(levels)
        days = np.array([evolving._day(d) for d in labels])
        x = np.array([levels[d] for d in labels])
        rate = sym.startswith('US')
        books[sym] = (days, x, rate, None, None, np.zeros(len(days)))
        changes = np.diff(np.rint(x*100)) if rate else np.diff(x)/x[:-1]
        moves[sym] = dict(zip(zip(days[:-1], days[1:]), changes))
    with patch.dict(evolving.CTX, assets=books, meta=catalog, as_of=str(cut), endday=evolving._day(cut)):
        scan = json.loads(json.dumps(corr_shift.build(index['related']['pairs']), allow_nan=False))
    audit_dependence.corr_shift_doc(scan, set(books))
    published = json.loads((root/'evolving/corr_shift.json').read_bytes())
    assert published['build_id'] == index['build_id']
    old = {(r['a'], r['b']): r for r in published['all']}
    checked = matched = 0
    for r in scan['all']:
        a, b = r['a'], r['b']
        check_lags(scan, r, moves, evolving._day(cut))
        if (a, b) in old:
            checked += 1
            differs = [k for k in ('r20', 'r250', 'p', 'end') if old[a, b][k] != r[k]]
            if differs:
                print('Fresh vs branch differ', a, b, differs,
                      'max |Δρ|', round(max(abs(old[a,b][k]-r[k]) for k in ('r20','r250')), 6))
            matched += not differs
    assert scan['pairs'] and matched
    common = sorted(set.intersection(*(set(m) for m in moves.values())))
    # Explicitly truncate to a common endpoint for the cross-venue lag check.
    # Never restore an overdue pair to the more recent production family.
    stop = int(common[-1][1])
    cut2 = evolving.scanner._iso(stop)
    venues = {}
    for sym in ('ASX200', 'DAX', 'SPX'):
        days, x, rate, _, _, gaps = books[sym]
        keep = days <= stop
        venues[sym] = (days[keep], x[keep], rate, None, None, gaps[keep])
    with patch.dict(evolving.CTX, assets=venues, meta=catalog, as_of=cut2, endday=stop):
        earlier = corr_shift.build(index['related']['pairs'])
    assert earlier['pairs']==3
    for r in earlier['all']:
        check_lags(earlier, r, moves, stop)
    print('G5-11 ASX200, DAX and SPX, three timing conventions checked on both windows through', cut2)
    panel = [[m[d] for m in moves.values()] for d in common]
    print('G5-11', cut, scan['pairs'], 'reconstructed pairs, same published top rows', matched, '/', checked)
    print('Synchronous null sensitivity only, common dates', len(common), 'seed', SEED)
    print('Panel pair count', math.comb(len(moves), 2), 'through', evolving.scanner._iso(int(common[-1][-1])))
    for size in (1, 5, 10):
        counts = block_stress(panel, size)
        print(size, 'sessions/block, draws with ≥1 nominal/BH/BY below 5%', (counts > 0).sum(axis=0), '/', len(counts))


if __name__ == '__main__':
    main()
