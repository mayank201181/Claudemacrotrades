-- 060: Grok tab, live (25 Dec 2026, owner's ask 18:25 SGT, thread "Add a live Grok tab"): every mail Grok sends in the day
-- (hourly finds, data reactions, the "DESK INPUT — Grok ..." sweeps) as dash.feeds family 'groklive', dated by the SGT
-- send day, newest first on the tab. The morning report and the crowding check stay family 'grok' (003, 014).
-- Owner only: dash_grok_live is not in dash_share_all's list (030), dash_share_feed serves only 'grok' and 'takeaways'
-- (058), and dash_feed / dash_feed_index, otherwise as in 058, leave the family out for the whole-dashboard link.
begin;
alter table dash.feeds drop constraint feeds_family_check;
alter table dash.feeds add constraint feeds_family_check
  check (family in ('youtube', 'podcast', 'grok', 'substack', 'takeaways', 'intraday', 'deepdive', 'groklive'));

create or replace function public.dash_feed(p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(to_jsonb(f) - 'stances' order by f.source, f.sent_at), '[]')
          from dash.feeds f where family = p_family and d = p_d
            and not ((f.family = 'groklive' or dash.owner_source(f.source)) and coalesce(current_setting('dash.share_all', true), '') = 'on'));
end $$;

create or replace function public.dash_feed_index(p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds where family = p_family
                   and not ((family = 'groklive' or dash.owner_source(source)) and coalesce(current_setting('dash.share_all', true), '') = 'on') group by d) x);
end $$;

-- One page of the tab, newest first: the daytime mails whole, the reports as a line without their text.
create or replace function public.dash_grok_live(p_before timestamptz default null, p_limit int default 25) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or coalesce(current_setting('dash.share_all', true), '') = 'on' then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('gmail_id', f.gmail_id, 'family', f.family, 'source', f.source, 'd', f.d,
              'subject', f.subject, 'sent_at', f.sent_at, 'parsed_at', f.parsed_at,
              'sections', case when f.family = 'groklive' then f.sections else '[]'::jsonb end) order by f.sent_at desc, f.gmail_id), '[]')
          from (select * from dash.feeds where family in ('groklive', 'grok') and sent_at is not null
                   and (p_before is null or sent_at < p_before)
                 order by sent_at desc, gmail_id limit least(greatest(coalesce(p_limit, 25), 1), 100)) f);
end $$;
revoke all on function public.dash_grok_live(timestamptz, int) from public, anon;
grant execute on function public.dash_grok_live(timestamptz, int) to authenticated;

-- The feeder's Gmail search (config feeds list; added once). The sender filter is copied from the 'macro' spec so no
-- address is written in this public repo. newer_than keeps the first run, which asks for everything since September, to a week.
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'grok_live', 'match', '^(GROK\b(?!.*(FULL CONSOLIDATED|CROWDING CHECK))|DESK INPUT\s*[—–-]+\s*Grok\b)',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:grok newer_than:7d'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e
         where key = 'feeds' and e->>'key' = 'macro') m
 where c.key = 'feeds' and not c.value @> '[{"key": "grok_live"}]'::jsonb;
commit;
