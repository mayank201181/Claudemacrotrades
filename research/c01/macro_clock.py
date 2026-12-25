"""Audit the timing of actual public Fed releases. Data only, no strategy tests."""

import re
from argparse import ArgumentParser
from pathlib import Path
from time import sleep

import requests
from macro import Raw, announcements, clean


def inspect(raw, sample):
    ev = announcements(raw)
    if sample:
        ev = ev.groupby(ev.release.dt.year).tail(1)
    for row in ev.itertuples():
        name = "statement_" + row.release.strftime("%Y%m%d") + ".htm"
        try:
            if ("raw/" + name) not in raw.records:
                sleep(0.9)
            data = raw.get(name, row.url).read_text("utf-8-sig", errors="replace")
        except requests.HTTPError as err:
            print(err, flush=True)
            if err.response.status_code in {401, 403, 429}:
                break
            continue
        text = clean(data)
        match = re.search(
            r".{0,15}(?:[Ff]or (?:immediate )?release|Release [Tt]ime|:.. [pa]\.m\.).{0,105}", text
        )
        print(row.release.date(), match[0] if match else "no explicit clock", flush=True)
        if not sample:
            raw.save()


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--mode", choices=["fetch", "replay"], required=True)
    p.add_argument("--sample", action="store_true")
    args = p.parse_args()
    raw = Raw(args.root, args.mode)
    try:
        inspect(raw, args.sample)
    finally:
        raw.save()
