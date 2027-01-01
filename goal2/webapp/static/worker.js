// [designed: T393, #1130] The page's Web Worker: Python (Pyodide) with goal2's own files, and host.py answering the page's requests in turn.
import { loadPyodide } from "./pyodide/pyodide.mjs";
import { loadKit } from "./kit.js";

const FOLDER = "/goal2";
const OPPONENT_ARM = null; // Set only by the local opponent proof build.
let host;
// [designed: owner, 2026-12-28, T438] what the loading screen says while the player waits
const doing = step => postMessage({ progress: step });

async function open() {
  doing("1/3 loading Python and the game (longest on a first visit)");
  // [designed: step 6] without the Rust engine the matches run in Python, as before
  if (OPPONENT_ARM && !["127.0.0.1", "localhost", "[::1]"].includes(self.location.hostname)) {
    throw new Error("The opponent proof build requires a loopback address.");
  }
  const kit = OPPONENT_ARM ? null : loadKit("goal2_kit.wasm").catch((error) => console.warn("Rust match engine:", error.message));
  const [python, files] = await Promise.all([loadPyodide({ indexURL: "./pyodide/" }), bytes("goal2.zip")]);
  self.goal2Kit = await kit;
  doing("2/3 unpacking the game");
  python.unpackArchive(files, "zip", { extractDir: FOLDER });
  python.FS.mkdirTree("/data");
  host = python.runPython(`import sys\nsys.path.insert(0, "${FOLDER}")\nfrom goal2.webapp.host import Host\nHost("/data", ${OPPONENT_ARM ? JSON.stringify(OPPONENT_ARM) : "None"})`);
  return python;
}

async function bytes(url) {
  const reply = await fetch(url);
  if (!reply.ok) throw new Error(`${url}: ${reply.status}`);
  return reply.arrayBuffer();
}

const ready = open();
let queue = ready;
onmessage = ({ data: { id, name, args, file } }) => {
  queue = queue.catch(() => {}).then(async () => {
    try {
      const python = await ready;
      if (name === "load") doing("3/3 starting the game");
      if (file) python.FS.writeFile(`/data/${name === "load" ? "GOAL.DAT" : "save.g2game"}`, new Uint8Array(file));
      const answer = JSON.parse(host.request(name, JSON.stringify(args ?? {})));
      if (answer.file) {                // a saved game: its bytes go to the page, which keeps them
        answer.bytes = python.FS.readFile(answer.file).buffer;
        python.FS.unlink(answer.file);
        answer.file = answer.file.split("/").pop();
      }
      postMessage({ id, answer }, answer.bytes ? [answer.bytes] : []);
    } catch (error) {
      postMessage({ id, failure: String(error.message ?? error) });
    }
  });
};
