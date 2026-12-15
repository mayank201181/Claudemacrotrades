"""Compile and validate the baseline findings. Run with assemble_audit.py.

Only baseline issues are included. Development controls for E1–E8 are in the
corresponding verification receipts. Do not count an isolated precision
difference again as a second error in the UI.
"""
from pathlib import Path
import csv
import json
import re
from collections import Counter

HERE = Path(__file__).resolve().parent
LEVELS = ("critical", "high", "medium", "low")
COLUMNS = ("id", "severity", "file:line", "what is wrong", "evidence", "fix PR")
SOURCES = ("freshness/findings.csv", "replication/findings.csv", "reconciliation/audit_findings.csv",
           "ui/findings.csv", "ui/chart_findings.csv")


def load(name):
    return json.loads((HERE / name).read_bytes())


def table(name):
    with (HERE / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def combine():
    out = []
    for name in SOURCES:
        folder = name.split("/")[0]
        for row in table(name):
            if row["id"] == "C05-TUI4":  # same explanation error as TA04
                continue
            row["fix PR"] = (row["fix PR"].replace("astra/c05-audit-fixes", "#502")
                             .replace("astra/c05-ui", "#509").replace("astra/c05-research", "#497"))
            row["evidence"] = f'[{folder}/] {row["evidence"]}'
            if row["id"] in ("TA05", "TA06"):
                row["fix PR"] = "#502"
                row["evidence"] += " Fixed replay in feed_review/checks.json."
            if row["id"] == "R03":
                row["fix PR"] = "#497 (existing field preserved)"
            if row["id"] == "TA04":
                row["evidence"] += " Same finding as ui/findings.csv C05-TUI4."
            out.append(row)

    def add(*values):
        out.append(dict(zip(COLUMNS, values, strict=True)))

    cash = [r for r in table("feed_review/dates.csv") if r["change"] == "regressed"]
    names = " and ".join(r["asset"] for r in cash)
    add("F14", "medium", "technicals/feeds.py:323",
        "A later blank cash-index revision can erase a previously verified session.",
        f"feed_review/dates.csv and checks.json. {names} went from {cash[0]['earlier']} to "
        f"{cash[0]['later']}. Later downloads had missing fields. Replaying their masks reproduces "
        "the regression. The exact earlier responses are unavailable.", "#502")
    add("F15", "medium", "scripts/trendlabels/trendlabels.py:261-277",
        "A failed historical MOF request or malformed modern date can silently shorten the JGB history.",
        "scripts/trendlabels/test_publication_clock.py simulates archive failure, source refusal "
        "and an invalid modern date. Require a visible warning for lost history and reject malformed dates.", "#502")
    clocks = load("ui/ny_clocks.json")
    bad, fixed = (sum(len(r['premature']) for r in clocks if r['version']==phase)
                  for phase in ('original','candidate'))
    add("F16", "medium", "site/technicals.js:35-48",
        "The prior Singapore day can include a still-open New York session. The original tab removes "
        "valid markets from its rankings before the close.",
        f"ui/ny_clocks.json. {bad} premature lags at winter and summer boundaries, {fixed} on the patch. "
        "tests/c05_market_clocks.test.cjs exercises both tabs and the publication floor.", "#509")
    add("Q01", "low", "technicals/costs.py:5", "Unused NumPy import in the cost module.",
        "F401 on the baseline module. No references to the local alias. Removed without changing cost maths.", "#502")
    cnh = next(r for r in table("reconciliation/clock.csv") if r["asset"] == "USDCNH")
    add("R05", "medium", "supabase/functions/dash-trend/index.ts:25-28,55",
        "TM1 exempts USDCNH, USDINR and USDIDR from the standard close and permits a daily fallback.",
        f"reconciliation/clock.csv. CNH hourly clock sensitivity changed {cnh['changed']}/{cnh['n']} signs. "
        "Legacy INR and IDR daily inputs and private overrides were excluded from the replay.",
        "#497 (disclosure only, TM1 protected)")
    before, after = [next(r for r in load(f"ui/trend_{key}.json") if r["width"] == 390)
                     for key in ("before", "after")]
    add("TR01", "medium", "site/trend.js:179-190",
        "TL1 bar dates are confined to hover text. A delayed row can appear in the change notice.",
        f"ui/trend_before.json. {before['lastDates']}/{before['labels']} dates visible, "
        f"{before['staleNotices']} delayed notice. ui/trend_after.json. {after['lastDates']}/{after['labels']} "
        f"dates visible, {after['staleNotices']} delayed notices.", "#509")
    add("TR02", "medium", "site/trend.js:88-97",
        "The private TM1 detail shows the last quote and annual extrema without a relative distance.",
        "Last bar and 52 weeks rows in the baseline detail. The offline chart and TM1 fixtures "
        "use local synthetic quotes. The new detail relates the quote to its range.", "#509")
    add("TR03", "low", "site/trend.js:201-206",
        "Legacy Trend tables need horizontal panning on a phone.",
        f"ui/trend_before.json and trend_after.json. At {before['width']}px the largest excess width "
        f"falls from {max(before['widestTables'])}px to {max(after['widestTables'])}px.", "#509")
    refs = {r["group"]: r for r in table("replication/by_group.csv")}
    state = sum(int(refs[t + "_snapshot.A51.state"]["different"]) for t in ("D", "W"))
    add("TA07", "medium", "technicals/publish.py:189-198",
        "The release alone cannot reproduce the vintage of a mixed sovereign history. "
        "A date match is insufficient to certify the same indicators.",
        f"replication/direction_exceptions.csv. {state} A51 state differences on AU10Y and JP10Y. "
        "Identical-input tests pass. Attribution to any particular upstream revision remains open.",
        "#497 (vintage unresolved)")
    assert len({r["id"] for r in out}) == len(out)
    for r in out:
        assert tuple(r) == COLUMNS and r["severity"] in LEVELS
        assert re.search(r":\d+", r["file:line"]) and all(r.values())
    out.sort(key=lambda row: (LEVELS.index(row["severity"]), row["id"]))
    with (HERE / "audit_findings.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    return Counter(r["severity"] for r in out)


if __name__ == "__main__":
    print(combine())
