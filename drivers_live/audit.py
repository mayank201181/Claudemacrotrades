"""Validate the public, derived-only Drivers document before git publication."""
import argparse
from datetime import date, datetime
from pathlib import Path

from hybrid.audit_output import bounded_list, check_string, fields, numeric, read_json, require


def spark(values, low=None, high=None):
    for value in bounded_list(values, 52):
        require(value is None or (numeric(value) and (low is None or value >= low)
                                  and (high is None or value <= high)), 'invalid derived sparkline')


def labels(values, limit):
    for label in bounded_list(values, limit):
        require(isinstance(label, str), 'invalid driver label')
        check_string(label)


def audit_rmb(doc):
    from . import rmb
    from .build import FX_NATIVE_FROM

    row = doc["rmb"]
    keys = ("as_of", "n", "next_close")
    fields(row, (*keys, "basis", "pct", "first", "last", "w1", "w4", "fix"), keys, ("w1", "w4", "fix"))

    def session(stamp):
        d = date.fromisoformat(stamp)
        require(d.isoformat() == stamp and d >= FX_NATIVE_FROM and rmb.joint_day(d),
                "invalid RMB session")
        return d

    day, n = session(row["as_of"]), row["n"]
    built = datetime.fromisoformat(doc["built_at"])
    require(row["next_close"] == rmb.expiry(day) and all(
        rmb.close(day) <= rmb.close(date.fromisoformat(doc["input_dates"][k])) <= built
        for k in rmb.PAIR), "RMB cut mismatch")
    require(type(n) is int and 0 <= n <= rmb.MAX_PRIOR, "bad RMB sample")
    if n < rmb.MIN_PRIOR:
        require(set(row) == set(keys), "RMB rank with insufficient history")
        return
    first, last = session(row["first"]), session(row["last"])
    require(first < last < day and (last-first).days + 1 >= n and numeric(row["pct"]) and 0 <= row["pct"] <= 100
            and numeric(row["basis"]) and abs(row["basis"]) < 120000, "bad RMB basis")
    for weeks in (1, 4):
        if f"w{weeks}" not in row:
            continue
        move = row[f"w{weeks}"]
        fields(move, "base cnh cny", ("base", "cnh", "cny"))
        require((day-session(move["base"])).days == 7*weeks
                and all(numeric(move[k]) and -100 < move[k] < 400 for k in ("cnh", "cny")), "bad RMB move")
    if row["fix"] is not None:
        fix = row["fix"]
        names = ("cnh", "cny", "cnh_change", "cny_change")
        fields(fix, ("d", "base", *names), ("d", "base", *names))
        require(fix["d"] == row["as_of"] and any(row.get(k, {}).get("base") == fix["base"] for k in ("w1", "w4"))
                and all(numeric(fix[k]) and abs(fix[k]) <= 240000 for k in names)
                and abs(fix["cnh"] - fix["cny"] - row["basis"]) <= .101, "bad RMB fixing comparison")


def audit(path):
    require(path.is_file() and not path.is_symlink(), 'expected drivers document')
    doc = read_json(path, 4_000_000)
    fields(doc, 'schema built_at as_of windows dollar targets failures input_dates rmb',
           ('schema', 'as_of', 'windows', 'dollar', 'targets', 'failures'), ('windows', 'dollar', 'targets', 'failures', 'input_dates', 'rmb'))
    require(doc['schema'] == 1, 'unknown Drivers schema')
    if 'input_dates' in doc:
        from .build import DRIVER_NAME, YAHOO
        inputs = doc['input_dates']
        fields(inputs, set(YAHOO) | set(DRIVER_NAME))
        for day in inputs.values():
            require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day,
                    'invalid Drivers input date')
    if doc.get('rmb') is not None:
        audit_rmb(doc)
    fields(doc['windows'], 'short long history_years')
    labels(doc['failures'], 120)
    dollar = doc['dollar']
    sections = ('rates', 'risk', 'sell_america', 'cftc', 'regime')
    fields(dollar, sections, ('rates', 'risk', 'regime'), sections)
    for row in bounded_list(dollar['rates'], 2):
        fields(row, 'ccy diff_bp as_of fit_to chg_1d chg_1w chg_1m pct_1y usd_1m rate_model_1m '
                    'corr120 pair source us_last other_last us_2y other_2y spread_pct_spark',
               ('ccy', 'as_of', 'spread_pct_spark'), ('spread_pct_spark',))
        spark(row['spread_pct_spark'], 0, 100)
    risk = dollar['risk']
    fields(risk, 'hedge20 hedge60 hedge60_pct5y hedge60_med5y to hinge20 hinge60 hinge20_pct5y hinge60_pct5y')
    if any(k.startswith('hinge') for k in risk):
        require({'hinge20', 'hinge60', 'hinge20_pct5y', 'hinge60_pct5y'} <= risk.keys(), 'partial haven statistic')
        day = risk.get('to')
        require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day and day <= doc['as_of'],
                'invalid haven date')
        for win in (20, 60):
            beta, pct = risk[f'hinge{win}'], risk[f'hinge{win}_pct5y']
            require((beta is None or numeric(beta)) and
                    (pct is None or (numeric(beta) and numeric(pct) and 0 <= pct <= 100)), 'invalid haven statistic')
    if dollar.get('sell_america') is not None:
        sell = dollar['sell_america']
        fields(sell, 'count20 dates pct5y avg5y to', ('dates',), ('dates',))
        for day in bounded_list(sell['dates'], 20):
            require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day, 'invalid event date')
    cftc = dollar.get('cftc', {})
    fields(cftc, ('am', 'lev'), required=('am', 'lev'), nested=('am', 'lev'))
    for group in cftc.values():
        if group is None:
            require(any(s.startswith('CFTC:') for s in doc['failures']), 'silent CFTC omission')
            continue
        fields(group, 'as_of usd_bn chg_1w chg_4w pct_3y spark fut', ('as_of', 'usd_bn', 'spark'), ('spark', 'fut'))
        if group.get('fut') is not None:
            fields(group['fut'], 'usd_bn pct_3y', ('usd_bn', 'pct_3y'))
        spark(group['spark'])
    fields(dollar['regime'], 'tag bits', ('bits',), ('bits',))
    labels(dollar['regime']['bits'], 12)
    for target in bounded_list(doc['targets'], 100):
        fields(target, 'key name group unit last_date moves drivers model tokyo freeze', ('key', 'drivers', 'moves'),
               ('moves', 'drivers', 'model', 'tokyo', 'freeze'))
        if 'freeze' in target:
            q = target['freeze']
            if 'reason' in q:
                fields(q, 'reason')
            else:
                fields(q, 'first base to parts fit residual delta largest largest_scaled', ('parts',), ('parts',))
                m = target['model']
                for part in bounded_list(q['parts'], 15):
                    fields(part, 'key beta contrib shift scaled')
                    require(all(numeric(part[k]) for k in ('beta', 'contrib', 'shift', 'scaled')), 'invalid frozen slope')
                require(q['first'] < m['fit_first'] < q['base'] < q['to'] == m['to']
                        and [p['key'] for p in q['parts']] == m['drivers'] and q['largest'] == max(q['parts'], key=lambda p: abs(p['shift']))['key']
                        and q['largest_scaled'] == max(q['parts'], key=lambda p: abs(p['scaled']))['key']
                        and abs(sum(p['contrib'] for p in q['parts']) - q['fit']) < .0001
                        and abs(m['act_1m'] - q['fit'] - q['residual']) < .00101
                        and abs(m['resid_1m'] - q['residual'] - q['delta']) < .0001, 'bad frozen comparison')
        if 'tokyo' in target:
            tokyo = target['tokyo']
            fields(tokyo, 'n first to start missing rows model reason', ('rows', 'n', 'missing'), ('rows', 'missing', 'model'))
            labels(tokyo['missing'], 15)
            for row in bounded_list(tokyo['rows'], 15):
                fields(row, 'key known later rank_known rank_later shift prior_first prior_start prior_last')
                require(tokyo['n'] == 60 and row['prior_first'] < tokyo['first'] <= tokyo['start'] <= tokyo['to']
                        and row['prior_first'] <= row['prior_start'] < tokyo['start']
                        and all(numeric(row[k]) and abs(row[k]) <= 1 for k in ('known','later'))
                        and row['prior_last'] < tokyo['to'] <= target['last_date']
                        and row['shift'] == row['rank_later'] - row['rank_known'], 'bad Tokyo comparison')
            if tokyo.get('model'):
                m = tokyo['model']
                fields(m, 'actual known later rank_change', ('actual', 'known', 'later', 'rank_change'), ('known', 'later', 'rank_change'))
                fields(m['rank_change'], 'USDJPY SPX SOX', ('USDJPY', 'SPX', 'SOX'))
                require(all(type(v) is int and abs(v) <= 2 for v in m['rank_change'].values()), 'bad contribution ranks')
                for cut in ('known', 'later'):
                    fields(m[cut], 'USDJPY SPX SOX residual')
                    require(len(m[cut]) == 4 and all(map(numeric, m[cut].values()))
                            and abs(sum(m[cut].values()) - m['actual']) < .0003, 'unlinked Tokyo comparison')
        fields(target['moves'], '1d 1w 1m 3m')
        for driver in bounded_list(target['drivers'], 100):
            fields(driver, 'key name unit corr20 corr60 corr60_1m_ago corr60_med5y corr60_pct5y strength_pct5y '
                           'beta60 driver_1w driver_1m spark last_common', ('spark',), ('spark',))
            spark(driver['spark'], -1, 1)
        model = target.get('model')
        if model is not None:
            fields(model, 'drivers r2_60 r2_pct5y r2_med5y act_1m fit_1m resid_1m sessions to parts r2_spark prior_fits fit_first',
                   ('drivers', 'parts', 'r2_spark'), ('drivers', 'parts', 'r2_spark', 'prior_fits'))
            labels(model['drivers'], 15)
            if 'fit_first' in model:
                first = model['fit_first']
                require(date.fromisoformat(first).isoformat() == first and first < model['to'], 'invalid Drivers fit base')
            fits = model.get('prior_fits', {})
            require(isinstance(fits, dict) and len(fits) <= 5, 'invalid Drivers fit count')
            for day, slopes in fits.items():
                require(date.fromisoformat(day).isoformat() == day and day < model['to'], 'invalid Drivers fit date')
                require(len(bounded_list(slopes, 15)) == len(model['drivers']) and all(map(numeric, slopes)),
                        'invalid Drivers slope vector')
            for part in bounded_list(model['parts'], 15):
                fields(part, 'key name unit driver_move beta contrib')
            spark(model['r2_spark'], 0, 1)
    return len(doc['targets'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('document', type=Path)
    print(f"Audited {audit(parser.parse_args().document)} driver targets")
