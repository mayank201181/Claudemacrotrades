-- 067: the whole-dashboard link (/?view=all&k=<key>, 030) shows what the owner sees when he signs in (his ask, 28 Dec 2026,
-- 19:26 and 19:29 SGT: a link for a friend's feedback, and "this is opening an older version of MacroDesk, not the new
-- version"). The key, the name and code gate, the approved devices, the code mail and Revoke are untouched.
--
--   dash_share_all   also calls dash_feed_of (News, a page per writer), dash_debates (Themes), dash_grok_live (Grok),
--                    dash_source_lists and dash_source_list (the readers' lists), dash_theme_pages, dash_theme_page and
--                    dash_edition_compare (Older pages, Comparison) and dash_research (Studies). It still calls only the
--                    functions it names: no visitor or code list, no write, no Historical data. A new read function of the
--                    dashboard goes on this list too, or a visitor's tab stays empty (tests/share_all_parity.cjs checks).
--   dash_feed, dash_feed_index, dash_feed_of, dash_debates, dash_grok_live
--                    no longer hold pages back from that link. Only dash_share_all sets the flag they looked at.
--   dash.share_clean every answer to the link goes through it: a Gmail message id becomes a hash, a link into the owner's
--                    own Gmail, Drive, Docs or Slack becomes plain text, and his sign-in address is taken out.
--
-- The one-tab links (themes, th, grok, trades, scan, countries, ...) have functions of their own (dash_share_feed and
-- others) that still leave out the '_writer' pages through dash.owner_source(); nothing here changes them.
-- Safe to run twice. Undo: run dash_share_all from 030, dash_feed, dash_feed_index and dash_grok_live from 060,
-- dash_debates from 062 and dash_feed_of from 066 again; dash.share_clean can then be dropped.
begin;

create or replace function dash.share_clean(j jsonb) returns jsonb
language plpgsql stable set search_path = dash, public as $$
declare t text := j::text; e text;
begin
  if t is null then return j; end if;
  -- The page tells two mails apart by this id, so it stays unique.
  if strpos(t, '"gmail_id": "') > 0 then
    select string_agg(case when o = 1 then p else '"gmail_id": "' || md5(split_part(p, '"', 1)) || substr(p, strpos(p, '"')) end, '' order by o)
      into t from unnest(string_to_array(t, '"gmail_id": "')) with ordinality x(p, o);
  end if;
  -- The opening tag goes and the words stay (a closing tag without its opening one is ignored). Never past the end of a JSON string.
  if t ~* '(?:(?:mail|drive|docs)\.google|\.slack)\.com' then
    t := regexp_replace(t, '<a\M(?:[^<>"\\]|\\.)*(?:(?:mail|drive|docs)\.google|\.slack)\.com(?:[^<>"\\]|\\.)*>', '', 'gi');
    t := regexp_replace(t, 'https?://(?:(?:mail|drive|docs)\.google|[a-z0-9-]+\.slack)\.com[^\s"\\<>]*', '', 'gi');
  end if;
  for e in select jsonb_array_elements_text(value) from dash.config where key = 'allowed_emails' loop
    if length(e) > 5 and strpos(lower(t), lower(e)) > 0 then
      t := regexp_replace(t, regexp_replace(e, '([^a-zA-Z0-9])', '\\\1', 'g'), 'the desk', 'gi');
    end if;
  end loop;
  return t::jsonb;
end $$;
revoke all on function dash.share_clean(jsonb) from public, anon, authenticated;

create or replace function public.dash_feed(p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(to_jsonb(f) - 'stances' order by f.source, f.sent_at), '[]')
          from dash.feeds f where family = p_family and d = p_d);
end $$;

create or replace function public.dash_feed_index(p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds where family = p_family group by d) x);
end $$;

create or replace function public.dash_feed_of(p_family text, p_d date, p_sources text[], p_text boolean default true) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(case when p_text then to_jsonb(f) - 'stances' else to_jsonb(f) - 'stances' - 'sections' - 'intro'
                                           || jsonb_build_object('has_text', length(coalesce(f.intro, '')) + length(f.sections::text) > 300) end
                                    order by f.source, f.sent_at), '[]')
          from dash.feeds f where family = p_family and d = p_d and source = any(p_sources));
end $$;

create or replace function public.dash_debates() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'built_at', built_at) from dash.debates order by d desc limit 1);
end $$;

create or replace function public.dash_grok_live(p_before timestamptz default null, p_limit int default 25) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('gmail_id', f.gmail_id, 'family', f.family, 'source', f.source, 'd', f.d,
              'subject', f.subject, 'sent_at', f.sent_at, 'parsed_at', f.parsed_at,
              'sections', case when f.family = 'groklive' then f.sections else '[]'::jsonb end) order by f.sent_at desc, f.gmail_id), '[]')
          from (select * from dash.feeds where family in ('groklive', 'grok') and sent_at is not null
                   and (p_before is null or sent_at < p_before)
                 order by sent_at desc, gmail_id limit least(greatest(coalesce(p_limit, 25), 1), 100)) f);
end $$;

-- As in 030, with the longer list, the name checked before the flag is set, and every answer cleaned.
create or replace function public.dash_share_all(p_k text, p_device text, p_fn text, p_args jsonb default '{}') returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare a jsonb := coalesce(p_args, '{}'); out jsonb;
begin
  if not dash.all_key_ok(p_k)
     or not exists (select 1 from dash.trade_access where id = md5('all:' || coalesce(p_device, '')) and state = 'approved')
  then raise exception 'not authorised'; end if;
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
grant execute on function public.dash_share_all(text, text, text, jsonb) to anon, authenticated;

commit;
-- Check: functions 6, clean true (id hashed, private link and address gone), closed false (nobody is let in without the link).
select (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
         where (n.nspname, p.proname) in (('dash','share_clean'), ('public','dash_share_all'), ('public','dash_feed'), ('public','dash_feed_index'),
                                          ('public','dash_debates'), ('public','dash_grok_live'))) as functions,
       dash.share_clean('[{"gmail_id": "abc", "html": "x <a href=\"https://mail.google.com/mail/#all/abc\">Email</a> y"}]')
         = jsonb_build_array(jsonb_build_object('gmail_id', md5('abc'), 'html', 'x Email</a> y')) as clean,
       dash.allowed() as closed;
