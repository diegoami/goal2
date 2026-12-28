// [designed: T397] The team changed before and during a match, in Chromium, by the keys: node web_team_t397.cjs URL SAVE [FOLDER for pictures]. Prints one JSON.
const { chromium } = require("playwright");
const [url, save, pictures] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), seen = { errors: [], times: {} };
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 1080 } })).newPage();
  page.on("pageerror", error => seen.errors.push(error.message));
  const at = name => page.waitForSelector(`#page[data-screen=${name}]`, { timeout: 60000 }), shot = async name => pictures && page.screenshot({ path: `${pictures}/${name}.png` });
  const press = async (...keys) => { for (const key of keys) await page.keyboard.press(key); }, all = () => page.textContent("#page"), which = () => page.$eval("#page", node => node.dataset.screen);
  const roster = () => page.$$eval("[data-row]", rows => rows.map(row => row.textContent.slice(0, -1))), status = () => page.textContent("[role=status]"), lines = () => page.$$eval("[data-tactic]", rows => rows.map(row => row.ariaLabel));
  /** Wait for the end of a change: the page takes no input while the engine makes it. */
  const settled = async (name, act) => { const from = Date.now(); await act(); await page.waitForFunction(() => !document.getElementById("page").inert); if (name) seen.times[name] = Date.now() - from; };
  const down = async (count, key = "ArrowDown") => { for (let i = 0; i < count; i++) await press(key); };
  const until = async wanted => {
    for (const end = Date.now() + 90000; Date.now() < end; await page.waitForTimeout(40)) {
      const now = await which();
      if (now === wanted) return;
      if (now === "choose" || await page.$("section.over") && now === "pitch") await press("Enter");
    }
    throw new Error(`waited for ${wanted}`);
  };
  try {
    await page.goto(url); await at("start"); await page.setInputFiles("#save-file", save); await at("desk"); await down(5); await press("Enter"); await at("round"); await press("Enter"); await at("menu"); await shot("menu");
    // The squad of the match that waits: two players changed over, a position, the man a player marks.
    await settled("squad", () => press("Space")); await at("squad"); seen.squad = await roster(); await down(3); await press("Enter"); await down(9);
    await settled("swap", () => press("Enter")); seen.swapped = await roster(); await down(12, "ArrowUp"); await settled("position", () => press("r"));
    // An eleven without a goalkeeper: the original refuses it at the kick-off, and the menu stays.
    await settled("", () => press("Escape")); await at("menu"); await press("Enter"); await at("choose"); await press("Enter"); await at("menu"); seen.refused = await status(); await shot("refused");
    await settled("", () => press("Space")); await at("squad"); await settled("club", () => press("c")); await down(5); await settled("position", () => press("r")); await shot("squad");
    await press("t"); await at("player-tactics"); await down(4); seen.mark = [(await lines()).at(-1)]; await settled("mark", () => press("Enter")); await settled("", () => press("Enter")); seen.mark.push((await lines()).at(-1)); await shot("player-tactics");
    await press("Escape"); await at("squad"); await settled("", () => press("Escape")); await at("menu");
    // The team's tactics, and the menu with the new eleven.
    await settled("", () => press("t")); await at("team-tactics"); await press("ArrowDown"); await settled("team", () => press("Enter")); seen.team = await status(); await shot("team-tactics");
    await settled("", () => press("Escape")); await at("menu"); seen.menu = await all(); await press("ArrowDown", "ArrowDown", "Enter"); await at("choose"); await press("Enter");
    // A pause: a player's position and his own tactics.
    await at("pitch"); await page.waitForFunction(() => Number(document.getElementById("page").dataset.sample) > 5, null, { timeout: 60000 }); await press("Escape");
    await until("bench"); seen["pause keys"] = await all(); await shot("pause"); await down(4); const place = () => page.textContent("[data-value=position]");
    seen["pause position"] = [await place()]; await settled("pause position", () => press("r")); seen["pause position"].push(await place()); await press("t"); await at("player-tactics"); seen["pause tactic"] = [await lines()];
    await settled("pause tactic", () => press("Enter")); seen["pause tactic"].push(await lines()); await shot("pause-tactics"); await press("Escape"); await at("bench"); await press(" ");
    // Half time: the menu, the team, the bench with a new position.
    await at("pitch"); await press("r"); await until("board"); await press("Enter"); await at("menu"); seen["half menu"] = await all(); await shot("half-menu");
    await press("t"); await at("team-tactics"); await settled("half team", () => press("Enter")); seen["half team"] = await status(); await shot("half-team"); await press("Escape"); await at("menu");
    await press("Space"); await at("bench"); await down(5); const card = () => page.textContent("[data-value=position]");
    seen["half position"] = [await card()]; await settled("half position", () => press("r")); seen["half position"].push(await card()); await shot("half-bench"); await press(" "); await until("board");
  } catch (error) { seen.failure = `${error}\n${await all().catch(() => "")}`; await shot("failure"); }
  console.log(JSON.stringify(seen));
  await browser.close();
})();
