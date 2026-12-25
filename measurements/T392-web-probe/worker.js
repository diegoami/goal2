import { loadPyodide } from "./pyodide/pyodide.mjs";
const t0 = performance.now(), say = m => postMessage(m), s = () => ((performance.now() - t0) / 1000).toFixed(2);
try {
  const py = await loadPyodide({ indexURL: "./pyodide/" }); say("pyodide loaded " + s());
  const [zip, dat, probe] = await Promise.all(["goal2.zip", "GOAL.DAT", "probe.py"].map(async u => (await fetch(u)).arrayBuffer()));
  py.unpackArchive(zip, "zip", { extractDir: "/app" }); py.FS.writeFile("/app/probe.py", new Uint8Array(probe));
  py.globals.set("dat", py.toPy(new Uint8Array(dat))); py.globals.set("say", say); say("files ready " + s());
  await py.runPythonAsync("import sys; sys.path.insert(0,'/app')\nimport probe\nprobe.run(bytes(dat), lambda t: say(t))");
  say("wasm memory MB " + (py._module.HEAPU8.length / 1048576).toFixed(0)); say("DONE " + s());
} catch (e) { say("ERROR " + e); say("DONE"); }
