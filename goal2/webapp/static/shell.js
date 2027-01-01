// [designed: T393, #1130; T395] What every screen of the web app stands on: the requests to the worker, a screen's drawing and keys, the browser's own store.
import { COLS, corner, page, put, text } from "./grid.js";

export const HANG_ON = "Hang on a tick";       // [confirmed: T156-R1 step 2] the original's words while a game is prepared

// -- the worker --------------------------------------------------------------------------------------------------
const worker = new Worker("worker.js", { type: "module" }), waiting = new Map();
let requests = 0;
/** Whether the open career has changes that are not saved. */
export let unsaved = false;
addEventListener("beforeunload", event => { if (unsaved) event.preventDefault(); });
worker.onmessage = ({ data: { id, answer, failure, progress } }) => {
  if (progress) return void dispatchEvent(new CustomEvent("goal2-doing", { detail: progress }));
  const { resolve, reject } = waiting.get(id);
  if (answer) {
    unsaved = Boolean(answer.unsaved);
    if ("opponent_readback" in answer) showOpponentReadback(answer.opponent_readback);
  }
  waiting.delete(id);
  if (failure) reject(new Error(failure));
  else if (answer.error) reject(Object.assign(new Error(answer.error), { refusal: true }));
  else resolve(answer);
};
// [designed: Lab #2] Read-only status supplied only by the loopback proof build.
function showOpponentReadback(readback) {
  let output = document.getElementById("opponent-readback");
  if (!readback) { output?.remove(); return; }
  if (!output) {
    output = document.createElement("output");
    output.id = "opponent-readback";
    output.setAttribute("aria-live", "polite");
    document.body.append(output);
  }
  const opponent = readback.engine.teams.find(team => team.controller === "cpu");
  const word = opponent.defence_system.replace("_", " ");
  const label = "Eire defence";
  const message = `Opponent trial · ${label}: ${word}`;
  if (output.textContent !== message) output.textContent = message;
  output.dataset.context = readback.context;
}
worker.onerror = event => { for (const { reject } of waiting.values()) reject(new Error(event.message || "the game's worker stopped")); waiting.clear(); };
/** One request of host.py. A refusal in words for the player rejects with `refusal`. */
export const ask = (name, args, file) => new Promise((resolve, reject) => {
  waiting.set(++requests, { resolve, reject });
  worker.postMessage({ id: requests, name, args, file }, file ? [file] : []);
});

// -- the screens' frame ------------------------------------------------------------------------------------------
let bindings = [], typing = null, drawn = 0;
/** Draw a screen: the page is emptied, `draw` fills it and names its keys; `type` takes printable characters. */
export function show(name, draw, { tone = "hint", type = null } = {}) {
  drawn += 1;
  page.inert = false;
  page.replaceChildren();
  page.dataset.screen = name;
  bindings = draw() ?? [];
  typing = type;
  const lines = [bindings.filter(b => b.top), bindings.filter(b => !b.top)];
  lines.forEach((line, i) => {
    const bar = put(page, "nav", 0, 26 + i, COLS, 1);
    bar.id = i ? "keys" : "keys-top";
    let col = 0;
    for (const b of line.filter(b => b.words)) {
      const words = b.enter ? ` ${b.words} Enter ` : "", width = b.enter ? words.length : b.caption.length + 1 + b.words.length;
      const button = put(bar, "button", col, 0, width, 1, b.enter ? "plate" : "", words);
      if (!b.enter) button.append(Object.assign(document.createElement("span"), { textContent: b.caption, className: tone === "hint" ? "bright" : "" }),
        Object.assign(document.createElement("span"), { textContent: ` ${b.words}`, className: tone }));
      button.style.position = "absolute";
      button.tabIndex = -1;
      button.onclick = () => b.run?.();
      col += width + 2;
    }
  });
}
addEventListener("keydown", event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.target instanceof HTMLInputElement && event.target.type === "file") return;
  const any = bindings.find(b => b.keys.includes("any"));
  if (["Shift", "Control", "Alt", "Meta"].includes(event.key)) return;
  if (typing && (event.key === "Backspace" || event.key.length === 1)) { event.preventDefault(); typing(event.key); return; }
  const pressed = event.key.toLowerCase(), has = key => bindings.find(b => b.keys.some(one => one.toLowerCase() === key));
  const binding = event.shiftKey && has(`shift+${pressed}`) || has(pressed) || any;
  if (!binding) return;
  event.preventDefault();
  binding.run?.();
});
export const key = (keys, caption, words, run, more) => ({ keys: [keys].flat(), caption, words, run, ...more });
export const enter = (words, run) => key("Enter", "Enter", words, run, { enter: true });

/** Hand the worker a GOAL.DAT. The page notes whether the engine's compiled part is in use, and which engine plays the matches. */
export const load = async file => {
  const loaded = await ask("load", {}, file);
  page.dataset.compiled = loaded.compiled;
  page.dataset.engine = loaded.engine;
};

/** A failure no screen has words for: what happened, and the way back. */
export function broken(error) {
  show("broken", () => {
    corner();
    text(page, "goal2 stopped", "bad", 14, 1);
    text(page, `${error.message}\n\nReload the page to start again.`, "wrap", 0, 7, COLS, 16);
    return [enter("Reload", () => location.reload())];
  });
}
addEventListener("unhandledrejection", event => broken(event.reason));      // a fault of the page itself: said, never a frozen screen
/** Run `work` while the current screen shows it is busy; a refusal goes to `refused`, anything else to the broken screen. */
export async function busy(work, refused = broken) {
  const at = drawn;
  page.inert = true;
  bindings = [];
  typing = null;
  try { return await work(); } catch (error) { if (drawn === at || !error.refusal) (error.refusal ? refused : broken)(error); }
}

// -- what the player prefers, kept in this browser ------------------------------------------------------------------
/** `replay`: S15's automatic action replay, on as in a new career (t156-042); `muted`: the match's sound (F9). */
export const settings = { replay: true, muted: false };
try { Object.assign(settings, JSON.parse(localStorage.getItem("goal2") ?? "{}")); } catch { /* a browser that keeps nothing: these are for this visit */ }
export function prefer(name, value) { settings[name] = value; try { localStorage.setItem("goal2", JSON.stringify(settings)); } catch { /* as above */ } }

// -- the browser's store: GOAL.DAT when the player gave it, the saved games and the saved goals ----------------------
let opened;
const database = () => opened ??= new Promise((resolve, reject) => {
  const opening = indexedDB.open("goal2", 3);
  opening.onupgradeneeded = () => { for (const name of ["files", "saves", "goals"]) if (!opening.result.objectStoreNames.contains(name)) opening.result.createObjectStore(name); };
  opening.onsuccess = () => resolve(opening.result);
  opening.onerror = () => reject(opening.error);
});
/** One call of an object store: `store("saves", "put", record, key)`. It rejects when the browser keeps nothing. */
export async function store(name, call, ...args) {
  const transaction = (await database()).transaction(name, call.startsWith("get") ? "readonly" : "readwrite"), asked = transaction.objectStore(name)[call](...args);
  return new Promise((resolve, reject) => { transaction.oncomplete = () => resolve(asked.result); transaction.onerror = transaction.onabort = () => reject(transaction.error); });
}
/** The saved games, newest first; none in a browser that keeps nothing. */
export const savedGames = async (name = "saves") => (await store(name, "getAll").catch(() => [])).sort((a, b) => b.saved.localeCompare(a.saved));
/** The time a game was saved, as goal2/ui/saves.py's `when`. */
export function when(saved) {
  const at = new Date(saved), now = new Date(), clock = [at.getHours(), at.getMinutes()].map(part => String(part).padStart(2, "0")).join(":");
  if (at.toDateString() === now.toDateString()) return `today ${clock}`;
  return `${at.getDate()} ${at.toLocaleString("en", { month: "short" })}${at.getFullYear() === now.getFullYear() ? "" : ` ${at.getFullYear()}`}`;
}
