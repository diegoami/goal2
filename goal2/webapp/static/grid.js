// [designed: owner, #666, #667; T393] The page's parts, placed by cell as goal2/ui/cells.py places them: 90 columns, 28 rows.
export const COLS = 90, ROWS = 28, W = 16, H = 32;
export const page = document.getElementById("page");
let glyphs = {};
export const setGlyphs = data => { glyphs = data; };

/** The page fills the window at 4:3, centred. */
export function fit() {
  const scale = Math.min(innerWidth / 1440, innerHeight / 1080);
  page.style.transform = `translate(${(innerWidth - 1440 * scale) / 2}px, ${(innerHeight - 1080 * scale) / 2}px) scale(${scale}, ${scale * 1080 / 896})`;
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
