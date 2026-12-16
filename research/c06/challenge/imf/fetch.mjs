// Retrieve only the three public print editions for the supplemental G4 check.
// Store each UTF-8 value under C06_CACHE/imf-paper/<key>.md, outside Git.
export const issues = {
  "weo": "https://www.imf.org/-/media/files/publications/weo/2026/october/english/tablea.pdf",
  "asia": "https://www.imf.org/-/media/files/publications/reo/apd/2026/october/english/projectiontable-eng.pdf",
  "fm": "https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/october/english/msa.pdf"
};

export async function readEditions(fetchText) {
  const data = {};
  for (const [id, url] of Object.entries(issues)) {
    let offset = 0;
    for (;;) {
      const response = await fetchText({urls:[url], offset, maxCharacters:39600});
      const text = response.content.map(r=>r.text).join("\n");
      if (!text.includes("URL: "+url)) throw Error("Missing edition "+id);
      data[id+"-"+offset] = text+"\n";
      const next = text.match(/offset=(\d+) to read more/);
      if (!next) break;
      if (+next[1]<=offset) throw Error("Non-increasing offset");
      offset=+next[1];
    }
  }
  return data;
}
