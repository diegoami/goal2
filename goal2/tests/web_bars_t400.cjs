// [designed: T400] One bar of 25 blocks at many window sizes in Chromium: node web_bars_t400.cjs URL. Prints [[size, blocks, narrowest, widest, gaps' widths], ...].
const { chromium } = require("playwright");
const url = process.argv[2], RATIOS = [1, 1.25, 1.5, 2], SIZES = [[1440, 1080], [1260, 945], [1259, 950], [1280, 720], [1366, 657], [1536, 730], [1707, 850], [1920, 950], [1024, 768], [801, 601]];
(async () => {
  const browser = await chromium.launch(), found = [];
  for (const ratio of RATIOS) {
    const page = await (await browser.newContext({ deviceScaleFactor: ratio })).newPage();
    await page.goto(url);
    for (const [width, height] of SIZES) {
      await page.setViewportSize({ width, height });
      const at = await page.evaluate(async () => {
        const { bar, fit } = await import("./grid.js"), main = document.getElementById("page");
        main.replaceChildren(); fit();
        const { x, y, width, height } = bar(main, 12, 25, 11, 10, 20, "keeping").getBoundingClientRect();
        return { x: Math.floor(x), y: Math.floor(y + height / 2), width: Math.ceil(width) + 2, height: 1 };
      });
      const picture = (await page.screenshot({ clip: at })).toString("base64");
      const runs = await page.evaluate(async picture => {
        const image = new Image(); image.src = `data:image/png;base64,${picture}`; await image.decode();
        const canvas = new OffscreenCanvas(image.width, 1), draw = canvas.getContext("2d"), runs = []; draw.drawImage(image, 0, 0);
        const data = draw.getImageData(0, 0, image.width, 1).data;
        for (let x = 0; x < image.width; x++) { const lit = data[4 * x] > 100; if (runs.at(-1)?.[0] === lit) runs.at(-1)[1]++; else runs.push([lit, 1]); }
        return runs;
      }, picture);
      while (runs.length && !runs[0][0]) runs.shift(); while (runs.length && !runs.at(-1)[0]) runs.pop();
      const blocks = runs.filter(run => run[0]).map(run => run[1]), gaps = runs.filter(run => !run[0]).map(run => run[1]);
      found.push([`${width}x${height}@${ratio}`, blocks.length, Math.min(...blocks), Math.max(...blocks), [...new Set(gaps)]]);
    }
  }
  await browser.close();
  console.log(JSON.stringify(found));
})().catch(error => { console.error(error); process.exit(1); });
