"""Count the former Investing cohort without contacting the retired provider.

python -m history.check_investing           # 98 benchmarks and indices
python -m history.check_investing --include-other   # all 102 former primaries
"""
import argparse
from collections import Counter
import json

from .extensions import universe


def inventory(include_other=False):
    counts = Counter(total=0, aliases=0, direct=0, excluded=0)
    for spec in universe():
        if not spec.get("legacy_symbol"):
            continue
        if not include_other and not (spec["sub_class"] in {"Government", "Government curve"}
                                      or spec["asset_class"] == "Equities"):
            continue
        counts["total"] += 1
        if spec["feed"] == "source_blocked":
            counts["excluded"] += 1
        else:
            counts["aliases" if spec.get("retired_id") else "direct"] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-other", action="store_true")
    args = parser.parse_args()
    result = inventory(args.include_other)
    print(json.dumps(result, sort_keys=True))
    return int(result["total"] != (102 if args.include_other else 98))


if __name__ == "__main__":
    raise SystemExit(main())
