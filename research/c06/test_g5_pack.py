"""Keep row dates and units separate from the file cut on both offline readers."""
import datetime as dt
import json
import os
from pathlib import Path

import pytest
from scripts.bundle import bundle
from scripts.deskpack import deskpack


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


@pytest.mark.skipif(not os.getenv("C06_CACHE"),reason="requires public brief")
def test_published_observation_dates(monkeypatch):
    doc=json.loads((Path(os.environ["C06_CACHE"])/"vol/brief.json").read_bytes())
    today=dt.date.fromisoformat(doc["as_of"])+dt.timedelta(days=1)
    pack,feed=read(monkeypatch,doc,today)
    assert pack.count("[through ")==24 and feed.count("[through ")==20 and feed.count("[observed ")==40
    for key in ("travelling_more","travelling_less"):
        for r in doc[key]:
            assert r["unit"]+" vs " in feed and "through "+r["end"] in feed
