// [designed: T393] The web app in Chromium, driven by keys and clicks: node web_journey_t393.cjs URL GOAL.DAT [FOLDER for pictures]. Prints one JSON.
const { chromium } = require("playwright");
const { readFileSync } = require("fs");
const [url, goalDat, pictures] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), seen = { errors: [] };
  const open = async () => {
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 1080 } })).newPage();
    page.on("pageerror", error => seen.errors.push(error.message));
    return page;
  };
  // [T411] The way to the desktop app: where the link and its key go, in a page of their own.
  const leads = async (page, act) => { const [other] = await Promise.all([page.context().waitForEvent("page"), act()]); const url = other.url(); await other.close(); return url; };
  const offline = page => page.context().route("https://github.com/**", route => route.fulfill({ body: "" }));
  const at = (page, name) => page.waitForSelector(`#page[data-screen=${name}]`, { timeout: 60000 });
  const shot = async (page, name) => pictures && page.screenshot({ path: `${pictures}/${name}.png` });
  try {
    // The host has the file: from the title to the desk by the keys.
    let page = await open();
    await page.goto(url);
    await at(page, "start"); await shot(page, "start");
    await offline(page); seen.links = [await leads(page, () => page.click("a.link")), await leads(page, () => page.keyboard.press("d"))]; await at(page, "start");
    seen.compiled = await page.$eval("#page", node => node.dataset.compiled);
    await page.keyboard.press("Enter");
    await at(page, "managers");
    await page.keyboard.press("ArrowRight"); await page.keyboard.press("Enter");
    seen.two = await page.textContent("[role=status]");
    await page.keyboard.press("ArrowLeft"); await page.keyboard.press("Tab");
    for (let i = 0; i < 4; i++) await page.keyboard.press("Backspace");
    await page.keyboard.type("1990"); await shot(page, "managers");
    await page.waitForFunction(() => document.getElementById("page").textContent.includes("in 1992"));
    await page.keyboard.press("Enter");
    await at(page, "country");
    await page.waitForSelector(".card");
    seen.first = await page.$$eval("[data-country]", rows => rows.map(row => row.dataset.country));
    await page.keyboard.press("Insert");
    seen.kept = await page.$eval("[data-country].on", row => row.dataset.country);
    await page.keyboard.press("Insert");
    await page.click("[data-country=Holland]");
    await page.waitForFunction(() => document.querySelector(".card")?.textContent.includes("Holland"));
    seen.card = await page.textContent(".card"); await shot(page, "country");
    await page.keyboard.press("Enter"); await page.keyboard.press("Enter");
    seen.nameless = await page.textContent("#page");
    await page.keyboard.type("K Eesx"); await page.keyboard.press("Backspace"); await shot(page, "name");
    await page.keyboard.press("Enter");
    await at(page, "bulletin"); await shot(page, "bulletin");
    seen.news = await page.$$eval("article", papers => papers.map(paper => paper.textContent));
    await page.keyboard.press("Space"); await page.click('[aria-label="hit any key"]');
    await at(page, "desk"); await page.keyboard.press("ArrowDown"); await shot(page, "desk");
    seen.desk = await page.textContent("#page"); seen.links.push(await leads(page, () => page.click("a.link")));
    // No file on the host: the player's own, refused when it is another file, then kept in the browser.
    page = await open();
    let served = 0;
    await page.route("**/GOAL.DAT", route => { served += 1; route.fulfill({ status: 404 }); });
    await page.goto(url);
    await at(page, "import"); await offline(page); seen.links.push(await leads(page, () => page.click("a.link"))); seen.missing = await page.textContent("[role=alert]"); await shot(page, "import");
    await page.setInputFiles("#file", { name: "wrong.dat", mimeType: "application/octet-stream", buffer: Buffer.from("not it") });
    await page.waitForFunction(() => document.querySelector("[role=alert]")?.textContent.includes("wrong.dat"));
    seen.wrong = await page.textContent("[role=alert]");
    await page.setInputFiles("#file", { name: "mine.dat", mimeType: "application/octet-stream", buffer: readFileSync(goalDat) });
    await at(page, "start");
    await page.reload(); await at(page, "start");
    seen.served = served;
  } catch (error) { seen.failure = String(error); }
  console.log(JSON.stringify(seen));
  await browser.close();
})();
