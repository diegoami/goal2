// [designed: T395] The career's screens in Chromium: node web_career_t395.cjs URL SAVE [FOLDER for pictures]. SAVE is a career the desktop saved. Prints one JSON.
const { chromium } = require("playwright");
const { readFileSync } = require("fs");
const [url, save, pictures] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), seen = { errors: [], times: {} };
  const context = await browser.newContext({ viewport: { width: 1440, height: 1080 }, acceptDownloads: true }), page = await context.newPage();
  page.on("pageerror", error => seen.errors.push(error.message));
  page.on("dialog", dialog => { (seen.dialogs ??= []).push(dialog.type()); dialog.accept(); });
  const at = name => page.waitForSelector(`#page[data-screen=${name}]`, { timeout: 60000 }), shot = async name => pictures && page.screenshot({ path: `${pictures}/${name}.png` });
  const press = async (...keys) => { for (const key of keys) await page.keyboard.press(key); }, all = () => page.textContent("#page"), status = () => page.textContent("[role=status]");
  const roster = () => page.$$eval("[data-row]", rows => rows.map(row => row.textContent)), own = () => page.$$eval("[data-tactic]", rows => rows.map(row => row.ariaLabel)), lit = () => page.textContent("[data-row][aria-current]");
  /** Wait for the end of a change: the page takes no input while the worker makes it. */
  const settled = async (name, act) => { const from = Date.now(); await act(); await page.waitForFunction(() => !document.getElementById("page").inert); if (name) seen.times[name] = Date.now() - from; };
  try {
    // The desktop's save, imported from the title page, opens on the desk and is kept.
    await page.goto(url); await at("start");
    seen.fresh = await all();
    await page.setInputFiles("#save-file", { name: "broken.g2game", mimeType: "application/zip", buffer: Buffer.from("not it") });
    await page.waitForSelector("[role=alert]"); seen.refused = await page.textContent("[role=alert]");
    await page.setInputFiles("#save-file", save);
    await at("desk"); seen.imported = await status(); await shot("desk");
    // The squad: a player to the bench and back, the pool, an empty place, positions, the assistant.
    await settled("squad", () => press("Space")); await at("squad"); await shot("squad");
    seen.squad = await roster(); seen.card = await all();
    await press("ArrowDown", "ArrowDown", "ArrowDown"); seen.starter = await lit();
    await press("Enter"); seen.waiting = await all(); await press("Escape"); await press("Enter");
    for (let i = 0; i < 10; i++) await press("ArrowDown");
    seen.bench = await lit(); await shot("squad-picked");
    await settled("move", () => press("Enter")); seen.swapped = await roster();
    await press("ArrowRight"); seen.pool = await roster(); await shot("pool");
    for (let i = 0; i < 20; i++) await press("ArrowDown");
    seen.second_page = await page.textContent("#list");
    await press("ArrowLeft"); for (let i = 0; i < 22; i++) await press("ArrowDown");
    seen.empty = await lit(); await press("Enter"); await press("ArrowUp"); seen.chosen = await lit();
    await settled("fill", () => press("Enter")); seen.filled = [await status(), await lit()];
    await settled("position", () => press("r")); seen.position = await all();
    await settled("position", () => press("Shift+R")); seen["position back"] = await all();
    await settled("club", () => press("c"));
    await press("t"); await at("player-tactics"); seen.own = await own();
    await settled("own", () => press("Enter")); seen.own_after = await own(); await shot("player-tactics");
    await press("Escape");
    await settled("assistant", () => press("a")); seen.assistant = await status(); seen.recommended = await roster(); await shot("assistant");
    await press("Escape"); await at("desk"); seen.desk = await all();
    // The team's tactics.
    await settled("tactics", () => press("t")); await at("team-tactics"); const settings = () => page.$$eval("[data-tactic]", rows => rows.map(row => row.ariaLabel).join("; ")); seen.team = await settings();
    await press("ArrowDown"); await settled("team tactic", () => press("Enter")); seen.team_after = [await status(), await settings()]; await shot("team-tactics");
    await press("Escape"); await at("desk");
    // The fixture list: a tick, the own friendly cancelled and arranged again.
    await settled("fixtures", () => page.click("text=fixture list")); await at("fixtures"); seen.fixtures = await page.$$eval("[data-fixture]", rows => rows.map(row => row.textContent)); await shot("fixtures");
    await settled("watch", () => press("Enter")); seen.ticked = [await status(), await page.textContent("[data-fixture].on")];
    for (let i = 0; i < 40; i++) await press("ArrowDown");
    await settled("cancel", () => press("Enter")); seen.cancelled = [await status(), await page.textContent("[data-fixture].on")]; await shot("fixtures-cancelled");
    await press("Enter"); await at("opponents"); await press("PageDown", "ArrowDown", "Home", "ArrowDown", "ArrowDown", "ArrowDown"); seen.opponent = await page.$eval("[data-country].on", node => node.dataset.country); await page.waitForSelector(".card"); await shot("opponents");
    await settled("arrange", () => press("Enter")); await at("fixtures"); seen.arranged = [await status(), await page.textContent("[data-fixture].on")];
    await press("Escape"); await at("desk");
    // Saved under a name; another save's name asks; the browser keeps it over a reload.
    await press("F7"); await at("save"); seen.proposed = await page.textContent("#name"); await shot("save");
    await page.keyboard.type("My second"); await settled("save", () => press("Enter")); await at("desk"); seen.saved = await status();
    await press("F7"); await at("save"); for (let i = 0; i < 20; i++) await press("Backspace");
    await press("Enter"); await page.waitForFunction(() => document.querySelector(".over [role=status]").textContent.includes("not saved")); seen.nameless = await page.locator(".over").last().textContent();
    await page.keyboard.type(seen.proposed); await press("Enter"); await at("question"); seen.replace = await page.locator(".over").last().textContent(); await shot("question");
    await press("n"); await at("save"); await press("Escape"); await at("desk");
    await press("Space"); await at("squad"); seen.last = await roster(); await press("Escape"); await at("desk");
    seen.lit = await page.$$eval("#page button .on", words => words.map(word => word.textContent));
    await page.reload(); await at("start"); seen.start = await all(); await shot("start-continue");
    await press("y"); await at("saves"); seen.saves = await page.$$eval("[data-save]", rows => rows.map(row => row.dataset.save)); await shot("saves");
    const [download] = await Promise.all([page.waitForEvent("download"), press("e")]); seen.file = download.suggestedFilename(); seen.exported = await download.path();
    seen.copy = readFileSync(seen.exported).toString("base64");
    await press("ArrowDown", "Delete"); await at("question"); await press("n"); await at("saves"); await press("ArrowDown", "Delete"); await at("question"); seen.remove = await page.locator(".over").last().textContent(); await press("y"); await at("saves");
    seen.left = await page.$$eval("[data-save]", rows => rows.map(row => row.dataset.save));
    await press("Enter"); await at("desk"); await press("Space"); await at("squad"); seen.loaded = await roster();
    // Leaving with changes asks; the reload does too.
    await settled("position", () => press("r")); await press("Escape"); await at("desk"); await press("F10"); await at("question"); seen.quit = await page.locator(".over").last().textContent();
    await press("Escape"); await at("desk"); await page.reload(); await at("start");
    await press("Enter"); await at("desk"); await press("F10"); await at("start");
  } catch (error) { seen.failure = `${error}\n${await all().catch(() => "")}`; await shot("failure"); }
  console.log(JSON.stringify(seen));
  await browser.close();
})();
