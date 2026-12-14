TASK A15: A QUERYABLE CROSS-ASSET EVENT REACTION DATABASE, 2010 TO 2026 (CENTRAL BANK DECISIONS AND MAJOR DATA RELEASES)

A macro desk wants one self-contained database that answers questions like "what did USDJPY, 2y UST and the Nikkei do on the day of, and 5 days after, every BoJ surprise since 2010?" or "median absolute move in AUDUSD on RBA days vs non-event days". Official data only. Write and run Python for everything; never type a date or number from memory; keep every script and raw file. Seed 20261127. Large task; take as long as you need.

PART 1: EVENTS (2010-01-01 to 2026-11-26)
- Central bank policy decisions for Fed, ECB, BoJ, BoE, RBA, RBNZ, BoC, SNB, Norges Bank, Riksbank, PBOC (LPR from 2019 and RRR changes), BoK, Taiwan CBC, MAS (policy statements), RBI, BI, BSP, BoT, BNM: date, exact announcement time and time zone where the central bank publishes it, scheduled vs unscheduled, decision (hike/cut/hold, size in bp, or MAS slope/width/centre change), and the official statement URL. Source each from the central bank's own site.
- Market-implied surprise where free and official: for the Fed, the change in the front fed funds future (CME settlement) or the 2y UST on the day is not a surprise measure; instead use the decision versus the previous-day level of the policy-relevant 3m bill or OIS-equivalent only if from an official source; otherwise label the surprise as "not available" and keep the realised move.
- Data releases with official release dates and times: US CPI, core PCE, nonfarm payrolls, GDP advance, retail sales (BLS/BEA/Census schedules and archives); Japan CPI, Tankan; China CPI, PPI, GDP, trade, official PMI (NBS); Korea, Taiwan, Australia CPI and labour force; Euro area flash HICP (Eurostat). For each: the headline actual from the first release (point-in-time, ALFRED or the agency's archived release), the prior, and the revision where published. Consensus is not free: do not invent it; leave the column empty.

PART 2: MARKET DATA (daily, official or exchange)
- FX from the Federal Reserve H.10 (FRED DEX*): EURUSD, USDJPY, GBPUSD, AUDUSD, NZDUSD, USDCAD, USDCHF, USDKRW, USDTWD, USDSGD, USDINR, USDCNY, USDTHB, USDMYR, broad USD index; ECB reference rates as a second European fix.
- Rates: UST 2y, 10y (FRED), Bund 10y (Bundesbank), JGB 2y/10y (MOF Japan), KTB 3y/10y (BoK ECOS sample or KOFIA), ACGB 10y (RBA).
- Equity indices from exchanges or index providers: S&P 500 (only if a free official daily source exists; otherwise say so), Nikkei 225, TOPIX, KOSPI, TAIEX, Hang Seng, ASX 200, Euro Stoxx 50 (STOXX).
- Commodities: WTI and Brent spot (EIA), gold only if from a free official source.
- Note each series' observation time (H.10 is noon New York; exchange closes local) and compute, for each event, which daily observation is the first one after the announcement time.

PART 3: REACTIONS
- For every event x asset: change from the last observation before the announcement to the first after, and to day +1, +5, +20; also the same-window change on the 20 previous non-event days (to standardise), and the z-score of the event move against that past-only distribution.
- Per central bank and per release type: summary tables of mean, median, mean absolute and the share of moves above 1 sd and 2 sd, by decision type (hike/cut/hold, surprise/no surprise where available), IS 2010-2018 vs 2019-2026.

DELIVERABLES (one zip, astra_A15_event_reaction_db.zip, on Google Drive in my root folder):
- events.db (SQLite) with tables events, releases, market_daily, reactions, series_meta, sources; plus the same tables as CSV and Parquet; a schema.md with every column defined and 15 example SQL queries with their outputs
- summary.md: what moves what, and on which events the reaction has grown or shrunk over time
- checks.csv: (a) 40 random event rows (seed above) re-read live from the official central bank or agency page; (b) 25 random market values re-read live; (c) the timing rule audited on 20 events where the announcement time and the market observation time are close (for example BoJ and Tokyo closes, Fed and H.10 noon); (d) two clean offline rebuilds produce identical query outputs.
Do not register for any account or API key.
