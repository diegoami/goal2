// [designed: T393, T395, T396, #1130] What the career's and the match's screens share: a line that is read out, a list's keys, a player's card, the news.
import { COLS, W, corner, dos, frame, named, page, panels, put, sheet, text } from "./grid.js";
import { enter, key, show } from "./shell.js";

/** What a screen has to say, read out as it changes. */
export const say = (words, className, col, row, cols, rows, parent = page) => { const line = text(parent, words, `wrap ${className}`, col, row, cols, rows); line.setAttribute("role", "status"); return line; };
// [designed: owner, 2026-12-26, #1130; T411] The way from the web app to the desktop app: the repository's newest release.
const RELEASES = "https://github.com/diegoami/goal2/releases/latest";
/** Open the releases page beside the game, which goes on. */
export const desktopApp = () => { open(RELEASES, "_blank", "noopener"); };
/** The link as words on the page: a real link, which the browser can copy or open as the player likes. */
export function downloadLink(col, row, words = "download the desktop app for Windows") {
  const link = put(page, "a", col, row, words.length, 1, "heading link", words);
  Object.assign(link, { href: RELEASES, target: "_blank", rel: "noopener" });
  return link;
}
/** The keys of a list of `count`: ↑↓ move, and stop at its ends. */
export const upDown = (index, count, go) => [key("ArrowUp", "", "", () => go(Math.max(0, index - 1))), key("ArrowDown", "", "", () => go(Math.min(count - 1, index + 1)))];

// -- a player's card (S08, S09, S16, S19) -------------------------------------------------------------------------------
const INK = { goalkeeper: 2, defence: 12, midfield: 3, attack: 14 };
/** Words on the card's own cells: they take the place of the sheet's. The first `lit` of them are black on grey, as the original lights a bar. */
function written(box, words, attribute, row, col, cols, { right = false, lit = 0, name } = {}) {
  const line = put(box, "div", right ? col + cols - words.length : col, row, words.length, 1, "written");
  for (const [part, on] of [[words.slice(0, lit), true], [words.slice(lit), false]]) if (part) line.append(Object.assign(document.createElement("span"), { textContent: part, className: on ? "on" : "", style: on ? "" : `color: ${dos(attribute)}` }));
  if (name) line.dataset.value = name;
  return line;
}
/** A bar of the sheet's blocks: `lit` of them, and a word over them. */
function blocks(box, lit, row, col, cols, name, words = "", attribute = 7) {
  const bar = written(box, words.padEnd(lit ?? 0, "■"), attribute, row, col, cols, { lit: lit ?? 0 });
  bar.role = "img"; bar.ariaLabel = `${name}: ${words || `${lit ?? 0} of ${cols}`}`;
}
/** [designed: owner, 2026-12-26, #1241; T412; confirmed: 1771:42BC, t156-014-squad.png] The original's card, its values in the colour of his line. `line`: the
    tactics' line that is lit, `role` what stands under the mark. No player leaves the frame empty. */
export function playerCard(player, { line = -1, choose, role = "" } = {}) {
  const [top, values, marks, [skillRow, skillAt], [tacticRow, tacticAt, tacticCols], [traitRow, traitAt, traitCols]] = panels.places.card;
  const card = sheet(page, "card", 0, top), box = put(page, "section", 0, top, 63, 18, "card");
  card.style.width = "1008px";
  if (!player) return box;
  const ink = INK[player.line] ?? 7, [feet, inches] = String(player.height).split("'").map(part => part.replace(/[ "]/g, "")), bad = /^(injured|suspended|sent off)/i.test(player.readiness);
  const shown = { name: player.full_name, age: player.age, caps: player.caps, goals: player.goals, feet, inches, foot: String(player.foot).replace(/ foot$/, ""), performance: "*".repeat(player.stars),
    position: player.position, "club position": player.club_position, readiness: player.readiness };
  for (const [name, [row, col, cols, right]] of Object.entries(values)) written(box, String(shown[name] ?? ""), name === "readiness" ? bad ? 12 : 15 : ink, row, col, cols, { right, name });
  for (const [name, [col, attribute]] of Object.entries(marks)) if (player.cards.includes(name)) Object.assign(written(box, "■", attribute, 3, col, 1), { role: "img", ariaLabel: name });
  player.skills.forEach(([name, lit], i) => blocks(box, lit, skillRow + i, skillAt, 25, name));
  const tactics = [...player.tactics.map(([name, word, own]) => [name, word + (own ? " P" : "")]), ["mark", player.mark || ""]];
  tactics.forEach(([name, word], i) => {
    written(box, word, ink, tacticRow + i, tacticAt, tacticCols, { right: true });
    if (!choose || i === 4 && !player.marks) return;
    const button = put(box, "button", tacticAt, tacticRow + i, tacticCols, 1, i === line ? "on tactic" : "tactic");
    if (i === line) button.textContent = name.replace(" ", "─") + "─".repeat(Math.max(1, tacticCols - name.length - word.length)) + word;
    button.ariaLabel = `${name} ${word}`; button.dataset.tactic = name; button.tabIndex = -1; button.onclick = () => choose(i);
  });
  written(box, role, ink, tacticRow + 5, tacticAt, tacticCols, { right: true });
  player.characteristics.forEach(([name, word, lit], i) => blocks(box, lit, traitRow + i, traitAt, traitCols, name, word, ink));
  return box;
}

// -- a team's card (S04, S10) -------------------------------------------------------------------------------------------
const CONTINENT = { Europe: 14, America: 3, Africa: 2, Asia: 12 };
/** [designed: owner, 2026-12-26, #1241; T414; confirmed: 1771:157D, t156-033-team-tactics.png] The original's card of a team. `own`: its values are white, another country's
    in its continent's colour; `line`: the lit one of the eight tactics, which `choose(i)` answers. */
export function teamCard(team, { own = true, line = -1, choose } = {}) {
  const [values, [shirtRow, shirts], [rows, tacticAt, tacticCols], [skillRow, skillAt, skillCols], [traitRow, traitAt, traitCols]] = panels.places.team, top = panels.places.card[0];
  const card = sheet(page, "team", 0, top), box = put(page, "section", 0, top, 63, 18, "card"), continent = CONTINENT[team.continent] ?? 14, ink = own ? 15 : continent;
  card.style.width = "1008px";
  const shown = { ...team, name: team.country, ...Object.fromEntries(team.averages) };
  named(box, team.country, ink, values.name[1], values.name[0]).dataset.value = "name";
  for (const [name, [row, col, cols, right]] of Object.entries(values)) if (name !== "name") written(box, String(shown[name] ?? ""), name === "continent" ? continent : ink, row, col, cols, { right, name });
  shirts.forEach((col, i) => written(box, "☻", (team.strips ?? [7, 7, 7])[i] & 15, shirtRow, col, 1));
  team.skills.forEach(([name, lit], i) => blocks(box, lit, skillRow + i, skillAt, skillCols, name));
  team.characteristics.forEach(([name, cells], i) => blocks(box, cells.filter(([, lit]) => lit).length, traitRow + i, traitAt, traitCols, name, cells.map(([letter]) => letter).join("").replace(/■+$/, ""), ink));
  team.tactics.forEach(({ name, word }, i) => {
    written(box, word, ink, rows[i], tacticAt, tacticCols, { right: true });
    if (!choose) return;
    const button = put(box, "button", tacticAt, rows[i], tacticCols, 1, i === line ? "on tactic" : "tactic");
    if (i === line) button.textContent = name.replace(" ", "─") + "─".repeat(Math.max(1, tacticCols - name.length - word.length)) + word;
    button.ariaLabel = `${name} ${word}`; button.dataset.tactic = name; button.tabIndex = -1; button.onclick = () => choose(i);
  });
  return box;
}

// -- a match of a list (S11, S14) --------------------------------------------------------------------------------------
/** The colour of a country's name: white for your own, its continent's for another. [confirmed: 1771:0E24; F007] */
export const countryInk = (number, own) => own ? 15 : [14, 3, 2, 12][number - 1 >> 5];
/** [designed: owner, 2026-12-26, #1241; T416; confirmed: 1771:7812, 1771:76FA] Row `i`: the two sides [name, colour] about the `v` and their goals, the kind, goal2's own
    word, the mark. Lit when it is `on`; `choose(i)` answers a click. */
export function matchRow(i, { first, second, kind, friendly, said = "", own, tick, score }, { on = false, choose } = {}) {
  const [top, [litAt, litCols], [homeAt, homeCols], versus, [awayAt, awayCols], [kindAt], saidAt, tickAt] = panels.places.matches, row = top + i;
  const line = put(page, choose ? "button" : "div", litAt, row, litCols, 1, on ? "on" : ""), at = (col, words, colour) => {
    const node = text(line, words, "", col - litAt, 0); if (!on) node.style.color = dos(colour); return node; };
  const goals = score ? score[0] === score[1] ? 6 : score[0] > score[1] ? 15 : 13 : 7, dashes = count => "-".repeat(Math.max(0, count));
  at(homeAt, dashes(homeCols - first[0].length), 9); at(homeAt + homeCols - first[0].length, first[0], first[1]);
  if (score) at(versus - String(score[0]).length, String(score[0]), goals);
  at(versus, "v", 5);
  if (score) at(versus + 1, String(score[1]), goals);
  at(awayAt, second[0], second[1]); at(awayAt + second[0].length, dashes(awayCols - second[0].length), 9);
  at(kindAt, kind, friendly ? 5 : 7); at(saidAt, said, own ? 15 : 7);
  if (tick) text(line, "✓", "", tickAt - litAt, 0).style.color = dos(14);
  if (choose) { line.tabIndex = -1; line.onclick = () => choose(i); }
  return line;
}

// -- S05 ---------------------------------------------------------------------------------------------------------
/** [confirmed: bulletin.png, t156-011; #680, T269] The news: three papers, any key for the next page. */
export function bulletin(pages, then, at = 0) {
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

// -- S21's boxes -------------------------------------------------------------------------------------------------
/** A box over the dimmed screen that `under` paints. */
export function over(under, title, rows) {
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
