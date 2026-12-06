import gzip
import json
from pathlib import Path

import pytest

from countries import market_history as archive


def test_country_history_is_private_and_recoverable(tmp_path, monkeypatch):
    out = tmp_path
    hist = out / "hist"
    hist.mkdir()
    sample = {"u":"synthetic","f":"daily","p":[["2000-01-03",1.0]]}
    (hist / "japan.json").write_text(json.dumps({"yield_10y":sample,"unemployment":sample}))
    (out / "snapshot.json").write_text('{"series":{}}')
    (out / "countries.json").write_text('{"rows":[]}')
    with pytest.raises(ValueError):
        archive.audit(out)
    def unavailable(*args):
        raise IOError("simulated write failure")
    with pytest.raises(IOError):
        archive.publish(out, unavailable, lambda:"dummy")
    assert "yield_10y" in json.loads((hist / "japan.json").read_text())
    objects = {}
    def save(item,_token):
        country,digest,body = item
        objects[digest] = body
    archive.publish(out,save,lambda:"dummy")
    index = json.loads((out / "countries.json").read_text())
    receipt = index["privateHistory"]["japan"]
    assert receipt["keys"] == ["yield_10y"]
    assert "yield_10y" not in json.loads((hist / "japan.json").read_text())
    assert list(json.loads(gzip.decompress(objects[receipt["sha"]]))) == ["yield_10y"]
    archive.audit(out)
    public = json.loads((hist / "japan.json").read_text())
    for changed in ({**sample, "market_history": sample["p"]},
                    {**sample, "f": sample["p"]},
                    {**sample, "p": [["2000-01-03", sample["p"]]]}):
        (hist / "japan.json").write_text(json.dumps({"unemployment": changed}))
        with pytest.raises(ValueError):
            archive.audit(out)
    (hist / "japan.json").write_text(json.dumps(public))
    import io
    monkeypatch.setattr(archive,"token",lambda:"dummy")
    monkeypatch.setattr(archive,"urlopen",lambda req,timeout:io.BytesIO(objects[receipt["sha"]]))
    archive.restore(hist,out / "countries.json")
    assert json.loads((hist / "japan.json").read_text()) == {"yield_10y":sample,"unemployment":sample}
