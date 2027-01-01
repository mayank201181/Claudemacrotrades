-- Trades tab: ideas enter at the live price (owner, 1 Jan 2027, 09:32 SGT). The job dash-ideas also runs every two minutes, but only while an idea waits for
-- its entry or its close, and not between Friday 22:10 and Sunday 21:50 UTC, when nothing trades.
select cron.schedule('dash-ideas-due', '*/2 * * * *', $$
  select net.http_post(
    url := 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-ideas',
    body := jsonb_build_object('due', true, 'token', (select value #>> '{}' from dash.config where key = 'ingest_token')),
    timeout_milliseconds := 60000)
  where exists (select 1 from dash.trade_ideas where model <> 'test' and (status = 'waiting' or (status = 'open' and s ? 'ask')))
    and (now() at time zone 'utc' - date_trunc('week', now() at time zone 'utc')) not between interval '4 days 22 hours 10 minutes' and interval '6 days 21 hours 50 minutes';
$$);
