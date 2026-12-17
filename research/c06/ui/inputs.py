"""Populate or validate the sweep's precise public inputs outside the checkout."""
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import record

if __name__ == '__main__':
    with (HERE / 'inputs.csv').open() as file:
        items = [(r['branch'], r['path'], r.get('sha256')) for r in csv.DictReader(file)]
    with ThreadPoolExecutor(4) as pool:
        data = list(pool.map(record, [x[:2] for x in items]))
    for x, (_, _, _, digest) in zip(items, data):
        if x[-1] != digest:
            raise ValueError(f"Wrong file for {x[:2]}")
    print(f"Checked {len(data)} public inputs")
