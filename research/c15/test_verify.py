"""Audit a small scanner output, then damage one relationship at a time."""
import shutil

import pandas as pd
import pytest

from . import analysis, package, prepare, verify
from .test_scan import executables, run_small


@pytest.fixture(scope="module")
def published(tmp_path_factory, executables):
    root = tmp_path_factory.mktemp("audit")
    run_small(root, executables)
    out = root / "results"
    pd.DataFrame([dict(series=40, cell=40, tab="demo", metric="test", signal="DROP", direction=-1,
                       role="own", unit="%", band="90-95", cohort="extreme", part="demo")]).to_csv(
                           out / "cells.csv", index=False)
    cuts = prepare.cuts().loc[[1, 41]].copy()
    cuts.loc[41, ["label", "start", "end"]] = ["2017-2018", 2017, 2018]
    cuts.to_csv(out / "cuts.csv")
    a = pd.read_csv(out / "grid/demo/arms.csv.gz").iloc[0]
    pd.DataFrame([dict(period="study", cohort="extreme", tab="demo", first=a.start, last=a.end,
                       n2=58, n5=58, n10=57, dates=29, series=1)]).to_csv(out / "population.csv", index=False)
    analysis.build(root, parts=["demo"])
    return out


@pytest.fixture
def result(tmp_path, published):
    return shutil.copytree(published, tmp_path / "results")


def test_shards_census_and_checksums(result, monkeypatch, tmp_path):
    for path, xz in ((result / "grid/demo/arms.csv.gz", True), (result / "comparisons.csv.gz", False)):
        shards = package.split(path, path.parent, path.name.split(".")[0], 650, xz=xz)
        assert len(shards) > 1
        path.unlink()
    package.manifest(result)
    monkeypatch.setattr(verify, "BATCH", 1)
    census = tmp_path / "counts.csv"
    verify.main([str(result), "--workers", "1", "--census", str(census)])
    frame = pd.read_csv(census)
    assert frame.groupby("h").labels.sum().to_dict() == {2: 118, 5: 118, 10: 118}
    assert (frame["empty"] + frame.nonempty == frame.labels).all()
    assert (frame[list(verify.READS)].sum(axis=1) == frame.labels).all()
    assert (frame["empty"] + frame.nonempty_thin == frame.thin).all()
    shutil.copyfile(census, result / "census.csv")
    package.manifest(result)
    verify.verify(result, workers=1)
    with (result / "cuts.csv").open("a") as f:
        f.write("\n")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        verify.verify_hashes(result)


@pytest.mark.parametrize("name,field,value,message", [
    ("keys", "i2", None, "Missing or extra catalyst labels"),
    ("keys", "series", 39, "Unknown or misplaced"),
    ("keys", "i2", 118, "Invalid arm id"),
    ("keys", "i4+5", 1, "Impossible turn"),
    ("arms", "h", 5, "horizon"),
    ("arms", "first_dates", 50, "chronological split"),
    ("arms", "read", "thin", "Incorrect read"),
    ("base", "q25", 1000., "quartiles"),
    ("null", "beats5", 501, "Bad null count"),
    ("review", "unknown_n", 2, "Review differs"),
])
def test_grid_failure(result, name, field, value, message):
    path = result / f"grid/demo/{name}.csv.gz"
    data = pd.read_csv(path, float_precision="round_trip")
    data.at[0, field] = value
    data.to_csv(path, index=False)
    with pytest.raises(ValueError, match=message):
        verify.verify(result, workers=1, parts=["demo"])


def test_missing_null_and_extra_review(result):
    folder = result / "grid/demo"
    null = folder / "null.csv.gz"
    before = null.read_bytes()
    pd.read_csv(null).iloc[:-1].to_csv(null, index=False)
    with pytest.raises(ValueError, match="Missing rows"):
        verify.verify(result, workers=1, parts=["demo"])
    null.write_bytes(before)
    review = folder / "review.csv.gz"
    data = pd.read_csv(review, float_precision="round_trip")
    pd.concat([data, data.iloc[[0]]]).to_csv(review, index=False)
    with pytest.raises(ValueError, match="Extra rows"):
        verify.verify(result, workers=1, parts=["demo"])


def test_summary_changed(result):
    path = result / "comparisons.csv.gz"
    detail = pd.read_csv(path, float_precision="round_trip")
    detail.at[0, "dates20"] = not detail.at[0, "dates20"]
    detail.to_csv(path, index=False)
    with pytest.raises(ValueError, match="comparisons rows disagree.*dates20"):
        verify.verify(result, workers=1)
    path.unlink()
    count_path = result / "by_cut.csv"
    table = pd.read_csv(count_path)
    table.at[0, "cells"] += 1
    table.to_csv(count_path, index=False)
    with pytest.raises(ValueError, match="by_cut.csv differs"):
        verify.verify(result, workers=1)


def test_native_low_only_and_no_direction(result):
    cells = pd.read_csv(result / "cells.csv").assign(direction=0, band="<60", cohort="low")
    cells.to_csv(result / "cells.csv", index=False)
    for name in ("keys", "arms", "review", "null"):
        path = result / f"grid/demo/{name}.csv.gz"
        data = pd.read_csv(path, float_precision="round_trip")
        if name == "keys":
            data[verify.KEYS[1:]] = ""
        elif name == "null":
            data = data.iloc[:0]
        else:
            data = data.loc[data.arm == 1].assign(read="nothing", date_read="nothing", hit_pct="")
            if name == "review":
                data = data.loc[data.test == "all"].assign(all_read="nothing")
        data.to_csv(path, index=False)
    totals, counts = verify.verify(result, workers=1, parts=["demo"])
    assert totals.at["total", "logical_labels"] == 2
    assert totals.at["total", "distinct_nulls"] == 0
    assert counts["mode"].eq("unconditional").all() and counts.nothing.sum() == 6
