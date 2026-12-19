"""Read-only C8 probe. Print coverage and publication dates, never source rows or levels."""
import argparse
import datetime as dt
import json
from pathlib import Path

from asiaflows import build, context as C, sources


MONTHLY = "https://www.fpi.nsdl.co.in/Reports/Monthly.aspx"


def check(now, samples=None):
    """Use the public NSDL month as an independent check on the production archive and Latest pull."""
    def read(url):
        if samples is None:
            return C.download(url)
        if url.startswith(C.TAIFEX.split("?")[0]):
            return samples["tw_full"].encode()
        return samples[{MONTHLY: "nsdl_month", C.HKMA: "hk_short", C.FED.format("sofr"): "sofr_overnight",
                        C.FED.format("sofrai"): "sofr_csv"}[url]].encode()

    try:
        nsdl = sources.parse_nsdl(read(MONTHLY).decode("utf-8-sig", errors="replace"))
    except Exception as exc:
        print("NSDL monthly unavailable", type(exc).__name__)
        nsdl = {}
    for row in nsdl.values():
        for key in ("debt", "equity"):
            if split := row.get("_" + key):
                assert abs(sum(split.values()) - row[key]) < 0.011, "Unbalanced NSDL split"
    print("NSDL reports", len(nsdl), "complete splits", sum("_equity" in r and "_debt" in r for r in nsdl.values()))
    panels = C.collect(now, nsdl, {}, build.CASH_CLOSURES["twse"], read)
    complete = True
    for group in panels.values():
        for item in group:
            current = item["status"] == "current"
            assert current == ("metrics" in item)
            assert not current or item["as_of"] == item["expected"]
            assert item["compared_to"] < item["expected"]
            assert dt.datetime.fromisoformat(item["available_at"]) <= now < dt.datetime.fromisoformat(item["expires_at"])
            print(item["id"], item["status"], item.get("as_of") or "—", "due", item["expected"],
                  "weekly anchor", item["compared_to"], "metrics", len(item.get("metrics", {})))
            complete &= current
    return complete


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, help="local UTF-8 JSON replay, outside version control")
    parser.add_argument("--cutoff", type=dt.datetime.fromisoformat, help="publication cutoff with UTC offset")
    args = parser.parse_args()
    if args.cutoff and (args.cutoff.tzinfo is None or not args.samples):
        parser.error("Use --cutoff with --samples and include the UTC offset")
    ok = check(args.cutoff or dt.datetime.now(C.SGT), json.loads(args.samples.read_bytes()) if args.samples else None)
    raise SystemExit(0 if ok else 1)
