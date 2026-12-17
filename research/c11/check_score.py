"""Independent seeded arithmetic and look-ahead check. Run python -m research.c11.check_score."""
from collections import Counter
import datetime as dt
import random
import statistics as st

from attention.score import score


def check(rng):
    n = rng.randrange(50, 310)
    ticks = [dt.date(2019, 1, 1) + dt.timedelta(days=i) for i in range(n+1)]
    val = rng.randrange(-200, 200)/10
    xs = [None if rng.random() < .04 else rng.randrange(-100, 100)/10 for _ in range(n)]
    values = [v for v in xs if v is not None]
    lags = rng.choice(((5, 21), (1, 4), (None, 1), (None, None)))
    gap = rng.randrange(40)
    today = ticks[-1] + dt.timedelta(days=gap)
    age = sum((ticks[-1] + dt.timedelta(days=i)).weekday() < 5 for i in range(1, gap+1))
    history = list(zip(ticks[:-1], xs))
    args = dict(tab="t", label="v", item_id="x", obs_date=ticks[-1], as_of=today, lags=lags)
    row = score(val, history, **args)
    assert row and row["age"] == age and row["stale"] == (age > 0)
    future = ticks[-1] + dt.timedelta(days=1)
    assert score(val, history, **dict(args, as_of=ticks[-2])) is None
    order = history + [(future, 1e5), (ticks[-1], -1e4)]
    rng.shuffle(order)
    assert score(val, order, **args) == row
    pct = 100*sum((x < val) + .5*(x == val) for x in values)/len(values)
    center = st.median(values)
    mad = st.median(abs(x-center) for x in values)
    z = (val-center)/(1.4826*mad)
    plain = (val-st.mean(values))/st.stdev(values)
    assert abs(pct-row["pctl"]) <= .0050000001
    assert abs(z-row["z"]) <= .00050001
    assert abs(plain-row["x"]["z_plain"]) <= .00050001
    for lag, field in zip(lags, ("chg_1w_sd", "chg_1m_sd")):
        if lag is None or xs[-lag] is None:
            assert row[field] is None
        else:
            changes = [b-a for a, b in zip(xs, xs[lag:]) if a is not None and b is not None]
            assert abs((val-xs[-lag])/st.stdev(changes) - row[field]) <= .00050001
    assert 0 <= row["score"] <= 100
    return row["signal"]


if __name__ == "__main__":
    rng = random.Random(20261217)
    print(Counter(check(rng) for _ in range(2048)))
