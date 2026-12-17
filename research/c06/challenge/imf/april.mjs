// Separate IMF book and bibliographic record. No request to the mapped data service.
export const publications = {
  metadata: {url:"https://www.elibrary.imf.org/display/book/9798229042512/CH004.xml",offset:0},
  tables: {url:"https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/april/english/text.pdf",offset:432417}
};
export async function getText(fetchText, key) {
  const {url, offset} = publications[key];
  const res = await fetchText({urls:[url], offset, maxCharacters:39600});
  const text = res.content.map(t=>t.text).join("\n");
  if (!text.includes("URL: "+url)) throw Error("Missing publication");
  return text + "\n";
}
