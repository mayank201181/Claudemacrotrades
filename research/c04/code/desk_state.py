"""Dated public desk evidence for C04. Capture once with --fetch, replay offline.

Read only the market feeds in Part 1 of docs/astra/README.md. Each archive
directory records one UTC cutoff. Keep it outside the repository because a
moving branch can lose older commits. The CSV contains derived metrics,
source field names and response receipts, with no market price histories.
"""
from __future__ import annotations

import argparse
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha1, sha256
import json
from math import isclose
from pathlib import Path
import re
from urllib.parse import urlencode

import pandas as pd
import requests


REPO = "mayank201181/Claudemacrotrades"
RAW = f"https://raw.githubusercontent.com/{REPO}/"
API = f"https://api.github.com/repos/{REPO}/"
INDEX = {
    "countries-data": ["countries.json", "snapshot.json", "freshness.json"],
    "cftc-data": ["cftc.json"],
    "drivers-data": ["drivers.json", "freshness.json"],
    "trend-data": ["labels.json"],
    "hybrid-data": ["brief.json"],
    "vol-data": ["brief.json"],
    "technicals-data": ["index.json", "indicators.json", "brief.json"],
}
PEERS = "NDX DXY VIX US10Y BRENT_FUT COPPER EURUSD GBPUSD AUDUSD USDKRW HSI KOSPI N225 TAIEX SX5E".split()
HISTORY = ["india", "taiwan", "south_korea", "japan", "united_states", "china"]
EXTRA = {
    "countries-data": [f"hist/{c}.json" for c in HISTORY],
    "cftc-data": ["hist.json"],
    "vol-data": ["vol.json", "term/gamma.json", "term/vega.json", "term/short.json",
                 "freshness.json", "assets/SPX.json", "assets/NDX.json", "assets/KOSPI.json"],
    "hybrid-data": ["hybrid.json", "freshness.json", "evolving.json", "implied.json",
                    "anchors/SPX_down.json", "pairs/DXY__SPX.json", "implied/EURUSD_down.json"]
                   + ["evolving/charts/" + "__".join(sorted(("SPX", peer))) + ".json" for peer in PEERS],
    "technicals-data": ["indicator-assets/SPX.json", "indicator-assets/NDX.json", "assets/SPX.json"],
}


class Snapshot:
    def __init__(self, raw, cutoff, fetch):
        self.cut = pd.Timestamp(cutoff).tz_convert("UTC")
        if self.cut != self.cut.floor("s"):
            raise ValueError("Use a whole-second UTC cutoff for the archive key")
        self.root = Path(raw) / self.cut.strftime("%Y%m%dT%H%M%SZ")
        self.root.mkdir(parents=True, exist_ok=True)
        self.fetch = fetch
        self.revs = {}
        self.revision_info = {}
        self.blobs = {}

    def request(self, url):
        """Append once per URL. Do not redirect, modify previous receipts or retry blocked services."""
        if not url.startswith((RAW, API)):
            raise ValueError("Unexpected public source")
        key = sha256(url.encode()).hexdigest()
        meta, file = self.root/(key + ".meta"), self.root/(key + ".gz")
        if not meta.exists():
            if not self.fetch:
                raise FileNotFoundError(url)
            r = requests.get(url, timeout=45, allow_redirects=False)
            body = r.content
            info = dict(url=url, status=r.status_code, retrieved_utc=datetime.now(timezone.utc).isoformat(),
                        response_date=r.headers.get("Date"), sha256=sha256(body).hexdigest(), size=len(body))
            with file.open("xb") as fp:
                fp.write(gzip.compress(body, mtime=0, compresslevel=2))
            with meta.open("x") as fp:
                fp.write(json.dumps(info, sort_keys=True) + "\n")
        info = json.loads(meta.read_text())
        body = gzip.decompress(file.read_bytes())
        if info["url"] != url or info["sha256"] != sha256(body).hexdigest():
            raise ValueError(f"Receipt mismatch for {url}")
        if info["status"] != 200:
            raise RuntimeError(f"Unavailable public source {url} ({info['status']})")
        return info, json.loads(body)

    def commit(self, branch):
        if branch not in INDEX:
            raise ValueError(branch)
        if branch not in self.revs:
            params = dict(sha=branch, until=self.cut.strftime("%Y-%m-%dT%H:%M:%SZ"), per_page=3)
            receipt, rows = self.request(API + "commits?" + urlencode(params))
            if not rows:
                # A rewritten branch can expose only a later commit. Retain its metadata separately.
                receipt, rows = self.request(API + "commits?" + urlencode(dict(sha=branch, per_page=1)))
            if not rows:
                raise ValueError(f"No reachable publication for {branch}")
            self.revision_info[branch] = receipt
            self.revs[branch] = rows[0]["sha"], rows[0]["commit"]["committer"]["date"]
        return self.revs[branch]

    def restriction(self, branch):
        """A refreshed branch cannot confer freshness on a superseded weekly snapshot."""
        if branch == "technicals-data":
            return None  # Only its clock is read, even when it is late.
        when = pd.Timestamp(self.commit(branch)[1])
        if when > self.cut:
            return "quarantined"
        if self.cut - when > pd.Timedelta(days=7):
            return "stale branch"
        return None

    def document(self, branch, path, sha=None):
        if path not in INDEX[branch] + EXTRA.get(branch, []):
            raise ValueError(path)
        if sha is not None and not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Malformed source revision")
        info, doc = self.request(RAW + (sha or branch) + "/" + path)
        if sha:
            # Bind the SHA-256 receipt to the file in the pinned Git tree.
            if branch not in self.blobs:
                self.blobs[branch] = {f["path"]: f["sha"] for f in self.tree(branch)}
            key = sha256(info["url"].encode()).hexdigest()
            data = gzip.decompress((self.root / (key + ".gz")).read_bytes())
            oid = sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            if oid != self.blobs[branch][path]:
                raise ValueError(f"{branch}/{path} does not match its public Git blob")
        return info, doc

    def tree(self, branch):
        sha, _ = self.commit(branch)
        tree = self.request(API + "git/trees/" + sha + "?recursive=1")[1]
        if tree.get("truncated"):
            raise RuntimeError(f"Cannot certify file inventory for {branch}")
        return [f for f in tree["tree"] if f["type"] == "blob" and f["path"].endswith(".json")
                and not f["path"].startswith("site/")]

    def capture(self):
        """Save mutable summaries for comparison. Measure all states from commit pins."""
        def capture_branch(b):
            sha, _ = self.commit(b)
            if self.restriction(b):
                return
            self.tree(b)
            for path in INDEX[b]:
                self.document(b, path)
            for path in INDEX[b] + EXTRA.get(b, []):
                self.document(b, path, sha)
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(capture_branch, INDEX))


def decode_chart(data):
    assert data["codec"] == "gzip+base64+json"
    return pd.DataFrame(json.loads(gzip.decompress(b64decode(data["data"]))),
                        columns=data["columns"])


def signword(x):
    return "up" if x > 0 else "down" if x < 0 else "flat"


def field_names(obj):
    """Inspect public field names only. Encoded tables expose separate column names."""
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key == "data" or key.lower().startswith("private"):
                continue
            yield key
            if key == "columns" and isinstance(val, list):
                yield from [c for c in val if isinstance(c, str)]
            yield from field_names(val)
    elif isinstance(obj, list):
        for item in obj:
            yield from field_names(item)


class Desk:
    """Admit files by commit timestamp. Preserve source observation and retrieval clocks."""
    def __init__(self, snapshot):
        self.s = snapshot
        self.revs = {b: snapshot.commit(b) for b in INDEX}
        self.sources = {}
        self.rows = []
        self.lines = []
        self.title = "No fresh equity trends were available at the cutoff."
        self.restricted = {}
        self.clock = snapshot.cut.isoformat().replace("+00:00", "Z")
        for b, paths in INDEX.items():
            restriction = snapshot.restriction(b)
            if restriction:
                self.restricted[b] = restriction
                self.sources[b, "commit record"] = snapshot.revision_info[b], None
                detail = ("The reachable commit is after the cutoff." if restriction == "quarantined"
                          else "The last commit is over seven days old.")
                self.point(b + " withheld.", detail + " Only the public commit record is retained.")
                self.record("Receipt", b, "", restriction, detail, "commit.committer.date", b, "commit record")
                continue
            sha, when = self.revs[b]
            for p in paths + EXTRA.get(b, []):
                self.sources[b,p] = snapshot.document(b, p, sha)

    def get(self, branch, path, metadata_only=False):
        if not metadata_only and pd.Timestamp(self.revs[branch][1]) > self.s.cut:
            raise ValueError(f"No eligible version of {branch}. Use the original archive to replay.")
        return self.sources[branch, path][1]

    def record(self, category, series, date, status, reading, fields, branch, path):
        _, when = self.revs[branch]
        m = self.sources[branch, path][0]
        admitted = pd.Timestamp(when) <= self.s.cut
        if date and admitted and status != "quarantined" and pd.Timestamp(date).date() > self.s.cut.date():
            raise ValueError(f"Future observation in {series}")
        if not admitted and status != "quarantined":
            raise ValueError(f"Late file in {series}")
        stale = "" if status in {"unavailable", "quarantined", "metadata only"} else status.startswith("stale")
        self.rows.append(dict(category=category, series=series, observation_date=date,
                              freshness=status, stale=stale, available_by_cutoff=admitted,
                              derived_reading=reading, branch=branch, file=path, fields=fields, url=m["url"],
                              commit_utc=when, retrieved_utc=m["retrieved_utc"],
                              sha256=m["sha256"], cutoff_utc=self.clock))

    def point(self, heading, message):
        self.lines.append(f"- **{heading}** {message}")

    def trends(self):
        b, p = "trend-data", "labels.json"
        t = self.get(b, p)
        assert t["public"] and t["version"] == "TL1"
        assert pd.Timestamp(t["generated_utc"]) <= self.s.cut
        eq, all_now = {}, {}
        turns, flips = [], []
        for r in t["rows"]:
            k = r["asset"]
            prev, now = r["history"][-2:]
            assert prev["d"] < now["d"] == r["last_date"] and now["m"] == r["mom_state"]
            turn = prev["m"] * now["m"] < 0
            flip = prev["s"] * now["s"] < 0
            if not r["stale"]:
                all_now[k] = now
                if r["cls"] == "equities":
                    eq[k] = now
                    if turn:
                        turns.append(f"{k} turned {signword(now['m'])}")
                    if flip:
                        flips.append(f"{k} turned {signword(now['s'])}")
            reading = (f"{r['primary']} primary, {r['short']} for {r['short_days']} sessions, "
                       f"{r['momentum']} ({prev['m']:+d} to {now['m']:+d})")
            if turn:
                reading += ", new momentum sign"
            if flip:
                reading += ", short trend flipped"
            if r["stale"]:
                reading += f", {r['sessions_behind']} sessions behind"
            self.record("TL1 trend and momentum", k, now["d"], "stale" if r["stale"] else "fresh",
                        reading, "rows[asset].last_date/stale/primary/short/short_days/momentum/history[-2:].d,p,s,m", b, p)
        n = len(eq)
        if not n:
            self.point("TL1 unavailable.", "No fresh equity observations enter the counts.")
            return
        down = [k for k, v in eq.items() if max(v["p"], v["s"]) < 0]
        triple = [k for k in down if eq[k]["m"] < 0]
        day = max(x["d"] for x in eq.values())
        pressure = {"SPX", "NDX"} <= set(triple) and 2*len(triple) > n
        self.title = ("Weakness was broad. SPX and NDX still showed negative momentum "
                      "and falling primary and short trends." if pressure else
                      "The fresh equity trends show a different mix across indexes.")
        self.point(f"TL1 through {day}.", f"Both trends were down in {len(down)} of {n} fresh equity indexes. "
                   f"{len(triple)} also had negative momentum. "
                   f"{', '.join(turns) or 'No index turned'} on momentum. "
                   f"{', '.join(flips) or 'No index turned'} on the short trend. "
                   "A fresh turn requires a sign change since the previous observation.")
        context = ", ".join(f"{k} {signword(all_now[k]['s'])}" for k in
                            ["DXY", "AUDJPY", "COPPER", "UST5Y", "UST10Y"] if k in all_now)
        self.point("Short trends.", context + ". Rates refer to yields. Lower yields can reflect either "
                   "less discount pressure or weaker growth expectations.")

    def positioning(self):
        b, p = "cftc-data", "cftc.json"
        c = self.get(b, p)
        meta = c["meta"]
        clocks = [pd.Timestamp(meta[name]) for name in ("generated", "expected_release_utc")]
        if max(clocks) > self.s.cut:
            self.record("CFTC futures only", "Current table", "", "quarantined",
                        "Publication clock after cutoff", "meta.generated/expected_release_utc", b, p)
            self.point("CFTC withheld.", "The publication clock is after the cutoff.")
            return
        stale = self.s.cut - min(clocks) > pd.Timedelta(days=7)
        history = self.get(b, "hist.json")
        data = {r["key"]: r for r in c["rows"]}
        dates = pd.DatetimeIndex(history["SPX"]["d"][-5:])
        short_interval = len(dates) > 1 and dates.to_series().diff().min() < pd.Timedelta(days=6)
        cadence = "source cadence" if short_interval else "weekly"
        rank_label = "source p3y field " if short_interval else "3y p"
        for k in "SPX NDX RTY MSEM VIX EUR GBP AUD JPY DXY UST2 UST10 WTI BRENT GOLD COPPER".split():
            r = data[k]
            groups = ["mm"] if r["report"] == "disagg" else ["lev", "am"]
            h = history[k]
            latest = not stale and r["d"] == meta["expected_report"]
            assert h["d"][-2:] == [r["prev"], r["d"]]
            for g in groups:
                z = r["g"][g]
                assert h[g][-1] == z["net"] and h[g][-1] - h[g][-2] == z["chg"]
                line = (f"Net {z['net']:+,} contracts, {z['chg']:+,} from {r['prev']}, "
                        f"{rank_label}{z['p3y']:.1f} and z {z['z3y']:+.2f}")
                self.record("CFTC futures only", f"{k} {meta['groups'][g]}", r["d"],
                            cadence if latest else "stale " + cadence, line,
                            f"rows[key].d/prev/g.{g}.net,chg,p3y,z3y and meta.expected_report", b, p)
        if stale or any(data[k]["d"] != meta["expected_report"] for k in ("SPX", "NDX")):
            self.point("CFTC delayed.", "Both index releases must be current for the positioning comparison.")
            return
        if short_interval:
            self.point("CFTC cadence changed.", "The latest source ranks may cover a different number of "
                       "calendar weeks. They remain separate from the historical weekly reconstruction.")
            return
        x, y = [data[k]["g"]["lev"] for k in ("SPX", "NDX")]
        both = all(z["net"] < 0 and z["chg"] > 0 and z["p3y"] > 50 for z in (x,y))
        text = ("Net shorts narrowed in both. Those ranks weaken the "
                "crowded-short rebound argument." if both else "Net positions alone cannot identify capitulation.")
        self.point(f"CFTC futures, {meta['report_date']}.",
                   f"Leveraged funds ranked at p{x['p3y']:.1f} in SPX and p{y['p3y']:.1f} in NDX "
                   f"against each contract’s three-year history of net positions. {text} "
                   "Basis trades and hedges complicate interpretation.")

    def drivers(self):
        b, p = "drivers-data", "drivers.json"
        d = self.get(b, p)
        assert pd.Timestamp(d["built_at"]) <= self.s.cut
        f = {r["id"]: r for r in self.get(b, "freshness.json")["series"]}
        block = d["dollar"]
        captions = []
        for r in block["rates"]:
            k = r["ccy"]
            flag = f[f"dollar/{k}/differential"]
            assert r["fit_to"] <= r["as_of"] == flag["last"]
            pair = f"{k} {r['usd_1m']:+.2f}% vs {r['rate_model_1m']:+.2f}%"
            captions.append(pair)
            self.record("Dollar drivers", "USD versus " + k, r["fit_to"], flag["status"],
                        f"21-session USD change vs fitted {pair}, 2y spread change {r['chg_1m']:+.2f} bp",
                        "dollar.rates[ccy].fit_to/usd_1m/rate_model_1m/chg_1m", b, p)
        h = block["risk"]
        self.record("Dollar drivers", "DXY versus SPX", h["to"], f["dollar/risk"]["status"],
                    f"Minus DXY slope on SPX down days, 20d {h['hedge20']:+.3f}, "
                    f"60d {h['hedge60']:+.3f} (5y p{h['hedge60_pct5y']})",
                    "dollar.risk.to/hedge20/hedge60/hedge60_pct5y", b, p)
        sa = block["sell_america"]
        self.record("Dollar drivers", "Simultaneous USD, equity and Treasury decline", sa["to"],
                    f["dollar/sell_america"]["status"],
                    f"{sa['count20']} of 20 matched days with SPX below -0.5%, US 10y yield up and DXY down",
                    "dollar.sell_america.to/count20", b, p)
        lev = block["cftc"]["lev"]
        for k, name in [("lev", "leveraged funds"), ("am", "asset managers")]:
            row = block["cftc"][k]
            self.record("Dollar positioning", "USD versus seven currencies, " + name, row["as_of"],
                        "weekly", f"USD {row['usd_bn']:+.1f}bn net, {row['chg_1w']:+.1f}bn weekly, 3y p{row['pct_3y']}",
                        f"dollar.cftc.{k}.as_of/usd_bn/chg_1w/pct_3y", b, p)
        if all(r["fit_to"] == h["to"] for r in block["rates"]):
            self.point(f"Dollar drivers, {h['to']} ({f['dollar/risk']['status']}).",
                       f"Actual and fitted USD moves over 21 sessions against each currency were {', '.join(captions)}. "
                       "The fit uses 120-day sensitivity to two-year rate differentials. "
                       f"On SPX down days, the 60-day DXY hedge coefficient was {h['hedge60']:+.3f} "
                       "(negative of the return slope). Neither statistic identifies the cause of the selloff.")
        self.point(f"Dollar positioning, {lev['as_of']}.",
                   f"Leveraged USD exposure against seven G10 futures was {lev['usd_bn']:+.1f}bn USD "
                   f"(3y p{lev['pct_3y']}). A dollar unwind could support risk FX. "
                   "This basket differs from the DXY futures contract.")

    def countries(self):
        b, p = "countries-data", "countries.json"
        country = self.get(b, p)
        snap = self.get(b, "snapshot.json")["series"]
        fresh = {r["id"]: r for r in self.get(b, "freshness.json")["series"]}
        series = {(r["c"], r["i"]): r for r in country["rows"]}
        assert pd.Timestamp(country["fetch_utc"]) <= self.s.cut

        def observation(c, i):
            r = series[c,i]
            x = snap[c + "/" + i]
            f = fresh.get("/".join([c, r["b"], i]), {})
            assert x["observation_date"] == r["d"] and x["state"] == r["st"]
            assert pd.Timestamp(x["last_success_utc"]) <= self.s.cut
            assert isclose(x["value"], r["v"], abs_tol=0.00006)
            if f:
                assert f["last"] == r["d"]
            status = f.get("status", "source_schedule")
            if x["state"] != "ok":
                status = "stale " + x["state"]
            return x, status, f.get("lag_sessions")

        flow = {}
        for c, indicator, scale, units, scope in [
            ("Taiwan", "foreign_equity_flow", 1e-9, "TWD bn", "TWSE foreign and mainland ex foreign dealers"),
            ("India", "foreign_equity_flow", 1, "INR crore", "provisional FII/FPI combined cash exchanges"),
            ("South Korea", "foreign_equity_flow", 1, "KRW bn", "KOSPI foreign purchases less sales"),
            ("Japan", "foreign_equity_flow", .1, "JPY bn", "weekly inward equities and fund shares"),
            ("Japan", "foreign_bond_flow", .1, "JPY bn", "weekly inward long debt incl non-sovereigns"),
            ("United States", "tic_net_us_equities", .001, "USD bn", "monthly TIC, too old for a current flow")]:
            x, status, lag = observation(c, indicator)
            path = "hist/" + c.lower().replace(" ", "_") + ".json"
            h = self.get(b, path).get(indicator, {}).get("p", [])
            day = x["observation_date"]
            net = scale*x["value"]
            if h:
                assert h[-1][0] == day and isclose(h[-1][1], x["value"])
            if indicator == "tic_net_us_equities":
                status = "stale for daily use"
            line = f"{net:+,.2f} {units}, {scope}"
            if lag:
                line += f", {lag} sessions behind"
            self.record("Flows", f"{c} {indicator}", day, status, line,
                        "rows[c,i].v/d/st/u plus snapshot.series and freshness.series", b, p)
            flow[c,indicator] = net, day, status, lag, len(h)
        tw, ind, jp, kr = [flow[c,"foreign_equity_flow"] for c in ["Taiwan", "India", "Japan", "South Korea"]]
        if tw[1] == ind[1] and tw[2] == ind[2] == "fresh":
            support = ("Both recorded foreign buying." if min(tw[0],ind[0]) > 0 else
                       "Local flows do not show uniformly positive support.")
            persistence = ("Both histories contain only one observation." if tw[4] == ind[4] == 1
                           else "One day cannot establish persistence.")
            self.point(f"Cash flows, {tw[1]}.",
                       f"Taiwan foreign and mainland net purchases were {tw[0]:+,.2f}bn TWD. Provisional "
                       f"India FII/FPI net purchases were {ind[0]:+,.2f} crore INR. {support} {persistence}")
        self.point("Flow gaps.", f"Japan equity and fund flows were {jp[0]:+,.1f}bn JPY for the week to "
                   f"{jp[1]}. Korea ended {kr[1]} ({kr[2]}). These cannot confirm the latest daily flows.")
        us = "United States"
        macro = {}
        for c, i, label, unit in [
            (us, "core_cpi_yoy", "Core CPI y/y", "pp"),
            (us, "fed_wei", "Weekly Economic Index", "pp"),
            ("China", "pmi", "NBS manufacturing PMI", "points"),
            (us, "credit_impulse", "Credit impulse / trailing 4q GDP", "pp"),
            (us, "financial_conditions_index", "Chicago NFCI", "sd"),
            (us, "financial_stress_index", "ECB New CISS for US", "index points"),
            (us, "overnight_fix", "SOFR", "bp"),
            (us, "policy_rate", "Fed target midpoint via BIS", "bp")]:
            x, status, lag = observation(c, i)
            date, value = x["observation_date"], x["value"]
            delta = x["three_month_change"] * (100 if unit == "bp" else 1)
            macro[i] = value, delta, date
            line = f"{delta:+.4f} {unit} from {x['comparison_date']}"
            if unit != "bp":
                line = f"{value:.4f}, " + line
            if lag:
                line += f", {lag} sessions behind"
            if i == "policy_rate":
                status = "weekly publication"
            if i == "core_cpi_yoy":
                line += ", date labels the month"
            self.record("Countries" if i in ("pmi","fed_wei","core_cpi_yoy") else "Credit and funding",
                        c + " " + label, date, status, line, f"series[{c}/{i}].observation_date/value/"
                        "comparison_date/three_month_change/last_success_utc", b, "snapshot.json")
        wei, cpi, pmi, nfci, sofr, policy = [macro[i] for i in (
            "fed_wei","core_cpi_yoy","pmi","financial_conditions_index","overnight_fix","policy_rate")]
        self.point("Countries.", f"Over three months the US Weekly Economic Index changed {wei[1]:+.2f} pp "
                   f"to {wei[2]} and core inflation {cpi[1]:+.1f} pp to {cpi[2][:7]}. "
                   f"China manufacturing PMI was {pmi[0]:.1f} on {pmi[2]}. " +
                   ("Slower growth and firmer inflation complicate a durable rebound."
                   if wei[1] < 0 and cpi[1] > 0 and pmi[0] < 50 else
                   "Slow releases do not identify the latest daily shock."))
        condition = ("Conditions were less loose but still easier than average." if nfci[0] < 0 and nfci[1] > 0
                     else "This is a lagged broad conditions measure.")
        self.point("Credit and funding.", f"NFCI was {nfci[0]:+.3f} on {nfci[2]}, "
                   f"{nfci[1]:+.3f} sd in three months. {condition} SOFR changed {sofr[1]:+.0f} bp to "
                   f"{sofr[2]} and the target midpoint {policy[1]:+.0f} bp to {policy[2]} over three months. "
                   "The dates differ. These figures cannot resolve same-day repo stress or US credit spreads.")

    def volatility(self):
        b = "vol-data"
        v = self.get(b, "vol.json")
        table = self.get(b, "term/gamma.json")
        assert table["build_id"] == v["build_id"] and table["rv_basis"] == "classic_rv"
        gamma = decode_chart(table).set_index("symbol")
        rv, slopes, dates = {}, {}, set()
        for k in ("SPX","NDX","KOSPI"):
            p = "assets/" + k + ".json"
            row = self.get(b, p)
            assert row["build_id"] == v["build_id"]
            tg = row["tenors"]
            rv[k] = tg["21"]["percentiles"]["classic_rv"]["5Y"]["p"]
            spread = next(s for s in row["slopes"] if s["short"]==21 and s["long"]==63 and s["metric"]=="rv")
            slopes[k] = spread["value"]
            dif = tg["21"]["current"]["classic_rv"] - tg["63"]["current"]["classic_rv"]
            assert spread["date"] == row["date"] <= row["statistics_as_of"]
            assert isclose(dif, slopes[k], abs_tol=2e-8)
            level = gamma.loc[k, "levels"][table["tenors"].index(21)]
            assert level[4] == spread["date"]
            assert level[5][table["histories"].index("5Y")][1] == rv[k]
            dates.add(row["date"])
            self.record("Realized volatility", k, row["date"], "stale" if row["stale"] else "fresh",
                        f"21d RV at 5y p{rv[k]:.1f}, 21d less 63d RV {slopes[k]:+.2f} vol points "
                        f"(5y p{spread['pct']['5Y']['p']:.1f})",
                        "date/stale/tenors.21.percentiles.classic_rv.5Y.p/slopes[21,63,rv].value,pct", b, p)
        cboe = {r["index"]: r for r in v["cboe"]}
        for k in ("VIX","VIX9D","VIX3M","VXN","VXTLT","VXEEM","OVX"):
            c = cboe[k]
            self.record("Implied volatility", k, c["last_date"], c["status"],
                        f"1y p{c['percentiles']['1Y']:.1f}, 5y p{c['percentiles']['5Y']:.1f}",
                        "cboe[index].last_date/percentiles/status", b, "vol.json")
        if len(dates) == 1:
            self.point("Realized volatility, " + next(iter(dates)) + ".",
                       "Five-year ranks for 21-session RV were " +
                       ", ".join(f"{k} p{rv[k]:.1f}" for k in rv) +
                       f". SPX 21d less 63d was {slopes['SPX']:+.2f} vol points. "
                       "Large swings leave room for both a sharp bounce and further losses.")
        for front, back in [("VIX9D","VIX"),("VIX","VIX3M")]:
            a, z = cboe[front], cboe[back]
            if a["last_date"] != z["last_date"]:
                continue
            slope = a["last_iv"] - z["last_iv"]
            status = "stale" if "stale" in (a["status"],z["status"]) else "fresh"
            self.record("Implied term", front+" less "+back, a["last_date"], status,
                        f"{slope:+.2f} vol points", "cboe[index].last_iv/last_date/status", b, "vol.json")
            if front == "VIX":
                self.point(f"Implied term, {a['last_date']} ({status}).",
                           f"VIX ranked at p{a['percentiles']['1Y']:.1f} over a year. "
                           f"VIX less VIX3M was {slope:+.2f} vol points. "
                           "A lagged curve cannot confirm a current washout. No mixed-date IV/RV gap is used.")

    def correlations(self):
        b = "hybrid-data"
        h = self.get(b,"hybrid.json")
        uni = {u["symbol"]:u for u in h["universe"]}
        co, dates = {}, {}
        for k in PEERS:
            p = "evolving/charts/" + "__".join(sorted(("SPX",k))) + ".json"
            raw = self.get(b, p)
            assert raw["build_id"] == h["build_id"] and {raw["a"],raw["b"]} == {"SPX",k}
            # One correlation per month, independently repeated for direction and tenor.
            m = decode_chart(raw)[["month","rho","nr"]].drop_duplicates().sort_values("month")
            assert m["month"].is_unique
            last = m.iloc[-1]
            dates[k] = raw["end"]
            assert int(last["month"]) == int(dates[k][:7].replace("-", ""))
            co[k] = float(last["rho"])
            assert abs(co[k]) <= 1 and last["nr"] > 1
            line = f"Trailing year daily correlation {co[k]:+.3f}, {int(last['nr'])} matched changes"
            if uni[k].get("fx_coverage", {}).get("h10_rows"):
                line += ", source history includes H.10 noon substitutions"
            self.record("SPX correlations", k, dates[k], "stale" if raw["stale"] else "fresh",
                        line, "end/stale/decoded data.month,rho,nr", b, p)
        peers = ["NDX","DXY","US10Y","COPPER"]
        if len({dates[k] for k in peers}) == 1:
            self.point("SPX correlations, " + dates["NDX"] + ".",
                       "Trailing-year daily correlations were " +
                       ", ".join(f"{k} {co[k]:+.3f}" for k in peers) +
                       ". SPX and NDX give overlapping evidence. Hybrid pairs adjacent dates on both "
                       "calendars. This cannot establish an overnight divergence.")
        self.point("FX clock.", "Some Hybrid FX series include Fed H.10 noon values. Treat the "
                   "reported FX correlations separately from the atlas’s strict New York close series.")

    def limitations(self):
        b = "hybrid-data"
        if b in self.restricted:
            self.point("Hybrid unavailable.", "No funding or seasonal screen can be inferred from this snapshot.")
            self.technical_clock()
            return
        h = self.get(b,"hybrid.json")
        files = self.s.tree(b)
        pattern = re.compile("season|funding|credit|basis|repo|oas|liquidity|fra.ois|sofr", re.I)
        paths = [doc["path"] for doc in files if pattern.search(doc["path"])]
        hits = set()
        for p in INDEX[b] + EXTRA[b]:
            hits.update(k for k in field_names(self.get(b,p)) if pattern.search(k))
        names = [v["symbol"] for v in h["universe"] if pattern.search(v["symbol"]+" "+v["name"])]
        needs_review = bool(names or paths or hits)
        season = re.compile("season|month.of.year|day.of.year|turn.of.month", re.I)
        for branch in INDEX:
            if branch in self.restricted or pd.Timestamp(self.revs[branch][1]) > self.s.cut:
                continue
            needs_review |= any(season.search(f["path"]) for f in self.s.tree(branch))
            for p in INDEX[branch] + EXTRA.get(branch, []):
                needs_review |= any(season.search(k) for k in field_names(self.get(branch,p)))
        if needs_review:
            self.point("Source fields changed.", "Potential seasonal or funding fields require review. "
                       "No inference is made from those fields.")
            self.technical_clock()
            return
        windows = " and ".join(map(str, h["settings"]["pattern_months"]))
        self.record("Seasonals", "Directional calendar conditioning", "", "unavailable",
                    f"Hybrid patterns are rolling {windows} month windows",
                    "patterns[].months/settings.pattern_months",b,"hybrid.json")
        self.record("Credit and funding", "Hybrid funding or credit instrument", "", "unavailable",
                    f"No dedicated series found across {len(h['universe'])} symbols, {len(files)} paths or sampled field names",
                    "universe[].symbol,name,fx_coverage.h10_rows and sample field names",b,"hybrid.json")
        self.point("Seasonals.", "No directional seasonal table appeared in eligible public filenames "
                   f"or inspected fields. Hybrid measures rolling co-movement over {windows} months. "
                   "There is no seasonal evidence here.")
        self.technical_clock()

    def technical_clock(self):
        b, p = "technicals-data", "indicators.json"
        clock = self.get(b,p,metadata_only=True)["snapshot_utc"]
        late = pd.Timestamp(self.revs[b][1]) > self.s.cut or pd.Timestamp(clock) > self.s.cut
        self.record("Technicals", "Independent indicator snapshot", clock[:10],
                    "quarantined" if late else "metadata only",
                    f"Internal clock {clock}, omitted from trend counts", "snapshot_utc", b,p)
        if pd.Timestamp(self.revs[b][1]) > self.s.cut:
            self.point("Technicals excluded.", f"The file says {clock}. Its reachable commit was "
                       f"{self.revs[b][1]}, beyond the cutoff. Only TL1 enters the trend counts.")
        elif late:
            self.point("Technicals excluded.", f"The internal clock {clock} is beyond the cutoff.")

    def render(self, output):
        version = []
        changed = []
        total = 0
        for b, head in INDEX.items():
            sha, when = self.revs[b]
            if b in self.restricted:
                link = self.sources[b, "commit record"][0]["url"]
                version.append(f"| {b} | {when} | {self.restricted[b]} | [Commit metadata]({link}) |")
                total += 1
                continue
            allowed = pd.Timestamp(when) <= self.s.cut
            used = {row["file"] for row in self.rows if row["branch"] == b}
            names = []
            for p in head+EXTRA.get(b, []):
                m, _ = self.sources[b,p]
                total += 1
                if p in head:
                    later, _ = self.s.document(b,p)
                    if later["sha256"] != m["sha256"]:
                        changed.append(b+"/"+p)
                if p not in used:
                    fields = {
                        "hist.json": "d/lev/am/mm",
                        "freshness.json": "series[].id/status/last/lag_sessions",
                        "term/gamma.json": "decoded levels / histories / tenors",
                    }.get(p, "field names only")
                    if p.startswith("hist/"):
                        fields = "field names and country flow history .p if present"
                    if not allowed:
                        fields = "metadata only"
                    self.record("Receipt", p, "", "metadata only" if allowed else "quarantined",
                                "Supporting file, excluded from counts", fields, b,p)
                if p in head:
                    names.append(f"[{p}]({m['url']})")
            version.append(f"| {b} | {when} | {'eligible' if allowed else 'quarantined'} | "
                           + ", ".join(names) + " |")
        table = pd.DataFrame(self.rows)
        assert table.url.nunique() == total
        capture_times = pd.to_datetime(table.retrieved_utc, utc=True, format="mixed")
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
        table.to_csv(output/"desk_state.csv", index=False, lineterminator="\n")
        comparison = ("Branch heads sampled separately differed for " + ", ".join(changed) + "."
                      if changed else "All separately sampled index files matched their pinned versions.")
        if self.restricted:
            comparison += " Withheld branches contribute only commit metadata and were excluded from this comparison."
        count_label = "files and commit records" if self.restricted else "pinned files"
        receipt = [f"# Public desk evidence at {self.clock}", "", f"**{self.title}**",
                   "", *self.lines, "", "## Public snapshot receipts", "",
                   "The [derived readings and file receipts](desk_state.csv) give each source field, "
                   "direct commit URL, observation date, stale flag, retrieval clock and SHA-256. "
                   "Rows marked stale provide historical context only. Weekly and monthly observations retain "
                   "their source cadence. Availability refers to the file, even when the requested field is missing.",
                   "", "| Public branch | Commit UTC | Timing | Index files |",
                   "|---|---|---|---|", *version, "",
                   f"The {total} {count_label} were downloaded between {capture_times.min().isoformat()} and "
                   f"{capture_times.max().isoformat()}. The latest reachable commit by the cutoff is a proxy "
                   "for publication. Commit history can be rewritten, and later retrieval cannot certify the "
                   f"exact screen at that time. {comparison} All file contents match the corresponding Git blobs. "
                   "Local run dates can cross midnight. "
                   "All admission decisions use UTC and observation dates, independently of those labels.",
                   "", "The read-only collector retains original responses by cutoff outside the repository. "
                   "Keep that directory for offline replay. A new cutoff creates a separate archive.", ""]
        (output/"desk_state.md").write_text("\n".join(receipt),encoding="utf-8")
        return table


def build(raw: Path, output: Path, cutoff: pd.Timestamp, fetch: bool):
    snapshot = Snapshot(raw, cutoff, fetch)
    if fetch:
        snapshot.capture()
    view = Desk(snapshot)
    for branch, read in (("trend-data", view.trends), ("cftc-data", view.positioning),
                         ("drivers-data", view.drivers), ("countries-data", view.countries),
                         ("vol-data", view.volatility), ("hybrid-data", view.correlations)):
        if branch not in view.restricted:
            read()
    view.limitations()
    return view.render(output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--cutoff", required=True, type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    build(args.raw, args.output, args.cutoff, args.fetch)
