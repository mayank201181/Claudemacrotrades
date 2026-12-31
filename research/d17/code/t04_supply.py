"""Dated, incomplete registered issue sample, used as a post-entry diagnostic only."""
import json
import pandas as pd
from t04_inputs import C, ROOT, I, acquire, save

PIN = "fa74832db0a9d4f245eaeec3a7a492444fecf9f3"
BASE = "https://raw.githubusercontent.com/jmchale-osu/bond-tracker/" + PIN + "/"
FILES = {
    "bond.md": BASE + "README.md",
    "deals.js": BASE + "site/data.js",
    "bondsrev.json": "https://api.github.com/repos/jmchale-osu/bond-tracker/commits/" + PIN,
    "ig.xlsx": "https://raw.githubusercontent.com/CandiaAntonio/project1/"
               "d862ebaa598cb4b936e74cc5f39ff238e479f918/ig_issuance.xlsx"
}
# Screening all issuer names in the matched dates identified these public borrowers.
NONCORPORATE = {"European Investment Bank", "Corporación Andina de Fomento", "State of Israel", "Québec"}


def run():
    save(pd.DataFrame([acquire(name, url) for name, url in FILES.items()]), "deal_sources")
    stamp = json.loads((ROOT / "bondsrev.json").read_bytes())["commit"]["committer"]["date"]
    assert stamp == "2026-12-30T23:34:08Z"
    old = pd.read_excel(ROOT / "ig.xlsx")
    assert pd.to_datetime(old.Date, format="%Y %b").dt.to_period("M").is_unique
    # Only decode the literal JSON array. No JavaScript execution.
    data = (ROOT / "deals.js").read_text().removeprefix("const BONDS=")
    deals = pd.DataFrame(json.JSONDecoder().raw_decode(data)[0])
    assert deals.key.is_unique
    deals["row_1_based"] = deals.index + 1
    deals["priced"] = pd.to_datetime(deals.priced)
    assert deals.priced.max() == pd.Timestamp("2026-12-08")
    valid = deals[deals.grade.eq("IG") & deals.ccy.eq("USD") & deals.frn.eq(0)
                  & deals.check.eq("OK") & deals["size"].gt(0)].copy()
    valid["corporate"] = ~valid.issuer.isin(NONCORPORATE)
    windows = pd.read_csv(C / "t04_cases.csv", parse_dates=["start", "S1", "S5"])
    windows = windows[(windows.tenor == 10) & (windows.S1 >= "2024-12-01") &
                      (windows.S5 <= deals.priced.max())]
    rows, cases = [], []
    for w in windows.itertuples():
        days = I[(I >= w.S1) & (I <= w.S5)]
        assert len(days) == 5
        all_ig = valid[valid.priced.isin(days)]
        cases.append(all_ig.assign(month=w.month))
        block = all_ig[all_ig.corporate]
        rows.append(dict(month=w.month, anchor=w.start, S1=w.S1, S5=w.S5,
                         all_IG_pass=len(all_ig), public_exclusions=len(all_ig)-len(block),
                         observed_tranches=len(block), names=block.issuer.nunique(),
                         observed_USD_bn=block["size"].sum(min_count=1)/1e9,
                         observed_pricing_days=block.priced.nunique(),
                         d16_gate=w.d16_gate, spread_change_bp=w.bp5,
                         use="ex post only, missing issues unknown"))
    tranches = pd.concat(cases)
    assert set(tranches[~tranches.corporate].issuer) == NONCORPORATE
    save(tranches[["month", "row_1_based", "issuer", "priced", "size", "maturity",
                   "corporate"]].sort_values(["priced", "row_1_based"]), "deal_cases")
    periods = pd.DataFrame(rows)
    save(periods, "deal_windows")
    print(periods.to_string(index=False))
    for name, g in periods.groupby(periods.month.str.endswith("-01")):
        print("Jan", name, len(g), g.observed_USD_bn.count(), g.observed_USD_bn.mean(),
              g.observed_USD_bn.median())


if __name__ == "__main__":
    run()
