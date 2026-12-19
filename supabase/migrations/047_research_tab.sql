-- Research tab (19 Dec 2026, owner's ask, thread "Move quant research to Codex"): every verified Codex study and daily
-- scan item in one Macro Desk tab. The file built by scripts/research_tab/build.py is stored in dash.config key
-- 'research_tab' (never in this public repo) and read through dash_research(), signed-in desk users only (dash.allowed()).
create or replace function public.dash_research() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select value from dash.config where key = 'research_tab'), '{}'::jsonb);
end $$;
revoke all on function public.dash_research() from public, anon;
grant execute on function public.dash_research() to authenticated;
