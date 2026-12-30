"""Verify the public BIS archive used to find programmes and dated references."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

import requests


def check(folder, build=False):
    csv.field_size_limit(5_000_000)
    file = Path(__file__).with_name("bis_archives.csv")
    manifest = {} if build else {int(r["year"]): r for r in csv.DictReader(file.open())}
    folder.mkdir(parents=True, exist_ok=True)
    for year in range(1999, 2027):
        url = f"https://www.bis.org/pages/download-central-bankers-speeches/speeches-{year}.zip"
        name = folder / f"speeches-{year}.zip"
        if not name.exists():
            r = requests.get(url, timeout=90, allow_redirects=False)
            r.raise_for_status()
            name.write_bytes(r.content)
        digest = hashlib.sha256(name.read_bytes()).hexdigest()
        count = 0
        with zipfile.ZipFile(name) as z:
            for item in z.namelist():
                if item.lower().endswith(".csv"):
                    with z.open(item) as src, io.TextIOWrapper(src, encoding="utf-8-sig") as text:
                        count += sum(1 for _ in csv.DictReader(text))
        row = dict(year=str(year), speeches=str(count), url=url, sha256=digest)
        if build:
            original = json.loads(name.with_suffix(".json").read_text())
            assert digest == original["sha256"] and url == original["zipurl"]
            manifest[year] = dict(**row, verified=original["verified"])
        elif any(manifest[year][k] != v for k, v in row.items()):
            raise ValueError(f"{year} BIS vintage changed")
    if build:
        with file.open("w") as out:
            w = csv.DictWriter(out, fieldnames=list(manifest[1999]), lineterminator="\n")
            w.writeheader()
            w.writerows(manifest.values())
    print("BIS speeches", sum(int(x["speeches"]) for x in manifest.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    check(cli.parse_args().folder)
