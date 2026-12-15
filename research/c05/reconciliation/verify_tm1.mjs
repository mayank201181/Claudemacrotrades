// Offline mathematical replay only. Import the pure calculation file, never the edge function.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
const src = resolve(process.argv[2], 'supabase/functions/_shared/trend.ts')
const { computeMonitor, TM1_ASSETS, TM1_PARAMS } = await import(pathToFileURL(src).href)
const { series, run_utc, start } = JSON.parse(readFileSync(0, 'utf8'))
const rows = {}
for (const cfg of TM1_ASSETS) {
  const key = cfg.asset_id
  const input = series[key]
  if (!input) throw Error('No source series for ' + key)
  const a = cfg.asset_class === 'fx' ? {...cfg, exch_close:{tz:'America/New_York',hhmm:'17:00'}} : cfg
  const bars = []
  for (const [date, value] of input) {
    bars.push({date, value})
    if (date <= start || bars.length < 253) continue
    const data = [{asset_id:key, ok:true, bars}]
    const result = computeMonitor([a], data, TM1_PARAMS, {run_utc})
    const s = result.states[0]
    if (s.last_date !== date) throw Error('Unexpected clock for ' + key + '/' + date)
    const stats = rows[key] ??= []
    stats.push([date,s.state,s.ma_ens,s.ts_ens,s.don_ens,s.all_ens,s.ma_20_100])
  }
}
process.stdout.write(JSON.stringify(rows))
