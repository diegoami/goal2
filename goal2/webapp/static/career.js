// [designed: T393, T395, #1130] The screens of an open career: the desk (S06), the fixture list (S11) and saving (S21), drawn as goal2/ui draws them. host.py makes every change; what a list may do comes from it.
import { COLS, banner, countryList, dos, named, page, panels, put, sheet, squadStrip, text } from "./grid.js";
import { goals } from "./goals.js";
import { playRound } from "./match.js";
import { downloadLink, matchRow, over, question, say, teamCard, upDown } from "./parts.js";
import { squad, tactics } from "./team.js";
import { HANG_ON, ask, broken, busy, enter, key, savedGames, show, store, unsaved } from "./shell.js";

const LATER = "This part of the web app is still to come. The desktop app has it.";

// -- S06 ---------------------------------------------------------------------------------------------------------
/** The desk of the open career; `leave` goes to the title page. */
export async function desk(leave, note = "", on = 0) {
  const view = await busy(() => ask("desk"));
  if (!view) return;
  if (view.sacked) note = "The manager has been dismissed.";
  const back = (words = "") => desk(leave, words, on);
  const options = [["team info"], ["fixture list", () => fixtures(back)], ["tournament"], ["history"],
    [`select squad (${view.capacity}, ${view.free} free)`, () => squad(back)], ["play next game", () => { note = `${HANG_ON}…`; draw(); playRound(back, view); }]];
  const choose = i => () => { on = i; note = ""; if (options[i][1]) options[i][1](); else { note = LATER; draw(); } };
  /** [confirmed: 000E `draw_ranks`] A country's two ranks: a managed one's are white, another's in its continent's colour, as the continent's name is. */
  const ranks = (team, row, managed) => {
    const tone = managed ? 15 : team.colour;
    [team.world, team.continental].forEach((rank, i) => { text(page, rank, "right", 10, row + i, 3).style.color = dos(tone); });
    text(page, team.continent, "", 2, row + 1).style.color = dos(team.colour);
  };
  /** [designed: owner, 2026-12-26, #1241; T410; confirmed: t156-013-hub.png] The original's own desk; goal2's words stand at the original's cells. */
  function paint() {
    sheet(page, `desk${view.capacity}`);
    banner(page, view);
    text(page, view.manager, "bright", 3, 7, 14); text(page, view.rating, "bright", 18, 7, 15);
    named(page, view.team.name, 15, 2, 10); ranks(view.team, 12, true);
    if (view.opponent) { named(page, view.opponent.name, view.opponent.colour, 2, 16); ranks(view.opponent, 18); }
    text(page, view.opponent?.kind ?? "No scheduled match", "over", 2, 21);
    text(page, view.manager, "bright", 25, 10, 14);
    const [at, places] = panels.places.options;
    options.forEach(([words], i) => {
      const [row, cells] = places[i], button = put(page, "button", at - 1, row - 1, cells + 2, 3);
      text(button, words, i === on ? "on" : "heading", 1, 1);
      button.tabIndex = -1;
      button.onclick = choose(i);
    });
    say(note, "value", 0, 24, panels.places.strip[0] - 1, 1);
    text(page, "GOAL2 FOR WINDOWS", "goalkeeper", 0, 25); downloadLink(19, 25, "download the desktop app");
    squadStrip(page, view.team.name, view.squad);
  }
  function draw() {
    const save = then => () => saveGame(paint, view.save, then, draw);
    const quit = () => unsaved ? question(paint, "quit", "Do you want to save this game?", save(leave), leave, draw) : leave();
    show("desk", () => {
      paint();
      return [...upDown(on, options.length, i => { on = i; note = ""; draw(); }), key("t", "T", "team tactics", () => tactics(view.squad, back), { top: true }), key(" ", "Space", "squad", options[4][1], { top: true }),
        key("F3", "F3", "goals", () => goals(back), { top: true }), key("F7", "F7", "save", save(name => back(`Saved as “${name}”.`))), key("F10", "F10", "quit", quit), key([], "↑↓", "choose"),
        enter(options[on][0][0].toUpperCase() + options[on][0].slice(1).replace(/ \(.*/, ""), choose(on))];
    }, { tone: "heading" });
  }
  draw();
}

// -- S11 ---------------------------------------------------------------------------------------------------------
const VISIBLE = 16;
/** The rows of a list `VISIBLE` long around `on`: [index, row] each. */
const window_ = (rows, on) => { const top = Math.max(0, Math.min(on - (VISIBLE >> 1), rows.length - VISIBLE)); return rows.slice(top, top + VISIBLE).map((row, i) => [top + i, row]); };

async function fixtures(back) {
  let view = await busy(() => ask("fixtures")), on = 0;
  if (!view) return;
  const go = i => { on = i; view.said = ""; draw(); };
  function change(request, args) {
    view.said = `${HANG_ON}…`; draw();
    busy(async () => { view = await ask(request, args); on = Math.max(0, view.rows.findIndex(row => row.number === args.fixture)); draw(); }, error => { view.said = error.message; draw(); });
  }
  function press() {
    const row = view.rows[on];
    if (!row.own) return change("watch", { fixture: row.number });
    if (row.kind === 1) return change("friendly", { fixture: row.number });
    if (row.kind === 0) return busy(async () => opponents(await ask("opponents"), opponent => change("friendly", { fixture: row.number, opponent }), draw));
    view.said = row.answer; draw();
  }
  function draw() {
    show("fixtures", () => {
      const [[hintRow, hintAt], [headRow, headAt]] = panels.places.fixtures, row = view.rows[on], what = row?.enter ?? "";
      sheet(page, "fixtures");
      const over = (words, col, at, name) => { text(page, ` ${words} `, name, col, at).style.background = "var(--ground)"; };
      if (what) { over(`Hit ◄┘ ${what === "Auto result" ? "for" : "to"}`, hintAt, hintRow, "hint"); over(what[0].toLowerCase() + what.slice(1), hintAt, hintRow + 1, "hint"); }
      over(`· ${view.round === null ? "the coming matches" : `round ${view.round}`}`, headAt + 12, headRow, "");
      if (row) over(`${on + 1} of ${view.rows.length}`, 77, headRow, "");
      window_(view.rows, on).forEach(([n, { watch, sides: [first, second], kind, kind_name, happens, own }], i) => {
        matchRow(i, { first, second, kind: kind_name, friendly: kind === 1, said: happens, own, tick: watch }, { on: n === on, choose: () => n === on ? press() : go(n) }).dataset.fixture = n;
      });
      if (!row) text(page, view.empty, "wrap", panels.places.matches[1][0], panels.places.matches[0], 60, 3);
      say(view.said || (row ? view.note : ""), view.said ? "value" : "", 0, 24, COLS, 2);
      return [...upDown(on, view.rows.length, go), key([], "↑↓", "scroll"), key("Escape", "Esc", "desk", () => back()), ...row ? [enter(row.enter, press)] : []];
    });
  }
  draw();
}

/** S11a: the country of a rearranged friendly, on the original's page. [designed: owner, 2026-12-26, #1241; T424; confirmed: 1771:26B9, purpose 4] */
function opponents(list, chosen, back) {
  const byNumber = new Map(list.countries.map(country => [country.number, country])), cards = new Map();
  let continental = true, order = list.by_continent, index = order.indexOf(list.own), note = "", timer;
  const go = to => () => { index = Math.max(0, Math.min(order.length - 1, to())); note = ""; draw(); }, move = by => go(() => index + by);
  const other = () => { const number = order[index]; continental = !continental; order = continental ? list.by_continent : list.by_world; index = order.indexOf(number); draw(); };
  const pick = () => { if (order[index] !== list.own) return chosen(order[index]); note = "Your own country cannot be its own opponent."; draw(); };
  function card(number) {
    const known = cards.get(number);
    if (known) return teamCard({ ...known, country: known.name, tactics: [...known.team_tactics, ...known.player_defaults].map(([one, word]) => ({ name: one, word })) }, { own: number === list.own });
    text(page, `${byNumber.get(number).name}…`, "", 1, 7);
    clearTimeout(timer);
    timer = setTimeout(() => ask("opponent", { country: number }).then(answer => { cards.set(number, answer); if (page.dataset.screen === "opponents" && order[index] === number) draw(); }, broken), 120);
  }
  function draw() {
    const from = Math.floor(index / list.group) * list.group, seen = order.slice(from, from + list.group).map(number => byNumber.get(number));
    show("opponents", () => {
      sheet(page, "opponents");
      countryList(page, seen.map(country => [country.name, country.number === list.own ? 15 : country.colour]), { on: index - from, continental, choose: i => { if (from + i === index) pick(); else go(() => from + i)(); } });
      text(page, `${from + 1}–${from + list.group} of ${order.length}`, "", panels.places.countries[1], 24);
      if (note) say(note, "value", 0, 25, panels.places.strip[0] - 1, 1);
      card(order[index]);
      return [key("ArrowUp", "", "", move(-1)), key("ArrowDown", "", "", move(1)), key(["ArrowLeft", "PageUp"], "", "", move(-list.group)), key(["ArrowRight", "PageDown"], "", "", move(list.group)), key("Home", "", "", go(() => 0)), key("End", "", "", go(() => order.length - 1)),
        key([], "↑↓←→", "country"), key("Insert", "Ins", "world / continental rank", other), key("Escape", "Esc", "fixture list", back), enter("Pick", pick)];
    });
  }
  draw();
}

// -- S21 ---------------------------------------------------------------------------------------------------------
/** F7: the name of the saved game, kept in this browser; then `then(name)`. */
function saveGame(under, last, then, stay) {
  let name = last ?? "", fresh = Boolean(last), problem = "";
  async function write() {
    await busy(async () => {
      const { bytes, unsaved: _, ...record } = await ask("save", { name });
      try { await store("saves", "put", { ...record, bytes }, record.name); } catch (error) {
        await ask("not_kept");
        throw Object.assign(new Error(`This browser did not keep it: ${error?.message ?? error}`), { refusal: true });
      }
      navigator.storage?.persist?.();   // ask the browser not to clear the saves by itself
      then(record.name);
    }, error => { problem = `The game was not saved: ${error.message}`; draw(); });
  }
  async function accept() {
    const wanted = name.split(/\s+/).filter(Boolean).join(" ");
    if (wanted !== last && (await savedGames()).some(game => game.name === wanted)) return question(under, "save", `A save named “${wanted}” is there already. Replace it?`, write, draw, draw);
    write();
  }
  function draw() {
    show("save", () => {
      const box = over(under, "save", 5);
      text(box, "Save the game", "bright", 0.125, 1);
      text(box, "Please enter the name of the saved game.", "bright", 0.125, 2);
      text(box, name || " ", "on", 0.125, 3, 47.5).id = "name";
      say(problem || "Any name; the last one you used is offered. The\nstart screen lists your saves by these names.", problem ? "bad" : "", 0.125, 4, 47.5, 2, box);
      return [key("Escape", "Esc", "cancel", stay), enter("Save", accept)];
    }, { type: letter => {
      if (letter === "Backspace") name = name.slice(0, -1);
      else if (fresh || name.length < 32) name = (fresh ? "" : name) + letter;
      fresh = false; problem = "";
      draw();
    } });
  }
  draw();
}
