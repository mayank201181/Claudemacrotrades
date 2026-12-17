"""Check dated inputs to six selected US questions, without reading any target.

Each snapshot is cut at the original assessment date and reference month.
Do not chain earlier estimates across snapshots. The primary sign is always
taken from the sealed ledger. The archived sign audits its historical availability.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path

from curve_vintages import parse, serial
from protocol import HERE, WORK, digest
from turn_attribution import rows

# ID, source, first scheduled date with an ALFRED vintage, months needed,
# annual difference, orientation. New orders need the whole BB4 history.
CHECK = {
    "938": ("Q11", "GACDFSA066MSFRBPHI", "2015-05-07", 7, False, 1),
    "953": ("Q01", "GACDFSA066MSFRBPHI", "2015-05-07", 19, True, 1),
    "1498": ("Q13", "NOCDFSA066MSFRBPHI", "2020-08-07", 0, True, 1),
    "2368": ("Q03", "AWHMAN", "1970-09-04", 19, True, 1),
    "2474": ("Q15", "SAHMREALTIME", "2019-09-06", 7, False, -1),
    "396": ("Q08", "BSCICP03USM665S", "2013-07-01", 7, False, 1),
}
URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
BEGIN = 1970*12


def index(d):
    return 12*d.year+d.month-1


def start(k):
    return date(k//12, k%12+1, 1)


def load_inputs(root):
    """Verify headers and requested bounds. Never substitute current data."""
    output = {}
    for src in sorted(root.glob("*.json")):
        for url, text in json.loads(src.read_text()).items():
            header, *lines = text.splitlines()
            code, stamp = header.removeprefix("observation_date,").split("_")
            d = date.fromisoformat(stamp)
            assert header == "observation_date,"+code+"_"+d.strftime("%Y%m%d")
            end = date.fromisoformat(url.split("&coed=")[1])
            key = code, d, end
            assert key not in output
            body = ("\n".join([header, *lines])+"\n").encode()
            values = {index(t): v for t, v in parse(lines).items()}
            output[key] = (url, sha256(body).hexdigest(), values)
    return output


def original(work):
    """Independently check the sign logic against the exact source files."""
    base = {}
    for source, folder in (("realtime_sources.csv", work/"usmacro"),
                           ("release_inputs.csv.gz", work/"release-audit"/"standard")):
        for r in rows(source):
            p = folder/r["file"]
            if p.name not in {x[1]+".csv" for x in CHECK.values()}:
                continue
            assert digest(p) == r["sha256"]
            header, *lines = p.read_text().splitlines()
            assert header == "observation_date,"+p.stem
            base[p.stem] = {index(t): v for t, v in parse(lines).items()}
    source = work/"sources"/"bci.csv"
    link = next(r for r in rows("external_sources.csv") if r["series"] == "BCI_USA")
    assert digest(source) == link["sha256"]
    fields = ("REF_AREA", "MEASURE", "FREQ", "UNIT_MEASURE", "ADJUSTMENT", "TRANSFORMATION", "METHODOLOGY")
    with source.open(encoding="utf-8-sig") as f:
        bci = {index(date.fromisoformat(r["TIME_PERIOD"]+"-01")): Decimal(r["OBS_VALUE"])
               for r in csv.DictReader(f) if tuple(r[k] for k in fields) ==
               ("USA", "BCICP", "M", "IX", "AA", "IX", "H") and r["OBS_VALUE"]}
    base[CHECK["396"][1]] = bci
    assert base.keys() == {x[1] for x in CHECK.values()}
    return base


def confirmed(smoothed):
    """BB4 decisions path by path. Same alternation and spacing as the seal."""
    assert len(smoothed) >= 9
    previous, earlier = -10000, -10000
    last = 0
    for t in range(8, len(smoothed)):
        sign = 0
        v = smoothed[t-8:t+1]
        if v.index(min(v)) == 4 and max(v[5:]) > v[4]:
            candidate = 1
        elif v.index(max(v)) == 4 and min(v[5:]) < v[4]:
            candidate = -1
        else:
            continue
        if candidate != last and t-previous >= 4 and t-earlier >= 15:
            earlier, previous, last = previous, t, candidate
            sign = candidate
    return sign


def hours_tenths(values, ref):
    """Subtract the common terms of the three-month sums before comparing."""
    path = [10*values[k] for k in range(ref-18, ref+1)]
    assert all(int(v) == v for v in path)
    a, b, c, d, e, f, g = [int(path[j+12])-int(path[j]) for j in range(7)]
    gaps = (d+e-a-b, e-b, c-f, c+d-f-g)
    return int(max(gaps) < 0) - int(min(gaps) > 0)


def direction(signal, values, ref):
    _, _, _, length, change, orientation = CHECK[signal]
    first = ref-length+1 if length else BEGIN
    if not all(i in values for i in range(first, ref+1)):
        return None
    x = [orientation*values[k] for k in range(first, ref+1)]
    if change:
        x = [v-w for v, w in zip(x[12:], x[:-12], strict=True)]
    means = [round(sum(x[k:k+3])/3, 10) for k in range(len(x)-2)]
    if not length:
        return confirmed(means)
    assert len(means) == 5
    c = means.pop(2)
    sign = int(c < min(means))-int(c > max(means))
    if signal == "2368":
        assert sign == hours_tenths(values, ref)
    return sign


def clocks():
    hashes = json.loads((HERE/"grid_receipt.json").read_text())["sha256"]
    assert digest(HERE/"discovery_clocks.csv.gz") == hashes["discovery_clocks.csv.gz"]
    return [r for r in rows("discovery_clocks.csv.gz") if r["signal"] in CHECK]


def audit(ledger, base, archive):
    assigned = defaultdict(list)
    for r in rows("turn_attribution.csv"):
        for k in "12":
            signal = r["signal_"+k]
            if signal in CHECK and r["turn_"+k]:
                assert CHECK[signal][0] == r["id"]
                assigned[signal, r["turn_"+k]].append(r)
    requests, results = {}, []
    for r in ledger:
        signal = r["signal"]
        question, code, begin, length, _, _ = CHECK[signal]
        pub, month = date.fromisoformat(r["available"]), date.fromisoformat(r["month"])
        ref = index(month)
        assert direction(signal, base[code], ref) == int(r["direction"]), (signal, month)
        key = code, pub, month
        signed = None
        complete = ""
        if str(pub) < begin:
            status = "prior"
        else:
            # The two general-activity questions can share the longer capture.
            width = 19 if signal == "938" else length
            low = ref-width+1 if width else BEGIN
            url = f"{URL}?id={code}&vintage_date={pub}&cosd={start(low)}&coed={month}"
            saved, sha, data = archive.get(key, ("", "", {}))
            if saved:
                assert saved == url
                # ALFRED can return the entire earlier history when all
                # requested dates are beyond the last archived observation.
                if data and max(data) < low:
                    assert code == "BSCICP03USM665S"
                else:
                    assert all(low <= t <= ref for t in data)
            requests[key] = dict(series=code, asof=pub, reference=month,
                                 last_in_file=start(max(data)) if data else "",
                                 months=sum(low <= t <= ref for t in data), url=url, sha256=sha)
            signed = direction(signal, data, ref)
            complete = int(signed is not None)
            if signed is None:
                status = "incomplete" if saved else "unavailable"
            elif signed == int(r["direction"]):
                status = "same"
            elif not signed:
                status = "absent"
            elif not int(r["direction"]):
                status = "additional"
            else:
                status = "opposite"
        app = assigned[signal, str(pub)]
        results.append(dict(id=question, signal=signal, reference=month, scheduled=pub, series=code,
                            sealed_sign=r["direction"], asof_sign=signed, coverage=complete,
                            status=status, onset_uses=sum(x["sample"] == "discovery" for x in app),
                            decision_dates="|".join(x["decision"] for x in app if x["sample"] == "discovery"),
                            cut_uses=sum(x["sample"] == "snapshot" for x in app)))
    assert archive.keys() <= requests.keys()
    return results, list(requests.values())


def assignments(data, files, archive):
    """Audit only the dates previously assigned, keeping every original episode."""
    uses, extra = [], []
    sources = {(r["series"], r["asof"]): r["url"] for r in files}
    release = {(r["signal"], r["scheduled"].isoformat()): r for r in data}
    for r in rows("turn_attribution.csv"):
        signal, chosen = r["signal_1"], r["turn_1"]
        if signal not in CHECK or not chosen:
            continue
        rec = release[signal, chosen]
        pub, decision = rec["scheduled"], date.fromisoformat(r["decision"])
        code = rec["series"]
        side = int(r["side_1"])
        assert rec["id"] == r["id"] and int(rec["sealed_sign"]) == side
        window = [x for (s, day), x in release.items()
                  if s == signal and r["earliest"] <= day <= r["latest"]]
        assert len(window) == int(r["reports_1"]) and rec in window
        seen = [x["scheduled"].isoformat() for x in window if x["asof_sign"] == side]
        complete = sum(x["asof_sign"] is not None for x in window)
        signed = None
        if rec["status"] != "prior":
            url = sources[code, pub].replace("vintage_date="+str(pub), "vintage_date="+str(decision))
            saved, sha, values = archive[code, decision, rec["reference"]]
            assert saved == url and pub < decision
            k = index(rec["reference"])
            low = index(date.fromisoformat(saved.split("&cosd=")[1][:10]))
            assert max(values) <= k and (min(values) >= low or max(values) < low)
            signed = direction(signal, values, k)
            extra.append(dict(series=code, asof=decision, reference=rec["reference"],
                              last_in_file=start(max(values)),
                              months=sum(low <= t <= k for t in values), url=url, sha256=sha))
        uses.append(dict(id=r["id"], sample=r["sample"], decision=decision, signal=signal,
                         series=code, reference=rec["reference"], scheduled=pub, sealed_sign=side,
                         asof_sign=rec["asof_sign"], status=rec["status"], decision_vintage_sign=signed,
                         earliest=r["earliest"], latest=r["latest"], assessments=len(window),
                         checks=complete, same_side_dates="|".join(sorted(seen)),
                         none_in_complete_window=int(not seen) if complete == len(window) else ""))
    assert len(extra) == len(archive)
    return uses, extra


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--issues", type=Path, required=True)
    p.add_argument("--decisions", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data, files = audit(clocks(), original(args.work), load_inputs(args.issues))
    uses, extra = assignments(data, files, load_inputs(args.decisions))
    assert all(x["sha256"] for x in files)
    print(len(data), "dates,", len(files), "requests,", sum(bool(x["sha256"]) for x in files), "available")
    for key in CHECK:
        subset = [r for r in data if r["signal"] == key]
        print(CHECK[key][0], Counter(r["status"] for r in subset),
              "onsets", Counter(r["status"] for r in subset if r["onset_uses"]),
              "cut", [r["status"] for r in subset if r["cut_uses"]])
    for r in files:
        r["stage"] = "scheduled"
    for r in extra:
        r["stage"] = "decision"
    for name, table in (("survey_inputs.csv.gz", files+extra), ("survey_vintages.csv", data),
                        ("survey_uses.csv", uses)):
        path = HERE/name
        body = serial(table)
        if args.check:
            saved = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
            assert saved == body
        else:
            path.write_bytes(gzip.compress(body, mtime=0) if name.endswith(".gz") else body)


if __name__ == "__main__":
    main()
