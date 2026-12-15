"""Join consensus to releases, never to prices. Historical clocks and captures remain distinct."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from agency import calendars
import flash
from published import supplement, POLL_FILE
from c03io import CODE, read, when, iso, require, write
from design import BANKS, CUTOFF, EVENTS, START, scale, registered
from state import scale_asof
from provenance import source_index
from vintage import first_prints

NO_SURVEY = {"target_switch", "no_rate_target", "instrument_reset_no_comparable_poll",
             "emergency_no_verified_poll"}


def released(pin):
    return pin["event"], iso(pin["release_utc"])


def is_pre(r):
    c, g, a, t = [when(r[k]) for k in ("capture_utc", "commit_utc", "repo_created_utc", "release_utc")]
    return (r["actual_field"] in ("absent", "blank") and a <= c and c.replace(microsecond=0) <= g
            and t - timedelta(days=7) <= min(c, g) and max(c, g) < t and g <= when(CUTOFF))


def diff(event, a, b):
    if a is None or a == "" or b is None or b == "":
        return None
    x = (Decimal(str(a)) - Decimal(str(b))) * (100 if event in BANKS else 1)
    require(x.is_finite(), "Non-finite surprise")
    return float(x)


def add_scales(rows):
    panel = defaultdict(list)
    for r in rows:
        event, t = r["event"], when(r["release_utc"])
        for name, ok in [("", True), ("pre_", r["timing"] == "pre_release")]:
            sample = panel[event, name]
            n, sd = scale_asof(t, sample)
            x = r["surprise"] if ok else None
            r[name+"scale_n"] = n
            r[name+"sd_3y"] = sd
            r[name+"z"] = x / sd if sd and x is not None else None
            if x is not None:
                sample.append((t, x))


def build_ledger(cache):
    evidence = calendars(cache)
    catalog = source_index(cache)
    initial = first_prints(cache)
    evidence.update(flash.dates())
    euro = flash.first_prints(cache)
    clocks = read(CODE/"clock_exceptions.csv")
    exceptions = {(r["event"],r["release_date"]): r for r in clocks}
    require(len(exceptions) == len(clocks), "Duplicate clock exception")
    checked = set()
    quotes = defaultdict(list)
    for r in read(cache / "prerelease.csv"):
        if when(r["release_utc"]) <= when(CUTOFF):
            require(is_pre(r), "Unexpected nonqualifying pre quote")
            quotes[released(r)].append(r)

    results, rejected = [], []
    vintage = set()
    observed = set()
    for a in supplement(read(cache / "g10_events.csv") + read(cache / "asia_events.csv")):
        e = a["event"]
        require(e in EVENTS, "Unregistered event " + e)
        local = a["release_local_date"]
        special = exceptions.pop((e,local), None)
        if special:
            require(a["release_utc"] == special["archive_utc"], "Review clock exception " + str((e,local)))
            require(special["url"].startswith("https://") and special["locator"], "Missing clock evidence")
        if not (special["release_utc"] if special else a["release_utc"]):
            rejected.append(dict(event=e, release_date=a.get("release_date") or a["release_local_date"],
                                 reason=special["basis"] if special else "no_release_time", actual=a["actual"], consensus=a["consensus"],
                                 capture_utc=a["capture_utc"], source=a["source"], locator=a["locator"],
                                 actual_basis=a["actual_basis"], archive_status=a["archive_status"]))
            continue
        t = when(special["release_utc"] if special else a["release_utc"])
        require(when("2009-01-01T00:00:00Z") <= t <= when(CUTOFF), "Future event " + str(t))
        ref = evidence.get((e, local))
        if ref and ref["utc"] and ref["quality"] in {
                "BLS_schedule", "BEA_schedule", "Census_schedule", "ONS_schedule", "ALFRED_date_C01_clock"}:
            require(abs(when(ref["utc"]) - t) < timedelta(hours=5), "Calendar conflict " + e + iso(t))
            t = when(ref["utc"])
        if special:
            t = when(special["release_utc"])
            ref = dict(quality=special["basis"], utc=iso(t), file="clock_exceptions.csv",
                       evidence_url=special["url"], reference=ref["reference"] if ref else "")
        key = e, iso(t)
        require(key not in observed and (e, local) not in vintage, "Duplicate release " + str(key))
        vintage.add((e, local))
        observed.add(key)
        emergency = a.get("unscheduled") in ("1", "True", "true")
        excluded = emergency or a["archive_status"] in NO_SURVEY
        elig = [] if excluded else quotes.get(key, [])
        choices = sorted(elig, key=lambda r: (-when(r["capture_utc"]).timestamp(), r["source"], r["locator"]))
        pick = choices[0] if choices else a
        consensus = pick["consensus"] if not excluded else ""
        timing = "pre_release" if choices else ("retrospective" if consensus != "" else "missing")
        if consensus != "":
            for k in ("capture_utc", "commit_utc"):
                if pick.get(k) and pick["source"] != POLL_FILE:
                    require(when(pick[k]) <= when(CUTOFF), f"Future survey capture {e}")
        # Preserve all source values separately. A release-matched vintage takes
        # precedence for the first print, including the revised prior in that vintage.
        first = initial.get((e, local))
        if first:
            require(Decimal(a["actual"]) == first["actual"], "Vintage disagreement " + str(key))
            checked.add((e, local))
            if not ref:
                ref = dict(quality="archived_ALFRED_date", file=first["vintage_file"],
                           utc="", reference=first["reference"], evidence_url=local)
        corroboration = euro.get((e,local))
        if corroboration and a["actual_basis"] in {"calendar_first_proxy","weekly_calendar_proxy"}:
            first = corroboration
        actual = str(first["actual"]) if first else a["actual"]
        archive_source = a["source"]
        archive_hash = catalog[archive_source]["sha256"]
        x = diff(e, actual, consensus)
        same = diff(e, consensus, a["consensus"])
        u, step = scale(e)
        results.append(dict(
            event=e, country=e[:2], release_utc=iso(t), release_local_date=local,
            sample="warmup" if iso(t) < START else ("development" if t.year < 2022 else "holdout"),
            actual=actual, consensus=consensus, surprise=x, surprise_unit=u, step=step,
            level_unit="percent" if u in ("pp", "bp") else u, timing=timing,
            capture_utc=pick.get("capture_utc", "") if consensus != "" else "",
            capture_basis=(pick["clock_basis"] if choices else a.get("capture_basis", "")) if consensus != "" else "",
            commit_utc=pick.get("commit_utc", "") if consensus != "" else "",
            repo_created_utc=pick.get("repo_created_utc", "") if choices else "",
            quote_source=pick["source"] if consensus != "" else "",
            quote_locator=pick["locator"] if consensus != "" else "",
            quote_sha256=(pick["sha256"] if choices else archive_hash) if consensus != "" else "",
            quote_actual_field=pick["actual_field"] if choices else "",
            quote_title=pick["title"] if choices else "", quote_period=pick["period"] if choices else "",
            qualifying_quotes=len(choices), distinct_pre_values=len({Decimal(q["consensus"]) for q in choices}),
            unscheduled=int(emergency), archive_consensus=a["consensus"],
            raw_archive_consensus=a.get("raw_consensus"), raw_archive_actual=a.get("raw_actual"),
            pre_minus_archive=same if choices else None, archive_source=a["source"],
            archive_locator=a["locator"], archive_capture_utc=a.get("capture_utc", ""),
            archive_source_before_poll=a.get("archive_original_source",""),
            archive_locator_before_poll=a.get("archive_original_locator",""),
            archive_utc_before_poll=a.get("archive_original_time",""),
            archive_raw_quote_before_poll=a.get("archive_original_quote",""),
            article_published_utc=a.get("publication_utc",""), article_published_day=a.get("publication_day",""),
            article_url=a.get("article_url",""), reported_survey=a.get("survey_provider",""),
            archive_commit_utc=a.get("commit_utc", ""), archive_status=a.get("archive_status", ""),
            actual_basis=first["actual_basis"] if first else a["actual_basis"],
            actual_source=first["actual_source"] if first else a.get("actual_source") or a["source"],
            actual_locator=first["actual_locator"] if first else a.get("actual_locator") or a["locator"],
            archive_utc=a["release_utc"],
            source_event_utc=a.get("source_event_utc", ""),
            clock_basis=ref["quality"] if ref and ref["utc"] else a["clock_basis"],
            clock_evidence=ref["quality"] if ref else a.get("calendar_evidence", ""),
            calendar_file=ref["file"] if ref else a.get("calendar_file", ""),
            calendar_locator=ref["evidence_url"] if ref else a.get("calendar_locator", ""),
            evidence_period=(ref["reference"] if ref else "") or (first["reference"] if first else ""),
            secondary_actual_url=corroboration["evidence_url"] if corroboration else "",
        ))
    require(not exceptions, "Unused clock exceptions " + str(set(exceptions)))
    require(checked == set(initial), "Missing release corresponding to an archived first print")
    results.sort(key=lambda x: (x["event"], x["release_utc"]))
    add_scales(results)
    return results, rejected, quotes, evidence


def summarize(rows):
    m = defaultdict(list)
    for r in rows:
        if r["sample"] != "warmup":
            m[r["event"]].append(r)
    for key in EVENTS:
        series = m[key]
        valid = [x for x in series if x["surprise"] is not None]
        pre = [x for x in valid if x["timing"] == "pre_release"]
        yield dict(event=key, releases=len(series), paired=len(valid), strict=len(pre),
                   nonzero=sum(x["surprise"] != 0 for x in valid),
                   scaled=sum(x["z"] is not None for x in valid),
                   strict_scaled=sum(x["pre_z"] is not None for x in pre),
                   strict_disagree=sum(x["distinct_pre_values"] > 1 for x in pre),
                   pre_vs_archive_disagree=sum(x["pre_minus_archive"] not in (0, None) for x in pre),
                   first_pair=valid[0]["release_utc"] if valid else None,
                   last_pair=valid[-1]["release_utc"] if valid else None,
                   last_pre=pre[-1]["release_utc"] if pre else None)


def run(cache, out):
    registered()
    rows, rejected, quotes, evidence = build_ledger(cache)
    write(out / "events.csv", rows)
    write(out / "us_first_prints.csv", list(first_prints(cache).values()))
    catalog = source_index(cache)
    referenced = {x[key] for x in rows for key in ["archive_source","archive_source_before_poll","actual_source","calendar_file"] if x[key]}
    referenced.update(x["source"] for x in rejected if x["source"])
    require(not referenced-set(catalog), "Missing sources " + str(referenced-set(catalog)))
    write(out / "event_sources.csv", [catalog[name] for name in sorted(referenced)])
    write(out / "coverage.csv", list(summarize(rows)))
    unmatched = set(quotes) - {released(r) for r in rows}
    write(cache / "unmatched_quotes.csv", [dict(event=e, release_utc=t, candidates=len(quotes[e, t]))
        for e, t in sorted(unmatched)], ["event", "release_utc", "candidates"])
    write(out / "excluded_events.csv", rejected,
          ["event", "release_date", "reason", "actual", "consensus", "capture_utc", "source", "locator",
           "actual_basis", "archive_status"])
    print(len(rows), "releases including warm-up,", len(rejected), "date-only,",
          len(unmatched), "unmatched pre-release clocks")
    print(Counter(r["timing"] for r in rows if r["sample"] != "warmup"))


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    run(a.cache, a.out)
