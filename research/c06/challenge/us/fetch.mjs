// Public agency press releases, independent of the intermediary. Cache outside Git.
// Pass the Exa public web fetch function as fetchText. Keep the returned strings in
// C06_CACHE/agency/<key>.md. The release checks below require no API credentials.
export const sources = {
  "payrolls": [
    "https://www.bls.gov/news.release/archives/empsit_12042026.htm",
    39600
  ],
  "cpi": [
    "https://www.bls.gov/news.release/archives/cpi_12102026.htm",
    39600
  ],
  "ppi": [
    "https://www.bls.gov/news.release/archives/ppi_12152026.htm",
    39600
  ],
  "claims": [
    "https://www.dol.gov/ui/data.pdf",
    39600
  ],
  "gdp": [
    "https://www.bea.gov/news/2026/gdp-second-estimate-and-corporate-profits-3rd-quarter-2026",
    39600
  ],
  "personal": [
    "https://www.bea.gov/news/2026/personal-income-and-outlays-october-2026",
    39600
  ],
  "house": [
    "https://www.census.gov/construction/nrc/pdf/newresconst_202610.pdf",
    39600
  ],
  "retail": [
    "https://www.census.gov/retail/sales.html",
    39600
  ],
  "trade": [
    "https://www.bea.gov/news/2026/us-international-trade-goods-and-services-october-2026",
    39600
  ],
  "jobs1": [
    "https://www.bls.gov/news.release/jolts.t01.htm",
    12000
  ],
  "jobs5": [
    "https://www.bls.gov/news.release/jolts.t05.htm",
    12000
  ],
  "pays": [
    "https://www.bls.gov/news.release/empsit.t24.htm",
    12000
  ],
  "home": [
    "https://www.census.gov/construction/nrs/pdf/newressales.pdf",
    12000
  ],
  "frb": [
    "https://www.dallasfed.org/research/wei",
    12000
  ],
  "nfci": [
    "https://api.data.chicagofed.org/NFCI/nfci-headline-and-blurb.html",
    12000
  ],
  "b1": [
    "https://www.bls.gov/news.release/empsit.t17.htm",
    14200
  ],
  "orders": [
    "https://www.census.gov/manufacturing/m3/prel/pdf/s-i-o.pdf",
    38500
  ],
  "invent": [
    "https://www.census.gov/mtis/current/index.html",
    14200
  ],
  "permit_date": [
    "https://www.census.gov/construction/bps/schedule.html",
    12000
  ],
  "permit_file": [
    "https://www.census.gov/construction/bps/current.html",
    12000
  ]
};

export async function fetchAll(fetchText) {
  const result = {};
  for (const [key,[url,maxCharacters]] of Object.entries(sources)) {
    const response = await fetchText({urls:[url],maxCharacters,offset:0});
    const page = response.content.map(x => x.text).join("\n");
    if (!page.includes("URL: " + url)) throw Error("Missing primary source " + key);
    result[key] = page + "\n";
  }
  return result;
}
