-- 077: positions with options in the database (owner's words, 2 Jan 2027: "include options always for other products too.. wherever
-- available.. so that we are not considering only partial positioning data for our signals").
-- Each of the 15 CFTC series and ICE Brent gets a sister series "<id>_OPT" = futures and options combined, options in delta
-- equivalents, from the same agencies and the same daily job. The futures-only series stay as they are: they are the number beside it.
-- ICE publishes no combined count for Dubai 1st Line. Nothing is changed or deleted. Migration 078 puts them on the Positioning tab.
-- Undo: set enabled = false on the new fetch specs.
begin;

create temporary table cot_opt on commit drop as
select s.series_id old, s.series_id || '_OPT' new,
       case fs.adapter when 'cftc' then fs.params || jsonb_build_object('dataset',
              case fs.params->>'dataset' when 'gpe5-46if' then 'yw9f-hn96' when '6dca-aqww' then 'jun7-fc8e' when '72hh-3qpy' then 'kh3c-gbw2' end)
            else fs.params || '{"market": "ICE Brent Crude Futures and Options - ICE Futures Europe"}' end np
  from msd.series s join msd.fetch_specs fs using (series_id)
 where s.series_id !~ '_OPT$' and (fs.adapter = 'cftc' or s.series_id = 'CM_BRENT.POS_ICE_COT_MM_NET');
do $do$ begin
  if (select count(*) from cot_opt) <> 16 or exists (select 1 from cot_opt where np->>'dataset' is null and np->>'market' is null)
  then raise exception '077: expected 16 futures-only series with a known data set'; end if;
end $do$;

insert into msd.series (series_id, market_id, name, lens, frequency, unit, source_id, vendor_code, writer, vintages, expected_lag_days, active, code_status, note)
select c.new, s.market_id, s.name || '_OPT', s.lens, s.frequency, s.unit, s.source_id, s.vendor_code || ' (futures and options combined)', s.writer, s.vintages,
       s.expected_lag_days, true, s.code_status, 'futures and options combined, options in delta equivalents; futures only = ' || c.old
  from cot_opt c join msd.series s on s.series_id = c.old
on conflict (series_id) do nothing;

insert into msd.fetch_specs (series_id, source_id, adapter, params, policy, enabled, spec_version, note, min_interval_days)
select c.new, fs.source_id, fs.adapter, c.np, fs.policy, true, fs.spec_version, 'futures and options combined', fs.min_interval_days
  from cot_opt c join msd.fetch_specs fs on fs.series_id = c.old
on conflict (series_id) do nothing;

insert into msd.positioning_measures (market_id, measure, series_id, cadence, status, sign_note, gap_note)
select pm.market_id, pm.measure || '_OPT', c.new, pm.cadence, pm.status, pm.sign_note, pm.gap_note
  from cot_opt c join msd.positioning_measures pm on pm.series_id = c.old
on conflict (market_id, measure) do nothing;

-- One backfill run from the first date of the old series; the daily job carries on from there.
do $do$ begin
  if exists (select 1 from msd.observations where series_id in (select new from cot_opt)) then return; end if;
  perform msd.dr_start('BACKFILL', msd.sgt_today(), date '2015-06-01', (select array_agg(new) from cot_opt));
end $do$;

commit;
