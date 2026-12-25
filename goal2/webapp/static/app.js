// [designed: T393, #1130] The web app's screens and their keys. Each screen is drawn on the 90 x 28 grid as goal2/ui draws it (docs/ui.md); what it
// shows comes from host.py. A screen is a function that draws the page and returns its keys: [{ keys, caption, words, run, enter }].
import { COLS, H, W, corner, fit, frame, page, put, rule, runs, setGlyphs, stencil, text } from "./grid.js";

const HANG_ON = "Hang on a tick";       // [confirmed: T156-R1 step 2] the original's words while a game is prepared
const DOS = ["#000000", "#0000aa", "#00aa00", "#00aaaa", "#aa0000", "#aa00aa", "#aa5500", "#aaaaaa",
  "#555555", "#5555ff", "#55ff55", "#55ffff", "#ff5555", "#ff55ff", "#ffff55", "#ffffff"];

// -- the worker --------------------------------------------------------------------------------------------------
const worker = new Worker("worker.js", { type: "module" }), waiting = new Map();
let requests = 0;
worker.onmessage = ({ data: { id, answer, failure } }) => {
  const { resolve, reject } = waiting.get(id);
  waiting.delete(id);
  if (failure) reject(new Error(failure));
  else if (answer.error) reject(Object.assign(new Error(answer.error), { refusal: true }));
  else resolve(answer);
};
worker.onerror = event => { for (const { reject } of waiting.values()) reject(new Error(event.message || "the game's worker stopped")); waiting.clear(); };
/** One request of host.py. A refusal in words for the player rejects with `refusal`. */
const ask = (name, args, file) => new Promise((resolve, reject) => {
  waiting.set(++requests, { resolve, reject });
  worker.postMessage({ id: requests, name, args, file }, file ? [file] : []);
});

// -- the screens' frame ------------------------------------------------------------------------------------------
let bindings = [], typing = null, drawn = 0;
/** Draw a screen: the page is emptied, `draw` fills it and names its keys; `type` takes printable characters. */
function show(name, draw, { tone = "hint", type = null } = {}) {
  drawn += 1;
  page.replaceChildren();
  page.dataset.screen = name;
  bindings = draw() ?? [];
  typing = type;
  const lines = [bindings.filter(b => b.top), bindings.filter(b => !b.top)];
  lines.forEach((line, i) => {
    const bar = put(page, "nav", 0, 26 + i, COLS, 1);
    bar.id = i ? "keys" : "keys-top";
    let col = 0;
    for (const b of line.filter(b => b.words)) {
      const words = b.enter ? ` ${b.words} Enter ` : "", width = b.enter ? words.length : b.caption.length + 1 + b.words.length;
      const button = put(bar, "button", col, 0, width, 1, b.enter ? "plate" : "", words);
      if (!b.enter) button.append(Object.assign(document.createElement("span"), { textContent: b.caption, className: tone === "hint" ? "bright" : "" }),
        Object.assign(document.createElement("span"), { textContent: ` ${b.words}`, className: tone }));
      button.style.position = "absolute";
      button.tabIndex = -1;
      button.onclick = () => b.run?.();
      col += width + 2;
    }
  });
}
addEventListener("keydown", event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.target instanceof HTMLInputElement && event.target.type === "file") return;
  const any = bindings.find(b => b.keys.includes("any"));
  if (["Shift", "Control", "Alt", "Meta"].includes(event.key)) return;
  if (typing && (event.key === "Backspace" || event.key.length === 1)) { event.preventDefault(); typing(event.key); return; }
  const binding = bindings.find(b => b.keys.some(key => key.toLowerCase() === event.key.toLowerCase())) ?? any;
  if (!binding) return;
  event.preventDefault();
  binding.run?.();
});
const key = (keys, caption, words, run, more) => ({ keys: [keys].flat(), caption, words, run, ...more });
const enter = (words, run) => key("Enter", "Enter", words, run, { enter: true });

/** Hand the worker a GOAL.DAT. The page notes whether the engine's compiled part is in use. */
const load = async file => { page.dataset.compiled = (await ask("load", {}, file)).compiled; };

/** A failure no screen has words for: what happened, and the way back. */
function broken(error) {
  show("broken", () => {
    corner();
    text(page, "goal2 stopped", "bad", 14, 1);
    text(page, `${error.message}\n\nReload the page to start again.`, "wrap", 0, 7, COLS, 16);
    return [enter("Reload", () => location.reload())];
  });
}
/** Run `work` while the current screen shows it is busy; a refusal goes to `refused`, anything else to the broken screen. */
async function busy(work, refused = broken) {
  const at = drawn;
  bindings = [];
  typing = null;
  try { return await work(); } catch (error) { if (drawn === at || !error.refusal) (error.refusal ? refused : broken)(error); }
}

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

const STORE = "goal2", FILE = "GOAL.DAT";
const database = () => new Promise((resolve, reject) => {
  const opening = indexedDB.open(STORE, 1);
  opening.onupgradeneeded = () => opening.result.createObjectStore("files");
  opening.onsuccess = () => resolve(opening.result);
  opening.onerror = () => reject(opening.error);
});
async function stored(value) {
  try {
    const files = (await database()).transaction("files", value ? "readwrite" : "readonly").objectStore("files");
    const asked = value ? files.put(value, FILE) : files.get(FILE);
    return await new Promise((resolve, reject) => { asked.onsuccess = () => resolve(asked.result); asked.onerror = () => reject(asked.error); });
  } catch { return undefined; }         // a browser that keeps nothing: the player picks the file again next time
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
  if (await offer("the copy kept in this browser", () => stored())) return start();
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
      await stored(bytes);
      start();
    };
    page.append(input);
    return [enter("Choose GOAL.DAT", () => input.click())];
  });
}

function start() {
  show("start", () => {
    titlePage("Enter to start a new game");
    const box = frame(page, "new game", 6, 5, 78, 7);
    text(box, "Take a country through qualifying to the finals.", "bright", 0, 1);
    text(box, "The whole game runs in this page: nothing is sent to a server.", "", 0, 2);
    text(box, "This is an early version: a career opens up to the manager's desk and\ncannot be saved yet.", "", 0, 4, 78, 2);
    return [enter("New game", () => managers())];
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
      key("ArrowRight", "→", "", step(1)), key([], "←→", "number"), key("Escape", "Esc", "back to title", start), enter("Accept", accept)];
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
  (card.strips ?? [7, 7, 7]).forEach((colour, i) => { text(box, "☻", "", SUB + 10 + i * 2, 6).style.color = DOS[colour & 15]; });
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
  card.characteristics.forEach(([name, cells], i) => {
    text(box, name, "label", AT + 0.25, 13 + i);
    cells.forEach(([letter, lit], c) => { const node = text(box, letter === "■" ? "▪" : letter, lit ? "on" : letter === "■" ? "hint" : "value", AT + 9 + c, 13 + i); node.setAttribute("aria-hidden", letter === "■"); });
  });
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
    busy(async () => { const { pages } = await ask("start", { country: chosen().number, name }); bulletin(pages, desk); }, why => { note = why.message; error = true; draw(); });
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
        Object.assign(shirt.style, { width: "12px", height: "14px", background: DOS[country.shirt & 15], border: "1px solid var(--text-normal)" });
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

// -- S06 ---------------------------------------------------------------------------------------------------------
async function desk() {
  const view = await busy(() => ask("desk"));
  if (!view) return;
  const later = "This part of the web app is still to come.";
  const options = ["team info", "fixture list", "tournament", "history", `select squad (${view.capacity}, ${view.free} free)`, "play next game"];
  let on = 0, note = view.sacked ? "The manager has been dismissed." : "";
  const ranks = (box, team, row) => [["world", team.world], [team.continent, team.continental]].forEach(([name, rank], i) => { text(box, name, "label", 0.125, row + i); text(box, rank, "bright", 8, row + i); });
  const choose = i => () => { on = i; note = later; draw(); };
  function draw() {
    show("desk", () => {
      corner();
      const words = view.title.split(" "), cup = view.title === "World Cup";
      if (cup) { stencil(page, "World cup", 12, 1, 18, 3, "title-banner"); text(page, view.year, "value center", 12, 0, 18); text(page, view.phase, "value center", 12, 4, 18); }
      else {
        stencil(page, words.slice(0, -1).join(" "), 12, 0, 18, 2, "title-banner"); stencil(page, words.at(-1), 12, 3, 18, 2, "title-banner");
        text(page, `${view.year} ${view.phase}`.trim(), "value center", 12, 2, 18);
      }
      let box = frame(page, "manager", 0, 5, 30, 3, "label");
      text(box, "name", "label", 0.125, 1); text(box, view.manager, "bright", 8, 1); text(box, "rating", "label", 0.125, 2); text(box, view.rating, "bright", 8, 2);
      box = frame(page, "team", 0, 9, 30, 4, "label");
      text(box, view.team.name, "bright", 0.125, 1); ranks(box, view.team, 2);
      box = frame(page, "next opponents", 0, 14, 30, 5, "label");
      if (view.opponent) { text(box, view.opponent.name, "value", 0.125, 1); ranks(box, view.opponent, 2); text(box, view.opponent.kind, "", 1, 4); } else text(box, "No scheduled match", "", 0.125, 1);
      box = frame(page, "managers", 0, 20, 30, 3, "label");
      text(box, `${view.number} · ${view.manager}\n(${view.team.name})`, "bright", 0.125, 1, 29, 2);
      options.forEach((words, i) => {
        const button = put(page, "button", 31, 1 + 3 * i + (i === 5 ? 1 : 0), 34, 2, `box ${i === on ? "on" : "heading"}`, ` ${words}`);
        button.tabIndex = -1;
        button.onclick = choose(i);
      });
      if (view.opponent) { text(page, view.opponent.name, "value", 32, 15); text(page, view.opponent.kind, "", 32, 16).style.background = "var(--ground)"; }
      const line = text(page, note, "wrap bad", 31, 20, 34, 3);
      line.setAttribute("role", "status");
      box = frame(page, view.team.name.toLowerCase(), 66, 0, 24, 1 + view.squad.length + 1);
      view.squad.forEach(([code, position, player], i) => text(box, `${code} ${player}`, position, 0.5, 1 + i + (i > 10 ? 1 : 0), 23));
      text(page, "Use ↑↓ to\nfind option\nHit Enter to\nselect option", "hint center", 66, 22, 24, 4);
      return [key("ArrowUp", "", "", () => { on = Math.max(0, on - 1); note = ""; draw(); }), key("ArrowDown", "", "", () => { on = Math.min(options.length - 1, on + 1); note = ""; draw(); }),
        key([], "↑↓", "choose"), enter(options[on][0].toUpperCase() + options[on].slice(1).replace(/ \(.*/, ""), choose(on))];
    }, { tone: "heading" });
  }
  draw();
}

// -- the start ---------------------------------------------------------------------------------------------------
fit();
addEventListener("resize", fit);
show("loading", () => { titlePage(`${HANG_ON}: loading the game`).classList.add("busy"); });
try {
  setGlyphs(await (await fetch("glyphs.json")).json());
  await data();
} catch (error) { broken(error); }
