// [designed: T396, #1130] The screens of a match day: the round's results (S14), the match menu (S15), a player chosen (S16), the pitch (S17) with
// its stops (S18), the bench (S19) and the board (S20), drawn as goal2/ui draws them. match.py plays the round; the page only paces what it shows.
import { COLS, H, W, banner, corner, dos, frame, named, page, panels, put, rule, runs, sheet, squadStrip, stencil, text } from "./grid.js";
import { ask, broken, busy, enter, key, prefer, settings, show } from "./shell.js";
import { ACTION_REPLAY, REPLAY, SAVE_GOAL, SHOWN, nameGoal, reel } from "./goals.js";
import { heard, whistle } from "./sound.js";
import { bulletin, countryInk, matchRow, playerCard, say, upDown } from "./parts.js";
import { playerTactics, squad, tactics } from "./team.js";
import { HOME, MARKS, field } from "./pitch.js";

export const SPEEDS = [10, 15, 30, 60, 120, 240];              // [designed: owner, 2026-10-21] samples a second, as goal2/desktop/match_view.py
const BATCH = 4, BUFFER = 0.4;                          // [measured: goal2-archaeology notes/T150-engine-speed] few samples a request, and a short stock of them
const WHISTLES = new Set(["half_time", "extra_time", "post_match", "set_piece", "substitution_opportunity"]);   // as goal2/ui/match_sound.py
const WAIT = 10000;                                     // [confirmed: F030, 0791:CC7B] with no key the current pick stands
const away = 1 - HOME;

let played = null;                                      // the desk's view that this round was opened from: its competition and its country
/** *Play next game*: the round's screens in turn; `back(words)` returns to the desk. */
export async function playRound(back, desk) {
  played = desk;
  const answer = await busy(() => ask("round"), error => back(error.message));
  if (answer) next(answer.screens, back);
}
function next([screen, ...rest], back) {
  const on = () => next(rest, back);
  if (screen.screen === "news") bulletin(screen.pages, on);
  else if (screen.screen === "round") results(screen, on);
  else if (screen.screen === "menu") before(screen, back);
  else if (screen.screen === "pitch") pitch(screen, back);
  else back("Round complete.");
}
/** A step of the round; one that fails ends the round, and the desk says why. */
const step = (name, args, back) => busy(() => ask(name, args), async error => { await ask("leave"); back(error.message); });

// -- S14 ---------------------------------------------------------------------------------------------------------
const PACES = [1600, 1000, 600, 300, 120], LINES = 16;   // [designed: T167] milliseconds between two results
function results({ after, settled = [], match, rows }, on) {
  const shown = after ? [...settled, ...match ? [{ ...match, note: "your match" }] : []] : [], coming = [...rows];
  let pace = 2, paused = false, timer = 0;
  const arrive = () => { shown.push(coming.shift()); draw(); };
  const go = () => { clearTimeout(timer); on(); };
  function draw() {
    clearTimeout(timer);
    if (coming.length && !paused) timer = setTimeout(arrive, PACES[pace]);
    show("round", () => {
      const [, [speedRow, speedAt]] = panels.places.results, mine = after ? null : { ...match, note: "your match is next" };
      sheet(page, `results${Number(Boolean(played))}${Number(coming.length > 0)}`);
      if (played) banner(page, played);
      if (coming.length) { text(page, "»".repeat(pace + 1), "value", speedAt, speedRow); text(page, `${paused ? "paused" : "results arriving"} · speed ${pace + 1}/${PACES.length}`, "value", panels.places.matches[1][0], 25); }
      const side = (number, name) => [name, countryInk(number, name === played?.team?.name)];
      (mine ? [...shown.slice(1 - LINES), mine] : shown.slice(-LINES)).forEach((row, i) => {
        matchRow(i, { first: side(row.home, row.home_name), second: side(row.away, row.away_name), kind: row.kind_name, friendly: row.kind === 1, said: row.note ?? "", own: Boolean(row.note), score: row.score }).dataset.result = i;
      });
      const faster = by => () => { pace = Math.max(0, Math.min(PACES.length - 1, pace + by)); draw(); };
      return [...coming.length ? [key(" ", "Space", paused ? "resume" : "pause", () => { paused = !paused; draw(); }), key("ArrowLeft", "", "", faster(-1)), key("ArrowRight", "", "", faster(1)), key([], "←→", "speed")] : [],
        enter(after ? "Continue round" : "To your match", go)];
    });
  }
  draw();
}

// -- the band over S15 and S17 --------------------------------------------------------------------------------------
/** [confirmed: t156-045-kick-off.png] The two sides with their goals, the home side over the away side, and the frame of the kind of match. */
export function band(names, kits, score, kind, cols) {
  const box = frame(page, "", 13, 0, 20, 4);
  [HOME, away].forEach((side, i) => {
    text(box, names[side].padEnd(15, "-"), "", 0.125, 1 + 2 * i).style.color = dos(kits.shirt[side]);
    text(box, score[side], "bright center box", 16, 1 + 2 * i, 3);
  });
  text(box, "versus", "", 0.125, 2);
  return frame(page, kind.toLowerCase(), 33, 0, cols, 4);
}
/** What stands on the original's band over a match: the sides with their goals, the kind of match, the last lines of the commentary and the minutes left.
    [confirmed: 0791:A841, 0791:054C; T419] */
function matchBand({ names, kits, score, kind, recent = [], left = null }) {
  const [rows, nameAt, scoreAt, kindAt, eventAt, eventCols] = panels.places.band;
  [HOME, away].forEach((side, i) => {
    text(page, names[side].toUpperCase(), "over", nameAt, rows[i]).style.color = dos(kits.shirt[side]);
    text(page, score[side], "on", scoreAt + 2 - String(score[side]).length, rows[i]);
  });
  text(page, kind.toUpperCase(), "hint over", kindAt, 0);
  recent.slice(-3).forEach(([words, side], i) => { text(page, words, "cut", eventAt, 1 + i, eventCols).style.color = dos(side === null ? 12 : kits.shirt[side]); });
  if (left !== null) for (const [row, col, glyph] of panels.places.clock[Math.max(0, left)]) text(page, glyph, "over", col, row).style.color = dos(3);
}
const TIMES = { before: "before kick-off", half: "HALF TIME", extra: "EXTRA TIME", stop: "MATCH STOPPED", pause: "PAUSED", full: "FULL TIME" };
const NEXT = { before: "Next: choose your captain, then kick-off", half: "Next: second half", extra: "Next: extra time", stop: "Next: play on", pause: "Resume the match" };
/** S15: both elevens and the `options` [[box, words, run], ...], each in its box; the last one is *play* unless the page is a saved goal's.
    [designed: owner, 2026-12-26, #1241; T420; confirmed: 0791:A75D, 0791:ED8A, t156-042-match-menu.png] */
export function menu(match, phase, options, { note = "", keys = [], escape, on = options.length - 1, page: kind = "" }) {
  const { teams, kits, score = [0, 0], side } = match, own = Math.max(0, teams.findIndex(team => team.country === side));
  const again = (to, words = note) => menu(match, phase, options, { note: words, keys, escape, on: to, page: kind });
  show("menu", () => {
    const [[nameRow, nameAt], [shapeRow, shapeAt], [first, elevenAt], code, [placeRow, placeAt], [replayRow, replayAt]] = panels.places.menu, boxes = panels.places["menu boxes"];
    sheet(page, `menu ${kind || `${own}${Number(options.some(([box]) => box === "stats"))}`}`);
    const recent = phase === "before" ? [] : phase in TIMES ? [...(match.board?.recent ?? []).filter(([words]) => !words.includes(TIMES[phase])), [`---- ${TIMES[phase]} ----`, null]] : [["saved goal", null], [phase, null]];
    matchBand({ names: [teams[1].country, teams[0].country], kits, score, kind: match.kind, recent, left: phase === "before" || !(phase in TIMES) ? null : LEFT[phase] ?? (match.minute > 90 ? 121 : 91) - match.minute });
    teams.forEach((team, i) => {
      const ink = team.number ? countryInk(team.number, team.country === side) : kits.shirt[1 - i];
      named(page, team.country, ink, nameAt[i], nameRow);
      if (team.number && !i) named(page, team.country, ink, placeAt, placeRow);        // [confirmed: F031] side B, the home side
      text(page, team.formation, "right", shapeAt[i] - 6, shapeRow, 7);
      team.eleven.forEach(([letter, line, name], n) => { text(page, name, `${line} cut`, elevenAt[i], first + n, 13); text(page, letter, line, elevenAt[i] + code, first + n); });
    });
    options.forEach(([box, words, run], i) => {
      const [row, col, cols] = Array.isArray(boxes[box][0]) ? boxes[box][own] : boxes[box], button = put(page, "button", col, row, cols, 3);
      text(button, ` ${words} `, i === on ? "on" : "", 1, 1, Math.min(cols - 2, words.length + 2));
      button.ariaLabel = words;
      button.tabIndex = -1;
      if (i === on) button.ariaCurrent = "true";
      button.onclick = () => run(again);
    });
    say(note || NEXT[phase] || "", "value", 0, 25, COLS, 1);
    // [confirmed: t156-042-match-menu.png; E031 C37] the line names what Ins would do next
    const replays = kind !== "saved";
    if (replays) text(page, settings.replay ? "OFF" : "ON", "", replayAt, replayRow, 3).id = "replays";
    const [, words, run] = options[on], press = () => run(again);
    return [...upDown(on, options.length, i => again(i, "")), key([], "↑↓", "option"), ...kind === "watch" ? [key("ArrowLeft", "", "", () => again(0, "")), key("ArrowRight", "", "", () => again(1, ""))] : [], ...keys, ...replays ? [key("Insert", "Ins", "action replay", () => { prefer("replay", !settings.replay); again(on); })] : [], ...escape ? [key("Escape", "Esc", phase in TIMES ? "resume match" : "back", escape)] : [], enter(words.replace(/^./, letter => letter.toUpperCase()), press)];
  });
}

// -- S15 and S16 before the match ------------------------------------------------------------------------------------
function before(match, back, watch = match.asks_watch ? null : true) {
  const kick = async captain => {
    const answer = await step("kick_off", { captain }, back);
    if (!answer) return;
    if (answer.screens[0].screen === "menu") return before(answer.screens[0], back, watch);   // the original refused the eleven
    answer.screens[0].quick = !watch;
    next(answer.screens, back);
  };
  const play = () => choose({ ...match.captain, title: `${match.teams[0].country} v ${match.teams[1].country}`, words: "Choose your captain to kick off",
    wait: "No key for 10 s: kick off with the computer's captain.", verb: "Captain: kick off", side: match.side }, kick);
  // [confirmed: archaeology T133-T137] the team can still be changed here, in the match that waits; the menu is read again after it
  const again = () => busy(async () => before((await ask("menu")).screens[0], back, watch), async error => { await ask("leave"); back(error.message); });
  const side = match.teams.find(team => team.country === match.side), change = { team: () => tactics(side.eleven.map(([code, line, name]) => [code, line, name]), again, { label: "match menu" }), players: () => squad(again, "match menu") };
  const options = play => [["tactics", "team tactics", change.team], ["players", "players", change.players], ["play", "play", play]], keys = [key("t", "T", "team tactics", change.team), key(" ", "Space", "players", change.players)];
  const open = (note = match.said) => menu(match, "before", options(play), { note, keys });
  if (watch === null) {               // [confirmed: E031 C35; F030] the original asks this before some matches only
    const answered = yes => () => { watch = yes; open(yes ? "You watch this match." : "A quick result."); };
    const question = (words = "") => menu(match, "before", [["yes", "yes", answered(true)], ["no", "no", answered(false)]],
      { page: "watch", on: 0, note: words || "Y: watch on the pitch · N: quick result (same as R during play)", keys: [key("y", "Y", "watch", answered(true)), key("n", "N", "quick result", answered(false))] });
    question();
  } else open();
}

/** S16: one of the eleven, or an order of `takers`. [confirmed: F030] No key for ten seconds leaves the computer's pick; ↑↓ start the wait again. */
function choose({ players, current, available, title, words, wait, verb, side, takers = 0 }, answer) {
  let on = Math.max(0, players.findIndex(player => player.player === current)), timer = 0, done = false;
  const picks = [];
  const give = value => { if (done) return; done = true; clearTimeout(timer); answer(value); };
  const press = () => {
    const word = players[on].player;
    if (!available.includes(word) || picks.includes(word)) return;
    if (!takers) return give(word);
    picks.push(word);
    if (picks.length >= takers) give(picks); else draw();
  };
  const go = i => { on = (i + players.length) % players.length; draw(); };
  function draw() {
    clearTimeout(timer);
    if (!takers) timer = setTimeout(give, WAIT, null);
    show("choose", () => {
      // [designed: owner, 2026-12-26, #1241; T413; confirmed: t156-043-captain.png, m244-shootout-order.png] the eleven under the match's band, whose frame says what
      // the match waits for [designed: #523]; for a shoot-out the eleven over the order of the kicks
      const [first, orderRow, countryAt] = panels.places.choose, row = 1;
      sheet(page, takers ? `order${takers}` : "choose");
      if (takers) text(page, `${words}. ${wait}`, "value", 0, 25); else {
        const [rows, nameAt, , kindAt] = panels.places.band;
        title.split(" v ").forEach((name, i) => text(page, name.toUpperCase(), "bright written", nameAt, rows[i]));
        text(page, words, "value", kindAt + 1, 1, 44); text(page, wait, "wrap", kindAt + 1, 2, 44, 2);
      }
      playerCard(players[on]);
      squadStrip(page, side, players.map(player => [player.code, player.line, player.full_name]), { on, first: takers ? row : first, country: takers ? [24, 0] : countryAt, choose: i => i === on ? press() : go(i) });
      picks.forEach((pick, i) => { const player = players.find(one => one.player === pick); text(page, player.full_name, player.line, panels.places.strip[1], orderRow + i, 12); });
      return [key("ArrowUp", "", "", () => go(on - 1)), key("ArrowDown", "", "", () => go(on + 1)), key([], "↑↓", "player"), key("c", "C", takers ? "fill remaining" : "computer select", () => give(takers ? picks : null)),
        ...takers ? [key("Escape", "Esc", "undo a pick", () => { picks.pop(); draw(); })] : [], enter(verb, press)];
    });
  }
  draw();
}

// -- S20 ---------------------------------------------------------------------------------------------------------
const CELLS = 24, LEFT = { half: 45, extra: 30, full: 0 };    // [confirmed: 0791:006C; t156-119-halftime-board.png, t156-192-fulltime-board.png]
/** [designed: owner, 2026-12-26, #1241; T419; confirmed: 0791:0106, t156-119-halftime-board.png] The original's page, each value at its cells. */
function statistics(board, names, kits, kind, on, minute = 90) {
  show("board", () => {
    const [[nameRow, nameAt], [countRow, countAt], [scorerRow, scorerAt], inks, bars, [bestRow, bestAt], [halfRow, halfAt], most, minuteAt] = panels.places.statistics;
    const sides = [HOME, away], colour = side => dos(kits.shirt[side]);
    sheet(page, `statistics${Number(board.quick)}${Number(Boolean(board.best))}${Number(Boolean(board.half_time))}`);
    const recent = board.recent.some(([words]) => words.includes(TIMES[board.phase])) ? board.recent : [...board.recent, [`---- ${TIMES[board.phase]} ----`, null]];
    matchBand({ names, kits, score: board.score, kind, recent, left: LEFT[board.phase] ?? (minute > 90 ? 121 : 91) - minute });
    if (board.half_time) sides.forEach((side, i) => text(page, board.half_time[side], "right", halfAt[i] - 1, halfRow, 2));
    sides.forEach((side, i) => {
      text(page, names[side], "over", nameAt[i], nameRow).style.color = colour(side);
      const goals = board.scorers[side], full = goals.length > most;
      goals.slice(0, full ? most - 1 : most).forEach(([name, at, line], row) => {
        text(page, name, line ?? "", scorerAt[i], scorerRow + row, 15);
        text(page, at, "right", scorerAt[i] + minuteAt - 2, scorerRow + row, 3).style.color = dos(4);
      });
      if (full) text(page, `and ${goals.length - most + 1} more`, "", scorerAt[i], scorerRow + most - 1, 15);
      if (!board.quick) board.counters.forEach(([, values], row) => { text(page, values[side], "right", countAt[i] - 2, countRow + row, 3).style.color = dos(inks[row]); });
    });
    if (board.best) text(page, board.best, board.best_line ?? "", bestAt, bestRow, 13);
    if (!board.quick) bars.forEach(([row, col], i) => {
      const lit = board.bars[i];
      if (lit === null) return;
      const line = runs(page, [["■".repeat(lit), "home"], ["■".repeat(CELLS - lit), "away"]], col, row, CELLS);
      for (const [part, side] of [["home", HOME], ["away", away]]) line.querySelector(`.${part}`).style.color = colour(side);
    });
    return [enter("Continue", on)];
  });
}

// -- S17 ---------------------------------------------------------------------------------------------------------
const SEGMENTS = { 0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg" };
/** [confirmed: 0791:970C, t156-045-kick-off.png] The minutes left, in large digits; empty boxes before the first minute. */
export function clock(left) {
  const box = put(page, "div", 83, 0, 7, 4), wide = 3 * W, high = 4 * H, thick = 12, half = high / 2;
  box.setAttribute("role", "img"); box.setAttribute("aria-label", left === null ? "not started" : `${left} minutes left`);
  const bars = { a: [0, 0, wide, thick], d: [0, high - thick, wide, thick], g: [0, half - thick / 2, wide, thick], f: [0, 0, thick, half], e: [0, half, thick, half], b: [wide - thick, 0, thick, half], c: [wide - thick, half, thick, half] };
  [...String(left ?? "").padStart(2)].forEach((digit, i) => {
    const place = put(box, "i", 4 * i, 0, 3, 4, digit === " " ? "box" : "");
    for (const segment of SEGMENTS[digit] ?? "") { const [x, y, w, h] = bars[segment]; Object.assign(put(place, "i", 0, 0, 0, 0).style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px`, background: "var(--heading)" }); }
  });
}
const STOPS = { half_time: "HALF TIME", substitution: "SUBSTITUTION OPPORTUNITY", pause: "PAUSE", substitution_opportunity: "SUBSTITUTION OPPORTUNITY", extra_time: "EXTRA TIME", shootout_order: "PENALTY SHOOT-OUT", set_piece: "SET PIECE TAKER", post_match: "MATCH REVIEW" };

function pitch(match, back) {
  const { countries: names, kits, managed, kind } = match, own = managed !== null, picture = field(match);
  const stock = [], events = [], lines = [];            // samples to show; every event; the commentary's [words, side]
  let at = 0, told = 0, made = 30, asking = false, end = null, pressed = null, quick = false, over = false;
  let speed = 3, style = 1, last = 0, requested = false, note = "", notice = null, prompt = null, reading = null, on = true;
  let shown = [], heard_to = -1, replay = null;         // [designed: T181] the last samples shown, for a goal's replay; the replay being shown
  let minute = 0, left = null, score = [0, 0];

  /** Ask for the next samples while fewer than `BUFFER` seconds of them are in stock. */
  async function pull() {
    if (asking || end || !on || !quick && stock.length - at > Math.max(2 * BATCH, SPEEDS[speed] * BUFFER)) return;
    asking = true;
    const began = performance.now(), sent = pressed;
    pressed = null;
    try {
      const answer = await ask("play", { count: BATCH, ...sent && { key: sent } });
      if (answer.frames.length) made += (answer.frames.length * 1000 / Math.max(1, performance.now() - began) - made) / 20;
      stock.push(...answer.frames); events.push(...answer.events);
      if (answer.note) note = answer.note; else if (answer.stop) note = "";
      requested = answer.requested;
      if (answer.stop || answer.over) end = answer;
      if (quick) { stock.splice(0, stock.length - 1); at = 0; tell(events.length); draw(); }
      else if (answer.note) draw();
    } catch (error) {
      on = false;
      if (!error.refusal) return broken(error);
      await ask("leave");
      return back(error.message);
    }
    asking = false;
    pull();
  }
  /** Show the events up to `count`; the other side's substitution holds the display until a key [confirmed: t156-149]. */
  function tell(count) {
    const from = told;
    while (told < count && !notice && !prompt) {
      const { kind: what, minute: when, data, score: goals } = events[told++];
      if (what === "commentary") lines.push([`${when}′ ${data.text ?? ""}`, data.team]);
      else if (what === "decision" && !(quick && data.context === "substitution_opportunity")) {
        const line = `${when}′ ── ${STOPS[data.context] ?? data.context}`;
        if (lines.at(-1)?.[0] !== line) lines.push([line, null]);
      } else if (what === "substitution" && !quick && own && data.team === 1 - managed) notice = `SUBSTITUTION ${data.on_name} on for ${data.off_name}`;
      else if (what === "goal" && data.player && !quick && settings.replay) ask_replay({ scorer: data.scorer, minute: when, score: goals });
      if (quick || !stock.length) { minute = when; score = goals; }
    }
    return told > from;
  }
  /** One picture: the place between two samples moves at the speed asked for, or at the engine's own when that is slower. */
  function tick(now) {
    if (!on) return;
    requestAnimationFrame(tick);
    const passed = Math.min(0.25, (now - last) / 1000);
    last = now;
    if (replay) return replayed(passed);
    if (notice || prompt || reading !== null || over) return;
    if (!quick && stock.length) {
      const ahead = stock.length - 1 - at, aim = Math.max(BATCH, made * BUFFER);
      at = Math.min(stock.length - 1, at + passed * (end ? SPEEDS[speed] : Math.min(SPEEDS[speed], made * (ahead > aim ? 1.05 : ahead < aim / 2 ? 0.85 : 1))));
      for (const sample of stock.slice(0, Math.floor(at) + 1)) if (sample.sequence > heard_to) { heard_to = sample.sequence; heard(sample); shown.push(sample); }
      if (shown.length > SHOWN) shown = shown.slice(-SHOWN);
      stock.splice(0, Math.floor(at)); at -= Math.floor(at);
      const [a, b] = stock, clockwise = a.minute > 0 ? a.remaining : null, changed = clockwise !== left || a.minute !== minute || String(a.score) !== String(score);
      [minute, left, score] = [a.minute, clockwise, a.score];
      if (tell(a.watermark) || changed) draw();
      picture.paint(a, b, at, style);
      page.dataset.sample = a.sequence;
    }
    if (end && !notice && !prompt && (quick || stock.length - at <= 1)) return finish();
    pull();
  }
  /** [confirmed: 0791:0C65; T156-R1 steps 175-178] After a goal: the replay, and before it whether to save the goal. The match waits. */
  function ask_replay(goal) {
    const detail = `${goal.scorer} · ${goal.minute}′`, done = () => { prompt = replay = null; shown = []; last = performance.now(); draw(); };
    const show_it = () => { prompt = null; replay = { ...reel(shown), done }; draw(); };
    const save = () => nameGoal(paint, { frames: shown, countries: names, score: goal.score, minute: goal.minute, scorer: goal.scorer, kits, kind: kind.toUpperCase(), menu: match.lineups, roles: match.roles, managed, marks: style }, show_it);
    const ask_yes = (headline, yes, no) => { prompt = { headline, detail, keys: [key("y", "Y", "yes", yes), key("n", "N", "no", no)] }; draw(); };
    ask_yes(ACTION_REPLAY, () => ask_yes(SAVE_GOAL, save, show_it), done);
  }
  function replayed(passed) {
    if (!replay.step(passed * SPEEDS[speed])) return replay.done();
    const [a, b, t] = replay.now();
    if (minute !== a.minute || String(score) !== String(a.score)) { [minute, left, score] = [a.minute, a.minute > 0 ? a.remaining : null, a.score]; draw(); }
    picture.paint(a, b, t, style);
  }
  /** Every sample before the stop or the end is shown. */
  function finish() {
    if (tell(events.length)) draw();
    if (notice || prompt) return;
    over = true;
    const { stop } = end;
    if (stop && !quick && WHISTLES.has(stop.context)) whistle();
    if (stop) return stopped(stop);
    if (own) return leave();
    draw();
  }
  async function leave() { on = false; const answer = await step("finish", {}, back); if (answer) next(answer.screens, back); }
  /** Back to the pitch after a stop. */
  function resume() { end = null; over = false; last = performance.now(); draw(); pull(); }
  /** The answer to a stop; an edit comes back with the stop as it is then. */
  async function reply(stop, action, more, then) {
    const answer = await step("answer", { decision: stop.decision, action, ...more }, words => { on = false; back(words); });
    if (!answer) return;
    events.push(...answer.events ?? []);
    if (!answer.stop) return resume();
    tell(events.length);
    requested = answer.requested;
    const made = answer.events.find(event => event.kind === "substitution" && event.data.team === managed)?.data;
    const said = answer.stop.said || (made ? `${made.on_name} on for ${made.off_name} off.` : "");
    then ? then(answer.stop, said) : stopped(answer.stop, said);
  }
  function stopped(stop, said = stop.said) {
    const { context } = stop, own_side = names[managed], play = () => reply(stop, "play"), board = then => statistics(stop.board, names, kits, kind, then, stop.minute);
    if (context === "post_match") return board(play);
    if (context === "substitution_opportunity") return offer(stop);
    if (context === "set_piece" || context === "shootout_order") {
      const order = context === "shootout_order", words = order ? "Choose your penalty takers" : `Choose your ${stop.what} taker`;
      return choose({ ...stop, title: order ? "Penalty shoot-out" : `${names[HOME]} v ${names[away]}`, words, side: own_side, takers: order ? stop.takers : 0, wait: order ? `Pick ${stop.takers} takers in order.` : "No key for 10 s: play on with the current taker.",
        verb: order ? "Add to the order" : `${stop.what[0].toUpperCase()}${stop.what.slice(1)} taker` }, value => order ? reply(stop, "order", { order: value }) : reply(stop, "taker", { player: value }));
    }
    const phase = stop.board.phase, row = word => Math.max(0, stop.players.findIndex(player => player?.player === word));
    /** An edit by the engine: the stop it comes back to takes the place of this one, then the screen that asked goes on. */
    const edit = (action, more, then) => reply(stop, action, more, (now, words) => { stop = now; then(words); });
    const sheet = (words = "", on = 0) => bench(stop, own_side, { menu: breaks, play, board: () => board(() => sheet("", on)), words, on, own: own_lines,
      edit: (action, more, at, word) => edit(action, more, said => sheet(said, word ? row(word) : at)) });
    const own_lines = (word, line = 0, note = "") => {
      const player = stop.players[row(word)];
      playerTactics(player, { line, note, go: to => own_lines(word, to), back: () => sheet("", row(word)), list: () => squadron(stop, own_side, row(word)),
        alter: () => edit("tactic", { player: word, element: line + 1 }, said => own_lines(word, line, said || "Tactic confirmed. The match is still stopped.")) });
    };
    const team = () => tactics(stop.players.filter(Boolean).map(player => [player.code, player.line, player.full_name]), breaks, { label: "match menu", load: async () => stop.team,
      change: element => new Promise(resolve => edit("team", { element }, said => resolve({ ...stop.team, said }))) });
    const breaks = () => menu(stop, phase, [["tactics", "team tactics", team], ["players", "players", () => sheet()], ["stats", "match stats", () => board(breaks)], ["play", "play", play]],
      { note: stop.said, escape: play, keys: [key("t", "T", "team tactics", team), key(" ", "Space", "players", () => sheet())] });
    // [confirmed: T156-R1 steps 118-124] at a break the board first, then the menu, whose *players* opens the bench
    if (context === "substitution" || context === "pause") sheet(said); else board(breaks);
  }
  /** S18: [confirmed: 0791:7FCF] the offer waits its own time; a key opens the bench, none plays on. */
  function offer(stop) {
    const timer = setTimeout(() => open("pass")(), stop.ms), open = action => () => { clearTimeout(timer); prompt = null; reply(stop, action); };
    prompt = { headline: "SUBSTITUTION OPPORTUNITY", detail: stop.text, keys: [key("r", "R", "quick result", () => { fast(); open("pass")(); }), key(["Enter", "Escape", "any"], "", "", open("offer")), enter("Open the bench", open("offer"))] };
    draw();
  }
  function fast() { if (quick) return; quick = true; pressed = "quick"; note = ""; stock.splice(0, stock.length - 1); at = 0; tell(events.length); draw(); pull(); }

  const tone = side => side === 0 || side === 1 ? dos(kits.shirt[side]) : "";
  /** The commentary's lines in a box of `cols` by `rows`, the newest at its foot; `above`: lines left out under it. */
  function commentary(parent, col, row, cols, rows, above = 0) {
    const box = put(parent, "div", col, row, cols, rows, "wrap tail");
    for (const [words, side] of lines.slice(0, lines.length - above).slice(-rows)) { const line = document.createElement("p"); line.textContent = words; line.style.color = tone(side); box.append(line); }
    return box;
  }
  /** The pitch with what is over and beside it, `line` at its foot. */
  function paint(line = null) {
    corner();
    const inside = band(names, kits, score, kind, 50);
    lines.filter(([, side]) => side !== null).slice(-3).forEach(([words, side], i) => { text(inside, words.replace(/^\d+′ /, ""), "cut", 0.5, 1 + i, 49).style.color = tone(side); });
    clock(left);
    page.append(picture.canvas);
    if (requested) text(page, "SUBSTITUTION REQUESTED", "on center", 1, 6, 62);
    if (reading === null) {
      const box = frame(page, "commentary", 65, 6, 25, 20), rows = note ? Math.ceil(note.length / 24) + 1 : 0;
      commentary(box, 0.25, 1, 24.5, 17 - rows);
      if (note) say(note, "value", 0.25, 18 - rows, 24.5, rows, box);
      text(box, own ? `YOUR SIDE: ${names[managed]}` : "", "cut", 0.25, 18, 24.5).style.color = own ? tone(managed) : "";
    } else {
      const box = put(page, "section", 49, 5, 41, 21, "box over");
      box.style.borderColor = "var(--heading)"; commentary(box, 0.5, 0, 39.5, 20.5, reading);
    }
    if (line) {
      const foot = put(page, "section", 0, 25, COLS, 1, "over");
      text(foot, ` ${line.headline} `, "on", 0, 0); text(foot, line.detail, "bright", line.headline.length + 4, 0);
    }
  }
  function draw() {
    const speeds = by => () => { speed = Math.max(0, Math.min(SPEEDS.length - 1, speed + by)); draw(); }, styles = by => () => { style = (style + by + MARKS) % MARKS; if (stock[0]) picture.paint(stock[0], stock[1], at, style); draw(); };
    const ask_for = what => () => { pressed = what; note = what === "bench" ? "Bench requested: it opens when the match stops for it." : "Requesting substitution…"; draw(); pull(); };
    const read = to => () => { reading = to === null ? null : Math.max(0, Math.min(lines.length - 1, to)); last = performance.now(); draw(); };
    const line = notice ? { headline: notice, detail: "", keys: [key("any", "", "", () => { notice = null; draw(); }), enter("Continue", () => { notice = null; draw(); })] } : prompt;
    show("pitch", () => {
      paint(reading === null ? line : null);
      if (reading !== null) return [key("ArrowUp", "", "", read(reading + 1)), key("ArrowDown", "", "", read(reading - 1)), key("PageUp", "", "", read(reading + 18)), key("PageDown", "", "", read(reading - 18)), key("Home", "", "", read(lines.length)), key("End", "", "", read(0)),
        key([], "↑↓,PgUp,PgDn,Home,End", "view commentary"), key([" ", "Escape"], "Esc", "play", read(null)), enter("Resume match", read(null))];
      if (line) return line.keys;
      if (over) return [enter("Continue round", leave)];
      return [key("ArrowUp", "", "", styles(-1)), key("ArrowDown", "", "", styles(1)), key([], "↑↓", "display", null, { top: true }), key("ArrowLeft", "", "", speeds(-1)), key("ArrowRight", "", "", speeds(1)), key([], "↔", `speed${"»".repeat(speed + 1)}`, null, { top: true }),
        key("F9", "F9", settings.muted ? "♫ on" : "♫ off", () => { prefer("muted", !settings.muted); note = settings.muted ? "Match sound muted." : "Match sound on."; draw(); }, { top: true }),
        ...replay ? [key([], "R", REPLAY)] : [key("r", "R", quick ? "HANG ON A TICK" : "result", fast), key(" ", "Space", "commentary", read(0))], ...own && !quick && !replay ? [key("Escape", "Esc", "bench", ask_for("bench")), enter("Request substitution", ask_for("substitution"))] : []];
    });
  }
  draw(); picture.paint(null, null, 0, style);
  if (match.quick) fast();
  requestAnimationFrame(now => { last = now; tick(now); });
}

// -- S19 ---------------------------------------------------------------------------------------------------------
/** The twenty at a stop, at the right of the bench and of a player's tactics. */
function squadron({ players }, side, on, more) {
  sheet(page, `bench${players.length > 20 ? 22 : 20}`);
  squadStrip(page, side, players.map(player => player && [player.code, player.hurt ? "bad" : player.line, player.full_name]), { on, ...more });
}
/** What the bench can do now, in its box, and the substitutions left: ∞ in a friendly [designed: owner, #73]. */
function benchMode({ now, left, unlimited }, mode) {
  const [[row, col, cells], [leftRow, leftCol, leftCells]] = panels.places.bench;
  text(page, mode.toLowerCase(), `${now && left ? "now" : "value"} center`, col, row, cells);
  const count = text(page, unlimited ? "∞" : left, "bright center", leftCol, leftRow, leftCells);
  count.ariaLabel = unlimited ? "unlimited (friendly)" : `substitutions left ${left}`;
}
/** The bench at a stop: two players change places at once, as the original's; [confirmed: t156-124-halftime-bench.png]. */
function bench(stop, side, { menu: up, play, board, edit, own, words, on }) {
  const { players, now, left, unlimited, context } = stop, request = context === "pause" && typeof stop.requested === "boolean";
  let first = null, note = words;
  const go = i => { on = i; note = ""; draw(); };
  const mode = now ? left ? context === "half_time" ? "MAKE SUBSTITUTIONS NOW" : "SUBSTITUTION OPPORTUNITY" : "NO MORE SUBSTITUTES" : request ? stop.requested ? "SUBSTITUTION REQUESTED" : "REQUEST A SUBSTITUTION" : "NO SUBSTITUTIONS NOW";
  function press() {
    if (request) return edit("request", {}, on);
    if (!now || !left || !players[on]) return;
    if (first === on) first = null;
    else if (first === null || first < 11 === on < 11) first = on;
    else return edit("substitute", { pair: (first < 11 ? [first, on] : [on, first]).map(i => players[i].player) }, on);
    note = first === null ? "" : first < 11 ? "Select an available bench player to put on." : "Select a starter to take off.";
    draw();
  }
  function draw() {
    show("bench", () => {
      squadron(stop, side, on, { marks: { [first]: "chosen", ...Object.fromEntries(players.flatMap((player, i) => player?.hurt ? [[i, "injured"]] : [])) }, choose: i => i === on ? press() : go(i) });
      benchMode(stop, mode);
      playerCard(players[on]);
      text(page, `${TIMES[stop.board.phase].toLowerCase()} · ${stop.minute}′ · ${stop.teams[0].country} ${stop.score[HOME]}-${stop.score[away]} ${stop.teams[1].country}`, "", 0, 24);
      say(note || (now && left ? "Select both players to make the substitution here, before Play." : request ? "Substitutions are made at the next stoppage after a request." : ""), "value", 0, 25, panels.places.strip[0] - 1, 1);
      const word = players[on]?.player, turn = action => () => edit(action, { player: word }, on, word);
      const verb = request ? stop.requested ? "Cancel request" : "Request substitution" : now && left && players[on] ? first === on ? "Unmark this player" : on < 11 ? "Take off this player" : "Put on this player" : "";
      return [...word && stop.positions ? [key("r", "R", "next position", turn("position"), { top: true }), key("c", "C", "club position", turn("club"), { top: true })] : [],
        ...word && stop.own ? [key("t", "T", "his tactics", () => own(word), { top: true })] : [], key("s", "S", "statistics", board, { top: true }), ...upDown(on, players.length, go), key([], "↑↓", "player"), key(" ", "Space", "play", play), key("Escape", "Esc", "match menu", up), ...verb ? [enter(verb, press)] : []];
    });
  }
  draw();
}
