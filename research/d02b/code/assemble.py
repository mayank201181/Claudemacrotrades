"""Package sealed records. No downloads, thresholding, simulation or price reads."""
from __future__ import annotations

import json
from pathlib import Path

from sources import ROOT, receipts, sha

TOP = Path(__file__).resolve().parent.parent


def compact(item):
    return json.dumps(item, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def assemble():
    raw = (ROOT / "scores.json").read_bytes()
    s = json.loads(raw)
    checks = json.loads((ROOT / "crosscheck.json").read_bytes())
    if sha(raw) != checks["sealed_scores_sha256"]:
        raise RuntimeError("Sealed study changed during validation")
    obs = s.pop("observations")
    events = s.pop("events")
    result = {
        "verdict": s.pop("verdict"), "primary": s.pop("primary"),
        "units": {
            "keys": "USD rise and KOSPI fall magnitudes in tenths of one percent, then horizon in sessions",
            "returns": "simple USDKRW percent, excess in percentage points, hit = negative",
            "share": "fraction, including all race starts even when neither boundary is reached",
            "matched_n": "unique control dates with positive weight, draws = number of matched events",
            "tests": "two-sided, 20-lag Bartlett HAC, t tails, 95% intervals",
            "q18": "BH across all 18 cells within the indicated sample and estimand",
            "q36": "BH across both original 18-cell samples for the same estimand",
            "comparison": "study minus reference at display precision, no price adjustment",
            "max_ex_crisis_h": "largest complete horizon with clean 20-session history and forward path, else 0",
        },
        "cutoff": checks.pop("cutoff"),
        "run": s.pop("run"),
        "coverage": s.pop("coverage"),
        "crosscheck": checks,
        "sources": receipts(),
        **s,
    }
    # Keep one observation per line. No raw price series in the public record.
    lines = ["{"]
    for key, value in result.items():
        if key == "samples":
            lines.append('  "samples": {')
            samples = []
            for name, sample in value.items():
                groups = []
                for label, group in sample.items():
                    entries = [f'        "{k}": {compact(v)}' for k, v in group.items()]
                    groups.append(f'      "{label}": {{\n' + ',\n'.join(entries) + '\n      }')
                samples.append(f'    "{name}": {{\n' + ',\n'.join(groups) + '\n    }')
            lines.append(',\n'.join(samples))
            lines.append("  },")
        else:
            pretty = json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False).replace("\n", "\n  ")
            lines.append(f'  "{key}": {pretty},')
    lines += ['  "events": [', ',\n'.join('    ' + compact(e) for e in events), '  ],',
              '  "observations": {', f'    "columns": {compact(obs["columns"])},',
              f'    "sides": {compact(obs["sides"])},', '    "rows": [',
              ',\n'.join('      ' + compact(r) for r in obs["rows"]), '    ]', '  }', '}']
    payload = '\n'.join(lines) + '\n'
    assert json.loads(payload) == {**result, "events": events, "observations": obs}
    (TOP / "results.json").write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    assemble()
