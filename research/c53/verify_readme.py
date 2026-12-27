"""Check the C53 README branch locally. No external requests. No code from Markdown runs."""
import argparse
from collections import Counter
from pathlib import Path
import re
import shlex
import subprocess
from time import sleep
from urllib.parse import urlsplit, unquote
from urllib.request import ProxyHandler, build_opener

BASE = "42c10620dbe162e5213399573bf5bfed21ea9dc8"
DOCS = ("README.md", "docs/desk_components.md", "docs/watch_and_movers.md",
        "docs/historical_data.md", "docs/readme_map.md")
LINK = re.compile(r"\[[^\]\n]*\]\(([^()\s]+)\)")
URL = "http://127.0.0.1:8765/"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("tree", type=Path, help="C53 README branch checkout")
parser.add_argument("--prepared", type=Path, help="test checkout with the README virtualenv beside it")
args = parser.parse_args()
root = args.tree.resolve()
old = subprocess.check_output(["git", "show", BASE + ":README.md"], cwd=root, text=True)
t = {name: (root / name).read_text() for name in DOCS}
readme = t[DOCS[0]]
assert len(readme.splitlines()) < 200
errors = []
external = []
for name, data in t.items():
    links = LINK.findall(data)
    assert data.count("](") == len(links), "Unhandled link in " + name
    local = 0
    for link in links:
        u = urlsplit(link)
        if u.scheme:
            assert name != DOCS[0] and u.scheme == "https" and u.netloc and link in old, link
            external.append(link)
            continue
        local += 1
        dest = ((root / name).parent / unquote(u.path)).resolve()
        if u.netloc or u.query or not dest.is_relative_to(root) or not dest.exists():
            errors.append((name, "missing or unsafe target", link))
        elif u.fragment:
            lines = dest.read_text().splitlines()
            if m := re.fullmatch(r"L(\d+)(?:-L(\d+))?", u.fragment):
                if not 1 <= int(m[1]) <= int(m[2] or m[1]) <= len(lines):
                    errors.append((name, "line out of range", link))
            else:
                anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                           for line in lines for h in re.findall(r"^#+ (.+)", line)}
                if u.fragment not in anchors:
                    errors.append((name, "anchor", link))
    print(name, len(data.splitlines()), "lines,", local, "local links")
assert sorted(external) == sorted(x for x in LINK.findall(old) if x.startswith("https:"))
print(len(external), "inherited external URLs in companion docs, matched only to the old source")
mapped = Counter()
rows = 0
for line in t[DOCS[-1]].splitlines():
    if m := re.match(r"^\| (\d+)(?:–(\d+))? \| ", line):
        assert LINK.search(line.split("|")[2]), line
        assert LINK.search(line.split("|")[3]), line
        mapped.update(range(int(m[1]), int(m[2] or m[1]) + 1))
        rows += 1
wanted = Counter(i for i, line in enumerate(old.splitlines(), 1) if line.strip())
assert wanted == mapped, (wanted - mapped, mapped - wanted)
print(rows, "map rows cover", len(mapped), "nonblank original lines exactly once")
blocks = re.findall(r"^```sh\n([^`]+)^```", readme, re.M)
commands = [shlex.split(line) for block in blocks for line in block.strip().splitlines()]
assert len(blocks) == 3 and len(commands) == 10
assert re.findall(r"(?<!`)`([^`\n]+)`(?!`)", readme) == [URL]
paths = []
for cmd in commands:
    for i, arg in enumerate(cmd):
        if i and cmd[i - 1] in ("--directory", "--prefix") or "/" in arg:
            if arg.startswith("../.desk-venv"):
                assert arg in ("../.desk-venv", "../.desk-venv/bin/activate")
                if not args.prepared:
                    print("Path generated at setup only. Pass --prepared for filesystem check of", arg)
                    continue
                matches = [(args.prepared / arg).resolve()]
            else:
                assert not arg.startswith(("/", ".."))
                matches = list(root.glob(arg))
            if not matches or not all(x.exists() for x in matches):
                errors.append(("README.md", "command path", arg))
            paths.extend(matches)
print(len(commands), "command lines parsed,", len(paths), "paths including glob expansions")
assert commands[0] == "python3 -m http.server 8765 --bind 127.0.0.1 --directory site".split()
server = subprocess.Popen(["python3", "-m", "http.server", "8765", "--bind",
                           "127.0.0.1", "--directory", "site"], cwd=root, stderr=subprocess.PIPE)
try:
    opener = build_opener(ProxyHandler({}))
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError(server.stderr.read().decode())
        try:
            with opener.open(URL, timeout=2) as req:
                assert req.status == 200 and req.read() == (root / "site/index.html").read_bytes()
                print("Loopback URL returned site/index.html byte for byte")
                break
        except OSError:
            sleep(.1)
    else:
        errors.append(("README.md", "local server", URL))
finally:
    server.terminate()
    server.wait()
if errors:
    raise SystemExit(str(errors))
