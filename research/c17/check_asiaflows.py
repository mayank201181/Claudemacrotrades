"""Read-only public carry check. Run python -m research.c17.check_asiaflows [--naver]."""
import argparse

from asiaflows import build, sources


def check_carry(state):
    assert not state["fx"], "public state contains raw FX"
    assert set(state.get("twse_proof", {})) <= state["raw"]["twse"].keys()
    for spec in build.SERIES:
        if spec["id"] in state["panels"]:
            assert build._prior_panel(state, spec, state["raw"], state["closed_days"]), spec["id"]
    print(state["built_at"], len(state["raw"]), "sources", sum(map(len, state["raw"].values())),
          "rows", len(state["panels"]), "panels")


def check_naver():
    """Optional one-page check per venue. No retries or workaround if access is refused."""
    today = build.now_sgt().strftime("%Y%m%d")
    for venue in ("KRX", "NXT"):
        url = sources.NAVER_TREND.format(market="KOSPI", venue=venue, today=today, page=0)
        page = sources.get(url, tries=1, timeout=15).json()
        parsed = sources.parse_naver_trend(page)
        assert parsed
        flat = 0
        for row in page["content"]:
            amounts = {leg["investorGubun"]: leg.get("diffValue") for leg in row.get("netAmounts") or []}
            stamp = row["bizdate"]
            result = parsed[f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}"]
            for field, codes in (("foreign", ("9000", "9001")), ("personal", ("8000",)),
                                 ("institutional", sources.INST_CODES)):
                values = [amounts.get(code) for code in codes]
                expected = None if any(v in (None, "") for v in values) else round(sum(map(float, values)) / 1e8, 2)
                assert result[field] == expected, (venue, field, stamp)
            if amounts and all(v not in (None, "") and float(v) == 0 for v in amounts.values()):
                flat += 1
        print(venue, max(parsed), len(parsed), "rows", flat, "all-zero rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", help="local copy of the published asiaflows_state.json")
    parser.add_argument("--naver", action="store_true", help="also check the latest KOSPI page per venue")
    args = parser.parse_args()
    check_carry(build.load_previous(args.previous))
    if args.naver:
        check_naver()
