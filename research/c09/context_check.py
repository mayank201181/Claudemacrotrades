"""Check the 105 retrospective citations against local, byte-identical Federal Reserve documents."""

from argparse import ArgumentParser
import csv
import hashlib
import html
from pathlib import Path
import re
import subprocess


def extract(path):
    if path.suffix == ".pdf":
        text = subprocess.check_output(["pdftotext", "-layout", path, "-"]).decode()
    else:
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        text = re.sub(r"<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", text, flags=re.I | re.S)
        text = html.unescape(re.sub(r"<[^>]*>", " ", text))
    return " ".join(text.replace("\xad", "").split())


def check(folder, records):
    documents = {}
    count = 0
    for record in records:
        name = record["url"].rsplit("/", 1)[1]
        if not re.fullmatch(r"[a-zA-Z0-9]+\.(pdf|htm)", name):
            raise ValueError(name)
        if name not in documents:
            path = folder / name
            if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError(f"{name} differs from the cited copy")
            documents[name] = (record["url"], record["sha256"], extract(path))
        url, digest, text = documents[name]
        if (url, digest) != (record["url"], record["sha256"]) or text.count(record["locator"]) != 1:
            raise ValueError(f"Check citation for {record['id']} on {record['decision']} in {name}")
        count += 1
    return count, len(documents)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory of Fed PDFs and HTML by original filename")
    folder = parser.parse_args().folder
    with Path(__file__).with_name("failure_context.csv").open(newline="", encoding="utf8") as f:
        totals = check(folder, csv.DictReader(f))
    if totals != (105, 89):
        raise ValueError(totals)
    print("Verified 105 passage locators in 89 Fed records.")
