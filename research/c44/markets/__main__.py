"""Use an absolute cache path outside Git."""
import argparse
from pathlib import Path

from . import export_z, load


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--fetch', action='store_true')
    p.add_argument('--ingest-only', action='store_true')
    opts = p.parse_args()
    marks = load(opts.work, offline=not opts.fetch, diagnostics=not opts.ingest_only)
    if not opts.ingest_only:
        export_z(marks, opts.work)


if __name__ == '__main__':
    main()
