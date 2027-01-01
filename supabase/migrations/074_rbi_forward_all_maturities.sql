-- 074: the RBI forward book on Positioning counts every maturity (31 Dec 2026, found through the Research Radar screen).
-- The old row, POS_RBI_FWD_BOOK_M, adds only the IMF template's "up to 1 year" lines. Since Feb 2025 the RBI also holds contracts
-- beyond one year (template section IV, indicator IRFCLU96_RMGT1Y), and by Oct 2026 those were most of the book.
-- New series = up to 1 year (long + short) + beyond 1 year, from the same IMF file and the same daily job. The old series stays in
-- the database as the within-one-year part. Before Jun 2016 the IMF file prints 0 beyond one year while the RBI Bulletin table 4A
-- prints the contracts of the 2013 deposit window, so Jun 2015 to May 2016 is loaded from the Bulletin (total net, USD mn).
-- The label loses "INR defence": the book also holds swaps against bank deposits (FCNR(B) windows).
-- Undo: put the old line back in dash.pos_meta() (009) and set enabled = false on the new fetch spec.
begin;

insert into msd.series (series_id, market_id, name, lens, frequency, unit, source_id, vendor_code, writer, vintages, expected_lag_days, active, code_status, note)
select 'FX_USDINR.POS_RBI_FWD_TOTAL_M', market_id, 'FX_USDINR RBI_FWD_TOTAL_M', lens, frequency, unit, source_id, 'IRFCL II.2 + IV.1(f)', writer, vintages,
       expected_lag_days, true, code_status, 'IMF IRFCL: RBI net forward/futures position, all maturities; Jun 2015 to May 2016 from RBI Bulletin table 4A'
  from msd.series where series_id = 'FX_USDINR.POS_RBI_FWD_BOOK_M'
on conflict (series_id) do nothing;

insert into msd.fetch_specs (series_id, source_id, adapter, params, policy, enabled, spec_version, note, min_interval_days)
select 'FX_USDINR.POS_RBI_FWD_TOTAL_M', source_id, adapter,
       '{"flow": "IMF.STA,IRFCL,12.0.0", "start": "2016-06-01",
         "key": "IND.IRFCLDT2_IRFCL1T_IN_LP_USD+IRFCLDT2_IRFCL1T_SHP_USD+IRFCLDT4_IRFCLU96_RMGT1Y_A_USD.S1XS1311.M",
         "plus": ["IRFCLDT2_IRFCL1T_IN_LP_USD", "IRFCLDT2_IRFCL1T_SHP_USD", "IRFCLDT4_IRFCLU96_RMGT1Y_A_USD"]}'::jsonb,
       policy, true, spec_version, 'monthly; first day of the reference month (end-of-month position); all three lines must be present', min_interval_days
  from msd.fetch_specs where series_id = 'FX_USDINR.POS_RBI_FWD_BOOK_M'
on conflict (series_id) do nothing;

insert into msd.positioning_measures (market_id, measure, series_id, cadence, status, gap_note)
values ('FX_USDINR', 'RBI_FWD_TOTAL_M', 'FX_USDINR.POS_RBI_FWD_TOTAL_M', 'M', 'LIVE', 'IMF IRFCL, up to 1 year plus beyond 1 year, 1-2 months lag')
on conflict (market_id, measure) do nothing;

do $do$
declare
  f text := pg_get_functiondef('dash.pos_meta()'::regprocedure);
  o text := $o$('FX_USDINR.POS_RBI_FWD_BOOK_M', 'FX_USDINR', 'FX', 154, 'official', 0, true, 'level', 'RBI net forward book up to 1 year (USD)', 'negative = RBI net short USD forward (INR defence); 1-2 months lag', null)$o$;
  n text := $n$('FX_USDINR.POS_RBI_FWD_TOTAL_M', 'FX_USDINR', 'FX', 154, 'official', 0, true, 'level', 'RBI net forward book, all maturities (USD)', 'negative = RBI has net USD to deliver forward; includes swaps against bank deposits (FCNR(B)), so not a gauge of intervention; 1-2 months lag', null)$n$;
begin
  if strpos(f, n) > 0 then return; end if;
  if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '074: the old line is not in dash.pos_meta() exactly once'; end if;
  execute replace(f, o, n);
end $do$;

-- One backfill run: the IMF part is fetched by the job, the Bulletin part goes in here under the same run.
do $do$
declare rid text;
begin
  if exists (select 1 from msd.observations where series_id = 'FX_USDINR.POS_RBI_FWD_TOTAL_M') then return; end if;
  rid := msd.dr_start('BACKFILL', msd.sgt_today(), date '2016-06-01', array['FX_USDINR.POS_RBI_FWD_TOTAL_M']);
  perform msd.dr_ingest(rid, 'FX_USDINR.POS_RBI_FWD_TOTAL_M',
    (select jsonb_agg(jsonb_build_object('d', d, 'v', v * 1000000)) from (values
      ('2015-06-01', 2592::numeric), ('2015-07-01', 4599), ('2015-08-01', 2901), ('2015-09-01', 1711), ('2015-10-01', 2452), ('2015-11-01', 1487),
      ('2015-12-01', 1987), ('2016-01-01', -318), ('2016-02-01', -2410), ('2016-03-01', -4253), ('2016-04-01', -4053), ('2016-05-01', -5748)) t(d, v)),
    'https://www.rbi.org.in/scripts/BS_ViewBulletin.aspx', now(), 'IN_RBI');
end $do$;

commit;
