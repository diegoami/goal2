// [designed: T393, #1130] The web app's screens and their keys. Each screen is drawn on the 90 x 28 grid as goal2/ui draws it (docs/ui.md); what it
// shows comes from host.py. A screen is a function that draws the page and returns its keys: [{ keys, caption, words, run, enter }].
import { desk } from "./career.js";
import { COLS, corner, countryList, dos, fit, frame, page, panels, put, rule, runs, setGlyphs, setPanels, sheet, text } from "./grid.js";
import { bulletin, desktopApp, downloadLink, question, say, teamCard } from "./parts.js";
import { HANG_ON, ask, broken, busy, enter, key, load, savedGames, show, store, when } from "./shell.js";

// -- S01 and S02 -------------------------------------------------------------------------------------------------
/** [confirmed: title-load-prompt.png; T291] The original's title page. */
function titlePage(foot, line = "THE international soccer management game") {
  put(page, "i", 0, 0, COLS, 26, "ground");
  corner();
  frame(page, "", 75, -1, 15, 6);
  [["(c)", "heading"], ["new", ""], ["era", ""], ["software", ""], ["1993", "heading"]].forEach(([words, name], row) => text(page, words, `center ${name}`, 75, row, 15));
  for (const row of [12.5, 14.5, 16.5, 18.5, 20.5, 22.5]) rule(page, "", 0, row - 0.5, COLS);
  text(page, line, "heading center", 0, 13, COLS);
  const credit = (row, parts) => runs(page, parts, 0, row, COLS, "center");
  credit(17, [["design and coding : "], ["Mantra", "bright"], [" and "], ["L.B.", "bright"]]);
  credit(19, [["testing and feedback : "], ["Celtic Ray", "bright"], [", "], ["Mr Scott", "bright"], [", "], ["Big Mac", "bright"], [" and "], ["Carl Wilky", "bright"]]);
  credit(21, [["distribution : "], ["Silverwitch", "bright"], [" and "], ["Tom de Notre Dame", "bright"]]);
  const status = text(page, foot, "heading center", 0, 24, COLS);
  status.setAttribute("role", "status");
  return status;
}

/** [designed: owner, 2026-12-24] GOAL.DAT from the deployment's URL; when that fails, the player's own copy, kept in this browser. */
async function data() {
  const failures = [];
  const { goal_dat_url: url } = await (await fetch("config.json")).json();
  const offer = async (from, read) => {
    let file;
    try { file = await read(); } catch (error) { failures.push(`${from}: ${error.message}`); }
    if (!file) return false;
    try { await load(file.slice(0)); } catch (error) {
      if (!error.refusal) throw error;          // the game itself did not start: no other file will help
      failures.push(`${from}: ${error.message}`);
      return false;
    }
    return true;
  };
  if (url && await offer("the game's site", async () => {
    const reply = await fetch(url);
    if (!reply.ok) throw new Error(`the file is not there (${reply.status})`);
    return reply.arrayBuffer();
  })) return start();
  if (await offer("the copy kept in this browser", () => store("files", "get", "GOAL.DAT").catch(() => undefined))) return start();
  importFile(failures);
}

function importFile(messages) {
  show("import", () => {
    corner();
    text(page, "first start", "bright", 13, 0);
    text(page, "goal2 plays the original's game from its data file, GOAL.DAT, and could not\nload it. Choose your own copy: it is checked, stays in this browser and is\nsent nowhere.", "", 13, 1, 76, 3);
    const box = frame(page, "import your game data", 0, 5, COLS, 12);
    text(box, messages.join("\n") || "The site has no copy of the file.", "bad wrap", 1, 2, COLS - 2, 8).setAttribute("role", "alert");
    text(page, "Or play the version for Windows, which reads the same file:", "", 1, 19);
    downloadLink(1, 20);
    const input = Object.assign(document.createElement("input"), { type: "file", id: "file", hidden: true });
    input.onchange = async () => {
      const file = input.files[0];
      if (!file) return;
      const bytes = await file.arrayBuffer();
      try { await load(bytes.slice(0)); } catch (error) { return error.refusal ? importFile([`${file.name}: ${error.message}`]) : broken(error); }
      await store("files", "put", bytes, "GOAL.DAT").catch(() => {});    // a browser that keeps nothing: the player picks the file again next time
      start();
    };
    page.append(input);
    return [key("d", "D", "desktop app", desktopApp), enter("Choose GOAL.DAT", () => input.click())];
  });
}

/** Leave the open career, if there is one, for the title page. */
const leave = () => { ask("close").catch(() => {}); start(); };
async function start(note = "") {
  const games = await savedGames(), [newest] = games;
  show("start", () => {
    titlePage(newest ? "Do you want to load a saved game? (Y/N)" : "Enter to start a new game");
    const box = frame(page, newest ? "continue" : "new game", 6, 5, 78, 7);
    if (newest) {
      const line = put(box, "button", 0.125, 1, 77.75, 2, "on", `Continue ${newest.country}, ${newest.year_stage}`);
      line.onclick = () => open(newest);
      ["manager", "next"].forEach((name, i) => { text(box, name, "label", 0.125, 3 + i); text(box, newest[name], "bright", 8, 3 + i); });
      text(box, "saved", "label", 0.125, 5); text(box, `“${newest.name}” · ${when(newest.saved)}`, "bright", 8, 5);
    } else {
      text(box, "Take a country through qualifying to the finals.", "bright", 0, 1);
      text(box, "The whole game runs in this page: nothing is sent to a server.", "", 0, 2);
      text(box, "This is an early version: team info, the tournament, history and help are\nstill to come. The desktop app has them.", "", 0, 4, 78, 2);
    }
    if (note) text(page, note, "bad wrap", 6, 12, 78, 1).setAttribute("role", "alert");
    downloadLink(27, 2);
    const file = picker();
    return [...newest ? [key("y", "Y", "load a saved game", () => savedList(games), { top: true })] : [], key("n", "N", "new game", () => managers(), { top: true }),
      key("i", "I", "import a save", () => file.click(), { top: true }), key("d", "D", "desktop app", desktopApp, { top: true }), newest ? enter("Continue", () => open(newest)) : enter("New game", () => managers())];
  }, { tone: "value" });
}

/** The page's file field for a save: another browser's export, or a native career's file from the desktop. */
function picker() {
  const input = Object.assign(document.createElement("input"), { type: "file", id: "save-file", hidden: true });
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    const bytes = await file.arrayBuffer();
    await busy(async () => {
      const { unsaved, ...record } = await ask("open", {}, bytes.slice(0)), there = (await savedGames()).some(game => game.name === record.name);
      const keep = async () => { const kept = await store("saves", "put", { ...record, file: file.name, bytes }, record.name).then(() => true, () => false);
        if (!kept) await ask("not_kept");
        desk(leave, kept ? `“${record.name}” is imported.` : "Imported, but this browser does not keep it."); };
      if (there) question(() => titlePage("Import a save"), "import", `A save named “${record.name}” is there already. Replace it?`, keep, leave, leave);
      else await keep();
    }, error => start(`${file.name}: ${error.message}`));
  };
  page.append(input);
  return input;
}

const open = (game, games) => busy(async () => { await ask("open", {}, game.bytes.slice(0)); desk(leave); },
  error => games ? savedList(games, games.indexOf(game), `“${game.name}” cannot be opened: ${error.message}`) : start(`“${game.name}” cannot be opened: ${error.message}`));

/** S02's named list, after Y [designed: owner, 2026-12-02, #1035]; exporting and removing a save are the browser's: it has no folder to look in. */
function savedList(games, on = 0, note = "") {
  const SHOWN = 5, top = Math.max(0, Math.min(on - 2, games.length - SHOWN)), game = games[on], go = i => savedList(games, Math.max(0, Math.min(games.length - 1, i)));
  const output = () => {
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([game.bytes])), download: game.file });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    savedList(games, on, `“${game.name}” is exported as ${game.file}.`);
  };
  const remove = () => question(() => savedPage(), "remove", `Remove “${game.name}” from this browser?`, async () => {
    await store("saves", "delete", game.name);
    const left = games.filter(other => other !== game);
    left.length ? savedList(left, Math.min(on, left.length - 1)) : start();
  }, () => go(on), () => go(on));
  function savedPage() {
    titlePage("Which saved game? ↑↓ choose, Y or Enter load, Esc back", "");
    const box = frame(page, "saved games", 0, 5, COLS, 12);
    box.classList.add("over");
    const at = [["name", 0.125, 17], ["country", 18, 15], ["year_stage", 34, 23], ["next", 58, 15], ["saved", 74, 15]];
    at.forEach(([name, col]) => text(box, name === "year_stage" ? "year · stage" : name, "label", col, 1));
    games.slice(top, top + SHOWN).forEach((saved, i) => {
      const line = put(box, "button", 0, 2 + 2 * i, COLS, 2, top + i === on ? "on" : "bright");
      line.dataset.save = saved.name;
      line.tabIndex = -1;
      at.forEach(([name, col, cols]) => text(line, name === "saved" ? when(saved.saved) : saved[name], "wrap cut", col, 0, cols, 2));
      line.onclick = () => top + i === on ? open(game, games) : go(top + i);
    });
    text(page, note, "value wrap", 0, 18, COLS, 2).setAttribute("role", "status");
  }
  show("saves", () => {
    savedPage();
    const file = picker(), load = () => open(game, games);
    return [key("y", "Y", "load", load, { top: true }), key("n", "N", "new game", () => managers(), { top: true }), key("e", "E", "export", output, { top: true }), key("i", "I", "import", () => file.click(), { top: true }),
      key("Delete", "Del", "remove", remove, { top: true }), key("ArrowUp", "", "", () => go(on - 1)), key("ArrowDown", "", "", () => go(on + 1)), key([], "↑↓", "choose save"), key("Escape", "Esc", "back", () => start()), enter("Load", load)];
  }, { tone: "value" });
}

// -- S03 ---------------------------------------------------------------------------------------------------------
function managers(year = String(new Date().getFullYear()), chosen = 1, note = "", editing = false) {
  const accept = () => {
    if (chosen > 1) return managers(year, chosen, "2 to 6 managers come later: choose 1.");
    line.textContent = `${HANG_ON}: preparing the 128 countries`;
    line.classList.add("busy");
    const now = new Date(), local = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 23);
    busy(async () => countries(await ask("browse", { year: Number(year), now: local })), error => managers(year, chosen, error.message));
  };
  let line;
  show("managers", () => {
    line = titlePage(note || "Use ←→ to choose a number · Enter to accept", "");
    if (note) line.className = line.className.replace("heading", "bad");
    const box = frame(page, "new game · step 1 of 3", 6, 5, 78, 7);
    text(box, "Each manager takes a country of their own; they play in turn at the desk, and\nthe country and name steps repeat for each.", "", 0, 1, 78, 2);
    text(box, "Starting year", "", 0, 3);
    const field = put(box, "button", 14, 3, 6, 1, editing ? "plate" : "bright", ` ${year.padEnd(4)}`);
    field.onclick = () => managers(year, chosen, "", !editing);
    const opening = text(box, "", "wrap", 23, 3, 54, 2);
    ask("opening", { year: Number(year) }).then(({ start: first, competition }) => {
      opening.textContent = `the clock's year, as the original: the game starts\nin ${first} with ${competition}`;
    }, error => { opening.textContent = error.message; });
    text(page, "How many managers?", "heading", 12, 13);
    for (let n = 1; n <= 6; n++) put(page, "button", 31 + (n - 1) * 4, 12.5, 2, 2, n === chosen ? "on center" : "center", String(n)).onclick = () => managers(year, n);
    text(page, "2 to 6: coming later", "", 56, 13);
    const step = by => () => managers(year, Math.min(6, Math.max(1, chosen + by)));
    return [key("Tab", "Tab", "starting year", () => managers(year, chosen, "", !editing), { top: true }), key("ArrowLeft", "←", "", step(-1)),
      key("ArrowRight", "→", "", step(1)), key([], "←→", "number"), key("Escape", "Esc", "back to title", () => start()), enter("Accept", accept)];
  }, { tone: "value", type: editing ? letter => managers(letter === "Backspace" ? year.slice(0, -1) : /\d/.test(letter) && year.length < 4 ? year + letter : year, chosen, "", true) : null });
}

// -- S04 ---------------------------------------------------------------------------------------------------------
function countries(list) {
  const byNumber = new Map(list.countries.map(country => [country.number, country])), cards = new Map();
  let continental = true, order = list.by_continent, index = 0, name = null, note = "", error = false, timer;
  const chosen = () => byNumber.get(order[index]);
  const move = by => () => { index = Math.min(order.length - 1, Math.max(0, index + by)); draw(); };
  const group = by => () => { const page = Math.min(order.length / list.group - 1, Math.max(0, Math.floor(index / list.group) + by)); index = page * list.group + index % list.group; draw(); };
  const other = () => { const number = order[index]; continental = !continental; order = continental ? list.by_continent : list.by_world; index = order.indexOf(number); draw(); };
  const begin = () => {
    if (!name.trim()) { note = "Type the manager's name first (maximum 14). Enter: start · Esc: cancel"; error = true; return draw(); }
    note = `${HANG_ON}: starting the career…`; error = false; draw();
    busy(async () => { const { pages } = await ask("start", { country: chosen().number, name }); bulletin(pages, () => desk(leave)); }, why => { note = why.message; error = true; draw(); });
  };
  /** The card of the highlighted country: asked for once it has been highlighted for a moment, and kept. */
  function card() {
    const number = chosen().number;
    if (cards.has(number)) {
      const known = cards.get(number);
      runs(page, [["line-up ", ""], ...known.eleven.map(([code, line]) => [`${code} `, line])], 0, 24, 40);
      if (name === null && !note) text(page, `first: ${known.first}`, "", 0, 25);
      return teamCard({ ...known, country: known.name, tactics: [...known.team_tactics, ...known.player_defaults].map(([one, word]) => ({ name: one, word })) }, { own: false });
    }
    text(page, `${chosen().name}…`, "", 1, 7);
    clearTimeout(timer);
    timer = setTimeout(() => ask("card", { country: number }).then(answer => { cards.set(number, answer); if (page.dataset.screen === "country" && chosen().number === number) draw(); }, broken), 120);
  }
  function draw() {
    const naming = name !== null, from = Math.floor(index / list.group) * list.group;
    show("country", () => {
      const [player, level, [rankAt, rankCols], shirtAt, field_] = panels.places.select, seen = order.slice(from, from + list.group).map(number => byNumber.get(number));
      sheet(page, "select");
      text(page, "1", "on", player[1], player[0], 1);
      text(page, chosen().level, "on", level[1], level[0]);
      countryList(page, seen.map(country => [country.name, country.colour]), { on: index - from, continental, choose: i => { if (!naming) { index = from + i; draw(); } } });
      seen.forEach((country, i) => {
        const row = panels.places.countries[0] + i;
        text(page, continental ? country.continental : country.world, "right", rankAt, row, rankCols);
        Object.assign(put(page, "i", shirtAt + 0.6, row + 0.3, 1, 1).style, { width: "12px", height: "14px", background: dos(country.shirt), border: "1px solid var(--text-normal)" });
      });
      text(page, `${from + 1}–${from + list.group} of ${order.length}`, "", panels.places.countries[1], 24);
      const words = note || (naming ? "Type your name (maximum 14). Enter: start career · Esc: choose country" : "");
      if (words) say(words, error ? "bad" : "value", 0, 25, panels.places.strip[0] - 1, 1);
      card();
      if (naming) {
        const field = text(page, name.padEnd(field_[2]), "on", field_[1], field_[0], field_[2]);
        field.id = "name"; field.style.whiteSpace = "pre";
      }
      if (naming) return [key([], "Backspace", "erase", () => type("Backspace"), { top: true }), key("Escape", "Esc", "cancel name", () => { name = null; note = ""; error = false; draw(); }), enter("Start the career", begin)];
      return [key([], "↑↓", "country", null, { top: true }), key("ArrowUp", "", "", move(-1)), key("ArrowDown", "", "", move(1)), key("ArrowLeft", "", "", group(-1)), key("ArrowRight", "", "", group(1)),
        key([], "←→", "group of 16", null, { top: true }), key("Insert", "Ins", "world / continental rank", other, { top: true }),
        key("Escape", "Esc", "back", () => managers()), enter(`Choose ${chosen().name}`, () => { name = ""; draw(); })];
    }, { type: naming ? type : null });
  }
  function type(letter) {
    if (letter === "Backspace") name = name.slice(0, -1);
    else if (name.length < 14 && letter >= " " && letter <= "~") name += letter;
    note = ""; error = false;
    draw();
  }
  draw();
}

/** [designed: owner, 2026-12-28, T438] Under the original's words: which of the worker's three steps is being waited for, and for how long. A first
 *  visit downloads Python and the game, and a page that does not change looks broken. */
function waiting() {
  const line = text(page, "", "center", 0, 25, COLS), since = Date.now();
  let step = "starting";
  const say = () => { line.textContent = `${step}: ${Math.floor((Date.now() - since) / 1000)} s`; };
  addEventListener("goal2-doing", ({ detail }) => { step = detail; say(); });
  const clock = setInterval(() => line.isConnected ? say() : clearInterval(clock), 500);
  say();
}

// -- the start ---------------------------------------------------------------------------------------------------
fit();
addEventListener("resize", fit);
show("loading", () => { titlePage(`${HANG_ON}: loading the game`).classList.add("busy"); waiting(); });
try {
  setGlyphs(await (await fetch("glyphs.json")).json());
  setPanels(await (await fetch("panels.json")).json());
  await data();
} catch (error) { broken(error); }
