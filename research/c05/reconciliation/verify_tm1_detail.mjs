// In-memory pipe between two local implementations. No edge function or persistence.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
const file = name => pathToFileURL(resolve(process.argv[2], 'supabase/functions/_shared', name)).href
const { computeMonitor, TM1_ASSETS, TM1_PARAMS } = await import(file('trend.ts'))
const { computeForecasts, parseBisPolicy } = await import(file('forecast.ts'))
const { series, cutoffs, policy } = JSON.parse(readFileSync(0,'utf8'))
const assets = TM1_ASSETS.map(a => a.asset_class === 'fx'
  ? {...a,exch_close:{tz:'America/New_York',hhmm:'17:00'}} : a)
const [header, ...policyRows] = policy.trim().split(/\r?\n/)
const index = header.split(',').indexOf('TIME_PERIOD')
const runs = []
for (const run_utc of cutoffs) {
  const day = run_utc.slice(0,10)
  const data = assets.map(({asset_id}) => ({
    asset_id, ok:true,
    bars:series[asset_id].filter(([d])=>d<=day).map(([date,value])=>({date,value})),
  }))
  const historical = policyRows.filter(row => row.split(',')[index] <= day)
  const rates = policy ? parseBisPolicy([header, ...historical].join('\n')) : {}
  const { meta, states, events, barriers, report } = computeMonitor(assets, data, TM1_PARAMS, {run_utc})
  const { rows, fdm, text } = computeForecasts(assets, data, states, rates, meta.run_date)

  const start = report.indexOf('BEGIN_TREND_MONITOR|v2\n')
  if (start < 0 || !report.endsWith('END_TREND_MONITOR')) throw Error('Missing monitor block')
  const machine = report.slice(start).split('\n').slice(1,-1).map(line=>line.split('|'))
  const marker = text.indexOf('BEGIN_FORECASTS|v1\n')
  if (marker < 0 || !text.endsWith('END_FORECASTS')) throw Error('Missing forecast block')
  const forecastMachine = text.slice(marker).split('\n').slice(1,-1).map(line=>line.split('|'))
  runs.push({meta, machine, forecastMachine, states, events, barriers, forecasts:{rows,fdm}})
}
process.stdout.write(JSON.stringify({assets, params:TM1_PARAMS, runs}))
