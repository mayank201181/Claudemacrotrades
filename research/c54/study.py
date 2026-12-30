"""C54 entry point. Run as a module from the repository root."""

from __future__ import annotations

import argparse
import json

import pandas as pd

from .acquire import collect, read_cache
from .cases import follow_counts, observe, sequence
from .charts import charts
from .design import BOOKS, DRAWS, SEED, verify_freeze, write_csv
from .inference import evaluate, grade
from .notices import companions, load_rules, make_events
from .today import inventory, write_today
from .windows import assignments, build


def run(tape):
    rules = load_rules()
    info = companions(tape["rates"])
    events = make_events(rules, info)
    seq = sequence(rules, events)
    write_csv(seq, "sequences.csv")
    write_csv(follow_counts(seq), "followups.csv")
    paths = build(tape, rules)
    cases, tests, thin = [], [], []
    for book in BOOKS:
        selected = assignments(events, book)
        table = observe(paths, selected, book)
        summary, small = evaluate(book, selected, paths, info, table)
        cases.append(table.drop(columns=["event_no", "day"]))
        tests.append(summary)
        thin.append(small)
    data = grade(pd.concat(tests, ignore_index=True))
    result = pd.concat(cases, ignore_index=True)
    write_csv(result, "cases.csv")
    write_csv(data, "tests.csv")
    small = pd.concat(thin, ignore_index=True)
    small = small.merge(
        data[["test", "grade", "q_used"]].rename(
            columns={"grade": "full_grade", "q_used": "full_q"}
        ),
        on="test",
        how="left",
        validate="many_to_one",
    )
    write_csv(small, "thin.csv")
    now = inventory(rules, tape, paths, events, info)
    write_today(now)
    charts()
    print(
        json.dumps(
            {
                "rules": len(rules),
                "directional_days": events.session.nunique(),
                "cases": len(result),
                "draws": DRAWS,
                "seed": SEED,
                "primary": int(data.primary.sum()),
                "tests": len(data),
                "thin": len(small),
                "active": len(now["active"]),
            }
        )
    )
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline",
        action="store_true",
        help="Rebuild from verified raw receipts without network.",
    )
    mode.add_argument(
        "--derived",
        action="store_true",
        help="Use already rebuilt external Parquet inputs.",
    )
    cmd = ap.parse_args()
    verify_freeze()
    run(read_cache() if cmd.derived else collect(cmd.offline))
