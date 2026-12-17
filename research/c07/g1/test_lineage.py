"""Public boundary, historical revision replay and outage clocks for G1-14."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from hybrid.official_yields import TREASURY_PROVIDER
from technicals import lineage
from technicals.audit import audit_output
from technicals.indicator_publish import build_token
from technicals.publish import publish, encoded
from technicals.sovereign_tail import NATIVE

END = pd.offsets.Week(weekday=4).rollback(pd.Timestamp(str(20261217)))
NEXT = END + pd.offsets.BDay()
RATES = Path("technicals/base_rates.csv")


def sample():
    index = pd.bdate_range(end=END, periods=340, name="date")
    step = np.arange(len(index))
    c = 100 + step*0.05 + np.sin(step/12)
    return pd.DataFrame({"open":c-.1, "high":c+.2, "low":c-.2, "close":c, "source":NATIVE}, index=index)


def release(root, frame, at, output="public"):
    vault, out = root/"private", root/output
    folder = vault/"states"
    folder.mkdir(parents=True, exist_ok=True)
    row = dict(asset="US10Y", asset_class="Rates", status="unavailable", expected=str(at.date()),
               last="", first="", rows=0, last_week="", reason="offline")
    if frame is not None:
        end = frame.index[-1]
        frame.to_csv(folder/"US10Y.csv")
        row.update(first=str(frame.index[0].date()), last=str(end.date()), rows=len(frame),
                   last_week=str(pd.offsets.Week(weekday=4).rollback(end).date()), status="fresh")
    pd.DataFrame([row]).to_csv(vault/"coverage.csv", index=False)
    stamp = at.tz_localize("UTC").isoformat()
    publish(vault, out, RATES, str(at.date()), stamp)
    audit_output(out)
    shard = json.loads((out/"indicator-assets/US10Y.json").read_bytes())
    return shard["lineage"], shard["rows"]


def test_revisions_do_not_borrow_an_appended_close(tmp_path, monkeypatch):
    from scripts.deskpack import deskpack
    frame = sample()
    start, _ = release(tmp_path, frame, END)
    older = frame.index[-103]
    frame.loc[older, "source"] = "Untrusted provider payload"
    frame.loc[END] = [None, None, None, 1.0, TREASURY_PROVIDER]
    frame.loc[NEXT, ["close", "source"]] = [999.0, TREASURY_PROVIDER]
    report, cells = release(tmp_path, frame, NEXT)
    assert report["previous"] == start["stamp"] and report["kernel"] == start["kernel"]
    all_dates, month = (report["windows"]["D"][h] for h in ("ALL","1M"))
    assert all_dates["prior"] == start["windows"]["D"]["ALL"]["now"]
    assert all_dates["now"]["full"] == len(frame)-2 and all_dates["now"]["close_only"] == 2
    assert all_dates["first_change"] == str(older.date())
    assert month["first_change"] == str(END.date()) and month["prior"]["last"] == str(END.date())
    assert month["now"]["sources"] == ["Investing benchmark", "US Treasury par curve"]
    assert "Untrusted" not in json.dumps(report) and "Source unverified" in all_dates["now"]["sources"]
    assert "sma535" in month["effect"]["changed"] and "ichimoku" in month["effect"]["availability"]
    assert cells["sma535"]["D"][1] == "bull"  # new observation has undone the revision
    assert report["windows"]["W"]["ALL"]["now"]["close_only"] == 1
    index = json.loads((tmp_path/"public/indicators.json").read_bytes())
    monkeypatch.setattr(deskpack, "get", lambda *args: index)
    digest = deskpack.technical_checks(NEXT.date())
    assert f"US10Y {NEXT.date()} first edit {older.date()}" in digest and f"prior close {END.date()}" in digest
    assert "states changed" in digest and len(digest.encode()) < 550
    assert release(tmp_path, frame, NEXT)[0] == report
    assert release(tmp_path, frame, NEXT + pd.Timedelta(hours=1))[0]["windows"]["D"]["ALL"]["first_change"] is None


def test_retained_acquisition_does_not_advance_and_unmatched_history_is_hidden(tmp_path):
    original, _ = release(tmp_path, sample(), END)
    held, _ = release(tmp_path, None, NEXT)
    assert held == original and held["stamp"][:10] == str(END.date())
    path = tmp_path/"private/indicator-lineage/US10Y.json.gz"
    path.write_bytes(b"corrupt")
    missing, _ = release(tmp_path, None, NEXT + pd.Timedelta(hours=1))
    assert missing["windows"] == {} and missing["stamp"] == held["stamp"]


def test_retreating_week_preserves_daily_revision_and_digest(tmp_path):
    frame = sample()
    old, _ = release(tmp_path, frame, END)
    frame.loc[END, ["open","high","low","close"]] += 1
    frame.loc[NEXT] = frame.loc[END]
    frame = frame.drop(frame.index[-3])
    report, _ = release(tmp_path, frame, NEXT)
    d, w = (report["windows"][tf]["ALL"] for tf in ("D","W"))
    assert d["prior"] == old["windows"]["D"]["ALL"]["now"] and d["effect"]
    assert w["prior"] is w["first_change"] is w["effect"] is None
    index = json.loads((tmp_path/"public/indicators.json").read_bytes())
    assert index["assets"][0]["input_change"]["first"] == d["first_change"] == str((END-pd.offsets.BDay()).date())
    repeat, _ = release(tmp_path, frame, NEXT + pd.Timedelta(hours=1))
    assert not repeat["windows"]["D"]["ALL"]["first_change"]


def test_publish_guard_rejects_nested_leaks_even_with_recomputed_generation(tmp_path):
    report, cells = release(tmp_path, sample(), END)
    out = tmp_path/"public"
    index = json.loads((out/"indicators.json").read_bytes())
    for change in ({"extra":[1]}, {"sources":["opaque source"]}, {"full":True}, {"vintage":"oops"}):
        modified = deepcopy(report)
        modified["windows"]["D"]["ALL"]["now"].update(change)
        meta = index["assets"][0]
        meta["lineage_id"] = lineage.identifier(modified)
        with pytest.raises(ValueError, match="lineage"):
            lineage.audit(modified, meta, index["snapshot_utc"])
    # The release hash covers the report through the asset's digest.
    assert build_token(index, {"US10Y":cells}) != index["build_id"]
    assert b'"close":' not in encoded(report) and b'"open":' not in encoded(report)


def test_verified_chart_can_supply_a_retained_pre_lineage_card(tmp_path):
    import csv
    from technicals.chart_archive import make_shard
    original, _ = release(tmp_path, sample(), END)
    vault, out = tmp_path/"private", tmp_path/"public"
    with (vault/"coverage.csv").open() as f:
        row = next(csv.DictReader(f))
    meta = json.loads((out/"indicators.json").read_bytes())["assets"][0]
    make_shard(vault, out, {**row, "unit":"bp"}, meta)
    (vault/"indicator-lineage/US10Y.json.gz").unlink()
    assert release(tmp_path, None, NEXT)[0] == original


def test_kernel_change_and_future_cache_withhold_attribution(tmp_path, monkeypatch):
    frame = sample()
    old, _ = release(tmp_path, frame, END)
    frame.loc[END, ["open", "high", "low", "close"]] += 1
    monkeypatch.setattr(lineage.retained, "spec_hash", lambda asset: "1"*64)
    revised, _ = release(tmp_path, frame, END + pd.Timedelta(hours=2))
    assert revised["previous_kernel"] == old["kernel"] and revised["kernel"] != revised["previous_kernel"]
    history = revised["windows"]["D"]["ALL"]
    assert history["first_change"] and history["effect"] is None
    with pytest.raises(ValueError, match="older snapshot"):
        release(tmp_path, sample(), END + pd.Timedelta(hours=1))
    older, _ = release(tmp_path, sample(), END + pd.Timedelta(hours=1), "isolated")
    assert older["previous"] is None and older["windows"]["D"]["ALL"]["prior"] is None
    assert release(tmp_path, frame, END + pd.Timedelta(hours=3))[0]["previous"] == revised["stamp"]


def test_no_vault_writer_can_follow_a_link_into_public_output(tmp_path):
    for d in ("private", "public"):
        (tmp_path/d).mkdir()
    (tmp_path/"private/indicator-lineage").symlink_to(tmp_path/"public", target_is_directory=True)
    with pytest.raises(ValueError, match="lineage directory"):
        release(tmp_path, sample(), END)
    assert not list((tmp_path/"public").iterdir())
