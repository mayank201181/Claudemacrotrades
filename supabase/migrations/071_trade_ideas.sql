-- 071: the Trade ideas tab (owner's ask, 30 Dec 2026, 15:21 SGT): cash and plain vanilla option ideas of two models, 2 days to 3
-- months, with entry, stop, target and reasons. The old books and tables are not touched.
--   dash.trade_ideas      one row an idea: body = what the model handed in, s = prices and state, log = its changes of mind
--   dash.trade_rounds     one row a model and round (morning, night), also when it put on nothing
--   dash.trade_ideas_key  SHA-256 and end date of the upload key; to close the door delete the row
--   dash_ideas()          the read for the tab: the owner, and the whole-dashboard link
-- Writing goes only through the edge function dash-ideas, which also runs hourly. Rules: supabase/functions/_shared/ideas.ts.
-- It only adds, except dash_share_all, which is 068's with one more name. Safe to run twice.
create table if not exists dash.trade_ideas (
  model      text not null check (model in ('fable', 'neon', 'test')),
  n          int  not null check (n > 0),
  uid        text not null,
  d          date not null,
  round      text not null check (round in ('morning', 'night')),
  status     text not null default 'waiting' check (status in ('waiting', 'open', 'closed', 'void')),
  body       jsonb not null check (jsonb_typeof(body) = 'object'),
  s          jsonb not null default '{}' check (jsonb_typeof(s) = 'object'),
  log        jsonb not null default '[]' check (jsonb_typeof(log) = 'array'),
  posted_at  timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (model, n),
  unique (model, uid)
);
create table if not exists dash.trade_rounds (
  model text not null, d date not null, round text not null, at timestamptz not null default now(),
  note text not null default '', fresh int not null default 0, changed int not null default 0,
  primary key (model, d, round)
);
create table if not exists dash.trade_ideas_key (
  id         int primary key default 1 check (id = 1),
  key_sha256 text not null check (key_sha256 ~ '^[0-9a-f]{64}$'),
  valid_till timestamptz not null
);
alter table dash.trade_ideas enable row level security;
alter table dash.trade_rounds enable row level security;
alter table dash.trade_ideas_key enable row level security;
revoke all on dash.trade_ideas, dash.trade_rounds, dash.trade_ideas_key from public, anon, authenticated;

create or replace function public.dash_ideas() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return jsonb_build_object(
    'ideas', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'n', n, 'd', d, 'round', round, 'status', status, 'body', body, 's', s, 'log', log,
                'posted', posted_at) order by posted_at desc, n desc), '[]') from dash.trade_ideas where model <> 'test'),
    'rounds', (select coalesce(jsonb_agg(to_jsonb(r) order by r.at desc), '[]') from (select * from dash.trade_rounds where model <> 'test' order by at desc limit 20) r));
end $$;
revoke all on function public.dash_ideas() from public, anon;
grant execute on function public.dash_ideas() to authenticated;

-- As in 068, with dash_ideas.
create or replace function public.dash_share_all(p_k text, p_device text, p_fn text, p_args jsonb default '{}') returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare a jsonb := coalesce(p_args, '{}'); out jsonb;
begin
  if not dash.all_key_ok(p_k) or not dash.all_device_ok(p_device) then raise exception 'not authorised'; end if;
  if p_fn is null or p_fn not in ('dash_index', 'dash_digest', 'dash_trades', 'dash_feed_index', 'dash_feed', 'dash_feed_of', 'dash_questions',
      'dash_voices', 'dash_voice', 'dash_review', 'dash_drivers', 'dash_positioning', 'dash_positioning_series', 'dash_trend',
      'dash_debates', 'dash_ideas', 'dash_grok_live', 'dash_source_lists', 'dash_source_list', 'dash_theme_pages', 'dash_theme_page',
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
    when 'dash_ideas'              then public.dash_ideas()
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

-- Twice an hour: at 12 past, FX hours are complete; at 42 past, the hours of quotes that come 15 to 20 minutes late, and of markets that open on the half hour.
select cron.schedule('dash-ideas-hourly', '12,42 * * * *', $$
  select net.http_post(
    url := 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-ideas',
    body := jsonb_build_object('token', (select value #>> '{}' from dash.config where key = 'ingest_token')),
    timeout_milliseconds := 60000);
$$);
