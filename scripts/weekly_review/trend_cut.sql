-- R21 trend cut for the weekly review: closed fable cards by trend bucket x class.
-- Until dash-ingest stores the `trend` META key, the bucket is computed here from dash.trend_state at the latest run on
-- or before the card's first_seen date, with the R10 proxy map. all_ens is in price terms on every asset: for the
-- Treasury ones plus means yields falling (trend.ts, section 4), so a card on a yield is flipped and a bond future is
-- not. Until 22 Dec 2026 this file and R21 had it the other way round, and so do the tags written on bond futures
-- before that: those cards are always recomputed. Any other card that carries the key uses the key. Read-only; run with
-- execute_sql or in the SQL editor. Counts and R aggregates only; never paste the per-card rows into the public repo.
with c as (
  select t.pid, t.proxy, t.tclass, t.direction, t.status, t.result_r, t.first_seen::date d, t.meta,
    case
      -- Same month-code sets as marketpack. Match the venue and two-digit year.
      when t.proxy ~ '^ES[HMUZ][0-9]{2}[.]CME$' then 'SPX'
      when t.proxy ~ '^NQ[HMUZ][0-9]{2}[.]CME$' then 'NDX'
      when t.proxy ~ '^GC[GJMQVZ][0-9]{2}[.]CMX$' then 'GOLD'
      when t.proxy ~ '^SI[HKNUZ][0-9]{2}[.]CMX$' then 'SILVER'
      when t.proxy ~ '^NG[FGHJKMNQUVXZ][0-9]{2}[.]NYM$' then 'NATGAS'
      when t.proxy ~ '^BZ[FGHJKMNQUVXZ][0-9]{2}[.]NYM$' then 'BRENT'
      when t.proxy ~ '^CL[FGHJKMNQUVXZ][0-9]{2}[.]NYM$' then 'WTI'
      when t.proxy ~ '^ZT[HMUZ][0-9]{2}[.]CBT$' then 'UST2Y'
      when t.proxy ~ '^ZF[HMUZ][0-9]{2}[.]CBT$' then 'UST5Y'
      when t.proxy ~ '^ZN[HMUZ][0-9]{2}[.]CBT$' then 'UST10Y'
      when t.proxy ~ '^ZB[HMUZ][0-9]{2}[.]CBT$' then 'UST30Y'
      else case t.proxy
        when '^KS11' then 'KOSPI' when 'EWY' then 'KOSPI' when 'EWT' then 'TWSE' when 'FXI' then 'HSCEI'
        when 'EURUSD=X' then 'EURUSD' when 'IDR=X' then 'USDIDR' when 'INR=X' then 'USDINR' when 'JPY=X' then 'USDJPY'
        when 'KRW=X' then 'USDKRW' when 'CNH=X' then 'USDCNH' when 'GBPUSD=X' then 'GBPUSD' when 'AUDUSD=X' then 'AUDUSD'
        when '^FVX' then 'UST5Y' when '^TNX' then 'UST10Y' when '^TYX' then 'UST30Y'
      end
    end asset,
    case when t.proxy in ('^FVX', '^TNX', '^TYX') then -1 else 1 end sgn
  from dash.trades t
  where t.model = 'fable' and t.status like 'closed%' and t.result_r is not null),
k as (
  select c.*,
    case when c.meta->>'trend' ~ '^[+-]?[0-9]*\.?[0-9]+$' and c.proxy !~ '^Z[TFNB]' then (c.meta->>'trend')::numeric
         else (select c.direction * c.sgn * s.all_ens from dash.trend_state s
               where s.asset_id = c.asset and s.run_date <= c.d order by s.run_date desc limit 1) end trend
  from c),
b as (
  select *, case when trend is null then 'untagged' when trend >= 0.33 then 'with' when trend <= -0.33 then 'against' else 'flat' end bucket from k)
select bucket, coalesce(tclass, '?') tclass, count(*) n, count(*) filter (where result_r >= 0.1) wins,
       count(*) filter (where status = 'closed-target') targets, count(*) filter (where status = 'closed-stop') stops,
       round(sum(result_r), 2) cum_r, round(avg(result_r), 2) avg_r
from b group by 1, 2 order by 1, 2;
