"""Historical NYSE-to-FINRA bridge check. Compare identical months, without stitching."""
from concurrent.futures import ThreadPoolExecutor
import calendar
import json
import re
from lxml import html
import pandas as pd

from common import CACHE, D, READ, fetch

FED = "https://www.federalreserve.gov/pubs/"
ATTR = FED + "supplement/statsupdata/statsupdata.htm"
C = D / "cases"


def clean(node):
    return " ".join(node.text_content().split())


def observations(ym):
    url = FED + f"supplement/{ym[:4]}/{ym[4:]}/table1_36.htm"
    path = fetch(f"t03_compare_{ym}.htm", url)
    doc = html.fromstring(path.read_bytes())
    rows = [tr.xpath("./td|./th") for tr in doc.xpath("//tr")]
    k = next(i for i, row in enumerate(rows) if row and clean(row[0]) == "Indicator")
    years = [clean(cell) for cell in rows[k][4:] for _ in range(int(cell.get("colspan", "1")))]
    months = [clean(c)[:3] for c in rows[k+1]]
    values, = [row[5:] for row in rows if len(row) > 5 and clean(row[0]) == "10"
               and "Margin credit" in clean(row[1])]
    assert len(years) == len(months) == len(values) == 9
    dates = [pd.Period(f"{y}-{list(calendar.month_abbr).index(m):02}", freq="M")
             for y, m in zip(years, months)]
    assert dates == list(pd.period_range(dates[0], periods=9, freq="M"))
    credit = [int(re.search(r"[0-9]{2,3},[0-9]{3}", clean(v))[0].replace(",", "")) for v in values]
    return pd.DataFrame(dict(month=dates, bulletin=ym, nyse_credit_usd_mn=credit, source=url))


def main():
    attribution = clean(html.fromstring(fetch("us_suppl_sources.html", ATTR).read_bytes()))
    assert "margin credit at broker-dealers" in attribution and "NYSE Technologies Market Data" in attribution
    assert "July 17, 2014" in attribution
    # Verify the two surviving statistical supplements linked on the 1996 index.
    arc = fetch("fin_1996_96index.htm", FED+"bulletin/1996/96index.htm")
    assert {a for a in html.fromstring(arc.read_bytes()).xpath("//a/@href")
            if a.endswith("p2.pdf")} == {"1196p2.pdf", "1296p2.pdf"}
    clock = ["200401", "200408", "200504", "200512", "200607", "200702", "200709", "200804", "200812"]
    with ThreadPoolExecutor(3) as pool:
        df = pd.concat(pool.map(observations, clock), ignore_index=True)
    # Keep the latest vintage in this selection and indicate revisions in repeated months.
    by_month = df.groupby("month")
    frame = by_month.last()
    frame["vintages_checked"] = by_month.size()
    frame["distinct_values"] = by_month.nyse_credit_usd_mn.nunique()
    frame.index = frame.index.astype(str)
    spent = pd.read_csv(C / "t03_inputs.csv", index_col="month")
    frame["finra_debit_usd_mn"] = spent.debit_usd_mn
    frame["gap_usd_mn"] = frame.nyse_credit_usd_mn - frame.finra_debit_usd_mn
    frame["gap_pct_of_finra"] = 100 * frame.gap_usd_mn / frame.finra_debit_usd_mn
    frame["nyse_over_m2_revised_pct"] = frame.nyse_credit_usd_mn / (10*spent.m2_revised_usd_bn)
    assert frame.index.tolist() == pd.period_range("2003-02", "2008-10", freq="M").astype(str).tolist()
    assert frame.finra_debit_usd_mn.notna().all()
    assert frame.at["2008-10", "nyse_credit_usd_mn"] == 233350
    frame.to_csv(C / "credit_overlap.csv", float_format="%.8g")
    sources = [json.loads((CACHE / (name+".meta")).read_text()) for name in sorted(READ)
               if name.startswith(("us_suppl", "fin_1996", "t03_compare_"))]
    pd.DataFrame(sources).to_csv(C / "credit_overlap_sources.csv", index=False)
    print("Overlap", len(frame), "exact matches", (frame.gap_usd_mn == 0).sum(),
          "revised", (frame.distinct_values > 1).sum())
    print(frame.gap_pct_of_finra.describe())
    print(frame[['nyse_credit_usd_mn', 'finra_debit_usd_mn', 'gap_pct_of_finra']].iloc[[0,-1]])


if __name__ == "__main__":
    main()
