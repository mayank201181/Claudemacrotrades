"""Package checks. Topic engines have separate statistical and clock tests."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from urllib.parse import unquote

from PIL import Image

from assemble import ROOT, KEYS
from verify_priority import BASE, provenance


def local_links(root):
    book = list(root.glob("*.md")) + list((root / "notes").glob("*.md")) + list((root / "code").glob("*.md"))
    pages = []
    for page in book:
        source = page.read_text()
        cols = 0
        for i, row in enumerate(source.splitlines(), 1):
            if row.startswith("|"):
                assert not cols or row.count("|")==cols, (page,i,"table width")
                cols = row.count("|")
            else:
                cols = 0
        for link in re.findall(r"\]\(([^)]+)\)", source):
            if "://" in link or link.startswith("#"):
                continue
            name = unquote(link.split("#")[0])
            path = (page.parent/name).resolve()
            assert path.is_file() or (path.is_dir() and any(path.iterdir())), (page, link)
            if "#" in link and path.suffix==".md":
                wanted = unquote(link.split("#",1)[1])
                headings = [row.lstrip("# ").lower() for row in path.read_text().splitlines()
                            if row.startswith("#")]
                anchors = {re.sub(r"[^\w\s-]","",h).replace(" ","-") for h in headings}
                assert wanted in anchors, (page,link)
            pages.append(path)
    print("Markdown", len(book), "pages,", len(pages), "local links")
    return pages


def inspect(topics):
    provenance()
    assert subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT).decode().strip() == "astra/d17-daily-20261231"
    root = ROOT.parents[1]
    for cmd in (["git", "diff", "--name-only", BASE], ["git", "ls-files", "--others", "--exclude-standard"]):
        for s in subprocess.check_output(cmd, cwd=root).decode().splitlines():
            assert s.startswith("research/d17/"), s
    history = subprocess.check_output(["git","rev-list","--reverse",BASE+"..HEAD"],cwd=ROOT).decode().splitlines()
    assert history[0].startswith("130efe1") and history[1].startswith("a97d4a0")
    priority = subprocess.check_output(["git","show",history[1]+":research/d17/codex_research.json"],cwd=ROOT)
    assert [v["topic"] for v in json.loads(priority)]==[1,2,3]
    book = (ROOT/"stands_out.md").read_text()
    headline = book.split("## Claims at a glance")[0]
    lines = [s for s in headline.splitlines() if s.startswith("- ")]
    assert 1 <= len(lines) <= 8
    records = json.loads((ROOT/"codex_research.json").read_text())
    assert len(records) == topics
    for n, obj in enumerate(records, 1):
        assert obj == json.loads((ROOT/f"notes/t{n:02}_result.json").read_text())
        section = (ROOT/f"notes/t{n:02}_section.md").read_text().strip().replace("](../","](")
        assert section in book
        assert set(obj) == KEYS and obj["topic"] == n
        assert isinstance(obj["assets"], list) and len(obj["assets"]) > 0
        assert isinstance(obj["n"], int) and obj["n"] >= 0
        assert all(obj[k] for k in KEYS - {"n"})
        if n <= 4:
            assert obj["grade"] in "ABCD"
    rows = [r for r in (ROOT/"completeness.md").read_text().splitlines() if re.match(r"^\|\s*(G\.|\d+\.)", r)]
    assert {int(re.search(r"\d+", r)[0]) for r in rows if not r.startswith("| G.")} == set(range(1, topics+1))
    statuses = Counter()
    for row in rows:
        fields = row.split("|")
        assert len(fields) == 5 and fields[2].strip() in {"done", "partial", "not done"} and fields[3].strip(), row
        statuses[fields[2].strip()] += 1
    print("Coverage", dict(statuses))
    charts = re.findall(r"!\[[^\]]*\]\((charts/[^)]+)\)", book)
    assert len(charts) == len(set(charts)) == topics
    for fig in charts:
        p = ROOT/fig
        if p.suffix == ".png":
            with Image.open(p) as im:
                assert im.width >= 600 and im.height >= 240
                im.verify()
        else:
            assert p.suffix == ".svg" and ET.parse(p).getroot().tag.endswith("svg")
    local_links(ROOT)
    files = sorted((ROOT/"cases").glob("*.csv"))
    total = 0
    for f in files:
        with f.open(encoding="utf-8-sig", newline="") as h:
            reader = csv.reader(h, strict=True)
            head = next(reader)
            assert len(head) == len(set(head)), f
            size = 0
            for row in reader:
                assert len(row) == len(head), (f.name, reader.line_num)
                size += 1
        total += size
    print(len(files), "CSV files,", total, "data rows,", len(charts), "charts,", len(records), "topics")


if __name__ == "__main__":
    opt = argparse.ArgumentParser()
    opt.add_argument("--topics", type=int, default=8)
    inspect(opt.parse_args().topics)
