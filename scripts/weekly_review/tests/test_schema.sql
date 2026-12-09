-- Scratch-database stand-ins for the scoring objects dash.review_inputs reads besides the trade tables
-- (the real ones are in migrations 006, 007 and 009 and need the stance and msd schemas). Test scaffolding only.
create table if not exists dash.rules (rid text primary key, title text, body text, status text, apply_after timestamptz);
create table if not exists dash.lessons (wk date primary key, title text, body text not null);
create or replace view dash.v_q_scores as
  select null::text model, null::text verdict, null::text outcome, null::text verdict_lead2,
         null::int arrows_late, null::int arrows_all, null::boolean against_market where false;
create or replace view dash.v_q_evidence as
  select null::text type, null::text access, null::boolean correct, null::boolean late where false;
create or replace view dash.v_questions as
  select null::text model, null::text qid, null::text question, null::text resolves, null::numeric net_total,
         null::numeric last_implied, null::text status where false;
create or replace function dash.voice_coverage(p boolean) returns jsonb language sql stable as $$ select '{}'::jsonb $$;
create or replace function dash.voice_leaders(p boolean) returns jsonb language sql stable as $$ select '[]'::jsonb $$;
create or replace function dash.crowd_events(p text, d date) returns jsonb language sql stable as $$ select '[]'::jsonb $$;
create or replace function dash.rid_num(p text) returns int language sql immutable as $$ select nullif(regexp_replace(p, '\D', '', 'g'), '')::int $$;
create or replace function dash.voice_alias_candidates() returns table (a text) language sql stable as $$ select null::text where false $$;
