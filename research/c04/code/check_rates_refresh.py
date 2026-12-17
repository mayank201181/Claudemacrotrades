"""Offline UK10Y rollover checks using a private three-response BoE capture.

Run `python check_rates_refresh.py WORK` with the original private workspace.
Only temporary copies are changed. No request leaves this process.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

if __package__:
    from . import rates_source as rates
else:
    import rates_source as rates


def _files(root):
    return {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*.csv")}


def _expect(error, fragment, fn):
    try:
        fn()
    except error as exc:
        assert fragment in str(exc), str(exc)
    else:
        raise AssertionError(f"Expected {error.__name__} containing {fragment!r}")


def run(work: Path) -> bool:
    work = Path(work).resolve()
    stamp = pd.Timestamp((work / "raw/as_of.txt").read_text().strip()).tz_convert("UTC")
    cutoff = stamp + pd.Timedelta(weeks=1)
    original = rates.Archive(work / "raw/rates", stamp, False)
    urls = rates._uk_urls(rates._expected("UK", stamp))
    source = {u: original.read(u) for u in urls}
    digests = {u: sha256(v).hexdigest() for u, v in source.items()}
    assert len(digests) == 3
    complete = pd.concat([pd.read_csv(BytesIO(b), dtype=str) for b in source.values()])
    complete = complete.drop_duplicates("DATE", keep="last")
    expected = (work / "core/bars/UK10Y.csv").read_bytes()
    next_url = rates._uk_urls(rates._expected("UK", cutoff))[-1]
    assert next_url != urls[-1]
    data = pd.read_csv(work / "core/sources_rates.csv", dtype=str).fillna("")
    non_uk = [r for r in data.itertuples() if r.url not in source]

    def seed(folder, when=cutoff, include_uk=False):
        archive = rates.Archive(folder / "raw/rates", when, False)
        for r in non_uk:
            body = (work / "raw/rates" / r.path).read_bytes()
            assert sha256(body).hexdigest() == r.sha256
            archive.retain(r.url, body, r.fetched_utc)
        if include_uk:
            for url, body in source.items():
                archive.retain(url, body, original.seen[url]["fetched_utc"])
        (folder / "raw/as_of.txt").write_text(when.isoformat() + "\n")
        return archive

    def build(folder, previous=None, when=cutoff):
        return rates.build(folder / "raw/rates", folder / "core", when, True, prior=previous)

    def replay(folder, when=cutoff):
        rates.build(folder / "raw/rates", folder / "again", when, False)
        assert _files(folder / "core") == _files(folder / "again")
        ledger = pd.read_csv(folder / "core/sources_rates.csv")
        for r in ledger.itertuples():
            assert sha256((folder / "raw/rates" / r.path).read_bytes()).hexdigest() == r.sha256
        assert (folder / "core/bars/UK10Y.csv").read_bytes() == expected

    # Freeze all non-UK bytes and the US archive year even over a year boundary.
    # This is a UK acquisition exercise. Never synthesize a Treasury observation.
    old_us = rates._us
    with (TemporaryDirectory(prefix="rates-rollover-") as temp,
          patch("socket.socket.connect", side_effect=AssertionError("Network during offline test")),
          patch.object(rates, "_us", lambda store, when: old_us(store, stamp)),
          patch.object(rates.requests, "get") as get):
        root = Path(temp)
        rates.build(work / "raw/rates", root / "base", stamp, False)
        for f, digest in _files(root / "base").items():
            assert sha256((work / "core" / f).read_bytes()).hexdigest() == digest, f
        get.assert_not_called()
        print("PASS  Base replay matches every rates output")

        fresh = root / "fresh"
        seed(fresh)
        get.return_value = SimpleNamespace(status_code=200, content=source[urls[-1]])
        build(fresh, work)
        replay(fresh)
        assert [c.args[0] for c in get.call_args_list] == [next_url]
        print("PASS  Only the open IUDMNPY period was requested")

        fixed = seed(root / "partial", stamp)
        for url in urls[:-1]:
            fixed.retain(url, source[url], original.seen[url]["fetched_utc"])
        fresh_partial = root / "refreshed"
        seed(fresh_partial)
        get.reset_mock()
        build(fresh_partial, root / "partial")
        replay(fresh_partial)
        assert [c.args[0] for c in get.call_args_list] == [next_url]
        print("PASS  A closed-period-only cache also supports a fresh capture")

        blocked = root / "blocked"
        archive = seed(blocked)
        get.reset_mock()
        get.return_value = SimpleNamespace(status_code=403)
        row = build(blocked, work).set_index("asset").loc["UK10Y"]
        assert row["status"] == "stale" and "HTTP 403" in row.detail and "STALE" in row.detail
        assert str(row["last"]) == pd.read_csv(BytesIO(expected)).date.iloc[-1]
        assert [c.args[0] for c in get.call_args_list] == [next_url]
        assert json.loads((archive.root / "uk10y_refusal.json").read_text())["error"] == "HTTP 403"
        for url, digest in digests.items():
            assert sha256(archive.read(url)).hexdigest() == digest
            assert archive.seen[url]["fetched_utc"] == original.seen[url]["fetched_utc"]
        get.reset_mock()
        replay(blocked)
        get.assert_not_called()
        print("PASS  HTTP 403 retains dated observations, receipts and explicit failure on replay")

        chained = root / "chained"
        later = cutoff + pd.Timedelta(weeks=1)
        seed(chained, later)
        row = build(chained, blocked, later).set_index("asset").loc["UK10Y"]
        assert stamp.isoformat() in row.detail and "HTTP 403" in row.detail
        replay(chained, later)
        get.assert_not_called()
        print("PASS  Chained archive retains the original vintage without another live call")

        empty = root / "empty"
        seed(empty)
        for _ in range(2):
            _expect(RuntimeError, "staged/history/UK10Y.csv", lambda: build(empty))
        assert [c.args[0] for c in get.call_args_list] == [urls[0]]
        get.reset_mock()
        print("PASS  No archive after refusal gives an actionable error and no retry")

        staged = empty / "staged/history/UK10Y.csv"
        staged.parent.mkdir(parents=True)
        complete.rename(columns={"IUDMNPY": "close"}).to_csv(staged, index=False)
        _expect(ValueError, "DATE,IUDMNPY", lambda: build(empty))
        complete.to_csv(staged, index=False)
        row = build(empty).set_index("asset").loc["UK10Y"]
        assert "Staged BoE" in row.detail
        staged.unlink()
        replay(empty)
        get.assert_not_called()
        print("PASS  Official staged format only, self-contained replay after original removal")

        revised = root / "revised"
        revised_archive = seed(revised, later)
        staged = revised / "staged/history/UK10Y.csv"
        staged.parent.mkdir(parents=True)
        complete.to_csv(staged, index=False)
        row = build(revised, blocked, later).set_index("asset").loc["UK10Y"]
        assert "Staged BoE" in row.detail and "HTTP 403" not in row.detail
        assert (revised_archive.root / "uk10y_refusal.json").exists()
        replay(revised, later)
        get.assert_not_called()
        print("PASS  New staged bytes take precedence without dropping an existing host refusal")

        broken, check = root / "broken", root / "check"
        previous = seed(broken, stamp, include_uk=True)
        seed(check)
        previous.path(urls[0]).write_bytes(source[urls[0]] + b"\n")
        _expect(ValueError, "digest mismatch", lambda: build(check, broken))
        _expect(ValueError, "predate", lambda: build(check, chained))
        archive.path(urls[-1]).write_bytes(source[urls[-1]] + b"\n")
        _expect(ValueError, "digest mismatch", lambda: replay(blocked))
        get.assert_not_called()
        print("PASS  Damaged prior or replay bytes and future priors are rejected")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    run(**vars(parser.parse_args()))
