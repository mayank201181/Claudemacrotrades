-- The whole-dashboard link after 067 and 068 (an approval ends after 15 days), as the anon role on a scratch Postgres. Run: bash tests/share_all_db.sh
-- Every name, key, address and page below is made up.
\set ON_ERROR_STOP 1
\set QUIET 1
set client_min_messages = warning;
create role anon nologin; create role authenticated nologin; create role service_role nologin;
create schema auth;
create table auth.users (id uuid primary key, email text, email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('t.uid', true), '')::uuid $$;
create function auth.jwt() returns jsonb language sql stable as $$ select '{}'::jsonb $$;
grant usage on schema auth to anon, authenticated;
\pset tuples_only on
\pset format unaligned
\o /dev/null
\ir ../supabase/migrations/001_dash.sql
\ir ../supabase/migrations/003_feeds.sql
\ir ../supabase/migrations/004_confirmed_email.sql
\ir ../supabase/migrations/023_share_links.sql
\ir ../supabase/migrations/024_share_grok.sql
\ir ../supabase/migrations/025_country_visitors.sql
\ir ../supabase/migrations/026_share_strip_cards.sql
\ir ../supabase/migrations/027_share_trades.sql
\ir ../supabase/migrations/030_share_all.sql
\ir ../supabase/migrations/031_share_scan.sql
\ir ../supabase/migrations/035_share_code_length.sql
\ir ../supabase/migrations/043_share_themes_code.sql
\ir ../supabase/migrations/044_share_themes_gemini.sql
\ir ../supabase/migrations/045_intraday_feeds.sql
\ir ../supabase/migrations/046_deep_dive_feed.sql
\ir ../supabase/migrations/047_research_tab.sql
\ir ../supabase/migrations/050_edition_compare.sql
\ir ../supabase/migrations/053_themes_test.sql
\ir ../supabase/migrations/054_themes_test_models.sql
\ir ../supabase/migrations/055_theme_pages.sql
\ir ../supabase/migrations/056_theme_pages_effort.sql
\ir ../supabase/migrations/058_antigravity_hybrids.sql
\ir ../supabase/migrations/059_source_lists.sql
\ir ../supabase/migrations/060_grok_live.sql
\ir ../supabase/migrations/062_debates.sql
\ir ../supabase/migrations/064_reader_lists.sql
\ir ../supabase/migrations/065_six_writers.sql
\ir ../supabase/migrations/066_feed_of.sql
\o

-- The older reads of 030 whose own migrations are not needed here.
create function public.dash_questions() returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_voices(p_scope text) returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_voice(p_voice text, p_scope text) returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_review() returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_drivers(p_as_of date) returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_positioning() returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_positioning_series(p_series text) returns jsonb language sql as $$ select '{}'::jsonb $$;
create function public.dash_trend(p_run_date date) returns jsonb language sql as $$ select '{}'::jsonb $$;

create function public.t_ok(p boolean, what text) returns text language plpgsql as $$
begin if p is not true then raise exception 'FAIL %', what; end if; return 'ok ' || what; end $$;
grant execute on function public.t_ok(boolean, text) to public;
create function public.t_err(q text) returns text language plpgsql as $$
begin execute q; return 'served'; exception when others then return sqlerrm; end $$;
grant execute on function public.t_err(text) to public;

-- ---------- made-up pages ----------
insert into auth.users values ('00000000-0000-0000-0000-000000000001', 'Owner.Person+desk@example.com', now());
insert into dash.config (key, value) values ('allowed_emails', '["owner.person+desk@example.com"]') on conflict (key) do update set value = excluded.value;
insert into dash.config (key, value) values ('research_tab', '{"studies": [{"id": "C1"}]}') on conflict (key) do update set value = excluded.value;
insert into dash.feeds (gmail_id, family, source, d, subject, sent_at, intro, sections, stances) values
 ('id-opus-1', 'takeaways', 'opus_writer', '2026-12-28', 'SIX WRITERS [Opus]', '2026-12-28 04:00+00', '',
  jsonb_build_array(jsonb_build_object('title', '', 'html', '<p>Yen <a href="https://mail.google.com/mail/?authuser=owner.person+desk@example.com#all/thread-f:1" target="_blank">Email 1</a>, <a href="https://www.example.org/a?b=1&c=2">Public</a> and <a class="x" href="https://drive.google.com/file/d/1/view">Drive</a>.</p>' || E'\n' || '<p>Bare https://docs.google.com/document/d/1/edit then text, "quoted" \ kept. Sent to Owner.Person+Desk@example.com only.</p>')), 'secret stance'),
 ('id-opus-2', 'takeaways', 'opus_writer', '2026-12-28', 'SIX WRITERS [Opus] again', '2026-12-28 06:00+00', '', '[{"title": "", "html": "second"}]', null),
 ('id-carbon', 'takeaways', 'carbon', '2026-12-28', 'CARBON', '2026-12-28 02:00+00', '', '[{"title": "", "html": "carbon"}]', null),
 ('id-live', 'groklive', 'finds', '2026-12-28', 'GROK FINDS', '2026-12-28 05:00+00', '', '[{"title": "", "html": "live"}]', null),
 ('id-morning', 'grok', 'grokbot', '2026-12-28', 'GROK FULL', '2026-12-28 01:00+00', '', '[{"title": "", "html": "morning"}]', null);
insert into dash.debates (d, payload) values ('2026-12-27', '{"themes": [{"k": "old"}]}'), ('2026-12-28', '{"themes": [{"k": "bonds", "u": "https://mail.google.com/mail/u/0/#all/1", "v": "<a href=unfinished"}, {"k": "https://mail.google.com/x"}]}');
insert into dash.source_lists (d, family, payload) values ('2026-12-28', 'youtube_grok', '{"groups": []}');
insert into dash.theme_pages (d, model, effort, payload) values ('2026-12-24', 'opus', 'max', '{"items": []}');
insert into dash.edition_compare (d, payload) values ('2026-12-25', '{"read": []}');

select value #>> '{}' as ka from dash.config where key = 'share_all_key' \gset
select value #>> '{}' as kth from dash.config where key = 'share_themes_key' \gset
\set dev  'device-all-approved-000000000001'
\set wait 'device-all-waiting-0000000000002'
\set gone 'device-all-revoked-0000000000003'
\set scan 'device-scan-only-00000000000004'
insert into dash.trade_access (id, name, code, state) values
 (md5('all:' || :'dev'), 'Ann · whole dashboard', 'AAAAAAAA', 'approved'), (md5('all:' || :'wait'), 'Bob · whole dashboard', 'BBBBBBBB', 'pending'),
 (md5('all:' || :'gone'), 'Cy · whole dashboard', 'CCCCCCCC', 'revoked'), (md5('scan:' || :'scan'), 'Dee · Technicals scan', 'DDDDDDDD', 'approved');

-- ---------- before 067: the old view ----------
set role anon;
select t_ok(public.dash_share_all(:'ka', :'dev', 'dash_feed_index', '{"p_family": "takeaways"}') = '[{"d": "2026-12-28", "sources": ["carbon"]}]', 'before: the writers are held back');
select t_ok(t_err(format('select public.dash_share_all(%L, %L, ''dash_debates'')', :'ka', :'dev')) = 'not shared', 'before: Themes is refused');
reset role;
create table public.t_acl as select oid::regprocedure::text f, proacl::text a from pg_proc where proname ~ '^dash_';
create table public.t_share as select oid::regprocedure::text f, md5(pg_get_functiondef(oid)) h from pg_proc where proname ~ '^dash_(share_(?!all)|trades_|th_|scan_|all_|country_|trade_access)' or proname in ('allowed', 'owner_source', 'all_key_ok');

-- ---------- 067, twice ----------
\o /dev/null
\ir ../supabase/migrations/067_share_all_current.sql
\o
\ir ../supabase/migrations/067_share_all_current.sql
select t_ok((select bool_and(p.proacl::text is not distinct from t.a) from t_acl t join pg_proc p on p.oid::regprocedure::text = t.f), 'who may call each function is unchanged');
select t_ok((select bool_and(md5(pg_get_functiondef(p.oid)) = t.h) and count(*) > 12 from t_share t join pg_proc p on p.oid::regprocedure::text = t.f), 'the gate, the code list and the other links'' functions are unchanged');

-- ---------- the approved visitor ----------
set role anon;
create temp table j (k text, v jsonb);
insert into j select f, public.dash_share_all(:'ka', :'dev', f, a::jsonb) from (values
 ('dash_index', '{}'), ('dash_feed_index', '{"p_family": "takeaways"}'), ('dash_feed_of', '{"p_family": "takeaways", "p_d": "2026-12-28", "p_sources": ["opus_writer"], "p_text": true}'),
 ('dash_debates', '{}'), ('dash_grok_live', '{"p_before": null, "p_limit": 25}'), ('dash_source_lists', '{}'), ('dash_source_list', '{"p_family": "youtube_grok", "p_d": "2026-12-28"}'),
 ('dash_theme_pages', '{}'), ('dash_theme_page', '{"p_model": "opus", "p_d": "2026-12-24", "p_effort": "max"}'), ('dash_edition_compare', '{}'), ('dash_research', '{}')) x(f, a);
select t_ok((select v->0->'sources' from j where k = 'dash_feed_index') = '["carbon", "opus_writer"]', 'News: the writers are on the list');
select t_ok((select jsonb_array_length(v) = 2 and v->0->>'gmail_id' = md5('id-opus-1') and v->1->>'gmail_id' = md5('id-opus-2') from j where k = 'dash_feed_of'), 'News: one writer''s two mails, ids hashed and different');
select t_ok((select not (v->0 ? 'stances') from j where k = 'dash_feed_of'), 'News: no stances');
select t_ok((select v->0->'sections'->0->>'html' from j where k = 'dash_feed_of') =
  '<p>Yen Email 1</a>, <a href="https://www.example.org/a?b=1&c=2">Public</a> and Drive</a>.</p>' || E'\n' || '<p>Bare  then text, "quoted" \ kept. Sent to the desk only.</p>', 'News: private links and the address are out, the text and public links stay');
select t_ok((select v->>'d' = '2026-12-28' and v->'themes' = '[{"k": "bonds", "u": "", "v": "<a href=unfinished"}, {"k": ""}]' from j where k = 'dash_debates'), 'Themes: the newest day; a cut-off tag does not swallow the next field');
select t_ok((select jsonb_array_length(v) = 2 and v->0->>'source' = 'finds' and v->0->'sections'->0->>'html' = 'live' and v->1->'sections' = '[]' and v->0->>'gmail_id' = md5('id-live') from j where k = 'dash_grok_live'), 'Grok: the live list');
select t_ok((select jsonb_array_length(public.dash_share_all(:'ka', :'dev', 'dash_grok_live', '{"p_before": "2026-12-28T05:00:00+00:00", "p_limit": 5}')) = 1), 'Grok: Show earlier');
select t_ok((select bool_and(v is not null and v <> '[]') from j), 'every call answered: ' || (select count(*) from j));
select t_ok((public.dash_share_all(:'ka', :'dev', 'dash_feed_of', '{"p_family": "takeaways", "p_d": "2026-12-28", "p_sources": ["opus_writer"], "p_text": false}'))->0 ? 'has_text', 'the delivery line''s short answer');
select t_ok(public.dash_share_all(:'ka', :'dev', 'dash_feed_of', '{"p_family": "takeaways", "p_d": "2026-12-28"}') = '[]', 'no sources named: nothing');
select t_ok((select bool_and(v::text !~* 'owner\.person|mail\.google|drive\.google|docs\.google|id-(opus|live|carbon|morning)') from j), 'nothing private in any answer');

-- ---------- everyone else ----------
select t_ok(t_err(format('select public.dash_share_all(%L, %L, ''dash_debates'')', repeat('x', 32), :'dev')) = 'not authorised', 'wrong key refused');
select t_ok(t_err(format('select public.dash_share_all(%L, %L, ''dash_debates'')', :'ka', d)) = 'not authorised', 'refused: ' || w)
  from (values ('device-never-seen-0000000000005', 'a device that never asked'), (:'wait', 'a device still waiting for its code'), (:'gone', 'a revoked device'), (:'scan', 'a device approved for another link'), (null, 'no device')) x(d, w);
select t_ok(t_err(format('select public.dash_share_all(%L, %L, %L)', :'ka', :'dev', f)) = 'not shared', 'owner only: ' || coalesce(f, 'null'))
  from (values ('dash_country_visitors'), ('dash_trade_access_list'), ('dash_trade_access_set'), ('dash_debates_put'), ('dash_source_list_put'), ('dash_theme_page_put'), ('dash_share_all'), ('dash_history'), (null)) x(f);
select t_ok(t_err(q) like 'permission denied%', 'anon cannot call it directly: ' || q)
  from (values ('select public.dash_debates()'), ('select public.dash_grok_live()'), ('select public.dash_feed_of(''takeaways'', ''2026-12-28'', ''{opus_writer}'')'), ('select public.dash_source_lists()'), ('select public.dash_theme_pages()'), ('select dash.share_clean(''{}'')')) x(q);
begin;
select public.dash_share_all(:'ka', :'dev', 'dash_index') \g /dev/null
select t_ok(current_setting('dash.share_all', true) = 'off', 'the flag is off after the call');
commit;
reset role; set role authenticated;
select t_ok(t_err(q) = 'not authorised', 'another signed-in account: ' || q)
  from (values ('select public.dash_debates()'), ('select public.dash_grok_live()'), ('select public.dash_feed(''takeaways'', ''2026-12-28'')'), ('select public.dash_feed_index(''takeaways'')'), ('select public.dash_feed_of(''takeaways'', ''2026-12-28'', ''{opus_writer}'')')) x(q);
begin;
select public.dash_share_all(:'ka', :'dev', 'dash_index') \g /dev/null
select t_ok(t_err('select public.dash_debates()') = 'not authorised', 'and after a shared call in the same transaction');
commit;
-- ---------- the owner ----------
set t.uid = '00000000-0000-0000-0000-000000000001';
select t_ok(public.dash_feed_of('takeaways', '2026-12-28', '{opus_writer}')->0->>'gmail_id' = 'id-opus-1' and public.dash_feed_of('takeaways', '2026-12-28', '{opus_writer}')::text ~ 'mail\.google', 'the owner still gets his own links and ids');
select t_ok(jsonb_array_length(public.dash_feed('takeaways', '2026-12-28')) = 3 and public.dash_debates()->>'d' = '2026-12-28' and jsonb_array_length(public.dash_grok_live()) = 2, 'the owner''s reads are as before');
reset t.uid;
reset role; set role anon;
-- ---------- the other links ----------
select t_ok(public.dash_share_feed_index(:'kth', 'grok') = '[{"d": "2026-12-28", "sources": ["grokbot"]}]', 'the Grok link: the morning report only');
select t_ok(t_err(format('select public.dash_share_feed_index(%L, ''groklive'')', :'kth')) = 'not authorised', 'the Grok link: no live list');
select t_ok(t_err(format('select public.dash_share_feed_index(%L, ''takeaways'')', :'kth')) = 'not authorised', 'the Themes link: no writers without its code');
reset role;

-- ---------- 068: an approval ends 15 days after the code ----------
\set old   'device-all-old-approval-000000006'
\set astra 'device-all-reader-no-end-00000007'
\set fresh 'device-all-new-after-068-00000008'
\set trd   'device-trades-only-00000000000009'
\set lock  'device-all-locked-000000000000010'
update dash.trade_access set approved_at = now() - interval '14 days 23 hours' where id = md5('all:' || :'dev');
update dash.trade_access set approved_at = now() - interval '40 days' where id in (md5('all:' || :'gone'), md5('scan:' || :'scan'));
insert into dash.trade_access (id, name, code, state, requested_at, approved_at, mailed_at, last_seen) values
 (md5('all:' || :'old'), 'Eve · whole dashboard', 'EEEEEEEE', 'approved', '2026-12-02', now() - interval '15 days 1 minute', '2026-12-02', '2026-12-02'),
 (md5('all:' || :'astra'), 'Astra (ChatGPT) read only · whole dashboard', 'FFFFFFFF', 'approved', '2026-12-14', now() - interval '400 days', '2026-12-14', '2026-12-14'),
 (md5('all:' || :'lock'), 'Gil · whole dashboard', 'GGGGGGGG', 'locked', '2026-12-02', now() - interval '40 days', '2026-12-02', '2026-12-02'),
 (md5(:'trd'), 'Hal', 'HHHHHHHH', 'approved', '2026-11-30', now() - interval '40 days', '2026-11-30', '2026-11-30');
insert into dash.config (key, value) values ('ingest_token', '"made-up-token-for-this-test"') on conflict (key) do update set value = excluded.value;
create schema a52_private;
create table a52_private.chart_readers (user_id uuid, expires_at timestamptz);
create function public.a52_chart_access(p_link_key text default null, p_device text default null) returns boolean
language sql stable security definer set search_path to 'pg_catalog' as $$
  select
    (auth.uid() is not null and (
       dash.allowed() or exists (
         select 1 from a52_private.chart_readers r
         where r.user_id = auth.uid() and r.expires_at > now()
       )
    ))
    or (
      length(coalesce(p_device,'')) between 24 and 64
      and length(coalesce(p_link_key,'')) between 24 and 256
      and dash.all_key_ok(p_link_key)
      and exists (
        select 1 from dash.trade_access t
        where t.id = md5('all:' || p_device) and t.state = 'approved'
      )
    );
$$;
select t_ok(public.a52_chart_access(:'ka', :'old'), 'before 068: an old approval still opens');
create table public.t_acl2 as select oid::regprocedure::text f, proacl::text a from pg_proc where proname ~ '^(dash_|a52_)';
create table public.t_same as select oid::regprocedure::text f, md5(pg_get_functiondef(oid)) h from pg_proc where proname ~ '^dash_(share_(?!all)|trades_|th_|scan_|all_unlock|country_|debates|feed|grok)' or proname in ('allowed', 'owner_source', 'all_key_ok', 'share_code', 'share_clean', 'share_ok', 'th_pair_ok');
\o /dev/null
\ir ../supabase/migrations/068_share_all_15_days.sql
\o
\ir ../supabase/migrations/068_share_all_15_days.sql
select t_ok((select bool_and(p.proacl::text is not distinct from t.a) from t_acl2 t join pg_proc p on p.oid::regprocedure::text = t.f), '068: who may call each function is unchanged');
select t_ok((select bool_and(md5(pg_get_functiondef(p.oid)) = t.h) and count(*) > 14 from t_same t join pg_proc p on p.oid::regprocedure::text = t.f), '068: the other links'' functions, the unlock and the code mail are unchanged');
select t_ok((select days is null from dash.trade_access where id = md5('all:' || :'astra')) and (select bool_and(days = 15) from dash.trade_access where name like '% · whole dashboard' and name not like 'Astra%')
  and (select bool_and(days is null) from dash.trade_access where name not like '% · whole dashboard'), '068: 15 days on this link, no end for the reader and the one-tab links');

set role anon;
select t_ok(t_err(format('select dash.all_device_ok(%L)', :'dev')) like 'permission denied%', 'anon cannot ask the device test directly');
select t_ok(t_err(format('select public.dash_share_all(%L, %L, ''dash_index'')', :'ka', d)) = r, w) from (values
  (:'dev', 'served', 'one hour before the end: served'), (:'old', 'not authorised', 'one minute after the end: refused on the read itself'), (:'astra', 'served', 'the reader has no end'),
  (:'gone', 'not authorised', 'a revoked device: refused'), (:'lock', 'not authorised', 'a locked device: refused')) x(d, r, w);
select t_ok(public.a52_chart_access(:'ka', :'dev') and public.a52_chart_access(:'ka', :'astra') and not public.a52_chart_access(:'ka', :'old') and not public.a52_chart_access(:'ka', :'gone'), 'the chart test ends with it');
select t_ok(public.dash_all_access(:'ka', :'dev', '') = 'approved' and public.dash_all_access(:'ka', :'astra', '') = 'approved', 'within the days, and with no end: opens with no code');
select t_ok(public.dash_all_access(:'ka', :'gone', 'Cy') = 'revoked' and public.dash_all_access(:'ka', :'lock', 'Gil') = 'locked', 'revoked and locked stay so after 40 days, no new code');
select t_ok(public.dash_all_access(:'ka', :'old', 'Someone else') = 'pending', 'after the end: the code page');
select t_ok(public.dash_all_access(:'ka', :'old', '') = 'pending', 'and again on a second opening');
select t_ok(public.dash_all_unlock(:'ka', :'old', 'EEEEEEEE') = 'pending', 'the old code no longer works');
select t_ok(jsonb_path_query_array(public.dash_trades_mail('made-up-token-for-this-test'), '$[*].name') @> '["Eve · whole dashboard"]', 'the new code is mailed under the name of the first time');
select t_ok(not jsonb_path_query_array(public.dash_trades_mail('made-up-token-for-this-test'), '$[*].name') @> '["Eve · whole dashboard"]', 'once');
reset role;
select code as c_old, tries as t_old from dash.trade_access where id = md5('all:' || :'old') \gset
select t_ok(:'c_old' ~ '^[A-Z2-9]{8}$' and :'c_old' <> 'EEEEEEEE' and :t_old = 1, 'a new 8-character code, wrong tries counted from zero');
set role anon;
select t_ok(public.dash_all_unlock(:'ka', :'old', :'c_old') = 'approved' and t_err(format('select public.dash_share_all(%L, %L, ''dash_index'')', :'ka', :'old')) = 'served', 'the new code opens it');
select t_ok(public.dash_all_access(:'ka', :'fresh', 'Ida') = 'pending', 'a new device asks');
reset role;
select t_ok((select approved_at > now() - interval '1 minute' and days = 15 from dash.trade_access where id = md5('all:' || :'old')), 'and starts 15 days');
select t_ok((select days = 15 and state = 'pending' and approved_at is null from dash.trade_access where id = md5('all:' || :'fresh')), 'a new device gets 15 days too');
-- visiting does not add time
update dash.trade_access set approved_at = now() - interval '10 days' where id = md5('all:' || :'old');
set role anon;
select public.dash_all_access(:'ka', :'old', '') \g /dev/null
reset role;
select t_ok((select approved_at < now() - interval '9 days' from dash.trade_access where id = md5('all:' || :'old')), 'the days run from the code, not from the last visit');
update dash.trade_access set approved_at = now() - interval '16 days' where id = md5('all:' || :'old');
-- the owner's list and Allow
create temp table before_allow as select id, approved_at from dash.trade_access;
set role authenticated;
select t_ok(t_err('select public.dash_trade_access_list()') = 'not authorised' and t_err(format('select public.dash_trade_access_set(%L, ''approved'')', md5('all:' || :'old'))) = 'not authorised', 'another account: no list, no Allow');
set t.uid = '00000000-0000-0000-0000-000000000001';
create temp table l as select x->>'name' as name, x from jsonb_array_elements(public.dash_trade_access_list()) x;
select t_ok((select x->>'over' = 'true' and x->>'state' = 'approved' and x->>'ends' is not null from l where name like 'Eve%') and (select x->>'over' = 'false' and (x->>'ends')::timestamptz between now() and now() + interval '2 hours' from l where name like 'Ann%')
  and (select x->>'over' = 'false' and x->'ends' = 'null' from l where name like 'Astra%') and (select x->>'over' = 'false' and x->'ends' = 'null' from l where name = 'Hal') and (select x->>'over' = 'false' and x->'ends' = 'null' from l where name like 'Cy%'), 'the list: ended, ends in an hour, no end, another link, revoked');
select public.dash_trade_access_set(md5('all:' || d), 'approved') from (values (:'old'), (:'gone'), (:'lock')) x(d) \g /dev/null
select public.dash_trade_access_set(md5(:'trd'), 'approved') \g /dev/null
reset t.uid;
reset role;
select t_ok((select bool_and(approved_at > now() - interval '1 minute' and state = 'approved') and count(*) = 3 from dash.trade_access where id in (md5('all:' || :'old'), md5('all:' || :'gone'), md5('all:' || :'lock'))), 'Allow starts 15 fresh days: ended, revoked and locked');
select t_ok((select t.approved_at = b.approved_at from dash.trade_access t join before_allow b using (id) where id = md5(:'trd')), 'Allow on a one-tab link is as before');
set role anon;
select t_ok(bool_and(public.dash_all_access(:'ka', d, '') = 'approved' and t_err(format('select public.dash_share_all(%L, %L, ''dash_index'')', :'ka', d)) = 'served'), 'and they open again with no code') from (values (:'old'), (:'gone'), (:'lock')) x(d);
reset role;
select value #>> '{}' as ks from dash.config where key = 'share_scan_key' \gset
select value #>> '{}' as kt from dash.config where key = 'share_trades_key' \gset
set role anon;
select t_ok(public.dash_scan_ok(:'ks', :'scan') and public.dash_scan_access(:'ks', :'scan', '') = 'approved' and public.dash_trades_access(:'kt', :'trd', '') = 'approved', 'the one-tab links open after 40 days as before');
reset role;

-- ---------- 069: the Admin tab reads the same list, with since when; it is his alone ----------
create table public.t_acl3 as select oid::regprocedure::text f, proacl::text a from pg_proc where proname ~ '^dash_(trade_access|country_visitors)';
create table public.t_rows as select md5(jsonb_agg(to_jsonb(t) order by id)::text) h from dash.trade_access t;
\ir ../supabase/migrations/069_access_since.sql
\ir ../supabase/migrations/069_access_since.sql
select t_ok((select bool_and(p.proacl::text is not distinct from t.a) from t_acl3 t join pg_proc p on p.oid::regprocedure::text = t.f), '069: who may call the list is unchanged');
select t_ok((select h from t_rows) = (select md5(jsonb_agg(to_jsonb(t) order by id)::text) from dash.trade_access t), '069: no row changed');
-- A visitor, approved or not, and the reader: no way to the list, the codes, Revoke or the visits, neither directly nor through the link's door.
set role anon;
select t_ok(t_err(q) like 'permission denied%', 'no sign-in: ' || q) from (values ('select public.dash_trade_access_list()'), ('select public.dash_trade_access_set(''x'', ''approved'')'), ('select public.dash_country_visitors()')) x(q);
select t_ok(t_err(format('select public.dash_share_all(%L, %L, %L)', :'ka', d, f)) = 'not shared', 'approved device or reader asks ' || f)
  from (values (:'dev'), (:'astra')) x(d), (values ('dash_trade_access_list'), ('dash_trade_access_set'), ('dash_country_visitors')) y(f);
set role authenticated;
select t_ok(t_err(q) = 'not authorised', 'another signed-in account: ' || q) from (values ('select public.dash_trade_access_list()'), ('select public.dash_trade_access_set(''x'', ''revoked'')'), ('select public.dash_country_visitors()')) x(q);
set t.uid = '00000000-0000-0000-0000-000000000001';
create temp table l3 as select x->>'name' as name, x from jsonb_array_elements(public.dash_trade_access_list()) x;
reset t.uid;
reset role;
select t_ok((select bool_and((x->>'since')::timestamptz is not distinct from t.approved_at) and count(*) > 6 from l3 join dash.trade_access t on t.id = x->>'id'), 'the owner: since when, on every row');
select t_ok((select (x->>'ends')::timestamptz - (x->>'since')::timestamptz = interval '15 days' from l3 where name like 'Eve%'), 'and the end is 15 days later');
\echo all passed
