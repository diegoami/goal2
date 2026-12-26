// [designed: T393, T395, T396, #1130] What the career's and the match's screens share: a line that is read out, a list's keys, a player's card, the news.
import { COLS, W, bar, corner, facts, frame, page, pair, put, text } from "./grid.js";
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

// -- a player's card (S08, S16, S19) ----------------------------------------------------------------------------------
export const skills = (box, player) => player.skills.forEach(([name, value], i) => { text(box, name, "label", 0.125, 1 + i); bar(box, value, 25, 11, 1 + i, 20, name); });
export function characteristics(box, player, cols, className) {
  player.characteristics.forEach(([name, word, value], i) => { text(box, name, "label", 0.125, 1 + i); bar(box, value, 14, 11, 1 + i, cols, name); text(box, word, className, 12 + cols, 1 + i); });
}
/** The player's card, as goal2/ui/cell_parts.py's GridCard places it: 69 x 18 cells from row 5. */
export function playerCard(player) {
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
