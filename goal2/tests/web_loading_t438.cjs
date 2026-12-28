// [designed: T438] Every line the loading screen shows under "loading the game", in order, up to the next screen.
//   node web_loading_t438.cjs URL [PICTURE]
const { chromium } = require("playwright");

(async () => {
  const [url, picture] = process.argv.slice(2);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(String(error)));
    await page.addInitScript(() => {
      window.lines = [];
      new MutationObserver(() => {
        if (document.querySelector('[data-screen="loading"]') === null) return;
        for (const node of document.querySelectorAll("[data-screen] .at"))
          if (/: \d+ s$/.test(node.textContent) && window.lines.at(-1) !== node.textContent) window.lines.push(node.textContent);
      }).observe(document, { subtree: true, childList: true, characterData: true, attributes: true });
    });
    await page.goto(url);
    if (picture) {
      await page.waitForFunction(() => window.lines.some((line) => /^1\/3 .*: [1-9]\d* s$/.test(line)), null, { timeout: 120000 });
      await page.screenshot({ path: picture });
    }
    await page.waitForFunction(() => document.querySelector('[data-screen="start"]') !== null, null, { timeout: 240000 });
    console.log(JSON.stringify({ lines: await page.evaluate(() => window.lines), errors }));
  } finally {
    await browser.close();
  }
})().catch((error) => { console.log(JSON.stringify({ failure: String(error.stack ?? error) })); });
