"""Build C24 markets before modelling. Requires market pins from C18 and C23.

C24_WORK=/workspace/scratch/c24 python research/c24/code/markets.py
"""
import argparse
from unittest.mock import patch

from markets_io import COVERAGE, public_csv
from markets_cash import indices, yields
from markets_futures import futures
from markets_fx import fx
from markets_verify import verify


def main():
    indices()
    yields()
    futures()
    fx()
    if len(COVERAGE) != 57 or len({row['market'] for row in COVERAGE}) != 57:
        raise ValueError('Expected 56 study markets and one auxiliary SOX tape')
    public_csv()
    verify(write_clocks=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='Require the complete cached vintage')
    if parser.parse_args().offline:
        with patch('requests.sessions.Session.request', side_effect=RuntimeError('Missing cached body')):
            main()
    else:
        main()
