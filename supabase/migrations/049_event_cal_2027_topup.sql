-- 049: late-December 2027 calendar top-up (22 Dec 2026), checked on the official sites the same day.
-- Adds the 2027 dates published since Astra A60 (12 Dec) and removes our duplicate Jan 2027 ISM proxy.
--   TW_CBC x4: CBC press release 2026-12-17 "116年中央銀行理監事聯席會議預定日期" (Mar 18, Jun 17, Sep 23, Dec 16 2027);
--              time as our 2026 rows (08:30 UTC).
--   SG_MAS x1: MAS Advance Release Calendar, "NLT 29 Jan 2027" (not-later-than date, so is_proxy = true).
--   Still unpublished on 22 Dec, left out: Bank Indonesia RDG 2027, BSP Monetary Board 2027, Korea CPI 2027 dates.
--   US_ISM_MFG_20270105 deleted: the Jan 2027 ISM manufacturing report prints Mon 4 Jan (first business day);
--              US_ISM_MFG_20270104 stays.
begin;

insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, scheduled, is_proxy, notes, run_id)
select v.event_id, v.event_type, v.local_date::date, v.ts_utc::timestamptz, v.ts_quality, true, v.is_proxy, v.notes, 'topup_20261222'
from (values
  ('TW_CBC_20270318', 'TW_CBC', '2027-03-18', '2027-03-18 08:30:00+00', 'standard_time', false, 'CBC provisional 2027 schedule, press release 2026-12-17, src https://www.cbc.gov.tw/tw/cp-302-197354-6795d-1.html'),
  ('TW_CBC_20270617', 'TW_CBC', '2027-06-17', '2027-06-17 08:30:00+00', 'standard_time', false, 'CBC provisional 2027 schedule, press release 2026-12-17, src https://www.cbc.gov.tw/tw/cp-302-197354-6795d-1.html'),
  ('TW_CBC_20270923', 'TW_CBC', '2027-09-23', '2027-09-23 08:30:00+00', 'standard_time', false, 'CBC provisional 2027 schedule, press release 2026-12-17, src https://www.cbc.gov.tw/tw/cp-302-197354-6795d-1.html'),
  ('TW_CBC_20271216', 'TW_CBC', '2027-12-16', '2027-12-16 08:30:00+00', 'standard_time', false, 'CBC provisional 2027 schedule, press release 2026-12-17, src https://www.cbc.gov.tw/tw/cp-302-197354-6795d-1.html'),
  ('SG_MAS_20270129', 'SG_MAS', '2027-01-29', '2027-01-29 00:00:00+00', 'standard_time', true, 'MAS Advance Release Calendar: MPS NLT 29 Jan 2027, src https://www.mas.gov.sg/monetary-policy/advance-release-calendar')
) as v(event_id, event_type, local_date, ts_utc, ts_quality, is_proxy, notes)
on conflict (event_id) do nothing;

delete from dash.event_cal where event_id = 'US_ISM_MFG_20270105';

commit;

-- Read-back: expect n_topup = 5, jan_ism = US_ISM_MFG_20270104 only.
select (select count(*) from dash.event_cal where run_id = 'topup_20261222') as n_topup,
       (select string_agg(event_id, ',') from dash.event_cal where event_type = 'US_ISM_MFG' and local_date between date '2027-01-01' and date '2027-01-08') as jan_ism;
