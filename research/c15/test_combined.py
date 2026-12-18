"""Synthetic chronology and scoring checks. No price downloads are required."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from . import combined as c


def test_one_vote_per_tab_same_clock_and_conflicting_tie():
    alerts = pd.DataFrame(dict(
        tab=["hybrid"] * 4 + ["cftc", "trend"], asset=["USDJPY"] * 6, entry_date=["2017-02-10"] * 6,
        known_date=["2017-02-10"] * 3 + ["2017-02-09", "2017-02-10", "2017-02-10"],
        event=[1, 2, 3, 4, 5, 6], score=[75, 80, 80, 100, 70, 95],
        orientation=[1, 1, 1, 1, -1, 1], direction=[1, 1, -1, 1, 1, -1],
        source=["NY 17"] * 6, bar_utc=[""] * 6,
    ))
    top = c.winners(alerts)
    assert top.set_index("event").vote.to_dict() == {2: 0, 4: 1, 5: -1, 6: -1}
    assert top.set_index("event").n_tabs.to_dict() == {2: 3, 4: 1, 5: 3, 6: 3}
    assert top.conflict.sum() == 1
    assert c.anchors(top).index.tolist() == [6]


def test_completed_h4_never_borrows_subsequent_session():
    day = "2025-02-13"
    early = "2025-02-13T18:00:00+00:00"
    late = "2025-02-13T22:00:00+00:00"
    assert not c.later_bar("EURUSD", early, day, "NY 17")
    assert not c.later_bar("EURUSD", late, day, "NY 17")
    assert c.later_bar("USDINR", early, day, "Fed H.10 noon NY fix")
    assert c.later_bar("SPX", late, day, "exchange daily")
    alerts = pd.DataFrame(dict(
        tab=["technicals", "trend"], asset=["SPX"] * 2, entry_date=[day] * 2, known_date=[day] * 2,
        event=[11, 12], score=[65., 92.], orientation=[1, 1], direction=[1, -1],
        source=["exchange daily"] * 2, outcome=["tech:SPX"] * 2, bar_utc=[late, ""],
    ))
    assert c.anchors(c.winners(alerts)).index.tolist() == [11]
    alerts.loc[0, "bar_utc"] = early
    assert c.anchors(c.winners(alerts)).index.tolist() == [12]


def test_session_spacing_and_training_purge():
    days = pd.bdate_range("2015-11-09", "2016-01-22").delete([2, 3])
    rows = pd.DataFrame(dict(
        asset=["A"] * 5 + ["B"], single=[False, True, False, False, False, False],
        entry_date=days[[0, 3, 9, 10, 20, 20]].strftime("%Y-%m-%d"),
        outcome=["tape"] * 5 + ["unavailable"],
    ))
    lock = c.spacing(rows, {"tape": days.to_numpy("datetime64[D]").astype(int)})
    assert lock.gap.tolist() == [-1, -1, 9, 10, 10, -1]
    assert lock.status.tolist() == ["keep", "keep", "cooldown", "keep", "keep", "no_calendar"]
    # The fourth alert enters in November but exits in the embargo.
    assert lock.fit.tolist() == [True, False, False, False, False, False]


def test_first_half_fit_ignores_holdout_and_gives_dates_one_vote():
    dates = ["2011-03-11", "2011-03-11", "2011-03-15", "2015-12-03", "2026-01-09"]
    train = [True, True, True, False, False]
    r = np.array([1., 1., -1., 1., 1.])
    signs = np.array([[1, -1, 1, 0, 0, 0]] * len(r))
    weights = c.fit_weights(signs, r, train, dates)
    assert weights.at["trend", "dates"] == 2 and weights.at["trend", "weight"] == 1.
    assert weights.at["analogs", "n"] == 0 and weights.at["analogs", "weight"] == 1.
    r[-2:] = [-12345., np.nan]
    assert c.fit_weights(signs, r, train, dates).equals(weights)
    with pytest.raises(ValueError, match="embargo"):
        c.fit_weights(signs, r, [True] * len(r), dates)


def test_all_weight_sets_and_abstentions():
    # TABS are Trend, Technicals, Hybrid, Countries, CFTC and Analogs.
    scores = np.array([[75, 90, np.nan, np.nan, 30, 100],
                       [95, 95, np.nan, 95, np.nan, np.nan],
                       [np.nan, 65, np.nan, np.nan, np.nan, 60]])
    signs = np.array([[1, -1, 0, 0, 1, 0], [1, -1, 0, 1, 0, 0], [0, -1, 0, 0, 0, 0]])
    learned = pd.DataFrame({"weight": [1, 2, 3, 4, 5, 6]}, index=c.TABS)
    book = {name: (raw, signed) for name, raw, signed in c.score_baskets(scores, signs, learned)}
    assert set(book) == set(c.METHODS)
    assert book["equal"][0][0] == 73.75 and book["equal"][1][0] == 3.75
    assert book["count"][0].tolist() == [3, 3, 0] and book["count"][1].tolist() == [0, 1, 0]
    assert book["max"][0].tolist() == [100, 95, 65] and book["max"][1].tolist() == [0, 0, -65]
    assert book["positioning"][1][0] == (3 * 75 - 90 + 3 * 30) / 8
    assert book["technical"][1][0] == (75 - 3 * 90 + 30) / 8
    assert np.isclose(book["fitted"][1][0], (75 - 2 * 90 + 5 * 30) / 14)
    assert c.agreement(signs, np.array([4, 3, 2])).tolist() == ["disagree", "disagree", "one_signed"]
    assert c.score_band("count", np.arange(7)).tolist() == ["0", "1", "2", "3+", "3+", "3+", "3+"]
    assert c.score_band("equal", [59, 60, 75, 90, 95, 99, 100]).tolist() == [*c.BANDS, "99-100"]


def test_alternative_tag_requires_exact_quote_clock_and_direction():
    source = pd.DataFrame(dict(
        outcome=["USDJPY"], country=["JP"], bar_utc=[""], entry_date=["2013-02-08"],
        known_date=["2013-02-08"],
    ), index=pd.Index([11], name="event"))
    selected = source.loc[[11] * 4].reset_index(drop=True)
    selected.index = pd.Index([11, 12, 13, 14], name="event")
    selected["source_event"] = 11
    selected["orientation"] = 1
    selected["priority"] = [1, 2, 3, 4]
    selected["direction"] = selected["vote"] = [1, -1, -1, -1]
    selected.loc[12, "bar_utc"] = "2013-02-08T10:00:00+00:00"
    selected.loc[13, "outcome"] = "tech:USDJPY"
    idx = c.tag_sources(selected, source)
    tags = pd.DataFrame([[1, 0, 1, 0, 0, 1, 0], [1, 0, 1, 1, 0, 1, 1]], index=[11, 14], columns=c.FLAGS)
    tags["archived"] = True
    out = c.align_tags(tags, idx, np.array([11, 11, 11]), np.array([1, -1, 0]))
    assert out.tag_event.tolist() == [11, 14, 11]
    assert out.tag_mode.tolist() == ["anchor", "aligned", "calendar"]
    assert out.loc[2, c.FLAGS].tolist() == [1, 0, -1, -1, -1, -1, -1]


def test_cftc_date_side_and_audited_winner(monkeypatch):
    from research.c13 import cftc

    maps = pd.DataFrame({"id": ["JPY"]}, index=[9])
    alerts = pd.DataFrame(dict(event=[1], map=9, obs_date="2016-01-05", known_date="2016-01-08",
                               entry_date="2016-01-08", metric="lev", outcome="JPYUSD", source="NY 17",
                               orientation=-1, direction=-1, score=90, signal="DROP"))
    series = {"097741": {"d": ["2016-01-05"], "lev": [1]}}
    winner = dict(x={"group": "lev"}, tab="cftc", signal="DROP", score=90, stale=False)
    monkeypatch.setattr(cftc, "_winner", lambda *args: winner)
    assert c.participant_votes(alerts, maps, series, audit=True).to_dict() == {1: -1}
    for early in (alerts.assign(known_date="2016-01-05"), alerts.assign(entry_date="2016-01-07"),
                  alerts.assign(source="Fed H.10 noon NY fix")):
        with pytest.raises(ValueError, match="publication date"):
            c.participant_votes(early, maps, series)
    with pytest.raises(ValueError, match="winner differs"):
        c.participant_votes(alerts.assign(score=89), maps, series, audit=True)
    series["097741"]["lev"][0] = None
    with pytest.raises(ValueError, match="not available"):
        c.participant_votes(alerts, maps, series)


def test_cftc_replay_requires_matching_basis_and_source(tmp_path):
    selected = pd.DataFrame({"source_event": [1]}, index=[5])
    data = pd.DataFrame(dict(source_event=[1, 2], cftc_event=[5, 0], cftc_vote=[-1, None], cftc_basis=["net", ""]))
    target = tmp_path / "locks.csv.gz"
    data.to_csv(tmp_path / "votes.csv.gz", index=False)
    assert c.frozen_votes(target, selected).to_dict() == {5: -1}
    for bad in (data.assign(source_event=[2, 1]), data.assign(cftc_basis="alert"), data.assign(cftc_vote=99)):
        bad.to_csv(tmp_path / "votes.csv.gz", index=False)
        with pytest.raises(ValueError, match="archived CFTC votes"):
            c.frozen_votes(target, selected)


def test_cftc_changed_or_missing_report_rejected(tmp_path, monkeypatch):
    from research.c13 import cftc

    chart = tmp_path / "inputs/cftc-data/hist.json"
    chart.parent.mkdir(parents=True)
    chart.write_text("{}")
    monkeypatch.setattr(cftc, "histories", lambda ctx: {})
    with pytest.raises(ValueError, match="Different CFTC edition"):
        c.reports(tmp_path)
    monkeypatch.setattr(cftc, "histories", lambda ctx: ctx.missing.add("unavailable"))
    with pytest.raises(ValueError, match="report unavailable"):
        c.reports(tmp_path)


def test_complete_build_from_public_clock_to_common_path(tmp_path, monkeypatch):
    c13, c14, out = tmp_path / "c13", tmp_path / "c14", tmp_path / "combo"
    c13.mkdir()
    c14.mkdir()
    maps = pd.DataFrame(dict(map=[1, 2], tab=["trend", "cftc"], id=["USDJPY", "JPY"], source=["NY 17", "1 / NY 17"],
                             role=["own"] * 2, outcome=["USDJPY", "JPYUSD"], unit=["%"] * 2, note=""))
    maps.to_csv(c13 / "mapping.csv", index=False)
    maps.drop(columns=["source", "unit"]).assign(asset="USDJPY", country="JP", orientation=[1, -1]).to_csv(
        tmp_path / "crosswalk.csv", index=False)
    entries = ["2015-11-06", "2015-11-06", "2016-01-08", "2016-01-08"]
    frame = pd.DataFrame(dict(event=[1, 2, 3, 4], cell=[1, 2, 1, 3], map=[1, 2, 1, 2],
                              entry_date=entries, bar_utc="", obs_date=[
                                  entries[0], "2015-11-03", entries[2], "2016-01-05"],
                              score=[80, 90, 80, 90], sd60=1.))
    frame.assign(r2=1., r5=1., r10=1.).to_csv(c13 / "events.csv", index=False)
    exc = frame[["event"]].copy()
    for h in c.HORIZONS:
        exc[f"mfe{h}"], exc[f"mae{h}"] = 2., -4.
    exc.to_csv(c13 / "excursions.csv", index=False)
    pd.DataFrame(dict(cell=[1, 2, 3], h=2, direction=[1, 1, -1], unit="%", tab=["trend", "cftc", "cftc"],
                      metric=["momentum", "lev", "lev"], signal=["SURGE", "SURGE", "DROP"],
                      role="own", band=["75-90", "90-95", "90-95"])).to_csv(c13 / "forward_table.csv", index=False)
    frame[["event"]].assign(release_date=["", entries[1], "", entries[3]], change_kind="").to_csv(
        c14 / "changes_overlay.csv.gz", index=False)
    tags = frame[["event", "cell", "map", "entry_date"]].assign(known_date=entries)
    tags[c.FLAGS] = 0
    tags.to_csv(c14 / "tags.csv.gz", index=False)
    days = pd.bdate_range("2015-01-01", "2016-12-31").to_numpy("datetime64[D]").astype(int)
    monkeypatch.setattr(c, "session_days", lambda *args: {"USDJPY": days})
    # Both CFTC changes point against their level. The long JPY future on
    # the second date supplies a negative USDJPY vote despite a C13 DROP.
    monkeypatch.setattr(c, "reports", lambda cache: {
        "097741": {"d": ["2015-11-03", "2016-01-05"], "lev": [-1, 1]}})
    c.build(tmp_path, out)
    events = pd.read_csv(out / "events.csv.gz")
    assert events.groupby("entry_date").size().to_dict() == {entries[0]: 5, entries[2]: 6}
    assert events[events.metric == "fitted"].entry_date.tolist() == [entries[2]]
    assert events.groupby("entry_date").source_event.unique().map(list).to_dict() == {entries[0]: [1], entries[2]: [3]}
    votes = pd.read_csv(out / "votes.csv.gz")
    assert votes.cftc_basis.eq("net").all()
    assert votes.cftc_vote.tolist() == [1, -1] and votes.trend_vote.tolist() == [1, 1]
    assert votes.cftc_score.tolist() == [90, 90] and votes.analogs_vote.isna().all()
    eq = events[events.metric == "equal"]
    assert eq.signal.tolist() == ["agree", "disagree"] and eq.direction.tolist() == [1, -1]
    assert eq.r5.tolist() == [1., 1.]
    assert eq.mfe5.tolist() == [2., 4.] and eq.mae5.tolist() == [-4., -2.]
    assert eq.tag_mode.tolist() == ["anchor", "calendar"]
    c.build(tmp_path, tmp_path / "offline", locks=out / "locks.csv.gz")
    for name in ("events.csv.gz", "votes.csv.gz", "locks.csv.gz", "weights.csv"):
        assert (out / name).read_bytes() == (tmp_path / "offline" / name).read_bytes()


def test_sub60_calendar_replay_and_unknowns(tmp_path, monkeypatch):
    folder = tmp_path / "c14"
    folder.mkdir()
    src = pd.DataFrame(dict(event=[3, 7], cell=[5, 9], map=[1, 1], entry_date=["2012-01-06", "2012-01-20"],
                            known_date=["2012-01-06", "2012-01-19"], score=[80., 55.],
                            change_kind=["", "unknown"])).set_index("event")
    maps = pd.DataFrame(dict(map=[1], outcome=["SPX"])).set_index("map")
    clock = [("2012-01-06", "2012-01-06"), ("2012-01-19", "2012-01-20")]
    pd.DataFrame(dict(event=[3, 7], seasonal=[0, 1], turn=[1, 0], runup=[1, 0])).to_csv(
        folder / "price_features.csv.gz", index=False)
    pd.DataFrame(dict(event=[3, 7], peer=[0, 1])).to_csv(folder / "peers.csv.gz", index=False)
    monkeypatch.setattr(c.calendar_events, "load", lambda: "fixed")

    def known_items(meta, schedule, day, *, after):
        assert (day, after) in clock and schedule == "fixed" and meta["outcome"] == "SPX"
        return {"meeting": ("2012-01-10", "M") if day == clock[0][0] else None, "data": False}

    monkeypatch.setattr(c.calendar_events, "events_for", known_items)
    tags = src[["cell", "map", "entry_date", "known_date"]].iloc[:1].copy()
    tags[c.FLAGS] = [1, 0, 0, 1, 0, 0, 1]
    tags.to_csv(folder / "tags.csv.gz")
    c.check_tags(tmp_path, src.reset_index(), maps)
    result = c.evidence(tmp_path, src, maps)
    assert result.archived.to_dict() == {3: True, 7: False}
    assert result.loc[7, c.FLAGS].tolist() == [-1, 0, 1, 0, 1, -1, -1]
    with pytest.raises(ValueError, match="Missing archived"):
        c.evidence(tmp_path, src.assign(score=90.), maps)


def test_locks_reject_training_leakage_or_too_close_entries(tmp_path):
    f = tmp_path / "locks.csv"
    rows = pd.DataFrame(dict(single=[False, False], entry_date=["2014-05-06", "2018-02-06"]),
                        index=pd.Index([1, 2], name="event"))
    archive = pd.DataFrame(dict(gap=[-1, 40], fit=[True, False], status=["keep", "keep"]), index=rows.index)
    for changed in [archive.assign(fit=True), archive.assign(gap=[-1, 9]), archive.iloc[::-1]]:
        changed.to_csv(f)
        with pytest.raises(ValueError, match="spacing archive"):
            c.read_locks(f, rows)
