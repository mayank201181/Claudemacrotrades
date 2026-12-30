"""Allow only bounded derived map points, with one disposition per FX pair."""
from datetime import date
import re

from hybrid.audit_output import INDEX_LIMIT, bounded_list, numeric, read_json, require
from . import maps
from .audit import exact_keys, valid_date


def axis(a, stamp, *, flat=False):
    exact_keys(a, ('value', 'p', 'n', 'first'))
    valid_date(a['first'])
    require(numeric(a['value']) and numeric(a['p']) and 0 <= a['p'] <= 100 and
            type(a['n']) is int and 1 <= a['n'] <= 732 and a['first'] and
            (a['first'] <= stamp if flat else a['first'] < stamp), 'invalid map history')


def reading(row, stamp):
    for k in ('x', 'y'):
        axis(row[k], stamp)
    x, y = row['x'], row['y']
    require((x['first'], x['n']) == (y['first'], y['n']), 'unmatched map axes')
    scored = maps.score(x['p'], y['p'])
    require(row['score'] == scored['score'] and row.get('watch', scored['watch']) == scored['watch'],
            'invalid watch or score')


def point(row, kind, terms, index, symbols, five_day):
    keys = 'pair date age watch score flags carry basis inputs x y extra'.split()
    exact_keys(row, keys + (['comparison'] if 'comparison' in row else []))
    stamp = row['date']
    valid_date(stamp)
    age = (date.fromisoformat(index['as_of']) - date.fromisoformat(stamp)).days
    require(age >= 0 and row['age'] == age and type(row['carry']) is bool and
            row['basis'] in ('mixed', 'forward'), 'invalid map mark')
    reading(row, stamp)
    if 'comparison' in row:
        exact_keys(row['comparison'], ('x', 'y', 'score'))
        reading(row['comparison'], stamp)
    for flag in bounded_list(row['flags'], 12):
        require(isinstance(flag, str) and re.fullmatch(r'[A-Za-z0-9 -]{1,60}', flag), 'invalid quality flag')
    inputs = bounded_list(row['inputs'], 3)
    expected = terms * 3 if kind == 'correlation' else terms
    require([v['tenor'] for v in inputs] == [maps.LABEL[t] for t in expected] and
            inputs[0]['symbol'] == row['pair'], 'wrong leg list')
    fields = 'symbol tenor iv n forward pool'.split()
    if five_day:
        fields += 'days first last prints last_iv'.split()
        window = maps.fx_window(stamp)
    for leg in inputs:
        exact_keys(leg, fields)
        require(leg['symbol'] in symbols and numeric(leg['iv']) and 0 < leg['iv'] < 2000 and
                type(leg['n']) is int and type(leg['forward']) is int and leg['n'] >= 3 and
                0 <= leg['forward'] <= leg['n'] and leg['pool'] in (1, 3, 5), 'invalid map input')
        if five_day:
            n, first, last = leg['days'], leg['first'], leg['last']
            require(type(n) is int and 3 <= n <= 5 and first in window and last in window and
                    window.index(last) - window.index(first) + 1 >= n and leg['pool'] == 1 and
                    type(leg['prints']) is int and leg['prints'] >= leg['n'] + 3*(n-1) and
                    numeric(leg['last_iv']) and 0 < leg['last_iv'] < 2000 and
                    (row['basis'] != 'forward' or leg['n'] == leg['forward']), 'invalid map window')
    if five_day:
        require(any(leg['last'] == stamp for leg in inputs), 'no fresh map input')
    extra = row['extra']
    if kind == 'gamma':
        exact_keys(extra, 'premium range high_date low_date high_out low_out flat'.split())
        for k in ('range', 'premium'):
            require(numeric(extra[k]) and extra[k] > 0, 'invalid gamma ratio')
        for k in ('high', 'low'):
            start, end = extra[k + '_date'], extra[k + '_out']
            valid_date(start)
            valid_date(end)
            require(start <= stamp < end, 'invalid range exit dates')
        if extra['flat'] is not None:
            axis(extra['flat'], stamp, flat=True)
    elif kind == 'correlation':
        exact_keys(extra, ['realised'])
        require(numeric(extra['realised']) and abs(extra['realised']) <= 1 and
                abs(row['x']['value']) <= 1, 'invalid correlation')
    elif kind == 'spread':
        exact_keys(extra, ['rv'])
        require(numeric(extra['rv']) and extra['rv'] >= 0, 'invalid realised vol')
    else:
        exact_keys(extra, [])


def report(path, index):
    five_day = path.name == 'maps5.json'
    # Allow for per-leg windows and mixed comparisons across a full FX universe.
    doc = read_json(path, 4_000_000 if five_day else INDEX_LIMIT)
    exact_keys(doc, 'v as_of build_id preview maps'.split())
    require(doc['v'] == 1 and doc['preview'] is False and doc['as_of'] == index['as_of']
            and doc['build_id'] == index['build_id'], 'wrong map generation')
    symbols = {r['symbol'] for r in index['universe'] if r['asset_class'] == 'fx'}
    exact_keys(doc['maps'], maps.SPECS)
    for kind, specs in maps.SPECS.items():
        expected = {s for s in symbols if kind != 'correlation' or 'USD' not in s}
        exact_keys(doc['maps'][kind], specs)
        for term, looks in doc['maps'][kind].items():
            exact_keys(looks, maps.LOOKS)
            for group in looks.values():
                exact_keys(group, ('rows', 'missing'))
                rows, missing = (bounded_list(group[k], len(expected)) for k in ('rows', 'missing'))
                require(len(rows) + len(missing) == len(expected) and
                        {r['pair'] for r in rows + missing} == expected, 'incomplete map')
                for item in missing:
                    exact_keys(item, ('pair', 'reason'))
                    require(isinstance(item['reason'], str) and
                            re.fullmatch(r'[A-Za-z0-9 −·-]{1,100}', item['reason']), 'invalid exclusion')
                for row in rows:
                    point(row, kind, specs[term], index, symbols, five_day)
                require(rows == sorted(rows, key=maps.order), 'wrong map order')
    return doc
