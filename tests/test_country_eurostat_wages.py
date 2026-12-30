"""Lines moved from late international copies to the publisher on 30 Dec 2026: Eurostat wages and permits, SECEX exports."""
import csv
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "countries"))
sys.path.insert(0, str(ROOT / "countries" / "mod"))
import a36_br_trade as br  # noqa: E402
import detail_micro  # noqa: E402

with open(ROOT / "countries/source_map.csv", encoding="utf-8", newline="") as f:
    MAP = {(r["country"], r["indicator"]): r for r in csv.DictReader(f)}

WAGES = {("Euro area", "hourly_earnings"): ("EA21", "C"), ("Euro area", "hourly_earnings_all"): ("EA21", "B-N"),
         ("Germany", "hourly_earnings_all"): ("DE", "B-N"), ("France", "hourly_earnings_all"): ("FR", "B-N"),
         ("Spain", "hourly_earnings_all"): ("ES", "B-N")}
PAGE = ("<p>Comércio Exterior Brasileiro - Novembro/2026 US$ bilhões (FOB) <b>35,0</b> Exportações <b>27,4</b> "
        "Importações <b>62,4</b> Corrente de Comércio <b>+ 7,7</b> Saldo Comercial</p>").encode()


@pytest.mark.parametrize("line,want", WAGES.items())
def test_wages_ask_for_their_own_area_and_sector(line, want):
    row = MAP[line]
    geo, sector = want
    assert json.loads(row["params"])["keys"] == {"geo": geo}
    assert f"geo={geo}&" in row["url"] and f"nace_r2={sector}&" in row["url"] and "lcstruct=D11&" in row["url"]


def test_one_area_is_picked_from_a_shared_reply():
    body = json.dumps({"id": ["geo", "time"], "size": [2, 2], "value": {"0": 1.0, "1": 2.0, "2": 3.0},
                       "dimension": {"geo": {"category": {"index": {"DE": 0, "FR": 1}}},
                                     "time": {"category": {"index": {"2026-Q2": 0, "2026-Q3": 1}}}}}).encode()
    pick = lambda c: detail_micro.parse(body, {"params": json.loads(MAP[(c, "hourly_earnings_all")]["params"])})
    assert pick("Germany") == [("2026-06-30", 1.0), ("2026-09-30", 2.0)]
    assert pick("France") == [("2026-06-30", 3.0)]


def test_secex_exports_and_balance_come_from_their_own_figures():
    assert br.headline(PAGE, "exports") == ("2026-11-30", 35.0)
    assert br.headline(PAGE) == ("2026-11-30", 7.7)


def test_secex_history_joins_only_when_it_agrees(monkeypatch):
    row = {"params": json.loads(MAP[("Brazil", "exports")]["params"])}
    monkeypatch.setattr(br, "request", lambda *a, **k: b"")
    monkeypatch.setattr(br, "history", lambda body, flow: {"2026-10-31": 33.21, "2026-11-30": 35.03})
    assert br.parse(PAGE, row)[-1] == ("2026-11-30", 35.03)
    monkeypatch.setattr(br, "history", lambda body, flow: {"2026-11-30": 34.2})
    with pytest.raises(ValueError):
        br.parse(PAGE, row)
    row["params"]["flow"] = "imports"
    with pytest.raises(ValueError):
        br.parse(PAGE, row)


def test_india_gateway_refusal_is_asked_again(monkeypatch):
    import fetch_all
    calls = []

    def reply(key, raw=None):
        calls.append(key)
        ok = len(calls) > 1
        return (b"{}", {"http": 200}) if ok else (b"", {"http": 400, "error": "HTTP 400", "retryable": True})

    monkeypatch.setattr(fetch_all, "request_body", reply)
    monkeypatch.setattr(fetch_all, "sleep", lambda s: None)
    key = ("GET", "https://api.mospi.gov.in/api/nas/getNASData?x=1", "{}", "null")
    out = fetch_all.get_batches([key], 1, None)
    assert out[key][1]["http"] == 200 and len(calls) == 2


def test_only_the_india_gateway_400_is_marked_for_another_try(monkeypatch):
    import fetch_all

    class Reply:
        status_code, headers, content = 400, {}, b"<html>400 Bad Request</html>"

    def refuse(self, method, url, **kw):
        reply = Reply()
        reply.url = url
        return reply

    monkeypatch.setattr(fetch_all.requests.Session, "request", refuse)
    monkeypatch.setattr(fetch_all, "_space", lambda host: None)
    for url, want in (("https://api.mospi.gov.in/x", True), ("https://example.org/x", None)):
        _, meta = fetch_all.request_body(("GET", url, "{}", "null"))
        assert meta["http"] == 400 and meta.get("retryable") is want
