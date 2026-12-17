// Public reader editions. Save the UTF-8 replies under C06_CACHE/wits-text, outside Git.
// Do not request the HTML table endpoint used by the application.
export async function readEdition(fetchText, iso, year) {
  if (!/^[A-Z]{3}$/.test(iso) || !/^(?:LTST|20\d\d)$/.test(year)) throw Error("Bad key");
  const url = "https://wits.worldbank.org/CountryProfile/en/Country/"+iso+"/Year/"+year+"/Summarytext";
  const response = await fetchText({urls:[url],offset:0,maxCharacters:39600});
  const text = response.content.map(c=>c.text).join("\n");
  if (!text.includes("URL: "+url) || text.includes("to read more")) throw Error(url);
  return {[iso+"-"+year+".md"]:text+"\n"};
}
