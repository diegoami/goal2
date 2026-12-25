// [designed: T398] A goal, its replay, a saved goal and the sounds in Chromium: node web_goal_t398.cjs URL SAVE [FOLDER for pictures]. SAVE is Chile's career. Prints one JSON.
const { chromium } = require("playwright");
const { readFileSync } = require("fs");
const [url, save, pictures] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), seen = { errors: [] };
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 1080 }, acceptDownloads: true })).newPage();
  await page.addInitScript(() => { window.heard = []; const start = AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start = function (...args) { heard.push(this.buffer.duration < 0.1 ? "kick" : "whistle"); return start.apply(this, args); }; });
  page.on("pageerror", error => seen.errors.push(error.message)); page.on("dialog", dialog => dialog.accept());
  const at = name => page.waitForSelector(`#page[data-screen=${name}]`, { timeout: 60000 }), shot = async name => pictures && page.screenshot({ path: `${pictures}/${name}.png` });
  const press = async (...keys) => { for (const key of keys) await page.keyboard.press(key); }, all = () => page.textContent("#page"), which = () => page.$eval("#page", node => node.dataset.screen);
  const says = words => page.waitForFunction(words => document.getElementById("page").textContent.includes(words), words, { timeout: 60000 }), sample = () => page.$eval("#page", node => Number(node.dataset.sample));
  const cues = name => page.evaluate(name => heard.filter(cue => cue === name).length, name), ins = async () => (await all()).match(/action replay (ON|OFF)/)[1], picture = () => page.$eval("canvas", canvas => canvas.toDataURL().length + canvas.toDataURL().slice(3000, 9000));
  const to_menu = async () => { await page.goto(url); await at("start"); await page.setInputFiles("#save-file", save); await page.waitForSelector("#page:is([data-screen=desk], [data-screen=question])"); if (await which() === "question") await press("y"); await at("desk"); for (let i = 0; i < 5; i++) await press("ArrowDown"); await press("Enter"); await at("round"); await press("Enter"); await at("menu"); };
  try {
    await to_menu(); seen.ins = [await ins()]; await press("Enter"); await at("choose"); await press("Enter"); await at("pitch");
    // The goal: the match waits for the answers; the replay; the match goes on.
    await says("Do you want an action replay?"); seen.asked = await all(); seen.held = [await sample()]; await shot("goal"); await press("x"); await page.waitForTimeout(600); seen.held.push(await sample()); seen.kicks = await cues("kick");
    await press("y"); await says("Do you want to save this goal?"); seen["save asked"] = await all(); await press("y"); await at("save-goal"); await page.keyboard.type("First"); await shot("save-goal"); await press("Enter");
    await at("pitch"); await says("REPLAY"); seen.replay = await all(); seen.pictures = []; for (let i = 0; i < 6; i++) { seen.pictures.push(await picture()); await page.waitForTimeout(150); } await shot("replay");
    await page.waitForFunction(from => Number(document.getElementById("page").dataset.sample) > from + 3, seen.held[0], { timeout: 60000 }); seen.after = await all(); seen.on = await sample();
    // The whistle at the offer that a request leads to; then F9.
    await press("Enter");
    while (!(await all()).includes("Open the bench")) { if (await which() === "choose") await press("Enter"); else if ((await all()).includes("action replay?")) await press("n"); await page.waitForTimeout(40); }
    await page.waitForTimeout(200); seen.whistle = await cues("whistle"); await press("Enter"); await at("bench"); await press("Space"); await at("pitch");
    await press("F9"); await says("Match sound muted."); seen["muted keys"] = await all(); const quiet = await page.evaluate(() => heard.length), from = await sample(); await page.waitForFunction(from => Number(document.getElementById("page").dataset.sample) > from + 60, from, { timeout: 60000 }).catch(() => {}); seen.muted = [quiet, await page.evaluate(() => heard.length)];
    await press("r");
    for (const end = Date.now() + 90000; await which() !== "desk" && Date.now() < end; await page.waitForTimeout(50)) if (await which() !== "pitch") await press("Enter");
    // The saved goal on the desk: played, exported, removed.
    await press("F3"); await at("goals"); await page.waitForSelector("[data-goal]"); seen.goals = await page.$$eval("[data-goal]", rows => rows.map(row => row.textContent)); await shot("goals");
    await press("Enter"); await at("menu"); seen["goal menu"] = await all(); await shot("goal-menu"); await press("Enter"); await at("goal"); await page.waitForTimeout(500); seen.goal = await all(); await shot("saved-goal"); await press("Escape"); await at("menu"); await press("Escape"); await at("goals");
    const [download] = await Promise.all([page.waitForEvent("download"), press("e")]); seen.file = download.suggestedFilename(); seen.exported = readFileSync(await download.path()).toString("base64");
    await at("goals"); await press("Delete"); await at("question"); await press("y"); await at("goals"); await says("No saved goals."); seen.left = await page.$$("[data-goal]"); await press("Escape"); await at("desk");
    // Ins turns the questions off, also for the next visit: the same goal asks nothing.
    await to_menu(); await press("Insert"); seen.ins.push(await ins()); await to_menu(); seen.ins.push(await ins()); await press("Enter"); await at("choose"); await press("Enter"); await at("pitch");
    await page.waitForFunction(goal => Number(document.getElementById("page").dataset.sample) > goal + 20, seen.held[0], { timeout: 60000 }); seen.unasked = [await sample(), await all()];
  } catch (error) { seen.failure = `${error}\n${await all().catch(() => "")}`; await shot("failure"); }
  console.log(JSON.stringify(seen));
  await browser.close();
})();
