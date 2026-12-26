"""Compare the blind team's frozen public calculations with the exported tables.

Standard library only. No imports from the main code and no cache needed.
Run blind.py and blind_tips.py separately to regenerate the independent inputs.
"""

import csv
from decimal import Decimal
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PERIODS = {"all_dates": "", "pre_2019": "fit_", "since_2019": "hold_"}


def read(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def single(rows, **query):
    found = [row for row in rows if all(row[k] == v for k, v in query.items())]
    assert len(found) == 1, (query, len(found))
    return found[0]


def compare(test, period, ref, tips=False):
    prefix = PERIODS[period]
    n = int(test[prefix + "n"])
    assert n == ref["n" if tips else "dates"]
    gross = ref["gross"] if tips else ref
    # Eight significant digits in the public tests file. Intermediates are
    # accumulated in float64 from a float32 event panel.
    error = float(test[prefix + "gross"]) - gross["mean_bp"]
    assert abs(error) < 1e-6, (test["flow"], period, error)
    assert isclose(float(test[prefix + "hit"]) * n, gross["wins"], abs_tol=1e-5)
    if tips:
        assert isclose(float(test[prefix + "net"]), ref["net"]["mean_bp"], abs_tol=1e-6)
    return error


def main():
    raw = json.loads((HERE / "blind.json").read_text())
    tips = json.loads((HERE / "blind_tips.json").read_text())
    events = raw["events_sha256"] | {"auctions.csv": tips["auctions_csv_sha256"]}
    for name, digest in events.items():
        assert sha256((ROOT / "sources" / name).read_bytes()).hexdigest() == digest, name
    live, tests = read("upcoming.csv"), read("tests.csv")
    s = raw["tsmc"]
    notice = single(live, date=s["pay"], label="TW 2330 TSMC", kind="dividend")
    assert (notice["known_date"], notice["amount_known"]) == (s["board"], s["record"])
    assert int(notice["amount"]) == s["gross_TWD"]
    scaled = Decimal(notice["foreign_share"]) * s["gross_TWD"]
    assert scaled == Decimal(s["csv_precision_TWD"])
    assert abs(Decimal(notice["foreign_amount"]) - scaled) < Decimal("0.001")
    print("TSMC | main less exact record-date amount in TWD", scaled - Decimal(s["foreign_TWD"]))
    schedule = tips["upcoming"]
    for kind, key in (("bond_auction", "AuctionDate"), ("bond_settlement", "SettlementDate")):
        notice = single(live, date=schedule["tentative_terms"][key], market="US30Y_TIPS", kind=kind)
        assert notice["amount"] == "not published"
        assert notice["known_date"] == schedule["calendar_start"]
    for name, lens, flow, market, window in [
        ("twd", "reference", "dividend", "TWD", "day"),
        ("us10y", "local", "index_extension", "US10Y", "day"),
        ("wti", "spread", "gsci_roll", "WTI", "day"),
        ("hedge_positive_volume", "usd", "hedge_month", "*", "into_fix"),
        ("tips", "local", "bond_settlement", "US30Y_TIPS", "post10"),
    ]:
        test = single(
            tests,
            scope="type" if market == "*" else "market",
            condition="all",
            measure="direction",
            lens=lens,
            flow=flow,
            market=market,
            window=window,
        )
        ref = tips if name == "tips" else raw[name]
        diffs = [compare(test, period, ref[period], name == "tips") for period in PERIODS]
        print(name, "| mean differences (bp), full / through 2018 / since 2019", *diffs)
        if name == "tips":
            assert int(test["worst_net"]) == tips["all_dates"]["net"]["worst_bp"]
            assert test["worst_date"] in tips["all_dates"]["worst_settlement_dates"]
    print("All six source checks reconciled")


if __name__ == "__main__":
    main()
