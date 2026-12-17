"""Require conservative handling of missing history in the Philadelphia survey diagnostic."""

from decimal import Decimal
import random

from audit_release import survey_history
from survey_history import bb4, prior_states, update
from survey_vintages import confirmed


def test_minimum_phase_and_cycle_and_repeated_direction():
    # Three months since the last opposite or fourteen since the last
    # same-side turn must block the candidate. At both limits it qualifies.
    _, possible = update({(1, 3, 15), (1, 4, 14), (-1, 15, 15)}, -1)
    assert possible == {0}
    assert update({(1, 4, 15)}, -1) == ({(-1, 1, 5)}, {-1})
    _, possible = update(prior_states(), -1)
    assert possible == {-1, 0}


def test_capped_states_cover_all_uncapped_histories():
    # Carry actual accepted dates with no merging or age cap as a second oracle.
    signs = [0, -1, 0, 0, 1, 0, 0, 0, 1, 0, -1] * 4
    prior = prior_states()
    assert len(prior) == 141
    paths = [[]]
    for ago in range(1, 23):
        for side in (-1, 1):
            paths.append([(-ago, side)])
            for older in range(ago + 4, ago + 24):
                paths.append([(-older, -side), (-ago, side)])
    for t, candidate in enumerate(signs):
        observed = set()
        for path in paths:
            good = (
                candidate
                and (not path or path[-1][1] != candidate and t - path[-1][0] >= 4)
                and (len(path) < 2 or t - path[-2][0] >= 15)
            )
            if good:
                path.append((t, candidate))
            observed.add(candidate if good else 0)
        prior, possible = update(prior, candidate)
        assert possible == observed


def test_full_history_matches_confirmed_and_suffix_contains_it():
    rng = random.Random(13)
    series = {k: Decimal(rng.randint(-10, 10)) for k in range(192)}
    history = bb4(series, complete=True)
    partial = bb4({k: v for k, v in series.items() if k >= 48})
    growth = [series[t] - series[t - 12] for t in range(12, len(series))]
    smoothed = [round(sum(growth[k : k + 3]) / 3, 10) for k in range(len(growth) - 2)]
    for t, (_, choices, n) in history.items():
        assert choices == {confirmed(smoothed[: t - 13])} and n == 1
        if t in partial:
            assert choices <= partial[t][1]


def test_released_survey_tables():
    survey_history()
