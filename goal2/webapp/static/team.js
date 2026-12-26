// [designed: T395, T397, #1130] The squad (S08), a player's tactics (S09) and the team's tactics (S10), for the desk, the menu before a match and its stops.
import { bar, corner, facts, frame, page, pair, panels, put, roster, runs, sheet, squadStrip, stencil, strips, text, traits } from "./grid.js";
import { playerCard, say, upDown } from "./parts.js";
import { ask, busy, enter, key, show } from "./shell.js";

// -- S08 and S09 -------------------------------------------------------------------------------------------------
const PAGE = 20;

/** The squad of the desk, or at the menu before a match (`held`) that of the match; `label`: where Esc goes. */
export async function squad(back, label = "desk") {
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
    if (!player && view.held) { note = "Fill the extra places from the desk, before the round."; return draw(); }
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
  /** The original's screen under the card: its instructions, and the frame of the list that is shown. */
  const list = choose => {
    const pool = side === "pool", from = pool ? Math.floor(at.pool / PAGE) * PAGE : 0, shown = rows().slice(from, pool ? from + PAGE : undefined);
    sheet(page, (pool ? "pool" : `squad${view.squad.length > PAGE ? 22 : PAGE}`) + (view.held ? " held" : ""));
    squadStrip(page, pool ? `pool ${from + 1}-${from + shown.length} of ${rows().length}` : view.country, shown.map(player => player && [player.code, player.line, player.full_name]),
      { on: at[side] - from, pool, choose: choose && (i => { if (from + i === at[side]) choose(); else go(from + i); }) });
  };
  function draw() {
    if (line !== null) return drawTactics();
    show("squad", () => {
      const player = current();
      list(press);
      playerCard(player);
      [["squad", `Squad (${view.capacity})`, 14], ["pool", "Pool", 27]].forEach(([to, words, col]) => { const button = put(page, "button", col, 5, words.length + 2, 1, to === side ? "on" : "bright", ` ${words} `); button.tabIndex = -1; button.onclick = turn(to); });
      if (picked) {
        text(page, picked.place !== undefined ? "Fill the empty place" : `Put ${name(picked.player)} here`, "value", 0, 24);
        text(page, picked.place !== undefined ? "Enter on a pool player to select him." : picked.side === "squad" ? "Enter: swap · → pool, Enter on his replacement · Enter on him: keep" : "← squad, Enter on the one he replaces · Enter on him: keep", "", 0, 25);
      } else say(note.replaceAll("\n", " "), "value", 0, 24, panels.places.strip[0] - 1, 2);
      return [key("r", "R", "next position", position("R"), { top: true }), key("c", "C", "club position", position("C"), { top: true }),
        key("t", "T", "his tactics", () => { if (player) { line = 0; note = ""; draw(); } }, { top: true }), ...view.held ? [] : [key(["a", "Insert"], "A", "assistant", assistant, { top: true })],
        ...upDown(at[side], rows().length, go), key("ArrowLeft", "", "", turn("squad")), key("ArrowRight", "", "", turn("pool")),
        key("Escape", "Esc", picked ? "put him back" : label, () => { if (picked) { picked = null; note = ""; draw(); } else back(); }),
        enter(picked ? "Put here" : player ? "Move player" : "Fill place", press)];
    });
  }
  function drawTactics() {
    playerTactics(current(), { line, note, list, go: i => { line = i; note = ""; draw(); }, back: () => { line = null; note = ""; draw(); },
      alter: () => change("own_tactic", { player: current().player, element: line + 1 }, "Changing personal tactic…") });
  }
  draw();
}

/** S09: a player's own lines, and at a match the man he marks. The caller holds the `line`, makes the change and shows its `list`. */
export function playerTactics(player, { line, note, go, alter, back, list }) {
  const count = player.tactics.length + (player.marks ? 1 : 0), choose = i => go((i + count) % count);
  show("player-tactics", () => {
    list();
    playerCard(player, { line, choose: i => i === line ? alter() : choose(i) });
    say(note || "P marks a personal tactic.", note ? "value" : "", 0, 24, panels.places.strip[0] - 1, 2);
    return [key(["ArrowUp", "ArrowLeft"], "", "", () => choose(line - 1)), key(["ArrowDown", "ArrowRight"], "", "", () => choose(line + 1)), key([], "↑↓", "line"),
      key("Escape", "Esc", "back to the card", back), enter("Alter tactic", alter)];
  });
}

// -- S10 ---------------------------------------------------------------------------------------------------------
/** The team's eight settings. `players`: the squad's rows, [code, line, name]; `load` and `change(element)` answer the page's fields, the desk's by default. */
export async function tactics(players, back, { load = () => ask("team"), change = element => ask("team_tactic", { element }), label = "desk" } = {}) {
  let team = await busy(load), line = 0, note = "";
  if (!team) return;
  function alter() {
    const { element, name, word: before } = team.tactics[line];
    note = "Applying team tactics…"; draw();
    busy(async () => { team = await change(element); const { word } = team.tactics[line]; note = team.said || (word === before ? "The game kept it as it was." : `Changed just now: ${name} ${before} → ${word}.`); draw(); }, error => { note = error.message; draw(); });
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
      runs(box, players.slice(0, 11).map(([code, position]) => [`${code} `, position]), 0.125, 10, 33);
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
      roster(team.country, players.map(([code, position, player]) => [player, code, position]), { row: 3 });
      return [...upDown(line, team.tactics.length, go), key([], "↑↓", "line"), key("Escape", "Esc", label, () => back()), enter("Change tactic", alter)];
    });
  }
  draw();
}
