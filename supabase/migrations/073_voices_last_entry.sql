-- 073: the Voices counts stop at the last day that has an entry (his card, 31 Dec 2026: "Keep, marked as paused").
-- No entry has come in since 22 Dec 2026, but the 7-day counts kept rolling and reached 0 for every market on 29 Dec, which read as
-- "nobody has a view". The crowd table is now the one of the last day with entries, and the page gets that day as 'last_entry'.
-- With entries coming in again nothing differs from before. Changes no row. Undo: run dash_voices from 007 again.
create or replace function public.dash_voices(p_scope text default 'all') returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
declare v_live boolean := coalesce(p_scope, 'all') = 'live';
        v_sc text := case when coalesce(p_scope, 'all') = 'live' then 'live' else 'all' end;
        v_today date := (now() at time zone 'Asia/Singapore')::date;
        v_wk0 date;
        v_last date;
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  select max(stance_date) into v_last from stance.entries where stance_date <= v_today;
  v_wk0 := date_trunc('week', v_today)::date;   -- this Monday, SGT
  return jsonb_build_object(
    'scope', v_sc,
    'last_entry', v_last,
    'coverage', dash.voice_coverage(v_live),
    'leaders', dash.voice_leaders(v_live),
    'crowd', (select coalesce(jsonb_agg(jsonb_build_object('series', c.series_id, 'name', m.name, 'd', c.d, 'bulls', c.bulls, 'bears', c.bears,
          'voices', c.voices, 'voices30', c.voices30, 'one_sided', round(c.one_sided, 2), 'share', round(c.share, 3), 'tot', c.tot,
          'pct', round(c.pct_hist, 2), 'one_sided_flag', c.one_sided_flag, 'extreme', c.extreme,
          'up_lbl', coalesce(sm.up_lbl, 'up'), 'dn_lbl', coalesce(sm.dn_lbl, 'down'),
          'path', (select jsonb_agg(jsonb_build_array(gd::date, coalesce(p.bulls, 0), coalesce(p.bears, 0)) order by gd)
                   from generate_series(c.d - 29, c.d, interval '1 day') gd
                   left join dash.crowd_daily p on p.scope = c.scope and p.series_id = c.series_id and p.d = gd::date))
        order by c.voices desc, c.series_id), '[]')
      from dash.crowd_daily c left join msd.series m on m.series_id = c.series_id left join dash.series_meta sm on sm.series_id = c.series_id
      where c.scope = v_sc and c.d = least((select max(d) from dash.crowd_daily where scope = v_sc), v_last) and c.voices30 > 0),
    'flags', dash.crowd_events(v_sc),
    -- the last eight Monday weeks (SGT), the current one to date, every topic seen in them, zeros included
    'attention', (select coalesce(jsonb_agg(jsonb_build_object('wk', w.wk, 'topic', t.topic, 'voices', coalesce(a.n, 0),
          'partial', w.wk = v_wk0, 'days', least(7, v_today - w.wk + 1)) order by w.wk, t.topic), '[]')
      from (select x::date wk from generate_series(v_wk0 - 49, v_wk0, interval '7 days') x) w
      cross join (select distinct topic from stance.entries where stance_date >= v_wk0 - 49 and stance_date <= v_today) t
      left join (
        select date_trunc('week', e.stance_date)::date wk, e.topic,
               count(distinct coalesce(va.voice_key, lower(regexp_replace(btrim(s.name), '\s+', ' ', 'g')))) n
        from stance.entries e join stance.speakers s using (speaker_id) left join dash.voice_alias va on va.speaker_id = s.speaker_id
        where e.stance_date >= v_wk0 - 49 and e.stance_date <= v_today group by 1, 2) a on a.wk = w.wk and a.topic = t.topic));
end $$;
