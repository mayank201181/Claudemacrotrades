-- 051: the January 2027 ISM manufacturing report is Tuesday 5 January, 10:00 New York (22 Dec 2026).
-- ISM's own table, read 22 Dec 2026: "January | Tuesday, Jan. 5* | Thursday, Jan. 7", "*Release date adjusted due to the
-- New Year's holiday schedule." https://ismworld.org/supply-management-news-and-reports/reports/rob-report-calendar/
-- 049 deleted this row and kept Mon 4 January, a date derived by rule (first business day), not published by ISM.
-- The other eleven 2027 dates we hold match ISM's table, so they get their time and source here too.
begin;

update dash.event_cal
   set event_id = 'US_ISM_MFG_20270105', local_date = date '2027-01-05'
 where event_id = 'US_ISM_MFG_20270104'
   and not exists (select 1 from dash.event_cal where event_id = 'US_ISM_MFG_20270105');

update dash.event_cal
   set ts_utc = (local_date + time '10:00') at time zone 'America/New_York', ts_quality = 'exact',
       notes = 'verified 2026-12-22 vs https://ismworld.org/supply-management-news-and-reports/reports/rob-report-calendar/'
 where event_type = 'US_ISM_MFG'
   and local_date = any ('{2027-01-05,2027-02-01,2027-03-01,2027-04-01,2027-05-03,2027-06-01,2027-07-01,2027-08-02,2027-09-01,2027-10-01,2027-11-01,2027-12-01}'::date[]);

commit;

-- Read-back: expect n = 12, first = US_ISM_MFG_20270105 2027-01-05 15:00Z, jul = 14:00Z.
select count(*) as n,
       min(event_id || ' ' || to_char(ts_utc at time zone 'UTC', 'YYYY-MM-DD HH24:MI"Z"')) as first,
       max(to_char(ts_utc at time zone 'UTC', 'HH24:MI"Z"')) filter (where local_date = date '2027-07-01') as jul
  from dash.event_cal where event_type = 'US_ISM_MFG' and ts_quality = 'exact' and local_date >= date '2027-01-01';
