"""Report integrity is independent of the option filters and hourly coverage."""
import csv
import io
import zipfile

import pytest

from hybrid import dtcc_tape as tape, dtcc_weekly as weekly
from vol import dtcc

DAY = "2026-12-11"


def archive(folder, body):
    path = folder / dtcc.raw_name(DAY)
    csvfile = io.StringIO()
    writer = csv.writer(csvfile)
    writer.writerow([aliases[0] for aliases in tape.FIELDS.values()])
    for row in body:
        writer.writerow(row)
    with zipfile.ZipFile(path, "w") as f:
        f.writestr(path.stem + ".csv", csvfile.getvalue())
    return path


# A structurally meaningful correction, with no eligible original option.
CORRECTION = [dict(id="1", action="CORR", event="TRAD").get(k, "") for k in tape.FIELDS]


@pytest.mark.parametrize("body", [[], [["short"]], [[""] * len(tape.FIELDS)]])
def test_hybrid_retries_bad_body_before_verifying_withdrawals(tmp_path, monkeypatch, body):
    archive(tmp_path, body)
    monkeypatch.setattr(weekly, "configure_pairs", lambda: {})
    status = weekly.refresh(tmp_path, DAY, days=1, archives=tmp_path)
    assert not status["complete"] and status["pending_days"] == [DAY]
    assert status["errors"] and not status["verified_days"]
    archive(tmp_path, [CORRECTION])
    retry = weekly.refresh(tmp_path, DAY, days=1, archives=tmp_path)
    assert retry["complete"] and retry["verified_days"] == [DAY]
    assert retry["new_marks"] == 0


@pytest.mark.parametrize("body", [[], [["short"]], [[""] * len(tape.FIELDS)]])
def test_vol_keeps_prior_day_on_parse_failure(tmp_path, body):
    path = archive(tmp_path, body)
    dest = tmp_path / "day.json.gz"
    dest.write_bytes(b"prior")
    *_, error = dtcc.reprocess((path, DAY, dest))
    assert error and dest.read_bytes() == b"prior"
    archive(tmp_path, [CORRECTION])
    assert dtcc.reprocess((path, DAY, dest)) == (DAY, 1, 0, None)
