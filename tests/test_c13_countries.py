"""Countries prefix and publication checks using generated data only."""
from datetime import date, timedelta
from hashlib import sha256
import json
import random
from types import SimpleNamespace

import pytest

from countries import attention_scan as scan, comparisons, fetch_all as feeds
from research.c13 import countries as study


def fixture(freq="monthly", *, n=140, business=False, country="Japan", indicator="trade_balance"):
    rng = random.Random(311)
    start = date(2017, 1, 1)
    points = []
    for k in range(n):
        if freq.startswith("daily"):
            obs = start + timedelta(days=k)
            if business and (obs.weekday() >= 5 or k % 47 == 0):
                continue
        else:
            obs = feeds.shift_months(start, k)
        if k == 60:
            continue
        value = 1000.0 if k % 111 == 3 or k == n-1 else round(rng.gauss(1, .3), 2)
        points.append([obs.isoformat(), value])
    row = dict(c=country, b="external", i=indicator, u="%", f=freq)
    return row, dict(p=points, f=freq, u=row["u"])


def reference(row, hist):
    """Naive scalar call through the two actual desk builders."""
    source = dict(country=row["c"], indicator=row["i"], unit=hist["u"], frequency=hist["f"], state="ok")
    source.update(feeds.metrics(hist["p"], source))
    comparisons.rate_context(source, hist["p"], {}, {})
    stamp, value = hist["p"][-1]
    slim = dict(row, st="ok", d=stamp, v=round(value, 4 if abs(value) < 10 else 2),
                pcts=source.get("percentile", {}), rate_context=source.get("rate_context"))
    doc = dict(as_of=stamp, fetch_utc=stamp + "T00:00:00+00:00")
    signals = list(scan.candidates(slim, source, hist, doc))
    return slim, source, min((x for x in signals if x["signal"]),
                             key=lambda x: (-x["score"], x["label"]), default=None)


def details(r):
    return r and (r["signal"], r["score"], r["x"]["years"], r["x"]["metric"], r["pctl"],
                  r["z"], r["chg_1w_sd"], r["chg_1m_sd"], r["x"]["n"])


@pytest.mark.parametrize(("business", "indicator"), [(True, "yield_10y"), (False, "policy_rate")])
def test_dense_and_sparse_daily_screens_match_native_prefixes(business, indicator):
    row, hist = fixture("daily", n=875, business=business, indicator=indicator)
    actual = {r["obs_date"]: r for r, _ in study.signals(row, hist, {}, "2021-01-01")}
    assert actual and {r["x"]["metric"] for r in actual.values()} == {"print", "change_3m"}
    assert any(r["score"] < 60 for r in actual.values())
    assert not list(study.signals(row, hist, {"parser_indicator": "nowcast"}, "2021-01-01"))
    for j in range(280, len(hist["p"]), 7):
        stamp = hist["p"][j][0]
        prefix = dict(hist, p=hist["p"][:j+1])
        expected = reference(row, prefix)[-1]
        assert details(actual.get(stamp)) == details(expected), stamp


def test_released_prefix_only_and_no_current_comparison_leak():
    row, hist = fixture()
    stamp = hist["p"][-1][0]
    first = study.available(stamp, study.clock(row))
    before = (date.fromisoformat(first) - timedelta(days=1)).isoformat()
    emitted = list(study.signals(row, hist, {}, first))
    assert emitted[-1][1] == first
    assert details(emitted[-1][0]) == details(reference(row, hist)[-1])
    assert list(study.signals(row, hist, {}, before)) == emitted[:-1]
    hist["p"].append(["2035-01-01", -999999])
    changed = dict(row, rate_context={"bp": 9}, pcts={"10": 0}, d="2035-01-01", st="retained")
    assert list(study.signals(changed, hist, {}, first)) == emitted
    assert not list(study.signals(row, hist, {"percentile_eligible": "false"}, first))


def test_period_labels_can_be_early_and_gdp_components_late():
    row, _ = fixture()
    assert study.available("2020-02-01", study.clock(row)) == "2020-05-14"
    ratio = dict(row, b="money_banking", i="monetary_base_gdp_chg12m")
    assert study.available("2020-02-29", study.clock(ratio)) == "2020-06-28"
    credit = dict(row, b="credit", f="quarterly", i="credit_gap")
    assert study.available("2020-01-01", study.clock(credit)) == "2020-12-26"
    assert study.available("2020-02-01", study.clock(dict(row, f="daily", i="fx_fix"))) == "2020-02-02"


def test_fx_equity_rates_and_global_economy_mapping():
    assert len(study.MARKETS) == 24
    for country, (fx, equity, y10) in study.MARKETS.items():
        row = dict(c=country, b="external", i="trade_balance")
        assert fx.endswith("USD") or (country, fx) == ("United States", "DXY")
        assert [(r, t) for r, t, _ in study.targets(row)] == [("fx", fx), ("equity", equity)]
        for changing in [dict(b="money_banking"), dict(b="credit"), dict(i="mortgage_rate"),
                         dict(b="rates_curve"), dict(i="yield_2y"), dict(i="spread_10y_ust")]:
            assert list(study.targets(dict(row, **changing)))[-1][:2] == ("yield", y10)
        assert [(r, t) for r, t, _ in study.targets(dict(row, i="fao_food_price_index"))] == [
            ("commodity", "DBA")]


def test_only_matching_fix_and_source_are_deduplicated():
    key = ("Japan", "fx_usd")
    public = {key: {"p": [["2019-04-04", 2]]}, ("Japan", "fx_fix"): {"p": [["2019-04-04", 2]]}}
    evidence = dict(source_url="https://example.invalid/", evidence_sha256="a"*64)
    snap = {"Japan/fx_fix": dict(evidence), "Japan/fx_usd": dict(evidence)}
    assert study._duplicate(key, public, snap)
    snap["Japan/fx_fix"]["evidence_sha256"] = "b"*64
    assert not study._duplicate(key, public, snap)
    for source in snap.values():
        source["evidence_sha256"] = "unverified"
    assert not study._duplicate(key, public, snap)


def test_publisher_and_evidence_are_fixed_before_replay(tmp_path, monkeypatch):
    row, hist = fixture()
    slim, source, _ = reference(row, hist)
    key = row["c"], row["i"]
    url = "https://sdmx.oecd.org/generated"
    spec = dict(country=key[0], indicator=key[1], module="markets", params={"kind": "sdmx"},
                unit=hist["u"], frequency=hist["f"], method="GET", discover=False,
                discover_second=False, url=url)
    text = "TIME_PERIOD,OBS_VALUE\n" + "".join(f"{d},{v}\n" for d, v in hist["p"])
    source.update(module="markets", source_url=url, evidence_sha256=sha256(text.encode()).hexdigest())
    ctx = SimpleNamespace(cache=tmp_path, as_of=slim["d"], missing=set())
    with pytest.raises(ValueError, match="Unexpected Countries publisher"):
        study._receipt(ctx, "https://sdmx.oecd.org.example.invalid/data")
    seen = []
    monkeypatch.setattr(study, "_receipt", lambda ctx, url: seen.append(url) or text.encode())
    public = {}
    wrong = dict(source, source_url="https://untrusted.invalid/")
    study._supplement(ctx, {key: wrong}, {key: spec}, public)
    assert not seen and not public
    study._supplement(ctx, {key: dict(source, evidence_sha256="0"*64)}, {key: spec}, public)
    assert seen == [url] and not public
    study._supplement(ctx, {key: source}, {key: spec}, public)
    assert public[key] == hist


def test_branch_replay_guards_the_edition_and_uses_release_dates(tmp_path, monkeypatch):
    row, hist = fixture()
    slim, source, _ = reference(row, hist)
    root = tmp_path / "countries-data"
    (root / "hist").mkdir(parents=True)
    s = "2032-01-01"
    doc = dict(as_of=s, fetch_utc=s+"T04:00:00+00:00", rows=[slim])
    snap = dict(as_of=s, fetch_utc=doc["fetch_utc"], series={"Japan/trade_balance": source})
    (root / "countries.json").write_text(json.dumps(doc))
    (root / "snapshot.json").write_text(json.dumps(snap))
    (root / "hist/japan.json").write_text(json.dumps({"trade_balance": hist}))
    emitted, mapped = [], []
    ctx = SimpleNamespace(inputs=tmp_path, prices=study.SUPPLEMENT, as_of=s, missing=set(),
                          map=lambda r, t, **x: mapped.append(t), emit=lambda r, t, **x: emitted.append((r, t, x)))
    monkeypatch.setattr(feeds, "read_map", lambda: [])
    study.replay(ctx)
    assert mapped == ["JPYUSD", "NKY"]
    assert {t for r, t, x in emitted} == set(mapped)
    assert all(x["available"] > r["obs_date"] for r, t, x in emitted)
    (root / "hist/japan.json").write_text(json.dumps({"fx_fix": hist}))
    with pytest.raises(ValueError, match="Market or unknown history"):
        study.replay(ctx)
    (root / "hist/japan.json").write_text(json.dumps({"trade_balance": hist}))
    (root / "snapshot.json").write_text(json.dumps(dict(snap, fetch_utc="yesterday")))
    with pytest.raises(ValueError, match="edition mismatch"):
        study.replay(ctx)


def test_batch_scores_last_visible_observation_but_keeps_full_prior_series():
    row, hist = fixture("daily observations; weekly publication", n=810, indicator="policy_rate")
    # A weekend publication allowance keeps one final reading from each week.
    emitted = list(study.signals(row, hist, {}, "2021-01-01"))
    assert emitted
    assert len(emitted) == len({available for _, available in emitted})
    last = {study.available(d, study.clock(row)): d for d, _ in hist["p"]}
    for event, release in emitted:
        assert event["obs_date"] == last[release]
        assert date.fromisoformat(release).weekday() == 6
        assert event["x"]["n"] > 300  # the score never shrinks to a weekly sample
    stamp = emitted[-1][0]["obs_date"]
    prefix = dict(hist, p=[p for p in hist["p"] if p[0] <= stamp])
    assert details(emitted[-1][0]) == details(reference(row, prefix)[-1])


def test_release_guard_never_uses_earlier_local_session():
    row, _ = fixture("daily", indicator="yield_10y")
    assert study.available("2026-11-30", study.clock(row)) == "2026-12-01"
    monthly = dict(row, f="daily data; periodic batch publication")
    assert study.available("2026-11-04", study.clock(monthly)) == "2027-01-29"
    assert study.clock(dict(row, c="Australia", i="curve_2s10s")) == ("month", 60)
    assert study.clock(dict(row, i="y2_less_policy")) == ("week", 14)
    assert study.clock(dict(row, i="building_permits", f="monthly")) == ("month", 120)


@pytest.mark.parametrize("indicator", ["yield_2y", "yield_30y", "curve_2s10s", "spread_10y_ust"])
def test_euro_area_curve_waits_for_an_actual_publication_day(indicator):
    row, _ = fixture("daily", country="Euro area", indicator=indicator)
    assert study.available("2015-04-02", study.clock(row)) == "2015-04-07"
    assert study.available("2024-04-30", study.clock(row)) == "2024-05-02"


def test_monthly_publication_daily_input_keeps_native_anchor_test():
    row, hist = fixture("daily observations; monthly publication", n=600, business=True, indicator="yield_2y")
    actual = {r["obs_date"]: r for r, _ in study.signals(row, hist, {}, "2021-01-01")}
    assert actual
    month_end = {s[:7]: i for i, (s, v) in enumerate(hist["p"])}
    for j in month_end.values():
        prefix = dict(hist, p=hist["p"][:j+1])
        stamp = prefix["p"][-1][0]
        assert details(actual.get(stamp)) == details(reference(row, prefix)[-1])


def test_public_treasury_archive_must_reconcile_to_the_snapshot(monkeypatch):
    import pandas as pd
    c = "United States"
    n, r, b = [(c, i) for i in ("yield_10y", "real_yield_10y", "breakeven_10y")]
    days = ["2024-01-02", "2024-01-03"]
    def daily(key, points):
        src = dict(country=c, indicator=key[1], unit="% p.a.", frequency="daily", state="ok")
        return {**src, **feeds.metrics(list(zip(days, points)), src)}
    ctx = SimpleNamespace(as_of=days[-1], prices={"tech:US10Y": pd.Series([430, 440], index=pd.to_datetime(days))})
    wanted = {n: daily(n, [4.3, 4.4]), r: daily(r, [2.1, 2.05]), b: daily(b, [2.2, 2.35])}
    def rates(ctx, url):
        assert url.startswith("https://home.treasury.gov/")
        return b"Date,10 Yr\n" + (b"01/02/2024,2.10\n01/03/2024,2.05\n" if "2024" in url else b"")
    monkeypatch.setattr(study, "_receipt", rates)
    data = dict(study._official(ctx, wanted, {}))
    assert set(data) == set(wanted) and data[b][-1] == (days[-1], 2.35)
    wanted[r]["value"] = 2.12
    assert set(dict(study._official(ctx, wanted, {}))) == {n}


def test_oecd_10y_uses_matching_area_month_end_and_checked_indicator(monkeypatch):
    key = ("South Africa", "yield_10y")
    spec = dict(agency="OECD Main Economic Indicators", indicator=key[1], country=key[0],
                unit="% p.a.", frequency="monthly")
    obs = [("2024-01-31", 4.1), ("2024-02-29", 4.5)]
    src = dict(spec, state="ok", **feeds.metrics(obs, spec))
    data = (b"REF_AREA,TIME_PERIOD,OBS_VALUE\nZAF,2024-01,4.1\nZAF,2024-02,4.5\n"
            b"MEX,2024-02,3.0\nZAF,2024-03,4.7\n")
    monkeypatch.setattr(study, "_receipt", lambda ctx, url: data if url == study.OECD_IRLT else b"")
    assert dict(study._official(None, {key: src}, {key: spec})) == {key: obs}
    src["value"] = 4.7
    assert not dict(study._official(None, {key: src}, {key: spec}))


def test_gasoline_uses_the_dashboard_transform_before_matching(monkeypatch):
    key = ("United States", "retail_fuel_price")
    spec = dict(indicator=key[1], country=key[0], unit="USD per US gallon", frequency="weekly",
                params=dict(id="GASREGW"))
    points = [("2023-01-02", 2.0), ("2024-01-01", 2.4)]
    transformed, unit = feeds.derive.apply(points, spec)
    assert transformed == [("2024-01-01", 20.)]
    source = dict(spec, state="ok", unit=unit, **feeds.metrics(transformed, spec))
    assert not study._gasoline(b"unavailable")
    monkeypatch.setattr(study, "_receipt", lambda ctx, url: b"ok" if url == study.GASOLINE else b"")
    monkeypatch.setattr(study, "_gasoline", lambda body: points if body else [])
    assert dict(study._official(None, {key: source}, {key: spec})) == {key: transformed}


def test_rbi_archive_keeps_only_valid_already_observed_fixes(tmp_path, monkeypatch):
    key = ("India", "overnight_fix")
    spec = dict(indicator=key[1], country=key[0], unit="%", frequency="daily", module="rbi_live",
                params=dict(kind="mmo", col="rate"))
    source = dict(spec, observation_date="2023-04-05")
    (tmp_path / "mod").mkdir()
    data = {"2023-04-05": {"rate": 1.2}, "2023-04-04": {"rate": None}, "2023-04-06": {"rate": 5}}
    (tmp_path / "mod/rbi_mmo_history.json").write_text(json.dumps(data))
    monkeypatch.setattr(study.feeds, "ROOT", tmp_path)
    assert dict(study._official(None, {key: source}, {key: spec})) == {key: [("2023-04-05", 1.2)]}
