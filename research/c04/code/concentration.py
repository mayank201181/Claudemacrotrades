"""Build the independent historical breadth exhibit from cited public results.

Inputs are transcriptions of reported aggregates, not ticker-level reconstructions.
Use the table locators to check dates, rounding and each denominator. No portfolio
simulation, event selection from returns or present-day index membership is used.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


OUT = Path(__file__).resolve().parents[1] / "phase4"


def observations():
    rows = []

    def add(episode, period, universe, concentration, breadth, formula, caveat, source, locator, url):
        assert url.startswith("https://") and all((episode, period, universe, concentration, breadth))
        rows.append(dict(episode=episode, period=period, universe=universe,
                         concentration=concentration, breadth=breadth, formula=formula,
                         caveat=caveat, source=source, locator=locator, url=url))

    # Campbell and Turner. Figure 5's text gives rounded daily peaks. Do not
    # compare them with the distinct weekly index in the companion study.
    base, include, exclude, established = 1000, 2017, 1722, 1670
    gain = lambda end: (end / base - 1) * 100
    add("Railways", "1843-01-01 to 1845-08-09", "British and Irish railway shares",
        f"Peak gain {gain(include):.1f}% including first-day gains and {gain(exclude):.1f}% "
        f"excluding them. Difference {gain(include) - gain(exclude):.1f} pp.",
        f"Established lines alone peaked one day earlier at +{gain(established):.1f}%.",
        f"100 × (peak / {base} − 1). Reported daily peaks {include}, {exclude}, {established}.",
        "A comparison of subscription access. First-day gains went to initial subscribers. "
        "No firm-level share of index return can be inferred.",
        "Campbell and Turner, The Greatest Bubble in History",
        "Figure 5 and accompanying text, New railways and first-day returns",
        "https://mpra.ub.uni-muenchen.de/21820/1/MPRA_paper_21820.pdf")
    add("Electrical, auto and radio", "1929 to 1932", "US common stocks, month-end indices",
        "Dow peaked in August 1929 and Cowles in September. Equal-weight NYSE peaked in February.",
        "Peak-to-trough losses were 82.2% for the Dow, 84.9% for Cowles and 89.6% for equal weight.",
        "White reports fractional drops of 0.822, 0.849 and 0.896. Multiply by 100.",
        "Peaks and troughs differ. Equal weight bottomed in May 1932, the others in June. "
        "This shows timing across universes. It cannot apportion gains to RCA or GM.",
        "Eugene N. White, Bubbles and Busts, NBER Working Paper 12138",
        "Table 1 and preceding description of Fisher’s equally weighted index",
        "https://www.nber.org/system/files/working_papers/w12138/w12138.pdf")
    cap, equal = 21.05, 11.88
    add("Telecom and dotcom", "1999", "S&P 500, total returns",
        "Seven stocks supplied 50% of total return. Technology supplied about 70%.",
        f"Cap weight +{cap:.2f}% versus equal weight +{equal:.2f}%, a {cap - equal:.2f} pp gap.",
        "The manager reports each contribution. Gap equals cap-weight return less equal-weight return.",
        "The seven were Microsoft, Cisco, GE, Wal-Mart, Oracle, Nortel and Qualcomm. "
        "Sage reports 42 index changes. The sector and seven-stock groups overlap.",
        "Sage Life Investment Trust, 1999 annual report, Form N-30D",
        "S&P 500 Equity Index Fund, Investment Highlights 1999",
        "https://www.sec.gov/Archives/edgar/data/1054187/000103605000000289/0001036050-00-000289.txt")
    add("Telecom and dotcom", "1999", "S&P 500, market value and prices",
        "Five largest market-value gainers accounted for about 42% of the aggregate increase. "
        "The top 100 accounted for 139%.",
        "More than half the constituent prices fell.",
        "Group market-value change divided by net change for the full index universe.",
        "Losses elsewhere allow contributions above 100%. Capitalization changes include changes "
        "in shares outstanding and differ from total-return contributions.",
        "Richard W. Kopcke, Has the Stock Market Become Too Narrow? Federal Reserve Bank of Boston",
        "Figures 1 and 2a and accompanying text",
        "https://www.bostonfed.org/-/media/Documents/neer/neer600c.pdf")
    contributions = [5.28, 4.09, 2.69, 2.68, 2.49]
    add("China investment", "2007", "CSI 300, annual index report",
        f"Top five stocks supplied {sum(contributions):.2f}% of the gain, led by CITIC Securities "
        f"at {contributions[0]:.2f}%. Materials supplied 21.62% and industrials 17.90%.",
        "The report shows every sample stock rising as the index gained 161.55%.",
        "Sum reported contribution shares of CITIC Securities, Sinopec, Shanghai Pudong "
        "Development Bank, China CSSC and Datang Power.",
        "This predates the stimulus programme. Constituents changed during the year, including "
        "58 regular replacements. Do not infer breadth for a fixed initial basket.",
        "Shanghai Securities News, CSI 300 annual operating report",
        "沪深300指数2007年运行分析报告, 行业表现及贡献度 and 个股表现及其贡献度",
        "https://paper.cnstock.com/images/2008-01/11/1199988554148932658811035374.pdf")
    # Use absolute points of the reported gain or loss for the shares. Neither
    # complements a decline count into an advance count nor assumes no flat names.
    for month, move, index, financial, names, declines, url in (
        ("2009-07", 17.94, 568.15, 208.92, 107.78, 11,
         "https://paper.cnstock.com/html/2009-08/06/content_71195898.htm"),
        ("2009-08", -24.22, -904.35, -454.85, -177.86, 285,
         "https://paper.cnstock.com/html/2009-09/04/content_71408719.htm"),
    ):
        add("China investment", month, "CSI 300, monthly price change",
            f"Top five contributors accounted for {100 * names / index:.2f}% of the move. "
            f"Financials and real estate accounted for {100 * financial / index:.2f}%.",
            f"Index {move:+.2f}%. {declines} of 300 stocks fell ({100 * declines / 300:.2f}%).",
            f"100 × contributor points / index points. Top five {names:+.2f}, "
            f"financials and real estate {financial:+.2f}, index {index:+.2f}.",
            "Ranks are specific to the month. The groups overlap. These two months were selected "
            "to illustrate a reversal and carry no estimated frequency.",
            "Pan Shengtao, Shanghai Securities News, reporting the joint CSI monthly review",
            "Sector attribution and individual constituent performance paragraphs", url)
    add("Shale", "2014", "Vanguard 500 Index Fund",
        "Technology, health care and financials contributed more than nine percentage points "
        "of fund return.",
        "Nine of ten sectors gained. Energy alone declined. Investor Shares returned 13.51% "
        "and the S&P 500 returned 13.69%.",
        "Fund manager’s aggregate contribution in percentage points, reported as a lower bound.",
        "This is a broad index fund and includes businesses outside US shale.",
        "Vanguard 500 Index Fund, 2014 annual report, Form N-CSR",
        "Strong returns from several sectors boosted performance and average annual total returns",
        "https://www.sec.gov/Archives/edgar/data/36405/000093247115005659/index_final.htm")
    cap, equal = -38.37, -49.22
    add("Shale", "2014-06 to 2015-12", "S&P 500 Energy sector",
        "At year-end 2015 five names carried 59.4% of sector weight. Exxon alone carried 27.9%.",
        f"Monthly price drawdowns were {cap:.2f}% cap-weighted and {equal:.2f}% equal-weighted. "
        f"Equal weight lost {cap - equal:.2f} pp more.",
        "Subtract equal-weight peak-to-trough price return from the cap-weight equivalent.",
        "The sector had 40 companies in December 2015. End weights do not measure return "
        "contributions. Price drawdowns exclude dividends and can use different endpoints.",
        "S&P Dow Jones Indices, S&P 500 Sectors, Equal Weight and Cap Weight Indices",
        "Exhibits 4 and 14, Energy discussion preceding Exhibit 15",
        "https://www.spglobal.com/spdji/en/documents/education/"
        "practice-essentials-sp-500-sectors-equal-weight-and-cap-weight-indices.pdf")
    assert len({(row["period"], row["universe"]) for row in rows}) == len(rows)
    return rows


def build(target: Path = OUT):
    target = Path(target)
    target.mkdir(exist_ok=True, parents=True)
    rows = observations()
    with (target / "concentration.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    pieces = [
        "# Who drove the index?",
        "",
        "Concentration and breadth can move independently. The table pairs reported contributions or "
        "weights with the available evidence on participation. Each row uses its own historical universe. "
        "The [source table](concentration.csv) gives the inputs, calculations and limits.",
        "",
        "| Episode | Concentration or timing | Participation |",
        "|---|---|---|",
    ]
    for row in rows:
        pieces.append(f"| [{row['episode']} · {row['period']}]({row['url']})<br>{row['universe']} | "
                      f"{row['concentration']} | {row['breadth']} |")
    pieces.extend(["", "Percentage points are denoted by pp. Equal-weight comparisons reflect "
                   "differences in weights and sometimes in membership. The case studies cannot establish "
                   "a trading signal or a common concentration threshold.", ""])
    (target / "concentration.md").write_text("\n".join(pieces), encoding="utf-8")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=OUT)
    print(len(build(**vars(parser.parse_args()))), "historical observations")
