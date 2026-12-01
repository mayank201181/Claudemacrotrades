-- Trades share link also shows the Gemini book (1 Dec 2026, owner's ask). Same device check as 027.
create or replace function public.dash_share_trades(p_k text, p_device text, p_model text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.trades_key_ok(p_k) or p_model not in ('fable', 'opus', 'gemini')
     or not exists (select 1 from dash.trade_access where id = md5(coalesce(p_device, '')) and state = 'approved')
  then raise exception 'not authorised'; end if;
  return dash.trades_payload(p_model);
end $$;
grant execute on function public.dash_share_trades(text, text, text) to anon, authenticated;
