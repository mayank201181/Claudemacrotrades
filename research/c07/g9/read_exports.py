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
            assert [list(r[:2]) for r in rows[12:14]] == [r[:2] for r in expected[12:14]]
            assert rows[14][0] == "Date"
            assert [r[0].date().isoformat() for r in rows[15:]] == [r[0] for r in expected[15:]]
            assert [r[-1] for r in rows[15:]] == [float(r[-1]) for r in expected[15:]]
    finally:
        book.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["node", "--test", "--test-name-pattern=range and both", "research/c07/g9/history.test.cjs"],
                       env=dict(os.environ, C07_EXPORT_DIR=tmp), check=True)
        with (root / "single.csv").open(encoding="utf-8-sig", newline="") as stream:
            data = list(csv.reader(stream))
        assert len(data) == 17
        assert [r[0] for r in data[12:15]] == ["Full percentile", "End percentile", "Date"]
        assert "n=5" in data[12][1] and "n=3" in data[13][1] and "No archived vintage" in data[13][1]
        out = root / "roundtrip"
        out.mkdir()
        # This basket has one member with exactly the same selected dates.
        single = root / "single.xlsx"
        assert single.read_bytes() == (root / "basket.xlsx").read_bytes()
        check_xlsx(single, data)
        subprocess.run(["soffice", "-env:UserInstallation=" + (root / "profile").as_uri(), "--headless",
                        "--convert-to", "xlsx", "--outdir", str(out), str(single)], check=True, timeout=300)
        check_xlsx(out / single.name, data)
        print("CSV, single and basket XLSX · both rank rows, labels, aligned closes and dates survived")
