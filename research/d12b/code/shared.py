"""Immutable public inputs for the D12b confirmation. No remote writes."""
from pathlib import Path
from hashlib import sha256
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
TABLES, CHARTS, CACHE = ROOT / "tables", ROOT / "charts", ROOT / ".cache"
BASE = "c368432d55e52f913689bbaf3eccd394bcb9aa0c"
D12 = "4cda3f50f4bffda443337e70f429acc256d8f292"
INPUTS = "129a27a53f0e26708a1ac8dec02e5ee4936073f6"
TASK = "astra_tasks/D12b_confirm_2026-12-26.md"
DIGEST = "d114c9d5c0c94aea79a3506557e8084d457f131c840a4eeb8c15a5b0685c7f66"


def blob(rev, path):
    """Read the raw byte stream without checkout, conversion or revision drift."""
    return subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=REPO)


def d12(path):
    return blob(D12, "research/d12/" + path)


def inputs(path):
    return blob(INPUTS, path)


def check_task():
    if sha256(blob(BASE, TASK)).hexdigest() != DIGEST:
        raise ValueError("D12b brief failed SHA-256 verification")
    if sha256((REPO / TASK).read_bytes()).hexdigest() != DIGEST:
        raise ValueError("D12b checkout brief failed SHA-256 verification")


check_task()
for path in (TABLES, CHARTS, CACHE):
    path.mkdir(exist_ok=True)
