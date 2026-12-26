// Public statistical releases. Store as <key>.md in C06_CACHE/report-paper outside Git.
export const urls = {
  "za": "https://www.resbank.co.za/content/dam/sarb/publications/quarterly-bulletins/current-account/2026/current-account-release-december-2026.pdf",
  "zal": "https://www.resbank.co.za/en/home/publications/publication-detail-pages/quarterly-bulletins/current-account/2026/current-account-release-december-2026",
  "jp": "https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2610p/dl/pdf2610p.pdf",
  "jps": "https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2609r/dl/pdf2609r.pdf",
  "nzn": "https://www.stats.govt.nz/news/current-account-deficit-4-5-billion-in-the-september-2026-quarter/",
  "jpp": "https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2609p/dl/pdf2609p.pdf",
  "zas": "https://www.resbank.co.za/content/dam/sarb/publications/quarterly-bulletins/current-account/2026/Current%20account%20release%20-%20September%202026.pdf",
  "zasa": "https://www.resbank.co.za/en/home/publications/publication-detail-pages/quarterly-bulletins/current-account/2026/Balanceofpaymentscurrentaccountofthebalanceofpayments1"
};

export async function issue(fetchText, key) {
  const url = urls[key];
  if (!url) throw Error(key);
  const res = await fetchText({urls:[url], offset:0, maxCharacters:39600});
  const text = res.content.map(t=>t.text).join("\n");
  if (!text.includes("URL: "+url)) throw Error(url);
  return text+"\n";
}
