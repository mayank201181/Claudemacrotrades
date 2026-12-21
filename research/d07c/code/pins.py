"""Verify the pinned assignment before any calculation or retrieval."""
from hashlib import sha256
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
BASE = 'f8ebf403905e9e1d56259a158e1cffec18c4a4ae'
FILE = 'astra_tasks/D07c_deeper_B_leads_2026-12-21.md'
DIGEST = '1f702504104a423e71fd6977f763ce756755b3af544f9c74033e3bfa9c5e9bc9'
PREVIOUS = {
    'D07': 'f580dbf56997dcdec98ad019a99623f5df4f688e',
    'D07b': 'a7d86398af3d2053e7af209682407a7fab6d71f4',
    'C09': '7aee71363163fdebc099ff738489d5c2edd6524a',
    'C12': 'ba4d863e9534369c48c5da76053eee7df9c95d18',
    'codex-inputs': '129a27a53f0e26708a1ac8dec02e5ee4936073f6',
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=REPO)


def verify():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    for raw in (git('cat-file', 'blob', f'{BASE}:{FILE}'), (REPO / FILE).read_bytes()):
        if sha256(raw).hexdigest()!=DIGEST:
            raise RuntimeError('D07c brief mismatch. Stopping.')
    print(f'D07c assignment verified at {BASE} and on disk. SHA-256 {DIGEST}')


if __name__ == '__main__':
    verify()
