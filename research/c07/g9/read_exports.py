"""Verify both ranked exports and their spreadsheet roundtrip, using only the generated fixture."""
import csv
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import openpyxl


def check_xlsx(file, expected):
    book = openpyxl.load_workbook(file, read_only=True)
    try:
        assert book.sheetnames == ["UNIT", "Closes"]
        for sheet in book:
            rows = list(sheet.values)
            assert [r[0] for r in rows[:13]] == [r[0] for r in expected[:13]]
            assert rows[11][1].splitlines() == expected[11][1].split(" | ")
            assert rows[12][0] == "Date"
            assert [r[0].date().isoformat() for r in rows[13:]] == [r[0] for r in expected[13:]]
            assert [r[-1] for r in rows[13:]] == [float(r[-1]) for r in expected[13:]]
    finally:
        book.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["node", "--test", "--test-name-pattern=range and both", "research/c07/g9/history.test.cjs"],
                       env=dict(os.environ, C07_EXPORT_DIR=tmp), check=True)
        with (root / "single.csv").open(encoding="utf-8-sig", newline="") as stream:
            data = list(csv.reader(stream))
        assert len(data) == 15 and [r[0] for r in data[11:13]] == ["As of", "Date"]
        clock, full, end = data[11][1].split(" | ")
        assert clock and full.startswith("Full percentile · ") and "n=5" in full
        assert end.startswith("End percentile · ") and "n=3" in end and "No archived vintage" in end
        out = root / "roundtrip"
        out.mkdir()
        # This basket has one member with exactly the same selected dates.
        single = root / "single.xlsx"
        assert single.read_bytes() == (root / "basket.xlsx").read_bytes()
        check_xlsx(single, data)
        subprocess.run(["soffice", "-env:UserInstallation=" + (root / "profile").as_uri(), "--headless",
                        "--convert-to", "xlsx", "--outdir", str(out), str(single)], check=True, timeout=300)
        check_xlsx(out / single.name, data)
        print("CSV, single and basket XLSX · both ranks, original header offsets, aligned closes and dates survived")
