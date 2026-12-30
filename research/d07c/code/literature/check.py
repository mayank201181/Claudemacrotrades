"""Verify the D07b prefix and every D07c citation. No network unless --fetch."""
import argparse
import csv
from collections import Counter
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
LIT = ROOT / "literature"
PREFIX_BYTES = 16617
PREFIX_SHA = "96a92c2e35f1d44b2e8ab6e9101ce38dc384be8805aae596d2731b813a69af01"
TASK_DATE = date(2026, 12, 21)
SOURCES = {"cdn.cboe.com", "www.bis.org", "www.nber.org", "www.rba.gov.au", "arxiv.org",
           "raw.githubusercontent.com"}
SEARCH = SOURCES | {"api.github.com", "www.federalreserve.gov", "www.aqr.com"}


def digest(payload):
    return sha256(payload).hexdigest()


def evidence(url, payload):
    """Keep binary and pinned files exact. Ignore navigation changes in article HTML."""
    if urlsplit(url).netloc == "raw.githubusercontent.com":
        return digest(payload)
    if url.endswith(".pdf") or "/pdf/" in url:
        assert payload.startswith(b"%PDF"), url
        return digest(payload)
    from lxml.html import fromstring

    if "/papers/" in url:
        section = "page-header__intro-inner"   # NBER abstract
    elif "/digest/" in url:
        section = "article-content"            # NBER Digest
    else:
        assert "/speeches/" in url
        section = "text__component"            # BIS speech
    page = fromstring(payload.decode("utf-8"))
    blocks = page.xpath('//div[@class=$c]', c=section)
    body = " ".join(" ".join(b.text_content().split()) for b in blocks)
    assert len(body) > 200, url
    return digest(body.encode("utf-8"))


def check_receipt(row, hosts):
    parsed = urlsplit(row["url"])
    assert parsed.scheme == "https" and parsed.netloc in hosts
    assert row["item"] in {"1", "3", "4"}
    stamp = datetime.fromisoformat(row["fetched_utc"])
    assert stamp.utcoffset() == timedelta() and stamp.date() == TASK_DATE
    assert int(row["bytes"]) > 0 and re.fullmatch("[0-9a-f]{64}", row["sha256"])


def check():
    assert __debug__, "Run without -O"
    raw = (ROOT / "prior_research.csv").read_bytes()
    assert digest(raw[:PREFIX_BYTES]) == PREFIX_SHA, "Changed D07b prefix"
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    assert list(rows[0]) == ["item", "title", "authors", "year", "URL",
                             "sample", "method", "headline_result"]
    assert all(all(row.values()) and None not in row for row in rows)
    assert len({row["URL"] for row in rows}) == len(rows)
    new = rows[37:]
    assert Counter(r["item"] for r in new) == {"1": 11, "3": 7, "4": 8}
    with (LIT / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = list(csv.DictReader(stream))
    refs = {}
    for r in sources:
        check_receipt(r, SOURCES)
        assert r["status"] == "200" and r["locator"]
        assert re.fullmatch("[0-9a-f]{64}", r["evidence_sha256"])
        assert re.fullmatch("(UK|AU|KR)[0-9]{2}", r["ref"])
        if r["url"].startswith("https://raw.githubusercontent.com/"):
            assert re.fullmatch("[0-9a-f]{40}", urlsplit(r["url"]).path.split("/")[3])
        if r["role"] == "study":
            assert r["ref"] not in refs
            refs[r["ref"]] = (r["item"], r["url"])
        else:
            assert r["role"] == "support" and refs[r["ref"]][0] == r["item"]
    assert list(refs.values()) == [(r["item"], r["URL"]) for r in new]
    with gzip.open(LIT / "search.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        search = list(csv.DictReader(stream))
    for r in search:
        check_receipt(r, SEARCH)
    assert {r["key"]: r["status"] for r in search if r["status"] != "200"} == {
        "fedifdp": "403", "ramsden": "404", "repo_CMMrestat-TimeVaryingUncertainty": "404"}
    assert len({r["url"] for r in search + sources}) == len(search) + len(sources)
    print(f"Literature: D07b bytes verified, {len(new)} additions, "
          f"{len(sources)} supporting receipts, {len(search)} discovery receipts")
    return sources


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def verify_sources(sources, fetch):
    cache = Path(os.environ["D07_WORK"]).resolve() / "literature"
    assert not cache.resolve().is_relative_to(ROOT.parents[1]), "Use an external D07_WORK"
    if fetch:
        cache.mkdir(parents=True, exist_ok=True)
    opener = build_opener(NoRedirect())
    for row in sources:
        path = cache / (row["sha256"] + ".raw")
        if path.exists() or not fetch:
            payload = path.read_bytes()
        else:
            # Only source receipts with original HTTP 200. No searches or failed URLs.
            with opener.open(row["url"], timeout=45) as response:
                assert response.status == 200
                payload = response.read(35 * 1024 * 1024)
        if digest(payload) != row["sha256"]:
            assert row["sha256"] != row["evidence_sha256"], row["url"]
            print(row["ref"], "HTML changed, comparing published article text")
        assert evidence(row["url"], payload) == row["evidence_sha256"], row["url"]
        if fetch and not path.exists():
            path.write_bytes(payload)
    print(f"Literature: verified {len(sources)} source payloads or article bodies")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cache", action="store_true", help="verify external D07_WORK contents")
    mode.add_argument("--fetch", action="store_true", help="fetch missing cited inputs and check")
    options = parser.parse_args()
    if not __debug__:
        parser.error("assertions required")
    citations = check()
    if options.cache or options.fetch:
        verify_sources(citations, options.fetch)
