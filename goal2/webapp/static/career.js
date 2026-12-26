// [designed: T393, T395, #1130] The screens of an open career: the desk (S06), the fixture list (S11) and saving (S21), drawn as goal2/ui draws them. host.py makes every change; what a list may do comes from it.
import { COLS, banner, corner, dos, frame, named, page, panels, put, sheet, squadStrip, stencil, text } from "./grid.js";
import { goals } from "./goals.js";
import { playRound } from "./match.js";
import { downloadLink, over, question, say, upDown } from "./parts.js";
import { squad, tactics } from "./team.js";
import { HANG_ON, ask, busy, enter, key, savedGames, show, store, unsaved } from "./shell.js";

const LATER = "This part of the web app is still to come. The desktop app has it.";

// -- S06 ---------------------------------------------------------------------------------------------------------
/** The desk of the open career; `leave` goes to the title page. */
export async function desk(leave, note = "", on = 0) {
  const view = await busy(() => ask("desk"));
  if (!view) return;
  if (view.sacked) note = "The manager has been dismissed.";
  const back = (words = "") => desk(leave, words, on);
  const options = [["team info"], ["fixture list", () => fixtures(back)], ["tournament"], ["history"],
    [`select squad (${view.capacity}, ${view.free} free)`, () => squad(back)], ["play next game", () => { note = `${HANG_ON}…`; draw(); playRound(back); }]];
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
    if (row.kind === 0) return busy(async () => opponents((await ask("opponents")).countries, opponent => change("friendly", { fixture: row.number, opponent }), draw));
    view.said = row.answer; draw();
  }
  function draw() {
    show("fixtures", () => {
      corner();
      stencil(page, "Fixtures", 14, 0, 20, 3, "text-bright");
      text(page, "and results", "heading", 14, 3);
      const row = view.rows[on];
      if (view.rows.length > 1) text(page, "Use ↑↓ to scroll", "hint", 52, 0);
      say(view.said || (row ? `Enter for details\n${row.enter}` : ""), "hint", 52, 1, 38, 4);
      const box = frame(page, view.round === null ? "the coming matches" : `round ${view.round}`, 0, 5, COLS, VISIBLE + 2);
      [["watch", 0.5], ["match", 41], ["at kick-off", 75]].forEach(([words, col]) => text(box, words, "label", col, 1));
      window_(view.rows, on).forEach(([n, { watch, sides: [first, second], kind, kind_name, happens, own }], i) => {
        const line = put(box, "button", 0.125, 2 + i, COLS - 0.25, 1, n === on ? "on" : ""), side = ([, managed]) => managed ? "bright" : "value";
        text(line, watch ? "✓" : "", "value center", 0, 0, 6); text(line, first[0], `${side(first)} right`, 6, 0, 16); text(line, "v", "center", 22, 0, 3); text(line, second[0], side(second), 25, 0);
        text(line, kind_name, kind === 1 ? "hint" : "", 41, 0); text(line, happens, own ? "bright" : "", 75, 0);
        line.tabIndex = -1;
        line.dataset.fixture = n;
        line.onclick = () => n === on ? press() : go(n);
      });
      text(page, view.rows.length ? `${on + 1} of ${view.rows.length}` : view.empty, "", 0, 23);
      text(page, view.note, "", 0, 24, COLS, 2);
      return [...upDown(on, view.rows.length, go), key([], "↑↓", "scroll"), key("Escape", "Esc", "desk", () => back()), ...row ? [enter(row.enter, press)] : []];
    });
  }
  draw();
}

/** S11a: the country of a rearranged friendly. */
function opponents(countries, chosen, back, on = 0) {
  const go = i => opponents(countries, chosen, back, Math.max(0, Math.min(countries.length - 1, i))), pick = () => chosen(countries[on][0]);
  show("opponents", () => {
    const box = frame(page, "rearrange the friendly: pick the opponent", 0, 2, COLS, VISIBLE + 1);
    window_(countries, on).forEach(([n, [number, name]], i) => {
      const line = put(box, "button", 0.125, 1 + i, COLS - 0.25, 1, n === on ? "on" : "bright", name);
      line.tabIndex = -1;
      line.dataset.country = number;
      line.onclick = () => n === on ? pick() : go(n);
    });
    text(page, `${on + 1} of ${countries.length}`, "", 0, VISIBLE + 4);
    return [...upDown(on, countries.length, go), key("PageUp", "", "", () => go(on - VISIBLE)), key("PageDown", "", "", () => go(on + VISIBLE)), key("Home", "", "", () => go(0)), key("End", "", "", () => go(countries.length - 1)),
      key([], "↑↓", "scroll"), key("Escape", "Esc", "fixture list", back), enter("Pick", pick)];
  });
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
