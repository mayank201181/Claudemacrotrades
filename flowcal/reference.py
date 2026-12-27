"""Rebuild fixed inputs with python -m flowcal.reference (one-off).

Reuse C29 observations only. No price series, trading rules or test selection.
"""
import json
import math
import re
import subprocess
from collections import defaultdict
from statistics import median

from .review import ROOT, read, records


# Table 3 includes the rupiah separately. The final bulk series does not
# split that currency by instrument. Keep a single vintage across all legs.
BIS_TABLE = "https://www.bis.org/publications/202509-commentary-otc-derivatives.pdf"


def survey(archive):
    pdf = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=archive).decode()
    block = pdf.split("By currency\n", 1)[1].split("OTH ", 1)[0]
    both = {}
    for line in block.splitlines():
        fields = line.replace(",", "").split()
        if len(fields) == 7 and re.fullmatch("[A-Z]{3}", fields[0]):
            # Total, spot, outright forwards, FX swaps, currency swaps, options.
            both[fields[0]] = [int(n) * 1000 for n in fields[2:4]]
    assert both["IDR"] == [7000, 18000] and both["USD"] == [2577000, 1649000]
    assert len(both) == 23 and both["TWD"] == [22000, 75000]
    return both


def history(turnover):
    # C29 code/reporting.py history_lookup groups same-session observations
    # before assigning its 0.1/1/10/100% buckets. Use the common 2025 base
    # here too. Never compare a gross cheque with a foreign-only receipt.
    by_session = defaultdict(dict)
    for r in records("events.csv.gz"):
        ccy, kind = r["ccy"], r["kind"]
        if (ccy not in turnover or r["asset_class"] != "fx" or r["day_test"] != "True"
                or r["known_at_outset"] != "True" or r["upcoming"] != "False"
                or not r["day_z"] or not r["fx_usd_m"] or r["unit"] != ccy):
            continue
        if kind not in ("dividend", "official_coupon", "official_redemption",
                        "official_linked_redemption", "official_variable_coupon", "index_bond", "index_equity"):
            continue
        pop = "gross" if r["size_population"] == "gross ceiling" else "foreign"
        if pop == "foreign" and r["scale_basis"] == "programme":
            continue
        usd, z = float(r["fx_usd_m"]), float(r["day_z"])
        if usd > 0 and math.isfinite(z):
            key = (ccy, kind, pop, r["day_session"])
            by_session[key][r["event_id"]] = (usd, z)
    dates = defaultdict(list)
    for (ccy, kind, pop, _), obs in by_session.items():
        cash, z = zip(*obs.values())
        assert max(z) - min(z) < .00001
        pct = 100 * sum(cash) / sum(turnover[ccy])
        bucket = sum(pct >= edge for edge in (0.1, 1, 10, 100))
        dates[f"{ccy}/{kind}/{pop}/{bucket}"].append(z[0])
    return {k: dict(n=len(vals), up=sum(z > 0 for z in vals), down=sum(z < 0 for z in vals),
                    typical=round(median(map(abs, vals)), 3)) for k, vals in dates.items()}


if __name__ == "__main__":
    legs = survey(read(BIS_TABLE))
    for name, data in (("bis2025", legs), ("past", history(legs))):
        (ROOT / (name + ".json")).write_text("{\n" + ",\n".join(
            f'  "{k}": ' + json.dumps(data[k]) for k in sorted(data)) + "\n}\n")
        print(name, len(data))
