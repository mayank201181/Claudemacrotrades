"""Read-only C9 production-route smoke test. Report only dates and coverage."""
import datetime as dt
import math

from altdata import build
from altdata.sources import customs, jp_flash, kcs_flash, kr_exports


def check(now):
    success = True
    for spec in build.SERIES:
        if spec["kind"] != "flash":
            continue
        try:
            result = build.one(spec, now.date(), now)
            item = result["latest"]
            day = dt.date.fromisoformat(item["date"])
            prior = customs.month(day, -1)
            due = dt.datetime.fromisoformat(item["expires_at"])
            expected = kr_exports.LABELS if spec["country"] == "KOR" else jp_flash.LABELS
            seen = {s["key"] for s in item["stats"]
                    if all(math.isfinite(s.get(k, math.nan)) for k in ("value", "prior", "change"))
                    and abs(s["value"] - s["prior"] - s["change"]) < 1e-6}
            ok = (seen == set(expected) and day.day == int(spec["id"][-2:])
                  and str(prior) == item["previous_date"] and result["state"] == "current"
                  and dt.datetime.fromisoformat(item["released_at"]) <= now < due)
            if spec["country"] == "KOR":
                ok &= all(kcs_flash.fetch(day.day, side).index[-1] == day for side in ("export", "import"))
            else:
                _, estimates = jp_flash._dates()
                ok &= estimates.get(customs.month(day, 1)) == due.date()
            print(spec["id"], "OK" if ok else "CHECK", day, "vs", prior, "expires", due.isoformat(),
                  "matched", len(seen), "of", len(expected), "missing", sorted(set(expected) - seen))
            success &= ok
        except Exception as exc:
            print(spec["id"], "unavailable", type(exc).__name__)
            success = False
    return success


if __name__ == "__main__":
    raise SystemExit(0 if check(dt.datetime.now(customs.SGT)) else 1)
