"""Resolve release file references against the actual source pins, including C02."""
from __future__ import annotations

from c03io import CODE, read, require
from design import digest


def source_index(cache):
    sources = {}
    pins = [cache / "research/c02/consensus/sources.csv"] + [
        CODE / p for p in ("prior_pins.csv", "agency_pins.csv", "vintage_pins.csv",
                           "g10_documents.csv", "g10_pins.csv", "flash_pins.csv", "asia_xau.csv",
                           "asia_minutes.csv", "asia_extra.csv")]
    for path in pins:
        for pin in read(path):
            name = pin["file"]
            if path.name == "prior_pins.csv":
                if name.startswith("research/c01/"):
                    name = name.rsplit("/", 1)[-1]
                else:
                    name = name.replace("research/c02/consensus/", "C02/")
            row = dict(file=name, url=pin["url"], sha256=pin["sha256"], metadata=path.name,
                       commit_utc=pin.get("commit_utc"), snapshot_utc=pin.get("snapshot_utc"),
                       issuer_url=pin.get("agency_url") or pin.get("official_url") or pin.get("source_url"))
            if name in sources:
                require(sources[name]["sha256"] == row["sha256"], "Ambiguous source filename " + name)
            else:
                sources[name] = row
    for local in ("clock_exceptions.csv","published_polls.csv","published_prints.csv"):
        sources[local] = dict(file=local, url="code/"+local, sha256=digest(CODE/local), metadata=local,
                              commit_utc="", snapshot_utc="", issuer_url="")
    return sources
