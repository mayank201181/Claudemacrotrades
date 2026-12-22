-- 052: say "most in 3 years" only when it is true (22 Dec 2026).
-- 009 wrote "most long", "biggest outflow" or "least short ... in 3 years" for every reading at or beyond the 90th or
-- 10th percentile. On 22 Dec none of the ten such lines in the feed was a 3-year extreme. A reading that others beat now
-- says so with its rank: "among the most short WTI in 3 years (11th of 158 readings)". The words rules R02 and R09 match
-- on ("most long", "biggest outflow", "options price the most", ...) stay, so the same rows trigger the same rules.
-- A flow whose extreme runs against its own sign is a small one: "smallest outflow", never "biggest inflow".
-- Only the text of "read" changes; every number, flag and row stays as 009 computes it.
-- The block edits the live function in place, refuses an unknown one, and does nothing the second time.
do $do$
declare
  s text := (select prosrc from pg_proc where oid = 'dash.pos_rows()'::regprocedure);
  a int; b int;
  old_cols text := 'st.n3, st.mu, st.sd, st.p10,';
  old_from text := E'\nfrom e\norder by ord;';
begin
  if position('ranked' in s) > 0 then raise notice '052 is already applied'; return; end if;
  if md5(s) <> '76362df095389822f04b40c94ecd879e' then raise exception '052: dash.pos_rows() is not the 009 body, nothing changed'; end if;
  s := replace(s, old_cols, 'st.n3, st.lo, st.eq, st.mu, st.sd, st.p10,');
  a := position('      when kind = ''official'' then' in s);
  b := position('    case when coalesce(div, 0) = 0 then null' in s);
  s := left(s, a - 1) || $new$      when kind = 'official' then case when basis = 'change' then among || case when ext > 0 then 'biggest rise' else 'biggest fall' end || plural || ' in 3 years' || ranked
                                       else case when ext > 0 then 'top decile of its 3-year range' else 'bottom decile of its 3-year range' end end
      when kind = 'basis' then 'leveraged funds ' || among || case when ext > 0 then 'least short in 3 years' || ranked || ': basis trade shrinking'
                                                              else 'most short in 3 years' || ranked || ': basis trade ' || case when beyond > 0 then 'near' else 'at' end || ' its largest' end
      when kind = 'flow' and sign(x) = -ext then among || 'smallest ' || case when lean * ext > 0 then 'outflow' || plural || ' from ' else 'inflow' || plural || ' to ' end || asset || ' in 3 years' || ranked
      when kind = 'flow' then among || 'biggest ' || case when lean * ext > 0 then 'inflow' || plural || ' to ' else 'outflow' || plural || ' from ' end || asset || ' in 3 years' || ranked
      when kind = 'leverage' then 'margin debt ' || case when lean * ext > 0 then 'rising ' else 'falling ' end || among || 'fastest in 3 years' || ranked
      when kind = 'sentiment' then among || case when lean * ext > 0 then 'most bullish on ' else 'most bearish on ' end || asset || ' in 3 years' || ranked
      when kind = 'skew' then 'options price the most ' || asset || case when lean * ext > 0 then ' upside' else ' downside' end || ' in 3 years'
                              || case when beyond > 0 then ' except for ' || beyond || ' of ' || n3 || ' readings' else '' end
      when kind = 'pricing' then 'offshore ' || asset || ' ' || among || case when lean * ext > 0 then 'richest' else 'cheapest' end || ' to onshore in 3 years' || ranked
      -- spec / retail: the net side, and whether the extreme is toward it ("most long") or away from it ("least long")
      else case when kind = 'retail' then 'retail ' else '' end || among
           || case when not centred or v = 0 or lean * sign(v) = lean * ext then case when lean * ext > 0 then 'most long ' else 'most short ' end
                   when lean * sign(v) > 0 then 'least long ' else 'least short ' end || asset || ' in 3 years' || ranked end,
$new$ || substr(s, b);
  -- beyond = readings in the 3-year window that are more extreme than the latest one.
  s := replace(s, old_from, $new$
from e
cross join lateral (select case when ext > 0 then n3 - lo - eq when ext < 0 then lo end beyond) k
cross join lateral (select case when beyond > 0 then 'among the ' else '' end among, case when beyond > 0 then 's' else '' end plural,
                           case when beyond > 0 then ' (' || to_char(beyond + 1, 'FM9990th') || ' of ' || n3 || ' readings)' else '' end ranked) w
order by ord;$new$);
  execute format('create or replace function dash.pos_rows() returns setof jsonb language sql stable security definer '
                 || 'set search_path = dash, msd, public set jit = off as %L', s);
end $do$;

-- Read-back: a line without "readings" must have pct 0 or 1 (or tie with the 3-year extreme).
select r->>'id' as id, round((r->>'pct')::numeric, 3) as pct, r->>'read' as read
  from dash.pos_rows() r
 where r->>'read' like '%in 3 years%'
 order by (r->>'ord')::int;
