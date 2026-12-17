// Cache the public WDI statistical tables as <id>-0.md outside Git.
// The parser also verifies titles, years, units and the number of fields.
export const tables = ["6.8", "4.8", "4.4"];
export async function getTables(fetchText) {
  const out = {};
  for (const id of tables) {
    const url = "https://wdi.worldbank.org/table/" + id;
    const res = await fetchText({urls:[url], offset:0, maxCharacters:39600});
    const text = res.content.map(t=>t.text).join("\n");
    if (!text.includes("URL: " + url) || text.includes("to read more")) throw Error(id);
    out[id+"-0.md"] = text+"\n";
  }
  return out;
}
