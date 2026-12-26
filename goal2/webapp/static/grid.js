// [designed: owner, #666, #667; T393] The page's parts, placed by cell as goal2/ui/cells.py places them: 90 columns, 28 rows.
export const COLS = 90, ROWS = 28, W = 16, H = 32;
export const page = document.getElementById("page");
const DOS = ["#000000", "#0000aa", "#00aa00", "#00aaaa", "#aa0000", "#aa00aa", "#aa5500", "#aaaaaa",
  "#555555", "#5555ff", "#55ff55", "#55ffff", "#ff5555", "#ff55ff", "#ffff55", "#ffffff"];
/** The colour of a VGA attribute, as the strips and the shirts are stored. */
export const dos = attribute => DOS[attribute & 15];
let glyphs = {};
export const setGlyphs = data => { glyphs = data; };
/** [designed: owner, 2026-12-26, #1241; T410] The original's screens as goal2/ui/panels.py lays them out: each a list of rows of [words, attribute]. */
export let panels = {};
export const setPanels = data => { panels = data; };

/** The page fills the window at 4:3, centred. */
export function fit() {
  const scale = Math.min(innerWidth / 1440, innerHeight / 1080);
  page.style.transform = `translate(${(innerWidth - 1440 * scale) / 2}px, ${(innerHeight - 1080 * scale) / 2}px) scale(${scale}, ${scale * 1080 / 896})`;
  // A line of whole pixels of the screen, about a pixel of the page: a thinner one falls between two pixels here and there, and is not drawn (T400).
  // The hundredth over it is for a line that begins exactly on the point where the browser looks.
  const dots = scale * devicePixelRatio;
  page.style.setProperty("--line", `${(Math.max(1, Math.round(dots)) + 0.01) / dots}px`);
}

export function cell(node, col, row, cols, rows = 1) {
  Object.assign(node.style, { left: `${col * W}px`, top: `${row * H}px`, width: `${cols * W}px`, height: `${rows * H}px` });
  return node;
}

export function put(parent, tag, col, row, cols, rows, className = "", text = "") {
  const node = cell(document.createElement(tag), col, row, cols, rows);
  node.className = `at ${className}`;
  node.textContent = text;
  parent.append(node);
  return node;
}

export const text = (parent, words, className, col, row, cols = String(words).length, rows = 1) =>
  put(parent, "div", col, row, cols, rows, className, words);

/** Runs of [words, class] on one line. */
export function runs(parent, parts, col, row, cols, className = "") {
  const line = put(parent, "div", col, row, cols, 1, className);
  for (const [words, name] of parts) {
    const span = document.createElement("span");
    span.textContent = words;
    if (name) span.className = name;
    line.append(span);
  }
  return line;
}

export function frame(parent, label, col, row, cols, rows, labelClass = "red") {
  const box = put(parent, "section", col, row, cols, rows, "frame");
  const name = document.createElement("h2");
  name.className = `name ${labelClass}`;
  name.style.font = "inherit";
  name.textContent = label;
  if (label) box.append(name);
  return box;
}

export function rule(parent, label, col, row, cols, right = false) {
  const line = put(parent, "div", col, row, cols, 1, `rule${right ? " right" : ""}`);
  const span = document.createElement("span");
  span.textContent = label;
  line.append(span);
  return line;
}

const svg = (tag, attributes) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
};
const polyline = (points, colour) => svg("polyline", { points: points.map(p => p.join(",")).join(" "), stroke: `var(--${colour})` });

function drawing(parent, col, row, cols, rows, label) {
  const node = svg("svg", { width: cols * W, height: rows * H, class: "at", role: "img", "aria-label": label });
  cell(node, col, row, cols, rows);
  parent.append(node);
  return node;
}

/** One of `panels` at a cell. Its characters are the font's own, whose lines join from cell to cell. */
export function sheet(parent, name, col = 0, row = 0) {
  const box = put(parent, "div", col, row, COLS - col, panels[name].length, "sheet");
  box.ariaHidden = "true";
  for (const line of panels[name]) {
    const node = document.createElement("p");
    for (const [words, attribute] of line) node.append(Object.assign(document.createElement("span"), { textContent: words, style: `color: ${dos(attribute)}` }));
    box.append(node);
  }
  return box;
}

/** A country's name, and the original's dashes after it. [confirmed: 1771:0F58] */
export function named(parent, words, colour, col, row) {
  const line = put(parent, "div", col, row, Math.max(15, words.length), 1);
  for (const [part, attribute] of [[words, colour], ["-".repeat(Math.max(0, 15 - words.length)), 9]]) line.append(Object.assign(document.createElement("span"), { textContent: part, style: `color: ${dos(attribute)}` }));
  return line;
}

/** The competition's banner beside the corner, in the original's letters. `kind`: a continent, 1 to 4, or "world". [confirmed: 1771:5AC4] */
export function banner(parent, { kind, year, phase, title }) {
  if (!panels[`banner${kind}`]) return text(parent, title, "", panels.places.banner, 1);
  const at = panels.places.banner, places = panels.places[kind === "world" ? "bannerworld" : "banner1"], box = sheet(parent, `banner${kind}`, at);
  box.ariaHidden = null; box.role = "img"; box.ariaLabel = title;
  [[String(year), "bright"], [phase, "value"]].forEach(([words, name], i) => text(parent, words, name, at + places[i][1], places[i][0]));
  return box;
}

/** The list in the sheet's frame at the right [confirmed: 1771:4859]: `rows` of [code, line, name], null for an empty place; the eleven above the rule, or a page of
    the `pool`. The name of the row `on` is lit; `marks`, a word each, stand beside the list; `choose(i)` answers a click.
    `first`: the first man's row; `country`: where its name stands. */
export function squadStrip(parent, heading, rows, { on = -1, pool = false, marks = [], choose, first = 2, country = [0, panels.places.strip[1]] } = {}) {
  const [, name, code] = panels.places.strip;
  (pool ? text(parent, heading, "value", name, 0) : named(parent, heading, 15, country[1], country[0])).id = "list";
  rows.forEach((player, i) => {
    const row = put(parent, "button", name, i + first + (!pool && i > 10), code - name + 1, 1, player?.[1] ?? "");
    row.tabIndex = -1;
    row.dataset.row = i;
    if (i === on) row.ariaCurrent = "true";
    text(row, player?.[2] ?? "Empty place", i === on ? "on" : "", 0, 0, 12);
    if (player) text(row, player[0], "", code - name, 0);
    if (marks[i]) text(row, marks[i], "value right", -10, 0, 8);          // beside the list, in the columns the original's page does not have
    if (choose) row.onclick = () => choose(i);
  });
}

/** The corner block, as goal2/ui/corner_block.py draws it [confirmed: title-load-prompt.png; T244]. */
export function corner(parent = page) {
  text(parent, "(c) NE'93", "", 1, 0);
  text(parent, "v.2", "", 5, 4);
  const node = drawing(parent, 0, 0, 12, 5, "goal, version 2");
  const line = (points, colour) => node.append(polyline(points.map(([x, y]) => [x * W, y * H]), colour));
  const top = 1.47, foot = 3.47, stem = 3.97;
  for (const [left, right] of [[1.44, 3.44], [4.44, 6.44], [7.44, 9.44]])
    line([[left, top], [right, top], [right, foot], [left, foot], [left, top]], "heading");
  line([[3.44, foot], [3.44, 4.47], [0, 4.47]], "heading");
  line([[9.44, foot], [9.44, stem]], "heading");
  line([[10.44, 0], [10.44, stem]], "heading");
  line([[11.94, 0], [11.94, 4.97], [0, 4.97]], "frame-dark");
}

/** A line-art title, as goal2/ui/stencil.py's StencilTitle, centred: a title too wide for its room is drawn shorter, never clipped. */
export function stencil(parent, words, col, row, cols, rows, colour) {
  const { CONDENSE, GAP, SPACE, GLYPHS } = glyphs, stretch = 1.2, pen = 2;
  const node = drawing(parent, col, row, cols, rows, words), glyph = letter => GLYPHS[letter] ?? GLYPHS["-"];
  const advance = letter => (glyph(letter)[0] + (letter === " " ? SPACE : GAP)) * CONDENSE;
  const units = [...words].reduce((sum, letter) => sum + advance(letter), 0);
  const height = Math.min(rows * H * stretch, cols * W / units), left = (cols * W - height * units) / 2, unit = height - pen;
  let x = 0;
  for (const letter of words) {
    for (const points of glyph(letter)[1])
      node.append(polyline(points.map(([px, py]) => [left + pen / 2 + (x + px * CONDENSE) * unit, (pen / 2 + py * unit) / stretch]), colour));
    x += advance(letter);
  }
}

// -- the parts of the squad and the team screens (goal2/ui/cell_parts.py, goal2/ui/country_parts.py; T395) --------
/** A label and its value on one line. */
export function pair(parent, label, value, row, at = 10, className = "bright") {
  text(parent, label, "label", 0.125, row);
  return text(parent, value, className, at, row);
}

/** A bar of `cells` blocks, `filled` of them lit. */
export function bar(parent, filled, cells, col, row, cols, label) {
  const node = put(parent, "div", col, row, cols, 1);
  if (filled === null) return node;
  const block = cols * W / cells;
  Object.assign(node.style, { height: "20px", marginTop: "6px", background: `repeating-linear-gradient(90deg, transparent 0 calc(${block}px - var(--line)), var(--ground) calc(${block}px - var(--line)) ${block}px), ` +
    `linear-gradient(90deg, var(--bar-filled) ${filled * block}px, var(--bar-empty) 0)` });
  node.setAttribute("role", "img");
  node.setAttribute("aria-label", `${label}: ${filled} of ${cells}`);
  return node;
}

/** Frames side by side, each a label over its value: [[label, value, cols, label's class], ...]. */
export function facts(parent, cells, col, row, rows, className) {
  for (const [label, value, cols, name = "red"] of cells) {
    const box = frame(parent, label, col, row, cols, rows, name);
    box.style.width = `${cols * W + 2}px`;
    text(box, value, `wrap ${className}`, 0.125, 1, cols - 0.5, rows - 1);
    col += cols;
  }
}

/** The three strips of a team, a face each. */
export const strips = (parent, colours, col, row) =>
  (colours ?? [7, 7, 7]).forEach((colour, i) => { text(parent, "☻", "", col + i * 2, row).style.color = dos(colour); });

/** A team's four characteristics, each word written over its bar. */
export function traits(parent, rows, col, row) {
  rows.forEach(([name, cells], i) => {
    text(parent, name, "label", col, row + i);
    cells.forEach(([letter, lit], c) => { const node = text(parent, letter === "■" ? "▪" : letter, lit ? "on" : letter === "■" ? "hint" : "value", col + 9 + c, row + i); node.setAttribute("aria-hidden", letter === "■"); });
  });
}

/** The rule between the eleven and a bench that has no row to spare. */
export const divider = (box, cols) => { Object.assign(put(box, "i", 0, 12, cols, 1).style, { height: "1px", background: "var(--frame-dark)" }); };

/** The list at the right, 20 cells wide: the eleven, then the bench under a gap, or under a rule when the list is longer than twenty; or a page of the
    pool. `rows`: [name, code, line], null for an empty place; `choose(i)` answers a click. */
export function roster(label, rows, { row = 0, current = -1, squad = true, marks = [], choose } = {}) {
  const gap = squad && rows.length === 20 ? 1 : 0, box = frame(page, label.toLowerCase(), 70, row, 20, 1 + rows.length + gap);
  Object.assign(put(box, "i", 17, 0.5, 1, rows.length + gap + 0.5).style, { width: "2px", background: "var(--frame-dark)" });
  if (squad && !gap) divider(box, 20);
  rows.forEach((player, i) => {
    const line = put(box, "button", 0.125, 1 + i + (i > 10 ? gap : 0), 19.75, 1, i === current ? "on" : player?.[2] ?? "");
    line.tabIndex = -1;
    line.dataset.row = i;
    text(line, player?.[0] ?? "Empty place", "cut", 0.875, 0, 16);
    if (player) text(line, player[1], "", 17.875, 0);
    if (marks[i]) text(line, marks[i], "", 0, 0);
    if (choose) line.onclick = () => choose(i);
  });
  return box;
}
