TASK A36: NATIONAL PUBLISHER FEEDS FOR THE LINES THE DESK HAS WITHHELD

Follow-up to A30 and A35 in this chat. On 30 Nov 2026 the desk audited every Countries line against a second source and withheld 118 lines (listed at the end of this message as A36_withheld.csv: country, indicator, since, reason) because the aggregator series is not the national headline (different definition, coverage, seasonal adjustment or base) or could not be verified. A withheld line shows nothing on the page. The desk wants each one back, read from the national publisher, with the headline definition a market participant would quote. Write and run Python for everything; never type a number from memory. Seed 20261130.

Lesson from A35 that this task must not repeat: a "same series" verdict was given where the identity was assumed and the values were 8 points apart (New Zealand real GDP). Here, a feed passes only when its VALUES match the publisher's own release page, checked by you, value by value.

PRIORITY
- Tier 1 (deliver first): New Zealand real_gdp_yoy and real_gdp_qoq (Stats NZ, production measure, SA for q/q); Switzerland real_gdp_yoy and real_gdp_qoq (SECO, sport-event adjusted headline, say which); Australia core_cpi_yoy and core_cpi_mom (ABS trimmed mean; say whether monthly or quarterly and give both if both exist); wages, whole-economy headline measure, for Australia (ABS Wage Price Index), Canada (LFS average hourly wage), Japan (MHLW Monthly Labour Survey total cash earnings), South Korea, Mexico (IMSS or INEGI, say which), New Zealand (QES or LCI, say which), United Kingdom (ONS AWE total and regular pay), France; United Kingdom trade_balance (ONS total goods and services) and fx_reserves; Switzerland exports and trade_balance (FOCBS/BAZG); Canada and South Africa current_account; Japan retail_sales and real_retail_sales (METI); industrial_production for Canada, New Zealand, Switzerland, Australia (if no monthly IP exists, say so and leave it out); employment_change for the euro area, Germany, Italy, Spain, Mexico, South Korea, South Africa, Switzerland.
- Tier 2: every other row of A36_withheld.csv (confidence surveys, capacity utilisation, money lines, capex, household consumption, hours, NPL ratio, short-term external debt, and the rest). For a survey line give the national headline survey only if it is free and machine-readable (e.g. Tankan, ANZ, NAB, Ifo-type national releases); if the only headline is a paid series, say so and leave it out.
- Tier 3: these hosts refuse a GitHub Actions runner with HTTP 403 on some days: www.imf.org, psa.gov.ph, www.bsp.gov.ph, www.rbnz.govt.nz, www.ndc.gov.tw, www150.statcan.gc.ca, data.krx.co.kr, www.bps.go.id, www.cbo.gov, catalogapi.nso.go.th. For each, find another official endpoint for the same series (the publisher's API, an open-data portal mirror run by the same government, or the same file on another official host) that answers a plain requests client. No third-party mirrors.

FOR EACH ROW: the publisher's own machine-readable release (API, CSV, XLSX or a stable HTML table) that a plain Python requests client with a non-browser User-Agent can read: no login, no cookies, no JavaScript, from a GitHub Actions runner. One reader per publisher file where several lines share it. History: at least 10 years, 20 where the publisher has it (the page charts 20 years).

DELIVER EACH FEED AS A MAP ROW in the same columns as source_map_v2.csv, same country and indicator name as the withheld row (it replaces the aggregator row; no splice), status PASS only if every check passes. State in notes: the exact series name and code at the publisher, price basis, seasonal adjustment, coverage (whole economy vs a sector), index base, sign convention, and the unit as the parser emits it. If the publisher's headline differs in definition from the indicator name (e.g. hourly vs weekly earnings), keep the publisher's headline and say so in notes and in a column unit_text with the words the page should print.

CHECKS (checks_a36.csv, one row per feed):
(a) fetched twice 10 minutes apart by a plain requests client, same values;
(b) the latest THREE periods compared with the publisher's own release page or press release, each value and URL written out, absolute difference; pass only if all three agree to the publisher's printed precision;
(c) the latest value compared with one independent display of the same headline (a central bank chart pack, the OECD or Eurostat national-source table, or a major data site), URL written out; a gap larger than 0.2 points for rates and % changes or 1% for levels fails unless explained by a documented revision;
(d) history: first date, number of periods, any gaps or base breaks and how the reader handles them;
(e) fetch_all.py run end to end on source_map_v2.csv plus the new rows: run time, states counted;
(f) the old aggregator value for the same period next to the new one, with the reason they differ in one line.

STATUS TABLE (status_a36.csv): every row of A36_withheld.csv with: feed found yes/no, publisher, series code, latest period, and if no feed, the reason in a few words (no machine-readable release, JavaScript only, login, paid, no such national series, blocked from cloud).

PRIOR RESEARCH FIRST (standing desk rule): before writing readers, scan open-source national statistics clients and data-access guides for these publishers (Stats NZ Aotearoa Data Explorer and Infoshare exports, SECO and FSO/BFS files, FOCBS Swiss-Impex, ABS Data API, StatCan Web Data Service, e-Stat and MHLW/METI files, KOSIS and ECOS, INEGI BIE and Banxico SIE, ONS API and time-series CSVs, INSEE BDM, SARB and Stats SA, Bundesbank and Destatis GENESIS, ISTAT, INE). Deliver prior_research.csv (title, authors, year, URL, what it covers, how you used it) and a PRIOR RESEARCH section near the top of study.md. Use a wrapper only after checking it against the official source. A working URL each; mark anything you could not open.

DELIVERY: results first. study.md opens with a table: rows = the Tier 1 lines, columns = feed / no feed (reason) / latest period / latest value check passed. One zip under 9 MB, astra_A36_national_feeds.zip, Google Drive root: source_map_a36_rows.csv (new rows only, all columns plus unit_text), new and changed module files, checks_a36.csv, status_a36.csv, prior_research.csv, study.md. Deliver Tier 1 first as astra_A36_tier1.zip if the job runs long, and say what remains. If the workspace resets, rebuild from saved raw files; do not re-download.

A36_withheld.csv
country,indicator,since,reason
Australia,building_permits,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Australia,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Australia,capacity_utilisation,2026-11-30,"Audit 30 Nov 2026: OECD series is a survey balance (-10), not a capacity utilisation rate (76%)"
Australia,construction_output,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Australia,core_cpi_mom,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Australia,core_cpi_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Australia,hourly_earnings,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Australia,industrial_production,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Australia,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Australia,narrow_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Australia,oecd_broad_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Australia,short_term_external_debt_usd,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Australia,wages,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Brazil,broad_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Brazil,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Brazil,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Brazil,narrow_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Brazil,npl_ratio,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Brazil,oecd_broad_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Brazil,portfolio_bop,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Brazil,trade_balance,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Canada,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Canada,current_account,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Canada,hourly_earnings,2026-11-30,"Audit 30 Nov 2026: OECD manufacturing hourly earnings (0.3% y/y), not economy-wide wage growth (3.3%)"
Canada,hourly_earnings_all,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Canada,industrial_production,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Canada,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Canada,wages,2026-11-30,"Audit 30 Nov 2026: manufacturing hourly earnings index (-0.1% y/y), not economy-wide wage growth (3.3%)"
China,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
China,construction_output,2026-11-30,Audit 30 Nov 2026: OECD index shows -38% y/y; no national series found that matches it
China,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
China,narrow_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
China,oecd_broad_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Euro area,capacity_utilisation,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Euro area,employment_change,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
France,hourly_earnings,2026-11-30,Audit 30 Nov 2026: OECD hourly earnings 0.7% y/y (Q1) against 1.7% published; eight months old
France,hours_worked,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
France,npl_ratio,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Germany,employment_change,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
India,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
India,capacity_utilisation,2026-11-30,"Audit 30 Nov 2026: OECD series is a survey balance (19.7), not the RBI capacity utilisation rate (75%)"
India,capex,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
India,consumer_confidence,2026-11-30,Audit 30 Nov 2026: OECD reading 32 cannot be matched to the RBI survey (96.5)
India,household_consumption,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
India,inventories,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
India,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
India,narrow_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
India,oecd_broad_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Indonesia,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Indonesia,capex,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
Indonesia,household_consumption,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
Indonesia,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Indonesia,short_term_external_debt_usd,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Italy,employment_change,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Japan,broad_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Japan,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Japan,capacity_utilisation,2026-11-30,"Audit 30 Nov 2026: OECD series is a survey balance (4), not a capacity utilisation rate"
Japan,hourly_earnings,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Japan,hourly_earnings_all,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Japan,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Japan,real_retail_sales,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Japan,retail_sales,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Japan,wages,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Mexico,broad_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Mexico,employment_change,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
Mexico,hourly_earnings,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Mexico,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Mexico,real_retail_sales,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Mexico,wages,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
New Zealand,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
New Zealand,compensation_per_employee,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
New Zealand,hourly_earnings,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
New Zealand,hourly_earnings_all,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
New Zealand,industrial_production,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
New Zealand,lending_rate,2026-11-30,Audit 30 Nov 2026: IMF series shows 0.0 and stopped in May 2025
New Zealand,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
New Zealand,real_gdp_qoq,2026-11-30,Audit 30 Nov 2026: OECD line 0.36% q/q against Stats NZ headline 0.2% (Q2 2026); OECD carries a different GDP measure
New Zealand,real_gdp_yoy,2026-11-30,Audit 30 Nov 2026: OECD line 3.0% y/y against Stats NZ headline 2.6% (Q2 2026); OECD carries a different GDP measure
New Zealand,unit_labour_costs,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
New Zealand,wages,2026-11-30,Audit 30 Nov 2026: OECD hourly earnings 2.9% y/y against Stats NZ labour cost index 2.0%
South Africa,current_account,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Africa,employment_change,2026-11-30,"Publisher check (A35): aggregator series is not on the national seasonal-adjustment basis, so the period change is not the published one"
South Korea,broad_money_yoy,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
South Korea,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
South Korea,capex,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Korea,employment_change,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Korea,hourly_earnings,2026-11-30,"Audit 30 Nov 2026: OECD manufacturing hourly earnings, eight months old and -2.8% y/y; not the national wage series"
South Korea,household_consumption,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Korea,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
South Korea,narrow_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Korea,oecd_broad_money_yoy,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
South Korea,wages,2026-11-30,"Audit 30 Nov 2026: OECD manufacturing hourly earnings, eight months old and -2.8% y/y; not the national wage series"
Spain,employment_change,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Spain,hours_worked,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Switzerland,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Switzerland,employment,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Switzerland,employment_change,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Switzerland,exports,2026-11-30,Publisher check (A35): the aggregator carries a different definition from the national headline; no verified national feed yet
Switzerland,industrial_production,2026-11-30,Audit 30 Nov 2026: -4.3% y/y here against +0.8% published for Q3 2026
Switzerland,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
Switzerland,real_gdp_qoq,2026-11-30,"Audit 30 Nov 2026: OECD line is not adjusted for sport events; SECO headline is (Q3 2026: -0.02% here, +0.2% headline)"
Switzerland,real_gdp_yoy,2026-11-30,"Audit 30 Nov 2026: OECD line is not adjusted for sport events; SECO headline is (Q2 2026: 2.6% here, 2.3% headline)"
Switzerland,trade_balance,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Taiwan,imf_budget_balance_next_year,2026-11-30,Audit 30 Nov 2026: the IMF file repeats the 2025 figure for every later year; not a forecast
Taiwan,imf_budget_balance_this_year,2026-11-30,Audit 30 Nov 2026: the IMF file repeats the 2025 figure for every later year; not a forecast
Thailand,exports_to_china_share,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Thailand,hours_worked,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Thailand,monthly_earnings,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
Thailand,short_term_external_debt_usd,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
United Kingdom,business_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
United Kingdom,consumer_confidence,2026-11-30,Audit 30 Nov 2026: OECD reading -17.75 against GfK -24 for October; different survey
United Kingdom,fx_reserves,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
United Kingdom,hourly_earnings,2026-11-30,Audit 30 Nov 2026: OECD manufacturing hourly earnings 2.4% y/y against ONS average weekly earnings 3.6% (shown as wages)
United Kingdom,hours_worked,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
United Kingdom,manufacturing_confidence,2026-11-30,Audit 30 Nov 2026: OECD composite confidence reading could not be matched to the national survey headline
United Kingdom,trade_balance,2026-11-30,Audit 30 Nov 2026: IMF customs goods balance (exports f.o.b. less imports c.i.f.) of -USD 50bn a month is not the ONS trade balance (-GBP 5bn)
United States,capex,2026-11-30,Publisher check (A35): aggregator and national publisher disagree by more than rounding and the gap is unexplained
United States,consumer_confidence,2026-11-30,Audit 30 Nov 2026: OECD reading 51.65 dated October against University of Michigan 48 for October; dating or definition unclear
