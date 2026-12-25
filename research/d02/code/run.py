"""Recompute the figures and print the observations underlying the D02 note.

Run with Python 3.12 and the packages in requirements.txt, from the repository root:

    python research/d02/code/run.py

The eight topic scripts can also run separately. On the first run, common.fetch
saves the public responses and their URL, UTC timestamp and SHA-256 in D02_CACHE
(default $TMPDIR/d02-20261216). Retain that directory to reproduce the vintage.
India reads 498 weekly releases, so a cold run takes longer. The source files
on GitHub are pinned. Public data services can revise their series and intraday
price histories expire. Never replace a missing close with a current quote.

All event dates are observation dates. Later publication and fixing differences
are described in stands_out.md. The ranking and prose are editorial.
"""
from importlib import import_module

from common import CACHE


MODULES = ("t01_korea", "t02_credit", "t03_stockbond", "t04_gold",
           "t05_australia", "t06_china", "t07_india", "t08_indonesia", "positioning")


def main():
    print("Public input cache", CACHE)
    for module in MODULES:
        print(f"\n=== {module} ===", flush=True)
        import_module(module).main()


if __name__ == "__main__":
    main()
