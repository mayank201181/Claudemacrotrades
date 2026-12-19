"""Report-only NY17 check. Receipts never reach the public health file."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import hashlib
import io
import json
import re
import urllib.request
import zipfile

from scripts.close_inputs import manifest, pair
from scripts.close_receipt import NY, RADIUS, SOURCES, TABS, clean_day
from scripts.freshness import PRIMARY, is_session, prior_close, symbol_calendar

# Drivers gained an offshore RMB target separately. Use its dependency-light
# declaration when installed, even if the current feed failed to produce a row.
# The Health runner does not import the full Drivers build or its analytics.
try:
    from drivers_live.rmb import PAIR as RMB_PAIR
except ModuleNotFoundError as exc:
    if exc.name != "drivers_live.rmb":
        raise
    RMB_PAIR = ()

# Minimum overlapping FX universes at the 18 Dec 2026 public cuts. Tests
# check them against the independent tab registries. A disappearing symbol
# must not turn five-way coverage into a silent four-way agreement.
CORE = set("""AUDUSD EURUSD GBPUSD USDCAD USDCNY USDIDR USDINR USDJPY USDKRW USDSGD USDTWD""".split())
CORE.update(RMB_PAIR)
HYBRID = CORE | set("""AUDCAD AUDCHF AUDCNH AUDJPY AUDNZD AUDSGD CADCHF CADJPY CHFJPY EURAUD EURBRL EURCAD EURCHF
EURCNH EURGBP EURHUF EURINR EURJPY EURKRW EURMXN EURNOK EURNZD EURSEK EURSGD EURZAR GBPAUD
GBPCAD GBPCHF GBPJPY GBPNZD GBPSGD GBPZAR NOKJPY NOKSEK NZDCAD NZDCHF NZDJPY NZDUSD SEKJPY
SGDCNH SGDJPY USDBRL USDCHF USDCNH USDHUF USDMXN USDNOK USDPHP USDSEK USDTHB USDTRY USDZAR""".split())
TECH = HYBRID | set("""AUDNOK AUDSEK CADNOK CADSEK CHFNOK CHFSEK GBPNOK GBPSEK NZDNOK NZDSEK USDHKD USDMYR""".split())
VOL = TECH | set("""AUDHKD AUDINR AUDKRW AUDTHB AUDTWD CADSGD CHFSGD CNHJPY EURDKK EURHKD EURPLN EURTRY EURTWD
GBPCNH GBPINR GBPTRY HKDJPY INRJPY KRWJPY NZDSGD SGDHKD SGDINR SGDKRW SGDTHB SGDTWD THBJPY
TWDJPY USDCZK USDDKK USDILS USDPLN""".split())
EXPECTED = dict(technicals=TECH, hybrid=HYBRID, vol=VOL, drivers=CORE, history=VOL)
LIMIT = 2_000_000
TAG = re.compile(r"[A-Za-z0-9+/]{43}=")
WEEK = timedelta(days=7)
DAY = timedelta(days=1)


def stamp(s):
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError("missing time zone")
    return t


def session(now):
    local = now.astimezone(NY)
    return prior_close(local.date() + (DAY if local.hour >= 17 else timedelta()), "FX", "daily")


def snapshot(root, tab):
    body = (root / tab / PRIMARY[tab]).read_bytes()
    return hashlib.sha256(body).hexdigest(), manifest(tab, json.loads(body))


def read_archive(api, artifact, token):
    """Use the fixed GitHub path. Never forward the token to a signed redirect."""
    number = artifact["id"]
    if type(number) is not int or number <= 0 or not 0 < artifact["size_in_bytes"] <= LIMIT:
        raise ValueError("invalid artifact")
    url = f"{api}/actions/artifacts/{number}/zip"
    req = urllib.request.Request(url, headers={"User-Agent": "MacroDesk-health"})
    req.add_unredirected_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=12) as f:
        raw = f.read(LIMIT+1)
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if len(raw) > LIMIT or (artifact.get("digest") and artifact["digest"] != digest):
        raise ValueError("artifact changed")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info, = archive.infolist()
        if info.filename != "ny17-receipt.json" or not 0 < info.file_size <= LIMIT:
            raise ValueError("invalid receipt member")
        return json.loads(archive.read(info))


def validate(tab, doc, edition, run, now, published=None):
    """Strict allowlist. Keep private tags only until comparison is finished."""
    rid = f"{run['id']}-{run['run_attempt']}"
    at = stamp(doc["at"])
    if not (set(doc) == {"v", "tab", "run", "edition", "kid", "at", "rows"}
            and doc["v"] == 1 and doc["tab"] == tab and doc["run"] == rid
            and doc["edition"] == edition and TAG.fullmatch(doc["kid"])
            and now-WEEK <= stamp(run["run_started_at"]) <= at <= stamp(run["updated_at"]) <= now
            and 0 < len(doc["rows"]) <= 180):
        raise ValueError("wrong edition")
    if published is not None and set(doc["rows"]) != set(published):
        raise ValueError("different universe")
    for key, r in doc["rows"].items():
        day, source, stale = r["d"], r["src"], r["stale"]
        if (not pair(key) or source not in SOURCES or type(stale) is not bool
                or (day is not None and not clean_day(day))
                or (published is not None and published[key] != (day, source, stale))):
            raise ValueError("invalid source")
        if set(r) == {"d", "src", "stale"}:
            continue
        if (set(r) != {"d", "src", "stale", "equal", "center", "band"} or not day
                or source == "excluded" or date.fromisoformat(day) > session(at)
                or not is_session("FX", date.fromisoformat(day))
                or not TAG.fullmatch(r["equal"]) or not TAG.fullmatch(r["center"])
                or type(r["band"]) is not list or len(r["band"]) != 2*RADIUS + 1
                or any(not TAG.fullmatch(v) for v in r["band"])
                or sorted(set(r["band"])) != r["band"] or r["center"] not in r["band"]):
            raise ValueError("invalid observation")
    return doc


def receipt(tab, snapshot, history, now, api, token, get):
    if not token:
        return None
    expected_path = ".github/workflows/" + tab + ".yml"
    if tab == "history":
        run = history
    else:
        if not snapshot:
            return None
        url = f"{api}/actions/workflows/{tab}.yml/runs?per_page=10&branch=main"
        # A failed newer publication is not evidence for an earlier receipt.
        run = next(r for r in get(url, token)["workflow_runs"]
                   if r["status"] == "completed" and r["conclusion"] != "skipped")
    if (not run or run["path"] != expected_path or run["head_branch"] != "main"
            or run["status"] != "completed" or run["conclusion"] != "success"
            or run["event"] not in {"workflow_dispatch", "workflow_run", "push", "schedule"}
            or run["head_repository"]["full_name"] != api.split("/repos/")[-1]
            or type(run["id"]) is not int or type(run["run_attempt"]) is not int):
        return None
    rid = f"{run['id']}-{run['run_attempt']}"
    listing = get(f"{api}/actions/runs/{run['id']}/artifacts?per_page=100", token)
    a, = [a for a in listing["artifacts"] if a["name"] == f"ny17-{tab}-{rid}" and not a["expired"]]
    doc = read_archive(api, a, token)
    edition, rows = (rid, None) if tab == "history" else snapshot
    return validate(tab, doc, edition, run, now, rows)


def evaluate(symbol, headers, receipts, close, due):
    """Compare all valid same-date peers. Shared feeds do not constitute votes."""
    market = symbol_calendar(symbol, "hybrid")
    local = prior_close(close + DAY, "FX+" + market, "daily") if market != "FX" else close
    by_date, members, dates = {}, {}, set()
    stale = False
    for tab in TABS:
        header = headers.get(tab, {}).get(symbol)
        receipt = receipts.get(tab) or {}
        row = receipt.get("rows", {}).get(symbol)
        if not (symbol in EXPECTED[tab] or tab == "history" or header or row):
            continue
        day = row["d"] if row else (header[0] if header else None)
        state = "missing"
        if day:
            d = date.fromisoformat(day)
            if d > close or not is_session("FX", d):
                state = "invalid"
            else:
                dates.add(day)
                lagging = d < local or bool(row["stale"] if row else header[2])
                if lagging and d < local and close > due and d >= due:
                    state = "rolling"
                elif lagging:
                    state = "stale"
                    stale = True
                elif not row:
                    state = "unverified"
                elif row["src"] == "excluded":
                    state = "other_cut"
                elif "equal" in row:
                    state = "local" if d < close else "ok"
                    by_date.setdefault(day, []).append((tab, row))
        members[tab] = dict(d=day, state=state)
    # The worst distance is pairwise. No chain of nearby prints can disguise
    # a wide spread at opposite ends. Labels A/B/... are local to one date.
    tier = "unverified"
    wide = []
    for day, items in sorted(by_date.items()):
        if len(items) < 2:
            continue
        if tier == "unverified":
            tier = "match"
        groups = {}
        for i, (tab, r) in enumerate(items):
            members[tab]["group"] = groups.setdefault(r["equal"], chr(65+len(groups)))
            for other, q in items[:i]:
                if r["equal"] != q["equal"]:
                    if r["center"] not in q["band"] or q["center"] not in r["band"]:
                        tier = "wide"
                        wide.append([other, tab])
                    elif tier == "match":
                        tier = "near"
    different_dates = len(dates) > 1
    gap = any(r["state"] in {"missing", "unverified", "invalid", "other_cut"} for r in members.values())
    if tier == "wide":
        status = "wide"
    elif stale or any(r["state"] == "invalid" for r in members.values()):
        status = "dates" if different_dates else "stale"
    elif any(r["state"] == "rolling" for r in members.values()):
        status = "rolling"
    elif gap:
        status = "partial"
    elif different_dates:
        status = "holiday"
    else:
        status = tier
    return dict(id=symbol, status=status, prices=tier, different_dates=different_dates,
                expected=local.isoformat(), members=members, wide=wide)


def report(now, due, snapshots, receipts, previous=None):
    close = session(now)
    headers = {tab: snap[1] for tab, snap in snapshots.items()}
    symbols = VOL.union(*(set(v) for v in headers.values()))
    # A key rotation must not masquerade as a synchronized change in prices.
    mixed = len({r["kid"] for r in receipts.values() if r}) > 1
    if mixed:
        receipts = {}
    pairs = [evaluate(k, headers, receipts, close, due) for k in sorted(symbols)]
    counts = {k: sum(p["status"] == k for p in pairs) for k in
              ("wide", "near", "match", "partial", "rolling", "holiday", "dates", "stale")}
    # A wide pair can simultaneously be missing another tab. Never use
    # such a check as a complete weekly baseline, even if it raised a flag.
    complete = all(receipts.get(t) for t in TABS) and all(
        m["state"] in {"ok", "local"} for p in pairs for m in p["members"].values())
    alert = counts["wide"] + counts["dates"] + counts["stale"]
    status = "warn" if alert else "ok" if complete else "partial"
    # Compare with the previous week's last complete check for this same
    # session. A late-arriving/incomplete edition never replaces a usable one.
    today = close.isoformat()
    past = {}
    try:
        def cohort(rows):
            return [(p["id"], sorted(p["members"])) for p in rows]
        comparable = cohort(pairs) == cohort(previous["ny17"]["pairs"])
        for d in previous["ny17"]["daily"][-8:] if comparable else ():
            if (set(d) == {"session", "alerts", "n"} and clean_day(d["session"])
                    and (close-WEEK).isoformat() <= d["session"] <= today
                    and type(d["alerts"]) is int and type(d["n"]) is int and 0 <= d["alerts"] <= d["n"] <= 180):
                past[d["session"]] = d
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    if complete:
        past[today] = dict(session=today, alerts=alert, n=len(pairs))
    old = past.get((close-WEEK).isoformat())
    return dict(session=today, status=status, complete=complete, counts=counts, alerts=alert,
                change_1w=alert-old["alerts"] if complete and old and old["n"] == len(pairs) else None,
                daily=[past[k] for k in sorted(past)], pairs=pairs, key_change=mixed,
                verified=[t for t in TABS if receipts.get(t)])


def check(now, due, snapshots, history, previous, api, token, get):
    def load(tab):
        try:
            return receipt(tab, snapshots.get(tab), history, now, api, token, get)
        except Exception:
            return None  # Never emit provider text, signed redirect URLs or private data.
    with ThreadPoolExecutor(max_workers=len(TABS)) as pool:
        receipts = dict(zip(TABS, pool.map(load, TABS)))
    return report(now, due, snapshots, receipts, previous)
