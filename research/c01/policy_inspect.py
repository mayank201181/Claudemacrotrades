"""Inspect raw policy source schemas, dates and cross-checks (no returns)."""

import argparse
import io
import zipfile
from pathlib import Path

import pandas as pd


def inspect_frame(f):
    print("Columns", f.columns)
    print(f.head(3).to_string(index=False))
    print(f.tail(3).to_string(index=False))


def inspect(data, name):
    if data.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for p in z.namelist():
                if p.endswith(".csv"):
                    with z.open(p) as f:
                        print(p, f.readline(), f.readline(), f.readline())
                elif p.endswith("README.md"):
                    print(z.read(p).decode())
    elif data.startswith(b"%PDF"):
        from pypdf import PdfReader

        print("\n".join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages))
    elif name in {"ird", "ecb"} or name.startswith("bis_") and data.startswith(b"FREQ"):
        inspect_frame(pd.read_csv(io.BytesIO(data), low_memory=False))
    elif name in {"boe", "rba"}:
        for f in pd.read_html(io.BytesIO(data)):
            inspect_frame(f)
    else:
        print(data.decode()[:12000])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--keys", nargs="+")
    args = cli.parse_args()
    for key in args.keys:
        p = args.root / "probe" / key
        if p.is_file():
            inspect(p.read_bytes(), key)
