// Verification in the connected Exa plugin environment. Web documents only.
// Pass the plugin's web_fetch_exa as fetchPages. No quotes or response text are saved.
export async function verifyReferences(markdown, fetchPages) {
  const urls = Array.from(markdown.matchAll(/\]\((https:\/\/[^)]+)\)/g), item => item[1]);
  const response = await fetchPages({urls, maxCharacters:3500});
  const text = response.content.map(page => page.text || '').join('\n');
  return urls.map(url => {
    const page = text.split('URL: ' + url)[1]?.split('\nURL: ')[0] || '';
    if (page.length < 150) throw new Error('No usable public page for ' + url);
    return {url, readable:true};
  });
}
