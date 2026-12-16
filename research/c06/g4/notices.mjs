// A short public-release cross-check. Exa indexed primary notices only.
// Dates refer to the named release month, not necessarily the final publication date.
// Numbers stay in memory. The ledger records comparison status, unit basis and URL.
export const queries = {
  "za": "site:resbank.co.za Current account South Africa third quarter 2026 press release 15 December 2026",
  "nz": "site:stats.govt.nz balance of payments international investment position September 2026 quarter current account deficit December",
  "mx": "site:inegi.org.mx INPP noviembre de 2026 boletín índice nacional precios productor anual diciembre 2026",
  "ca": "site:statcan.gc.ca Building Permits October 2026 Canada The Daily December 2026",
  "uk": "site:ons.gov.uk construction output Great Britain October 2026 bulletin release 11 December 2026",
  "jp": "site:mhlw.go.jp 毎月勤労統計調査 令和８年10月分結果速報 現金給与総額 令和８年12月",
  "id": "site:bi.go.id Indonesia consumer price inflation CPI November 2026 December 2026 maintained headline"
};
export const objective = "Find the official primary press release for this named quarter or month. Prioritize matching reference period and December 2026 publication dates, headline value, year-on-year where appropriate, and methodological units. Exclude market news and forecasts.";
const keys = {id:'Indonesia/cpi_yoy',mx:'Mexico/ppi',jp:'Japan/wages',ca:'Canada/building_permits',
              uk:'United Kingdom/construction_output',za:'South Africa/current_account',nz:'New Zealand/current_account'};
const domains = {id:'bi.go.id',mx:'inegi.org.mx',jp:'mhlw.go.jp',ca:'statcan.gc.ca',
                 uk:'ons.gov.uk',za:'resbank.co.za',nz:'stats.govt.nz'};
function monthEnd(year,month) {return new Date(Date.UTC(+year, +month, 0)).toISOString().slice(0,10);}
function must(page, regex) {
  const result = page.match(regex);
  if (!result) throw new Error('Release wording changed: ' + regex);
  return result.slice(1);
}
export function examine(key, text, rows) {
  const page = text.split('\nTitle: ')[0].normalize('NFKC').replace(/\s+/g,' ');
  const [url] = must(page, /URL: (\S+)/);
  const [host] = must(url, /^https:\/\/([a-z0-9.-]+)\//i);
  if (!(host === domains[key] || host.endsWith('.'+domains[key]))) throw new Error('Wrong publisher');
  const row = rows.find(r=>r.c+'/'+r.i === keys[key]);
  let period, method, detail;
  if (key==='id') {
    const [y,headline,prior] = must(page,/in November (\d{4}).{0,330}annual headline inflation to ([\d.]+)% \(yoy\), lower than the ([\d.]+)% \(yoy\) recorded in the previous month/i);
    if (row.d !== monthEnd(y,10) || +prior !== row.v || +headline >= +prior) throw new Error('CPI vintage');
    period=monthEnd(y,11);method='newer_release';detail='Bank Indonesia cites national all-items BPS y/y and matches the displayed previous month';
  } else if (key==='mx') {
    const [y,annual] = must(page,/En noviembre de (\d{4}), el INPP total, incluido petróleo, disminuyó [\d.]+\s*% a tasa mensual e incrementó ([\d.]+)\s*% a tasa anual/i);
    const [header] = must(page,/Aumentó ([\d.]+)\s*% el INPP total en noviembre/i);
    if (+header !== +annual) throw new Error('Annual direction mismatch');
    period=monthEnd(y,11);method='newer_release';detail='Total including oil. Monthly down but annual up confirmed by headline';
  } else if (key==='jp') {
    const [y] = must(page,/毎月勤労統計調査\s*(\d{4})\(令和\d+\)年10月分結果速報/);
    must(page,/就業形態計.{0,20}現金給与総額〔規模5人以上〕.{0,35}%増/);
    period=monthEnd(y,10);method='newer_preliminary';detail='MHLW nominal cash earnings all workers at establishments with five or more. Flash vintage';
  } else if (key==='ca') {
    const [y] = must(page,/Building permits, October (\d{4})/);
    must(page,/multi-family dwellings.{0,75}single-family dwellings were authorized/);
    period=monthEnd(y,10);method='period_only';detail='StatsCan published dwelling counts. Headline permit dollar values differ from OECD dwelling index';
  } else if (key==='uk') {
    const [y] = must(page,/Construction output in Great Britain: October (\d{4})/);
    must(page,/incorrect price deflators/);
    period=monthEnd(y,10);method='period_only';detail='ONS construction output with revised deflators. Check GB coverage and OECD vintage before splicing';
  } else if (key==='za') {
    const [ratio,y] = must(page,/current account deficit narrowed to ([\d.]+)% in the third quarter of (\d{4})/i);
    period=monthEnd(y,9);method='period_only';
    const counterpart = rows.find(r=>r.c===row.c && r.i==='current_account_gdp');
    if (counterpart.d!==period || Math.abs(+ratio + counterpart.v)>.0501) throw new Error('SARB ratio');
    detail='SARB reports Q3. Separate GDP ratio agrees after rounding. SAAR rand balance cannot be inferred from the ratio';
  } else if (key==='nz') {
    const [y] = must(page,/seasonally adjusted current account deficit.{1,80}September (\d{4}) quarter/);
    period=monthEnd(y,9);method='period_only';detail='Stats NZ SA local balance. The dashboard requires an NSA USD conversion';
  }
  if (!period || period<=row.d) throw new Error('Expected a later reference period');
  return {key:keys[key],observation:row.d,latest:period,comparison:method,detail,url};
}
export async function verify(search,rows) {
  const out=[];
  for (const [k,query] of Object.entries(queries)) {
    const result = await search({query,objective,numResults:3});
    out.push(examine(k,result.content.map(x=>x.text).join("\n"),rows));
  }
  return out;
}
