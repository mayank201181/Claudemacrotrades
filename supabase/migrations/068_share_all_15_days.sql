-- 068: an approval on the whole-dashboard link (/?view=all&k=<key>, 030, 067) ends 15 days after the code was entered (his ask,
-- 28 Dec 2026, 20:00 SGT: "after 15 days they would again need to ask me a code").
--
--   dash.trade_access.days  how many days an approval of this row lasts, counted from approved_at; null = no end.
--   dash.all_device_ok      the one test of a device on this link: approved, and its days not over. Every read asks it.
--   dash_all_access         gives a new device 15 days. When a device whose days are over opens the link, its row goes back to
--                           waiting with a new code, which the owner gets by mail and in his list like any other. A revoked
--                           or locked row stays as it is and gets no code.
--   dash_trade_access_set   Allow starts the days again (it kept the first approval date).
--   dash_trade_access_list  also says when an approval ends, and whether it has.
--   a52_chart_access        asks the same test (made on the live database only, not by a migration, so changed only where it exists).
--
-- No end: the one-tab links (trades, th, scan), and the reader "Astra (ChatGPT) read only", through which the desk's own checks
-- read the dashboard. dash_all_unlock is unchanged: it stamps approved_at, which starts the 15 days.
-- Safe to run twice. Undo: run dash_share_all from 067, dash_all_access from 035, and dash_trade_access_list and
-- dash_trade_access_set from 027 again; the column can stay.
begin;

alter table dash.trade_access add column if not exists days integer check (days > 0);
update dash.trade_access set days = 15
  where days is null and name like '% · whole dashboard'
    and not (name = 'Astra (ChatGPT) read only · whole dashboard' and requested_at < '2026-12-28');

create or replace function dash.all_device_ok(p_device text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select exists (select 1 from dash.trade_access where id = md5('all:' || coalesce(p_device, '')) and state = 'approved'
                   and (days is null or approved_at > now() - make_interval(days => days)));
$$;
revoke all on function dash.all_device_ok(text) from public, anon, authenticated;

create or replace function public.dash_all_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('all:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
begin
  if not dash.all_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code, days) values (rid, nm || ' · whole dashboard', dash.share_code(), 15);
    return 'pending';
  end if;
  if r.state = 'approved' then
    if not dash.all_device_ok(p_device) then
      update dash.trade_access set state = 'pending', code = dash.share_code(), tries = 0, requested_at = now(), mailed_at = null where id = r.id;
      return 'pending';
    end if;
    update dash.trade_access set visits = visits + case when last_seen < now() - interval '30 minutes' then 1 else 0 end, last_seen = now() where id = r.id;
  end if;
  return r.state;
end $$;

-- As in 067, with the device test above.
create or replace function public.dash_share_all(p_k text, p_device text, p_fn text, p_args jsonb default '{}') returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare a jsonb := coalesce(p_args, '{}'); out jsonb;
begin
  if not dash.all_key_ok(p_k) or not dash.all_device_ok(p_device) then raise exception 'not authorised'; end if;
  if p_fn is null or p_fn not in ('dash_index', 'dash_digest', 'dash_trades', 'dash_feed_index', 'dash_feed', 'dash_feed_of', 'dash_questions',
      'dash_voices', 'dash_voice', 'dash_review', 'dash_drivers', 'dash_positioning', 'dash_positioning_series', 'dash_trend',
      'dash_debates', 'dash_grok_live', 'dash_source_lists', 'dash_source_list', 'dash_theme_pages', 'dash_theme_page',
      'dash_edition_compare', 'dash_research')
  then raise exception 'not shared'; end if;
  perform set_config('dash.share_all', 'on', true);
  out := case p_fn
    when 'dash_index'              then public.dash_index()
    when 'dash_digest'             then public.dash_digest(a->>'p_model', (a->>'p_d')::date)
    when 'dash_trades'             then public.dash_trades(a->>'p_model')
    when 'dash_feed_index'         then public.dash_feed_index(a->>'p_family')
    when 'dash_feed'               then public.dash_feed(a->>'p_family', (a->>'p_d')::date)
    when 'dash_feed_of'            then public.dash_feed_of(a->>'p_family', (a->>'p_d')::date,
                                          array(select jsonb_array_elements_text(case when jsonb_typeof(a->'p_sources') = 'array' then a->'p_sources' else '[]' end)),
                                          coalesce((a->>'p_text')::boolean, true))
    when 'dash_questions'          then public.dash_questions()
    when 'dash_voices'             then public.dash_voices(a->>'p_scope')
    when 'dash_voice'              then public.dash_voice(a->>'p_voice', a->>'p_scope')
    when 'dash_review'             then public.dash_review()
    when 'dash_drivers'            then public.dash_drivers((a->>'p_as_of')::date)
    when 'dash_positioning'        then public.dash_positioning()
    when 'dash_positioning_series' then public.dash_positioning_series(a->>'p_series')
    when 'dash_trend'              then public.dash_trend((a->>'p_run_date')::date)
    when 'dash_debates'            then public.dash_debates()
    when 'dash_grok_live'          then public.dash_grok_live((a->>'p_before')::timestamptz, (a->>'p_limit')::int)
    when 'dash_source_lists'       then public.dash_source_lists()
    when 'dash_source_list'        then public.dash_source_list(a->>'p_family', (a->>'p_d')::date)
    when 'dash_theme_pages'        then public.dash_theme_pages()
    when 'dash_theme_page'         then public.dash_theme_page(a->>'p_model', (a->>'p_d')::date, coalesce(a->>'p_effort', ''))
    when 'dash_edition_compare'    then public.dash_edition_compare()
    when 'dash_research'           then public.dash_research()
  end;
  perform set_config('dash.share_all', 'off', true);
  return dash.share_clean(out);
end $$;

create or replace function public.dash_trade_access_list() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'state', state, 'tries', tries,
            'code', case when state = 'pending' then code end, 'requested', requested_at, 'last', last_seen, 'visits', visits,
            'ends', case when state = 'approved' then approved_at + make_interval(days => days) end,
            'over', state = 'approved' and days is not null and coalesce(approved_at + make_interval(days => days) <= now(), true))
            order by (state = 'pending') desc, last_seen desc), '[]') from dash.trade_access);
end $$;

create or replace function public.dash_trade_access_set(p_id text, p_state text) returns void
language plpgsql volatile security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or p_state not in ('approved', 'revoked') then raise exception 'not authorised'; end if;
  update dash.trade_access set state = p_state,
         approved_at = case when p_state = 'approved' and (days is not null or approved_at is null) then now() else approved_at end where id = p_id;
end $$;

do $do$
declare
  f regprocedure := to_regprocedure('public.a52_chart_access(text,text)');
  was text; made text;
begin
  if f is null then return; end if;
  was := pg_get_functiondef(f);
  if strpos(was, 'dash.all_device_ok(p_device)') > 0 then return; end if;
  made := regexp_replace(was, 'exists\s*\(\s*select 1 from dash\.trade_access t\s+where t\.id = md5\(''all:'' \|\| p_device\) and t\.state = ''approved''\s*\)', 'dash.all_device_ok(p_device)');
  if made = was then raise exception 'a52_chart_access is not as expected'; end if;
  execute made;
end $do$;

commit;
-- Check: tests true, no_end = 1 (the Astra reader), with_end = the others, chart true or null.
select (select strpos(prosrc, 'dash.all_device_ok(p_device)') > 0 from pg_proc where oid = 'public.dash_share_all(text,text,text,jsonb)'::regprocedure) as tests,
       (select count(*) from dash.trade_access where name like '% · whole dashboard' and days is null) as no_end,
       (select count(*) from dash.trade_access where name like '% · whole dashboard' and days = 15) as with_end,
       (select strpos(prosrc, 'dash.all_device_ok(p_device)') > 0 from pg_proc where oid = to_regprocedure('public.a52_chart_access(text,text)')) as chart;
