"""Unit tests use fabricated paths. Output checks require one completed build."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from . import archive, inference
from .design import (
    DAYS,
    END,
    OUT,
    PRIMARY,
    SPLIT,
    N,
    cost,
    event_index,
    idx,
    label,
    normal,
    qualify,
    ranges,
    split_of,
)
from .features import read_terms, size
from .inference import SHIFTS, bh, grade, placebo, summary
from .paths import Engine, eligible


def fake():
    j = np.arange(N, dtype=float)
    v = pd.DataFrame(dict(SEK=10 * j, EUR=2 * j, NOK=-5 * j, Brent=20 * j), index=DAYS)
    return Engine(v, [])


def test_ledger_survives_interrupted_write(tmp_path, monkeypatch):
    from . import design

    monkeypatch.setattr(design, "OUT", tmp_path)
    design.frame("programmes", [{"id": "frozen"}])

    def interrupt(self, handle, **kwargs):
        handle.write("incomplete")
        raise OSError("interrupted")

    monkeypatch.setattr(pd.DataFrame, "to_csv", interrupt)
    with pytest.raises(OSError):
        design.frame("programmes", [{"id": "unwritten"}])
    assert (tmp_path / "programmes.csv").read_text() == "id\nfrozen\n"


def test_clocks_and_integrity():
    ledger = {x["id"]: x for x in read_terms()}
    # UTC offset changes in Brazil during southern summer. Local dateline != NY bucket.
    for key, day in [
        ("BRL_24370", "2013-08-23"),
        ("BRL_25003", "2013-12-19"),
        ("BRL_26041", "2014-06-25"),
        ("BRL_27023", "2014-12-30"),
        ("CLP_200804", "2008-04-11"),
        ("CLP_201101", "2011-01-03"),
        ("SE2027", "2026-12-16"),
    ]:
        assert label(event_index(ledger[key])) == day
    assert (
        label(event_index(dict(news="2024-05-03", hour="17:00", zone="America/New_York"))) == "2024-05-06"
    )
    assert event_index(dict(news="")) is None
    assert qualify(ledger["SE2027"]) == "live holdout"
    assert qualify(ledger["IN20190313"]) == "separate instrument"
    assert split_of(SPLIT - 1, SPLIT) == "crosses"
    assert len(set(ledger)) == len(read_terms())
    assert all(r["source"].startswith("https:") and r["sentence"] for r in ledger.values())


def test_four_disjoint_windows_and_caps():
    se = next(x for x in read_terms() if x["id"] == "SE2023")
    b = ranges(se, observed=True)
    i = idx("2023-09-21")
    assert b["news"] == (i, i) and b["wait"] == (i + 1, i + 1)
    assert b["first20"] == (i + 2, i + 21)
    assert b["rest"] == (i + 22, idx("2024-01-26"))
    assert ranges(se)["rest"][1] == idx("2024-02-23")
    assert ranges(dict(se, end=se["start"])) == ranges(se)
    x = ranges(dict(se, plan_end=se["start"]))
    assert x["first20"][0] == x["first20"][1] and x["rest"][0] > x["rest"][1]
    assert x["fixed20"][1] - x["fixed20"][0] == 19
    assert len(DAYS) - idx("2026-12-16") - 1 == 6


def test_bis_sizing_skips_same_year_for_features():
    fixed = dict(
        news="2022-02-25",
        start="2022-02-28",
        id="sample",
        currency="SEK",
        daily_m="200",
        pace_ccy="SEK",
        hour="10:00",
        zone="Europe/Stockholm",
        kind="spot",
        sign="1",
    )
    usd = pd.DataFrame({"SEK": -10000 * np.log(10)}, index=DAYS)
    known = {("SEK", 2019): (500, 500), ("SEK", 2022): (500, 1500)}
    usd.loc["2022-02-25":] = 777
    row = size(fixed, usd, known)
    assert row["prior_bis"] == 2019 and row["prior_pct"] == pytest.approx(2.0)
    assert row["same_year_pct"] == pytest.approx(1.0)
    no_notice = size(dict(fixed, news=""), usd, known)
    assert no_notice["fx_conversion_date"] == "2022-02-25"
    assert no_notice["same_year_pct"] == pytest.approx(10 * np.exp(777 / 10000))
    assert np.isnan(no_notice["news_year_pct"])
    no_start = size(dict(fixed, start=""), usd, known)
    assert no_start["start_year"] == "" and np.isnan(no_start["same_year_pct"])
    assert no_start["news_year_pct"] == pytest.approx(1.0)


def test_no_leakage_and_floor():
    s = pd.Series([1.0] * 21 + [800.0, 1.0])
    assert normal(s, 0.1)[21] == pytest.approx(1.2533)
    assert normal(s, 5.0)[21] == 5.0 and normal(s, 5.0)[22] > 5.0
    q = fake()
    z = q.book("SEK").scale[100]
    q.usd.iloc[100, 0] += 500
    q.books.clear()
    assert q.book("SEK").scale[100] == z
    assert q.book("SEK").scale[101] > z
    assert q.book("SEK").daily_z[100] > 2


def test_sign_cross_cost_and_mae():
    e = fake()
    m = e.book("SEK", "main").measure(100, 103, -1)
    assert m["gross_bp"] == -32 and m["worst_bp"] == -32 and m["net_bp"] == -42
    assert m["normal_bp"] == pytest.approx(8 * 1.2533)
    assert m["z"] == pytest.approx(-4 / 1.2533)
    assert e.book("SEK", "USD").measure(100, 101, 1)["gross_bp"] == 20
    assert e.book("SEK", "NOK").measure(100, 101, 1)["gross_bp"] == 30
    assert e.book("SEK", "basket").measure(100, 100, 1)["gross_bp"] == 11.5
    assert e.book("NOK", "basket").measure(100, 100, 1)["gross_bp"] == -13
    assert e.book("NOK", "basket", True).measure(100, 100, 1)["gross_bp"] == -11
    assert cost("NOK", "basket") == 12 and cost("SEK", "main") == 10
    assert e.book("SEK").measure(100, 100, 1)["worst_bp"] == 0


def test_no_interpolation():
    e = fake()
    e.usd.iloc[100:103, 0] = np.nan
    book = e.book("SEK")
    assert not book.valid(100, 1)
    assert not book.valid(80, 40)
    assert not book.valid(103, 2)
    assert book.valid(104, 1)
    assert book.measure(100, 101, 1)["reason"] == "missing exact endpoint"
    assert book.measure(104, 104, 1)["normal_bp"] == pytest.approx(8 * 1.2533)


def test_norway_sign_and_control_history():
    terms = {x["id"]: x for x in read_terms()}
    subset = [r for r in terms.values() if r["currency"] == "NOK"]
    e = Engine(fake().usd, subset)
    stages, rows = e.stages()
    stages, rows = [[r for r in seq if r["id"] == "NO202206"] for seq in (stages, rows)]
    assert terms["NO202206"]["sign"] == "-1" and terms["NO202206"]["delta_nok_m"] == "500"
    a, b = (r for r in rows if r["stage"] == "news" and r["sign_type"] != "unsigned")
    assert a["gross_bp"] == -b["gross_bp"]
    assert all(r["sample"] != "scheduled" for r in stages)
    assert len(eligible(stages, rows)) == 2
    for signal in eligible(stages, rows):
        match = e.match(signal)
        assert 3 <= len(match) <= 5 and all(r["last"] < signal["news_ny"] for r in match)
        assert all(terms[r["comparator"]]["delta_nok_m"] == "0" for r in match)
        assert all(terms[r["comparator"]]["release_class"] == "monthly" for r in match)
        months = [r["first"][:7] for r in match]
        if signal["stage"] == "month":
            assert all(r["first"][:7] == r["last"][:7] for r in match)
            assert len(months) == len(set(months))


def test_clusters_shifts_fdr():
    e = fake()
    v = e.book("SEK").measure(129, 130, 1)
    r = dict(v, id="x", currency="SEK", first=label(129), period="early", book="main", sign=1)
    two = [r, dict(r, id="y")]
    assert summary(two)["n"] == 1 and summary(two)["tickets"] == 2
    assert placebo(e, two) == placebo(e, [r])
    assert len(SHIFTS) == 2000 and not ((SHIFTS % SPLIT) == 0).any()
    np.testing.assert_allclose(bh([0.1, 0.03, 0.001, 1]), [0.4 / 3, 0.06, 0.004, 1.0])


@pytest.mark.skipif(not (OUT / "tests.csv").exists(), reason="needs completed output")
def test_outputs():
    def table(name):
        return pd.read_csv(OUT / (name + ".csv"))

    terms = read_terms()
    results = table("tests")
    assert set(results.test) == set(PRIMARY)
    assert len(results) == 3 * len(PRIMARY)
    assert results.p.between(1 / 2001, 1).all() and (results.draws == 2000).all()
    p = results[results.period == "all"]
    np.testing.assert_allclose(bh(p.p), p.q, atol=1e-6)
    assert p[p.grade.isin(["C", "D"])][["appeal", "breaks", "residual"]].notna().all().all()
    events = table("events")
    assert not events.id.eq("SE2027").any()
    assert events.cost_bp.notna().all()
    assert events["first"].le(events["last"]).all()
    assert events["last"].le(str(END.date())).all()
    assert events.period.isin(["early", "late"]).all()
    assert not events.news_in_flow.any()
    assert (table("controls")["last"] < table("controls").target).all()
    assert table("thin").n.between(3, 9).all()
    assert len(table("stages")) == 10 * len(terms)
    assert len(table("rolls")) == 0
    assert len(list(OUT.glob("*.png"))) == 3
    assert len(table("sensitivity")) == len(PRIMARY) * 3 * 16
    assert set(table("programmes").id) == set(r["id"] for r in terms)
    for test in PRIMARY:
        active = inference.select(events.to_dict("records"), test)
        assert int(p[p.test == test].iloc[0].n) == len({r["first"] for r in active})
    current = json.loads((OUT / "today.json").read_text())
    assert current["sessions_after"] == 6 and len(current["dates"]) == 26
    assert all(r["last"] <= str(END.date()) for r in current["windows"])


def test_announced_horizon_and_public_information():
    rows = {r["id"]: r for r in read_terms()}
    interrupted = rows["RU202010extra"]
    assert ranges(interrupted)["rest"][1] == idx("2020-12-30")
    assert ranges(interrupted, observed=True)["first20"][1] == idx("2020-10-23")
    assert ranges(rows["TR20140428"])["rest"][1] is None
    assert rows["SE2027Swap"]["sign"] == "0"
    assert qualify(rows["SE2021"]) == "unconfirmed ex ante start"
    assert rows["CLP_202207_week1"]["parent_id"] == "CLP_202207"
    assert rows["CLP_202207_week1"]["daily_m"] == "200"
    assert rows["CLP_202101"]["full_terms_day"] == "2021-01-14"
    assert float(rows["COP_20200327"]["daily_m"]) == 1000
    assert all(r["sign"] in {"-1", "0", "1"} for r in rows.values())
    assert all(not r["start"] or not r["plan_end"] or r["start"] <= r["plan_end"] for r in rows.values())


def test_later_issuer_evidence_is_separate():
    original = read_terms()
    late = archive.read_notices(original)
    by_id = {row["id"]: row for row in late}
    assert len(original) == 579
    assert len(late) == 84 and sum(bool(r["frozen_id"]) for r in late) == 39
    assert len(set(by_id) | {x["id"] for x in original}) == 624
    assert by_id["TR201106"]["news"] == by_id["TR201106"]["start"] == "2011-06-29"
    assert ranges(by_id["TR201306"])["first20"] == (None, None)
    assert by_id["TR200903"]["end"] == "2009-04-02"
    assert by_id["RU201707"]["daily_m"] == "3.5"
    assert by_id["CLP_202608"]["plan_end"] == "2027-02-05"
    assert by_id["CLP_state_200903"]["original"] == "no"


@pytest.mark.skipif(not (OUT / "archive_stages.csv").exists(), reason="needs archive replay")
def test_archive_replay_does_not_enter_tests():
    def get(name):
        return pd.read_csv(OUT / f"{name}.csv", low_memory=False)

    archive_list = get("archive_programmes")
    paths = get("archive_stages")
    assert len(paths) == 10 * len(archive_list)
    assert set(paths.id) == set(archive_list.id) == set(get("archive_features").id)
    assert paths["sample"].eq(archive.ARCHIVE).all()
    assert not set(archive_list.loc[archive_list.frozen_id.isna(), "id"]) & set(get("events").id)
    assert set(paths.loc[paths.frozen_id.notna(), "id"]) == set(
        get("programmes").dropna(subset=["archive_source"]).id
    )
    assert not get("events")["sample"].eq(archive.ARCHIVE).any()
    assert set(get("thin").query("group.str.endswith('_archive_only')", engine="python").id) <= set(
        paths.id
    )


def test_reported_vs_available_coverage():
    r = fake()
    r.usd.iloc[94, 0] = np.nan
    b = r.book("SEK")
    assert not b.all_21[100]
    assert b.measure(100, 100, 1)["normal_bp"] == pytest.approx(8 * 1.2533)
    assert b.all_21[117]
    r.usd.iloc[88:100, 0] = np.nan
    r.books.clear()
    assert np.isnan(r.book("SEK").scale[101])


@pytest.mark.skipif(not (OUT / "inventory.csv").exists(), reason="needs audit tables")
def test_inventory_uses_one_vintage_per_id():
    def get(name):
        return pd.read_csv(OUT / f"{name}.csv", low_memory=False, dtype=str, keep_default_na=False)

    inventory = get("inventory").set_index("id", verify_integrity=True)
    assert inventory.vintage.value_counts().to_dict() == {"frozen": 540, "revisited": 39, "added": 45}
    assert inventory.query("vintage == 'added'").frozen_tests.eq("").all()
    assert inventory.loc["TR201306", "start"] == ""
    assert inventory.loc["TR201106", "news_in_flow"] == "True"
    for vintage, key in [(False, "stages"), (True, "archive_stages")]:
        ids = inventory.index[inventory.vintage.ne("frozen") == vintage]
        paths = get(key).set_index(["book", "stage", "id"], verify_integrity=True).sort_index()
        for book in ("main", "basket"):
            for stage in ("news", "wait", "first20", "rest"):
                rows = paths.loc[(book, stage), :].loc[ids]
                for col in ("gross_bp", "net_bp", "z", "worst_bp", "reason"):
                    assert rows[col].equals(inventory.loc[ids, f"{stage}_{book}_{col}"])


def test_provenance_instruments_and_chronology():
    rows = {r["id"]: r for r in read_terms()}
    data = pd.read_csv(OUT / "evidence" / "turkey_forwards.csv")
    assert data.offered_m.eq(data.filter(regex=r"^usd_m_").sum(axis=1)).all()
    assert not data.duplicated(["id", "date"]).any()
    assert set(data.id).issubset(rows)
    for tag, group in data.groupby("id"):
        assert group.date.min() == rows[tag]["start"]
        assert group.offered_m.mean() == pytest.approx(float(rows[tag]["daily_m"]), abs=1e-5)
    assert len([x for x in rows.values() if x["release_class"] == "monthly"]) == 324
    assert set(r["sign"] for r in rows.values() if r["kind"] == "swap") == {"-1", "1"}


def test_grade_components_and_no_missing_exceedance():
    e = fake()
    base = dict(
        id="x",
        currency="SEK",
        first=label(129),
        book="main",
        period="early",
        sign=1,
        **e.book("SEK").measure(129, 129, 1),
    )
    e.usd.loc[:, "SEK"] = np.nan
    e.books.clear()
    assert placebo(e, [base])["p"] == 1
    for expected, p, late, wins in [
        ("A", 0.07, 1.0, 2.0),
        ("B", 0.18, 1.0, 2.0),
        ("C", 0.18, 1.0, -1.0),
        ("D", 0.18, -1.0, -1.0),
    ]:
        overall = dict(
            q=p,
            n=7,
            right=5,
            median_bp=10,
            beats_cost=3,
            mean_score=1,
            matched_n=6,
            excess_score=wins,
            excess_bp=wins,
        )
        grade([overall, dict(n=4, mean_score=1.0), dict(n=3, mean_score=late)])
        assert overall["grade"] == expected
        assert all(overall[x] for x in ("appeal", "breaks", "residual"))


def test_prior_only_placebo_and_nonoverlapping_controls():
    term = next(x for x in read_terms() if x["id"] == "SE2023")
    e = Engine(fake().usd, [term])
    rows = eligible(*e.stages())
    q = next(r for r in rows if r["test"] == "main.first20")
    controls = e.match(q)
    assert len(controls) == 5
    assert max(r["last"] for r in controls) < term["news"]
    for x, y in zip(
        sorted(controls, key=lambda a: a["first"]), sorted(controls, key=lambda a: a["first"])[1:]
    ):
        assert x["last"] < y["first"]
    e.usd.loc[term["start"] :, "SEK"] += 120
    e.books.clear()
    assert e.match(q) == controls
    other = dict(q, period="early", first=label(SPLIT - 20))
    h = inference.shuffled(e.book("SEK"), other)
    assert np.isfinite(h).any()
    e.usd.loc[DAYS[SPLIT] :, "SEK"] = np.nan
    e.books.clear()
    np.testing.assert_allclose(h, inference.shuffled(e.book("SEK"), other), equal_nan=True)


def test_intraday_decomposition_and_stamps():
    from .release_hours import cuts, slices

    s = next(r for r in read_terms() if r["id"] == "SE2023")
    k = cuts(s)
    assert [x.hour for x in k] == [21, 7, 8, 21]
    p = dict(zip(k, [11.1, 11.11, 11.08, 11.05]))
    observed = slices(fake(), s, p, 1)
    assert observed["release_hour"]["gross_bp"] > 0
    assert sum(
        observed[part]["gross_bp"] for part in ["before", "release_hour", "after_hour"]
    ) == pytest.approx(observed["day"]["gross_bp"])
    p.pop(k[2])
    assert set(slices(fake(), s, p, 1)) == {"before", "day"}


def test_direct_ask_query_and_separate_cache():
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlparse

    from .acquire import duka_history

    class Recorder:
        def get(self, pair, source, name, url, headers):
            assert name == "EURNOK_a_0.json"
            assert parse_qs(urlparse(url).query)["offer_side"] == ["A"]
            return b"a45([]);"

    assert duka_history(SimpleNamespace(DUKA="https://example.org/?"), Recorder(), "EURNOK", "ASK").empty


def test_displaced_notice_cannot_overlap_its_month():
    from .release_hours import cuts

    term = next(r for r in read_terms() if r["id"] == "NO201712")
    assert "unknown" in term["time_basis"]
    assert cuts(term) is None
    engine = Engine(fake().usd, [term])
    for shifted, stamp in [(False, "2017-11-30"), (True, "2017-12-01")]:
        annual, no = engine.stages(late_clock=shifted)
        assert all(r["news_ny"] == stamp for r in annual + no)
        assert all(r["news_in_flow"] == shifted for r in no if r["stage"] == "month")
        assert bool([r for r in eligible(annual, no) if r["test"] == "NO.month"]) != shifted


@pytest.mark.skipif(not (OUT / "sweden.csv").exists(), reason="needs completed output")
def test_full_month_rates_and_original_release_time():
    s = pd.read_csv(OUT / "sweden.csv")
    partial = s.stage.isin(["active_2023-09", "active_2024-01"])
    columns = ["gov10_calendar_month_avg_bp", "gov10_avg_change_from_prior_month_bp"]
    assert partial.sum() == 6 and s.loc[partial, columns].isna().all().all()
    assert s.loc[s.stage.str.startswith("calendar_"), columns].notna().all().all()
    h = pd.read_csv(OUT / "release_hours.csv")
    assert not h.time_basis.str.contains("unknown|scheduled|proxy", case=False).any()


def test_issuer_sales_cutoffs_and_no_interpolation():
    from .sweden import monthly_sales, weekly_sales

    weekly = weekly_sales()
    assert weekly.loc["2023-12-29"].tolist() == [0, 0]
    assert weekly.loc[:"2023-12-29"].sum().tolist() == [6600, 1212]
    assert weekly.loc[:"2023-10-20"].sum().tolist() == [2200, 195]
    rows = monthly_sales(weekly)
    assert [r["friday_usd_m"] for r in rows] == [390, 2320, 2090, 1800, 1400]
    assert [r["eur_m"] for r in rows] == [0, 309, 351, 552, 788]
    assert [r["usd_m"] for r in rows] == [390, "", "", "", 1400]
    assert [(r["min_usd_m"], r["max_usd_m"]) for r in rows[1:4]] == [
        (2320, 3010),
        (1400, 2690),
        (1200, 1800),
    ]
    assert sum(r["friday_usd_m"] for r in rows) == 8000
    assert sum(r["friday_eur_m"] for r in rows) == 2000
