"""Read-only NY17 coverage and workflow check. No workflow dispatch or private inputs.

python -m research.c17.close_replay
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
from pathlib import Path
import tempfile

from history.extensions import universe
from scripts import close_consensus as cc
from scripts.desk_health import API, RAW, expected_session, get
from scripts.freshness import PRIMARY


def main():
    now = datetime.now(UTC)
    specs = {s["id"] for s in universe() if s["asset_class"] == "FX" and s["feed"] in {"duka", "cross", "nyhour"}}
    assert cc.VOL <= specs
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def load(tab):
            workflow = f"{tab}.yml"
            runs = get(f"{API}/actions/workflows/{workflow}/runs?per_page=10&branch=main")["workflow_runs"]
            last = next(r for r in runs if r["status"] == "completed" and r["conclusion"] != "skipped")
            assert last["path"] == ".github/workflows/" + workflow
            assert last["head_repository"]["full_name"] == API.split("/repos/")[-1]
            if tab == "history":
                return None
            sha = get(f"{API}/git/ref/heads/{tab}-data")["object"]["sha"]
            assert len(sha) == 40 and int(sha, 16)
            (root/tab).mkdir()
            (root/tab/PRIMARY[tab]).write_bytes(get(f"{RAW}/{sha}/{PRIMARY[tab]}", raw=True))
            return cc.snapshot(root, tab)

        with ThreadPoolExecutor(5) as pool:
            snapshots = {t:s for t, s in zip(cc.TABS, pool.map(load, cc.TABS)) if s}
        for tab, (_, rows) in snapshots.items():
            assert cc.EXPECTED[tab] <= set(rows)
            print(tab, len(rows), "FX pairs,", sum(src != "excluded" for _, src, _ in rows.values()), "NY17 dates")
        report = cc.report(now, expected_session(now), snapshots, {})
        assert not report["verified"] and not report["complete"]
        assert all(p["prices"] == "unverified" for p in report["pairs"])
        print(json.dumps(dict(session=report["session"], shared=len(report["pairs"]),
                              all_five=sum(len(r["members"]) == 5 for r in report["pairs"]),
                              actual_closes="withheld without receipts")))


if __name__ == "__main__":
    main()
