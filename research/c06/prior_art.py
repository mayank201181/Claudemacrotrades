"""Render the reference register and check that each group has public comparators."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = ["Technicals and Trend", "Seasonality", "Analogs", "Countries", "Hybrid and Vol",
         "Drivers, laggards and flows", "CFTC and Positioning", "Alt data and Asia flows",
         "History, YTD and Health", "Digests, books, questions, voices and review"]


def render():
    with (ROOT / "prior_art.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len({r["URL"] for r in rows}) == len(rows)
    lines = ["# Dashboard comparisons", "",
             "Public guides, dashboards and open code checked before the audit. "
             "Commercial products inform the display only. Every proposed comparison can use public inputs or fields already available to the view.",
             "", "Years refer to the publication, dataset update or project creation. "
             "Undated guides carry n.d. Page text was checked through Exa. "
             "The linked pages are examples of presentation, not evidence of current prices or release schedules.", ""]
    for n, name in enumerate(NAMES, 1):
        group = [r for r in rows if r["group"] == f"G{n}"]
        assert len(group) >= 2
        lines.extend([f"## G{n} · {name}", ""])
        for r in group:
            assert all(r.values()) and r["URL"].startswith("https://")
            lines.append(f"- [{r['title']}]({r['URL']}) ({r['author/publisher']}, {r['year']}). "
                         f"{r['what it shows']} {r['what we adopt']}")
        lines.append("")
    (ROOT / "prior_art.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} distinct pages in {len(NAMES)} groups")


if __name__ == "__main__":
    render()
