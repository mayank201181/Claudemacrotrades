"""Separate macro state dates from the actual close of each daily input."""
import numpy as np
import pandas as pd
import pytest

from analogs import macro


@pytest.mark.parametrize('previous_state', [False, True])
def test_daily_input_preserves_actual_observation_without_redating_state(previous_state):
    rng = np.random.default_rng(20261216)
    day = pd.to_datetime(str(20261216))
    d = pd.bdate_range(end=day-pd.Timedelta(days=1), periods=4800)
    x = pd.Series(np.exp(rng.normal(size=len(d))), index=d)
    # Distinct H.15 publication dates must not inherit the market series tail.
    feeds = {'DXY': x, 'WTI': x, 'US2Y10Y': x}
    h15 = {'CP': x.iloc[:-1], 'TIPS': x.iloc[:-2]}
    states, prices = macro._features(feeds, {'H15': h15}, day)
    for block in macro.BROAD:
        for name in block:
            if name not in states:
                states[name] = rng.normal(size=len(states))
    if previous_state:
        states.loc[day.to_period('M'), 'CPI'] = np.nan
    pages = {p['id']: p for p in macro._panel(states, prices, day, macro.BROAD)}
    anchor = day.to_period('M') - int(previous_state)
    for field, source in {'DXY': x, 'Oil': x, '2s10s': x, **h15}.items():
        line = pages['macro-broad-input-'+field]['lines'][0]
        assert line['observation'] == str(source.loc[str(anchor)].index[-1].date())
        assert line['end'] == line['dates'][line['zero']] == str(min(day, anchor.to_timestamp('M')).date())
