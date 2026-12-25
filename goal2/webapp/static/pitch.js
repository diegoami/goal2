// [designed: T396, #1130] S17's field for the web app: goal2/ui/pitch.py's lines and marks on a canvas, between two of the engine's samples.
import { W, H, cell, dos } from "./grid.js";

export const COLS = 64, ROWS = 21, HOME = 1;            // [confirmed: F031 Venue] side B, team 1, plays at home
export const MARKS = 5;                                 // [confirmed: 0791:05C6] the five display styles
const WIDTH = COLS * W, HEIGHT = ROWS * H * 1.2;        // the page is stretched 1.2 times: the canvas is drawn in the pixels one sees
const GRID = [8, 37], MARGIN = [1.5, 2.5], KEEPERS = [1, 12], STYLE = getComputedStyle(document.documentElement), tone = name => STYLE.getPropertyValue(`--${name}`).trim();
const UNIT = WIDTH / 1000, SIZE = 24 * UNIT, FIELD = { width: WIDTH - 56 * UNIT };
FIELD.height = FIELD.width / 2.32; FIELD.left = 28 * UNIT; FIELD.top = (HEIGHT - FIELD.height) / 2;

/** The place of a sample's position; what is far out stays in the field's margin. */
function at(x, y) {
  const held = (value, i) => Math.max(-GRID[i] - MARGIN[i], Math.min(GRID[i] + MARGIN[i], value));
  return [FIELD.left + (held(y, 1) + GRID[1]) * FIELD.width / (2 * GRID[1]), FIELD.top + (held(x, 0) + GRID[0]) * FIELD.height / (2 * GRID[0])];
}
/** [designed: owner, 2026-12-25; goal2-archaeology notes/T150-engine-speed] Between two samples a mark moves in a line; a jump (a restart, another player in the place) is not drawn. */
function between(a, b, t, jump) {
  return !b || Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) > jump ? a : [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}
function light(colour) {                                // the ink on a mark, as pitch.py's _badge_ink
  const [r, g, b] = [1, 3, 5].map(i => parseInt(colour.slice(i, i + 2), 16) / 255).map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b >= 0.179;
}
/** [confirmed: 0791:05C6, 0791:0691] A player's character, as goal2/desktop/pygame_viewer.py's `glyph`; a keeper wears his role. */
function glyph(style, slot, code, selector, holder) {
  if (KEEPERS.includes(slot) || style === 1) return code;
  if (style === 0) return slot === holder ? "☻" : "☺";
  if (style === 2) return (slot < 12) ^ selector ? "►" : "◄";
  if (style === 3) return slot < 12 ? "H" : "A";
  return String.fromCharCode((slot - 1) % 11 + 0x2f);
}

export function field(match) {
  const canvas = cell(document.createElement("canvas"), 0, 5, COLS, ROWS), scale = Math.min(2, Math.max(1, devicePixelRatio)), draw = canvas.getContext("2d");
  canvas.className = "at"; canvas.width = WIDTH * scale; canvas.height = HEIGHT * scale;
  canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "the pitch");
  const colour = (team, keeper) => dos(match.kits[keeper ? "keeper" : "shirt"][team]);
  /** Draw sample `a`, or the picture `t` of the way from it to `b`. */
  return { canvas, paint(a, b, t, style) {
    draw.setTransform(scale, 0, 0, scale, 0, 0);
    draw.fillStyle = "#002800"; draw.fillRect(0, 0, WIDTH, HEIGHT);
    draw.fillStyle = tone("ground"); draw.fillRect(FIELD.left, FIELD.top, FIELD.width, FIELD.height);
    draw.strokeStyle = tone("pitch-lines"); draw.lineWidth = 2;
    draw.strokeRect(FIELD.left, FIELD.top, FIELD.width, FIELD.height);
    const middle = FIELD.top + FIELD.height / 2, right = FIELD.left + FIELD.width;
    draw.beginPath(); draw.moveTo(FIELD.left + FIELD.width / 2, FIELD.top); draw.lineTo(FIELD.left + FIELD.width / 2, FIELD.top + FIELD.height);
    for (const [line, way] of [[FIELD.left, 1], [right, -1]])
      for (const [depth, span] of [[0.16, 0.67], [0.065, 0.3], [-0.022, 0.15]]) {
        const back = line + way * depth * FIELD.width, half = span * FIELD.height / 2;
        draw.moveTo(line, middle - half); draw.lineTo(back, middle - half); draw.lineTo(back, middle + half); draw.lineTo(line, middle + half);
      }
    draw.stroke();
    if (!a) return;
    draw.font = `${SIZE * 0.72}px "PxPlus IBM VGA 8x16", monospace`; draw.textAlign = "center"; draw.textBaseline = "middle";
    const { referee, linesmen, holder } = a.officials, later = b?.officials, taken = new Set();
    const letters = draw.font;
    draw.font = letters.replace(/^[\d.]+/, SIZE * 1.1);   // [confirmed: match-live.png; T302] the officials: magenta faces, a mark across
    draw.fillStyle = tone("key-hint");
    [...linesmen.map((place, i) => [place, later?.linesmen[i]]), ...referee[2] ? [] : [[referee, later?.referee[2] ? null : later?.referee]]].forEach(([from, to]) => draw.fillText("☺", ...at(...between(from, to, t, 6))));
    draw.font = letters;
    for (const slot of match.order) {
      const [, team, number, word, x, y, , hidden] = a.players[slot - 1], next = b?.players[slot - 1];
      if (hidden) continue;
      const [px, py] = at(...between([x, y], next && !next[7] && next[3] === word ? [next[4], next[5]] : null, t, 6)), keeper = KEEPERS.includes(slot), fill = colour(team, keeper);
      taken.add(`${x},${y}`);
      draw.fillStyle = fill; draw.beginPath();
      if (keeper) draw.rect(px - SIZE / 2, py - SIZE / 2, SIZE, SIZE); else draw.arc(px, py, SIZE / 2, 0, 7);
      draw.fill();
      const ink = light(fill) ? tone("ground") : tone("text-bright");
      if (slot === holder) { draw.strokeStyle = ink; draw.lineWidth = 1.5; draw.beginPath(); if (keeper) draw.rect(px - SIZE / 2 + 1.5, py - SIZE / 2 + 1.5, SIZE - 3, SIZE - 3); else draw.arc(px, py, SIZE / 2 - 1.5, 0, 7); draw.stroke(); }
      draw.fillStyle = ink; draw.fillText(glyph(style, slot, match.roles[word] ?? String(number), a.selector, holder), px, py + 1);
    }
    const [x, y, hidden] = a.ball;
    if (!hidden && !taken.has(`${x},${y}`)) {
      const [bx, by] = at(...between([x, y], b && !b.ball[2] ? b.ball : null, t, 14));
      draw.fillStyle = tone("text-bright"); draw.fillRect(bx - 3, by - 3, 6, 6);
    }
  } };
}
