"""No raw scratch data in a published package. Every shard stands on its own."""
import gzip
import lzma

import pytest

from . import package


@pytest.mark.parametrize("xz", [True, False])
def test_header_roundtrip_and_deterministic_manifest(tmp_path, xz):
    source, target = tmp_path / "source.gz", tmp_path / "results"
    header = b"series,description\n"
    rows = [f"{i},alpha beta\n".encode() for i in range(21)]
    source.write_bytes(gzip.compress(header + b"".join(rows)))
    for trial in (1, 2):
        shards = package.split(source, target, "arms", 29, xz=xz)
        assert len(shards) > 2
        output = []
        for file in shards:
            with (lzma.open if xz else gzip.open)(file, "rb") as stream:
                assert stream.readline() == header
                output.extend(stream)
        assert output == rows
        package.manifest(target)
        check = package.digest(target / "SHA256SUMS")
        if trial == 1:
            expected = check
        else:
            assert expected == check
    (target / "private.bin").write_bytes(b"unrelated")
    with pytest.raises(ValueError, match="Unexpected"):
        package.manifest(target)


def test_reject_truncation(tmp_path):
    source = tmp_path / "bad.gz"
    source.write_bytes(gzip.compress(b"x\n42"))
    with pytest.raises(ValueError, match="Truncated"):
        package.split(source, tmp_path / "out", "arms", 10, xz=False)


def test_explorer_is_only_html(tmp_path):
    page = tmp_path / "explorer.html"
    page.write_text("<!doctype html>")
    package.manifest(tmp_path)
    assert (tmp_path / "SHA256SUMS").read_text() == package.digest(page) + "  explorer.html\n"
    (tmp_path / "scratch.html").write_text("not for release")
    with pytest.raises(ValueError, match="Unexpected"):
        package.manifest(tmp_path)
