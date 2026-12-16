"""Assemble the audited register and ten pages. Run with the research branch checked out.

Group CSVs are the inputs. Their short PR fields are expanded in the canonical register.
No network required. Rankings within a value/effort bucket reflect PM review priorities.
"""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "6ca027bde8cb4d2ed9a12dcd4545f297efb6fb85"
HASH = "5d2eb24959c30ac902f27f79539d80f107818f1eb03522c2bb121836fe89b5b2"
SEED = 20261216
REPO = "https://github.com/mayank201181/Claudemacrotrades"
COLUMNS = "id,tab,type,severity,effort,file:line,what,evidence,proposed fix,fix PR".split(",")
KINDS = "error stale mislabel misleading missing-context upgrade".split()
SEVERITY = "critical high medium low".split()
EFFORT = ("S", "M", "L")
GROUPS = {
    1: ("Technicals and Trend", 602, "g1g6"),
    2: ("Seasonality", 600, "g2g5"),
    3: ("Analogs", 607, "g3g7"),
    4: ("Countries", 609, "g4"),
    5: ("Hybrid and Vol", 605, "g2g5"),
    6: ("Drivers, Laggards, Flows", 603, "g1g6"),
    7: ("CFTC and Positioning", 608, "g3g7"),
    8: ("Alt data and Asia flows", 610, "g8"),
    9: ("History, YTD, Health", 606, "g9g10"),
    10: ("Feeds and reviews", 604, "g9g10"),
}
PRIORITIES = {
    "G8-01": "Asia flows published 32,634 vendor FX observations across seven currencies. The draft prevents further raw carry. Git history is unchanged.",
    "G10-01": "Seven incomplete synthetic cards took the next instrument’s levels. The revised parser kept every readable successor and borrowed none.",
    "G10-02": "Four of five terminal-state fixtures became false fills. Explicit MISSED and VOID now leave the fill empty.",
    "G5-14": "At fixed strikes, 105 of 396 Treasury counts disagreed with tick arithmetic, including 31 joint counts. All reconciled after the change.",
    "G4-34": "The IMF selector forced October back to April. The October tables differ on 52 of 62 retained rows. India remains report only.",
    "G4-02": "Indonesia and New Zealand showed policy observations 25 bp below announced decisions. The draft flags affected comparisons pending effective fixings.",
    "G4-03": "Six US yield rows missed the latest available Treasury session. Eleven spreads carried an older US leg without saying so.",
    "G2-01": "Changing only the units altered selection in 536 of 2,560 seasonal replay settings. All 7,040 tested published moves themselves agreed.",
    "G9-02": "A timed 1 January exit before the 08:00 Singapore cutoff could disappear from both years. The corrected replay counts it once.",
    "G1-01": "The four-hour grid admitted closed-weekend FX hours and shifted 16 bar labels across clock changes. All 20 sampled fields now agree.",
}
UPGRADES = {
    "G2-11": "Put at most six dated seasonal comparisons in the pack, with five prior years and a separate earlier block. Built in #601.",
    "G4-22": "Pair each decision with its effective fixing, effective date, prior change and any remaining source lag.",
    "G6-16": "Re-estimate Tokyo driver contributions against the preceding US close and show the difference from same-date fits.",
    "G5-10": "Compare ATM curves on matched maturities with expiry dispersion, sample dates and forward coverage.",
    "G7-17": "Decompose CFTC net changes into long, short and open-interest effects on matched dates.",
    "G1-13": "Show how the breadth reading changes when each study family or repeated futures proxy is removed.",
    "G5-11": "Show signed correlation shifts, paired samples and multiple-testing adjustments for the scan.",
    "G6-18": "Recompute each laggard residual without its largest peer and display current peer coverage.",
    "G3-08": "Group repeated analog episodes and flag overlapping continuation periods across methods.",
    "G4-23": "Separate first releases, prior values and revisions, with publication times and definitions.",
}
OTHER_HIGH = "G9-13 G7-19 G2-13 G8-16 G3-09 G10-15 G2-12 G6-17 G8-15 G1-12 G7-18 G6-19 G10-13 G9-14 G4-24 G10-14 G10-16 G8-17"
OTHER_MEDIUM = "G3-10 G1-14 G5-13 G5-12 G4-25 G9-15 G7-20 G2-14 G8-18 G10-17"
ORDER = [*UPGRADES, *OTHER_HIGH.split(), *OTHER_MEDIUM.split()]


def pr(n):
    return f"{REPO}/pull/{n}"


def link(n):
    return f"[#{n}]({pr(n)})"


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def collect():
    task = subprocess.check_output(["git", "show", f"{PIN}:astra_tasks/C06_whole_dashboard_audit.md"], cwd=ROOT)
    assert hashlib.sha256(task).hexdigest() == HASH
    rows = {}
    for i, (_, number, _) in GROUPS.items():
        items = read_rows(HERE / f"g{i}/findings.csv")
        for r in items:
            key, kind = r["id"], r["type"]
            assert list(r) == COLUMNS and all(r[k].strip() for k in COLUMNS[:-1]), key
            assert re.fullmatch(fr"G{i}-\d{{2}}", key) and key not in rows
            assert kind in KINDS and r["severity"] in SEVERITY and r["effort"] in EFFORT
            assert "research/c06/" in r["evidence"], key
            first = re.match(r"([\w./-]+):(\d+)", r["file:line"])
            assert first and 0 < int(first[2]) <= len((ROOT / first[1]).read_bytes().splitlines()), key
            links = {"FIX":pr(number), "DIGEST":pr(601), "#599":pr(599), "":""}
            target = r["fix PR"]
            r["fix PR"] = links.get(target, target)
            assert not r["fix PR"] or r["fix PR"] in links.values(), key
            if kind == "upgrade":
                assert key in ORDER and r["severity"] != "critical"
                assert (r["fix PR"] == pr(601)) == (key == "G2-11")
            elif r["severity"] in SEVERITY[:2] or (r["severity"] == "medium" and r["effort"] == "S"):
                assert r["fix PR"], key
            rows[key] = r
    assert set(ORDER) == {k for k in rows if rows[k]["type"] == "upgrade"}
    assert all(rows[k]["severity"] == "high" for k in PRIORITIES)
    return rows


def key(r):
    name = r["id"]
    level = SEVERITY.index(r["severity"])
    group, index = map(int, name[1:].split("-"))
    if r["type"] == "upgrade":
        return (1, level, EFFORT.index(r["effort"]), ORDER.index(name))
    return (0 if level < 2 else 2, level,
            list(PRIORITIES).index(name) if name in PRIORITIES else len(PRIORITIES), group, index)


def counts(rows):
    return {label:sum((r["type"] == "upgrade") == upgrade and r["severity"] == value for r in rows)
            for upgrade in (False, True) for value in SEVERITY if not (upgrade and value == "critical")
            for label in [("upgrade_" if upgrade else "") + value]}


def format_counts(row):
    return " | ".join(map(str, row.values()))


def group_no(r):
    return int(r["id"][1:].split("-")[0])


def aggregate(rows):
    group = defaultdict(list)
    tabs = defaultdict(list)
    for r in sorted(rows, key=group_no):
        g = group_no(r)
        group[g].append(r)
        for tab in re.split(r"\s+(?:/|\+)\s+", r["tab"]):
            tabs[g, tab].append(r)
    tab_counts = [dict(group=f"G{g}", tab=tab, **counts(data)) for (g, tab), data in tabs.items()]
    write_rows(HERE / "counts.csv", tab_counts)
    return group, tab_counts


def document(rows, groups, tabs):
    issues = [r for r in rows if r["type"] != "upgrade"]
    status = Counter("open" if not r["fix PR"] else "external" if r["fix PR"] == pr(599)
                     else "draft" for r in issues)
    by_severity = counts(rows)
    cut = json.loads((HERE / "consistency.json").read_text())
    codes = cut["verdicts"]
    assert len(read_rows(HERE / "consistency.csv")) == cut["rows"] == sum(codes.values())
    assert len(tabs) == 26
    assert len(read_rows(HERE / "g1/carryover.csv")) == 38
    out = [
        "# C06 · Whole-dashboard audit",
        "",
        f"**{len(issues)} findings across 22 navigation tabs and four related views, {by_severity['high']} high and {by_severity['critical']} critical.** "
        f"The ten fix drafts address {status['draft']} findings through corrections or visible safeguards. "
        f"{link(599)} independently addressed {status['external']} more. {status['open']} remain outside a fix. "
        "The largest risks were cross-card contamination, mixed observation dates and threshold arithmetic. "
        f"The separate {link(601)} adds the only small upgrade. The other {len(ORDER)-1} are proposals.",
        "",
        f"**Review basis.** 16 December 2026, UTC. Code at [`{PIN[:7]}`]({REPO}/tree/{PIN}). "
        f"Countries also tested after {link(599)} at `9a73870`. Alt data compatibility checked after {link(611)} at `5acdcf8`. Verified brief SHA-256 `{HASH}`. Seed `{SEED}`. "
        "Public data only. Private History and the authenticated tabs were assessed from code, checked-in examples and controlled fixtures. "
        "A reproduced failure establishes the code path. It cannot establish how often private records took it.",
        "",
        "[Findings and specifications](findings.csv) · [Prior art](prior_art.md) · [Data revisions](refs.csv) · "
        "[File hashes](snapshot.csv) · [Consistency](consistency.csv) · [390 px review](ui/README.md) · "
        "[C05 ledger](g1/carryover.csv) · [Test record](validation.md) · [Evidence by ID](evidence.csv) · [Tested revisions](changes.csv)",
        "",
        "## Coverage and disposition",
        "",
        "An issue counts once in its owning group. C/H/M/L refer to issue severity. Upgrade H/M/L refers to value. "
        "Follow a group number for its one-page review, the draft for code, or the challenge link for counterexamples and decisions.",
        "",
        "| Group | Scope | C | H | M | L | Upgrade H | M | L | Draft | Challenge |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for i, (name, number, challenge) in GROUPS.items():
        out.append(f"| [G{i}](#group-{i}) | {name} | {format_counts(counts(groups[i]))} | "
                   f"{link(number)} | [Checks](challenge/{challenge}/README.md) |")
    out += [
        f"| **All** | **Unique IDs** | {format_counts(by_severity)} | {link(601)} digest | |",
        "",
        "**Per tab.** A shared issue appears on every affected tab below. Use the group table to count unique IDs. "
        "Laggards and Flows sit within Drivers, YTD within Trades, and Health across the navigation bar. The [tab counts](counts.csv) include all four.",
        "",
        "| Tab | C | H | M | L | Upgrade H | M | L |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in tabs:
        out.append(f"| {r['tab']} | " + format_counts({k:r[k] for k in by_severity}) + " |")
    out += [
        "",
        "### Ten findings to review first",
        "",
    ]
    for j,(case, decision) in enumerate(PRIORITIES.items(), 1):
        out.append(f"{j}. **{case}** {decision}")
    out += ["", "### Ten upgrades ranked by value and effort", ""]
    by_id = {r["id"]:r for r in rows}
    for j,(case, idea) in enumerate(UPGRADES.items(), 1):
        out.append(f"{j}. **{case} · {by_id[case]['effort']}** {idea}")
    out += [
        "",
        "Each upgrade’s proposed fix in [findings.csv](findings.csv) gives its standalone specification. "
        "The register starts with critical and high findings, followed by upgrades in value and effort order, then medium and low findings. "
        "The order within the same value and effort reflects usefulness across daily decisions. "
        "S means a local change. M needs a broader change in calculation, inputs or display. L requires new history or sustained observation.",
        "",
        "### How to read the evidence",
        "",
        "- **Verified errors** have a public discrepancy, a reproducible code failure or a controlled case that contradicts a stated rule. "
        "A missing publisher response alone never qualifies. A blank PR on a proposal means no implementation.",
        "- **Conventions** count as presentation or context findings only where the screen implies a different quantity. "
        "Examples include a fixed number of bars, a report-count window, an equal-volatility portfolio, an annual capture cutoff and last-print pricing. "
        "The group pages explain which definitions stayed in force. G1-11, G3-06/07, G6-13/14, G7-15/16 and G4-26 are explicit cases.",
        "- **Coverage** reports the frozen public observations, updates found on recheck and the access boundary separately. "
        "See the [Countries ledger](g4/ledger.csv), [blocked publishers and alternatives](g4/blocked.csv), "
        "[policy receipts](policy/decisions.csv) and [Alt and Asia definitions](g8/coverage.csv). "
        "A code draft changes neither the data already published nor the original historical record.",
        "",
        f"### Cross-tab checks · {cut['rows']:,} paired observations",
        "",
        f"The [register](consistency.csv) records {codes['match']} matches, {codes['value_match']} policy values matching decisions, "
        f"{codes['same_cut']} common cutoffs and {codes['different_cut']} different cutoffs. "
        f"Another {codes['different_basis']} differ in instrument, calendar or calculation, {codes['newer_decision']} had newer decisions, "
        f"{codes['withheld']} were withheld, {codes['no_counterpart']} had no counterpart and {codes['private_unverified']} need private observations. "
        "Only the first two counts are like-for-like numerical or field matches. The counts describe the pinned editions.",
        "",
        "- All 125 eligible Technicals and Trend daily confluence joins agreed. All 185 CFTC long-minus-short checks and 28 Trend mappings agreed. "
        "Positioning’s private history is unverified. A report-count rank and a calendar-window rank need separate labels.",
        "- [US equity flows](g4/tic.json) in the country subtotal exclude international and regional organisations. The Flows study uses Treasury’s broader Grand Total. A published country subtotal cannot serve as an identical substitute.\n- [Drivers and Trend](challenge/g1g6/fx_window.json) used different session starts in six of thirty tested FX comparisons. "
        "Five differences exceeded rounding. The start-date evidence is public. The missing private closes prevent full revaluation.",
        "- The two Countries views agreed on all 18 policy inputs. Drivers has two-year yield differentials and no policy-rate counterpart. Four official decisions were newer. "
        f"The later [roll-forward](g4/rollforward.csv) closes the Canada and India gaps under {link(599)}. "
        "The other two still require a matching effective series. A meeting date alone cannot replace a fixing.",
        "- [Second snapshot](follow/README.md). Five public branches changed. All 1,101 checks were repeated. Eleven peer scores matched the earlier scan embedded in Trend and differed from a subsequent build on the same observation day. A 0.04 bp difference on the ECB two-year yield disappears at the precision used by Drivers.",
        "",
        "### Open work",
        "",
    ]
    for r in issues:
        if not r["fix PR"]:
            out.append(f"- **{r['id']} · {r['severity']} · {r['effort']}** {r['what']} {r['proposed fix']}")
    out += [
        "- **Partial safeguards.** Drafts flag stale policy inputs, quarantine demonstrably mixed Positioning history and stop future raw Asia FX publication. "
        "They cannot reconstruct an unavailable fixing, guarantee one observation per week in the private producer or remove past vendor data from Git history.",
        "- **Source limits.** The October Fiscal Monitor selector is corrected outside India. The direct PDF request remains unverified after an access failure. "
        "Revisions, blocked releases, raw DTCC prints, private History, live ingestion and upstream stored records remain outside verified coverage. "
        "No production change, workflow execution, data repair, migration or deployment is included.",
        "",
        "---",
    ]
    for i in GROUPS:
        src = (HERE / f"g{i}/page.md").read_text().strip()
        page = re.sub(r"(\]\()\.\./", r"\1", src)
        out.extend(["", f'<a id="group-{i}"></a>', "", page, "", "---"])
    return "\n".join(out[:-2])+"\n"


def main():
    rows = sorted(collect().values(), key=key)
    groups, tabs = aggregate(rows)
    write_rows(HERE / "findings.csv", rows)
    (HERE / "audit.md").write_text(document(rows, groups, tabs))
    print(len(rows), counts(rows))
    print(len(tabs), "tabs and views", len(groups), "groups")
    print("Without fix", [r["id"] for r in rows if not r["fix PR"] and r["type"] != "upgrade"])


if __name__ == "__main__":
    main()
