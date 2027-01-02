-- 077: Comments on the Trades tab (owner's idea, 2 Jan 2027, 18:01 SGT), a trial to 9 Jan 2027: once a day each model says what the last 24 hours
-- change for its thinking, its ideas and the wider markets. One row a model and day; the same day again replaces it. `desk` is a one-off study of the desk.
-- Writing goes only through the edge function dash-ideas (act comment). dash_ideas() is 071's with one more list. Only adds; safe to run twice.
-- Since 078 they stand in the Brief. To end the trial: head of site/comments.js. The rows can stay.
create table if not exists dash.trade_comments (
  model text not null check (model in ('fable', 'neon', 'desk', 'test')),
  d     date not null,
  body  jsonb not null check (jsonb_typeof(body) = 'object'),
  at    timestamptz not null default now(),
  primary key (model, d)
);
alter table dash.trade_comments enable row level security;
revoke all on dash.trade_comments from public, anon, authenticated;

create or replace function public.dash_ideas() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return jsonb_build_object(
    'ideas', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'n', n, 'd', d, 'round', round, 'status', status, 'body', body, 's', s, 'log', log,
                'posted', posted_at) order by posted_at desc, n desc), '[]') from dash.trade_ideas where model <> 'test'),
    'rounds', (select coalesce(jsonb_agg(to_jsonb(r) order by r.at desc), '[]') from (select * from dash.trade_rounds where model <> 'test' order by at desc limit 20) r),
    'comments', (select coalesce(jsonb_agg(to_jsonb(c) order by c.d desc, c.model), '[]') from (select * from dash.trade_comments where model <> 'test' order by d desc, model limit 90) c));
end $$;
revoke all on function public.dash_ideas() from public, anon;
grant execute on function public.dash_ideas() to authenticated;
