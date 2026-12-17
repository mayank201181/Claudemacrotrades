"""Replay PSE official reports in external storage. Never commit the PDFs or their table text."""
import argparse
import ast
import datetime as dt
from fractions import Fraction
import json
import os
from pathlib import Path
from unittest.mock import patch

from asiaflows import build as b, sources as s


def check_tables(parts, wy, wk):
    """Independent column sums and PHP scale checks on complete page-one tables."""
    net, value, compact = {}, {}, []
    for line in parts.splitlines():
        cols = [x for x in line.replace("|"," ").split() if x]
        if not cols or len(cols) not in (10, 12):
            continue
        try:
            day = dt.datetime.strptime(cols[0],"%d-%b-%y").date()
        except ValueError:
            continue
        assert day.isocalendar()[:2] == (wy, wk)
        d = str(day)
        vals = [Fraction(v.replace(",","").replace("(","-").replace(")","")) for v in cols[1:]]
        if len(cols) == 12:
            buy, sell, flow, gross, activity = vals[-5:]
            assert d not in net and abs(buy-sell-flow) <= 1 and abs(buy+sell-gross) <= 1
            net[d] = (flow,gross,activity)
            compact.append(" ".join(cols[:7]+cols[-3:]))
        else:
            regular, other, total = vals[1::3]
            assert d not in value and abs(regular+other-total) <= 1
            value[d] = total
            compact.append(" ".join(cols[:1]+cols[-3:]))
    assert net and net.keys() == value.keys()
    for d, (_,gross,pct) in net.items():
        assert abs(50_000*gross/value[d] - pct) <= Fraction(5,1000)
    # Project only the columns in the existing pypdf witness. No invented fields.
    subset, _ = s.parse_pse("\n".join(compact),wy,wk,include_cash=True)
    return subset, value


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("captures",type=Path)
    ap.add_argument("--fetch",action="store_true")
    ap.add_argument("--urls",action="store_true")
    ap.add_argument("--render",type=Path,help="existing external asiaflows.json from spot.py")
    args = ap.parse_args()
    if any(f.resolve().is_relative_to(Path.cwd()) for f in (args.captures,args.render) if f):
        raise ValueError("Keep publisher captures outside the checkout")
    args.captures.mkdir(parents=True,exist_ok=True)
    state = json.loads((Path(os.environ["C07_CACHE"])/"asiaflows/asiaflows_state.json").read_text())
    carry = state["raw"]["ph"]
    end = dt.date.fromisoformat(max(carry))
    friday = end+dt.timedelta(days=4-end.weekday())
    reports, values = {}, {}
    for i in range(b.PH_CASH_WEEKS):
        day = friday-dt.timedelta(weeks=i)
        wy,wk,_ = day.isocalendar()
        url = s.PSE_URL.format(y=day.year,m=day.month,wy=wy,wk=wk)
        pdf = args.captures/f"pse_{wk}.pdf"
        if args.urls:
            print(pdf.name,url)
            continue
        if args.fetch and not pdf.exists():
            pdf.write_bytes(s.get(url).content)
        if pdf.exists():
            import pypdf
            parts = pypdf.PdfReader(pdf).pages[0].extract_text()
        else:
            parts = pdf.with_suffix(".md").read_text()
            assert url in parts and "Daily Foreign Transactions (in Thousand Php)" in parts
            assert "Total Market" in parts and "Value (Php)" in parts
        reports[wy,wk] = s.parse_pse(parts,wy,wk,include_cash=True)
        rows, _ = reports[wy,wk]
        if not pdf.exists():
            subset, checked = check_tables(parts,wy,wk)
            assert subset == rows
            values.update(checked)
        else:
            values.update({d:Fraction(str(v["_cash"]))*1000 for d,v in rows.items()})
        assert all((v["foreign"],v["total"]) == (carry[d]["foreign"],carry[d]["total"]) for d,v in rows.items())
    if args.urls:
        return
    # Direct compact pypdf witness from the original parser tests.
    tests = ast.parse(Path("tests/test_asiaflows.py").read_text())
    witness = next(t.value for t in ast.walk(tests) if isinstance(t,ast.Constant)
                   and isinstance(t.value,str) and t.value.startswith("Point % Foreign"))
    observed, _ = s.parse_pse(witness,*friday.isocalendar()[:2],include_cash=True)
    verified = {d:v["_cash"] for d,v in observed.items() if "_cash" in v}
    assert verified and all(Fraction(str(v))*1000 == values[d] for d,v in verified.items())
    raw = {}
    done = {k:set(state["closed_days"][k]) for k in ("ph_weeks","ph")}
    checked = dt.datetime.fromisoformat(state["built_at"]).astimezone(b.SGT).date()
    with patch.object(s,"pse_week",side_effect=lambda y,w:reports.get((y,w))),patch.object(b.time,"sleep"):
        b.ph_fill(raw,done,checked)
    cash = b.collect_cash({"ph":raw},end)[0]["ph"]
    days = b.cash_days("ph", sorted(carry.items()), cash)
    assert days == sorted(values) == sorted(cash) and "_cash" not in str(raw)
    groups = b.cash_share("ph",days,raw,cash)
    for w in groups[0]["windows"]:
        n = w["days"]
        fractions = []
        for i in range(n,len(days)+1):
            ds = days[i-n:i]
            fractions.append(sum(Fraction(carry[t]["foreign"])*1000 for t in ds)/sum(values[t] for t in ds))
        x = fractions[-1]
        rank = 50*sum((v<x)+(v<=x) for v in fractions)/len(fractions)
        assert (w["valid"],w["share"],w["pct"]) == (len(fractions),round(float(x),8),round(rank,1))
        print("PSE",days[-1],w)
    if args.render:
        doc = json.loads(args.render.read_text())
        p = next(p for p in doc["series"] if p["id"] == "ph_foreign")
        assert p["as_of"] == p["expected"] == str(end)
        p.update(cash_share=groups,cash_expires_at=b.next_cash_print("ph",end,set()))
        args.render.write_text(json.dumps(doc,allow_nan=False))


if __name__ == "__main__":
    main()
