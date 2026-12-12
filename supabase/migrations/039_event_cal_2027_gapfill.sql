-- 039: fill 2027 gaps in dash.event_cal from Astra A60 (run astra_a60_20261212), verified 12 Dec 2026.
--
-- 54 new rows, types: AU_CPI, AU_EMPLOYMENT, CA_LFS, CN_PMI_NBS, JP_CPI, KR_GDP, OPEC_MEETING, US_REFUNDING_FINANCING, US_REFUNDING_STATEMENT.
-- Verification (project file astra_results/VERIFICATION_round14_12dec2026.md): blind cross-check of A60 against
-- the 238 dates already loaded for 22 other types matched on every date; for CN_LPR, JP_BOJ, KR_BOK,
-- US_FOMC_MINUTES and US_ISM_MFG Astra's independent dates equal ours (46/46), so only rows we lack are here.
-- is_proxy = true marks a date derived from the publisher's stated rule, not a printed schedule.
-- Insert only; a row already present is never touched. Nothing is deleted.
begin;

insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, scheduled, is_proxy, notes, run_id)
select v.event_id, v.event_type, v.local_date::date, v.ts_utc::timestamptz, v.ts_quality, true, v.is_proxy, v.notes, 'astra_a60_20261212'
from (values
  ('KR_GDP_20270121', 'KR_GDP', '2027-01-21', '2027-01-20 23:00:00+00', 'exact', false, 'A60 published, src https://www.bok.or.kr/cdnFileSrc/portal/420312a44c3c423f879eea66f077984f/2/filedown.pdf'),
  ('CN_PMI_NBS_20270131', 'CN_PMI_NBS', '2027-01-31', '2027-01-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CN_PMI_NBS_20270228', 'CN_PMI_NBS', '2027-02-28', '2027-02-28 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CN_PMI_NBS_20270331', 'CN_PMI_NBS', '2027-03-31', '2027-03-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20270409', 'CA_LFS', '2027-04-09', '2027-04-09 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('KR_GDP_20270422', 'KR_GDP', '2027-04-22', '2027-04-21 23:00:00+00', 'exact', false, 'A60 published, src https://www.bok.or.kr/cdnFileSrc/portal/420312a44c3c423f879eea66f077984f/2/filedown.pdf'),
  ('JP_CPI_20270423', 'JP_CPI', '2027-04-23', '2027-04-22 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('CN_PMI_NBS_20270430', 'CN_PMI_NBS', '2027-04-30', '2027-04-30 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('US_REFUNDING_FINANCING_20270503', 'US_REFUNDING_FINANCING', '2027-05-03', '2027-05-03 19:00:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/news/press-releases/jy2460'),
  ('US_REFUNDING_STATEMENT_20270505', 'US_REFUNDING_STATEMENT', '2027-05-05', '2027-05-05 12:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/system/files/236/Open-Government-Plan-FINAL.pdf'),
  ('CA_LFS_20270507', 'CA_LFS', '2027-05-07', '2027-05-07 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('JP_CPI_20270521', 'JP_CPI', '2027-05-21', '2027-05-20 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('CN_PMI_NBS_20270531', 'CN_PMI_NBS', '2027-05-31', '2027-05-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20270604', 'CA_LFS', '2027-06-04', '2027-06-04 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('OPEC_MEETING_20270606', 'OPEC_MEETING', '2027-06-06', null, 'date_only', false, 'A60 published, src https://www.opec.org/pr-detail/628-29-november-2026.html'),
  ('AU_EMPLOYMENT_20270617', 'AU_EMPLOYMENT', '2027-06-17', '2027-06-17 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20270618', 'JP_CPI', '2027-06-18', '2027-06-17 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('AU_CPI_20270630', 'AU_CPI', '2027-06-30', '2027-06-30 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20270630', 'CN_PMI_NBS', '2027-06-30', '2027-06-30 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20270709', 'CA_LFS', '2027-07-09', '2027-07-09 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20270715', 'AU_EMPLOYMENT', '2027-07-15', '2027-07-15 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('KR_GDP_20270722', 'KR_GDP', '2027-07-22', '2027-07-21 23:00:00+00', 'exact', false, 'A60 published, src https://www.bok.or.kr/cdnFileSrc/portal/420312a44c3c423f879eea66f077984f/2/filedown.pdf'),
  ('JP_CPI_20270723', 'JP_CPI', '2027-07-23', '2027-07-22 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('AU_CPI_20270728', 'AU_CPI', '2027-07-28', '2027-07-28 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20270731', 'CN_PMI_NBS', '2027-07-31', '2027-07-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('US_REFUNDING_FINANCING_20270802', 'US_REFUNDING_FINANCING', '2027-08-02', '2027-08-02 19:00:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/news/press-releases/jy2460'),
  ('US_REFUNDING_STATEMENT_20270804', 'US_REFUNDING_STATEMENT', '2027-08-04', '2027-08-04 12:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/system/files/236/Open-Government-Plan-FINAL.pdf'),
  ('CA_LFS_20270806', 'CA_LFS', '2027-08-06', '2027-08-06 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20270819', 'AU_EMPLOYMENT', '2027-08-19', '2027-08-19 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20270820', 'JP_CPI', '2027-08-20', '2027-08-19 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('AU_CPI_20270825', 'AU_CPI', '2027-08-25', '2027-08-25 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20270831', 'CN_PMI_NBS', '2027-08-31', '2027-08-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20270910', 'CA_LFS', '2027-09-10', '2027-09-10 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20270916', 'AU_EMPLOYMENT', '2027-09-16', '2027-09-16 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20270924', 'JP_CPI', '2027-09-24', '2027-09-23 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('AU_CPI_20270929', 'AU_CPI', '2027-09-29', '2027-09-29 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20270930', 'CN_PMI_NBS', '2027-09-30', '2027-09-30 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20271008', 'CA_LFS', '2027-10-08', '2027-10-08 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20271021', 'AU_EMPLOYMENT', '2027-10-21', '2027-10-21 00:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20271022', 'JP_CPI', '2027-10-22', '2027-10-21 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('KR_GDP_20271026', 'KR_GDP', '2027-10-26', '2027-10-25 23:00:00+00', 'exact', false, 'A60 published, src https://www.bok.or.kr/cdnFileSrc/portal/420312a44c3c423f879eea66f077984f/2/filedown.pdf'),
  ('AU_CPI_20271027', 'AU_CPI', '2027-10-27', '2027-10-27 00:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20271031', 'CN_PMI_NBS', '2027-10-31', '2027-10-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('US_REFUNDING_FINANCING_20271101', 'US_REFUNDING_FINANCING', '2027-11-01', '2027-11-01 19:00:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/news/press-releases/jy2460'),
  ('US_REFUNDING_STATEMENT_20271103', 'US_REFUNDING_STATEMENT', '2027-11-03', '2027-11-03 12:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://home.treasury.gov/system/files/236/Open-Government-Plan-FINAL.pdf'),
  ('CA_LFS_20271105', 'CA_LFS', '2027-11-05', '2027-11-05 12:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20271118', 'AU_EMPLOYMENT', '2027-11-18', '2027-11-18 00:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20271119', 'JP_CPI', '2027-11-19', '2027-11-18 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('AU_CPI_20271124', 'AU_CPI', '2027-11-24', '2027-11-24 00:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/statistics/detailed-methodology-information/concepts-sources-methods/consumer-price-index-concepts-sources-and-methods/latest-release'),
  ('CN_PMI_NBS_20271130', 'CN_PMI_NBS', '2027-11-30', '2027-11-30 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html'),
  ('CA_LFS_20271203', 'CA_LFS', '2027-12-03', '2027-12-03 13:30:00+00', 'standard_time', false, 'A60 published, src https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
  ('AU_EMPLOYMENT_20271216', 'AU_EMPLOYMENT', '2027-12-16', '2027-12-16 00:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.abs.gov.au/articles/update-labour-force-modernisation-and-future-release-plans'),
  ('JP_CPI_20271224', 'JP_CPI', '2027-12-24', '2027-12-23 23:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stat.go.jp/english/data/cpi/1585.html'),
  ('CN_PMI_NBS_20271231', 'CN_PMI_NBS', '2027-12-31', '2027-12-31 01:30:00+00', 'standard_time', true, 'A60 rule-derived, src https://www.stats.gov.cn/hd/cjwtjd/202302/t20230207_1902267.html')
) as v(event_id, event_type, local_date, ts_utc, ts_quality, is_proxy, notes)
on conflict (event_id) do nothing;

commit;

-- Read-back: expect n_this_load = 54.
select count(*) filter (where run_id = 'astra_a60_20261212') as n_this_load, count(*) filter (where local_date >= date '2027-01-08') as n_2027, max(local_date) as max_date from dash.event_cal;
