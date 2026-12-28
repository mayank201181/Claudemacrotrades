-- 069: the owner's access list also says since when a device has had access ('since' = approved_at: the moment its code was typed in,
-- or his Allow), for the Admin tab (his ask, 28 Dec 2026, 20:49 SGT: names "with their date of expiry from the first date of access").
-- As in 068 with that one field more. Changes no row and nobody's access. Safe to run twice. Undo: run the function from 068 again.
create or replace function public.dash_trade_access_list() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'state', state, 'tries', tries,
            'code', case when state = 'pending' then code end, 'requested', requested_at, 'since', approved_at, 'last', last_seen, 'visits', visits,
            'ends', case when state = 'approved' then approved_at + make_interval(days => days) end,
            'over', state = 'approved' and days is not null and coalesce(approved_at + make_interval(days => days) <= now(), true))
            order by (state = 'pending') desc, last_seen desc), '[]') from dash.trade_access);
end $$;
