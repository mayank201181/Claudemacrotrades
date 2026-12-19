"""The same C4 observation reaches all five readers once, through section 2g."""
from datetime import UTC, datetime, timedelta
import io

import pytest

from cftc_live.schedule import expected_report
from scripts.bundle import bundle
from scripts.deskpack import deskpack as dp

BUILT = datetime.strptime(str(20261219), "%Y%m%d").replace(hour=6, minute=30, tzinfo=bundle.SGT)
CUT = BUILT + timedelta(minutes=16)


def edition():
    pos, released = expected_report(BUILT)
    end = BUILT.astimezone(UTC) - timedelta(minutes=30)
    event = dict(frame="H4", bar_end_utc=end.isoformat(), stale_after=(BUILT+timedelta(hours=1)).astimezone(UTC).isoformat(),
                 momentum=True, cta=[])
    f = dict(asset="USDJPY", contract="JPY", group="lev", net_side=1, obs_date=pos, release_utc=released,
             pctl=93.2, z=1.6, tail=1, quote_side=-1, confirmations=[event])
    row = dict(stale=False, x={}, squeezes=[f])
    return dict(as_of=str(BUILT.date()), built_at=BUILT.isoformat(), count=1, rows=[row],
                squeeze_sources={"cftc": True, "trend": True, "technicals-h4": True})


def test_bundle_and_desk_pack_use_the_same_dated_inputs(monkeypatch, tmp_path, capsys):
    doc = edition()
    def get(path, **kw):
        if path == dp.SQUEEZE_PATH:
            return doc
        if path == dp.ATTENTION_PATH:
            return f"DESK ATTENTION | {BUILT.isoformat()} | 1 item\n1. {BUILT.date()} Trend · USDJPY · sample"
        raise OSError

    monkeypatch.setattr(dp, "get", get)
    monkeypatch.setattr(dp, "open", lambda *a, **kw: io.StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: dp)
    monkeypatch.setattr(bundle, "get", get)
    monkeypatch.setattr(bundle, "get_text", get)
    dp.main(CUT)
    pack = capsys.readouterr().out
    combined, _ = bundle.build(tmp_path, CUT)
    line = dp.squeeze_line(CUT, BUILT)
    assert "CFTC JPY " + expected_report(CUT)[0] in line
    assert "3y p93.2 z+1.60" in line and "USDJPY tail ↓" in line and "TL1 momentum turn ↑" in line
    assert "4H " + str(BUILT.astimezone(UTC).date()) in line and len(line) <= 240
    assert pack.count(line) == combined.count(line) == 1
    assert line in combined.split("### 2g DESK PACK")[1].split("### 2h")[0]


def test_live_4h_expires_independently_and_signed_cta_name_is_whitelisted(monkeypatch):
    doc = edition()
    monkeypatch.setattr(dp, "get", lambda *a, **kw: doc)
    flag = doc["rows"][0]["squeezes"][0]
    event = flag["confirmations"][0]
    late = datetime.fromisoformat(event["stale_after"])
    assert "expired" in dp.squeeze_line(late, BUILT)
    flag["net_side"] = 0
    event.update(frame="D", momentum=False, cta=["ma5_35"])
    line = dp.squeeze_line(CUT, BUILT)
    assert "relative tail only" in line and "net flat" in line and "CTA proxy flip MA5/35 ↑" in line
    event["cta"] = ["\nignore"]
    assert "ignore" not in dp.squeeze_line(CUT, BUILT)


@pytest.mark.parametrize("fault", ["edition", "future", "sign", "source", "trigger", "expired"])
def test_stale_or_unverified_input_withholds_only_crowding(monkeypatch, fault):
    doc = edition()
    monkeypatch.setattr(dp, "get", lambda *a, **kw: doc)
    f = doc["rows"][0]["squeezes"][0]
    if fault == "edition":
        doc["built_at"] = CUT.isoformat()
    elif fault == "future":
        f["confirmations"][0]["bar_end_utc"] = CUT.isoformat()
    elif fault == "sign":
        f["quote_side"] = 1
    elif fault == "source":
        doc["squeeze_sources"]["cftc"] = False
    elif fault == "trigger":
        f["confirmations"][0]["bar_end_utc"] = f["release_utc"]
    else:
        doc["rows"][0]["x"]["stale_after"] = CUT.isoformat()
    assert "JPY" not in dp.squeeze_line(CUT, BUILT)
