// [designed: T181, T398] A goal's replay from the samples already shown, and the goals saved in this browser: the desktop's own recordings (goal2/ui/replays.py).
import { corner, frame, page, put, text } from "./grid.js";
import { ask, busy, enter, key, savedGames, show, store } from "./shell.js";
import { MARKS, field } from "./pitch.js";
import { over, question, say } from "./parts.js";
import { SPEEDS, band, clock, menu } from "./match.js";

export const SHOWN = 600;                               // [designed: T181] ten seconds at the normal speed
export const ACTION_REPLAY = "Do you want an action replay?", SAVE_GOAL = "Do you want to save this goal?", REPLAY = "REPLAY";      // [confirmed: T156-R1 steps 175-177]

/** The samples of a goal, shown again: `step(samples)` moves on and is false at the end, `now()` is the picture between two of them. */
export function reel(samples) {
  const frames = [...samples];
  let at = 0;
  return { step: by => { const more = at < frames.length - 1; at = Math.min(frames.length - 1, at + by); return more; },
    now: () => [frames[Math.floor(at)], frames[Math.floor(at) + 1], at % 1] };
}

/** The name of a goal to save; then `then()`, saved or not. */
export async function nameGoal(under, goal, then) {
  const there = await savedGames("goals");
  let name = "", problem = "";
  const write = () => busy(async () => {
    const { bytes, name: kept, file } = await ask("record", { name, goal });
    try { await store("goals", "put", { name: kept, file, bytes, saved: new Date().toISOString() }, kept); } catch (error) {
      throw Object.assign(new Error(`This browser did not keep it: ${error?.message ?? error}`), { refusal: true });
    }
    then();
  }, error => { problem = `The goal was not saved: ${error.message}`; draw(); });
  const accept = () => there.some(saved => saved.name === name.split(/\s+/).filter(Boolean).join(" ")) ? question(under, "save goal", `A goal named “${name.trim()}” is there already. Replace it?`, write, draw, draw) : write();
  function draw() {
    show("save-goal", () => {
      const box = over(under, "save goal", 4);
      text(box, "Please enter the name of the goal.", "bright", 0.125, 1);
      text(box, name || " ", "on", 0.125, 2, 47.5).id = "name";
      say(problem || "Enter saves it; Esc returns without saving.", problem ? "bad" : "", 0.125, 3, 47.5, 2, box);
      return [key("Escape", "Esc", "cancel", then), enter("Save", accept)];
    }, { type: letter => { name = letter === "Backspace" ? name.slice(0, -1) : name.length < 32 ? name + letter : name; problem = ""; draw(); } });
  }
  draw();
}

/** F3 on the desk: the saved goals. */
export async function goals(back, on = 0, note = "") {
  const kept = (await savedGames("goals")).sort((a, b) => a.name.localeCompare(b.name)), goal = kept[on], PAGE = 16, top = Math.max(0, Math.min(on - (PAGE >> 1), kept.length - PAGE));
  const go = i => goals(back, Math.max(0, Math.min(kept.length - 1, i))), open = () => saved(JSON.parse(new TextDecoder().decode(goal.bytes)).data, () => goals(back, on));
  const remove = () => question(paint, "remove", `Remove “${goal.name}” from this browser?`, async () => { await store("goals", "delete", goal.name); goals(back, Math.max(0, on - 1)); }, () => go(on), () => go(on));
  const output = () => {
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([goal.bytes])), download: goal.file });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    goals(back, on, `“${goal.name}” is exported as ${goal.file}.`);
  };
  function paint() {
    corner();
    const box = frame(page, "saved goals", 13, 1, 64, PAGE + 2);
    kept.slice(top, top + PAGE).forEach(({ name }, i) => {
      const line = put(box, "button", 0.125, 1 + i, 63.75, 1, top + i === on ? "on" : "bright", ` ${name}`);
      line.dataset.goal = name;
      line.tabIndex = -1;
      line.onclick = () => top + i === on ? open() : go(top + i);
    });
    say(note || (kept.length ? `${on + 1} of ${kept.length} · Enter opens; Esc returns.` : "No saved goals."), "", 13, 20, 64, 2);
  }
  show("goals", () => {
    paint();
    return [...kept.length ? [key("ArrowUp", "", "", () => go(on - 1)), key("ArrowDown", "", "", () => go(on + 1)), key([], "↑↓", "choose recording"), key("e", "E", "export", output), key("Delete", "Del", "remove", remove)] : [],
      key("Escape", "Esc", "desk", () => back()), ...kept.length ? [enter("Open", open)] : []];
  });
}

/** [confirmed: t156-246-goal-replay-menu] The menu over a saved goal: its elevens at the kick-off, and the recording. */
function saved(goal, back) {
  const teams = [1, 0].map(side => ({ country: goal.countries[side], formation: goal.menu[side]?.[0] ?? "", eleven: (goal.menu[side]?.[1] ?? []).map(([code, name]) => [code, "", name]) }));
  menu({ teams, kind: goal.kind, kits: goal.kits, score: goal.score }, `${goal.scorer} · ${goal.minute}′`, [["tournament", "play", () => watch(goal, () => saved(goal, back))], ["stats", "exit", back]], { escape: back, page: "saved", on: 0 });
}
function watch(goal, back) {
  const picture = field({ ...goal, order: [22, 11, 1, 12, 6, 17, 2, 13, 21, 10, 18, 7, 3, 20, 9, 14, 5, 16, 4, 15, 8, 19] }), film = reel(goal.frames);     // [confirmed: 0791:8537] the drawing order
  let speed = 3, style = goal.marks ?? 1, last = 0, on = true, sample = null;
  const leave = () => { on = false; back(); }, faster = by => () => { speed = Math.max(0, Math.min(SPEEDS.length - 1, speed + by)); draw(); }, styles = by => () => { style = (style + by + MARKS) % MARKS; picture.paint(...film.now(), style); draw(); };
  function tick(now) {
    if (!on) return;
    requestAnimationFrame(tick);
    film.step(Math.min(0.25, (now - last) / 1000) * SPEEDS[speed]);
    last = now;
    const [a, b, t] = film.now(), changed = !sample || a.minute !== sample.minute || String(a.score) !== String(sample.score);
    sample = a;
    page.dataset.sample = a.sequence;
    if (changed) draw();
    picture.paint(a, b, t, style);
  }
  function draw() {
    show("goal", () => {
      corner();
      const inside = band(goal.countries, goal.kits, sample?.score ?? goal.score, goal.kind, 50);
      text(inside, `${goal.scorer} · ${goal.minute}′`, "bright", 0.5, 1);
      clock(sample?.minute > 0 ? sample.remaining : null);
      page.append(picture.canvas);
      const box = frame(page, "commentary", 65, 6, 25, 20);
      text(box, `${goal.minute}′ ${goal.scorer} scores\n${goal.countries[1]} ${goal.score[1]} - ${goal.score[0]} ${goal.countries[0]}`, "wrap", 0.25, 1, 24.5, 6);
      return [key("ArrowUp", "", "", styles(-1)), key("ArrowDown", "", "", styles(1)), key([], "↑↓", "display"), key("ArrowLeft", "", "", faster(-1)), key("ArrowRight", "", "", faster(1)), key([], "↔", `speed${"»".repeat(speed + 1)}`), key([], "R", REPLAY),
        key("Escape", "Esc", "match menu", leave), enter("Match menu", leave)];
    });
  }
  draw();
  requestAnimationFrame(now => { last = now; tick(now); });
}
