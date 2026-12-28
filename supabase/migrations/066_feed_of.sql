-- 066: one button of News reads its own pages only (28 Dec 2026, thread "Compare six News writers"). With seven writers and
-- pages mailed again, dash_feed sent 3.5 MB for one day at every button, 7 to 30 seconds on a slow line. Same gate and the
-- same share rule as dash_feed (060). p_text false leaves the text out: the delivery line needs the times and whether there is a text (has_text).
-- Not on dash_share_all's list (030), so no share link can call it. Safe to run twice.
create or replace function public.dash_feed_of(p_family text, p_d date, p_sources text[], p_text boolean default true) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(case when p_text then to_jsonb(f) - 'stances' else to_jsonb(f) - 'stances' - 'sections' - 'intro'
                                           || jsonb_build_object('has_text', length(coalesce(f.intro, '')) + length(f.sections::text) > 300) end
                                    order by f.source, f.sent_at), '[]')
          from dash.feeds f where family = p_family and d = p_d and source = any(p_sources)
            and not ((f.family = 'groklive' or dash.owner_source(f.source)) and coalesce(current_setting('dash.share_all', true), '') = 'on'));
end $$;
revoke all on function public.dash_feed_of(text, date, text[], boolean) from public, anon;
grant execute on function public.dash_feed_of(text, date, text[], boolean) to authenticated;
