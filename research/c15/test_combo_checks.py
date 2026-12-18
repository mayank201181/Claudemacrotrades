"""Synthetic matched baskets. No calendars or public downloads are needed."""
import numpy as np
import pandas as pd
import pytest

from . import combined as c
from . import combo_checks as checks


@pytest.fixture
def baskets():
    # A date can carry several assets. Sides here are in the canonical quote.
    # The first three rows have exactly neutral date-weighted training odds.
    examples = [
        ("2015-10-01", 1, [80, 60], [1, -1], 1),
        ("2015-10-01", -1, [80, 60], [1, -1], 1),
        ("2015-11-02", 1, [80, 60], [1, 1], 0),
        ("2015-12-31", 1, [95, 95], [1, 1], 1),  # entry in 2016
        ("2016-01-04", 1, [90, 75], [1, -1], 1),
        ("2016-01-05", -1, [95, 70], [1, -1], -2),
        ("2016-01-06", 1, [80, 75, 90], [1, 1, 0], 1),
        ("2016-01-07", 1, [75, 75], [0, 0], 2),
        ("2016-01-07", 1, [75], [1], 2),
        ("2016-01-08", 1, [80, 75], [-1, -1], 0),
        ("2016-01-11", 1, [80, 75], [1, 1], np.nan),
        ("2016-01-08", 1, [10, 20], [1, -1], 1),
        ("2016-01-12", 1, [20, 20, 20, 20, 88], [0, 0, 0, 0, 1], -1),  # CFTC net is the only side
    ]
    weights = pd.DataFrame(dict(tab=c.TABS, n=[3, 3, 0, 0, 0, 0], dates=[2, 2, 0, 0, 0, 0],
                                hit_days=[1, 1, 0, 0, 0, 0], weight=1.)).set_index("tab")
    events, votes, locks = [], [], []
    for i, (day, orientation, levels, sides, r) in enumerate(examples, 1):
        source, n = 10*i, len(levels)
        entry = day if i != 4 else "2016-01-04"
        score = np.array([levels + [np.nan]*(len(c.TABS)-n)])
        sign = np.array([sides + [0]*(len(c.TABS)-n)]) * orientation
        signal = c.agreement(sign, np.array([n]))[0]
        vote = dict(source_event=source, n75=(score >= 75).sum(), n_signed=abs(sign).sum(),
                    signal=signal, conflicts=0)
        for j, tab in enumerate(c.TABS):
            vote[tab + "_event"] = source+j if j < n else 0
            vote[tab + "_score"] = score[0, j]
            vote[tab + "_vote"] = sides[j] if j < n else np.nan
        vote["cftc_basis"] = "net" if vote["cftc_event"] else ""
        votes.append(vote)
        locks.append(dict(event=source, status="keep", fit=i <= 3))
        for name, raw, net in c.score_baskets(score, sign, weights):
            if (name != "equal" and n == 1) or (name == "fitted" and day < c.SPLIT):
                continue
            side = np.sign(net[0])
            row = dict(source_event=source, asset=f"A{i}", map=i, entry_date=entry, known_date=day, bar_utc="",
                       orientation=orientation, unit="%", n_tabs=n, n75=vote["n75"], signal=signal, sd60=1,
                       metric=name, score=raw[0], signed_score=net[0], direction=side)
            for h in c.HORIZONS:
                move = 1 if h == 2 else r
                row[f"r{h}"] = move
                row[f"mfe{h}"] = np.nan if np.isnan(move) else 4 if side < 0 else 3
                row[f"mae{h}"] = np.nan if np.isnan(move) else -3 if side < 0 else -4
            events.append(row)
    return (pd.DataFrame(events), pd.DataFrame(votes).set_index("source_event"),
            pd.DataFrame(locks).set_index("event"), weights)


def test_matched_coverage_and_signed_thresholds(tmp_path, baskets):
    events, votes, locks, weights = baskets
    events.to_csv(tmp_path / "events.csv.gz", index=False)
    votes.to_csv(tmp_path / "votes.csv.gz")
    locks.to_csv(tmp_path / "locks.csv.gz")
    weights.to_csv(tmp_path / "weights.csv")
    out = tmp_path / "checks"
    matched = checks.build(tmp_path, out)
    sample = matched.query("selection == 'common' and h == 5").set_index("method")
    assert set(sample.index) == set(c.METHODS)
    assert (sample.baskets == 4).all() and (sample.n == 3).all() and (sample.dates == 3).all()
    assert sample.loc["equal", ["hit", "miss", "flat"]].tolist() == [1, 1, 1]
    assert sample.at["equal", "hit_pct"] == pytest.approx(100/3)
    assert sample.at["technical", "delta_hit_pp"] == pytest.approx(-100/3)
    assert sample.at["technical", "opposed"] == 1
    levels = matched.query("method == 'equal' and h == 5").set_index("selection")
    assert levels.loc["own", ["baskets", "mature", "abstain", "n"]].tolist() == [8, 7, 1, 6]
    assert levels.loc[["score75", "net75", "common75"], "n"].tolist() == [4, 1, 2]
    assert levels.at["net75", "mfe"] == pytest.approx(4/np.sqrt(5))
    counts = matched.query("method == 'count' and h == 5").set_index("selection")
    assert counts.loc[["score1", "net1"], "baskets"].tolist() == [7, 5]
    breadth = pd.read_csv(out / "breadth.csv")
    high = breadth.query("sample == 'post' and stream == 'multi' and field == 'count75'").set_index("level")
    assert high.at["3+", "n"] == high.at["3+", "agree75"] == 1
    assert high.at["2", "n"] == 4 and high.at["2", "disagree75"] == 1
    channels = pd.read_csv(out / "channels.csv")
    assert channels.query("sample == 'pre' and tab == 'trend'").fit_n.item() == 3
    assert channels.query("sample == 'post' and tab == 'cftc'").high_signed.item() == 1
    assert channels.query("sample == 'post'").fit_n.sum() == 0
    groups = pd.read_csv(out / "agreement.csv")
    conflict = groups.query("method == 'count' and field == 'signal75' and level == 'disagree' and h == 5")
    assert conflict.abstain.item() == 1 and conflict.n.item() == 0
    # Independent marginal cuts always reconstruct the same method's own sample.
    totals = ["baskets", "mature", "abstain", "n", "up", "down", "flat", "hit", "miss"]
    own = matched.query("selection == 'own'").groupby(["method", "h"])[totals].sum()
    for _, subset in groups.groupby("field"):
        assert own.equals(subset.groupby(["method", "h"])[totals].sum())
    assert (matched.n == matched.agree + matched.disagree + matched.one_signed).all()


def test_training_and_path_drift_fail_closed(baskets):
    events, votes, locks, weights = baskets
    anchors, _ = checks.panels(events, votes, locks)
    weights.loc["trend", "hit_days"] += 1
    with pytest.raises(ValueError, match="weight mismatch"):
        checks.coverage(anchors, weights)
    with pytest.raises(ValueError, match="embargo"):
        checks.panels(events, votes, locks.assign(fit=True))
    with pytest.raises(ValueError, match="CFTC net"):
        checks.panels(events, votes.assign(cftc_basis=""), locks)
    row = (events.source_event == 60) & (events.metric == "count")
    for field, value in (("r5", np.nan), ("mfe5", 7), ("known_date", "2016-01-03")):
        bad = events.copy()
        bad.loc[row, field] = value
        with pytest.raises(ValueError, match="different anchors or outcomes"):
            checks.panels(bad, votes, locks)
    events.loc[row, ["direction", "signed_score", *checks.EXCURSIONS]] = [1, 1, *([3, -4]*3)]
    with pytest.raises(ValueError, match="signed support"):
        checks.panels(events, votes, locks)


def test_entry_date_medians_tied_split_and_shared_days():
    frame = pd.DataFrame(dict(asset=list("abcdefg"), entry_date=[1, 2, 2, 2, 2, 3, 4],
                              signal=["agree", "agree", "agree", "agree", "disagree", "disagree", "agree"],
                              direction=1, equal_side=1, r5=[-1., 2., 5., 8., 3., 0., np.nan],
                              sd60=1/np.sqrt(5), mfe5=8., mae5=-1.))
    s = checks.summarize(frame, 5)
    assert s["median"] == 2.5 and s["date_median"] == 0 and s["first_n"] == 1
    pair = checks.same_dates(frame, 5)
    assert (pair["dates"], pair["agree_n"], pair["disagree_n"]) == (1, 3, 1)
    assert pair["median_daily_difference"] == 2
    assert checks.same_dates(frame.assign(direction=0), 5)["dates"] == 0
