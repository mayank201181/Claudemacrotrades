"""Map predeclared checks to grades. No scope is chosen by performance."""
import numpy as np
import pandas as pd
from shared import TABLES


def load(name):
    return pd.read_csv(TABLES / (name + '.csv'))


def grade(differences, matched, p_search, q):
    # Each usable external check has weight one, regardless of its sample size.
    data = np.asarray(differences, dtype=float)
    observed = data[np.isfinite(data)]
    n = len(observed)
    positive, negative = int((observed > 0).sum()), int((observed < 0).sum())
    if negative > n/2:
        verdict = 'D'
    elif positive <= n/2:
        verdict = 'C'
    elif matched > 0 and p_search < .05 and q <= .10:
        verdict = 'A'
    else:
        verdict = 'B'
    return dict(fresh_checks=n, agree=positive, reverse=negative, flat=n-positive-negative,
                matched_gap_pp=matched, p_search=p_search, bh_q=q, grade=verdict)


def run():
    india = load('i1_fresh').set_index('sample')
    rates = load('i2_comparisons').set_index('scope')
    fx = load('i3_fresh').query("measure == 'timed_pct'").set_index('sample')
    votes = []
    for name in ['Sensex before 2002', 'Nifty excluding January', 'Five importers, year-weighted']:
        row = india.loc[name]
        votes.append([1, name, row.n_signal, row.n_all, row.excess_pp])
    # The long ZN tape has a bar ending at the 09:45 flash release.
    # Use cash for services and the mirror, ZN for pre-2019 and for flash.
    for name in ['Manufacturing pre-2019 ZN', 'Services cash since 2019',
                 'Flash manufacturing ZN, separate', 'Mirror manufacturing']:
        row = rates.loc[name]
        votes.append([2, name, row.signal_n, row.ordinary_n, 100*(row.signal_rate-row.ordinary_rate)])
    # The direct Korean deficit comparison has precedence. Use exports only if
    # no timed comparison of deficits with ordinary observations exists.
    kr = 'KR balance' if np.isfinite(fx.loc['KR balance', 'difference']) else 'KR exports'
    for name in [kr, 'ID balance']:
        row = fx.loc[name]
        votes.append([3, name, row.miss_n, row.ordinary_n, row.difference])
    book = pd.DataFrame(votes, columns=['item', 'check', 'signal_n', 'benchmark_n', 'gap_pp'])
    book.to_csv(TABLES/'fresh_votes.csv', index=False, float_format='%.10g')

    oil = load('i1_matches')
    us = load('i2_matched')
    thai = load('i3_controls')
    gaps = {
        1: oil.loc[oil.within_one_sd, 'excess_down_pp'].mean(),
        2: 100*((us.loc[us.matched, 'miss_bp60'] < 0).mean() -
                (us.loc[us.matched, 'ordinary_bp60'] < 0).mean()),
        3: thai.loc[(thai.measure == 'spot_d1') & (thai['sample'] == 'matched on RV20'),
                    'difference'].item(),
    }
    records = []
    for row in load('chance').itertuples():
        scores = grade(book.loc[book.item == row.item, 'gap_pp'], gaps[row.item],
                       row.p_search, row.bh_q)
        records.append(dict(item=row.item, **scores))
    frame = pd.DataFrame(records)
    frame.to_csv(TABLES/'grades.csv', index=False, float_format='%.10g')
    print(book.to_string(index=False))
    print(frame.to_string(index=False))


if __name__ == '__main__':
    run()
