"""Generated prices only. Exercise the runner boundary and public, price-free result."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import zipfile

import pandas as pd
import pytest

from scripts import close_consensus as cc, close_inputs as ci, close_receipt as cr
from scripts.desk_health import expected_session
from scripts.freshness import PRIMARY

SEED = 20261219
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=UTC)
CLOSE = cc.session(NOW)
D = CLOSE.isoformat()
KEY = random.Random(SEED).randbytes(32)  # synthetic test fixture only
RUN = dict(id=SEED, run_attempt=1, run_started_at=(NOW-timedelta(hours=1)).isoformat(),
           updated_at=NOW.isoformat(), status="completed", conclusion="success", head_branch="main",
           head_repository={"full_name": "example/fixture"}, event="workflow_dispatch")
RID = f"{SEED}-1"
PAIR = "USDJPY"


def fake(tab, rows, day=D, key=KEY):
    source = {"history": "duka", "drivers": "yahoo"}.get(tab, "technicals")
    data = {s: (day, source, False, level) for s, level in rows.items()}
    edition = RID if tab == "history" else sha256(tab.encode()).hexdigest()
    return cr.seal(tab, dict(edition=edition, rows=data), key, RID, NOW)


def documents():
    receipts, snapshots = {}, {}
    for tab in cr.TABS:
        doc = receipts[tab] = fake(tab, dict.fromkeys(cc.EXPECTED[tab], 1.))
        if tab != "history":
            snapshots[tab] = (doc["edition"], {k: (r["d"], r["src"], r["stale"]) for k, r in doc["rows"].items()})
    return snapshots, receipts


def test_registry_minimums_cover_all_existing_pairs():
    from drivers_live.build import YAHOO
    from history.extensions import universe
    from hybrid.collect import inventory
    from technicals.feeds import assets
    from vol.sources import fx_universe
    assert cc.CORE == {key for key in YAHOO if ci.pair(key)}
    assert cc.HYBRID <= set(inventory())
    assert cc.TECH <= set(assets())
    assert cc.VOL <= fx_universe()
    assert cc.VOL <= {s["id"] for s in universe() if s["feed"] in ("duka", "nyhour", "cross")}


def test_missing_drivers_target_is_partial_even_if_absent_from_both_inputs():
    for symbol in cc.CORE:
        snapshots, receipts = documents()
        del snapshots["drivers"][1][symbol], receipts["drivers"]["rows"][symbol]
        report = cc.report(NOW, CLOSE, snapshots, receipts)
        row = next(p for p in report["pairs"] if p["id"] == symbol)
        assert not report["complete"] and not report["daily"]
        assert row["status"] == "partial" and row["members"]["drivers"]["state"] == "missing"


def test_same_date_comparison_worst_pair_not_chained_and_no_price_leak():
    s, r = documents()
    d = cc.report(NOW, CLOSE, s, r)
    assert d["status"] == "ok" and d["counts"]["match"] == len(cc.VOL)
    assert len(d["verified"]) == 5 and d["complete"]
    # Adjacent moves 3bp and 3bp. Endpoints disagree by 6bp.
    for tab, bp in [("vol", 3), ("drivers", 6)]:
        r[tab]["rows"].update(fake(tab, {PAIR: math.exp(bp/10000)})["rows"])
        d = cc.report(NOW, CLOSE, s, r)
        p = next(p for p in d["pairs"] if p["id"] == PAIR)
        assert p["prices"] == ("near" if bp == 3 else "wide")
        assert d["alerts"] == int(bp == 6)
    assert ["technicals", "drivers"] in p["wide"] and ["vol", "drivers"] not in p["wide"]
    public = json.dumps(d)
    assert r["drivers"]["kid"] not in public and r["vol"]["rows"][PAIR]["equal"] not in public
    assert all(x not in public for x in ("center", "band", "edition", str(math.exp(6/10000))))


def test_week_comparison_requires_complete_same_members_even_with_an_alert():
    s, r = documents()
    prior = cc.report(NOW, CLOSE, s, r)
    prior["daily"][0].update(session=str(CLOSE-cc.WEEK), alerts=3)
    d = cc.report(NOW, CLOSE, s, r, {"ny17": prior})
    assert d["change_1w"] == -3
    prior["pairs"][0]["members"].pop("vol")
    assert cc.report(NOW, CLOSE, s, r, {"ny17": prior})["change_1w"] is None
    r["drivers"]["rows"].update(fake("drivers", {PAIR: 1.01})["rows"])
    del r["history"]["rows"][PAIR]
    d = cc.report(NOW, CLOSE, s, r)
    assert d["alerts"] == 1 and not d["complete"] and not d["daily"]
    del r["hybrid"]["rows"]["USDCNH"], s["hybrid"][1]["USDCNH"]
    d = cc.report(NOW, CLOSE, s, r)
    assert next(p for p in d["pairs"] if p["id"] == "USDCNH")["status"] == "partial"


@pytest.mark.parametrize("weeks", [0, 13, 26, 39])
def test_completed_ny_clock_and_singapore_roll(weeks):
    cut = datetime.fromisoformat(D+"T17:00").replace(tzinfo=cr.NY) - timedelta(weeks=weeks)
    assert cc.session(cut) == cut.date()
    assert cc.session(cut-timedelta(seconds=1)) < cut.date()
    due = expected_session(cut)
    assert due < cut.date()
    day = due.isoformat()
    r = {k: fake(k, {PAIR: 1.}, day) for k in cr.TABS}
    assert cc.evaluate(PAIR, {}, r, cut.date(), due)["status"] == "rolling"
    assert cc.evaluate(PAIR, {}, r, cut.date(), cut.date())["status"] == "stale"
    r["vol"]["rows"].update(fake("vol", {PAIR: 2.}, str(cut.date()))["rows"])
    check = cc.evaluate(PAIR, {}, r, cut.date(), cut.date())
    assert check["status"] == "dates" and check["prices"] == "unverified" and not check["wide"]


@pytest.mark.parametrize("tab", cr.TABS)
def test_main_run_artifact_selection_and_public_binding(tab, monkeypatch):
    run = dict(RUN, path=f".github/workflows/{tab}.yml")
    api = "https://api.github.com/repos/example/fixture"
    doc = fake(tab, {PAIR: 1.23})
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:
        z.writestr("ny17-receipt.json", json.dumps(doc))
    data = raw.getvalue()
    art = dict(name=f"ny17-{tab}-{RID}", id=123, expired=False, size_in_bytes=len(data),
               digest="sha256:"+sha256(data).hexdigest())

    def get(url, token):
        assert url.startswith(api+"/actions/")
        return {"artifacts":[art]} if "/artifacts" in url else {"workflow_runs":[run]}

    def read(req, timeout):
        assert req.full_url == api+"/actions/artifacts/123/zip"
        assert req.unredirected_hdrs and "Authorization" not in req.headers
        return io.BytesIO(data)

    monkeypatch.setattr(cc.urllib.request, "urlopen", read)
    r = doc["rows"][PAIR]
    snap = (doc["edition"], {PAIR:(D, r["src"], False)})
    args = [tab, snap, run, NOW, api, "fixture", get]
    assert cc.receipt(*args) == doc
    if tab != "history":
        with pytest.raises(ValueError):
            cc.receipt(tab, ("0"*64, snap[1]), *args[2:])
    run["conclusion"] = "failure"
    assert cc.receipt(*args) is None
    run["conclusion"] = "success"
    art["expired"] = True
    with pytest.raises(ValueError):
        cc.receipt(*args)


def test_separate_keys_never_create_price_split():
    s, r = documents()
    r["drivers"] = fake("drivers", {PAIR: 1.}, key=KEY[::-1])
    d = cc.report(NOW, CLOSE, s, r)
    assert d["key_change"] and d["status"] == "partial" and d["alerts"] == 0


@pytest.mark.parametrize("tab", ["hybrid", "vol"])
def test_noon_and_future_inputs_are_not_ny_closes(tmp_path, monkeypatch, tab):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    folder = tmp_path/("series" if tab == "hybrid" else "vol/ohlc")
    folder.mkdir(parents=True)
    rows = []
    for s, src in [(PAIR, "ny17-dukascopy"), ("EURUSD", "h10-noon")]:
        rows.append(dict(symbol=s, asset_class="fx", status="ok", stale=False, last_date=D,
                         fx_history="ny17-v1", fx_coverage=dict(last_date=D, latest_source=src)))
        pd.DataFrame(dict(date=[D, str(CLOSE+timedelta(days=3))], close=[1., 9.])).to_csv(folder/(s+".csv"), index=False)
    (tmp_path/PRIMARY[tab]).write_text(json.dumps(dict(universe=rows, as_of=D)))
    ci.public(tab, tmp_path, tmp_path)
    raw = json.loads(cr.private_file(tab).read_bytes())
    assert raw["rows"][PAIR][-1] == 1. and raw["rows"]["EURUSD"][-1] is None


@pytest.mark.parametrize("extra", [{"prefix":"unknown"}, {"failure_code":"failed"},
                                   {"quarantine":[{"action":"quarantine", "date":D}]}, {"prefix_last":D}])
def test_history_rejects_unverified_or_masked_fixes(extra, tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    ci.history([dict(id=PAIR, feed="duka", asset_class="FX")],
               dict(series=[dict(id=PAIR, last=D, **extra)], run=RID),
               {PAIR:dict(c=[1.], d=[D])}, [{}])
    assert json.loads(cr.private_file("history").read_bytes())["rows"][PAIR][-1] is None


def test_isolated_runner_emits_only_fixed_fields_and_removes_ephemeral_file(tmp_path, monkeypatch):
    import base64
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    run = dict(GITHUB_RUN_ID=str(SEED), GITHUB_RUN_ATTEMPT="1", RUNNER_TEMP=str(tmp_path),
               HYBRID_CACHE_KEY=base64.b64encode(KEY).decode())
    cr.stage("history", RID, {PAIR: (D, "duka", False, 1.23456789)})
    assert cr.private_file("history").stat().st_mode & 0o777 == 0o600
    p = subprocess.run([sys.executable, "-I", "-S", "scripts/close_receipt.py", "history"],
                       capture_output=True, env=run, check=True)
    assert not p.stdout and not p.stderr and not cr.private_file("history").exists()
    text = (tmp_path/"ny17-receipt.json").read_text()
    assert "1.23456789" not in text and run["HYBRID_CACHE_KEY"] not in text
    for tab in cr.TABS:
        job = Path(".github/workflows", tab+".yml").read_text()
        assert "python -I -S scripts/close_receipt.py "+tab in job
        assert "if: steps.ny17_receipt.outcome == 'success'" in job
        assert "path: ${{ runner.temp }}/ny17-receipt.json" in job
        assert "private-ny17-" not in job
