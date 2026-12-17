"""Synthetic country releases only, including mixed-cadence and revision hazards."""
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
import json
import math
import random
from statistics import stdev

import pytest

from countries import attention_scan as scan
from countries.fetch_all import metrics, shift_months
from countries.market_history import slug
from research.c11 import check_countries


def edition(*, name="cpi_yoy", country="India", freq="monthly", count=125, missing=(),
            age=12, block="inflation", unit="% y/y", state="ok", values=None):
    end = date(2015, 9, 30)
    dates = [shift_months(end, -k * (3 if freq == "quarterly" else 1))
             if freq in ("monthly", "quarterly") else
             end - timedelta(days=k * (7 if freq == "weekly" else 1))
             for k in reversed(range(count))]
    rng = random.Random(20261217)
    if values is None:
        values = [round(rng.gauss(0, 1), 2) for _ in dates[:-1]] + [998877.125]
    points = [[d.isoformat(), v] for k, (d, v) in enumerate(zip(dates, values)) if k not in missing]
    source = dict(country=country, indicator=name, unit=unit, frequency=freq, state=state)
    source.update(metrics(points, source))
    row = dict(c=country, b=block, i=name, d=source["observation_date"], f=freq, st=state,
               u=unit, v=round(source["value"], 4 if abs(source["value"]) < 10 else 2),
               pcts=source["percentile"], note="this free text must stay out")
    day = end + timedelta(days=age)
    doc = dict(rows=[row], as_of=day.isoformat(), fetch_utc=datetime.combine(day, time(), UTC).isoformat())
    return row, source, dict(f=freq, u=unit, p=points), doc


def write_inputs(root, fixture):
    r, s, h, doc = fixture
    (root / "hist").mkdir(exist_ok=True)
    (root / "hist" / f"{slug(r['c'])}.json").write_text(json.dumps({r["i"]: h}))
    data = {k: doc[k] for k in ("as_of", "fetch_utc")}
    data["series"] = {r["c"] + "/" + r["i"]: s}
    (root / "countries.json").write_text(json.dumps(doc))
    (root / "snapshot.json").write_text(json.dumps(data))


def test_read_only_india_and_derived_output(tmp_path):
    r, s, h, doc = fixture = edition()
    write_inputs(tmp_path, fixture)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    report = scan.build(tmp_path)
    assert before == {p: p.read_bytes() for p in before}
    assert report["count"] == len(report["rows"]) == 1  # one item, two candidate metrics
    assert report["as_of"] == doc["as_of"] and report["built_at"] == doc["fetch_utc"]
    row = report["rows"][0]
    assert row["id"] == "India|cpi_yoy" and row["link"] == "?view=countries"
    assert row["signal"] == "EXTREME HIGH" and row["pctl"] == 100
    assert row["x"]["years"] == 10 and row["x"]["n"] == 119
    assert row["x"]["metric"] == "print" and row["obs_date"] == r["d"]
    assert row["age"] > 0 and not row["stale"]  # monthly reference periods arrive later
    encoded = json.dumps(report, allow_nan=False)
    assert r["note"] not in encoded and str(s["value"]) not in encoded and '"p":' not in encoded
    assert "CPI y/y" in row["label"] and "10y" in row["reason"]
    assert not r.get("surprise") and "surprise" not in encoded


def test_prior_only_monthly_move_and_missing_releases():
    r, s, h, doc = fixture = edition(count=67, missing=(19,))
    row = next(scan.candidates(*fixture))
    assert row["x"]["years"] == 5
    assert row["x"]["n"] == 58
    assert row["chg_1w_sd"] is None
    # Preserve the omitted month. Neither adjacent move is a valid monthly change.
    prior = h["p"][-59:-1]
    deltas = [y - x for (a, x), (b, y) in zip(prior, prior[1:])
              if shift_months(date.fromisoformat(a), 1).isoformat() == b]
    expected = (s["value"] - prior[-1][1]) / stdev(deltas)
    assert row["chg_1m_sd"] == pytest.approx(expected, abs=.001)
    gap = next(scan.candidates(*edition(missing=(123,))))
    assert gap["chg_1m_sd"] is None and gap["x"]["n"] == 118
    assert not list(scan.candidates(*edition(count=16)))


def test_quarterly_change_can_lead_a_middle_print(tmp_path):
    values = [round(k / 10 + .05 * math.sin(k), 4) for k in range(44)] + [2.71]
    fixture = edition(freq="quarterly", name="core_cpi_mom", count=45, unit="% q/q", values=values)
    r, s, h, doc = fixture
    reading, moved = scan.candidates(*fixture)
    assert reading["signal"] is None and moved["signal"] == "EXTREME LOW"
    assert moved["x"]["metric"] == "change_3m"
    assert moved["x"]["comparison_date"] == h["p"][-2][0] in moved["reason"]
    assert moved["chg_1w_sd"] is moved["chg_1m_sd"] is None
    assert "q/q" in moved["label"] and "3m change" in moved["label"]
    write_inputs(tmp_path, fixture)
    assert scan.build(tmp_path)["rows"] == [moved]
    s["comparison_date"] = h["p"][-3][0]  # mismatched date cannot be reused for this move
    assert list(scan.candidates(*fixture)) == [reading]


@pytest.mark.parametrize("warning", ["pending", "policy_check", "lag"])
def test_tab_warning_stays_stale(warning):
    r, s, h, doc = fixture = edition()
    r[warning] = "pending release"
    assert all(row["stale"] for row in scan.candidates(*fixture))


def test_source_clocks_and_calendar_miss():
    assert next(scan.candidates(*edition(state="retained")))["stale"]
    assert next(scan.candidates(*edition(age=76)))["stale"]
    assert next(scan.candidates(*edition(freq="weekly", age=22)))["stale"]
    assert not next(scan.candidates(*edition(freq="quarterly", block="credit", age=210)))["stale"]
    assert next(scan.candidates(*edition(freq="quarterly", age=210)))["stale"]
    r, s, h, doc = fixture = edition(freq="daily", count=400, block="markets", name="fx_fix",
                                    unit="INR per USD", age=1)
    assert next(scan.candidates(*fixture))["stale"]  # missing local-session check
    doc["sessions"] = {"INR": [doc["as_of"]]}
    r.update(session="INR", lag_sessions=0, session_status="fresh")
    current = next(scan.candidates(*fixture))
    assert not current["stale"] and current["x"]["instrument"] == "USDINR"
    assert current["x"]["stale_after"] > doc["fetch_utc"]
    r["lag_sessions"] = 1
    assert next(scan.candidates(*fixture))["stale"]


def test_future_hidden_and_mismatched_editions(tmp_path):
    assert not list(scan.candidates(*edition(age=-1)))
    assert not list(scan.candidates(*edition(name="rates_curve_policy_rate")))
    r, s, h, doc = fixture = edition()
    h["p"][-1][1] += .01  # revised history at the same date
    assert not list(scan.candidates(*fixture))
    r, s, h, doc = fixture = edition()
    s["unit"] = "unrelated measure"
    assert not list(scan.candidates(*fixture))
    r, s, h, doc = fixture = edition()
    h["p"][24][1] = float("nan")
    assert not list(scan.candidates(*fixture))
    r, s, h, doc = fixture = edition()
    r["pcts"]["10"] = 20
    assert not list(scan.candidates(*fixture))
    write_inputs(tmp_path, fixture)
    doc["as_of"] = r["d"]
    (tmp_path / "countries.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="edition mismatch"):
        scan.build(tmp_path)


def test_semimonthly_no_cross_half_shift():
    days = [date(2015, m, d) for m in range(1, 5) for d in (15, 28)]
    inputs = [(d, i) for i, d in enumerate(days) if i != 5]
    grid, lags = scan.slots(inputs, "semimonthly")
    assert lags == (None, 2)
    assert [v for _, v in grid] == [0, 1, 2, 3, 4, None, 6, 7]


def test_monthly_rate_comparison_unavailable_after_series_break():
    r, s, h, doc = fixture = edition(country="Japan", name="interbank_3m", unit="% p.a.")
    r["rate_context"] = {"basis": "monthly mean"}
    row = next(scan.candidates(*fixture))
    assert "monthly avg" in row["label"] and row["chg_1m_sd"] is None
    stamp, prior = h["p"][-2]
    r["rate_context"].update(date=stamp, bp=round((s["value"] - prior) * 100, 4))
    assert next(scan.candidates(*fixture))["chg_1m_sd"] > 0


def test_public_recheck_rejects_revised_history_and_drifted_transforms(tmp_path, monkeypatch):
    r, s, h, doc = edition(country="Japan", name="interbank_3m", unit="% p.a.")
    spec = dict(country=r["c"], indicator=r["i"], frequency=r["f"], unit=r["u"], module="markets",
                url="https://sdmx.oecd.org/synthetic", method="GET", discover=False, discover_second=False,
                params={"kind": "sdmx"})
    monkeypatch.setattr(check_countries.feeds, "get_batches", lambda *_: pytest.fail("offline replay"))
    body = b"TIME_PERIOD,OBS_VALUE\r\n" + b"".join(f"{d},{v}\r\n".encode() for d, v in h["p"])
    digest = sha256(body).hexdigest()
    s.update(source_url=spec["url"], module=spec["module"], evidence_sha256=digest)
    key = r["c"], r["i"]
    path = tmp_path / (digest + ".body")
    args = ([spec], {key: s}, doc["as_of"], tmp_path)
    appended = body + (doc["as_of"] + ",1234.5\r\n").encode()
    path.write_bytes(appended)
    assert check_countries.direct(*args)[key] == list(map(tuple, h["p"]))
    path.write_bytes(appended.replace(b"\r\n", b"\n"))
    assert check_countries.direct(*args) == {}
    path.write_bytes(body)
    s["three_month_change"] += .1
    assert check_countries.direct(*args) == {}


def test_unverified_survey_and_mixed_identity():
    r, s, h, doc = fixture = edition(name="bank_lending_survey", country="United Kingdom")
    r["survey"] = {"concept_warning": True}
    assert next(scan.candidates(*fixture))["stale"]
    s["indicator"] = "other_survey"
    assert not list(scan.candidates(*fixture))


def test_count_one_global_line_and_limit_to_fifty_current(tmp_path):
    records = [edition(name=f"synthetic_{i}") for i in range(51)]
    records += [edition(name="carried", state="retained")]
    records += [edition(name="fao_food_price_index", country=c) for c in ("India", "Canada")]
    header = {k: records[0][3][k] for k in ("as_of", "fetch_utc")}
    series, histories = {}, {}
    for r, s, h, _ in records:
        series[r["c"] + "/" + r["i"]] = s
        histories.setdefault(slug(r["c"]), {})[r["i"]] = h
    (tmp_path / "hist").mkdir()
    for country, data in histories.items():
        (tmp_path / "hist" / f"{country}.json").write_text(json.dumps(data))
    (tmp_path / "countries.json").write_text(json.dumps(dict(header, rows=[x[0] for x in records])))
    (tmp_path / "snapshot.json").write_text(json.dumps(dict(header, series=series)))
    doc = scan.build(tmp_path)
    assert doc["count"] == 53
    assert len(doc["rows"]) == 50 and not any(r["stale"] for r in doc["rows"])


def test_one_jump_for_identical_publisher_fix_only(tmp_path):
    rows, series, histories = [], {}, {}
    for name in ("fx_fix", "fx_usd"):
        r, s, h, doc = edition(country="Australia", name=name, freq="daily", count=400,
                               block="markets", unit="AUD per USD", age=1)
        r.update(session="XECB", lag_sessions=0, session_status="fresh")
        s.update(source_url="https://example.invalid/fixing", evidence_sha256="b"*64)
        rows.append(r)
        series["Australia/" + name] = s
        histories[name] = h
    doc.update(rows=rows, sessions={"XECB": [doc["as_of"]]})
    (tmp_path / "hist").mkdir()

    def scan_ids():
        snapshot = {k: doc[k] for k in ("as_of", "fetch_utc")}
        (tmp_path / "countries.json").write_text(json.dumps(doc))
        (tmp_path / "snapshot.json").write_text(json.dumps(dict(snapshot, series=series)))
        (tmp_path / "hist/australia.json").write_text(json.dumps(histories))
        return [item["id"] for item in scan.build(tmp_path)["rows"]]

    assert scan_ids() == ["Australia|fx_fix"]
    rows[0]["lag_sessions"] = 1
    assert scan_ids() == ["Australia|fx_usd"]  # prefer the current alert
    s["evidence_sha256"] = "a"*64
    assert len(scan_ids()) == 2
    s["evidence_sha256"] = "b"*64
    s["source_url"] += "/other"
    assert len(scan_ids()) == 2
    s["source_url"] = series["Australia/fx_fix"]["source_url"]
    histories["fx_fix"]["p"][0][1] += .01
    assert len(scan_ids()) == 2
