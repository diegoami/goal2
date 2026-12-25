// [designed: T393, T395, #1130] The screens of an open career: the desk (S06), the fixture list (S11) and saving (S21), drawn as goal2/ui draws them. host.py makes every change; what a list may do comes from it.
import { COLS, corner, divider, frame, page, pair, put, stencil, text } from "./grid.js";
import { playRound } from "./match.js";
import { say, upDown } from "./parts.js";
import { squad, tactics } from "./team.js";
import { HANG_ON, ask, busy, enter, key, savedGames, show, store, unsaved } from "./shell.js";

const LATER = "This part of the web app is still to come.";

// -- S06 ---------------------------------------------------------------------------------------------------------
/** The desk of the open career; `leave` goes to the title page. */
export async function desk(leave, note = "", on = 0) {
  const view = await busy(() => ask("desk"));
  if (!view) return;
  if (view.sacked) note = "The manager has been dismissed.";
  const back = (words = "") => desk(leave, words, on);
  const options = [["team info"], ["fixture list", () => fixtures(back)], ["tournament"], ["history"],
    [`select squad (${view.capacity}, ${view.free} free)`, () => squad(back)], ["play next game", () => { note = `${HANG_ON}…`; draw(); playRound(back); }]];
  const ranks = (box, team, row) => [["world", team.world], [team.continent, team.continental]].forEach(([name, rank], i) => pair(box, name, rank, row + i, 8));
  const choose = i => () => { on = i; note = ""; if (options[i][1]) options[i][1](); else { note = LATER; draw(); } };
  function paint() {
    corner();
    const words = view.title.split(" ");
    if (view.title === "World Cup") { stencil(page, "World cup", 12, 1, 18, 3, "title-banner"); text(page, view.year, "value center", 12, 0, 18); text(page, view.phase, "value center", 12, 4, 18); }
    else {
      stencil(page, words.slice(0, -1).join(" "), 12, 0, 18, 2, "title-banner"); stencil(page, words.at(-1), 12, 3, 18, 2, "title-banner");
      text(page, `${view.year} ${view.phase}`.trim(), "value center", 12, 2, 18);
    }
    let box = frame(page, "manager", 0, 5, 30, 3, "label");
    pair(box, "name", view.manager, 1, 8); pair(box, "rating", view.rating, 2, 8);
    box = frame(page, "team", 0, 9, 30, 4, "label");
    text(box, view.team.name, "bright", 0.125, 1); ranks(box, view.team, 2);
    box = frame(page, "next opponents", 0, 14, 30, 5, "label");
    if (view.opponent) { text(box, view.opponent.name, "value", 0.125, 1); ranks(box, view.opponent, 2); text(box, view.opponent.kind, "", 1, 4); } else text(box, "No scheduled match", "", 0.125, 1);
    box = frame(page, "managers", 0, 20, 30, 3, "label");
    text(box, `${view.number} · ${view.manager}\n(${view.team.name})`, "bright", 0.125, 1, 29, 2);
    options.forEach(([words], i) => {
      const button = put(page, "button", 31, 1 + 3 * i + (i === 5 ? 1 : 0), 34, 2, `box ${i === on ? "on" : "heading"}`, ` ${words}`);
      if (i === 4) text(button, "Space", "right", 27, 0.44, 6);
      button.tabIndex = -1;
      button.onclick = choose(i);
    });
    if (view.opponent) { text(page, view.opponent.name, "value", 32, 15); text(page, view.opponent.kind, "", 32, 16).style.background = "var(--ground)"; }
    say(note, "value", 31, 20, 34, 3);
    const gap = view.squad.length > 20 ? 0 : 1;        // a longer squad has a rule between the eleven and the bench, as goal2/ui/s06_desk.py's
    box = frame(page, view.team.name.toLowerCase(), 66, 0, 24, 1 + view.squad.length + gap);
    if (!gap) divider(box, 24);
    view.squad.forEach(([code, position, player], i) => text(box, `${code} ${player}`, position, 0.5, 1 + i + (i > 10 ? gap : 0), 23));
    if (gap) text(page, "Use ↑↓ to\nfind option\nHit Enter to\nselect option", "hint center", 66, 22, 24, 4);
    else text(page, "Use ↑↓ to find\noption, Enter to\nselect it", "hint center", 66, 23, 24, 3);
  }
  function draw() {
    const save = then => () => saveGame(paint, view.save, then, draw);
    const quit = () => unsaved ? question(paint, "quit", "Do you want to save this game?", save(leave), leave, draw) : leave();
    show("desk", () => {
      paint();
      return [...upDown(on, options.length, i => { on = i; note = ""; draw(); }), key("t", "T", "team tactics", () => tactics(view.squad, back), { top: true }), key(" ", "Space", "squad", choose(4), { top: true }),
        key("F7", "F7", "save", save(name => back(`Saved as “${name}”.`))), key("F10", "F10", "quit", quit), key([], "↑↓", "choose"),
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
/** A box over the dimmed screen that `under` paints. */
function over(under, title, rows) {
  under();
  put(page, "i", 0, 0, COLS, 26, "dim");
  const box = frame(page, title, 21, 24 - rows, 48, rows + 1, "label");
  box.classList.add("over");
  return box;
}
/** A yes or no, Esc for neither. */
export function question(under, title, words, yes, no, stay) {
  show("question", () => {
    const box = over(under, title, 5);
    say(`${words} (Y/N)`, "bright", 0.125, 1, 47, 3, box);
    [["Yes Y", 32, yes], ["No N", 40, no]].forEach(([label, col, run]) => { const button = put(box, "button", col, 5, label.length + 2, 1, "plate", ` ${label} `); button.tabIndex = -1; button.onclick = run; });
    return [key("y", "Y", "yes", yes), key("n", "N", "no", no), key("Escape", "Esc", "back", stay)];
  });
}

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
