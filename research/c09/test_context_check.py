"""Keep retrospective explanations tied to the precise, dated public accounts."""

import hashlib

import pytest

from context_check import check


def test_locator_ignores_scripts_markup_and_spacing(tmp_path):
    path = tmp_path / "example.htm"
    path.write_text(
        "<script>rising import costs</script>rising <i>im&shy;port</i>&nbsp;costs <!-- rising import costs -->"
    )
    row = dict(
        id="A",
        decision="2004-01-01",
        url="https://www.federalreserve.gov/example.htm",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        locator="rising import costs",
    )
    assert check(tmp_path, [row, dict(row, id="B")]) == (2, 1)
    with pytest.raises(ValueError, match="Check citation"):
        check(tmp_path, [dict(row, locator="lower prices")])
    with pytest.raises(ValueError, match="Check citation"):
        check(tmp_path, [row, dict(row, sha256="0" * 64)])
    path.write_text("rising import costs")
    with pytest.raises(ValueError, match="differs"):
        check(tmp_path, [row])


def test_locator_must_be_unique(tmp_path):
    path = tmp_path / "example.htm"
    path.write_text("same paragraph\nsame paragraph")
    row = dict(
        id="A",
        decision="2004-01-01",
        url="https://www.federalreserve.gov/example.htm",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        locator="same paragraph",
    )
    with pytest.raises(ValueError, match="Check citation"):
        check(tmp_path, [row])
