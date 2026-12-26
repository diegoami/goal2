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
      for (const lit of [0, 25]) {
      // [T416] the card's own blocks, unlit (magenta on black) or lit (black on grey) [confirmed: 1771:42BC]
      const at = await page.evaluate(async lit => {
        const { fit, setPanels } = await import("./grid.js"), { playerCard } = await import("./parts.js"), main = document.getElementById("page");
        setPanels(await (await fetch("panels.json")).json()); await document.fonts.load("32px 'PxPlus IBM VGA 8x16'"); await document.fonts.ready;
        main.replaceChildren(); fit();
        const card = playerCard({ full_name: "A Player", line: "defence", height: "6' 1", foot: "left foot", readiness: "selected", cards: [], tactics: [], stars: 0, characteristics: [], skills: [["keeping", lit]] });
        const row = lit ? [...card.querySelectorAll(".written")].find(one => one.textContent.startsWith("■■■■")) : null, first = document.querySelector(".sheet").getBoundingClientRect(), cell = first.width / 63;
        const box = row ? row.getBoundingClientRect() : { x: first.x + 10 * cell, y: first.y + 5 * first.height / 18, width: 25 * cell, height: first.height / 18 };
        const from = Math.ceil(box.x), to = Math.floor(box.x + box.width) - 1;      // no pixel of the characters beside the bar
        return { x: from, y: Math.floor(box.y + box.height / 2), width: to - from, height: 1 };
      }, lit);
      const picture = (await page.screenshot({ clip: at })).toString("base64");
      const runs = await page.evaluate(async picture => {
        const image = new Image(); image.src = `data:image/png;base64,${picture}`; await image.decode();
        const canvas = new OffscreenCanvas(image.width, 1), draw = canvas.getContext("2d"), runs = []; draw.drawImage(image, 0, 0);
        const data = draw.getImageData(0, 0, image.width, 1).data;
        for (let x = 0; x < image.width; x++) { const lit = data[4 * x] > 100; if (runs.at(-1)?.[0] === lit) runs.at(-1)[1]++; else runs.push([lit, 1]); }
        return runs;
      }, picture);
      const on = lit ? false : true;
      while (runs.length && runs[0][0] !== on) runs.shift(); while (runs.length && runs.at(-1)[0] !== on) runs.pop();
      const blocks = runs.filter(run => run[0] === on).map(run => run[1]), gaps = runs.filter(run => run[0] !== on).map(run => run[1]);
      found.push([`${width}x${height}@${ratio} ${lit ? "lit" : "unlit"}`, blocks.length, Math.min(...blocks), Math.max(...blocks), [...new Set(gaps)]]);
      }
    }
  }
  await browser.close();
  console.log(JSON.stringify(found));
})().catch(error => { console.error(error); process.exit(1); });
