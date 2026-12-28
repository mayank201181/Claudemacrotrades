"""C10 source register, checked against public text before the intervention fits.

Run with Python 3.10+. The default rebuild is deterministic and works offline.
`--check` additionally probes the original URLs on the cloud's domain allowlist.
The register records what was read at research time, not current network access.
Short source fragments preserve the accessible text with whitespace normalized.
Exa web fetch supplied the indexed text including pages outside the HTTP allowlist.
No intervention labels, date keys or spot quotes are sourced from this review.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
# Main links checked directly in addition to Exa, as of the research cutoff.
HTTP_HOSTS = {'www.bis.org', 'www.mof.go.jp', 'www.nber.org', 'papers.ssrn.com'}
# Indexed text retrieved with Exa web_fetch_exa, 17 Dec 2026 UTC.
# Each tuple contains main URL, corroborating text URL, main URL excerpt.
SOURCES = [
    ("https://www.nber.org/papers/w8914",
     "https://www.nber.org/system/files/working_papers/w8914/w8914.pdf",
     "prompted by rapid changes in the yen/dollar rate and the deviation from the long-run mean"),
    ("https://onlinelibrary.wiley.com/doi/10.1016/j.rfe.2003.09.004",
     "",
     "drifted away from an “implicit target exchange rate.”"),
    ("https://papers.ssrn.com/sol3/papers.cfm?abstract_id=309930",
     "https://ideas.repec.org/a/eee/quaeco/v45y2005i4-5p680-698.html",
     "a short-term and a long-term exchange rate target"),
    ("https://people.ucsc.edu/~hutch/JIMF2006.pdf",
     "",
     "non-parametric sign test and matched-sample test"),
    ("https://onlinelibrary.wiley.com/doi/10.1002/ijfe.336",
     "",
     "whether some conventionally made assertions are a myth or a fact"),
    ("https://t-ito.jp/wp-content/uploads/2023/02/BOTFinal2007May.pdf",
     "",
     "frequent and massive intervention occurred between January 2003 and March 2004"),
    ("https://www.nber.org/papers/w10456",
     "https://www.nber.org/system/files/working_papers/w10456/w10456.pdf",
     "The regime change from frequent, small-size intervention before June 1995 and infrequent, large-size intervention after June 1995"),
    ("https://doi.org/10.1016/j.jbankfin.2008.10.005",
     "https://researchportal.unamur.be/en/publications/intervention-policy-of-the-boj-a-unified-approach/",
     "tended to favour secrecy when its credibility was low"),
    ("https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1549486",
     "",
     "covert operations were able to reduce the Yen/USD return volatility"),
    ("https://onlinelibrary.wiley.com/doi/10.1111/j.1538-4616.2012.00542.x",
     "https://www.imes.boj.or.jp/research/papers/english/09-E-06.pdf",
     "Central banks react even to intraday changes in the exchange rate"),
    ("https://www.bis.org/publications/markets-swayed-inflation-and-growth-prospects_0.pdf",
     "",
     "In parallel, the yen depreciated, prompting foreign exchange (FX) interventions."),
    ("https://www.elibrary.imf.org/view/journals/002/2023/127/article-A001-en.xml",
     "",
     "it didn’t target any exchange rate level"),
    ("https://www.elibrary.imf.org/downloadpdf/view/journals/002/2024/118/002.2024.issue-118-en.pdf",
     "",
     "refrained from any intervention although they strengthened verbal warnings"),
    ("https://www.bis.org/publications/bulletin-90-market-turbulence-and-carry-trade-unwind-august-2024.pdf",
     "https://www.bis.org/publications/qr-202409/carry-off-carry-on",
     "altering the incentives for many leveraged speculators"),
    ("https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4930726",
     "",
     "Although it may not be the effect of yen-buying intervention alone"),
    ("https://www.imf.org/-/media/files/publications/cr/2025/english/1jpnea2025001-print-pdf.pdf",
     "",
     "The volatility of the yen in 2024 was an outlier relative to other currencies"),
    ("https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5178761",
     "",
     "target a long-run exchange rate level, while daily volatility plays no significant role"),
    ("https://doi.org/10.1016/j.iref.2026.105311",
     "",
     "market response to official information release, independent of the initial intervention order flow"),
    ("https://www.newyorkfed.org/medialibrary/media/newsevents/news/markets/2026/q2-2026-fx-quarterly-report.pdf",
     "",
     "this move more than fully retraced over the rest of the quarter"),
    ("https://www.mof.go.jp/english/public_relations/statement/others/20260803073000.html",
     "",
     "countered excessive volatility and disorderly movements in the Japanese yen in recent months"),
    ("https://www.newyorkfed.org/medialibrary/media/newsevents/news/markets/2026/q3-2026-fx-quarterly-report.pdf",
     "",
     "while acting as fiscal agent for the U.S. Treasury"),
    ("https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7031618",
     "https://www.jsmeweb.org/ja/annual/prog26f/program/abstract/M3-26f-esakataro-paper.pdf",
     "sustained its impact for more than 10 business days"),
    ("https://www.iima.or.jp/docs/newsletter/2026/nl2026.29.pdf",
     "",
     "より少し手前の水準で早めの為替介入"),
    ("https://www.iima.or.jp/docs/newsletter/2026/nl2026.43.pdf",
     "",
     "特別大きな効果は確認されていない"),
    ("https://www.dir.co.jp/report/research/economics/japan/20260914_026062.pdf",
     "",
     "比較的速いペースで円安が進む中で"),
    ("https://www.nli-research.co.jp/files/topics/85488_ext_18_0.pdf?site=nli",
     "",
     "水準防衛色が強い"),
]

FPS = "Michael Frenkel, Christian Pierdzioch, Georg Stadtmann"
EF = "Taro Esaka, Takao Fujii"
IMF = "IMF Asia and Pacific Department"
NYFED = "Federal Reserve Bank of New York"
NOTES = [
    ("Is Foreign Exchange Intervention Effective? The Japanese Experiences in the 1990s",
     "Takatoshi Ito", 2003, "Japan, Apr 1991–Mar 2001",
     "Daily intervention regressions, by direction and regime",
     "Action followed fast moves and deviations from a long-run mean. Predictability fell in the second half. First retrospective release was in July 2001.",
     "Both mechanisms have precedent. The prior New York close is a proxy for pre-trade spot.",
     "NBER 8914 abstract and indexed PDF, 2002 version of 2003 chapter. Direct PDF HTTP 403", "Abstract, introduction and §2 before Table 2"),
    ("On the determinants of “small” and “large” foreign exchange market interventions: The case of the Japanese interventions in the 1990s",
     FPS, 2004, "Japan, 1991–2001",
     "Reaction function distinguishing large and small operations",
     "Large operations were associated with drift away from an implicit exchange-rate target.",
     "The dependent variable includes size. A threshold in the probability of a first purchase remains untested.",
     "Wiley abstract only, online 2003, issue 2004", "Review of Financial Economics 13(3), abstract"),
    ("Japanese and U.S. interventions in the yen/U.S. dollar market: estimating the monetary authorities’ reaction functions",
     FPS, 2005, "Japan and US, 1991–2001 in working paper",
     "Comparison of Japanese and US reaction functions",
     "The working paper links Japanese action to deviations from short- and long-run targets. US action was occasional.",
     "Different horizons matter. Their targets differ from a rolling maximum of past triggers.",
     "SSRN 309930 working-paper abstract, 2005 RePEc journal record only. Final full text unavailable",
     "Working paper under earlier Bank of Japan and Federal Reserve title, abstract"),
    ("Effectiveness of official daily foreign exchange market intervention operations in Japan",
     "Rasmus Fatum, Michael Hutchison", 2006, "Japan and US, Apr 1991–Dec 2000",
     "Clustered event study, sign and matched-sample tests, baseline five quiet days",
     "Effects lasted at short horizons, including in checks for simultaneous rate changes and secrecy.",
     "Studies returns conditional on trading. The quiet-period choice changes effective sample size.",
     "Author PDF, selected sections", "Abstract and sections on data and event definition"),
    ("Myths and reality of foreign exchange interventions: an application to Japan",
     "Takatoshi Ito", 2007, "Japan, dates unspecified in abstract",
     "Review of claims about intervention and empirical evidence",
     "The accessible abstract states the remit but gives no numerical finding.",
     "No trigger inference assigned from this abstract. See the separate Ito and Yabu paper.",
     "Wiley abstract only. Full text unavailable", "International Journal of Finance & Economics, abstract"),
    ("The Role of Exchange Rate in Inflation Targeting", "Takatoshi Ito", 2007,
     "Asian inflation targeting, Japanese intervention history 1991–2004",
     "Comparative policy review",
     "Japan moved from frequent action to sporadic action in the mid-1990s and back to frequent large operations in 2003–04.",
     "A pooled trigger can be unstable across regimes and directions.",
     "Author PDF, selected sections", "May 2007 conference version, Japanese policy discussion"),
    ("What prompts Japan to intervene in the Forex market? A new approach to a reaction function",
     "Takatoshi Ito, Tomoyoshi Yabu", 2007, "Japan, Apr 1991–Dec 2002",
     "Friction model and ordered probit split at June 1995",
     "Prior-day changes, deviation from a one-year moving average and recent operations mattered. Medium-term trend evidence weakened in the later regime.",
     "Daily movement dominated the later regime. Speed over five sessions is a separate hypothesis.",
     "NBER 10456 publication record and indexed PDF, 2004 working paper for 2007 article. Direct PDF HTTP 403",
     "Discussion of Table 3, ordered probit estimates"),
    ("Intervention policy of the BoJ: A unified approach",
     "Michel Beine, Oscar Bernal, Jean-Yves Gnabo, Christelle Lecourt", 2009,
     "Japan, Apr 1991–Sep 2004",
     "Nested logit, official trades matched to newswire evidence of detection",
     "Deviations from fundamentals mattered. Secrecy was more likely under weak credibility.",
     "An ex-post operation can be absent from contemporaneous reporting. Test lagged availability.",
     "DOI abstract and indexed working-paper text, university record for issue year",
     "Abstract and sections on official data and public versus secret intervention"),
    ("Secrecy of Bank of Japan’s Yen Intervention: Evidence of Efficacy from Intra-Daily Data",
     "Suk-Joong Kim, Ahn Tu Le", 2010, "Japan, May 1991–Mar 2004",
     "Intraday returns and volatility across three time blocks by detection",
     "Public operations drove most directional evidence. Covert operations reduced volatility, with substantial heterogeneity by detection.",
     "A quiet news tape can miss actual trades. Estimates concern effectiveness.",
     "SSRN author abstract", "Journal of the Japanese and International Economies 24, abstract"),
    ("A New Method for Identifying the Effects of Foreign Exchange Interventions",
     "Chih-Nan Chen, Tsutomu Watanabe, Tomoyoshi Yabu", 2012,
     "Japan, Apr 1991–Dec 2002 in IMES version",
     "Bayesian data augmentation of hourly operations conditional on daily totals",
     "Daily aggregation understates estimated impact when the authorities also react within the day.",
     "Intraday endogeneity is central. The paper studies latent timing, while Kim and Le and Beine et al. address secrecy directly.",
     "Wiley abstract and IMES Discussion Paper 2009-E-6 PDF",
     "Published abstract and working paper equations 6–7 and footnote 10"),
    ("Markets swayed by inflation and growth prospects", "Bank for International Settlements",
     2022, "Global markets, Sep–Nov 2022",
     "Quarterly Review market commentary",
     "Yen depreciation and intervention coincided with growing market pressure on the BoJ yield cap.",
     "Rates supplied the backdrop. The narrative identifies no mechanical level or pace rule.",
     "BIS PDF", "December 2022 Quarterly Review, discussion of Graph 3.B"),
    ("Japan: 2023 Article IV Consultation, Staff Report, Country Report 23/127",
     IMF, 2023, "Japan, 2022 operations",
     "Staff assessment and authorities’ account",
     "Japan attributed intervention to rapid one-sided depreciation and speculative activity, and denied targeting an exchange-rate level.",
     "Stated rationale favours pace. A revealed level effect can still coexist with that rationale.",
     "IMF eLibrary report text", "Staff report paragraphs 10 and 35"),
    ("Japan: 2024 Article IV Consultation, Staff Report, Country Report 24/118",
     IMF, 2024, "Japan, 2022 to Mar 2024",
     "Policy chronology and exchange-rate analysis",
     "Renewed verbal warnings in late 2023 and early 2024 coincided with a weak yen without immediate operations.",
     "Warnings at repeated levels can generate false alarms. This report predates the spring 2024 intervention.",
     "IMF eLibrary PDF, selected sections", "Staff report paragraph 10"),
    ("The market turbulence and carry trade unwind of August 2024",
     "Matteo Aquilina, Marco Lombardi, Andreas Schrimpf, Vladyslav Sushko", 2024,
     "Global markets and yen, Jul–Aug 2024",
     "BIS Bulletin and Quarterly Review market reconstruction",
     "Intervention reports changed carry incentives before a hawkish BoJ surprise and wider deleveraging.",
     "Subsequent yen gains can reflect position unwinds and rate repricing. Timing alone cannot identify intervention impact.",
     "BIS Bulletin 90 PDF and September Quarterly Review text",
     "Bulletin discussion of July precursors and Quarterly Review discussion before Box C"),
    ("The Effectiveness of Japanese FX Intervention in 2024", EF, 2024,
     "Japan, 2022 and 2024",
     "Synthetic controls for yen-buying episodes",
     "Estimated persistence differed across episodes. The authors flag additional drivers of the summer 2024 move.",
     "Persistence runs from the end of operations and cannot be read as trigger odds.",
     "SSRN author abstract, revised Jan 2025", "SSRN 4930726, abstract"),
    ("Japan: 2025 Article IV Consultation, Staff Report, Country Report 25/82",
     IMF, 2025, "Japan, Apr–May and Jul 2024",
     "Staff case review of yen dynamics and carry unwinds",
     "Yen gains followed both rounds. The report also cites US labour news, the BoJ hike and carry positioning.",
     "High volatility coincided with action. Causal attribution of follow-through is weak.",
     "IMF PDF, selected sections", "Staff report paragraph 11 and Box 1"),
    ("Against the Wind or with It? The Intraday and Daily Dynamics of Yen Interventions",
     "Opale Guyot, Heather Montgomery", 2025, "Japan, 2008–24",
     "Daily and 15-minute reaction functions",
     "Daily estimates favour leaning against the wind and a long-run target. Intraday estimates link action to volatility and trading volume.",
     "A weak daily volatility coefficient can coexist with a fast intraday trigger.",
     "SSRN working-paper abstract", "SSRN 5178761, abstract"),
    ("Market response to foreign exchange intervention information release: Evidence from Japan's return to active intervention",
     "Zhenkun Lu, Genki Urushidani, Keigo Kameda", 2026, "Japan, 2022–24 intraday data, operations from Sep 2022",
     "Intraday comparisons around BoJ settlement information versus control days",
     "Delayed balance information was associated with yen appreciation and lower subsequent volatility.",
     "Information about past trades can move spot before quarterly confirmation. No pre-trade rule identified.",
     "DOI abstract and indexed paper text", "Abstract and introduction on settlement disclosure"),
    ("Treasury and Federal Reserve Foreign Exchange Operations, April–June 2026",
     NYFED, 2026, "Japan and US, Q2 2026",
     "Official quarterly market account",
     "The initial yen gain more than retraced over the quarter as rate differentials widened and short positions grew.",
     "A historically weak yen coexisted with adverse carry. The report supplies no fixed trigger.",
     "New York Fed PDF", "Yen section and discussion between Charts 5 and 6"),
    ("Statement by Ms. KATAYAMA Satsuki, Minister of Finance, Japan",
     "Ministry of Finance, Japan", 2026, "Jul 2026 coordinated purchase",
     "Official explanation of the joint operation",
     "Japan confirmed coordination with the US Treasury and left further joint action open.",
     "The ministry cited excessive volatility and disorder over recent months, a longer window than a weekly speed rule.",
     "MoF statement text", "Statement dated 3 Aug 2026, paragraphs 1–3"),
    ("Treasury and Federal Reserve Foreign Exchange Operations, July–September 2026",
     NYFED, 2026, "Japan and US, Q3 2026",
     "Official transaction report and market account",
     "The New York Fed bought yen against euros as US Treasury agent. The Federal Reserve did not intervene for its own account.",
     "Rate checks, coordinated action, short covering and later BoJ repricing complicate a pure price-level story.",
     "New York Fed PDF", "Opening summary and yen section, pp. 5–6"),
    ("Japanese FX Interventions in 2026", EF, 2026,
     "Japan, Apr–May and Jul–Aug 2026",
     "Synthetic controls, persistence after the last day of operations",
     "The revised abstract reports five business days of effect after unilateral spring action and more than ten after the coordinated summer episode.",
     "Persistence and entry probability are distinct. The earlier conference version covers spring only.",
     "SSRN abstract revised 19 Nov 2026 and June conference PDF. Revised full paper unavailable",
     "SSRN 7031618, revised abstract and original conference abstract"),
    ("本邦通貨当局による円買い為替介入再開の背景を考える [Why Japan resumed buying yen]",
     "Masashi Hashimoto, Institute for International Monetary Affairs", 2026,
     "Apr–May 2026 compared with 2022–24",
     "Contemporaneous market case study before quarterly confirmation",
     "The author argues that policymakers acted pre-emptively below the prior extreme amid oil and inflation risks.",
     "A near-high interpretation, based on a previous market high. Distinct from a previous intervention close.",
     "IIMA report in Japanese", "11 May 2026, summary and §2(1)–(2)"),
    ("28年ぶりの日米円買い協調介入の背景と影響 [Japan–US joint yen buying after 28 years]",
     "Masashi Hashimoto, Institute for International Monetary Affairs", 2026,
     "Late Jul–early Aug 2026 and earlier coordinated operations",
     "Comparison of maximum moves and longer-term policy shifts",
     "The initial maximum move looked ordinary against earlier yen-buying rounds despite coordination.",
     "Peak impact and duration are different measures. Subsequent policy changes can drive reversals.",
     "IIMA report in Japanese, before the Q3 daily release", "12 Aug 2026, summary and §§1–2"),
    ("日米協調介入は円安の是正にどこまで効果を発揮したのか？ [How far did coordinated action correct yen weakness?]",
     "秋元 虹輝, Daiwa Institute of Research", 2026,
     "Japan, 2022 through summer 2026, five-business-day grouping",
     "Generalised synthetic control and segmented regression of the exchange-rate gap",
     "Immediate dislocations often narrowed, but durable changes were uncommon. Late July bought time.",
     "Both weak levels and recent pace were present in the selected cases. No unconditional trigger probabilities.",
     "Daiwa report in Japanese. At publication, summer daily dates partly relied on press reports",
     "14 Sep 2026, pp. 2–6, Exhibits 1–3"),
    ("為替介入再開後、既に連発か～今回介入の特徴と今後の見通し [Repeated action after the resumption of intervention?]",
     "上野 剛志, NLI Research Institute", 2026,
     "Spring 2026 compared with 2022 and 2024",
     "Contemporaneous comparison of pre-event movements and the government’s stated rationale",
     "The author highlights limited pre-event movement and argues that level defence figured more heavily than in earlier rounds.",
     "Direct support for testing slow approaches to previous extremes. A qualitative assessment predating the daily release.",
     "NLI report in Japanese", "8 May 2026, summary point 2 and §1 on level defence"),
]

FIELDS = (
    'title', 'authors', 'year', 'URL', 'sample', 'method', 'headline_result',
    'level_vs_speed_triggers', 'access', 'locator', 'source_excerpt',
    'companion_URL', 'checked_utc_date', 'retrieval',
)


def records():
    for source, note in zip(SOURCES, NOTES, strict=True):
        url, companion, extract = source
        title, authors, year, *review = note
        values = (
            title, authors, year, url, *review, extract, companion, '2026-12-17',
            'Exa indexed text and Python HTTP 200' if urlparse(url).hostname in HTTP_HOSTS
            else 'Exa indexed text',
        )
        record = dict(zip(FIELDS, values, strict=True))
        assert all(record[k] for k in FIELDS if k != 'companion_URL')
        assert url.startswith('https://') and len(extract.split()) <= 24
        assert not companion or companion.startswith('https://')
        yield record


def check_http(rows):
    """Additional direct checks. Output never overwrites the as-of access metadata."""
    urls = {r[k] for r in rows for k in ('URL', 'companion_URL') if r[k]}
    for url in sorted(urls):
        if urlparse(url).hostname not in HTTP_HOSTS:
            continue
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0 public-source research'})
            with urlopen(req, timeout=15) as response:
                data = response.read()
                if not data or (url.endswith('.pdf') and not data.startswith(b'%PDF')):
                    raise ValueError('Unexpected content or missing PDF signature')
                print(response.status, len(data), sha256(data).hexdigest(), url)
        except (OSError, ValueError) as error:
            print('Direct HTTP unavailable', str(error), url)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='also check allowlisted URLs directly')
    args = cli.parse_args()
    rows = list(records())
    assert len({r['URL'] for r in rows}) == len(rows)
    out = ROOT / 'prior_research.csv'
    with out.open('w', encoding='utf-8', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    with out.open(encoding='utf-8', newline='') as fp:
        read_back = list(csv.DictReader(fp))
    assert read_back == [{k: str(v) for k, v in r.items()} for r in rows]
    print(len(rows), 'references', sha256(out.read_bytes()).hexdigest(), out.name)
    if args.check:
        check_http(rows)


if __name__ == '__main__':
    main()
