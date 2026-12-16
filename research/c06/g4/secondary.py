"""Join like-for-like secondary checks without erasing any primary access failure."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from assemble import read_rows, write_rows


def sources():
    for r in read_rows(ROOT / "challenge/euro/matches.csv"):
        if r["result"] == "match":
            yield "euro/matches", r["key"], r["original"]
    for r in read_rows(ROOT / "challenge/us/checks.csv"):
        if r["check"] in {"same_at_precision","matches_reannualised"} and r["agrees"] == "True":
            assert r["check_date"] == r["pinned"]
            yield "us/checks", "United States/"+r["indicator"], r["pinned"]
    for r in read_rows(ROOT / "challenge/imf/checks.csv"):
        if r["check"] == "agrees":
            yield "imf/checks", r["country"]+"/"+r["indicator"], r["published_date"]
    for r in read_rows(ROOT / "challenge/imf/april.csv"):
        if r["check"] == "agrees":
            yield "imf/april", r["country"]+"/"+r["indicator"], r["observation"]
    for r in read_rows(ROOT / "challenge/wdi/checks.csv"):
        if r["check"] == "agrees" and r["scope"] == "current":
            assert r["edition_year"] == r["last_year"]
            yield "wdi/checks", r["country"]+"/"+r["indicator"], r["last_year"]+"-12-31"
    for r in read_rows(ROOT / "challenge/wits/checks.csv"):
        if r["check"] == "agrees":
            assert r["date"][:4] == r["year_latest_text"]
            yield "wits/checks", r["country"]+"/"+r["indicator"], r["date"]
    for r in read_rows(ROOT / "challenge/fao/checks.csv"):
        if r["check"] == "agrees":
            yield "fao/checks", r["country"]+"/"+r["indicator"], r["observation"]
    wages, balance, _ = json.loads((ROOT / "challenge/releases/checks.json").read_text())
    assert wages["newer_preliminary"] and balance["ratio_agrees_at_two_places"]
    yield "releases/checks", wages["key"], wages["matched_final"]
    yield "releases/checks", balance["key"]+"_gdp", balance["current_period"]


def main():
    blocked = {r["country"]+"/"+r["indicator"]:r for r in read_rows(ROOT/"g4/ledger.csv")
               if r["shown"] == "1" and r["source_status"] == "source_blocked"}
    matches = defaultdict(Counter)
    for source, key, date in sources():
        assert blocked[key]["observation"] == date, (key,date,blocked[key]["observation"])
        matches[key][source] += 1
    out = []
    for key, group in sorted(matches.items()):
        r = blocked[key]
        assert len(group) == 1
        source = next(iter(group))
        suffix = ".json" if source=="releases/checks" else ".csv"
        out.append(dict(key=key,observation=r["observation"],mapped_host=r["endpoint"],
                        primary=r["source_status"],evidence="challenge/"+source+suffix,
                        comparisons=sum(group.values())))
    write_rows(ROOT/"g4/secondary.csv",out)
    print(Counter(r["evidence"] for r in out))
    print(len(blocked),len(out),len(blocked)-len(out),sum(r["comparisons"] for r in out))


if __name__ == "__main__":
    main()
