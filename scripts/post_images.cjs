// Picture addresses of X posts, for the morning email. node scripts/post_images.cjs URL [URL ...]
// Prints one JSON line per post: {"url","text","images":[...]}; images is empty when the post has none.
// It opens X's own public embed page, the one site/posts.js shows. Pictures stay on X's server: nothing is saved here.
'use strict';
const { chromium } = require('playwright');
(async () => {
  const urls = [...new Set(process.argv.slice(2))];
  const browser = await chromium.launch();
  await Promise.all(urls.map(async (url) => {
    const id = url.match(/^https:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/\w+\/status\/(\d{5,25})(?:[/?#]|$)/i)?.[1];
    const out = { url, text: '', images: [] };
    try {
      if (!id) throw new Error('not a link to an X post');
      const page = await browser.newPage();
      await page.goto(`https://platform.twitter.com/embed/Tweet.html?id=${id}&conversation=none&dnt=true`, { timeout: 20000 });
      await page.waitForSelector('article', { timeout: 20000 });
      await page.waitForSelector('article img[src*="pbs.twimg.com/media/"]', { timeout: 3000 }).catch(() => {});
      out.text = await page.locator('[data-testid="tweetText"], article [lang]').first().innerText({ timeout: 2000 }).catch(() => '');
      out.images = await page.$$eval('article img[src*="pbs.twimg.com/media/"]', (l) => [...new Set(l.map((i) => i.src))]);
    } catch (e) { out.error = String(e.message).split('\n')[0]; }
    console.log(JSON.stringify(out));
  }));
  await browser.close();
})();
