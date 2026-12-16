"""Keep row dates and units separate from the file cut on both offline readers."""
import datetime as dt
import json
import os
from pathlib import Path

import pytest
from scripts.bundle import bundle
from scripts.deskpack import deskpack
from vol import audit, engine, publish


TODAY = dt.date.fromisoformat(str(20261216))
FRESH = (TODAY-dt.timedelta(days=1)).isoformat()
OLD = (TODAY-dt.timedelta(days=8)).isoformat()


def read(monkeypatch,vol,today):
    monkeypatch.setattr(bundle,"get",lambda *args:vol)
    monkeypatch.setattr(deskpack,"get",lambda *args:vol)
    out = []
    deskpack.vol(today,out,[])
    return "\n".join(out),"\n".join(bundle.vol(today)[1:])


def test_relative_units_and_row_dates(monkeypatch):
    row = dict(symbol="TEST",tenor=21,recent=40.,full=32.,unit="bp",sig=True,cohort="1Y",change_pct=25.)
    doc = dict(as_of=FRESH,iv_high=[dict(n=60,date=OLD,reading="TEST")],
               travelling_less=[dict(row,end=FRESH),dict(row,end=OLD),dict(row,end=None)])
    for text in read(monkeypatch,doc,TODAY):
        assert text.count(OLD)==2 and text.count(FRESH)==1
        assert text.count("STALE")==3 and text.count("bp vs ")==3
        assert "None" not in text


def test_report_unrelated_flags_separately(monkeypatch):
    def source(name):
        if name.endswith("corr_shift.json"):
            return {"pairs":21,"significant":4,"as_of":FRESH}
        return dict(as_of=FRESH,implied_gaps=[dict(realised_end=OLD,reading="PAIR")],
                    unusual_now=[dict(end=FRESH,reading="NEW")])
    monkeypatch.setattr(bundle,"get",source)
    text="\n".join(bundle.hybrid(TODAY))
    assert "4 unrelated" in text and "21 total" in text
    assert "PAIR [through "+OLD+": STALE" in text and "NEW [through "+FRESH in text


def test_two_clocks_and_legacy_ratio(monkeypatch):
    row = dict(n=60, date=FRESH, reading="RATIO")
    old = dict(row, reading=f"RATIO IV {OLD}, realised through {FRESH}.")
    for text in read(monkeypatch, dict(as_of=FRESH, iv_rv_low=[old, dict(row,iv_date=OLD),
                                         dict(row,iv_date=FRESH), dict(old,iv_date=FRESH)]), TODAY):
        assert text.count(f"{FRESH} RV:")==2
        assert text.count(f"IV {OLD}: STALE")==2


def test_validate_new_and_legacy_briefs(tmp_path):
    source = dict(current=dict(terminal_abs=1.,range=1.1,iv=6.1,ratio=.7,iv_rv=1.1,end=FRESH,iv_date=OLD),
                  percentiles={field:{"full":{"p":95.,"n":100}} for field in ("iv","iv_rv")},
                  provisional=None,swap={"n":10},iv_info={"provider":"DTCC CFTC FX cumulative","history_end":OLD})
    engine.dump(tmp_path/"assets"/"TEST.json",{"tenors":{"21":source}})
    top = dict(symbol="TEST",date=FRESH,unit="%",status="ok",stale=False)
    _,_,doc = publish.brief_and_coverage(tmp_path,[{"symbol":"TEST"}],dict(assets=[top],evolving=[]),FRESH)
    row = doc["iv_rv_high"][0]
    assert row["date"]==FRESH and row["iv_date"]==OLD
    audit.brief(doc,{"TEST"},False)
    row["iv_date"] = "invalid"
    with pytest.raises(ValueError):
        audit.brief(doc,{"TEST"},False)
    del row["iv_date"]
    audit.brief(doc,{"TEST"},False)


@pytest.mark.skipif(not os.getenv("C06_CACHE"),reason="requires public brief")
def test_published_observation_dates(monkeypatch):
    doc=json.loads((Path(os.environ["C06_CACHE"])/"vol/brief.json").read_bytes())
    today=dt.date.fromisoformat(doc["as_of"])+dt.timedelta(days=1)
    pack,feed=read(monkeypatch,doc,today)
    assert pack.count("[through ")==24 and feed.count("[through ")==20 and feed.count("[observed ")==40
    for text, cap in ((pack,4),(feed,10)):
        eligible=[r for key in ("iv_rv_high","iv_rv_low") for r in
                  [x for x in doc[key] if cap==10 or x["n"]>=60][:cap]]
        assert text.count(" RV:")==sum(", realised through " in r["reading"] for r in eligible)
    for key in ("travelling_more","travelling_less"):
        for r in doc[key]:
            assert r["unit"]+" vs " in feed and "through "+r["end"] in feed
