"""Restore C31 local 10Y curves and optional source diagnostics."""
from argparse import ArgumentParser
from pathlib import Path

from . import build


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--work', default=Path('/workspace/scratch/c31'), type=Path)
    parser.add_argument('--offline', action='store_true')
    audit = parser.add_mutually_exclusive_group()
    audit.add_argument('--publish', action='store_true', help='Regenerate quality tables after the freeze')
    audit.add_argument('--verify', action='store_true', help='Require both quality tables to reproduce')
    build(**vars(parser.parse_args()))


if __name__ == '__main__':
    main()
