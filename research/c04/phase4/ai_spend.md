# AI infrastructure spending and financing

**2026Q3 reporting window.** Four infrastructure buyers spent **\$615.4bn** on property and equipment in cash over the twelve months to 2026-09-30, +86.6% year on year. Operating cash flow changed +26.1%. Cash left after purchases moved from \$207.0bn to **\$61.5bn**. Cash purchases exceeded operating cash flow at AMZN.

This measures the global businesses of four large US buyers of computing infrastructure. Cash purchases also fund warehouses, offices and other activities. The filings do not isolate a common AI-only numerator.

## Funding and concentration

USD billions. The last two columns show cash capex as a share of sales and of operating cash flow.

| Buyer | Cash capex | YoY | Operating cash | Cash left | Net debt raised¹ | Sales % | OCF % |
|---|---:|---:|---:|---:|---:|---:|---:|
| AMZN | 215.2 | +79% | 168.3 | -46.9 | +126.2 | 27.0 | 127.9 |
| GOOGL | 159.8 | +105% | 179.6 | +19.7 | +96.6 | 33.9 | 89.0 |
| META | 104.4 | +66% | 133.1 | +28.6 | +54.8 | 43.2 | 78.5 |
| MSFT | 135.9 | +97% | 195.9 | +60.0 | -7.8 | 39.2 | 69.4 |
| FOUR | 615.4 | +87% | 676.8 | +61.5 | +269.7 | 33.1 | 90.9 |

One year earlier the two ratios were 21.1% and 61.4%. AMZN and GOOGL accounted for 60.9% of spending. AMZN alone supplied 33.3% of the dollar increase.

¹ Reported cash borrowing less repayments moved from \$7.1bn to \$269.7bn. Net financing cash flow, including buybacks, dividends and equity, moved from −\$167.3bn to \$217.4bn. These are company-wide cash flows. The statements do not assign proceeds to specific projects. [Alphabet](https://www.sec.gov/Archives/edgar/data/1652044/000165204426000084/goog-20260930.htm) raised \$42.9bn from common stock and \$19.1bn from mandatory convertibles in the nine months through 2026-09-30.

Uncommenced lease payments across the four went from \$282.0bn to **\$1,015.8bn**. This gross sum spans multiple years, includes infrastructure beyond AI and can include contingent commitments. The [issuer breakdown](ai_inputs/ai_lease_commitments.csv) keeps those obligations separate from current spending and recognized debt.

After quarter end, [Meta](https://www.sec.gov/Archives/edgar/data/1326801/000119312526438017/d183592d8k.htm) closed a mandatory convertible preferred issue on 2026-10-29 with \$12.5bn of base liquidation preference before any overallotment. A separate forward covered 40m shares initially and supplied no initial cash to Meta.

## Domestic scale

The [Census construction survey](https://www.census.gov/construction/c30/pdf/privsa.pdf) reports private US data centers at a \$89.3bn annual rate in 2026Q3, **0.27%** of matching [BEA nominal GDP](https://fred.stlouisfed.org/data/GDP). 2026-10 was +93.9% year on year. This domestic measure includes other builders and focuses on construction. It excludes most movable servers and accelerator purchases.

Global cash purchases by these four businesses alone were equivalent in size to 1.91% of trailing US GDP versus 1.08% previously. Their overseas spending makes that ratio unsuitable as a US GDP contribution. The two measures overlap.

## Earnings, valuation and index concentration

Price changes run from 2025-09-30 to 2026-09-30 for the reporting interval. Equity value / trailing GAAP net income uses the 2026-12-14 US close.

| Buyer | Sales YoY | Operating profit YoY | Net income YoY | Price | Equity / net |
|---|---:|---:|---:|---:|---:|
| AMZN | +15.4% | +37.0% | +76.2% | +13.5% | 20.3× |
| GOOGL | +22.2% | +26.5% | +89.7% | +41.5% | 13.8× |
| META | +27.5% | -3.1% | +28.6% | -1.3% | 22.4× |
| MSFT | +17.9% | +20.0% | +36.0% | -1.0% | 22.3× |

Group operating profit changed +20.5% against +61.6% for net income. The four traded at a combined 18.5× trailing net income on the closing-price snapshot.

**Why the multiples need care.** In the nine months to 2026-09-30, [Amazon](https://www.sec.gov/Archives/edgar/data/1018724/000101872426000040/amzn-20260930.htm) reported \$62.9bn in upward adjustments to private investments. [Alphabet](https://www.sec.gov/Archives/edgar/data/1652044/000165204426000084/goog-20260930.htm) recorded \$116.3bn of net unrealized gains on non-marketable equities. Both enter pre-tax earnings. [Meta’s](https://www.sec.gov/Archives/edgar/data/1326801/000162828026066773/meta-20260930.htm) nine-month tax provision fell from \$22.9bn to \$1.0bn. The [filing lines](ai_inputs/ai_valuation_context.csv) show why the operating comparison matters.

The four buyers’ combined weight in SPY moved from 17.75% to 17.42%. Holding their starting weights fixed, they contributed **+2.31 percentage points** of the fund’s +15.71% total return over the reporting interval. [NVIDIA](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/nvda-20261025.htm) added +1.81 points separately.

From 2026-09-30 to 2026-12-14, SPY returned -8.55%. Using the new opening weights, the four buyers contributed -2.35 points and NVIDIA -3.84 points.

NVIDIA is a supplier and sits outside the buyer totals. Its fiscal trailing year to 2026-10-25 saw sales +93.3%, operating profit +117.1% and net income +128.1% year on year. Equity value / net income was 13.1×. Adding supplier revenue to buyer capex would count some of the same investment twice.

## Scope and source trail

- **Information cutoff** 2026-12-14T23:53:42+00:00. Each statement and its SEC filing date appear in [the public-source ledger](ai_inputs/ai_public_sources.csv). The latest reported fiscal year plus year-to-date less the prior comparable period gives each rolling year. Microsoft closes its fiscal year in June. The other buyers close in December.
- **Cash capex** uses gross additions or purchases of property and equipment before sales or incentives. It excludes finance-lease additions and principal repayments. A company’s own free cash flow or headline capex can therefore differ. Net debt issuance includes Amazon’s combined short-term debt and other line. It excludes lease principal as a separate add-on.
- **Valuation** uses closing prices and the latest quarterly filing’s common share counts. Alphabet Class C uses GOOG. Unquoted Class B uses the Class A price for Alphabet and Meta. Subsequent share changes and preferred conversions are excluded. Net income includes non-operating items. NVIDIA discloses rounded cover counts.
- **Concentration** uses SPY [opening](https://www.sec.gov/Archives/edgar/data/884394/000119312525297563/d18808dn30d.htm) and [closing](https://www.sec.gov/Archives/edgar/data/884394/000119312526480231/d149828dn30d.htm) annual reports. Starting weights times adjusted security returns approximate contribution. Rebalancing and tracking differences remain. Both listed Alphabet classes count once each. The filed holdings and their market values cross-check opening and closing prices within 20 bp. See [security returns](ai_equity_contribution.csv).
- **GDP basis** uses the mean of four nominal quarterly annual rates. The domestic calculation takes the average of three monthly annual rates divided by the matching quarterly annual rate.
- **Units** in the CSVs are USD millions for statement amounts, millions for issuer share counts and USD for the fund holdings. Returns are percentages and contributions are percentage points. Blank fields indicate unavailable or inapplicable comparisons.
- **Rebuild** using [ai_spend.py](../code/ai_spend.py). The published input receipts keep selected statement amounts, filing URLs and extraction digests. Raw SEC text and market histories stay outside Git. The market refresh uses the same filings until the statement inputs are renewed. From the repository root, change the cutoff for a new market snapshot.

```bash
python research/c04/code/ai_spend.py --inputs research/c04/phase4/ai_inputs --cutoff 2026-12-14T23:53:42+00:00 --raw ../c04-private/ai_spend --output ../c04-private/ai_report --fetch
```

[Financial bridge](ai_ttm.csv) · [Supplier](ai_supplier.csv) · [Market source ledger](ai_market_sources.csv) · [Statement inputs](ai_inputs/ai_filing_flows.csv)
