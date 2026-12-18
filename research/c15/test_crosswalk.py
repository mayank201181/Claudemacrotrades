"""Offline examples for the C13-to-C15 instrument and CPI crosswalk."""
import pandas as pd
import pytest

from research.c15.crosswalk import build, compare_tapes, crosswalk, instrument


def market(n, outcome, tab="trend", *, role="own", name="", unit="%", source="Test"):
    return dict(map=n, tab=tab, role=role, id=name or outcome, outcome=outcome, unit=unit, source=source)


def test_fx_conventions():
    for code in "BRL CAD CHF CNY IDR INR JPY KRW MXN MYR PHP SGD THB TWD ZAR".split():
        key, sign, place = instrument(code + "USD")
        assert key == "USD" + code and sign == -1 and place
        assert instrument("tech:USD" + code) == (key, 1, place)
    assert instrument("tech:USD/CNH") == ("USDCNH", 1, "CN")
    assert instrument("CNY-USD") == ("USDCNY", -1, "CN")
    assert instrument("EURUSD") == ("EURUSD", 1, "EA")
    assert instrument("hybrid:EURKRW") == ("EURKRW", 1, "")
    assert instrument("JPY/GBP") == ("GBPJPY", -1, "")


def test_aliases_and_different_underlyings():
    for a, b in (("tech:GOLD_FUT", "GOLD"), ("tech:N225", "NKY"), ("tech:RTY", "RUT"),
                 ("trend:CSI300", "ETF510300"), ("trend:US2Y10Y", "tech:US2Y10Y")):
        assert instrument(a) == instrument(b)
    for a, b in (("trend:CSI300", "tech:CSI300"), ("tech:WTI", "WTI"), ("tech:NATGAS", "NATGAS"),
                 ("tech:CPER", "COPPER"), ("ZN=F", "US10Y"), ("NKD=F", "NKY"), ("SPY", "SPX"),
                 ("VIXY", "VIX"), ("XAU", "tech:XAUUSD")):
        assert instrument(a)[0] != instrument(b)[0]
    assert instrument("KRX")[2] == "US"
    assert instrument("EWZ")[2] == "BR"
    assert instrument("trend:US_JP_10Y")[2] == ""


def test_reporter_replaces_currency_and_keeps_unavailable_maps(tmp_path):
    original = pd.DataFrame([
        market(5, "EURUSD", "countries", role="fx", name="France|test"),
        market(1, "tech:EURUSD"),
        market(4, "DE10Y", "countries", role="yield", name="Germany|test", source="Unavailable", unit="bp"),
        market(2, "JPYUSD", "cftc", source="1 / Test"),
        market(3, "feeds:TSMC", "moves"),
        market(6, "tech:USDKRW", "scanner"),
    ])
    original.to_csv(tmp_path / "mapping.csv", index=False)
    path = tmp_path / "crosswalk.csv"
    result = build(tmp_path, path)
    pd.testing.assert_frame_equal(pd.read_csv(path, keep_default_na=False), result)
    assert result["map"].tolist() == list(range(1, 7))
    assert result.asset.tolist() == ["EURUSD", "USDJPY", "", "", "EURUSD", ""]
    assert result.orientation.tolist() == [1, -1, 1, 1, 1, 1]
    assert result.country.tolist() == ["EA", "JP", "TW", "DE", "FR", "KR"]
    assert result.reason.tolist() == ["direct", "inverse", "outside_six_tabs", "no_tape", "direct",
                                     "outside_six_tabs"]


def test_hybrid_allows_both_anchor_orders_but_no_double_vote_from_joint():
    rows = []
    for i, other in enumerate(("tech:JP10Y", "tech:US10Y", "tech:XAUUSD")):
        pair = f"pair{i}"
        rows.append(market(5*i, pair, "hybrid", role="joint", unit="% strike"))
        for j, role in enumerate(("leg_a", "leg_b")):
            rows.append(market(5*i+2*j+1, "USDJPY", "hybrid", name=pair, role=role))
            rows.append(market(5*i+2*j+2, other, "hybrid", name=pair, role=role))
    result = crosswalk(pd.DataFrame(rows))
    joint = result.loc[result.role == "joint"]
    assert joint.country.tolist() == ["JP", "", ""]
    assert joint.asset.eq("").all()
    assert set(result.loc[result.country == "US", "asset"]) == {"US10Y"}


def test_bad_inputs_fail_closed():
    with pytest.raises(ValueError, match="unique"):
        crosswalk(pd.DataFrame([market(1, "SPX"), market(1, "VIX")]))
    with pytest.raises(ValueError, match="Mixed quote"):
        crosswalk(pd.DataFrame([market(1, "US2Y", unit="bp"), market(2, "tech:US2Y")]))
    with pytest.raises(ValueError, match="FX orientation"):
        crosswalk(pd.DataFrame([market(1, "JPYUSD")]))
    with pytest.raises(ValueError, match="Unpaired Hybrid"):
        crosswalk(pd.DataFrame([market(1, "pair", "hybrid", role="joint")]))
    with pytest.raises(ValueError, match="Unreviewed"):
        instrument("XX10Y")
    with pytest.raises(ValueError, match="Unexpected"):
        instrument("unknown:SPX")


def test_tape_check_aligns_reciprocals_and_respects_event_clock():
    table = crosswalk(pd.DataFrame([
        market(1, "JPYUSD", "cftc", source="1 / Test"),
        market(2, "tech:USDJPY", "trend"),
        market(3, "tech:USDJPY", "technicals"),
    ]))
    events = pd.DataFrame(dict(event=range(1, 7), map=[1, 2, 3, 1, 2, 3],
                               score=[78, 90, 95, 70, 95, 99], entry_date="2018-01-02",
                               bar_utc=[None] * 5 + ["2018-01-02T10:00:00Z"],
                               r5=[-1, 1, 1, 5, -9, -9], sd60=1))
    tags = events[["event"]].assign(known_date="2018-01-02")
    tags.loc[tags.event == 5, "known_date"] = "2018-01-01"
    summary = compare_tapes(events, tags, table)
    assert summary.pairs.to_dict() == {False: 2, True: 1}
    assert summary.opposite.sum() == 0 and summary.gap.sum() == 0
    events.loc[events.event == 1, "r5"] = 1
    summary = compare_tapes(events, tags, table)
    assert summary.opposite.sum() == 2 and summary.gap.sum() == 2
    with pytest.raises(ValueError, match="Missing"):
        compare_tapes(events, tags.iloc[1:], table)
