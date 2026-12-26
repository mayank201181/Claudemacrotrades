"""Run the existing loopback-only mobile checks with the acquisition registry.

Run from each application checkout. Pass an output folder outside Git for the
fixture's screenshots. The short JSON written to stdout has no page or user data.
"""
import contextlib
import json
from pathlib import Path
import sys


def main():
    output = Path(sys.argv[1]).resolve()
    root = Path.cwd()
    path = root / "tests/history_mobile.py"
    sys.path.insert(0, str(root))
    from history import catalog, extensions
    from history.publication import policy
    base = catalog.universe()
    active = extensions.universe()
    base_ids, new_ids = ({x["id"] for x in rows} for rows in (base, active))
    assert {"USDJPY", "XAUUSD", "DE10Y", "KOSPI"} <= base_ids & new_ids
    assert len(active) == len({x["id"] for x in active})
    # Substitute only the fixture source and seed. Leave the assertions, route
    # isolation, gestures, fixture sizes, output guard and timing budgets intact.
    body = path.read_text()
    for old, new in [("from history.catalog import universe", "from history.extensions import universe"),
                     ("random.Random(20261213+i)", "random.Random(20261216+i)")]:
        assert body.count(old) == 1
        body = body.replace(old, new)
    sys.argv = [str(path), "--registry", "--output", str(output)]
    with contextlib.redirect_stdout(sys.stderr):
        exec(compile(body, str(path), "exec"), {"__name__": "__main__", "__file__": str(path)})
    receipt = json.loads((output / "network.json").read_text())
    assert receipt["synthetic_50y"]["series"] == len(active)
    assert len(receipt["runs"]) == 3
    phones, desktop = receipt["runs"][:2], receipt["runs"][2]
    assert desktop["desktop_wheel_drag"]
    assert [r["theme"] for r in phones] == ["light", "dark"]
    print(json.dumps(dict(base=len(base), acquisition=len(active), base_only=len(base_ids - new_ids),
                          acquisition_only=len(new_ids - base_ids), common=len(base_ids & new_ids),
                          desktop_wheel_drag=desktop["desktop_wheel_drag"],
                          prints=sum(policy(row)[0] == "print" for row in active),
                          bars=receipt["synthetic_50y"]["bars"],
                          profiles=[{k: run[k] for k in ("theme", "queries", "tenors", "workbook",
                                                        "source_links", "csv", "timing_ms")}
                                    for run in phones]), indent=2))


if __name__ == "__main__":
    main()
