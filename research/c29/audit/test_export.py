"""Offline checks against the published CSVs. No source cache or git objects required."""

import csv
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from diary import diary


def read(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def one(rows, **filters):
    found = [row for row in rows if all(row[k] == v for k, v in filters.items())]
    assert len(found) == 1, (filters, len(found))
    return found[0]


def table(header, name="verdict.md"):
    lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
    i = next(i for i, line in enumerate(lines) if line.startswith("| " + header + " |"))
    width = lines[i].count("|")
    rows = []
    for line in lines[i + 2 :]:
        if not line.startswith("|"):
            break
        assert line.count("|") == width
        rows.append([value.strip().replace("−", "-") for value in line.split("|")[1:-1]])
    assert rows
    return rows


def rounded(cell, raw, digits=2):
    value = float(cell.replace(",", "").replace("*", ""))
    # CSV results have eight significant figures.
    assert abs(value - float(raw)) <= 0.5 * 10 ** (-digits) + 1e-6, (cell, raw)


def test_delivery():
    verdict = (ROOT / "verdict.md").read_text().splitlines()
    assert len(verdict) <= 200
    assert all(x.endswith("<br>") for x in verdict[:4]) and verdict[4] and not verdict[5]
    charts = {x.name for x in ROOT.glob("*.png")}
    assert len(charts) == 3
    assert set(re.findall(r"!\[[^]]*\]\(([^)]+)\)", "\n".join(verdict))) == charts
    for source in ROOT.rglob("*.md"):
        for target in re.findall(r"\[[^]\n]+\]\(([^)\n]+)\)", source.read_text()):
            link = target.strip("<>").split("#")[0]
            if link and "://" not in link:
                assert (source.parent / link).exists(), (source, link)
    prior = read("prior_research.csv")
    assert len(prior) == 20
    assert all(all(r.values()) and "pending" not in r["does_our_result_agree"].lower() for r in prior)


def test_research_card():
    data = json.loads((ROOT / "codex_research.json").read_text())
    fields = "topic headline n base_rate caveat assets as_of grade why_rejected"
    assert set(data) == set(fields.split())
    r = one(
        read("tests.csv"), lens="usd", scope="type", flow="hedge_quarter", condition="all", window="day"
    )
    assert data["grade"] == r["grade"]
    assert data["as_of"] == "2026-12-24"
    assert data["n"] == int(r["n"])
    assert data["base_rate"] == float(r["matched_hit"])
    assert f"{float(r['hit']):.0%}" in data["headline"]
    for prefix in ("fit_", "hold_"):
        assert f"{float(r[prefix + 'gross']):+.1f}".replace("-", "−") in data["headline"]


def test_grade_table():
    tests = [r for r in read("tests.csv") if r["grade"] == "A"]
    rows = table("Market hypothesis")
    market = ["US30Y_TIPS", "CAD", "USD", "CA10Y", "FR10Y"]
    assert len(tests) == len(rows) == len(market)
    for key, cells in zip(market, rows):
        r = one(tests, market=key)
        _, _, n, gc, shifted, fit, hold, worst, q, choice = cells
        assert (r["fit_choice"] == "True") == choice.startswith("Selected")
        assert int(n) == int(r["n"])
        for value, k in zip(
            [*gc.split("/"), shifted, fit, hold, worst],
            ["gross", "cost", "matched", "fit_net", "hold_net", "worst_net"],
        ):
            rounded(value, r[k])
        rounded(q, r["q"], 3)


def test_ranking_examples():
    rows = table("Type and direction tested")
    orders = (
        "year_remit official_repo lock_end index_constituent index_local gsci_roll japan_fye "
        "hedge_quarter hedge_month super_quarter lunar us_tax bond_auction index_extension bond_settlement"
    ).split()
    ranked = [r for r in read("ranking.csv") if r["lens"] in ("usd", "local")]
    assert len(rows) == len(orders)
    assert Counter(r["conclusion"] for r in ranked) == {
        "no fit, calendar only": 128,
        "does not clear": 31,
    }
    for flow, cells in zip(orders, rows):
        r = one(ranked, flow=flow)
        _, endpoints, n, gc, fit, hold, worst, grade = cells
        assert grade == r["grade"]
        assert ("*" in n) == (min(int(r["fit_n"]), int(r["hold_n"])) < 10)
        assert int(n.replace(",", "").strip("*")) == int(r["n"])
        for v, field in zip(endpoints.split("→"), ("entry", "exit")):
            rounded(v, r[field], 0)
        for v, field in zip(
            [*gc.split("/"), fit, hold, worst], ["gross", "cost", "fit_net", "hold_net", "worst_net"]
        ):
            rounded(v, r[field])


def test_timing_examples():
    times = read("timing.csv")
    rows = table("Hypothesis")
    refs = [
        ("year_remit", "usd", "*"),
        ("lunar", "usd", "*"),
        ("hedge_month", "usd", "*"),
        ("hedge_quarter", "usd", "*"),
        ("dividend", "usd", "*"),
        ("dividend", "reference", "*"),
        ("index_extension", "local", "US10Y"),
    ]
    assert len(rows) == len(refs)
    for (flow, lens, market), cells in zip(refs, rows):
        r = one(
            times,
            scope="type" if market == "*" else "market",
            flow=flow,
            lens=lens,
            market=market,
            condition="all",
        )
        _, n, steps, peak, over, periods = cells
        assert int(n.replace(",", "")) == int(r["n"])
        assert over.lower() == r["over_early"]
        rounded(peak, r["peak"])
        for value, key in zip(
            [*steps.split("/"), *periods.split("/")],
            ["first_positive_step", "half_day", "peak_day", "fit_half_day", "hold_half_day"],
        ):
            if value.strip() == "unavailable":
                assert r[key] == ""
            else:
                assert int(value) == float(r[key])


def test_dividend_examples():
    rows = table("Payment currency")
    assert len(rows) == 7
    tests = read("tests.csv")
    for m, n, usd, peers, hit, cost, _ in rows:
        key = dict(scope="market", market=m, flow="dividend", condition="all", window="day")
        r = one(tests, lens="reference", **key)
        residual = one(tests, lens="ref_peer", **key)
        assert int(n.replace(",", "")) == int(r["n"]) == int(residual["n"])
        rounded(usd, r["gross"])
        rounded(peers, residual["gross"])
        rounded(cost, r["cost"])
        for value, field in zip(hit.split("/"), ("hit", "matched_hit")):
            rounded(value.strip().rstrip("%"), float(r[field]) * 100, 0)


def test_calendar_display():
    rows = read("upcoming.csv")
    assert all(all("\n" not in s for s in r.values()) for r in rows)
    assert diary(rows) == (ROOT / "calendar.md").read_text()
    coverage = read("coverage.csv")
    headings = table("Asset", "completeness.md")
    assert len(headings) == 5
    for key, cells in zip(("fx", "bond", "equity", "commodity", None), headings):
        hist = [r for r in coverage if key is None or r["asset_class"] == key]
        live = [r for r in rows if key is None or r["asset_class"] == key]
        actual = [sum(int(r[k]) for r in hist) for k in ("records", "big", "no_move", "unresolved")]
        actual.append(len(live))
        actual.extend(
            sum(r[k] != "not published" for r in live)
            for k in ("amount", "foreign_share", "turnover_multiple")
        )
        assert actual == [int(s.replace(",", "").strip("*")) for s in cells[1:]]
    assert sum(int(r["market_size_n"]) >= 10 for r in rows) == 256
    assert sum(int(r["same_size_n"]) >= 10 for r in rows) == 638
    assert len(set(r["date"] for r in rows)) == 57


def test_market_coverage():
    requested = read("requested_markets.csv")
    markets = read("markets.csv")
    assert len(requested) == 56
    for line in requested:
        r = one(markets, market=line["market"])
        assert r["full_ohlc"] == line["primary_ohlc"]
        assert int(line["primary_ohlc"]) or int(line["other_ohlc"])
        assert r["n_z"] == line["usable_z"]
        assert r["mark_clock"] == line["clock"]
        if line["coverage"] == "unverified FX cut":
            assert line["usable_z"] == "0"
            assert "Excluded" in line["note"]
