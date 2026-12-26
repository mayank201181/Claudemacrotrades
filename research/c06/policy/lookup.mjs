// Public policy releases only. Run with the Exa connector in Codex.
// Use only publisher links. Search text is temporary, never committed.
export async function lookup(search, host, question, cutoff) {
  const results = await search({
    objective: "Find the latest dated decision of the indicated central bank available by " + cutoff + " including its exact policy rate level and effective date. Original central bank only. Avoid market previews, secondary sources, publications after the cutoff and older years.",
    query:"site:" + host + " " + question, numResults:5
  });
  return results.content.map(v=>v.text||"").join("\n").split(/^Title: /m).slice(1).map(content=>({
    title:content.split("\n")[0],
    url:content.match(/^URL: (https?:.*)$/m)?.[1],
    published:content.match(/^Published: (.*)$/m)?.[1],
    body:content.split("Highlights:")[1]||""
  })).filter(v=>v.url && v.url.split("/")[2].endsWith(host));
}
