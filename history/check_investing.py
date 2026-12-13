"""Read-only cold network check, with no Blob client, secrets or symbol output.

python -m history.check_investing          # cold 35-day fetch, all 98 primaries
python -m history.check_investing --full   # include all older pages
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
import json
from urllib.error import HTTPError

from . import engine, sources
from .extensions import universe
from .investing import InvestingBlocked, InvestingCooldown


def cohort(include_other=False):
    groups = {("Rates", "Government"), ("Equities", "Index")}
    return [s for s in universe() if s["feed"] == "investing"
            and (include_other or (s["asset_class"], s["sub_class"]) in groups)]


def check(specs, now, full):
    cutoffs = [engine.observation(s, now)[0] for s in specs]
    start = "1800-01-01" if full else (date.fromisoformat(max(cutoffs)) - timedelta(days=35)).isoformat()
    ctx = sources.prepare(specs, start, max(cutoffs), full)

    def run(pair):
        spec, end = pair
        try:
            # Keep the production cold fetch, cutoffs and validation. Omit
            # non-Investing comparators, publisher uploads and private tapes.
            primary = dict(spec, second_feed="", prefix="")
            packet = sources.fetch(ctx, primary, start, end)
            _, data, _ = engine.merge(primary, None, packet, end, full)
            return "fetched" if data["d"] else "empty"
        except InvestingBlocked:
            return "refused"
        except InvestingCooldown:
            return "cooldown"
        except HTTPError as e:
            return f"http_{e.code}"
        except OSError:
            return "network"
        except sources.NoObservations:
            return "empty"
        except (ValueError, TypeError, KeyError):
            return "invalid"
        except Exception:
            return "other"

    with ThreadPoolExecutor(max_workers=8) as workers:
        result = Counter(workers.map(run, zip(specs, cutoffs)))
    return {"total": len(specs), "failed": len(specs) - result["fetched"], "fetched": 0, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--include-other", action="store_true", help="Include the other four Investing primaries")
    args = parser.parse_args()
    result = check(cohort(args.include_other), datetime.now(UTC), args.full)
    print(json.dumps(result, sort_keys=True))
    return int(result["total"] != (102 if args.include_other else 98) or bool(result["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
