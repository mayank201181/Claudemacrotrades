"""Optional record of public CFTC source discovery. Never used to build signals."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

PROBES = (
    "https://publicreporting.cftc.gov/api/views/6dca-aqww.json",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/AbouttheCOTReports/cot_about.html",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/cot101513.html",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/cot122419",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/index.htm",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm",
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm",
    "https://www.cftc.gov/PressRoom/PressReleases/6745-13",
    "https://www.cftc.gov/PressRoom/PressReleases/7864-19",
    "https://www.cftc.gov/files/dea/cotarchives/2006/futures/deacmesf010306.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2013/futures/deacmesf101513.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2018/futures/deacbtsf092518.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2019/futures/deacmesf012219.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2019/futures/deacmesf123019.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2023/futures/deacmesf013123.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2024/futures/deacbtlf010224.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2024/futures/deacbtsf010224.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2024/futures/deacbtsf101524.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2024/futures/deacmelf101524.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2025/futures/deacbtsf121625.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2025/futures/deacbtsf122325.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2025/futures/deacmesf111025.htm",
    "https://www.cftc.gov/files/dea/cotarchives/2026/futures/deacmesf021026.htm",
    "https://www.cftc.gov/files/dea/history/deacot2024.zip",
)


def inspect_html(path):
    src = path.read_text()
    article = re.search("<article[^>]*>(.*?)</article>", src, re.DOTALL)
    rows = re.sub(r"</(p|tr|li|h[1-9])>", r"\n", article.group(1))
    plain = html.unescape(re.sub("<[^>]*>", " ", rows))
    return "\n".join(re.sub(" +", " ", line.strip()) for line in plain.splitlines() if line.strip())


def probe(out, url):
    key = hashlib.sha256(url.encode()).hexdigest()[:10]
    path = out / key
    sidecar = path.with_suffix(".json")
    if path.is_file():
        meta = json.loads(sidecar.read_text())
    else:
        try:
            with requests.get(url, timeout=90) as response:
                meta = dict(url=url, actual=response.url, status=response.status_code,
                            bytes=len(response.content), modified=response.headers.get("Last-Modified"))
                sidecar.write_text(json.dumps(meta))
                path.write_bytes(response.content)
        except requests.RequestException as err:
            print(url, err, flush=True)
            return
    if meta["status"] == 200 and "MarketReports/" in url:
        path.with_suffix(".txt").write_text(inspect_html(path))
    print(key, url, meta["status"], meta["bytes"], meta.get("modified"), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    out = args.root / "probes"
    out.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda url: probe(out, url), PROBES))


if __name__ == "__main__":
    main()
