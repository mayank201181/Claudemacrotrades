// Recheck the pinned announcement for each published policy_rate.
// No live book, macro data vendor or credential is involved.
export function extract(name, raw) {
  const page = raw.replace(/\s+/g, " ");
  const rules = {
    "United States": /percentage point to (\d+) to (\d+)-(\d+)\/(\d+) percent/i,
    "Euro area": /interest rates on the deposit facility.{1,120}?unchanged at ([\d.]+)%/i,
    Australia: /cash rate target unchanged at ([\d.]+) per cent/i,
    "United Kingdom": /Bank rate increased to ([\d.]+)%/i,
    Japan: /overnight call rate to remain at around ([\d.]+) percent/i,
    "New Zealand": /Official Cash Rate \(OCR\).{0,50}?to ([\d.]+) percent/i,
    India: /repo rate under the liquidity adjustment facility.{0,70}?to ([\d.]+) per cent/i,
    Canada: /raised the policy interest rate.{0,60}?to ([\d.]+)%/i,
    Brazil: /maintains the Selic rate at ([\d.]+)%/i,
    Switzerland: /SNB policy rate unchanged at ([\d.]+)%/i,
    "South Korea": /raise the Base Rate.{0,60}?to ([\d.]+)%/i,
    Philippines: /Target Reverse Repurchase \(RRP\) Rate.{0,50}?to ([\d.]+) percent/i,
    Thailand: /maintain the policy rate at ([\d.]+) percent/i,
    Mexico: /overnight interbank interest rate.{0,60}?to ([\d.]+)%/i,
    Indonesia: /BI-Rate Raised \d+ bps to ([\d.]+)%/i,
    Malaysia: /Overnight Policy Rate \(OPR\) at ([\d.]+)%/i,
    "South Africa": /keep the policy rate unchanged, at ([\d.]+)%/i,
    Taiwan: /rate on temporary accommodations unchanged at ([\d.]+)%/i,
  };
  const dateRule = {
    Japan: /Statement on Monetary Policy ([A-Z][a-z]+ \d+, \d{4})/,
    Brazil: /Publication date: (\d+\/\d+\/\d{4})/,
    Philippines: /\| (\d{4}-\d\d-\d\d) \| The Monetary Board/,
    Mexico: /Press release .{0,7}?([A-Z][a-z]+ \d+, \d{4})/i,
    "South Africa": /EMBARGO DELIVERY .{0,6}?(\d+ [A-Za-z]+ \d{4})/,
  };
  const m = page.match(rules[name]);
  const stamp = page.match(dateRule[name] || /Published: (\d{4}-\d\d-\d\d)/);
  if (!m || !stamp) throw new Error(name + " announcement format changed");
  const rate = name === "United States" ? (+m[1] + +m[2] + +m[3]/+m[4])/2 : +m[1];
  const date = new Date(stamp[1]+" 00:00 UTC").toISOString().slice(0,10);
  if (!Number.isFinite(rate)) throw new Error("Non-numeric decision");
  return {date, rate};
}

export async function verify(getPages, urls, rows) {
  const checks = [];
  for (let i = 0; i < urls.length; i += 3) {
    const batch = urls.slice(i, i+3);
    const response = await getPages({urls:batch.map(x=>x.url), maxCharacters:12500});
    const pages = response.content.map(t=>t.text||"").join("\n");
    for (const {country, url} of batch) {
      const body = pages.split("URL: "+url)[1]?.split("\nURL: ")[0] || "";
      const row = rows.find(r=>r.c===country && r.i==="policy_rate");
      const result = extract(country, body);
      checks.push({country, observation:row.d, decision:result.date,
        official_minus_published_bp:Math.round((result.rate-row.v)*100), url});
    }
  }
  return checks;
}
