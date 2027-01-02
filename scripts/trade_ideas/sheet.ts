// The sheet a round starts from: every market an idea may name, its price, its ATR, and how often stop or target came first.
//   node scripts/trade_ideas/sheet.ts OUT_DIR
import { mkdirSync, writeFileSync } from 'node:fs';
import { baseRate, CURVES, states } from '../../supabase/functions/_shared/ideas.ts';
import { MARKETS } from '../../supabase/functions/_shared/ideas.ts';
import { many } from './lib.ts';

const dir = process.argv[2];
if (!dir) throw new Error('OUT_DIR is missing');
mkdirSync(dir, { recursive: true });
const all = await many([...MARKETS, ...CURVES]), at = new Date().toISOString().slice(0, 16) + 'Z', p = (x: number) => String(Math.round(100 * x));
const COMBOS = [[1, 1], [1, 2], [2, 1], [2, 2], [2, 4], [3, 3]], DAYS = [5, 10, 21, 63];
const sheet = ['code\tname\tclass\tlast\ttime_utc\tatr20\tatr_%\tlast_full_session\tan_idea_must_end_by\toptions\tvol_index\ttrend_now\tprice_note'];
const odds = [`side\tcode\tsessions\t${COMBOS.map(([s, t]) => `s${s}_t${t}`).join('\t')}\tcases_apart\tALIKE:\t${COMBOS.map(([s, t]) => `s${s}_t${t}`).join('\t')}\tcases_apart`], gaps: string[] = [];
for (const x of all) {
  const { m, last, atr } = x;
  if (x.no) { gaps.push(x.no); continue; }
  if (!last || !atr) { gaps.push(`${m.code}: no price`); continue; }
  sheet.push([m.code, m.name, m.cls, last.c.toFixed(m.dp), new Date(Math.min(last.ts + 3600000, Date.now())).toISOString().slice(5, 16), atr.toPrecision(4), m.curve ? '' : ((100 * atr) / last.c).toFixed(2), x.session, m.last ?? '', m.vol ? 'yes' : '', x.vol?.toFixed(1) ?? '', states(x.hist).at(-1) ?? '',
    last.est ? `last is an estimate from the future, NOT a close${x.hist.length ? `; the last close is ${x.hist.at(-1)!.c.toFixed(m.dp)}` : ''}` : ''].join('\t'));
  if (x.hist.length < 600) { gaps.push(`${m.code}: too little history to count past cases`); continue; }
  for (const side of ['long', 'short'] as const) for (const n of DAYS) {
    const b = COMBOS.map(([s, t]) => baseRate(x.hist, side, s, t, n, m)!), c = (k: 'all' | 'alike') => b.map((y) => (y[k] ? `${p(y[k]!.target)}/${p(y[k]!.stop)}` : '-'));
    odds.push([side, m.code, n, ...c('all'), b[0].all.apart, '', ...c('alike'), b[0].alike?.apart ?? 0].join('\t'));
  }
}
writeFileSync(`${dir}/sheet.tsv`, `# Prices as of ${at} (Yahoo; futures and cash indices 10 to 20 minutes late). ATR = average true range of the last 20 full sessions.\n# US2S10S and the like are curves: basis points, long = steepener. A ratio of any two codes is possible as A/B, see round.ts odds.\n${sheet.join('\n')}\n`);
writeFileSync(`${dir}/odds.tsv`, `# How often the target, then the stop, came first, in % (the rest: time ran out). s2_t4 = stop 2 ATR, target 4 ATR. From every session since 2000 or the first one available, ${at}.\n# ALIKE = only the past days with the same trend as now (see trend_now). cases_apart = cases that do not overlap: the honest sample size. The stop counts on an hourly close, as in the live book. A day that touched both counts as a stop. Spot or price only, no carry.\n${odds.join('\n')}\n`);
console.log(`${sheet.length - 1} markets, ${odds.length - 1} rows of odds${gaps.length ? `; ${gaps.join('; ')}` : ''}`);
