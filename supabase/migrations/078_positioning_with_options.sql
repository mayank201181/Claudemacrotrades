-- 078: the Positioning tab and the digests' extremes count options too (owner's words, 2 Jan 2027: "include options always for other
-- products too.. wherever available"; "maybe show both.. only futures position and also futures plus options").
--  * The 15 CFTC rows and ICE Brent read the "_OPT" series of 077: futures and options combined is the number ranked and signalled.
--  * dash.pos_beside() adds the futures-only reading beside it, with its own 3-year percentile, and split = true where the two
--    counts of the same date are on opposite sides (long on one, short on the other).
--  * The CFTC publishes twice a week since 14 Dec 2026. CFTC rows now count one report a week (the last one), like the CFTC tab;
--    with two a week the site had to withhold every CFTC percentile as "mixed cadence".
-- Needs the 077 backfill. Refuses a function it does not know; does nothing the second time.
-- Undo: swap the 16 lines of dash.pos_meta() back (009).
begin;

create or replace function dash.pos_beside(r jsonb)
returns jsonb
language sql stable security definer set search_path = dash, msd, public set jit = off as $$
  with b as (select left(r->>'id', length(r->>'id') - 4) id where r->>'id' ~ '_OPT$'),
  o as (select distinct on (x.as_of) x.as_of d, x.value::float8 v from msd.observations x
         where x.series_id = (select id from b) and x.value is not null and x.as_of <= (r->>'d')::date order by x.as_of, x.vintage_date desc),
  w as (select distinct on (date_trunc('week', d)) d, v from o order by date_trunc('week', d), d desc),
  l as (select d, v from w order by d desc limit 1),
  s as (select l.d, l.v, count(*) n, count(*) filter (where w.v < l.v) lo, count(*) filter (where w.v = l.v) eq
          from w, l where w.d > l.d - interval '3 years' group by l.d, l.v)
  select r || coalesce((select jsonb_build_object(
      'fut', jsonb_strip_nulls(jsonb_build_object('id', b.id, 'd', s.d, 'v', s.v, 'n3', s.n,
               'pct', case when s.n >= 104 then round(((s.lo + 0.5 * s.eq - 0.5) / (s.n - 1))::numeric, 4) end)),
      'split', s.d = (r->>'d')::date and s.v * (r->>'v')::float8 < 0)
    from b, s), '{}'::jsonb);
$$;
revoke all on function dash.pos_beside(jsonb) from public, anon, authenticated;

do $do$
declare
  f text; o text; n text; p text[];
  pairs text[][] := array[
    [$q$('FX_USD.POS_COT_NET_PCT_OI', 'FX_USD', 'FX', 100, 'spec', 1, true, 'level', 'CFTC: speculators net, USD index futures (% of open interest)', 'legacy non-commercial; a small contract (ICE DX)', null)$q$, $q$('FX_USD.POS_COT_NET_PCT_OI_OPT', 'FX_USD', 'FX', 100, 'spec', 1, true, 'level', 'CFTC: speculators net, USD index futures and options (% of open interest)', 'legacy non-commercial; a small contract (ICE DX)', null)$q$],
    [$q$('FX_EURUSD.POS_COT_NET_PCT_OI', 'FX_EURUSD', 'FX', 110, 'spec', 1, true, 'level', 'CFTC: speculators net, EUR futures (% of open interest)', 'legacy non-commercial', null)$q$, $q$('FX_EURUSD.POS_COT_NET_PCT_OI_OPT', 'FX_EURUSD', 'FX', 110, 'spec', 1, true, 'level', 'CFTC: speculators net, EUR futures and options (% of open interest)', 'legacy non-commercial', null)$q$],
    [$q$('FX_AUDUSD.POS_COT_NET_PCT_OI', 'FX_AUDUSD', 'FX', 120, 'spec', 1, true, 'level', 'CFTC: speculators net, AUD futures (% of open interest)', 'legacy non-commercial', null)$q$, $q$('FX_AUDUSD.POS_COT_NET_PCT_OI_OPT', 'FX_AUDUSD', 'FX', 120, 'spec', 1, true, 'level', 'CFTC: speculators net, AUD futures and options (% of open interest)', 'legacy non-commercial', null)$q$],
    [$q$('FX_USDJPY.POS_COT_NET_PCT_OI', 'FX_USDJPY', 'FX', 130, 'spec', 1, true, 'level', 'CFTC: speculators net, JPY futures (% of open interest; + = long JPY)', 'legacy non-commercial', null)$q$, $q$('FX_USDJPY.POS_COT_NET_PCT_OI_OPT', 'FX_USDJPY', 'FX', 130, 'spec', 1, true, 'level', 'CFTC: speculators net, JPY futures and options (% of open interest; + = long JPY)', 'legacy non-commercial', null)$q$],
    [$q$('RT_UST2.POS_TFF_LEV_NET_TU', 'RT_UST2', 'Rates', 200, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 2y T-note futures (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$, $q$('RT_UST2.POS_TFF_LEV_NET_TU_OPT', 'RT_UST2', 'Rates', 200, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 2y T-note futures and options (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$],
    [$q$('RT_UST5.POS_TFF_LEV_NET_FV', 'RT_UST5', 'Rates', 201, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 5y T-note futures (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$, $q$('RT_UST5.POS_TFF_LEV_NET_FV_OPT', 'RT_UST5', 'Rates', 201, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 5y T-note futures and options (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$],
    [$q$('RT_UST10.POS_TFF_LEV_NET_TY', 'RT_UST10', 'Rates', 202, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 10y T-note futures (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$, $q$('RT_UST10.POS_TFF_LEV_NET_TY_OPT', 'RT_UST10', 'Rates', 202, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, 10y T-note futures and options (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$],
    [$q$('RT_UST30.POS_TFF_LEV_NET_US', 'RT_UST30', 'Rates', 203, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, T-bond futures (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$, $q$('RT_UST30.POS_TFF_LEV_NET_US_OPT', 'RT_UST30', 'Rates', 203, 'basis', 1, true, 'level', 'CFTC: leveraged funds net, T-bond futures and options (contracts)', 'mostly the cash-futures basis trade, not a view on yields', null)$q$],
    [$q$('EQ_SPX.POS_TFF_ASSETMGR_NET_ES', 'EQ_SPX', 'Equities', 300, 'spec', 1, true, 'level', 'CFTC: asset managers net, S&P e-mini futures (contracts)', 'real money; structurally long', null)$q$, $q$('EQ_SPX.POS_TFF_ASSETMGR_NET_ES_OPT', 'EQ_SPX', 'Equities', 300, 'spec', 1, true, 'level', 'CFTC: asset managers net, S&P e-mini futures and options (contracts)', 'real money; structurally long', null)$q$],
    [$q$('EQ_SPX.POS_TFF_LEV_NET_ES', 'EQ_SPX', 'Equities', 301, 'spec', 1, true, 'level', 'CFTC: leveraged funds net, S&P e-mini futures (contracts)', 'includes relative-value hedges', null)$q$, $q$('EQ_SPX.POS_TFF_LEV_NET_ES_OPT', 'EQ_SPX', 'Equities', 301, 'spec', 1, true, 'level', 'CFTC: leveraged funds net, S&P e-mini futures and options (contracts)', 'includes relative-value hedges', null)$q$],
    [$q$('EQ_NDX.POS_TFF_LEV_NET_NQ', 'EQ_NDX', 'Equities', 302, 'spec', 1, true, 'level', 'CFTC: leveraged funds net, Nasdaq e-mini futures (contracts)', null, null)$q$, $q$('EQ_NDX.POS_TFF_LEV_NET_NQ_OPT', 'EQ_NDX', 'Equities', 302, 'spec', 1, true, 'level', 'CFTC: leveraged funds net, Nasdaq e-mini futures and options (contracts)', null, null)$q$],
    [$q$('CM_GOLD.POS_CFTC_MM_NET', 'CM_GOLD', 'Commodities', 400, 'spec', 1, true, 'level', 'CFTC: managed money net, gold futures (contracts)', null, null)$q$, $q$('CM_GOLD.POS_CFTC_MM_NET_OPT', 'CM_GOLD', 'Commodities', 400, 'spec', 1, true, 'level', 'CFTC: managed money net, gold futures and options (contracts)', null, null)$q$],
    [$q$('CM_COPPER.POS_CFTC_MM_NET', 'CM_COPPER', 'Commodities', 410, 'spec', 1, true, 'level', 'CFTC: managed money net, Comex copper (contracts)', null, null)$q$, $q$('CM_COPPER.POS_CFTC_MM_NET_OPT', 'CM_COPPER', 'Commodities', 410, 'spec', 1, true, 'level', 'CFTC: managed money net, Comex copper futures and options (contracts)', null, null)$q$],
    [$q$('CM_WTI.POS_CFTC_MM_NET', 'CM_WTI', 'Commodities', 420, 'spec', 1, true, 'level', 'CFTC: managed money net, WTI (contracts)', null, null)$q$, $q$('CM_WTI.POS_CFTC_MM_NET_OPT', 'CM_WTI', 'Commodities', 420, 'spec', 1, true, 'level', 'CFTC: managed money net, WTI futures and options (contracts)', null, null)$q$],
    [$q$('CM_BRENT.POS_ICE_COT_MM_NET', 'CM_BRENT', 'Commodities', 421, 'spec', 1, true, 'level', 'ICE: managed money net, Brent (lots)', null, null)$q$, $q$('CM_BRENT.POS_ICE_COT_MM_NET_OPT', 'CM_BRENT', 'Commodities', 421, 'spec', 1, true, 'level', 'ICE: managed money net, Brent futures and options (lots)', null, null)$q$],
    [$q$('CM_HH.POS_CFTC_MM_NET', 'CM_HH', 'Commodities', 430, 'spec', 1, true, 'level', 'CFTC: managed money net, Henry Hub (contracts)', null, null)$q$, $q$('CM_HH.POS_CFTC_MM_NET_OPT', 'CM_HH', 'Commodities', 430, 'spec', 1, true, 'level', 'CFTC: managed money net, Henry Hub futures and options (contracts)', null, null)$q$]];
begin
  if (select count(distinct series_id) from msd.observations where series_id ~ '_OPT$' and as_of < date '2016-01-01') < 16
  then raise exception '078: the backfill of 077 is not complete'; end if;

  f := pg_get_functiondef('dash.pos_meta()'::regprocedure);
  if strpos(f, '_OPT''') = 0 then
    foreach p slice 1 in array pairs loop
      if (length(f) - length(replace(f, p[1], ''))) <> length(p[1]) then raise exception '078: not in dash.pos_meta() exactly once: %', p[1]; end if;
      f := replace(f, p[1], p[2]);
    end loop;
    execute f;
  end if;

  f := pg_get_functiondef('dash.pos_rows()'::regprocedure);
  if strpos(f, 'one report a week') = 0 then
    o := E'\no as (\n'; n := E'\no0 as (\n';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.pos_rows() is not the known body'; end if;
    f := replace(f, o, n);
    o := E'\n),\nr1 as (\n';
    n := E'\n),\n-- CFTC: one report a week, the last one (two are published since 14 Dec 2026).\n'
      || E'o as (\n  select distinct on (series_id, case when series_id ~ ''\\.POS_(COT|TFF|CFTC)_'' then date_trunc(''week'', d)::date else d end) series_id, d, v\n'
      || E'  from o0 order by series_id, case when series_id ~ ''\\.POS_(COT|TFF|CFTC)_'' then date_trunc(''week'', d)::date else d end, d desc\n),\nr1 as (\n';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.pos_rows() is not the known body'; end if;
    execute replace(f, o, n);
  end if;

  f := pg_get_functiondef('dash.pos_history(text)'::regprocedure);
  if strpos(f, 'one report a week') = 0 then
    o := E'\no as (\n'; n := E'\no0 as (\n';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.pos_history() is not the known body'; end if;
    f := replace(f, o, n);
    o := E'\n),\nr as (';
    n := E'\n),\n-- CFTC: one report a week, the last one.\n'
      || E'o as (\n  select distinct on (case when p_series ~ ''\\.POS_(COT|TFF|CFTC)_'' then date_trunc(''week'', d)::date else d end) d, v\n'
      || E'  from o0 order by case when p_series ~ ''\\.POS_(COT|TFF|CFTC)_'' then date_trunc(''week'', d)::date else d end, d desc\n),\nr as (';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.pos_history() is not the known body'; end if;
    execute replace(f, o, n);
  end if;

  f := pg_get_functiondef('dash.pos_board()'::regprocedure);
  if strpos(f, 'pos_beside') = 0 then
    o := 'jsonb_agg(r order by (r->>''ord'')::int)'; n := 'jsonb_agg(dash.pos_beside(r) order by (r->>''ord'')::int)';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.pos_board() is not the known body'; end if;
    execute replace(f, o, n);
  end if;

  f := pg_get_functiondef('dash.positioning_extremes()'::regprocedure);
  if strpos(f, 'pos_beside') = 0 then
    o := 'from dash.pos_rows() r'; n := 'from (select dash.pos_beside(q) r from dash.pos_rows() q) b';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.positioning_extremes() is not the known body'; end if;
    f := replace(f, o, n);
    o := E'\n                  r->>''read'',\n';
    n := E'\n                  r->>''read'',\n'
      || E'                  case when r ? ''fut'' then ''futures only '' || rtrim(to_char(round((r->''fut''->>''v'')::numeric, 2), ''FMSG999,999,999,999,990.99''), ''.'')\n'
      || E'                    || coalesce('' (3y pct '' || round((r->''fut''->>''pct'')::numeric * 100) || '')'', '''')\n'
      || E'                    || case when (r->>''split'')::boolean then '' ON THE OTHER SIDE'' else '''' end end,\n';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.positioning_extremes() is not the known body'; end if;
    f := replace(f, o, n);
    o := 'coalesce((r->>''div'')::int, 0) <> 0)'; n := 'coalesce((r->>''div'')::int, 0) <> 0 or coalesce((r->>''split'')::boolean, false))';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.positioning_extremes() is not the known body'; end if;
    f := replace(f, o, n);
    o := 'never a crowd view.'''; n := 'never a crowd view. CFTC and ICE Brent rows count futures and options (delta equivalents); the futures-only count stands beside them.''';
    if (length(f) - length(replace(f, o, ''))) <> length(o) then raise exception '078: dash.positioning_extremes() is not the known body'; end if;
    execute replace(f, o, n);
  end if;
end $do$;

commit;
