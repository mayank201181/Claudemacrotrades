"""Input QA only. Check sample joins without changing any observation or window."""
import pandas as pd
from shared import TABLES
from i1_inputs import oil


def main():
    series = oil()
    rows = []
    for left, right in [('early','CO1'), ('CO1','BZ')]:
        a, b = series[left].dropna(), series[right].dropna()
        joint = a.index.intersection(b.index)
        ends = pd.DataFrame({k: s.index.to_series().groupby(s.index.to_period('M')).max()
                             for k, s in [(left, a), (right, b)]})
        # Only compare adjacent months whose two last prints have identical
        # dates in both files. Never span a mismatch or a missing quote.
        same = ends.loc[ends[left] == ends[right], left].dropna()
        x, y = same.map(a), same.map(b)
        prior = (same.index-1).isin(same.index)
        disagreements = (x <= .95*x.shift()) != (y <= .95*y.shift())
        assert not (disagreements & prior).any()
        rows.append(dict(source=left, check=right, first_common=joint[0], last_common=joint[-1],
                         common_days=len(joint), equal_closes=a[joint].eq(b[joint]).sum(),
                         same_date_ends=len(x), equal_ends=x.eq(y).sum(), adjacent_pairs=prior.sum(),
                         trigger_disagreements=(disagreements & prior).sum()))
    pd.DataFrame(rows).to_csv(TABLES/'i1_oil_audit.csv',index=False,date_format='%Y-%m-%d')


if __name__ == '__main__':
    main()
