// Store the returned public release in $C06_CACHE/fao-paper/november.md outside Git.
export const url = "https://www.fao.org/newsroom/detail/fao-food-price-index-declines-in-november--led-by-maize-and-sugar-prices/en";
export async function issue(fetchText) {
  const res = await fetchText({urls: [url], offset: 0, maxCharacters: 12000});
  const text = res.content.map(t => t.text).join("\n");
  if (!text.includes("URL: " + url)) throw Error(url);
  return text + "\n";
}
