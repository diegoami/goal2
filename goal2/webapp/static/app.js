// [designed: T393, #1130] The web app's screens and their keys. Each screen is drawn on the 90 x 28 grid as goal2/ui draws it (docs/ui.md); what it
// shows comes from host.py. A screen is a function that draws the page and returns its keys: [{ keys, caption, words, run, enter }].
import { desk, question } from "./career.js";
import { COLS, W, corner, dos, fit, frame, page, put, rule, runs, setGlyphs, strips, text, traits } from "./grid.js";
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
    return [enter("Choose GOAL.DAT", () => input.click())];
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
      text(box, "This is an early version: you can choose your squad and tactics and save.\nThe matches cannot be played yet.", "", 0, 4, 78, 2);
    }
    if (note) text(page, note, "bad wrap", 6, 12, 78, 1).setAttribute("role", "alert");
    const file = picker();
    return [...newest ? [key("y", "Y", "load a saved game", () => savedList(games), { top: true })] : [], key("n", "N", "new game", () => managers(), { top: true }),
      key("i", "I", "import a save", () => file.click(), { top: true }), newest ? enter("Continue", () => open(newest)) : enter("New game", () => managers())];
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
/** The country card, as goal2/ui/s04_country.py's RuledCountryCard places it. */
function countryCard(card) {
  const box = put(page, "section", 0, 5, 60, 21, "card"), LEFT = 33, AT = 34, RIGHT = 26, SUB = 16;
  for (const [col, width] of [[0, 2], [33.5, 2], [60 - 0.125, 2]]) Object.assign(put(box, "div", col, 0.5, 1, 20.5).style, { width: `${width}px`, background: "var(--frame-dark)" });
  Object.assign(put(box, "div", 0, 21, 60, 1).style, { height: "2px", background: "var(--frame-dark)", marginTop: "-2px" });
  const left = (label, row) => rule(box, label, 0.125, row, LEFT), right = (label, row) => rule(box, label, AT, row, RIGHT - 0.125, true);
  const pair = (label, value, row, col = SUB, gap = 1) => { text(box, label, "label", col, row); text(box, value, "bright", col + label.length + gap, row); };
  left("team", 0); text(box, card.name, "bright", 0.125, 1); pair("status", card.status, 1);
  left("manager", 2); text(box, card.manager, "bright", 0.125, 3); pair("skill", card.skill, 3);
  left("ranking now top", 4);
  [["World", card.world, card.top_world], [card.continent, card.continental, card.top_continental]].forEach(([name, now, top], i) => {
    text(box, name, "label", 0.125, 5 + i); text(box, now, "bright right", 7, 5 + i, 3); text(box, top, "bright right", 11, 5 + i, 3);
  });
  pair("formation", card.formation, 5);
  text(box, "strips", "label", SUB, 6);
  strips(box, card.strips, SUB + 10, 6);
  left("line-up", 7);
  runs(box, card.eleven.map(([code, line]) => [`${code} `, line]), 0.125, 8, LEFT - 1);
  left("skills", 9);
  card.skills.forEach(([name, cells], i) => {
    rule(box, name, 0.125, 10 + i, 8).firstChild.className = "label";
    const bar = put(box, "div", 8, 10 + i, 25, 1, "bar");
    Object.assign(bar.style, { height: "18px", marginTop: "7px" });
    bar.append(Object.assign(document.createElement("i"), { style: `width: ${cells * 4}%` }));
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", `${name} ${cells} of 25`);
  });
  const line = ([name, value], row) => {
    rule(box, name, AT + 0.25, row, RIGHT - 0.5).firstChild.className = "label";
    text(box, value, "bright", 60 - value.length - 0.125, row).style.background = "var(--ground)";
  };
  right("tactics", 0); right("team tactics", 1); card.team_tactics.forEach((row, i) => line(row, 2 + i));
  right("player defaults", 5); card.player_defaults.forEach((row, i) => line(row, 6 + i));
  right("characteristics", 11);
  runs(box, card.averages.flatMap(([name, value]) => [[`${name} `, "label"], [`${value}   `, "value"]]), AT + 0.25, 12, RIGHT - 1);
  traits(box, card.characteristics, AT + 0.25, 13);
}

function countries(list) {
  const byNumber = new Map(list.countries.map(country => [country.number, country])), cards = new Map();
  let continental = true, order = list.by_continent, index = 0, name = null, note = "", error = false, timer;
  const chosen = () => byNumber.get(order[index]);
  const move = by => () => { index = Math.min(order.length - 1, Math.max(0, index + by)); draw(); };
  const group = by => () => { const page = Math.min(order.length / list.group - 1, Math.max(0, Math.floor(index / list.group) + by)); index = page * list.group + index % list.group; draw(); };
  const other = () => { const number = order[index]; continental = !continental; order = continental ? list.by_continent : list.by_world; index = order.indexOf(number); draw(); };
  const begin = () => {
    if (!name.trim()) { note = "Type the manager's name.\nEnter: start · Esc: cancel\n14 characters maximum"; error = true; return draw(); }
    note = `${HANG_ON}:\nstarting the career…`; error = false; draw();
    busy(async () => { const { pages } = await ask("start", { country: chosen().number, name }); bulletin(pages, () => desk(leave)); }, why => { note = why.message; error = true; draw(); });
  };
  /** The card of the highlighted country: asked for once it has been highlighted for a moment, and kept. */
  function card() {
    const number = chosen().number;
    if (cards.has(number)) {
      const known = cards.get(number);
      text(page, `first: ${known.first}`, "", 13, 1, 76);
      return countryCard(known);
    }
    text(page, `${chosen().name}…`, "", 1, 6);
    clearTimeout(timer);
    timer = setTimeout(() => ask("card", { country: number }).then(answer => { cards.set(number, answer); if (page.dataset.screen === "country" && chosen().number === number) draw(); }, broken), 120);
  }
  function draw() {
    const naming = name !== null, from = Math.floor(index / list.group) * list.group;
    show("country", () => {
      corner();
      text(page, naming ? "Player 1 · type your manager's name" : "Player 1 · choose your country", naming ? "value" : "", 13, 0);
      if (!naming) text(page, "Use ←→↑↓ to browse, then Enter to select", "hint", 13, 2);
      text(page, "Primary shirt colour", "heading", 65, 0);
      const box = frame(page, continental ? "continental rank" : "world rank", 61, 3, 29, 18);
      order.slice(from, from + list.group).forEach((number, i) => {
        const country = byNumber.get(number), row = put(box, "button", 0.125, 1 + i, 28.75, 1, from + i === index ? "on" : "bright");
        row.dataset.country = country.name;
        const shirt = put(row, "i", 0.4, 0.25, 1, 1);
        Object.assign(shirt.style, { width: "12px", height: "14px", background: dos(country.shirt), border: "1px solid var(--text-normal)" });
        text(row, country.name, "", 1.8, 0, 20);
        text(row, continental ? country.continental : country.world, "right", 24, 0, 4.6);
        row.tabIndex = -1;
        row.onclick = () => { if (!naming) { index = from + i; draw(); } };
      });
      text(box, `${from + list.group} of ${order.length} · ←→ next group`, "", 0.125, 17);
      frame(page, naming ? "type your name" : "manager's name", 61, 21, 29, 5);
      if (naming) {
        const field = text(page, name || " ", "on", 61.25, 22, 28.5);
        field.id = "name";
        text(page, `${name.length} / 14`, "on right", 82, 22, 7.75);
      }
      text(page, note || (naming ? "Type your name.\nEnter: start career\nEsc: choose country" : "Choose a country, then\nEnter to enter your name."), `wrap ${error ? "bad" : ""}`, 61.25, naming ? 23 : 22, 28.5, 3);
      card();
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

// -- S05 ---------------------------------------------------------------------------------------------------------
/** [confirmed: bulletin.png, t156-011; #680, T269] The news: three papers, any key for the next page. */
function bulletin(pages, then, at = 0) {
  if (!pages.length) return then();
  const next = () => at + 1 < pages.length ? bulletin(pages, then, at + 1) : then();
  show("bulletin", () => {
    for (let row = 1; row < 25; row++) Object.assign(put(page, "i", row <= 5 ? 13 : 0, row, 1, 1).style, { width: `${(row <= 5 ? 77 : 90) * W}px`, height: "2px", background: "var(--frame-dark)", marginTop: "-2px" });
    corner();
    const styles = { left: [2, 7, 27, 16, "#aaaaaa", "#aa0000", "#000000"], middle: [30, 5, 30, 19, "#0000aa", "#ffaa00", "#ffffff"], right: [61, 7, 27, 16, "#00aa00", "#ffffff", "#000000"] };
    for (const [name, [col, row, cols, rows, ground, head, ink]] of Object.entries(styles)) {
      const { masthead, lines } = pages[at][name], paper = put(page, "article", col, row, cols, rows, "paper");
      Object.assign(paper.style, { background: ground, color: ink, borderColor: ground, outlineColor: ink });
      text(paper, masthead, "center", 1, 1, cols - 2).style.color = head;
      text(paper, lines.join("\n"), "center", 1, 3, cols - 2, lines.length);
      for (let line = lines.length + 4; line < rows - 1; line++)
        for (const from of [1, cols / 2 + 0.5]) Object.assign(put(paper, "i", from, line, cols / 2 - 1.5, 1).style, { background: `repeating-linear-gradient(90deg, ${ground} 0 5px, transparent 5px 16px), linear-gradient(transparent 9px, ${ink} 9px 11px, transparent 11px 15px, ${ink} 15px 17px, transparent 17px 21px, ${ink} 21px 23px, transparent 23px)` });
      if (name === "left" && rows - lines.length - 4 >= 6) put(paper, "i", 5, lines.length + 5, cols - 10, rows - lines.length - 8).style.background =
        `conic-gradient(${ink} 25%, transparent 0 50%, ${ink} 0 75%, transparent 0) 0 0 / 4px 4px`;     // the halftone picture
    }
    const count = text(page, `FRONT PAGE · ${at + 1} OF ${pages.length}`, "bright right", 59, 0, 29);
    count.style.background = "var(--ground)";
    put(page, "button", 38, 25, 14, 1, "plate center", "hit any key").onclick = next;
    return [key("any", "", "", next), enter("Next page", next)];
  });
}

// -- the start ---------------------------------------------------------------------------------------------------
fit();
addEventListener("resize", fit);
show("loading", () => { titlePage(`${HANG_ON}: loading the game`).classList.add("busy"); });
try {
  setGlyphs(await (await fetch("glyphs.json")).json());
  await data();
} catch (error) { broken(error); }
