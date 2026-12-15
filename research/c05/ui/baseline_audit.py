"""Extract findings from the original site and a frozen Chromium capture."""
import argparse
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent
before = json.loads((root/"before.json").read_bytes())
phone = next(item for item in before if item["width"] == 390)
board, rsi = phone["panels"]["board"], phone["panels"]["rsi"]
desktop = next(item for item in before if item["width"] > phone["width"])["panels"]["board"]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("baseline", type=Path)
site = parser.parse_args().baseline / "site"


def source(filename, search):
    loc = next(n for n,line in enumerate((site/filename).read_text().splitlines(),1) if search in line)
    return f"site/{filename}:{loc}"


findings = [
    ("C05-TUI1","medium",source("technicals.js","jumpLinks(Object.entries(TITLES))"),
     "Stale disclosures sit below the rankings. The asset picker hides unavailable or old bars.",
     f"{phone['width']}px Chromium on build {phone['build_id']} shows {board['lag_labels']} stale or unavailable dates but {board['picker_stale']} picker warnings. Coverage starts {board['coverage_y']}px down on Confluence and {rsi['coverage_y']}px down on RSI."),
    ("C05-TUI2","medium",source("technicals.js","function studyRows"),
     "Continuous readings lack an own-history comparison on rankings and asset cards.",
     f"The RSI view renders {rsi['study_rows']} rows and no own-history percentiles. For example the EURUSD card shows an RSI and threshold state alone. These are derived readings, with no exposed price series."),
    ("C05-TUI3","low",source("style.css",".ti-rail button,.ti-groups button"),
     "A no-wrap rule overrides wrapping on narrow study chips.",
     f"Chromium projects text outside {', '.join(board['clipped_chips'])} at {phone['width']}px and {', '.join(desktop['clipped_chips'])} at {desktop['width']}px. Minimum study-chip text is {board['min_study_font']}px. The page itself fits."),
    ("C05-TUI4","low",source("technicals.js","drops out once"),
     "The Fresh explanation implies permanent invalidation of an earlier flag.",
     "The publisher's _still_live uses only the latest state and flags for opposition. A directional flag can count again within the window after a brief reversal."),
]
with (root/"findings.csv").open("w") as f:
    out=csv.writer(f, lineterminator="\n")
    out.writerow(("id","severity","file:line","what is wrong","evidence","fix PR"))
    out.writerows((*row, "astra/c05-ui") for row in findings)
