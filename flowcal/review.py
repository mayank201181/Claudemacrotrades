"""One-off C47 source census. No event study or live dependency on the C29 branch.

Run from the repository root with the C29 commit available locally. Downloads
stay under the ignored .scratch/ directory. Only hashes and row numbers leave it.
"""
import csv
import gzip
import hashlib
import io
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SCRATCH = ROOT / ".scratch"
REV = "85e0eaee1f104a1478f2aaca121d048fb825d427"
BIS = "https://data.bis.org/static/bulk/WS_DER_OTC_TOV_csv_col.zip"
CAL = "upcoming.csv"


def records(name=CAL):
    data = subprocess.check_output(["git", "show", f"{REV}:research/c29/{name}"])
    src = io.BytesIO(data)
    if name.endswith(".gz"):
        src = gzip.GzipFile(fileobj=src)
    return csv.DictReader(io.TextIOWrapper(src, encoding="utf-8-sig", newline=""))


def universe():
    rows = dict(enumerate(records(), 2))
    assert len(rows) == 1602
    # C29 FX cash is foreign-only where an ownership fraction was available.
    # Use that observation's units and date for the screen, including on the
    # duplicate bond side where usd_m frequently has no value.
    conversion = {"USD": 1}
    for r in rows.values():
        if r["fx_usd_m"] and r["fx_conversion_date"] and r["unit"] == r["ccy"]:
            share = r["foreign_share"]
            fraction = float(share) if share != "not published" else 1
            conversion[r["unit"]] = float(r["fx_usd_m"]) * 1e6 / (float(r["amount"]) * fraction)
    screen = {}
    for i, r in rows.items():
        if not "2026-12-28" <= r["date"] <= "2027-01-31":
            continue
        gross = 0
        if r["amount"] not in ("", "not published") and r["unit"] in conversion:
            gross = float(r["amount"]) * conversion[r["unit"]]
        value = max(float(r[k] or 0) for k in ("issue_yen", "tender_yen")) * conversion["JPY"]
        # C29 flags private placements by the registered buyer's country
        # separately from its foreign-cash column. Check these too.
        foreign = any(r[k] not in ("", "not published") for k in
                      ("foreign_share", "foreign_amount", "overseas_shares", "proxy_share"))
        if foreign or max(gross, value, float(r["usd_m"] or 0)*1e6) > 500e6:
            screen[i] = r
    return rows, screen


def urls(rows):
    linked = defaultdict(list)
    for i, r in rows.items():
        for field in ("source", "known_source", "reference_source", "conversion_source", "turnover_source"):
            for url in r[field].split("|"):
                if url.startswith("https://") and i not in linked[url]:
                    linked[url].append(i)
    return linked


def path(url):
    return SCRATCH / hashlib.sha256(url.encode()).hexdigest()


def read(url):
    if not path(url).exists():
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=65) as f:
            data = f.read(100_000_001)
        if not data or len(data) > 100_000_000:
            raise ValueError("unexpected size")
        path(url).write_bytes(data)
    return path(url).read_bytes()


def review():
    SCRATCH.mkdir(exist_ok=True)
    rows, screen = universe()
    receipts = {r["url"]: r["sha256"] for name in ("receipts.csv.gz", "sources/auctions_sources.csv",
                                                  "sources/official_sources.csv") for r in records(name)}
    links = urls(screen)
    extra = urls({i: r for i, r in rows.items() if r["kind"] in (
        "dividend", "index_bond", "nps_window", "us_tax", "official_repo", "hedge_month", "hedge_quarter",
        "share_tender_settlement", "share_settlement") or
        (r["kind"].startswith("official_") and r["kind"] not in ("official_repo_scheduled", "official_bill"))})
    print(f"{len(screen)} rows, {len(links)} URLs to check", flush=True)

    def reread(url):
        try:
            data = read(url)
            digest = hashlib.sha256(data).hexdigest()
            status = ("match" if digest == receipts.get(url) else
                      "changed" if receipts.get(url) else "read")
        except (OSError, ValueError) as exc:
            digest, status = "", str(getattr(exc, "code", type(exc).__name__))
            print(status, urlsplit(url).hostname, str(links.get(url, [])[:2]), flush=True)
        return [url, status, digest, " ".join(map(str, links.get(url, [])))]

    with ThreadPoolExecutor(6) as pool, (SCRATCH / "checks.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["url", "status", "sha256", "screen"])
        writer.writerows(pool.map(reread, dict.fromkeys([BIS, *links, *extra])))


if __name__ == "__main__":
    review()
