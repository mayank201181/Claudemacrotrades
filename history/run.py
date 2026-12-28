"""Publish private History. No filesystem output in the checkout or public price logs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
import os

from . import fx_quotes
from .diagnostics import failure_code, issue_marker, write_summary
from .engine import blank, freshness, observation, restate, schedule
from .store import Store, digest, pack, unpack
from .blocked import SourceBlocked
from .feed_tapes import NoPrints
from .publication import PRINT_SOURCES
from .replacements import reconcile
from .quarantine import Review, usable, peer_closes
from hybrid.duka_guard import capture

FIRST = "1800-01-01"


def publish_conflicts(old_series, new_series):
    """Series ids the ingest would refuse (same rules as publish() in
    site/lib/history-store.mjs). Ids and fixed reason codes only, never values."""
    updated = {s["id"]: s for s in new_series}
    found = []
    for prior in old_series:
        item = updated.get(prior["id"])
        if item is None:
            if prior.get("rows"):
                found.append(prior["id"] + ":missing")
            continue
        if item["last"] < prior["last"]:
            found.append(prior["id"] + ":last")
        if prior["rows"] and prior["first"] < item["first"]:
            found.append(prior["id"] + ":first")
        # A changed rule for DTCC's trades may leave some days without a rate.
        restated = "DTCC" in prior.get("source", "") and item.get("convention") != prior.get("convention")
        if item["rows"] < prior["rows"] * (.95 if restated else 1):
            found.append(prior["id"] + ":rows")
        held = {e["date"] for e in item.get("quarantine") or ()}
        if any(e["date"] not in held for e in prior.get("quarantine") or ()):
            found.append(prior["id"] + ":quarantine")
    return found


def reset_invalid_accuracy(latest):
    """Ask the ingest's own validator (Node) which accuracy blocks it would refuse,
    and replace only those with an empty block so one series cannot stop the whole
    index from publishing. Returns [(id, why codes)]. No-op without Node."""
    import json
    import shutil
    import subprocess
    import tempfile
    node = shutil.which("node")
    script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "scripts", "history_index_check.mjs")
    if not node or not os.path.exists(script):
        return []
    with tempfile.NamedTemporaryFile(suffix=".gz", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        tmp.write(pack(latest))
        tmp.flush()
        done = subprocess.run([node, script, "--bad-accuracy", tmp.name], capture_output=True,
                              text=True, timeout=300, check=False)
    if done.returncode:
        return []
    bad = json.loads(done.stdout or "[]")
    ids = {b["id"]: b["why"] for b in bad}
    for item in latest["series"]:
        if item["id"] in ids:
            scope = item["accuracy"].get("scope") if isinstance(item.get("accuracy"), dict) else None
            item["accuracy"] = {"scope": scope if scope in ("full", "recent") else "recent",
                                "from": "", "through": "", "checks": {}, "prior": {}, "gaps": 0}
    return sorted(ids.items())


def safe_note(line):
    """Append one public-safe line (ids, codes, counts) for the Actions log."""
    path = os.environ.get("HISTORY_SAFE")
    if path:
        with open(path, "a", encoding="ascii") as stream:
            print(line, file=stream)


def refresh(store, specs, provider, mode, run_id, now, *, health=False, remote_checks=False):
    raw = store.transfer()
    index = unpack(raw) if raw else {"series": []}
    previous = {s["id"]: s for s in index["series"]}
    reconcile(specs, previous)
    asof = schedule("FX", True, now)[0]
    if asof < index.get("asof", ""):
        raise ValueError("Out-of-order run")
    full = mode == "full" or not raw
    # DTCC closes are recomputed, not observed. When their rule changes, the next full run restates the stored ones.
    restated = {s["id"] for s in specs if s.get("feed") in {"sdr", "swap_curve"}
                and (p := previous.get(s["id"])) and p["rows"] and p["convention"] != s["convention"]}
    calendars = {s["id"]: observation(s, now) for s in specs}
    end = max(e for e, _ in calendars.values())
    start = (date.fromisoformat(end) - timedelta(days=35)).isoformat()
    ctx = provider.prepare(specs, FIRST if full else start, end, full)
    # Keep references to the exact immutable columns selected for publication,
    # including retained shards after an outage. No second Blob read or rewrite.
    from .accuracy import Book, WINDOW, audit as audit_book
    selected, secondary, starts = {}, {}, {}
    ranges, revalidated, thin = {}, {}, {}
    forward_evidence = {}
    quote_times = {}

    # Consult only the previous immutable peer, never a parallel worker's
    # provisional correction. Reuse these two loads in the workers below.
    peers = {}
    for key in ("USDCNH", "AUDCNH"):
        if previous.get(key, {}).get("rows") and key in calendars:
            try:
                peers[key] = store.load(previous[key])
            except Exception:
                pass  # The normal resume path will retry and report the outage.

    def process(spec):
        key = spec["id"]
        expected, forward = calendars[key]
        if spec.get("feed") == "source_blocked":
            item = dict(blank(spec), status="source_blocked")
            return freshness(item, expected, forward), dict(
                id=key, excluded="source_blocked", added=0, revised=0, updated=False)
        prior = previous.get(key)
        # Retained rows need the current calendar even after an outage.
        prior = dict(prior, calendar=spec["calendar"]) if prior and prior["rows"] else None
        if prior:
            prior.pop("failure_code", None)
        review = Review(spec, previous.get(key), expected)
        data = None
        phase = "resume"
        try:
            old = peers.get(key) or (store.load(prior) if prior else None)
            if prior:
                if (old["id"] != key or len(old["d"]) != prior["rows"] or
                        old["d"][-1] != prior["last"] or old["d"][0] != prior["first"]):
                    raise ValueError("Inconsistent previous coverage")
                if any(prior[k] != spec[k] for k in ("source", "symbol", "unit")):
                    raise ValueError("Explicit source reconciliation required")
                if prior["prefix"] and prior["prefix"].split(" through ")[0] != spec.get("prefix"):
                    raise ValueError("Explicit historical source reconciliation required")
                selected[key] = old
                starts[key] = old["d"][-WINDOW:][0]
            review.inspect(prior, old)
            review.peer = peer_closes(key, peers, previous)
            phase = "fetch"
            lower = FIRST if full or not old else min(start, old["d"][-(WINDOW + 1):][0])
            if spec.get("feed") == "em_benchmarks":
                from .em_benchmarks import covered
                spec = dict(spec, tpex_covered=covered(previous) if full else None)
            if spec.get("discontinued"):
                lower = min(lower, expected)
            if full and prior and key == "TOPIX" and spec["feed"] == "listed":
                spec = dict(spec, topix_existing=old["d"])
            # Retry a missing prefix on append too. Stop requesting deep
            # history once the original Yahoo/Naver boundary is established.
            recover_ks200 = False
            if key == "KOSPI200" and spec["feed"] == "listed":
                spec = dict(spec, stored_ks200_day=(prior or {}).get("last"))
                recover_ks200 = bool(prior and not prior.get("prefix_last"))
                if recover_ks200:
                    lower = FIRST
            if full and spec.get("hk_reference") and prior and not prior.get("prefix_last"):
                # Verify the join against the first stored ADB close, not just today's snapshot.
                spec = dict(spec, hk_boundary=(old["d"][0], old["c"][0]))
            with capture() as events:
                try:
                    batch = provider.fetch(ctx, spec, lower, expected)
                finally:
                    if key in ("XAUUSD", "XAGUSD"):
                        review.observe(events)
                    review.observe(getattr(ctx, "rejected", {}).get(key, ()))
            phase = "merge"
            if full and key in restated:
                old = restate(old, batch["primary"])
            (item, data, audit), batch = review.combine(spec, old, batch, full or recover_ks200, prior)
            if key in restated and not full:
                item["convention"] = prior["convention"]    # its older sessions still wait for a full run
            if audit.get("exchange_sessions"):
                # A publisher cannot independently corroborate its own fill.
                supplied = set(audit["exchange_sessions"])
                batch = dict(batch, secondary=[r for r in batch.get("secondary", ()) if r[0] not in supplied])
            if batch.get("secondary"):
                secondary[key] = {r[0]: r[4] for r in batch["secondary"]
                                  if r[0] <= expected and r[4] is not None}
            phase = "encode"
            payload = pack(data)
            item.update(bytes=len(payload), sha256=digest(payload))
            audit.update(updated=not prior or item["sha256"] != prior["sha256"])
            if audit["updated"]:
                phase = "stage"
                store.transfer(payload, id=key, sha=item["sha256"])
            selected[key] = data
            if (key, lower, expected) in getattr(ctx, "quote_hours", {}):
                try:
                    quote_times[key] = fx_quotes.matched(ctx, key, lower, expected, data)
                except Exception:
                    pass  # The optional label never changes the selected shard.
            if not prior or (recover_ks200 and item["first"] < prior["first"]):
                starts[key] = data["d"][0]
            try:
                from .review_evidence import publisher_dates
                publisher_dates(spec, batch, data, revalidated, ranges)
                if spec.get("feed") in {"swap_curve", "malaysia_benchmarks"} and batch.get("thin_sessions"):
                    thin[key] = frozenset(batch["thin_sessions"])
                if spec.get("feed") == "forward_prints" and batch.get("forward_evidence"):
                    forward_evidence[key] = batch["forward_evidence"]
            except Exception:
                pass  # Optional controls cannot invalidate or supply a shard.
        except NoPrints as exc:
            # Only verified tapes can report sparse days. Keep any good history
            # (including historical comparison results) byte-for-byte intact.
            if phase != "fetch" or spec["source"] not in PRINT_SOURCES:
                raise
            shallow = exc.reason == "below_depth"
            item = dict(prior) if prior else blank(spec)
            if shallow or not prior:
                item.update(status="below_depth" if shallow else "no_prints", checked="")
            elif item["status"] in {"failed", "below_depth"}:
                item.update(status="ok", checked="")
            audit = dict(print_status=exc.reason, added=0, revised=0, updated=False)
        except Exception as exc:
            # An outage, rejected bar or storage failure must not truncate a shard,
            # overwrite its source identity or leave yesterday's check marked valid.
            blocked = (phase == "fetch" and isinstance(exc, SourceBlocked)
                       and key == "NZON" and exc.code == "http_403")
            item = dict(prior, checked="", status="failed") if prior else blank(spec)
            if blocked:
                item["status"] = "blocked"
            audit = dict(failure=type(exc).__name__, phase=phase, added=0, revised=0, updated=False)
            audit["failure_code"] = failure_code(exc)
        review.finish(item, audit, data)
        if spec.get("legacy_symbol"):
            # A temporary failure of a canonical node must not hide a newly
            # retired ticker from search or change its unit or stored data.
            item.update(aliases=spec["aliases"], source_note=spec["source_note"], name=spec["name"])
            audit.update(former_source="Investing.com", former_symbol=spec["legacy_symbol"],
                         former_id=spec.get("retired_id", key), source=spec["source"])
        return freshness(item, expected, forward, now=now), dict(id=key, **audit)

    # Futures come last. The daily run starts before the 18:00 New York reopening and Yahoo has the settlements after it.
    order = sorted(range(len(specs)), key=lambda i: str(specs[i].get("symbol")).endswith("=F"))
    with ThreadPoolExecutor(max_workers=8) as pool:
        done = dict(zip(order, pool.map(process, [specs[i] for i in order])))
    series, results = map(list, zip(*(done[i] for i in range(len(specs)))))
    # An unchanged shard may carry yesterday's reason. Expose only the
    # current allowlisted code, and only on release-aware private indexes.
    for item, result in zip(series, results, strict=True):
        item.pop("failure_code", None)
        if "cadence" in item and "failure" in result:
            phase = result["phase"]
            item["failure_code"] = phase if phase in {"resume", "encode", "stage"} else result["failure_code"]
    summary = dict(asof=asof, total=len(series), stale=sum(s["stale"] > 0 for s in series),
                   failed=sum("failure" in r for r in results))
    latest = dict(version=1, asof=asof, generated=now.astimezone(UTC).isoformat(), run=run_id,
                  series=series, total_bytes=sum(s["bytes"] for s in series),
                  stale_count=summary["stale"], failed_count=summary["failed"])
    receipt = dict(**summary, run=run_id, generated=latest["generated"], mode=mode,
                   series_updated=sum(r["updated"] for r in results),
                   rows_added=sum(r["added"] for r in results),
                   rows_revised=sum(r["revised"] for r in results), series=results)
    write_summary(specs, series, results, previous)
    # First deployment can be an append. Baseline the entire selected file
    # without expanding the ten-session acquisition revision window.
    # The accuracy audit only flags. Any exception inside it (Book construction,
    # a check, the report) must never stop the receipt or the active index from
    # publishing: drop every partial accuracy field and publish without a report.
    try:
        changed = any(s.get("quarantine") != previous.get(s["id"], {}).get("quarantine")
                      for s in series)
        masked = {}
        metadata = {s["id"]: dict(s) for s in series}
        for key, meta in metadata.items():
            if meta.get("quarantine") and key in selected:
                physical = selected[key]
                visible = selected[key] = usable(physical, meta)
                # Check the digest-pinned physical count first. Use precisely
                # the same mask as the reader for released dates and gaps.
                if (visible is not physical and meta["rows"] == len(physical["d"])
                        and (meta["first"], meta["last"]) == (physical["d"][0], physical["d"][-1])):
                    removed = sorted(set(physical["d"]) - set(visible["d"]))
                    if removed:
                        masked[key] = removed
                        meta.update(rows=len(visible["d"]), first=next(iter(visible["d"]), ""),
                                    last=next(reversed(visible["d"]), ""))
        baseline = full or changed or any(s["rows"] and "verdicts" not in s.get("accuracy", {})
                                          for s in previous.values())
        book = Book({s["id"]: s for s in specs}, metadata, selected,
                    full=baseline, secondary=secondary, starts=starts, previous=previous, asof=asof)
        book.pinned, book.thin = set(selected), thin
        book.fx_cuts = getattr(ctx, "fx_cuts", {})
        book.fx_evidence = getattr(ctx, "fx_evidence", {})
        book.forward_evidence = forward_evidence
        book.masked, book.ranges, book.revalidated = masked, ranges, revalidated
        report = audit_book(book, series, remote=remote_checks)
        # Keep one bounded last-full summary after daily appends. Never carry it
        # across registry migrations or nest yesterday's report recursively.
        old_report = index.get("accuracy_report", {})
        if not baseline and old_report and {s["id"] for s in index["series"]} == book.specs.keys():
            if old_report["window"] == "full":
                report["baseline"] = dict(asof=index["asof"], counts=old_report["counts"], fx=old_report["fx"])
            elif "baseline" in old_report:
                report["baseline"] = old_report["baseline"]
        receipt["accuracy"] = report
        latest["accuracy_report"] = {k: report[k] for k in
                                     ("window", "counts", "recent", "fx", "recent_fx", "baseline", "fx_review") if k in report}
        from technicals.chart_archive import json_bytes
        try:
            reset = reset_invalid_accuracy(latest)
        except Exception:  # noqa: BLE001 - the ingest still validates the index
            reset = []
        if reset:
            safe_note("accuracy_reset=%d %s" % (len(reset), " ".join(
                "%s[%s]" % (key, ",".join(why)) for key, why in reset[:10])))
        if len(json_bytes(latest)) > 12_000_000:
            raise ValueError("Oversize private accuracy report")
        pack(latest)
        pack(receipt)
    except Exception as exc:  # noqa: BLE001 - diagnostics must not block publication
        for row in series:
            row.pop("accuracy", None)
        latest.pop("accuracy_report", None)
        receipt["accuracy"] = dict(error=type(exc).__name__)
        print("::warning::History accuracy audit failed; index published without it.")
    store.transfer(pack(receipt), receipt=run_id)
    eligible = sum(s["status"] != "source_blocked" for s in series)
    if summary["failed"] and summary["failed"] == eligible:
        raise RuntimeError("No valid primary feeds. Kept the active index.")
    conflicts = publish_conflicts(index["series"], series)
    if conflicts:
        safe_note("conflicts=%d %s" % (len(conflicts), " ".join(sorted(conflicts)[:20])))
    body = pack(latest)
    try:
        store.transfer(body, previous=digest(raw) if raw else "empty")
    except RuntimeError as exc:
        # Keep the refused index on the runner only, for the id-only diagnosis.
        debug = os.environ.get("HISTORY_REFUSED")
        if debug and str(exc) == "History API status 400":
            with open(debug, "wb") as stream:
                stream.write(body)
        raise
    if health:
        from .coverage import stage
        stage(index, latest)
        fx_quotes.stage(latest, quote_times)
        if os.environ.get("NY17_CHECK") == "history":
            try:
                from scripts.close_inputs import history
                history(specs, latest, selected, results)
            except Exception:
                safe_note("NY17 receipt unavailable")
        summary["issues"] = issue_marker(specs, series, results)
    return summary


def main():
    from . import sources
    from .extensions import universe
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["append", "full"], required=True)
    args = parser.parse_args()
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    try:
        output = refresh(Store(), universe(), sources, args.mode, run, datetime.now(UTC),
                         health=True, remote_checks=True)
    except Exception as exc:
        import re
        status = re.fullmatch(r"History API status (\d{3})", str(exc))
        safe_note("error=%s%s" % (type(exc).__name__, " status=" + status.group(1) if status else ""))
        raise
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="ascii") as stream:
        for key, value in output.items():
            print(f"{key}={value}", file=stream)


if __name__ == "__main__":
    main()
