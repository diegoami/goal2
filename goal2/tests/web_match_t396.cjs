// [designed: T396] A round in Chromium, by the keys: node web_match_t396.cjs URL SAVE [FOLDER for pictures]. SAVE is a career before its first round. Prints one JSON.
const { chromium } = require("playwright");
const [url, save, pictures] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), seen = { errors: [], boards: [], times: {} };
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 1080 } })).newPage();
  page.on("pageerror", error => seen.errors.push(error.message));
  const at = name => page.waitForSelector(`#page[data-screen=${name}]`, { timeout: 60000 }), shot = async name => pictures && page.screenshot({ path: `${pictures}/${name}.png` });
  const press = async (...keys) => { for (const key of keys) await page.keyboard.press(key); }, all = () => page.textContent("#page"), which = () => page.$eval("#page", node => node.dataset.screen);
  const roster = () => page.$$eval("[data-row]", rows => rows.map(row => row.textContent.slice(0, -1))), sample = () => page.$eval("#page", node => Number(node.dataset.sample ?? -1));
  const picture = () => page.$eval("canvas", canvas => canvas.toDataURL()), speed = async () => (await all()).match(/speed»+/)[0];
  /** Until `wanted` is the screen; the stops on the way are played on. */
  const until = async (wanted, more = () => false) => {
    for (const end = Date.now() + 120000; Date.now() < end; await page.waitForTimeout(40)) {
      // [T431] the screen and its line in one look: an offer that came between two looks was taken for a line to play on from
      const [now, over] = await page.evaluate(() => [document.getElementById("page").dataset.screen, document.querySelector("section.over")?.textContent ?? null]);
      if (now === wanted || more(over ?? "")) return;
      if (now === "choose" || over !== null && now === "pitch") await press("Enter");
    }
    throw new Error(`waited for ${wanted}`);
  };
  try {
    await page.goto(url); await at("start"); await page.setInputFiles("#save-file", save); await at("desk");
    await press("ArrowDown", "ArrowDown", "ArrowDown", "ArrowDown", "ArrowDown"); let from = Date.now(); await press("Enter");
    await at("round"); seen.times.round = Date.now() - from; seen.results = await all(); await shot("round"); await press("Enter");
    await at("menu"); seen.menu = await all(); await shot("menu"); await press("Enter");
    await at("choose"); seen.captain = await all(); await press("ArrowDown"); await shot("captain"); await press("Enter");
    // The pitch: samples, the speed, the display, the commentary read at rest.
    await at("pitch"); await page.waitForFunction(() => Number(document.getElementById("page").dataset.sample) > 10, null, { timeout: 60000 });
    seen.samples = [await sample()]; from = Date.now(); await page.waitForTimeout(3000); await until("pitch"); seen.samples.push(await sample()); seen.times.samples = (seen.samples[1] - seen.samples[0]) * 1000 / (Date.now() - from);
    seen.speeds = [await speed()]; await press("ArrowRight"); seen.speeds.push(await speed()); await press("ArrowLeft"); seen.speeds.push(await speed());
    await press(" "); await page.waitForTimeout(100); seen.reading = [await sample()]; seen.styles = [await picture()]; await page.waitForTimeout(700); seen.reading.push(await sample(), await all()); await shot("reading"); await press("Escape");
    await press("ArrowDown"); await page.waitForTimeout(100); seen.styles.push(await picture()); await press("ArrowUp"); await shot("pitch");
    // Enter asks for a substitution; the offer, the bench, two players changed over, the menu and the board over the stop.
    await press("Enter");
    await until("offer", line => line.includes("SUBSTITUTION OPPORTUNITY")); seen.offer = await all(); await shot("offer"); await press("Enter");
    await at("bench"); seen.bench = [await roster()]; await press("ArrowDown", "Enter"); for (let i = 0; i < 11; i++) await press("ArrowDown"); await shot("bench");
    from = Date.now(); await press("Enter"); await page.waitForFunction(() => document.querySelector("[role=status]")?.textContent.includes(" on for ")); seen.times.substitution = Date.now() - from;
    seen.made = await page.textContent("[role=status]"); seen.bench.push(await roster()); await shot("bench-made");
    await press("Enter"); for (let i = 0; i < 11; i++) await press("ArrowUp"); await press("Enter"); await page.waitForFunction(() => document.querySelector("[role=status]")?.textContent.includes("unavailable"));
    seen.refused = [await page.textContent("[role=status]"), await roster()];
    await press("Escape"); await at("menu"); seen["stop menu"] = await all(); await press("ArrowUp", "Enter"); await at("board"); seen["stop board"] = await all(); await shot("board"); await press("Enter"); await at("menu"); await press("Escape");
    // R: the rest at once, with the boards at half time and at the end.
    await at("pitch"); from = Date.now(); await press("r");
    await until("board"); seen.boards.push(await all()); await press("Enter"); await at("menu"); await press("Enter");
    await until("board"); seen.boards.push(await all()); await shot("full-time"); await press("Enter");
    await at("round"); seen.times.quick = Date.now() - from; for (let i = 0; i < 4; i++) await press("ArrowRight"); await page.waitForFunction(() => !document.getElementById("page").textContent.includes("arriving"), null, { timeout: 60000 });
    seen["final results"] = await all(); await shot("round-after"); await press("Enter");
    while (await which() === "bulletin") { await press("Enter"); await page.waitForTimeout(50); }
    await at("desk"); seen.desk = await all();
  } catch (error) { seen.failure = `${error}\n${await all().catch(() => "")}`; await shot("failure"); }
  console.log(JSON.stringify(seen));
  await browser.close();
})();
