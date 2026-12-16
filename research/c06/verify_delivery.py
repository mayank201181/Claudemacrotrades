"""Check the register against the pinned code, tested drafts and their combined checkout.

Read-only Git operations. In a new clone fetch the eleven heads from changes.csv, the
main revisions and the C04 study branch. Build the optional disposable tree as shown
in validation.md. No API, running service or application data is needed.
"""
import argparse
import hashlib
import re
import subprocess
from pathlib import Path

from assemble import HERE, ROOT, PIN, REPO, collect, key, read_rows, write_rows

MAIN = "5acdcf8128934337caf1587f83e8bf33e3eba2ce"
C04 = "08c2989f3e15f18dacade5fdb538ee58a260e86b"
INDEX_HASH = "a0fbe3a1fcebebf946749947f9c615fe61ad53832512d1ea8d94f9801c6e36a8"
AUDIT = "astra/c06-audit"
PREFIX = "research/c06/"
PATHS = re.compile(r"[\w./-]+\.(?:jsonl?|csv|txt|cjs|mjs|py|js|md|ts|html|yml)\b")
EXCLUDED = (".github/workflows/", "supabase/migrations/", "supabase/functions/dash-trend/")


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], text=True, cwd=cwd).strip()


def drafts(combined):
    tests, affected = {}, set()
    changes = read_rows(HERE / "changes.csv")
    assert len({r["branch"] for r in changes}) == len(changes) == 11
    for r in changes:
        head, base = r["head"], r["base"]
        assert git("merge-base", MAIN, head) == base
        assert r["branch"].startswith("astra/c06-")
        git("diff", "--check", base, head)
        parts = [line.split("\t") for line in git("diff", "--numstat", base, head).splitlines()]
        assert len(parts) == int(r["files"])
        for i, label in enumerate(("added", "removed")):
            assert sum(int(x[i]) for x in parts) == int(r[label])
        for _, _, path in parts:
            assert not path.startswith(EXCLUDED) and not path.endswith(".sql"), path
            if path.startswith(PREFIX):
                assert path not in tests
                tests[path] = head
            affected.add(path)
        assert any(x[2].startswith(PREFIX) for x in parts)
    if combined:
        assert git("rev-parse", "HEAD", cwd=combined) == MAIN
        assert not git("diff", "--name-only", cwd=combined)
        files = set(git("diff", "--cached", "--name-only", cwd=combined).splitlines())
        assert files == affected, sorted(files ^ affected)
        # Compare all tracked paths, modes and blob hashes with the tested content.
        entries = git("ls-files", "--stage", cwd=combined)
        assert hashlib.sha256(entries.encode()).hexdigest() == INDEX_HASH
    return tests, affected


def evidence(rows, tests, audit):
    pinned = set(git("ls-tree", "-r", "--name-only", PIN).splitlines())
    sources = dict.fromkeys(pinned, PIN)
    sources.update(dict.fromkeys(audit, AUDIT))
    sources.update(tests)
    c04 = "research/c04/phase3/macro_contrast.md"
    git("cat-file", "-e", f"{C04}:{c04}")
    sources[c04] = C04
    entries = []
    for r in rows:
        group = PREFIX + r["id"].split("-")[0].lower() + "/"
        folder = group
        refs = {}
        for p in PATHS.findall(r["evidence"]):
            options = ("", PREFIX, folder, group, ".github/workflows/", "research/c04/")
            file = next((s + p for s in options if s + p in sources), None)
            assert file, (r["id"], p)
            if file.startswith(PREFIX):
                folder = file.rsplit("/", 1)[0] + "/"
            refs[file] = sources[file]
        for exts in [(".mjs", ".cjs", ".py", ".js"), (".txt", ".json", ".jsonl", ".csv")]:
            assert any(file.endswith(exts) for file in refs), r["id"]
        for file, ref in refs.items():
            entries.append(dict(id=r["id"], path=file, link=f"{REPO}/blob/{ref}/{file}"))
    return entries


def check(combined, write):
    rows = sorted(collect().values(), key=key)
    assert rows == read_rows(HERE / "findings.csv")
    tracked = set(git("ls-files").splitlines())
    audit = {p for p in tracked if p.startswith(PREFIX)}
    assert all(p.startswith(PREFIX) for p in git("diff", "--name-only", PIN).splitlines())
    assert not any("/_local" in p or "node_modules" in p or "__pycache__" in p for p in audit)
    links = 0
    for doc in sorted(p for p in audit if p.endswith(".md")):
        path = ROOT / doc
        for p in re.findall(r"\]\((?!https?://|#)([^ )\n]+)", path.read_text()):
            file = (path.parent / p.split("#")[0]).resolve().relative_to(ROOT).as_posix()
            assert file in tracked or any(x.startswith(file + "/") for x in tracked), (doc, p)
            links += 1
    tests, affected = drafts(combined)
    entries = evidence(rows, tests, audit)
    if write:
        write_rows(HERE / "evidence.csv", entries)
    assert entries == read_rows(HERE / "evidence.csv")
    print(f"{len(rows)} register rows, {len(entries)} evidence references, {links} local links")
    print(f"{len(affected)} distinct changed paths across eleven drafts, {len(tests)} C06 test files")
    if combined:
        print("Combined index matches the tested checkout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--combined", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    check(args.combined, args.write)
