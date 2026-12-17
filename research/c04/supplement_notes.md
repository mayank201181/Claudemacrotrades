# Additional exchange and fund histories

The supplementary check retained 22 of 40 listings. Of those, 22 are current. The longest interval between retained quotes is 11 calendar days. IXB tracks the Materials Select Sector Index. Its daily changes correlate 0.980 with XLB over 7,012 common intervals.

## What the symbols cover

- ETF510300 is the Shanghai-listed [Huatai-PineBridge CSI 300 ETF](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-11-24/510300_20261124_2XJH.pdf). ASHR is a separate US-listed product. ETF3033 is the HKD-listed [CSOP Hang Seng TECH ETF](https://www.csopasset.com/en/products/co-chst). KODEX200 is the [Korean index ETF](https://m.samsungfund.com/sheet/20260511/2ETF01_20260430.pdf). Its earliest fragment is separated from later quotes by more than two years and is excluded.
- TDEX follows [SET50](https://www.one-asset.com/doc_fund/Fund%20Summary%20Prospectus/TDEX_summary_prospectus.pdf), a narrower universe than SET. EPHE gives [MSCI Philippines exposure](https://www.ishares.com/us/products/239675/ishares-msci-philippines-etf) in USD. The [locally listed PSEi fund](https://edge.pse.com.ph/companyInformation/form.do?cmpy_id=649) had no usable history under either identifier. The US country ETFs have their own closing hours, exchange-rate exposure and constituent rules.
- Local listings with an ambiguous vendor classification are admitted only against exact fund names. CHINEXTF and SSE50F refer to the [ChiNext ETF](https://epaper.stcn.com/paper/zqsb/html/2011-12/06/content_325778.htm) and [SSE 50 ETF](https://english.sse.com.cn/access/via/eligible/). No ETF series fills missing cash index dates.
- Each price series uses the vendor split-adjusted close, with cash distributions excluded. Distributions can cause genuine ex-date price gaps. Funds may trade away from net asset value. The separate coverage table gives vendor ticker, currency, kind, named benchmark and any exclusion reason.

## Split controls

The loader checks announced split factors and screens jumps exceeding 40%. The industrial index identifier IXI fails the price-scale screen. Cash benchmarks with missing or short histories are unavailable. At least 250 closes are required after removing disconnected history across gaps longer than 45 days.

ETF1306 is the [NEXT FUNDS TOPIX ETF](https://nextfunds.jp/lineup/1306/). The vendor's pre-2015 segment is on a scale ten times the following history. The correction requires the same factor in both adjacent quotes and neighboring 60-session median ratios against this [cash TOPIX archive](https://raw.githubusercontent.com/kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv). The archive is used for validation only. On the [announced 2026 split](https://nextfunds.jp/news/2026/pd_260330a.html), the daily feed also applies an extra adjustment on the two sessions before the effective date. Undo that adjustment only after checking the announced factor, both sides of the interval and the native hourly opening prices where available. The product tracks a total-return index, while the observed fund price excludes reinvestment.

The replay audit in `code/supplement.py` compares all retained bars and source ledgers byte for byte when given an independent build.
