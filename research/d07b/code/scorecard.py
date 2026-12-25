"""Derive the six primary scorecards in verdicts.md from the frozen event studies."""
from family import PRIMARY, read

EARLY = {'i03': '1975–99 proxy', 'i05': '2002–10 proxy', 'i06': '1990–2010'}
NAMES = {'i01': 'Short EURGBP', 'i02': 'Short DXY to +10', 'i03': 'Long gold',
         'i04': 'Long KOSPI to +60', 'i05': 'Long nearby WTI', 'i06': 'Long TAIEX to +20'}


def percent(value, places=2):
    return f'{value:+.{places}f}%'.replace('-', '−')


def scorecard(item):
    key = PRIMARY[item]
    df = read(item, 'summary').query('variant == @key').set_index('sample')
    drops = read(item, 'robustness').query(
        "variant == @key and split == 'drop_best'").set_index('sample')['mean']
    rows = [f'| {NAMES[item]} | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for sample, label in [('pre', EARLY.get(item)), ('is', 'In sample'), ('holdout', '**Holdout**')]:
        r = df.loc[sample]
        if not r.n:
            assert sample == 'pre' and label is None
            continue
        places = 3 if item in ('i01', 'i02') else 2
        sign_t = f'{r.t:.2f}'.replace('-', '−')
        rows.append(f'| {label} | {r.hits}/{r.n} | {r.hit_pct:.1f}% | {percent(r["median"], places)} '
                    f'| {percent(r["mean"], places)} | {sign_t} | {percent(drops[sample], places)} '
                    f'| {r.matched_rank:.1f} / {r.shuffle_rank:.1f} |')
    return '\n'.join(rows)


if __name__ == '__main__':
    for k in PRIMARY:
        print(scorecard(k), end='\n\n')
