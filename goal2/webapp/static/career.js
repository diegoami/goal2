// [designed: T393, T395, #1130] The screens of an open career: the desk (S06), the squad (S08) with a player's tactics (S09), the team's tactics (S10),
// the fixture list (S11) and saving (S21), drawn as goal2/ui draws them. host.py makes every change; what a list may do comes from it.
import { COLS, bar, corner, divider, facts, frame, page, pair, put, roster, runs, stencil, strips, text, traits } from "./grid.js";
import { HANG_ON, ask, busy, enter, key, savedGames, show, store, unsaved } from "./shell.js";

const LATER = "This part of the web app is still to come.";
/** What a screen has to say, read out as it changes. */
const say = (words, className, col, row, cols, rows, parent = page) => { const line = text(parent, words, `wrap ${className}`, col, row, cols, rows); line.setAttribute("role", "status"); return line; };
/** The keys of a list of `count`: ↑↓ move, and stop at its ends. */
const upDown = (index, count, go) => [key("ArrowUp", "", "", () => go(Math.max(0, index - 1))), key("ArrowDown", "", "", () => go(Math.min(count - 1, index + 1)))];

// -- S06 ---------------------------------------------------------------------------------------------------------
/** The desk of the open career; `leave` goes to the title page. */
export async function desk(leave, note = "", on = 0) {
  const view = await busy(() => ask("desk"));
  if (!view) return;
  if (view.sacked) note = "The manager has been dismissed.";
  const back = (words = "") => desk(leave, words, on);
  const options = [["team info"], ["fixture list", () => fixtures(back)], ["tournament"], ["history"],
    [`select squad (${view.capacity}, ${view.free} free)`, () => squad(back)], ["play next game"]];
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
      return [...upDown(on, options.length, i => { on = i; note = ""; draw(); }), key("t", "T", "team tactics", () => tactics(view, back), { top: true }), key(" ", "Space", "squad", choose(4), { top: true }),
        key("F7", "F7", "save", save(name => back(`Saved as “${name}”.`))), key("F10", "F10", "quit", quit), key([], "↑↓", "choose"),
        enter(options[on][0][0].toUpperCase() + options[on][0].slice(1).replace(/ \(.*/, ""), choose(on))];
    }, { tone: "heading" });
  }
  draw();
}

// -- S08 and S09 -------------------------------------------------------------------------------------------------
const PAGE = 20;
const skills = (box, player) => player.skills.forEach(([name, value], i) => { text(box, name, "label", 0.125, 1 + i); bar(box, value, 25, 11, 1 + i, 20, name); });
function characteristics(box, player, cols, className) {
  player.characteristics.forEach(([name, word, value], i) => { text(box, name, "label", 0.125, 1 + i); bar(box, value, 14, 11, 1 + i, cols, name); text(box, word, className, 12 + cols, 1 + i); });
}
/** The player's card, as goal2/ui/cell_parts.py's GridCard places it: 69 x 18 cells from row 5. */
function playerCard(player) {
  let box = frame(page, "name", 0, 5, 16, 2, "label");
  text(box, player.code, player.line, 0.125, 1); text(box, player.full_name, "bright cut", 2, 1, 13.8);
  facts(page, [["age", player.age, 5], ["caps", player.caps, 6], ["goals", player.goals, 7], ["height", player.height, 8], ["foot", player.foot, 12],
    ["performance", "*".repeat(player.stars), 15]], 16, 5, 2, player.line);
  facts(page, [["position", player.position, 19], ["club position", player.club_position, 19], ["cards", player.cards.join(", ") || "none", 17]], 0, 7, 3, player.line);
  facts(page, [["readiness", player.readiness, 13.9, "label"]], 55, 7, 3, ["injured", "suspended", "sent off"].includes(player.readiness) ? "bad" : "bright");
  skills(frame(page, "skills", 0, 10, 33, 13), player);
  box = frame(page, "tactics", 34, 10, 35, 6);
  [...player.tactics.map(([name, word, own]) => [name, word + (own ? " P" : "")]), ["mark", player.mark || "—"]].forEach(([name, word], i) => pair(box, name, word, 1 + i, 11));
  characteristics(frame(page, "characteristics", 34, 16, 35, 6), player, 9, player.line);
}

async function squad(back) {
  let view = await busy(() => ask("squad"));
  if (!view) return;
  let side = "squad", picked = null, note = "", line = null;        // `picked`: { player } or { place }, an empty place; `line`: the open tactics' line
  const at = { squad: 0, pool: 0 };
  const rows = () => view[side], current = () => rows()[at[side]] ?? null;
  const name = word => [...view.squad, ...view.pool].find(player => player?.player === word).full_name;
  /** One change by host.py: the screen says `wait`, then shows the new squad with each list's cursor on the same player. */
  function change(request, args, wait, done = () => {}) {
    note = wait; draw();
    busy(async () => {
      const answer = await ask(request, args), kept = Object.entries(at).map(([list, i]) => [list, view[list][i]?.player]);
      if (answer.squad) {
        view = answer;
        for (const [list, word] of kept) at[list] = Math.max(0, word ? view[list].findIndex(player => player?.player === word) : Math.min(at[list], view[list].length - 1));
      }
      note = answer.said; done(answer); draw();
    }, error => { note = error.message; picked = null; draw(); });
  }
  function press() {
    const player = current();
    if (!player && side === "pool") return;
    if (!player) {                      // [designed: T336] an empty place: the picked pool player, or the one picked next, fills it
      const place = at.squad - PAGE;
      if (picked?.side === "pool") return fill(place, picked.player);
      picked = { place }; side = "pool"; note = "Choose a player from the pool for this place.";
      return draw();
    }
    const word = player.player;
    if (picked?.player === word) picked = null;
    else if (!picked || picked.side === side && side === "pool" || picked.place !== undefined) {
      if (side === "pool") return picked?.place !== undefined ? fill(picked.place, word)
        : change("pick", { player: word }, "Checking pool selection…", ({ said }) => { picked = said ? null : { side: "pool", player: word }; });
      picked = { side, player: word };
    } else return change("move", { first: picked.player, second: word }, "Moving players…", () => { picked = null; });
    note = ""; draw();
  }
  const fill = (place, player) => change("fill", { place, player }, "Moving players…", ({ said }) => { picked = null; if (said === "Extra place filled.") { side = "squad"; at.squad = PAGE + place; } });
  const assistant = () => {
    if (side !== "squad") { note = "Left: show your squad, then A for the assistant."; return draw(); }
    picked = null;
    change("assistant", {}, `The assistant is choosing your ${view.capacity}-place squad.`);
  };
  const go = i => { at[side] = i; note = ""; draw(); }, turn = to => () => { side = to; note = ""; draw(); };
  const position = letter => () => current() && change("position", { player: current().player, key: letter }, "Changing position…");
  const list = (choose, card) => {
    const from = side === "pool" ? Math.floor(at.pool / PAGE) * PAGE : 0, shown = rows().slice(from, side === "pool" ? from + PAGE : undefined);
    roster(side === "squad" ? view.country : `Pool ${from + 1}-${from + shown.length} of ${rows().length}`, shown.map(player => player && [player.full_name, player.code, player.line]),
      { current: at[side] - from, squad: side === "squad", choose: card && (i => { if (from + i === at[side]) choose(); else go(from + i); }) });
  };
  function draw() {
    if (line !== null) return drawTactics();
    show("squad", () => {
      const player = current();
      corner();
      [["squad", `Squad (${view.capacity})`, 13], ["pool", "Pool", 25]].forEach(([to, words, col]) => { const button = put(page, "button", col, 0, words.length + 2, 1, to === side ? "on" : "bright", ` ${words} `); button.tabIndex = -1; button.onclick = turn(to); });
      say(note, "", 13, 2, 56, 3);
      if (player) playerCard(player);
      if (picked) {
        text(page, picked.place !== undefined ? "Fill the empty place" : `Put ${name(picked.player)} here`, "value", 0, 23);
        text(page, picked.place !== undefined ? "Enter on a pool player to select him." : picked.side === "squad" ? "Enter: swap · → pool, Enter on his replacement · Enter on him: keep" : "← squad, Enter on the one he replaces · Enter on him: keep", "", 0, 24);
      } else text(page, "←→ switch lists · ↑↓ find a player · Enter to select", "hint", 1, 24);
      list(press, true);
      return [key("r", "R", "next position", position("R"), { top: true }), key("c", "C", "club position", position("C"), { top: true }),
        key("t", "T", "his tactics", () => { if (player) { line = 0; note = ""; draw(); } }, { top: true }), key(["a", "Insert"], "A", "assistant", assistant, { top: true }),
        ...upDown(at[side], rows().length, go), key("ArrowLeft", "", "", turn("squad")), key("ArrowRight", "", "", turn("pool")), key([], "↑↓", "player"), key([], "←→", "squad / pool"),
        key("Escape", "Esc", picked ? "put him back" : "desk", () => { if (picked) { picked = null; note = ""; draw(); } else back(); }),
        enter(picked ? "Put here" : player ? "Move player" : "Fill place", press)];
    });
  }
  /** S09: the highlighted player's own four lines. */
  function drawTactics() {
    const player = current(), alter = () => change("own_tactic", { player: player.player, element: line + 1 }, "Changing personal tactic…");
    const choose = i => { line = (i + player.tactics.length) % player.tactics.length; note = ""; draw(); };
    show("player-tactics", () => {
      corner();
      let box = frame(page, "player tactics", 13, 0, 56, 5);
      text(box, player.code, player.line, 0.125, 1); text(box, player.full_name, "bright", 3, 1);
      text(box, [player.position, `club position ${player.club_position}`, player.readiness].filter(Boolean).join(" · "), "", 0.125, 2);
      skills(frame(page, "skills", 0, 5, 34, 13), player);
      box = frame(page, "his own tactics", 35, 5, 34, 6);
      player.tactics.forEach(([name, word, own], i) => {
        const button = put(box, "button", 0.125, 1 + i, 33.75, 1, i === line ? "on" : "bright", name);
        text(button, word + (own ? " P" : ""), "", 11, 0);
        button.tabIndex = -1;
        button.onclick = () => i === line ? alter() : choose(i);
      });
      text(page, "↑↓ select · Enter to alter", "hint", 36, 11);
      characteristics(frame(page, "characteristics", 35, 12, 34, 6), player, 8, "bright");
      say(note || "P marks a personal tactic.", "", 0, 19, 69, 3);
      list();
      return [key(["ArrowUp", "ArrowLeft"], "", "", () => choose(line - 1)), key(["ArrowDown", "ArrowRight"], "", "", () => choose(line + 1)), key([], "↑↓", "line"),
        key("Escape", "Esc", "back to the card", () => { line = null; note = ""; draw(); }), enter("Alter tactic", alter)];
    });
  }
  draw();
}

// -- S10 ---------------------------------------------------------------------------------------------------------
async function tactics(home, back) {
  let team = await busy(() => ask("team")), line = 0, note = "";
  if (!team) return;
  function alter() {
    const { element, name, word: before } = team.tactics[line];
    note = "Applying team tactics…"; draw();
    busy(async () => { team = await ask("team_tactic", { element }); note = `Changed just now: ${name} ${before} → ${team.tactics[line].word}.`; draw(); }, error => { note = error.message; draw(); });
  }
  const go = i => { line = i; note = ""; draw(); };
  const row = (box, i, at) => {
    const button = put(box, "button", 0.125, at, 33.75, 1, i === line ? "on" : "bright", team.tactics[i].name);
    text(button, team.tactics[i].word, "", 15, 0);
    button.tabIndex = -1;
    button.onclick = () => i === line ? alter() : go(i);
  };
  function draw() {
    show("team-tactics", () => {
      corner();
      text(page, `formation ${team.formation}${team.opponent && `\nnext ${team.opponent}`}`, "", 13, 0, 21, 2);
      let box = frame(page, "team", 0, 5, 34, 11);
      text(box, team.country, "bright", 0.125, 1);
      ["status", "manager", "skill", "formation"].forEach((name, i) => pair(box, name, team[name], 2 + i));
      text(box, "strips", "label", 0.125, 6); strips(box, team.strips, 10, 6);
      text(box, "now", "", 10, 7); text(box, "top", "", 18, 7);
      [["world", team.world, team.top_world], [team.continent, team.continental, team.top_continental]].forEach(([name, now, top], i) => { pair(box, name, now, 8 + i); text(box, top, "bright", 18, 8 + i); });
      runs(box, home.squad.slice(0, 11).map(([code, position]) => [`${code} `, position]), 0.125, 10, 33);
      box = frame(page, "skills", 0, 16, 34, 5);
      team.skills.forEach(([name, cells], i) => { text(box, name, "label", 0.125, 1 + i); bar(box, cells, 25, 8.75, 1 + i, 25, name); });
      box = frame(page, "team tactics", 35, 0, 34, 4);
      for (let i = 0; i < 3; i++) row(box, i, 1 + i);
      box = frame(page, "player defaults", 35, 5, 34, 6);
      for (let i = 3; i < 8; i++) row(box, i, i - 2);
      text(page, "Use ↑↓ to move", "hint", 36, 11);
      box = frame(page, "characteristics", 35, 12, 34, 8);
      facts(box, team.averages.map(([name, value]) => [name, value, 17]), 0, 1, 2, "value");
      traits(box, team.characteristics, 0.125, 4);
      say(note || "The last five lines are the defaults every player follows unless his own tactics say otherwise (P).", note ? "value" : "", 35, 21, 34, 5);
      stencil(page, "Tactics", 71, 0, 18, 3, "text-bright");
      roster(team.country, home.squad.map(([code, position, player]) => [player, code, position]), { row: 3 });
      return [...upDown(line, team.tactics.length, go), key([], "↑↓", "line"), key("Escape", "Esc", "desk", () => back()), enter("Change tactic", alter)];
    });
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
