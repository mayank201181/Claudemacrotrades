-- 078: Comments stand in the Brief and a model may write more than once a day: the comment of the day (slot daily), an answer to a question, an evening after a big event
-- (owner, 2 Jan 2027, 18:08 SGT). The key of 077's table, which then held one test row, becomes model, day and slot. Safe to run twice.
alter table dash.trade_comments add column if not exists slot text not null default 'daily' check (slot ~ '^[a-z0-9-]{1,40}$');
alter table dash.trade_comments drop constraint if exists trade_comments_pkey;
alter table dash.trade_comments add constraint trade_comments_pkey primary key (model, d, slot);

create or replace function public.dash_ideas() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return jsonb_build_object(
    'ideas', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'n', n, 'd', d, 'round', round, 'status', status, 'body', body, 's', s, 'log', log,
                'posted', posted_at) order by posted_at desc, n desc), '[]') from dash.trade_ideas where model <> 'test'),
    'rounds', (select coalesce(jsonb_agg(to_jsonb(r) order by r.at desc), '[]') from (select * from dash.trade_rounds where model <> 'test' order by at desc limit 20) r),
    'comments', (select coalesce(jsonb_agg(to_jsonb(c) order by c.at desc), '[]') from (select * from dash.trade_comments where model <> 'test' order by at desc limit 120) c));
end $$;
