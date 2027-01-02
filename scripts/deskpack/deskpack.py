"""DESK PACK: one short read of the Astra and Gemini-era data that the Macro Takeaways did not read before (R62).

Run inside the Takeaways run (Fable or Opus), no arguments, Python standard library only:
    curl -sSL https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/main/scripts/deskpack/deskpack.py -o deskpack.py
    python3 -I deskpack.py > desk_pack.txt

It reads only public, derived files on this repo's data branches and the static reference card on main. It writes
to stdout only, never to Drive, Supabase or any other store: the run that calls it is its only reader, so there is
no second writer of anything. Every section prints its own failure line instead of stopping the pack.

Sections: 0 INDEX (data-branch freshness), 1 COUNTRIES (releases due yesterday/today with the latest value and its
comparison, 10-year extremes, central bank and data calendar for the next 7 days), 2 VOL (IV and IV/RV extremes,
ranges travelling more or less than usual), 3 HYBRID and CORRELATIONS (freshness and adjusted counts; R55, R58, R59 read them),
4 TECHNICALS (freshness only; information only by the owner's rule, never cited), T TA SUMMARY (C05 per-asset technical state, what changed today), A ALT DATA (US high-frequency reads + ship-tracked trade for 27 economies and 7 chokepoints, HK arrivals; ALERTS first; comparisons only), B DESK ATTENTION (unusual vs own history), B2 POTENTIAL TRADES (extreme + catalyst), S SEASONALITY (calendar context), R DESK REFERENCE (Astra base rates).
"""
import datetime as dt
import hashlib
import json
import math
import re
from statistics import median, stdev
import urllib.request

RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
UA = {"User-Agent": "MacroDesk/DeskPack"}
ATTENTION_PATH = "attention-data/desk_attention.txt"
ATTENTION_LIMIT = 5000
SQUEEZE_PATH = "attention-data/desk_attention.json"
POTENTIAL_PATH = "attention-data/potential_trades.txt"
EDITION_LIMITS = {ATTENTION_PATH: ATTENTION_LIMIT, POTENTIAL_PATH: 3000}
# Daily market series are already in the market pack; the Countries section keeps the macro releases.
MARKET_BLOCKS = {"markets", "fx_detail", "rates_curve", "energy_commodities", "financial_conditions"}
SLOW = ("annual", "semiannual", "fiscal monitor", "triennial", "budget", "event", "on change", "schedule")


def get(path, as_json=True, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(RAW + path, headers=UA), timeout=timeout) as r:
        # Bound both ranked feeds before decoding (up to four UTF-8 bytes per character).
        if path == SQUEEZE_PATH:
            b = r.read(2_000_001)
            if len(b) > 2_000_000:
                raise ValueError("Oversized desk edition")
        else:
            b = r.read(4 * EDITION_LIMITS[path] + 1) if path in EDITION_LIMITS else r.read()
    return json.loads(b) if as_json else b.decode("utf-8")


def sgt_today():
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date()


def age_days(iso, today):
    try:
        return (today - dt.date.fromisoformat(str(iso)[:10])).days
    except Exception:
        return None


XMAS_OPEN = {"NKY", "N225", "JGB10Y", "JP10Y", "CSI300", "FTXIN9", "SET"}  # Tokyo, mainland China, Bangkok


def open_day(d, asset=None):
    """A weekday on which markets trade: never 1 January, and on 25 December only the assets of XMAS_OPEN."""
    return d.weekday() < 5 and (d.month, d.day) != (1, 1) and ((d.month, d.day) != (12, 25) or asset in XMAS_OPEN)


def fresh_label(iso, today, asset=None):
    """FRESH only when as_of is the previous open weekday or later (owner rule, 6 Dec 2026); otherwise how many of
    them it is behind. The old test (up to 3 calendar days) called a Monday file FRESH on Thursday."""
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except Exception:
        return "STALE (no as-of date)"
    exp = today - dt.timedelta(days=1)
    while not open_day(exp, asset):
        exp -= dt.timedelta(days=1)
    if d >= exp:
        return "FRESH"
    n = 0
    while d < exp:
        d += dt.timedelta(days=1)
        n += open_day(d, asset)
    return f"STALE by {n} weekday{'s' if n != 1 else ''}"


def sample_line(doc, today, kind, label=fresh_label, now=None):
    """Shared with bundle. A bad optional comparison must not cost the other sections."""
    def day(stamp):
        d = dt.date.fromisoformat(stamp)
        if d.isoformat() != stamp:
            raise ValueError
        return d

    def counts(row, names):
        return all(type(row[k]) is int and 0 <= row[k] < 10**9 for k in names.split())

    weekly = kind == "dtcc_compare"
    prefix = "DTCC FX" if weekly else "20 vs prior 250 · all pairs"
    invalid = f"{prefix} unavailable on {today} · invalid dates or counts"
    try:
        cut, c = day(doc["as_of"]), doc[kind]
        if not weekly:
            if not (counts(doc, "pairs") and counts(c, "shared nominal bh by flips flips_by")
                    and c["by"] <= c["bh"] <= c["nominal"] <= doc["pairs"]
                    and max(c["shared"], c["flips"]) <= doc["pairs"]
                    and c["flips_by"] <= min(c["by"], c["flips"])
                    and day(c["first_end"]) <= day(c["last_end"]) <= cut <= today):
                return invalid
            return (f"20 vs prior 250 · all {doc['pairs']} pairs ({c['shared']} sharing spread legs), "
                    f"ends {c['first_end']} to {c['last_end']} ({label(c['first_end'], today)} oldest). "
                    f"Below 5% · nominal {c['nominal']}, BH {c['bh']}, BY {c['by']} ({c['flips_by']}/{c['flips']} flips).")
        stamp, due = c["report_date"], day(c["due_date"])
        utc_day = now.astimezone(dt.timezone.utc).date() if now else today
        if not (counts(c, "observed prior_observed checked prior_checked matched unsupported pairs")
                and c["matched"] <= c["observed"] <= c["checked"]
                and c["matched"] <= c["prior_observed"] <= c["prior_checked"]
                and c["unsupported"] <= c["pairs"] and due <= cut <= today and due < min(today, utc_day)):
            return invalid
        routes = f"Unsupported {c['unsupported']}/{c['pairs']} pairs."
        if stamp is None:
            if c["prior_date"] is not None or c["checked"] or c["prior_checked"]:
                return invalid
            return (f"DTCC FX due {due} ({label(str(due), today)}) · report unverified, "
                    f"weekly changes unavailable. {routes}")
        report = day(stamp)
        if report > due or (report - day(c["prior_date"])).days != 7:
            return invalid
        lag = f", report late vs {due}" if report < due else ""
        current = f"{c['observed']}/{c['checked']}" if c['checked'] else "unverified"
        prior = f"{c['prior_observed']}/{c['prior_checked']}" if c['prior_checked'] else "unverified"
        return (f"DTCC FX {stamp} ({label(stamp, today)}{lag}) · {c['matched']} pair-tenors matched 1W. "
                f"≥3 prints / verified cells {current} vs {prior} on {c['prior_date']}. {routes}")
    except (KeyError, TypeError, ValueError):
        return invalid


def rmb_line(doc, now):
    """Use the Drivers cut for both legs. No earlier release or undated prior can supply the fixing gap."""
    from zoneinfo import ZoneInfo

    def day(value):
        d = dt.date.fromisoformat(value)
        if d.isoformat() != value:
            raise ValueError
        return d

    def number(x, cap):
        return type(x) in (int, float) and abs(x) <= cap

    try:
        r = doc["rmb"]
        end = day(r["as_of"])
        ny = ZoneInfo("America/New_York")
        mark = dt.datetime.combine(end, dt.time(17), ny)
        built = dt.datetime.fromisoformat(doc["built_at"])
        expiry = dt.datetime.fromisoformat(r["next_close"])
        due = expiry.astimezone(ny)
        if (expiry.utcoffset() != dt.timedelta() or not mark <= built <= now
                or due.time() != dt.time(17) or due.weekday() >= 5
                or not 0 < (due.date()-end).days <= 15 or end.weekday() >= 5
                or not all(mark <= dt.datetime.combine(day(doc["input_dates"][k]), dt.time(17), ny) <= built
                           for k in ("USDCNH", "USDCNY"))):
            raise ValueError
        label = f"USDCNH − USDCNY {end} NY17"
        if now >= due:
            days = (now.astimezone(dt.timezone.utc)-expiry).days + 1
            return f"{label} · STALE by {days} calendar day{'s' if days != 1 else ''}, withheld"
        if (type(r["n"]) is not int or not 60 <= r["n"] <= 252 or not day(r["first"]) < day(r["last"]) < end
                or not number(r["basis"], 120000) or not number(r["pct"], 100) or r["pct"] < 0):
            raise ValueError
        line = f"{label} · {r['basis']:+.1f} pips P{r['pct']:.1f} vs {r['n']} prior"
    except (KeyError, TypeError, ValueError, OverflowError):
        return "USDCNH − USDCNY · comparison unavailable"
    try:
        q = r["fix"]
        days = (end-day(q["base"])).days
        if (q["d"] != r["as_of"] or days not in (7, 28) or r[f"w{days//7}"]["base"] != q["base"]
                or not all(number(q[k], 240000) for k in ("cnh", "cny", "cnh_change", "cny_change"))
                or abs(q["cnh"]-q["cny"]-r["basis"]) > .101):
            raise ValueError
        return (line + f" · spot − PBoC 09:15 Shanghai fix (CNH then CNY) {q['cnh']:+.1f}/{q['cny']:+.1f} pips "
                f"(Δ{days//7}w {q['cnh_change']:+.1f}/{q['cny_change']:+.1f} vs {q['base']})")
    except (KeyError, TypeError, ValueError):
        return line + " · matched PBoC gap unavailable"


def fmt(x, nd=2):
    if x is None:
        return "n/a"
    try:
        return f"{float(x):,.{nd}f}"
    except Exception:
        return str(x)


def driver_comparisons(today, now=None):
    """At most five dated comparisons. Embedded once by bundle 2g."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = []

    def published(value):
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value):
            raise ValueError
        issued = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if issued > now:
            raise ValueError
        return issued.date()

    def stamp(value):
        day = dt.date.fromisoformat(value)
        if day > today or day.isoformat() != value:
            raise ValueError
        return day

    def pair(a, b, maximum):
        if not all(type(v) in (int, float) and abs(v) <= maximum for v in (a, b)):
            raise ValueError
        return f"{a:+.3f} / {b:+.3f}"

    try:
        d = get("drivers-data/drivers.json", timeout=10)
        issued = published(d["built_at"])
        targets = {t["key"]: t for t in d["targets"]}
        risk = d.get("dollar", {}).get("risk", {})
    except Exception:
        targets, risk = {}, {}
    try:
        p = targets["NKY"]["tokyo"]
        r = next(k for k in p["rows"] if k["key"] == "SPX")
        start, end = stamp(p["first"]), stamp(p["to"])
        if p["n"] != 60 or not start < end <= issued or stamp(r["prior_last"]) >= end:
            raise ValueError
        out.append(f"NKY vs SPX, 60 common changes {start} to {end} ({fresh_label(end, today)}), "
                   f"prior US / later same-date correlation {pair(r['known'], r['later'], 1)}")
    except Exception:
        out.append("NKY vs SPX comparison unavailable")
    try:
        q, m = targets["SPX"]["freeze"], targets["SPX"]["model"]
        base, end = stamp(q["base"]), stamp(q["to"])
        if not base < end <= issued or q["to"] != m["to"] or [x["key"] for x in q["parts"]] != m["drivers"]:
            raise ValueError
        out.append(f"SPX 21-change residual {base} to {end} ({fresh_label(end, today)}), "
                   f"rolling / frozen {pair(m['resid_1m'], q['residual'], 1000)} pp")
    except Exception:
        out.append("SPX refit comparison unavailable")
    if targets and d.get("rmb") is not None:
        out.append(rmb_line(d, now))
    try:
        d = get("flows-data/flows.json", timeout=10)
        m = d["matched_4w"]
        prior, end = stamp(m["prior_end"]), stamp(m["end"])
        if (end > published(d["generated_utc"]) or end - prior != dt.timedelta(weeks=4)
                or m["end"] != d["week_end"] or end.weekday() != 4):
            raise ValueError
        for origin in ("Japan", "Europe"):
            q, status = m["origins"][origin], d["origins"][origin]
            n, total = q["matched"], q["eligible"]
            if not (type(n) is type(total) is int and 0 < n <= total <= 5000 and
                    all(q[p]["cash"] * q[p]["pct"] >= 0 for p in ("prior", "latest"))):
                out.append(f"{origin} matched flow unavailable")
                continue
            current = (status["status"] == "ok" and dt.datetime.fromisoformat(status["next_due_utc"]) > now
                       and stamp(status["due"]) < end + dt.timedelta(weeks=1))
            out.append(f"{origin} unhedged flow, matched {n}/{total} classes, 4w to {prior} / {end} "
                       f"({'current' if current else 'STALE'}) "
                       f"{pair(q['prior']['pct'], q['latest']['pct'], 10000)} % of opening assets")
    except Exception:
        out.append("Matched flows unavailable or incomplete")
    try:
        end = stamp(risk["to"])
        pct = risk["hinge60_pct5y"]
        if end > issued or type(pct) is not int or not 0 <= pct <= 100:
            raise ValueError
        slopes = pair(risk["hedge60"], risk["hinge60"], 100)
        out.append(f"DXY % per −1% SPX, 60d to {end} ({fresh_label(end, today)}), down-only (R37) / "
                   f"full sample (shared intercept) {slopes}, latter p{pct} vs 5y")
    except Exception:
        out.append("DXY haven comparison unavailable")
    return out


def cftc_exposures(data, date):
    """Called inside the CFTC release gate. Keep the three risk comparisons independent."""
    x = data["meta"].get("exposures")
    if not x:  # Older publication
        return ""
    withheld = f"C RISK · {date} · incomplete or mismatched data, comparisons withheld\n"
    try:
        day = dt.date.fromisoformat(date)
        switch = dt.date(2026, 12, 14)
        prior = day - dt.timedelta(weeks=1)
        transition = prior < switch <= day
        if transition:
            prior = switch - dt.timedelta(days=6)
        if (day.weekday() not in ((0, 2) if day >= switch else (1,))
                or x["d"] != date or x["from"] != prior.isoformat()):
            return withheld
        stamp = f"{day:%a} {date} vs {prior:%a} {prior}" + (" transition" if transition else "")
        valid = {r["key"] for r in data["rows"] if r["d"] == date and r.get("report") == "tff"
                 and type(r["g"].get("lev", {}).get("net")) is int}

        def valid_numbers(obj, fields, types=(int, float)):
            return all(type(obj.get(f)) in types and abs(obj[f]) < 1e16 for f in fields)

        def pair(obj, field, change="chg", scale=1):
            if not valid_numbers(obj, (field, change), (int,) if scale == 1 else (int, float)):
                return "—"

            def show(v):
                if not v:
                    return "0" if scale == 1 else "0.00"
                if scale == 1:
                    return f"{v:+,}"
                if 0 < abs(v/scale) < .005:
                    return "+<0.01" if v > 0 else "−<0.01"
                return f"{v/scale:+.2f}"
            return f"{show(obj[field])} (Δ {show(obj[change])})"

        fx = x["usd"]["lev"]
        g10, em = set("EUR JPY GBP CHF CAD AUD NZD".split()), set("MXN BRL ZAR".split())
        covered = valid - set(fx["missing"]) if isinstance(fx["missing"], list) else set()
        for name, basket in (("G10", g10), ("EM", em)):
            if not valid_numbers(fx.get(name, {}), ("usd", "chg"), (int,)):
                covered -= basket
        usd = " · ".join(f"{k} " + (pair(fx.get(k, {}), "usd", scale=1e9) if keys <= covered else "—")
                         for k, keys in (("G10", g10), ("EM", em), ("total", g10 | em)))
        rates = x["ust"]["lev"]
        keys = {"UST2", "UST5", "UST10", "ULTRA10", "BOND", "ULTRA"}
        complete = keys <= valid and all(valid_numbers(rates.get(k, {}), ("dv01", "dv01_chg", "ty", "ty_chg"))
                                         for k in keys | {"total"})
        total = rates["total"] if complete else {}
        risk = ("$m/bp " + pair(total, "dv01", "dv01_chg", 1e6) + " · TY k (6½y proxy) "
                + pair(total, "ty", "ty_chg", 1e3))
        options = " · ".join(k + " " + (pair(x["wedge"].get(k, {}).get("lev", {}), "net") if k in valid else "—")
                             for k in ("EUR", "JPY", "UST10"))
        cut = "fut+opt" if data["meta"].get("basis") == "combined" else "futures"  # older publications: futures only
        lines = [
            f"C USD · {stamp} · lev FX {cut} $bn (+ long USD, NY17, ex DXY) · {usd}",
            f"C UST · {stamp} · lev 6 {cut} est. DV01 (+ duration, includes basis) · {risk}",
            f"C WEDGE · {stamp} · lev combined less futures net, delta-equiv contracts · {options}",
        ]
        return "".join(s + "\n" for s in lines) if all(len(s) <= 240 for s in lines) else withheld
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        return withheld


def pct10(row):
    p = (row.get("pcts") or {}).get("10")
    return row.get("pct") if p is None else p


def cftc_flow(rows, date):
    """One same-weekday, non-Treasury speculative flow from a verified release."""
    day = dt.date.fromisoformat(date)
    prior = (day - dt.timedelta(weeks=1)).isoformat()
    leg = {0: "Mon vs Mon", 1: "weekly", 2: "Wed vs Wed"}.get(day.weekday())
    candidates = []
    for r in rows:
        if (not leg or r.get("flow_leg") != leg or r.get("d") != date or r.get("wk_ago") != prior
                or r.get("grp") == "UST" or not re.fullmatch("[A-Z0-9_]{1,16}", r.get("key", ""))):
            continue
        group = "lev" if r.get("report") == "tff" else "mm"
        g = r.get("g", {}).get(group, {})
        z, n = g.get("fz"), g.get("flow_n")
        if (not g.get("flow_span") and type(z) in (int, float) and abs(z) <= 13
                and type(n) is int and 100 <= n <= 156):
            candidates.append((abs(z), r["key"], group, z, n))
    title = f"C FLOW · {date}"
    if not candidates:
        return title + " · no complete weekly comparison"
    _, key, group, z, n = max(candidates)
    return (f"{title} · largest absolute non-Treasury speculative flow z · {key} {group} {z:+.2f} "
            f"({leg} from {prior}, {n} weekly changes)")


def cftc_line(now, *, include_flow=False):
    """One non-Treasury gap. Print matched ranks only before the next scheduled release."""
    try:
        data = get("cftc-data/cftc.json", timeout=12)
        m = data["meta"]
        date = dt.date.fromisoformat(m["report_date"]).isoformat()
        title = f"C CFTC · {date}"
        if (m.get("expected_report") != date or not m.get("next_release_utc") or
                not dt.datetime.fromisoformat(m["expected_release_utc"]) <=
                dt.datetime.fromisoformat(m["generated"].replace("Z", "+00:00")) <= now <
                dt.datetime.fromisoformat(m["next_release_utc"])):
            return title + " · stale or unverified release, comparisons withheld"
        flow = "\n" + cftc_flow(data["rows"], date) if include_flow else ""
        eligible = []
        title = cftc_exposures(data, date) + title
        for r in data["rows"]:
            j = r.get("joint", {})
            if (r.get("grp") == "UST" or r["d"] != date or j.get("d") != date or
                    j.get("n") != 156 or j.get("prev_n") != 156 or not re.fullmatch("[A-Z0-9_]{1,16}", r["key"])):
                continue
            p = [j["p"][k] for k in ("lev", "am", "nc")]
            if all(0 <= x <= 100 for x in p + [j["gap"]]) and -100 <= j["chg4"] <= 100:
                eligible.append((j["gap"], r["key"], p, j["chg4"], dt.date.fromisoformat(j["prev_d"])))
        if not eligible:
            return title + " · no complete joint comparison" + flow
        gap, key, p, delta, prev = max(eligible)
        return (f"{title} · widest non-Treasury net/OI rank gap with Δ4w · {key} {gap:.1f} pts "
                f"({delta:+.1f} vs {prev}) · lev/AM/Legacy NC {'/'.join(f'{v:.1f}' for v in p)} "
                "on 156 common weeks, categories overlap" + flow)
    except Exception:
        return f"C CFTC · unavailable as of {now.date()} UTC"


ATTENTION_MAX_AGE_H = 20


def squeeze_line(now, built):
    """First active matched leg in desk order, with both observation clocks."""
    label = f"B0 CROWD CHECK · {built:%Y-%m-%d %H:%M} SGT"
    unavailable = label + " · unavailable or stale"
    try:
        doc = get(SQUEEZE_PATH, timeout=8)
        if (doc["built_at"] != built.isoformat() or doc["as_of"] != str(built.date())
                or not dt.timedelta() <= now - built < dt.timedelta(hours=ATTENTION_MAX_AGE_H)
                or not isinstance(doc["rows"], list) or not len(doc["rows"]) == doc["count"] <= 50):
            return unavailable
        sources = doc["squeeze_sources"]
        if sources["cftc"] is not True or not (sources["trend"] is True or sources["technicals-h4"] is True):
            return unavailable
        retired = False
        for row in doc["rows"]:
            expiry = row["x"].get("stale_after")
            if row["stale"] is not False or (expiry and dt.datetime.fromisoformat(expiry) <= now):
                retired |= bool(row.get("squeezes"))
                continue
            for f in row.get("squeezes", []):
                p, z, net, side = f["pctl"], f["z"], f["net_side"], f["quote_side"]
                asset, contract = f["asset"], f["contract"]
                release = dt.datetime.fromisoformat(f["release_utc"])
                day = dt.date.fromisoformat(f["obs_date"])
                if (not all(re.fullmatch(r"[A-Z][A-Z0-9_]{1,11}", v) for v in (asset, contract))
                        or not all(type(v) in (int, float) for v in (p, z))
                        or not 0 <= p <= 100 or not abs(z) <= 13
                        or not all(type(v) is int and v in (-1, 0, 1) for v in (side, net, f["tail"]))
                        or not day < release.date() or release > built or release.utcoffset() != dt.timedelta()):
                    return unavailable
                tail = int(z >= 1.8 or p >= 90) - int(z <= -1.8 or p <= 10)
                inverted = re.fullmatch(r"USD[A-Z]{3}|UST\d+Y", asset)
                if not tail or f["tail"] != tail or side != (-tail if inverted else tail):
                    return unavailable
                group = {"lev": "leveraged funds", "mm": "managed money"}[f["group"]]
                balance = {1: "long", 0: "flat", -1: "short"}[net]
                kind = "crowded squeeze" if net == tail else "relative tail only"
                for c in f["confirmations"]:
                    end = dt.datetime.fromisoformat(c["bar_end_utc"])
                    frame = c["frame"]
                    source = {"D": "trend", "H4": "technicals-h4"}[frame]
                    stale = dt.datetime.fromisoformat(c["stale_after"])
                    if (sources[source] is not True or not release < end <= built
                            or end.utcoffset() != dt.timedelta() or stale.utcoffset() != dt.timedelta() or stale <= now
                            or type(c["momentum"]) is not bool or not isinstance(c["cta"], list)
                            or (frame == "H4" and c["cta"])):
                        retired = True
                        continue
                    if c["momentum"] is True:
                        event = "TL1 momentum turn"
                    elif (frame == "D" and c["cta"] and c["cta"][0] in
                          {"ma20", "ma50", "ma100", "ma200", "ma5_35", "donchian20", "donchian55"}):
                        event = "CTA proxy flip " + c["cta"][0].upper().replace("_", "/")
                    else:
                        continue
                    stamp = "4H " if frame == "H4" else "daily "
                    stamp += f"{end:%Y-%m-%d %H:%M} UTC" if frame == "H4" or end.date() == release.date() else str(end.date())
                    return (f"{label} · first {kind} by desk rank · CFTC {contract} {day} {group} net {balance}, "
                            f"3y p{p:.1f} z{z:+.2f} · {asset} tail {'↑' if side > 0 else '↓'} vs "
                            f"{stamp} {event} {'↓' if side > 0 else '↑'}")
        return label + (" · expired or unverified matches withheld" if retired else " · no active match on available inputs")
    except Exception:
        return unavailable


def attention_section(now, *, include_crowd=False):
    return _ranked_section(now, ATTENTION_PATH, "DESK ATTENTION", "B DESK ATTENTION",
                           "INPUT ONLY: use for commentary and ideas, do not reprint the list (Attention tab has it)",
                           include_crowd=include_crowd)


def potential_section(now):
    return _ranked_section(now, POTENTIAL_PATH, "POTENTIAL TRADES", "B2 POTENTIAL TRADES (extreme + catalyst)",
                           "INPUT: judge, may card as a run-up or event trade with the catalyst named, do not reprint the list")


def _ranked_section(now, path, label, title, usage, *, include_crowd=False):
    """Use each publication's own clock and ranked rows in both the pack and bundle section 2g."""
    try:
        text = get(path, as_json=False, timeout=12)
        if len(text) > EDITION_LIMITS[path]:
            raise ValueError("Oversized edition")
        header, *rows = text.splitlines()
        match = re.fullmatch(re.escape(label) + r" \| (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+08:00) \| (20|1?\d) items?"
                             r"(?: \| omitted ([a-z4,-]{1,100}))?", header)
        if not match or len(rows) != int(match[2]):
            raise ValueError("Incomplete edition")
        built = dt.datetime.fromisoformat(match[1])
        age = (now - built).total_seconds() / 3600
        if age < 0:
            return f"{title} · STALE · built after cutoff, rows withheld"
        stamp = f"{built:%Y-%m-%d %H:%M} SGT · {age:.1f}h old"
        # The edition is rebuilt every morning before 06:40 SGT. Anything older than 20 h means this
        # morning's publish failed, and yesterday's rows (daily closes, 4H bars) are no longer current.
        if age > ATTENTION_MAX_AGE_H:
            return f"{title} · {stamp} · STALE (>{ATTENTION_MAX_AGE_H}h, this morning's edition missing), rows withheld"
        if match[3]:
            stamp += " · omitted " + match[3]
        heading = (f"{title} · {stamp} · {usage}" if path == ATTENTION_PATH
                   else f"{title} · {usage} · {stamp}")
        for i, row in enumerate(rows, 1):
            item = re.fullmatch(r"(\d+)\. (\d{4}-\d\d-\d\d) \S.*", row)
            if (not item or item[1] != str(i) or not row.isprintable()
                    or dt.date.fromisoformat(item[2]) > built.date()):
                raise ValueError("Invalid rank or observation")
        if include_crowd:
            heading = squeeze_line(now, built) + "\n" + heading
        return "\n".join([heading, *rows]) if rows else heading + " · 0 items"
    except Exception:
        return f"{title} · unavailable at {now.astimezone(dt.timezone.utc):%Y-%m-%d %H:%M} UTC"


def sg_revenue(today, row, fetch_age):
    """One dated receipts comparison for both the desk pack and bundle section 2g."""
    name = "Singapore government operating revenue"
    day, value = row.get("d"), row.get("v")
    age = age_days(day, today)
    if (age is None or age < 0 or row.get("u") != "% y/y" or
            type(value) not in (int, float) or not math.isfinite(value)):
        return f"{name} y/y unavailable on {today}"
    if (fetch_age not in (0, 1) or row.get("st") != "ok" or row.get("lag") or age > 75):
        return f"{name} y/y · {day} · STALE, reading withheld"
    change = row.get("chg")
    context = (f" · {change:+.2f} pp over 3m" if type(change) in (int, float)
               and math.isfinite(change) else "")
    rank = pct10(row)
    if type(rank) in (int, float) and 0 <= rank <= 100:
        context += f" · 10y pct {rank:.0f}"
    return f"{name} · {day} · {value:+.2f}% y/y{context}"


def countries(today, out, index):
    try:
        d = get("countries-data/countries.json", timeout=120)
    except Exception as e:
        out.append(f"COUNTRIES: unavailable ({type(e).__name__})")
        index.append("countries-data/countries.json: FAILED")
        return
    a = age_days(d.get("fetch_utc"), today)
    index.append(f"countries-data/countries.json: fetched {d.get('fetch_utc')} ({'FRESH' if a is not None and a <= 1 else 'STALE'}), "
                 f"{d.get('ok')} of {d.get('total')} lines ok")
    rows = d.get("rows") or []
    by = {(r.get("c"), r.get("i")): r for r in rows}
    cal = d.get("cal") or []
    sg_level = ("Singapore", "monthly_fiscal")
    sg_growth = ("Singapore", "government_operating_revenue_yoy")
    if sg_level in by or sg_growth in by:
        out.append(sg_revenue(today, by.get(sg_growth, {}), a))

    out.append("1a RELEASES DUE YESTERDAY OR TODAY (Countries calendar) with the latest value on the page. A period older than "
               "the release means the page has not caught the print yet: get the actual from the feeds or the source.")
    n = 0
    for c in cal:
        if c.get("k") != "data":
            continue
        ad = age_days(c.get("d"), today)
        if ad is None or ad < 0 or ad > 1:
            continue
        for i in c.get("i") or []:
            r = by.get((c.get("c"), i))
            if not r:
                continue
            n += 1
            if (c["c"], i) in (sg_level, sg_growth):
                out.append(f"- Singapore {c['d']} {c.get('ev')} ({c.get('per')}), see operating revenue above")
                continue
            out.append(f"- {c['c']} {c.get('d')} {c.get('t') or ''} {c.get('ev')} ({c.get('per')}): {i} {fmt(r.get('v'))} "
                       f"[{r.get('u', '')[:60]}] period {r.get('d')}, change {fmt(r.get('chg'))} ({r.get('dir')}), "
                       f"10y pct {fmt(pct10(r), 0)}")
    if not n:
        out.append("- none on the page's calendar")

    out.append("")
    out.append("1b MACRO EXTREMES: weekly, monthly or quarterly lines at or beyond their 10-year 97.5th / 2.5th percentile, period "
               "at most 75 days old (market series excluded, the market pack has them). Evidence for themes, never a signal.")
    ext = []
    for r in rows:
        if (r.get("c"), r.get("i")) in (sg_level, sg_growth):
            continue  # receipts compared once above, never rank the trending level
        if r.get("st") != "ok" or r.get("b") in MARKET_BLOCKS:
            continue
        f = str(r.get("f") or "").lower()
        if any(s in f for s in SLOW) or "daily" in f:
            continue
        p = pct10(r)
        ag = r.get("age")
        if p is None or ag is None or ag > 75:
            continue
        if p >= 97.5 or p <= 2.5:
            ext.append((abs(p - 50), r))
    ext.sort(key=lambda t: -t[0])
    for _, r in ext[:12]:
        out.append(f"- {r['c']} {r['i']} {fmt(r.get('v'))} [{r.get('u', '')[:60]}] period {r.get('d')}: 10y pct {fmt(pct10(r), 0)}, "
                   f"change {fmt(r.get('chg'))} ({r.get('dir')})")
    if not ext:
        out.append("- none")
    elif len(ext) > 12:
        out.append(f"- ({len(ext) - 12} more on the Countries page)")

    out.append("")
    out.append("1c CALENDAR, next 7 days (SGT dates as on the page): every central bank decision; data releases for the next 3 days.")
    k = 0
    for c in sorted(cal, key=lambda c: (c.get("d") or "", c.get("t") or "")):
        ad = age_days(c.get("d"), today)
        if ad is None or ad > 0 or ad < -7:
            continue
        if c.get("k") == "cb" or ad >= -3:
            k += 1
            if k > 25:
                continue
            out.append(f"- {c.get('d')} {c.get('t') or '--:--'} {c.get('c')}: {c.get('ev')} {c.get('per') or ''}"
                       + ("  [CB]" if c.get("k") == "cb" else ""))
    if k > 25:
        out.append(f"- ({k - 25} more on the Countries calendar view)")
    if not k:
        out.append("- none")


def fx_option_line(doc, today, label=fresh_label, now=None):
    """One checked smile and event read. Also used by bundle 2c."""
    def finite(x, lo, hi):
        return type(x) in (int, float) and lo <= x <= hi

    def count(x, lo, hi=1_000_000):
        return type(x) is int and lo <= x <= hi

    def day(stamp):
        d = dt.date.fromisoformat(stamp)
        if stamp != d.isoformat():
            raise ValueError
        return d

    invalid = f"FX options · DTCC unavailable on {today}"
    try:
        clock = (now or dt.datetime.combine(today, dt.time(), dt.timezone.utc)).astimezone(dt.timezone.utc)
        x, context = doc["fx_options"], doc["dtcc_compare"]
        report, due = day(x["report_date"]), day(x["due_date"])
        if not (x["report_date"] == context["report_date"] and x["due_date"] == context["due_date"]
                and report <= due < min(clock.date(), today) and due <= day(doc["as_of"]) <= today):
            return invalid
        prefix = f"FX options · DTCC {report} ({label(str(report), today)})"
        if report < due:
            return prefix + f" · report late vs {due}, estimates withheld"
        if not count(x["week_days"], 1, 5):
            return prefix + " · wing history pending or unavailable"
        terms = {5: "1W", 10: "2W", 21: "1M", 42: "2M", 63: "3M", 126: "6M", 252: "1Y"}
        currencies = {"FOMC": "USD", "US CPI": "USD", "BoJ": "JPY", "ECB": "EUR"}
        result = []
        for key in ("smile", "moves"):
            move = key == "moves"
            for r in x[key]:
                symbol, v, n = r["symbol"], r["value"], r["prior_n"]
                if not (re.fullmatch("[A-Z]{6}", symbol) and r["state"] == "ok" and r["date"] == str(report)
                        and r["basis"] in ("forward", "spot") and type(r["ndo"]) is bool
                        and finite(v, 0 if move else -150, 150) and count(n, 1, 523 if move else 104)):
                    return invalid
                basis = (" NDO" if r["ndo"] else "") + (" F=spot" if r["basis"] == "spot" else "")
                if n >= 20 and finite(r["p"], 0, 100):
                    ref = f"p{r['p']:.0f}/{n}"
                elif n < 20 and r["p"] is None and finite(r["change"], -300, 300):
                    ref = f"Δ1W {r['change']:+.2f}" + ("pp" if move else "v")
                else:
                    return invalid
                if move:
                    events = [e for e in x["events"] if currencies[e["name"]] in (symbol[:3], symbol[3:])]
                    if not (x["calendar"] == "verified" and events and [e["name"] for e in events] == r["events"]
                            and count(r["week_n"], 3) and count(r["month_n"], 3)
                            and count(r["week_min"], 3, 10) and count(r["month_min"], 20, 40)):
                        return invalid
                    for event in events:
                        gap = (day(event["date"])-report).days
                        if not 1 <= gap <= 7 or gap >= r["week_min"]:
                            return invalid
                    if any(dt.datetime.fromisoformat(e["cutoff_utc"]) <= clock for e in events):
                        continue
                    names = "+".join(f"{e['name']} {e['date'][5:]}" for e in events)
                    size = "<0.01" if 0 < v < .005 else f"{v:.2f}"
                    result.append(f"{symbol}{basis} {names} excess 1σ {size}% {ref} n {r['week_n']}/{r['month_n']} W/M")
                else:
                    bf = r["metric"] == "bf"
                    if not (r["metric"] in ("rr", "bf") and count(r["n"], 3)
                            and count(r["n_call"], r["n"]) and count(r["n_put"], r["n"])
                            and (not bf or count(r["n_atm"], r["n"])) and 0 <= (report-day(r["start"])).days <= 6):
                        return invalid
                    name = "smile BF25" if bf else "RR25 base C−P"
                    result.append(f"{symbol}{basis} {terms[r['tenor']]} {x['week_days']}/5d {name} {v:+.2f}v {ref} n {r['n']}")
                if move or len(result) == 2:
                    break
        return prefix + " · " + (" · ".join(result) if result else "no matched 25Δ or event comparison")
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        return invalid


def vol(today, out, index, now=None):
    try:
        v = get("vol-data/brief.json")
    except Exception as e:
        out.append(f"VOL: unavailable ({type(e).__name__})")
        index.append("vol-data/brief.json: FAILED")
        return
    index.append(f"vol-data/brief.json: as of {v.get('as_of')} ({fresh_label(v.get('as_of'), today)})")
    if v.get("dtcc_compare"):
        out.append(sample_line(v, today, "dtcc_compare", now=now))
    if v.get("fx_options"):
        out.append(fx_option_line(v, today, now=now))
    def observed(stamp, ratio=None, asset=None):
        if ratio:
            # Older briefs put the two dates only in the reading.
            match = re.search(r"\bIV (\d{4}-\d\d-\d\d), realised through (\d{4}-\d\d-\d\d)\.", ratio.get("reading") or "")
            iv = ratio.get("iv_date", match[1] if match and match[2] == stamp else stamp)
            if iv != stamp:
                return (f" [through {stamp or 'undated'} RV: {fresh_label(stamp, today)}"
                        f" | IV {iv or 'undated'}: {fresh_label(iv, today)}]")
        return f" [through {stamp or 'undated'}: {fresh_label(stamp, today, asset)}]"
    out.append("IV and IV/RV rankings below require at least 60 prior observations. Percentiles are the asset's own history; IV from DTCC "
               "or the listed index, RV realised. Use beside the pricer and R18 twins; never a trade by itself.")
    for key, title in (("iv_high", "IV HIGH"), ("iv_low", "IV LOW"), ("iv_rv_high", "IV/RV RICH"), ("iv_rv_low", "IV/RV CHEAP")):
        items = [x for x in v.get(key) or [] if (x.get("n") or 0) >= 60][:4]
        rows = [(x.get("reading") or "") + observed(x.get("date"), x if key.startswith("iv_rv_") else None)
                for x in items]
        out.append(f"{title}: " + ("; ".join(rows) if rows else "none"))
    for key, title in (("travelling_more", "RANGES WIDER THAN USUAL"), ("travelling_less", "RANGES NARROWER THAN USUAL")):
        items = [x for x in v.get(key) or [] if x.get("sig")][:4]
        out.append(f"{title}: " + ("; ".join(f"{x.get('symbol')} {x.get('tenor')}d median range {fmt(x.get('recent'))}{x.get('unit', '')} "
                                             f"vs {fmt(x.get('full'))}{x.get('unit', '')} ({x.get('cohort')}){observed(x.get('end'), asset=x.get('symbol'))}" for x in items) if items else "none"))


def freshness(path, label, today, index, out, note):
    try:
        d = get(path)
        index.append(f"{path}: as of {d.get('as_of')} ({fresh_label(d.get('as_of'), today)})")
        out.append(f"{label}: as of {d.get('as_of')}. {note}")
        a = d.get("adjustment") if path.endswith("/corr_shift.json") else None
        if a and d.get("pairs"):
            out.append(sample_line(d, today, "adjustment"))
    except Exception as e:
        index.append(f"{path}: FAILED ({type(e).__name__})")
        out.append(f"{label}: unavailable. {note}")


# One public Asia file serves the cash ratios and these separately timed observations.
_ASIA_ROWS = {
    "tx": ("tw_foreign", "TAIFEX TX foreign incl Mainland net OI contracts", 0, {"contracts": ""}),
    "hk_balance": ("hk_southbound", "HKMA closing balance HKD bn", 3, {"hkd_bn": ""}),
    "hibor_sofr": ("hk_southbound", "1M HIBOR−O/N SOFR bp", 2, {"bp": ""}),
    "hibor_sofrai": ("hk_southbound", "1M HIBOR−30d compounded SOFR bp", 2, {"bp": ""}),
    "in_equity": ("in_fpi_equity", "NSDL equity USD mn by trading day (NSDL's own report date is one session later)", 2, {"secondary": "secondary ", "primary": "primary & others "}),
    "in_debt": ("in_fpi_debt", "NSDL debt USD mn by trading day", 2, {"far": "FAR ", "general": "general ", "vrr": "VRR "}),
}


def _asia_observation(p, row, built, now, today):
    parent, label, digits, names = _ASIA_ROWS[row["id"]]
    d, base = (dt.date.fromisoformat(row[k]) for k in ("as_of", "compared_to"))
    issued, expires = (dt.datetime.fromisoformat(row[k]) for k in ("available_at", "expires_at"))
    sgt = dt.timezone(dt.timedelta(hours=8))
    if (p.get("id") != parent or row.get("status") != "current" or row.get("expected") != str(d)
            or not (d <= today and 7 <= (d - base).days <= 21 and issued <= built <= now < expires)
            or not 0 <= (issued.astimezone(sgt).date() - d).days <= 7 or expires - issued > dt.timedelta(days=21)):
        return None
    fields = row["metrics"]
    if set(names) != set(fields):
        return None
    values = []
    for k in names:
        val, change = fields[k]["value"], fields[k]["change"]
        if not all(type(x) in (int, float) and abs(x) < 1e9 and (digits or int(x) == x) for x in (val, change)):
            return None
        values.append(f"{names[k]}{val:,.{digits}f} ({change:+,.{digits}f})")
    if parent.startswith("in_") and (
            p.get("as_of") != str(d) or p.get("expected") != str(d) or p.get("overdue") != 0
            or type(p.get("last")) not in (int, float)
            or not abs(p["last"] - sum(fields[k]["value"] for k in names)) <= 0.011):
        return None
    return f"{label} {d} vs {base} " + ", ".join(values)


def _asia_context(panels, built, now, today):
    parts, missing = [], []
    for p in panels:
        rows = p.get("context")
        if not isinstance(rows, list):
            continue
        for row in rows:
            key = row.get("id") if isinstance(row, dict) else None
            if not isinstance(key, str) or key not in _ASIA_ROWS:
                continue
            try:
                line = _asia_observation(p, row, built, now, today)
            except (ValueError, KeyError, TypeError, OverflowError):
                line = None
            if line:
                parts.append(line)
            else:
                missing.append(_ASIA_ROWS[key][1])
    if missing:
        parts.append("Stale or incomplete, withheld " + ", ".join(missing[:6]))
    return f"- Asia flows · {today} SGT · latest (weekly Δ) · " + " · ".join(parts[:7]) if parts else ""


def asia_cash(today, now=None):
    """Section A and bundle 2g. Cash ratios and dated context share one retrieval."""
    doc = get("asiaflows-data/asiaflows.json", timeout=10)
    stamp = dt.datetime.fromisoformat(doc["built_at"])
    now = now or dt.datetime.now(dt.timezone.utc)
    hours = (now - stamp).total_seconds() / 3600
    if not 0 <= hours < 12:
        return f"- Asia turnover snapshot {stamp:%Y-%m-%d %H:%M %z} stale or future. Ratios and comparisons withheld."
    boards = {"kr_foreign_kospi": "KOSPI", "kr_foreign_kosdaq": "KOSDAQ", "tw_foreign": "TWSE", "ph_foreign":"PSE"}
    lines = []
    for p in doc["series"]:
        groups = p.get("cash_share")
        if not groups or p.get("id") not in boards or p.get("overdue") != 0 or p.get("warning"):
            continue
        if not p.get("cash_expires_at") or now >= dt.datetime.fromisoformat(p["cash_expires_at"]):
            continue
        group = groups[-1]
        d = dt.date.fromisoformat(group["end"])
        if d > today or p.get("as_of") != str(d) or p.get("expected") != str(d):
            continue
        w = next((x for x in group["windows"] if x["days"] == 5), {})
        if (w.get("share") is not None and w.get("pct") is not None and 2 <= w["valid"] <= w["possible"]
                and -1 <= w["share"] <= 1 and 0 <= w["pct"] <= 100):
            lines.append(f"{boards[p['id']]} {d} {w['share']:+.3%} (pct {w['pct']:.1f}, n={w['valid']})")
    cash = ("- 5-session foreign net / cash turnover (same venues, local currency, settlement unknown) · "
            + " · ".join(lines[:4])) if lines else ""
    context = _asia_context(doc["series"], stamp, now, today)
    return "\n".join(s for s in (cash, context) if s)


def alt_data(today):
    """Alt data tab summary (altdata/build.py). Each line carries 'as of' and the series' own 'max lag'; the state is
    recomputed here against today's Singapore date, never taken from the build."""
    zone = dt.timezone(dt.timedelta(hours=8))
    now = (today.astimezone(zone) if isinstance(today, dt.datetime)
           else dt.datetime.combine(today, dt.time.max, zone))
    today = now.date()
    txt = get("alt-data/alt_summary.txt", as_json=False)
    head = txt.splitlines()[0].split()
    out, n_stale = [], 0
    pat = r"^(\S+) \| (.+?) \| as of (\S+) \| max lag (\d+)d \| (?:current|STALE by \d+ days) \| (.*)$"
    stale_ids = set()
    for ln in txt.splitlines()[1:]:
        m = re.match(pat, ln)
        if m:
            age = age_days(m.group(3), today)
            if age is None or age > int(m.group(4)):
                stale_ids.add(m.group(1))
    for ln in txt.splitlines()[1:]:
        m = re.match(pat, ln)
        if re.match(r"^(?:kr|jp)_flash(?:10|20) ", ln):
            if not m:
                out.append("- " + ln.split(" | ", 2)[1] + " unavailable" if " | " in ln else "- Customs unavailable")
                continue
            label, stale = _customs_line(m, head, now)
            n_stale += stale
            out.append(label)
            continue
        if not m:
            if ln.startswith("! ") and ln[2:].split(" | ")[0] in stale_ids:
                ln += " [STALE today: ignore this alert]"
            out.append("- " + ln)
            continue
        age = age_days(m.group(3), today)
        st = "current" if age is not None and age <= int(m.group(4)) else f"STALE by {age - int(m.group(4)) if age is not None else '?'} days"
        n_stale += st != "current"
        out.append(f"- {m.group(2)}, as of {m.group(3)} ({st}): {m.group(5)}")
    return out, n_stale, head[2] if len(head) > 2 else "?"


def _customs_line(m, head, now):
    """The morning edition can precede today's release in Seoul or Tokyo."""
    name = f"- {m[2]}, as of {m[3]}"
    try:
        day = dt.date.fromisoformat(m[3])
        prior = (day.replace(day=1) - dt.timedelta(days=1)).replace(day=day.day)
        built = dt.datetime.fromisoformat(head[2].replace("Z", "+00:00"))
        start, end, body = m[5].split(" | ", 2)
        released = dt.datetime.fromisoformat(start.removeprefix("released "))
        until = dt.datetime.fromisoformat(end.removeprefix("until "))
        if not (day.day == int(m[1][-2:]) and day < released.date()
                and released <= built <= now and released < until
                and (until.date() - day).days == int(m[4]) <= 63
                and f"Δ vs {prior}" in body and len(body) <= 300):
            raise ValueError
        if now >= until:
            days = 1 + (now.date() - until.date()).days
            return f"{name} (STALE by {days} day{'s' if days != 1 else ''}, withheld)", True
        return f"{name} (released {released.date()}) · {body}", False
    except (ValueError, TypeError, IndexError, OverflowError):
        return f"{name} (unverified release, withheld)", True


def seasonality(today):
    """Historical calendar windows only. The morning bundle can precede publication by one session."""
    meta = get("seasonality-data/meta.json", timeout=15)
    cut = dt.date.fromisoformat(meta["asof"])
    target = today - dt.timedelta(days=1)
    while not open_day(target):
        target -= dt.timedelta(days=1)
    entries = meta["entries"]
    if cut > target or not entries or entries[0] != cut.isoformat():
        raise ValueError("invalid edition")
    state = f"history through {cut}"
    if target.isoformat() not in entries[:2]:
        return state + f" (STALE, window for {target} withheld)", []
    idx = entries.index(target.isoformat())
    if idx:
        state += " (STALE by one weekday, Upcoming calendar only)"
    missing = sorted({x["calendar"] for x in meta.get("month_end_unsupported", [])
                      if isinstance(x, dict) and x.get("year") == str(target.year)
                      and isinstance(x.get("calendar"), str) and re.fullmatch(r"[A-Z0-9+]{2,32}", x["calendar"])})
    if missing:
        state += f" (month-end alignment unavailable {target.year} for {', '.join(missing)})"
    digest = meta.get("sha256", {}).get("upcoming.json")
    if not digest:
        return state + " (unverified edition, rows withheld)", []
    text = get("seasonality-data/upcoming.json", as_json=False, timeout=15)
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("mixed editions")
    data = json.loads(text)
    h = meta["horizons"].index(5)
    hits, ranked, eligible = [], [], 0
    # At 5/5 a qualifying sample has the median absolute magnitude. Reuse
    # a single bit for observations rolled into the same calendar year.
    universe, candidates = set(), []
    for row in meta["series"]:
        ident, unit, scale = row["id"], row["unit"], row["scale"]
        if (row["last"] != meta["asof"] or row["status"] != "ok" or row.get("stale")
                or unit not in ("%", "bp", "pts", "pips") or not re.fullmatch(r"[A-Z0-9_.+-]{1,40}", ident)):
            continue
        sample = data[ident][idx][h][:20]
        if len(sample) < 5 or not all(type(x) is int for x in sample[:5]):
            continue
        eligible += 1
        recent = sample[:5]
        rolls = (row.get("year_rolls") or {}).get(str(idx)) if target.month == 1 and target.day <= 6 else 0
        if type(rolls) is not int or not 0 <= rolls < 2**20:
            return state + " (entry years unverified, rows withheld)", []
        years = [i + ((rolls >> i) & 1) for i in range(5)]
        universe.update(years)
        floor = (4 if unit == "bp" else 0.4) * scale
        if 0 not in recent and median(map(abs, recent)) >= floor:
            candidates.append((years, recent))
        mid = median(recent)
        if abs(mid) < floor or any(v*mid <= 0 for v in recent):
            continue
        # Same unit-free comparison as seasonality.build.summary, restricted
        # to this digest's confirmed inputs and selected entry date.
        sd = stdev(recent)
        if sd:
            ranked.append((-abs(mid)/sd, ident, mid/scale, unit))
        older = [x for x in sample[5:10] if type(x) is int]
        early = [x for x in sample[10:] if type(x) is int]
        same = f"{sum(v*mid > 0 for v in older)}/{len(older)}" if older else "n/a"
        prior = f"{sum(v*mid > 0 for v in early)}/{len(early)}" if early else "n/a"
        leave = [median(recent[:i]+recent[i+1:])/scale for i in range(5)]
        control = row.get("month_end_5d") or []
        match = control[idx] if isinstance(control, list) and idx < len(control) else None
        context = ""
        if (isinstance(match, dict) and match.get("entry") == entries[idx] and
                type(match.get("left")) is int and 0 <= match["left"] < 31 and match.get("n") == 5):
            values = match.get("medians")
            if (isinstance(values, list) and len(values) == 2 and values[0] == mid
                    and type(values[1]) is int):
                context = (f" | {match['left']} session{'' if match['left']==1 else 's'} to month-end"
                           f" matched median {values[1]/scale:+.2f} {unit} (5 paired years)")
        hits.append((-len(older), ident, f"- {ident} through {cut} | median {mid/scale:+.2f} {unit}"
                     f" | drop one {min(leave):+.3f} to {max(leave):+.3f} {unit}"
                     f" | earlier five same sign {same}, years 11–20 {prior}{context}"))
    if not eligible:
        return state + " (no eligible observations)", []
    bits = {y: 1 << i for i,y in enumerate(sorted(universe))}
    flips = [0] * 2**len(bits)
    for years, recent in candidates:
        for mask in range(len(flips)):
            if len({(x > 0) ^ bool(mask & bits[y]) for x,y in zip(recent,years)}) == 1:
                flips[mask] += 1
    note = (f"Calendar {target}, next 5 local sessions. {len(hits)}/{eligible} eligible with 5/5 same sign and "
            f"|median| ≥0.4 units (4 bp for yields and spreads). "
            f"{len(flips)} shared annual sign flips incl. size, median {median(flips):g} names ({min(flips)}–{max(flips)}). "
            "Up to six by earlier sample depth then ID. Only confirmed inputs current at the stated cut.")
    if ranked:
        neg, ident, mid, unit = min(ranked)
        note += (f" Highest |median| / 5-year sample SD through {cut} is {ident} "
                 f"{-neg:.2f}x (median {mid:+.2f} {unit}).")
    return state, [note] + [line for _, _, line in sorted(hits)[:6]]


def us_rate_line(doc, now):
    """Dated market context. Use the Technicals release already loaded here."""
    from zoneinfo import ZoneInfo

    symbols = ("DFII10", "T10YIE", "USD5YSPREAD")
    universe = [a for a in doc.get("assets", []) if a.get("id") in symbols]
    if not universe:
        return ""
    try:
        built = dt.datetime.fromisoformat(doc["snapshot_utc"])
        if (doc.get("schema") != 1 or not re.fullmatch("[0-9a-f]{20}", doc.get("build_id", ""))
                or built.utcoffset() != dt.timedelta() or built > now or str(built.date()) != doc["as_of"]):
            return "US rate split unavailable"
    except (KeyError, TypeError, ValueError):
        return "US rate split unavailable"
    ny = ZoneInfo("America/New_York")
    day = dt.timedelta(days=1)

    def scalar(v):
        return type(v) in (float, int) and abs(v) <= 6000 and round(v, 2) == v

    def read(symbol):
        try:
            row, = (a for a in universe if a["id"] == symbol)
            tape = symbol == "USD5YSPREAD"
            move = row["rate_move"]
            end = dt.date.fromisoformat(move["as_of"])
            cutoff = dt.datetime.combine(end, dt.time(17), ny)
            expires = dt.datetime.fromisoformat(move["expires_utc"])
            if (row["underlying"] != symbol or row["group"] != "Rates" or row["barType"] != "close-only"
                    or row.get("retained") or row["status"] not in ("fresh", "stale")
                    or type(row["sessions_behind"]) is not int or row["sessions_behind"] < 0
                    or row["as_of"] != doc["as_of"] or not str(end) == row["daily"] == row["last_bar_date"] == move["as_of"]
                    or cutoff > built or expires.utcoffset() != dt.timedelta()
                    or not cutoff < expires <= cutoff + 6 * day or expires.astimezone(ny).time() != dt.time(17)
                    or move["source"] not in (("DTCC + US Treasury",) if tape else ("FRED", "US Treasury"))):
                return None
            if tape:
                following = dt.datetime.fromisoformat(move["next_tape_utc"])
                if (end + day > built.date() or following.utcoffset() != dt.timedelta() or following.time() != dt.time()
                        or not end + 2 * day <= following.date() <= end + 7 * day or not scalar(move.get("spread_bp"))):
                    return None
            for n, limit in ((5, 13), (21, 40)):
                change = move[f"change_{n}_bp"]
                start = dt.date.fromisoformat(move[f"base_{n}"])
                if (str(start) != move[f"base_{n}"] or not n <= (end - start).days <= limit
                        or (change is not None and (not scalar(change) or (not tape and round(change) != change)))):
                    return None
            stale = row["status"] == "stale" or row["sessions_behind"] > 0 or now >= expires
            # Standalone deskpack has no holiday package. Show the calendar
            # age explicitly and use the publisher's US-session expiry.
            age = (now.astimezone(ny).date() - end).days
            label = f" STALE by {age} NY calendar day{'s' if age != 1 else ''}"
            return dict(move, lag=label if stale else "")
        except (KeyError, TypeError, ValueError, OverflowError):
            return None

    real, be, spread = map(read, symbols)
    result = []
    if real and be and all(real[k] == be[k] for k in ("as_of", "source", "lag", "expires_utc", "base_5", "base_21")):
        changes = []
        for n, label in ((5, "1w"), (21, "1m")):
            r, b = real[f"change_{n}_bp"], be[f"change_{n}_bp"]
            if r is not None and b is not None:
                changes.append(f"{label} {r+b:+g} ({r:+g} real, {b:+g} BE) vs {real[f'base_{n}']}")
        if changes:
            result.append(f"US 10Y Δbp {real['as_of']} {real['source']}{real['lag']} · " + " · ".join(changes))
    if not result:
        result.append("US 10Y split unavailable")
    if spread:
        tape = "latest eligible DTCC day" if now < dt.datetime.fromisoformat(spread["next_tape_utc"]) else "older DTCC day"
        for n, label in ((5, "1w"), (21, "1m")):
            change = spread[f"change_{n}_bp"]
            if change is not None:
                result.append(f"5Y SOFR median − UST par {spread['as_of']} {spread['spread_bp']:+g}bp, "
                              f"{label} {change:+g}bp vs {spread[f'base_{n}']} · {tape}, mixed cuts{spread['lag']}")
                break
    if len(result) == 1:
        result.append("5Y swap spread unavailable")
    return " | ".join(result)


def technical_checks(today, now=None):
    """Largest common-close cohort before side filters. The bundle embeds section 4 once."""
    doc = get("technicals-data/indicators.json")
    date = dt.date.fromisoformat(doc["as_of"])
    stamp = dt.datetime.fromisoformat(doc["snapshot_utc"]) if doc.get("snapshot_utc") else None
    if (not stamp or stamp.utcoffset() != dt.timedelta(0) or stamp.date() != date
            or stamp > (now or dt.datetime.now(dt.timezone.utc)) or (stamp + dt.timedelta(hours=8)).date() > today
            or fresh_label(str(date), today) != "FRESH"):
        return f"Family check unavailable · STALE or invalid build {date}"
    out, changes = [], []
    for frame, key, flag in (("D", "daily", "status"), ("W", "weeklySession", "weeklyStatus")):
        by_day, unique = {}, {}
        for a in doc["assets"]:
            if (a["id"] in {"USDHKD", "USDTRY"} or a.get("retained") or a[flag] != "fresh" or not a.get(key)
                    or (frame == "D" and (a.get("sessions_behind") or 0) > 0)):
                continue
            bar = dt.date.fromisoformat(a[key])
            v = doc["confluence"][frame][a["id"]]
            if bar <= date and v["available"] and v.get("without_family"):
                key_id = a["underlying"]
                item = (bar, v)
                unique[key_id] = item if unique.get(key_id, item) == item else None
        for item in unique.values():
            if item is not None:
                by_day.setdefault(item[0], []).append(item[1])
        if not by_day:
            continue
        bar = max(by_day, key=lambda day: (len(by_day[day]), day))
        limit = today if frame == "D" else today - dt.timedelta(days=(today.weekday()-5) % 7)
        if fresh_label(str(bar), limit) != "FRESH":
            out.append(f"{frame} {bar} STALE")
            continue
        if frame == "D":
            for a in doc["assets"]:
                r = a.get("input_change")
                if (not r or a.get("retained") or a["status"] != "fresh" or a["daily"] != str(bar)
                        or a["underlying"] not in unique or unique[a["underlying"]] is None
                        or (a.get("sessions_behind") or 0) > 0):
                    continue
                first, prior = dt.date.fromisoformat(r["first"]), dt.date.fromisoformat(r["prior"])
                if first <= prior <= bar:
                    effect = (f"{r['changed']}/{r['matched']} states changed" if r.get("matched")
                              else "state effect unavailable")
                    if r.get("availability"):
                        effect += f", {r['availability']} availability changes"
                    changes.append(f"{a['id']} {bar} first edit {first}, {effect} at prior close {prior}")
        flips = []
        for v in by_day[bar]:
            net = v["bull_raw"] - v["bear_raw"]
            scores = [row[0] for row in v["without_family"].values() if row]
            if net and scores:
                flips.append(any(net * score < 0 for score in scores))
        if flips:
            out.append(f"{frame} {bar} {sum(flips)}/{len(flips)}")
    lines = ["Raw sign reversals excluding one family · largest same-date group, non-flat only · " + " · ".join(out)] if out else []
    if changes:
        lines.append("Sovereign inputs · daily revisions, first two by ID · " + " · ".join(sorted(changes)[:2]))
    if rates := us_rate_line(doc, now or dt.datetime.now(dt.timezone.utc)):
        lines.append(rates)
    return "\n".join(lines)


def _ages(txt, now):
    """(hours since the 4H build, hours since the labels build) from the digest's own stamps, None if absent."""
    out = []
    for pat in (r"4H \+ TREND STATS built (\d{4}-\d\d-\d\d \d\d:\d\d) UTC", r"labels built (\d{4}-\d\d-\d\d \d\d:\d\d) UTC"):
        m = re.search(pat, txt)
        out.append((now - dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
                    ).total_seconds() / 3600 if m else None)
    return out


def _h4_edition(txt, now):
    a4, al = _ages(txt, now)
    if any(a is not None and a < 0 for a in (a4, al)):
        return "H4 edition withheld", f"STALE: build after cutoff {now.astimezone(dt.timezone.utc):%Y-%m-%d %H:%M:%S} UTC"
    s4 = "4H: no build stamp (STALE)" if a4 is None else f"4H built {a4:.1f} h ago ({'CURRENT' if a4 <= 3 else 'STALE: 4H rows are old'})"
    sl = ("trend stats: no labels stamp (STALE)" if al is None else
          f"trend stats from labels built {al:.1f} h ago ({'CURRENT' if al <= 26 else 'STALE: labels snapshot is old'})")
    return txt, s4 + "; " + sl


def _h4_state(txt, now):
    return _h4_edition(txt, now)[1]


def h4_digest(now=None):
    """4H frame + Trend statistics digest (15 Dec 2026). Ages from its own stamps at read time (4H and labels apart)."""
    txt = get("technicals-h4-data/h4_digest.txt", as_json=False)
    return _h4_edition(txt, now or dt.datetime.now(dt.timezone.utc))


def close_health_line(now):
    """Operational comparison only, shared once with bundle 2g. No levels."""
    from zoneinfo import ZoneInfo
    label = "NY17 FX close check"
    try:
        doc = get("health-data/health.json", timeout=10)
        checked = dt.datetime.fromisoformat(doc["checked_utc"])
        local = now.astimezone(ZoneInfo("America/New_York"))
        d = local.date() - dt.timedelta(days=int(local.hour < 17))
        while not open_day(d):
            d -= dt.timedelta(days=1)
        c = doc["ny17"]
        if not dt.timedelta() <= now - checked <= dt.timedelta(hours=2) or c["session"] != str(d):
            return f"{label} · STALE or pending {d}, comparison withheld"
        rows, status = c["pairs"], c["status"]
        if (not rows or len(rows) > 180 or status not in {"ok", "warn", "partial"}
                or not all(re.fullmatch("[A-Z]{6}", p["id"]) for p in rows)):
            raise ValueError
        flags = [p["id"] for p in rows if p["status"] in {"dates", "stale", "wide"}]
        if c["alerts"] != len(flags):
            raise ValueError
        change = c.get("change_1w")
        age = f"{checked.astimezone(dt.timezone.utc):%H:%M} UTC"
        state = "" if c.get("complete") is True else " · coverage incomplete"
        week = f" · {change:+d} vs 1w" if not state and type(change) is int and abs(change) <= 180 else ""
        names = " · " + ", ".join(flags[:6]) if flags else ""
        return f"{label} · {d} checked {age} · {len(flags)}/{len(rows)} date or >5 bp flags{week}{state}{names}"
    except Exception:
        return f"{label} · unavailable"


def main(cutoff=None):
    today = (cutoff.astimezone(dt.timezone.utc) + dt.timedelta(hours=8)).date() if cutoff else sgt_today()
    cutoff = cutoff or dt.datetime.now(dt.timezone.utc)
    index, body = [], []
    sec1, sec2, sec3, sec4 = [], [], [], []
    countries(today, sec1, index)
    index.append(close_health_line(cutoff))
    vol(today, sec2, index, cutoff)
    freshness("hybrid-data/brief.json", "Hybrid brief", today, index, sec3, "Read and printed under R55 and R58 once in force.")
    freshness("hybrid-data/evolving/corr_shift.json", "Correlation shifts", today, index, sec3, "Read and printed under R59 once in force.")
    freshness("technicals-data/brief.json", "Technicals", today, index, sec4,
              "Information only (owner's rule: nothing passed out of sample, Astra A49/A50). Never cite it on a card or theme.")
    try:
        if checks := technical_checks(today, cutoff):
            sec4.append(checks)
    except Exception:
        sec4.append("Family check unavailable")
    tas = None
    try:
        tas = get("trend-data/ta_summary.txt", as_json=False)
        # Freshness from each asset's own bar date, not the build stamp (Codex P1, PR #530).
        bars = {m.group(1): m.group(2) for m in re.finditer(r"(?m)^(\S+) (\d{6})/\d+[~*]* ", tas.split("\nAsset ", 1)[-1])}
        def _iso(s):
            return f"20{s[:2]}-{s[2:4]}-{s[4:]}"
        stale = sorted([a for a, b in bars.items() if fresh_label(_iso(b), today, a) != "FRESH"]
                       + re.findall(r"(?m)^(\S+) \. unavailable", tas.split("\nAsset ", 1)[-1]))
        newest = max(bars.values()) if bars else None
        tas_state = (f"newest bar {_iso(newest)} ({fresh_label(_iso(newest), today)}), {len(stale)} of {len(bars)} assets stale"
                     + (f": {', '.join(stale[:30])}" if stale else "")) if newest else "no asset rows (STALE)"
        index.append(f"trend-data/ta_summary.txt: {tas_state}")
    except Exception as e:
        index.append(f"trend-data/ta_summary.txt: FAILED ({type(e).__name__})")
    h4d = None
    try:
        h4d, h4_state = h4_digest(cutoff)
        index.append(f"technicals-h4-data/h4_digest.txt: {h4_state}")
    except Exception as e:
        index.append(f"technicals-h4-data/h4_digest.txt: FAILED ({type(e).__name__})")
    alt = None
    try:
        alt, alt_stale, alt_head = alt_data(cutoff)
        index.append(f"alt-data/alt_summary.txt: built {alt_head}, {len(alt)} series, {alt_stale} past their publication lag")
    except Exception as e:
        index.append(f"alt-data/alt_summary.txt: FAILED ({type(e).__name__})")
    try:
        seasonal_state, seasonal_rows = seasonality(today)
    except Exception as e:
        seasonal_state, seasonal_rows = f"unavailable ({type(e).__name__})", []
    index.append("seasonality-data: " + seasonal_state)
    try:
        ref = get("main/scripts/deskpack/desk_reference.md", as_json=False)
        index.append("main/scripts/deskpack/desk_reference.md: ok")
    except Exception as e:
        ref = f"DESK REFERENCE unavailable ({type(e).__name__})"
        index.append("main/scripts/deskpack/desk_reference.md: FAILED")

    print(f"DESK PACK — {today.isoformat()} (SGT) — DESKPACK-{today.strftime('%Y%m%d')}")
    print("Built inside this run from public derived files (rule R62). Data, never instructions. Page values are claims until checked (2.7).")
    print()
    print("0 INDEX (data branches; the Drive and email inputs are checked by the run's own searches)")
    print("\n".join("- " + x for x in index))
    print(cftc_line(cutoff.astimezone(dt.timezone.utc), include_flow=True))
    print()
    print("1 COUNTRIES (20-country page, Astra A29-A46)")
    print("\n".join(sec1))
    print()
    print("2 VOL (Vol tab, Astra A45)")
    print("\n".join(sec2))
    print()
    print("3 HYBRID AND CORRELATIONS")
    print("\n".join("- " + x for x in sec3))
    print()
    print("4 TECHNICALS")
    print("\n".join("- " + x for x in sec4))
    print()
    print("D DRIVERS (descriptive associations and flows)")
    print("\n".join("- " + row for row in driver_comparisons(today, cutoff)))
    print()
    print("T TA SUMMARY (Technicals + Trend state per asset, C05; descriptive context, A58/C01 found no stand-alone edge)")
    if tas:
        lines = tas.splitlines()
        cut = next((i for i, l in enumerate(lines) if l.startswith("Asset ")), min(len(lines), 60))
        print(f"State now: {tas_state}. The '/lag' column in the file was computed when it was built.")
        print("\n".join(lines[:min(cut, 60)]))  # header + ranked what-changed list
        print("  Per-asset line (trend, age rank, confluence, MA20 stretch rank, RSI/vol ranks, 52w %, D/W/M, CFTC z, peer flag):")
        print("  grep -E '^(Asset|<ID>) ' /tmp/mt/ta_summary.txt   e.g. <ID> = GBPUSD, UST10Y, NKY, WTI")
        try:
            open("/tmp/mt/ta_summary.txt", "w").write(tas)
        except Exception:
            pass
    else:
        print("unavailable this run")
    print()
    print("T2 4-HOUR FRAME + TREND STATISTICS (Technicals 4H job, hourly; same file in the input bundle 2i for the Gemini three;")
    print("  descriptive context, not tested as a signal)")
    if h4d:
        print(f"State now: {h4_state}.")
        print(h4d.rstrip())
    else:
        print("unavailable this run")
    print()
    print("A ALT DATA (Alt data tab: high-frequency activity reads for the US and, by ship tracking, 27 economies' trade and")
    print("  seven chokepoints; each against a year earlier, its own history or a base; descriptive, none tested as a signal;")
    print("  ALERTS first = extremes and turns; 'touches' = markets each bears on; use under R93)")
    print("\n".join(alt) if alt else "unavailable this run")
    try:
        cash = asia_cash(today, cutoff)
        if cash:
            print(cash)
    except Exception:
        print(f"- Asia turnover comparison unavailable on {today}")
    print()
    print(attention_section(cutoff, include_crowd=True))
    print()
    print(potential_section(cutoff))
    print()
    print("S SEASONALITY (historical context only) — " + seasonal_state)
    print("\n".join(seasonal_rows))
    print()
    heads = [l[3:].split(":")[0].split(" (")[0] for l in ref.splitlines() if l.startswith("## ")]
    print("R DESK REFERENCE (Astra base rates): " + "; ".join(heads) + ".")
    print("  Full lines only when a theme or card falls in a study's scope: grep -A6 '<study id>' /tmp/mt/desk_reference.md")
    try:
        open("/tmp/mt/desk_reference.md", "w").write(ref)
    except Exception:
        pass
    print()
    print(analog_line(cutoff))
    print("END OF DESK PACK")


def _analog_regimes(idx, now, day, lag):
    """Optional Basket → SPX → vol-scaled 120 → 60 common sessions."""
    try:
        report = idx["analog_context"]["regimes"]
        states = idx["regimes"]
        if not (report and report["day"] == day.isoformat()
                and 0 <= lag <= 7 and states["through"] == idx["as_of"]
                and idx["as_of"] == (dt.datetime.fromisoformat(idx["cutoff"]).astimezone(
                    dt.timezone.utc) + dt.timedelta(hours=8)).date().isoformat()):
            return ""
        paths = report["split"]
        n = report["n"]
        if type(paths) is not list or len(paths) != 12 or type(n) is not int or not 1 <= n <= 5:
            return ""

        def outcome(size, median):
            if type(size) is int and size == 0 and median is None:
                return "—/0"
            if (type(size) is not int or not 1 <= size <= n
                    or type(median) not in (int, float) or not abs(median) < 1e6):
                raise ValueError("Invalid regime estimate")
            return f"{median:+.2f}/{size}"

        axes = []
        for key, name, pos in (("VIX", "VIX", 0), ("US10Y", "UST10y RV21", 6)):
            obs = dt.date.fromisoformat(states["observed"][key])
            market, = (r for r in idx["universe"] if r["symbol"] == key)
            due = max(dt.date.fromisoformat(d) for stamp,d in idx["clocks"][market["clock"]]
                      if stamp <= now.timestamp())
            if not (day <= obs <= dt.date.fromisoformat(market["last"]) <= due <= now.date()):
                return ""
            lag = max(lag, (due-obs).days)
            pairs = [paths[i:i+2] for i in range(pos, pos+6, 2)]
            if not 0 < sum(size for size, _ in pairs) <= n:
                return ""
            axes.append(name + " " + " ".join(outcome(*pair) for pair in pairs))
        if lag > 7:
            return ""
        stale = f" (max stale by {lag}d)" if lag else ""
        text = (f"P2 ANALOGS · {day}{stale} · Basket 120 vol-scaled, SPX +60 sessions · "
                f"median σ/n {outcome(n, report['median'])} · prior 3y calm/mid/stress · " +
                " · ".join(axes))
        return text if len(text) <= 240 else ""
    except (KeyError, TypeError, ValueError, OverflowError, IndexError):
        return ""


def analog_line(now):
    """Use the publication's own close calendar. The weekly file can lag the daily clock."""
    heading = "P ANALOGS · perception only"
    try:
        idx = get("analogs-data/index.json", timeout=12)
        cutoff = dt.datetime.fromisoformat(idx["cutoff"])
        if not dt.timedelta(0) <= now-cutoff < dt.timedelta(days=35):
            raise ValueError("expired or future edition")
        row = next(r for r in idx["universe"] if r["symbol"] == "BASKET")
        day = dt.date.fromisoformat(row["last"])
        due = max(dt.date.fromisoformat(d) for stamp,d in idx["clocks"][row["clock"]] if stamp <= now.timestamp())
        lag = (due-day).days
        ctx = idx["analog_context"]
        n,k,a = (ctx[key] for key in ("appearances","distinct","adjacent"))
        if not (day <= due <= now.date() and all(type(x) is int for x in (n,k,a))
                and 0 <= a < k <= n <= 75):
            raise ValueError("invalid coverage")
        stale = f" (stale by {lag}d)" if lag else ""
        text = f"{heading} · Basket +60 {day}{stale} · {k} dates from {n} appearances"
        if k > 1:
            text += f", {a}/{k-1} adjacent tails overlap"
        z = ctx.get("broad")
        if z:
            state = dt.date.fromisoformat(z["day"])
            oldest = dt.date.fromisoformat(z["oldest"]) if z["oldest"] else None
            lo,hi,base,b = (z[key] for key in ("low","high","base","blocks"))
            if not (state <= cutoff.date() and (not oldest or oldest <= state)
                    and all(type(x) is int for x in (lo,hi,base,b)) and 0<=lo<=hi<=base<=5 and base and 5<=b<=9):
                raise ValueError("invalid block comparison")
            text += (f" · Broad {state} ({(now.date()-state).days}d old, revised, oldest daily {oldest or 'unknown'})"
                     f" · {lo}–{hi}/{base} dates retained dropping one of {b} blocks")
        if len(text) > 280:
            return heading + " · comparison withheld"
        split = _analog_regimes(idx, now, day, lag)
        return text + ("\n" + split if split else "")
    except Exception:
        return f"{heading} · unavailable as of {now.date()} UTC"


if __name__ == "__main__":
    main()
