"""Synthetic CSV and BDS schema checks. No market observations or network."""

import io
import json
import zipfile

import pytest

from history import catalog, sources
from history import europe_benchmarks as feeds


@pytest.fixture(scope="module")
def specs():
    return {s["id"]: {**s, **feeds.route(s["id"])}
            for s in catalog.universe() if feeds.route(s["id"])}


@pytest.fixture
def ctx(specs):
    return sources.Context(specs.values(), "2001-01-01", "2001-01-05", True)


def test_only_issued_benchmarks(specs):
    assert set(specs) == {"DE2Y", "DE5Y", "DE10Y", "DE30Y", "IT5Y", "IT10Y", "IT30Y",
                          "UK5Y", "UK10Y", "FR5Y", "FR10Y"}
    for key, spec in specs.items():
        assert spec["unit"] == "bp" and spec["bar_type"] == "close"
        assert spec["calendar"] == ("GBP" if key.startswith("UK") else key[:2])
        assert spec["feed"] == "europe_benchmarks" and key not in feeds.BLOCKED
    for key in ("IT2Y", "FR30Y", "UK2Y", "ES10Y", "CH10Y", "CA30Y", "US10Y"):
        assert feeds.route(key) is None and feeds.BLOCKED[key]
    assert feeds.route("CRV_DE_GOV_10Y") is None


def _current_issue(symbol):
    return (f";{symbol};{symbol}_FLAGS\nEinheit;PROZENT;\n"
            "2001-01-01;7;\n2001-01-02;-1,25;Berichtigter Wert\n"
            "2001-01-03;.;Kein Wert vorhanden\n2001-01-04;2;Geschätzter Wert\n"
            "2001-01-05;0;\n2001-01-08;6;\n").encode("utf-8-sig")


@pytest.mark.parametrize(("key", "code"), [
    ("DE2Y", "A610.000000WT0202"), ("DE5Y", "A620.000000WT0505"),
    ("DE10Y", "A630.000000WT1010"), ("DE30Y", "A640.000000WT3030"),
])
def test_federal_issues(monkeypatch, ctx, specs, key, code):
    expected = f"BBSSY.D.REN.EUR.{code}.A"

    def download(url, **kw):
        if url.startswith(feeds.country_feed.SWEA):
            assert f"/DEGVB{key[2:]}/" in url
            return json.dumps([dict(date="2001-01-02", value=-1.25)]).encode()
        assert url.endswith(f"/BBSSY/D.REN.EUR.{code}.A?format=csv")
        return _current_issue(expected)
    monkeypatch.setattr(feeds.transport, "get_bytes", download)
    monkeypatch.setattr(feeds.country_feed.SWEA_CLIENT, "fetch", download)
    result = feeds.fetch(ctx, specs[key], "2001-01-02", "2001-01-05")
    assert [r[0] for r in result["primary"]] == ["2001-01-02", "2001-01-05"]
    assert all(r[1:4] == [None] * 3 for r in result["primary"])
    assert [r[4] for r in result["primary"]] == [-125, 0]
    assert result["secondary"] == (result["primary"][:1] if key in ("DE5Y", "DE10Y") else [])
    assert not any(result[f] for f in ("prefix", "rolls", "warnings"))


@pytest.mark.parametrize("key", ["FR5Y", "FR10Y", "UK5Y", "UK10Y"])
def test_international_bond_observations(monkeypatch, ctx, specs, key):
    symbol = ("GB" if key.startswith("UK") else "FR") + "GVB" + key[2:]
    calls = []

    def download(url, **kw):
        calls.append(url)
        return json.dumps([dict(date="2001-01-02", value=-0.5)]).encode()

    monkeypatch.setattr(feeds.transport, "get_bytes", download)
    monkeypatch.setattr(feeds.country_feed.SWEA_CLIENT, "fetch", download)
    result = feeds.fetch(ctx, specs[key], "1800-01-01", ctx.end)
    assert calls == [f"https://api.riksbank.se/swea/v1/Observations/{symbol}/1980-01-01/{ctx.end}"]
    assert result["primary"] == [["2001-01-02", None, None, None, -50]]
    assert not result["secondary"]


def test_german_comparison_failure_does_not_replace_primary(monkeypatch, ctx, specs):
    def download(url, **kw):
        if url.startswith(feeds.country_feed.SWEA):
            raise TimeoutError
        return _current_issue(specs["DE5Y"]["symbol"])
    monkeypatch.setattr(feeds.transport, "get_bytes", download)
    monkeypatch.setattr(feeds.country_feed.SWEA_CLIENT, "fetch", download)
    result = feeds.fetch(ctx, specs["DE5Y"], ctx.start, ctx.end)
    assert result["primary"] and not result["secondary"]
    assert result["warnings"] == ["second_unavailable"]


def test_swea_shared_host_budget():
    clock = [0.0]
    scheduler = feeds.country_feed.SweaTransport(
        monotonic=lambda: clock[0], sleep=lambda delay: clock.__setitem__(0, clock[0] + delay))
    scheduler.slot("api.riksbank.se")
    with pytest.raises(ValueError):
        scheduler.slot("example.org")
    assert clock[0] == 0
    for _ in range(5):
        scheduler.slot("api.riksbank.se")
    assert 60 < clock[0] < 62


@pytest.mark.parametrize("bad", ["tenor", "unit", "duplicate", "nonfinite"])
def test_reject_malformed_federal_issue(monkeypatch, ctx, specs, bad):
    row = specs["DE5Y"]
    raw = _current_issue(row["symbol"])
    payload = {
        "tenor": raw.replace(b"A620", b"A630"),
        "unit": raw.replace(b"PROZENT", b"BP"),
        "duplicate": raw + b"2001-01-02;1;\n",
        "nonfinite": raw.replace(b"-1,25", b"NaN"),
    }[bad]
    monkeypatch.setattr(feeds.transport, "get_bytes", lambda *a, **k: payload)
    with pytest.raises(ValueError):
        feeds.fetch(ctx, row, ctx.start, ctx.end)


def _daily_btp(*, wrong_label=False):
    output = io.BytesIO()
    legend = ["Object Type;Code;Description"]
    header = ["DATA_OSS"]
    for n in (30, 5, 10):  # deliberately not the original column order
        code = f"MFN_BMK.D.020.922.0.EUR.{200+n}"
        header.append(code)
        label = 3 if wrong_label and n == 10 else n
        legend.append(f"Time series;{code};Gross yield of benchmark {label}-year BTP")
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("BMK0200_LEGEND.csv", "\n".join(legend))
        z.writestr("BMK0200_DATA.csv", ";".join(header) +
                   "\n2001/01/05;1;2;3\n2001/01/04;;;\n2001/01/03;0;0;0\n")
    return output.getvalue()


def test_daily_btp_once_per_run(monkeypatch, ctx, specs):
    requests = []

    def download(url, **kwargs):
        requests.append(url)
        return _daily_btp()
    monkeypatch.setattr(feeds.transport, "get_bytes", download)
    monkeypatch.setattr(feeds.country_feed.SWEA_CLIENT, "fetch", download)
    for key, unit in [("IT5Y", 2), ("IT10Y", 3), ("IT30Y", 1)]:
        data = feeds.fetch(ctx, specs[key], ctx.start, ctx.end)["primary"]
        assert [r[0] for r in data] == ["2001-01-03", "2001-01-05"]
        assert data[-1][1:] == [None, None, None, unit * 100]
    assert len(requests) == 1 and requests[0].endswith("/ALL/CUBE/BANKITALIA/DIFF/BMK0200")
    with pytest.raises(ValueError, match="No eligible"):
        feeds.fetch(ctx, specs["IT10Y"], "2001-01-04", "2001-01-04")


def test_reject_wrong_italian_instrument(monkeypatch, ctx, specs):
    monkeypatch.setattr(feeds.transport, "get_bytes", lambda *a, **k: _daily_btp(wrong_label=True))
    with pytest.raises(ValueError, match="BMK0200"):
        feeds.fetch(ctx, specs["IT10Y"], ctx.start, ctx.end)
    with pytest.raises(ValueError, match="route"):
        feeds.fetch(ctx, {**specs["IT5Y"], "id": "IT10Y"}, ctx.start, ctx.end)


def test_all_existing_swedish_nodes_share_international_request_budget(monkeypatch, ctx):
    from history import curves
    calls = []
    def download(url, **kwargs):
        calls.append(url)
        return json.dumps([dict(date=ctx.end, value=len(calls))]).encode()
    monkeypatch.setattr(feeds.country_feed.SWEA_CLIENT, "fetch", download)
    for s in curves.universe():
        if s["id"].startswith("CRV_SE_GOV_"):
            result = curves.fetch(ctx, s, ctx.start, ctx.end)
            assert result["primary"][0][-1] == len(calls)
            assert "/" + s["symbol"] + "/" in calls[-1]
    assert len(calls) == 4
