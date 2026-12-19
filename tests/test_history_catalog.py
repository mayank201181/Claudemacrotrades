"""A64 coverage checks. These tests contain no market observations."""
from datetime import date
import json
import re

from drivers_live import build as drivers
from history import catalog, country_feed
from hybrid import collect
from scripts import freshness
from scripts.trendlabels import trendlabels
from technicals import feeds, yield_feed
from vol import sources

ITEMS = catalog.universe()
BY_ID = {s["id"]:s for s in ITEMS}


def test_history_union_and_distinct_exposures():
    ids = set(BY_ID)
    assert len(ITEMS) == len(ids)
    assert len({(s["feed"], s["symbol"], s["tenor"]) for s in ITEMS}) == len(ids)
    assert set(json.loads((catalog.ROOT / "site/lib/chart-assets.json").read_text())) <= ids
    assert set(feeds.assets()) <= ids
    assert {r["asset"] for r in catalog.read_csv(catalog.ROOT / "technicals/coverage.csv")} <= ids
    energy = dict(WTI_FUT="WTI", BRENT_FUT="BRENT", NATGAS_FUT="NATGAS")
    aliases = {**collect.ALIASES, **energy, "COPPER": "CPER"}
    assert {aliases.get(k,k) for k in collect.inventory()} <= ids
    original = [row["id"] for row in catalog.read_csv(catalog.ROOT / "hybrid/original_catalog.csv")
                if row["id"] not in collect.DROPPED]
    assert {aliases.get(k,k) for k in original} <= ids
    assert sources.fx_universe() | sources.RATES | sources.METALS <= ids
    assert {energy.get(k,k) for k in sources.MARKETS} <= ids
    assert set(drivers.YAHOO) - {"NKY", "GOLD", "UST10"} <= ids
    names = dict(AS51="ASX200", NKY="N225", TWSE="TAIEX", GOLD="GOLD_FUT",
                 SILVER="SILVER_FUT", EUR10Y_AAA="EU10Y", JGB10Y="JP10Y")
    names.update({"UST"+t:"US"+t for t in ("2Y","5Y","10Y","30Y")})
    assert {names.get(a["id"],a["id"]) for a in trendlabels.ASSETS} <= ids
    assert {"LME_COPPER","COPPER","CPER","GOLD_FUT","XAUUSD","GLD","CSI300","CSI300_ETF",
            "USDPEN","USDCLP","USDCOP","DIFF_EUR","DIFF_JPY","US10Y","UST10_FUT"} <= ids
    for k in ("WTI","BRENT","NATGAS"):
        assert BY_ID[k]["roll_note"] and BY_ID[k+"_SPOT"]["feed"] == "eia"
    for code,(iid,_,_) in yield_feed.BONDS.items():
        assert BY_ID[code]["symbol"] == str(iid)
    assert not BY_ID["MOVE"]["second_feed"]


def test_history_search_calendars_and_feeds():
    for key,term in (("USDJPY","yen"),("DE10Y","bund 10y"),("XAUUSD","gold"),("KOSPI","kospi")):
        assert term in " ".join(BY_ID[key][s] for s in ("name","aliases","id")).lower()
    for s in ITEMS:
        assert re.fullmatch(r"[A-Z0-9_]+",s["id"])
        assert s["bar_type"] in {"close","ohlc"}
        assert s["unit"] in {"price","bp","%"}
        assert bool(s["second_feed"]) == bool(s["second_symbol"]) == bool(s["second"])
        if s["feed"] == "countries" and not s["symbol"].startswith("SEGVB"):
            assert s["symbol"] in country_feed.mapping()
        if s["second_feed"] == "countries":
            assert s["second_symbol"] in country_feed.mapping()
        if s["asset_class"] == "FX" and s["id"] != "DXY":
            assert s["feed"] in {"duka","nyhour","cross"}
            assert s["calendar"].split("+")[0] == "FX"
            assert not freshness.is_session(s["calendar"],date(2026,10,10))
        if s["feed"] == "yahoo":
            assert not s["symbol"].endswith("=X")
        if s["feed"] == "dtcc":
            assert s["symbol"] in ids_fx()
            assert s["id"] == s["symbol"]+"_IV_"+catalog.TENORS[s["tenor"]]
    for cal in {s["calendar"] for s in ITEMS}:
        assert freshness.prior_close(date(2026,12,13),cal,"daily") <= date(2026,12,12)


def ids_fx():
    return {s["id"] for s in ITEMS if s["asset_class"] == "FX"}


def test_country_curve_uses_only_dated_points(monkeypatch):
    def response(key, start, end):
        return [(date(2000+i,1,3), i/100) for i in range(3)]
    monkeypatch.setattr(country_feed,"_points",response)
    eligible = country_feed.closes(BY_ID["ID2Y"],"2001-01-01","2001-12-31")
    assert len(eligible)==1 and eligible[0][1:4]==[None]*3
    assert eligible[0][-1] == 1


def test_publisher_links_are_public_and_bound_to_the_series():
    from urllib.parse import urlsplit, parse_qsl
    for item in ITEMS:
        for name,role in (("source","source"), ("second","second_source"), ("prefix","prefix")):
            url = item[role+"_url"]
            assert bool(url) == bool(item[name]), (item["id"], role)
            if not url:
                continue
            path = urlsplit(url)
            assert path.scheme == "https" and path.hostname and path.path != "/"
            assert not path.username and not path.password and not path.fragment
            assert not any(re.search(r"key|token|sig|pass|credential|auth", k, re.I)
                           for k,_ in parse_qsl(path.query))
            assert item[role+"_note"].strip()
    assert BY_ID["US10Y"]["second_source_url"].endswith("/DGS10")
    assert "DEXJPUS" in BY_ID["USDJPY"]["prefix_url"]


def test_public_core_inputs_are_identifiers_and_references_only():
    for filename,fields in (
        ("benchmarks.csv","code country 2Y 5Y 10Y 30Y"),
        ("dtcc_tenors.csv","symbol sessions"),
        ("publishers_markets.csv","id role feed code url note"),
        ("publishers_reference.csv","id role feed code url note"),
    ):
        records = catalog.read_csv(catalog.HERE / filename)
        for row in records:
            assert list(row) == fields.split()
            if filename == "benchmarks.csv":
                assert all(not value or value.isdigit() for value in list(row.values())[2:])
            elif filename == "dtcc_tenors.csv":
                assert set(row["sessions"].split()) <= catalog.TENORS.keys()
            else:
                assert row["id"] in BY_ID and row["role"] in {"source","second_source","prefix"}
                assert not re.search(r"\d{4}-\d{2}-\d{2}[,\s]+[0-9.-]+[,\s]+[0-9.-]+",row["note"])
