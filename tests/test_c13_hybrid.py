"""Prefix parity against the live Hybrid 1Y publication on generated tapes."""
import json

import numpy as np
import pandas as pd
import pytest

from hybrid import attention, evolving, scanner
from research.c13 import hybrid as replay


def _tapes():
    rng = np.random.default_rng(13)
    days = pd.bdate_range("2005-01-03", periods=1050)
    x = rng.normal(size=len(days))
    sign = np.where(np.arange(len(x)) < 720, 1, -1)
    y = x * sign + rng.normal(scale=.35, size=len(days))
    a = pd.Series(100 * np.exp(np.cumsum(x * .016)), index=days)
    b = pd.Series(250 + np.cumsum(y * 6.0), index=days).round(2)
    # Cover missing holidays, legitimate zero and changes on the bp grid.
    b.iloc[124] = 0.
    return {"A": a.drop(a.index[12::83]), "B": b.drop(b.index[7::43])}


def _live(raw, as_of, root, monkeypatch):
    """Run both production stages without the C13 screening code."""
    assets, meta = {}, {}
    for symbol, series in raw.items():
        data = series.loc[:as_of]
        days = data.index.to_numpy("datetime64[D]").astype(int)
        rate = symbol == "B"
        levels = data.to_numpy() / (100 if rate else 1)
        groups = np.zeros(len(levels), dtype=int)
        targets = {t: [scanner._targets(levels, t, rate, groups)] for t in evolving.TENORS}
        assets[symbol] = (days, levels, rate, targets, None, groups)
        meta[symbol] = {"unit": "bp" if rate else "%", "asset_class": "rates" if rate else "equities"}
    cutoffs = [evolving._day(scanner.START)] + [
        evolving._day(pd.Timestamp(as_of)-pd.DateOffset(months=m)) for m in evolving.MONTH_SPANS[1:]]
    monkeypatch.setattr(evolving, "CTX", dict(assets=assets, meta=meta, as_of=as_of,
                        endday=evolving._day(as_of), cutoffs=np.array(cutoffs),
                        months=evolving._month_bounds(as_of), ci={"A": {"B": 0}, "B": {"A": 0}}))
    cells, chart = evolving._fresh("A", "B")
    stage = root / "evolving"
    evolving.dump(stage / "charts" / "A__B.json", dict(columns=evolving.CHART_COLS, data=scanner._encode(chart)))
    for (anchor, side), records in cells.items():
        direction = "up" if side == 1 else "down"
        evolving.dump(stage / f"{anchor}_{direction}.json", dict(
            anchor=anchor, direction=direction, candidates=["B" if anchor == "A" else "A"],
            anchor_move=5 if anchor == "A" else 25, columns=evolving.COLS, data=scanner._encode(records)))
    attention.build(root, meta, {}, as_of)
    return json.loads((stage / "attention" / "1Y.json").read_bytes())["rows"]


def test_prefix_matches_native_calibration_blocks_percentiles_and_rank(tmp_path, monkeypatch):
    tapes = _tapes()
    assets = [replay._asset(s, v, s == "B") for s, v in tapes.items()]
    calendar = tapes["A"].index.intersection(tapes["B"].index)
    last = str(calendar[-1].date())
    rows = list(replay._pair(tuple(tapes), assets, last))
    assert len(rows) > 100
    assert all(r["related"] == (abs(r["rf"]) > .8) for r in rows)
    # Compare early months, changed correlations, later dates and the maximum.
    dates = {str(t.date()) for t in calendar[260::103]} | {
        r["end"] for r in (rows[0], rows[-1], max(rows, key=lambda r: r["score"]))}
    fields = "a b adir bdir amove bmove tenor signal signals score pj px hits win neff zj zx rf rr drho".split()
    for day in dates:
        expected = _live(tapes, day, tmp_path, monkeypatch)
        got = [r for r in rows if r["end"] == day]
        assert {r["tenor"]: [r[k] for k in fields] for r in got} == {
            r["tenor"]: [r[k] for k in fields] for r in expected}, day

    # A day's publication floor cannot hide an eligible contract or a tie.
    floors = np.empty((2, len(replay._calendar(last)[1])))
    floors[0], floors[1] = 60, 75
    fast = list(replay._pair(tuple(tapes), assets, last, floors))
    assert fast == [r for r in rows if r["score"] >= floors[int(r["related"]), r["slot"]]]
    linked = list(replay._pair(tuple(tapes), assets, last, floors, structural=True))
    assert linked == [dict(r, related=True) for r in rows if r["score"] >= 75]
    cutoff = str(calendar[-100].date())
    truncated = [replay._asset(s, v.loc[:cutoff], s == "B") for s, v in tapes.items()]
    assert list(replay._pair(tuple(tapes), truncated, cutoff)) == [r for r in rows if r["end"] <= cutoff]
    floors[:, :] = 0
    floors[:, evolving._day(cutoff) - evolving._day(scanner.START) + 1:] = 101.
    assert list(replay._pair(tuple(tapes), assets, last, floors)) == [r for r in rows if r["end"] <= cutoff]


def test_rank_cannot_use_a_month_ending_after_its_cutoff():
    days = np.arange(3)
    values = np.ones(3)
    ok = np.ones(3, dtype=bool)
    with pytest.raises(ValueError, match="prefix bounds"):
        replay._screen(21, (0, 0), (values, values), ok, ok, days,
                       np.ones((3, 2)), values, np.ones(3, dtype=int),
                       np.array([0]), np.array([2]), values)


@pytest.mark.parametrize("symbol,rate", [("WTI_FUT", False), ("US2Y", True)])
def test_anchor_target_matches_native_across_gaps_and_nonpositive_prices(symbol, rate):
    days = pd.bdate_range("2005-01-03", periods=360)
    series = pd.Series(100. + np.arange(len(days)) % 44, index=days)
    series.iloc[52:54] = [-1, 0]
    series = series.drop(days[167:207])
    asset = replay._asset(symbol, series, rate)
    assert asset.groups[167] != asset.groups[166]
    assert (asset.groups[52] == asset.groups[51]) == rate
    for tenor, samples in asset.targets.items():
        for n in (tenor + 1, tenor + 54, 252, len(series)):
            native = scanner._targets(asset.px[:n], tenor, rate, asset.groups[:n])
            # The 1Y builder requests the 25bp or 5% contract in each direction.
            np.testing.assert_allclose(samples[n-tenor-1], native[int(not rate)::2], equal_nan=True)


def test_rba_batch_and_missing_common_close():
    days = pd.bdate_range("2026-12-07", "2026-12-14")
    asset = replay._asset("AU10Y", pd.Series(400., index=days), True)
    # Tuesday is superseded. Wednesday first becomes available on Friday,
    # and the other leg's Friday closure pushes both entries to Monday.
    assert asset.available[1] > asset.days[-1]
    assert asset.available[2] == asset.days[4]
    positions = [0, 1, 2, 3, 5]
    pos, ok = replay._entries(asset.days[positions], [asset.groups[positions]], asset.available[positions])
    assert np.flatnonzero(ok).tolist() == [2]
    assert pos[2] == 4


def test_fed_noon_fixing_waits_for_weekly_release_and_next_close():
    # A55's 16:15 Monday release follows the noon fixing. Memorial Day
    # postpones the release through Tuesday. Christmas removes a Friday.
    dates = pd.to_datetime(["2020-03-05", "2020-03-06", "2020-03-09", "2020-03-13",
                            "2020-05-22", "2020-12-24", "2026-12-11"])
    available = replay._h10_entries(dates.date)
    assert [scanner._iso(v) for v in available] == [
        "2020-03-10", "2020-03-10", "2020-03-17", "2020-03-17",
        "2020-05-27", "2020-12-29", "2026-12-15"]


def test_fed_batch_selects_latest_common_print_after_holidays_and_rba_release():
    calendar = pd.bdate_range("2020-03-02", "2020-03-10")
    usd = replay._asset("USDINR", pd.Series(1., index=calendar), False, "Fed H.10 noon NY fix")
    au = replay._asset("AU10Y", pd.Series(100., index=calendar), True)
    # 2–6 March fixes were published Monday afternoon. Tuesday's noon
    # fixing is the first available entry. Only the latest pair end counts.
    for sub, other, expected in [
            (np.arange(7), usd.days, "2020-03-06"),
            (np.array([0, 1, 2, 3, 5, 6]), usd.days, "2020-03-05"),
            (np.arange(7), au.available, "2020-03-04")]:
        release = np.maximum(usd.available, other)[sub]
        common = usd.days[sub]
        pos, ok = replay._entries(common, [usd.groups[sub], au.groups[sub]], release)
        assert [scanner._iso(d) for d in common[ok]] == [expected]
        assert [scanner._iso(d) for d in common[pos[ok]]] == ["2020-03-10"]


@pytest.mark.parametrize("symbol,source", [("USDINR", "Fed H.10 noon NY fix"),
                                           ("EURINR", "Fed H.10 noon NY cross fix")])
def test_fed_leg_cannot_contend_for_a_slot_before_publication(tmp_path, symbol, source):
    from research.c13.model import Replay

    tapes = _tapes()
    last = str(tapes["A"].index[-1].date())
    ctx = Replay(tmp_path, tmp_path, last)
    ctx.add_price(symbol, tapes["A"], "%", source)
    ctx.add_price("tech:B", tapes["B"], "bp", "generated")
    meta = {symbol: {"unit": "%"}, "B": {"unit": "bp"}}
    assets = replay._assets(ctx, meta, replay._targets(ctx, meta))
    a, b = assets[symbol], assets["B"]
    common = np.intersect1d(a.days, b.days)
    rows = list(replay._pair(("B", symbol), (b, a), last))
    assert rows
    slots = common.searchsorted(a.available[a.days.searchsorted(common)])
    latest = dict(zip(slots, common))
    for row in rows:
        observed = evolving._day(row["end"])
        eligible = a.available[a.days.searchsorted(observed)]
        assert observed < eligible < replay.UNPUBLISHED
        assert row["session"] == common.searchsorted(eligible)
        assert observed == latest[row["session"]]
        assert evolving._day(scanner.START) + row["slot"] == common[row["session"]]
    native = replay._asset(symbol, tapes["A"], False, "Dukascopy 17:00 NY")
    np.testing.assert_array_equal(native.available, native.days)


def test_ranking_and_all_three_entries_wait_for_the_publisher(tmp_path):
    from research.c13.model import Replay

    tapes = _tapes()
    a = replay._asset("A", tapes["A"], False)
    b = replay._asset("EU2Y", tapes["B"], True)
    last = str(tapes["A"].index[-1].date())
    rows = list(replay._pair(("A", "EU2Y"), (a, b), last))
    common = np.intersect1d(a.days, b.days)
    origin = evolving._day(scanner.START)
    assert rows
    for r in rows:
        assert r["slot"] > r["obs_slot"]
        assert r["obs_slot"] + origin == evolving._day(r["end"])
        released = b.available[b.days.searchsorted(evolving._day(r["end"]))]
        assert r["session"] == common.searchsorted(released)
        assert common[r["session"]] == r["slot"] + origin
    leaders = replay._Leaders(["A", "EU2Y"], last)
    # Only the publication date's rank floor can admit this observation.
    slot = rows[0]["slot"]
    leaders.floors[:] = 101
    leaders.floors[:, slot] = 0
    replay._scan(leaders, {"A": a, "EU2Y": b}, {}, last, [("A", "EU2Y")])
    path = tmp_path / "hybrid-data" / "evolving" / "attention" / "1Y.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"rows":[],"related_rows":[]}')
    ctx = Replay(tmp_path, tmp_path, last)
    replay._publish(ctx, {"A": "A", "EU2Y": "tech:EU2Y"}, leaders)
    ctx.save("delayed")
    published = list(ctx.load("delayed"))
    assert len(published) == 3
    assert all(r[4] == rows[0]["end"] and r[7] == scanner._iso(origin + slot) for r in published)


def test_publication_order_and_declustering_follow_pair_not_direction(tmp_path, monkeypatch):
    from research.c13.model import Replay

    monkeypatch.setattr(attention, "TOP", 2)
    monkeypatch.setattr(attention, "TOP_RELATED", 1)
    last = "2005-02-28"
    leaders = replay._Leaders(("A", "B", "C"), last)
    row = dict(slot=3, session=2, score=74., a="A", b="B", signal="rho_flip",
               adir="up", bdir="down", amove=5, bmove=12., tenor=63, drho=.4,
               pj=81., px=78.5)
    leaders.offer(dict(row, b="C"), False)
    leaders.offer(row, False)
    leaders.offer(dict(row, tenor=21), False)
    # Same day, score and pair: lower tenor wins. The unrelated A/C loses
    # the tie on partner name, leaving both A/B tenors in the first top 2.
    assert leaders.floors[0, 3] == 74
    # A switch of lane, anchor or score cannot reset the ten-session clock.
    leaders.offer(dict(row, related=True, slot=6, session=4), True)
    leaders.offer(dict(row, score=98., slot=12, session=11), False)
    leaders.offer(dict(row, a="B", b="A", score=95., slot=17, session=12), False)
    ctx = Replay(tmp_path, tmp_path, last)
    path = tmp_path / "hybrid-data" / "evolving" / "attention" / "1Y.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"rows":[],"related_rows":[]}')
    replay._publish(ctx, {"A": "tech:A", "B": "B"}, leaders)
    ctx.save("pairs")
    saved = list(ctx.load("pairs"))
    assert [r[10] for r in saved] == ["leg_a", "leg_b", "joint"] * 2
    first, second = saved[2], saved[-1]
    assert first[1:4] == ["A__B", "FLIP", 74.]
    assert first[5]["tenor"] == 21
    assert first[9] == -1  # rising correlation hurts opposite signed legs
    assert first[-1] == [["tech:A", 1, 5], ["B", -1, 12.]]
    assert second[1] == "A__B" and second[3] == 95. and second[5]["a"] == "B"

    occupied = leaders.fill()
    assert leaders.floors[0, 3] > 100 and leaders.floors[0, 12] == 0
    assert (leaders.floors[1] > 100).all()
    assert occupied["A", "B"] == {63: [12, 17]}


def test_matching_price_identity_and_fixing_cross(tmp_path):
    from research.c13.model import Replay

    ctx = Replay(tmp_path, tmp_path, "2025-01-03")
    days = pd.bdate_range("2025-01-01", periods=3)
    path = tmp_path / "hybrid-h10-2025-01-03.json"
    path.write_text('{"2025-01-01":1.1,"2025-01-03":1.2}')
    for key in ("COPPER", "tech:CPER", "tech:MOVE", "WTI", "tech:WTI", "USDBRL"):
        ctx.add_price(key, pd.Series([5., 6., 7.], index=days), "%", "Fed H.10 noon NY fix")
    meta = {s: {"unit": "%"} for s in ("COPPER", "MOVE", "EURBRL", "WTI_FUT")}
    replay._crosses(ctx, meta)
    assert replay._targets(ctx, meta) == {
        "COPPER": "tech:CPER", "WTI_FUT": "tech:WTI", "EURBRL": "hybrid:EURBRL"}
    cross = ctx.prices["hybrid:EURBRL"]
    assert cross.index.tolist() == [days[0], days[-1]]
    np.testing.assert_allclose(cross, [5.5, 8.4])


def _fixture(root, cache):
    from research.c13.model import Replay

    tapes = _tapes()
    last = str(tapes["A"].index[-1].date())
    source = root / "hybrid-data"
    path = source / "evolving" / "attention" / "1Y.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"rows":[],"related_rows":[]}')
    meta = [dict(symbol="A", asset_class="equities", unit="%"),
            dict(symbol="B", asset_class="rates", unit="bp")]
    (source / "hybrid.json").write_text(json.dumps(dict(universe=meta)))
    ctx = Replay(root, cache, last)
    ctx.add_price("A", tapes["A"], "%", "generated")
    ctx.add_price("tech:B", tapes["B"], "bp", "generated")
    replay.replay(ctx)
    return ctx


def test_two_pass_publication_keeps_low_scores_and_both_leg_returns(tmp_path):
    ctx = _fixture(tmp_path, tmp_path)
    ctx.save("hybrid")
    data = list(ctx.load("hybrid"))
    joint = data[2::3]
    assert len(joint) > 10 and any(r[3] < 60 for r in joint)
    assert all(r[10] == "joint" for r in joint)
    common = ctx.prices["A"].index.intersection(ctx.prices["tech:B"].index)
    assert np.diff(common.get_indexer(pd.to_datetime([r[4] for r in joint]))).min() >= 10
    tapes = _tapes()
    assets = [replay._asset(s, v, s == "B") for s, v in tapes.items()]
    full = list(replay._pair(tuple(tapes), assets, ctx.as_of))
    first, expected = -10, []
    for rec in sorted(full, key=lambda r: (r["end"], -r["score"], r["a"], r["b"], r["tenor"])):
        if rec["session"] - first >= 10:
            first = rec["session"]
            expected.append((rec["end"], rec["score"], rec["signal"]))
    assert [(r[4], r[3], r[5]["original_signal"]) for r in joint] == expected


def test_joint_event_terms_reproduce_both_legs_on_common_dates(tmp_path, monkeypatch):
    from research.c13 import aggregate, verify

    ctx = _fixture(tmp_path, tmp_path)
    ctx.save("hybrid")
    first = next(ctx.load("hybrid"))
    row = dict(tab="hybrid", id=first[1], signal=first[2], score=first[3], obs_date=first[4], x=first[5])
    monkeypatch.setattr(aggregate, "editions", lambda _: [("hybrid", [row])])
    out = tmp_path / "results"
    aggregate.build(ctx, ["hybrid"], out, check_coverage=False)
    verify.verify(out)
    refs = pd.read_csv(out / "mapping.csv").set_index("map")
    events = pd.read_csv(out / "events.csv").set_index("event")
    terms = pd.read_csv(out / "joint_events.csv").set_index("event")
    assert len(terms) > 10
    data = pd.concat(ctx.prices, axis=1, join="inner")
    for r in terms.join(events).itertuples():
        i = data.index.get_loc(pd.Timestamp(r.entry_date))
        moves = []
        for link, sign, strike in ((r.map_a, r.side_a, r.strike_a), (r.map_b, r.side_b, r.strike_b)):
            leg = refs.loc[link]
            tape = data[leg.outcome]
            move = tape.iloc[i + 2] - tape.iloc[i]
            if leg.unit == "%":
                move *= 100 / tape.iloc[i]
            moves.append(100 * sign * move / strike)
        assert r.r2 == pytest.approx(min(moves), rel=1e-6, abs=1e-9)
