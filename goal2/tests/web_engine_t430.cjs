// [designed: T430] One round of a saved career through the page's own Web Worker, every sample and every stop, as the match screen
// asks for them. Prints which engine played, the seconds of the match, a digest of every reply and the replies' count.
//   node web_engine_t430.cjs URL GOAL.DAT SAVE
const { chromium } = require("playwright");
const fs = require("fs");

(async () => {
  const [url, goalDat, save] = process.argv.slice(2);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(String(error)));
    await page.goto(url);
    const seen = await page.evaluate(async ([goal, career]) => {
      const worker = new Worker("worker.js", { type: "module" });
      let number = 0;
      const waiting = new Map();
      worker.onmessage = ({ data }) => {
        if (data.progress) return;                  // T438: the loading screen's steps, no answer
        const [done, fail] = waiting.get(data.id);
        waiting.delete(data.id);
        if (data.failure) fail(new Error(data.failure));
        else done(data.answer);
      };
      const replies = [];
      const ask = (name, args = {}, file) => new Promise((done, fail) => {
        number += 1;
        waiting.set(number, [done, fail]);
        worker.postMessage({ id: number, name, args, file: file && new Uint8Array(file).buffer });
      });
      const step = async (name, args) => {
        const answer = await ask(name, args);
        replies.push([name, args ?? {}, answer]);
        if (answer.error) throw new Error(`${name}: ${answer.error}`);
        return answer;
      };
      const loaded = await ask("load", {}, goal);
      await ask("open", {}, career);
      await step("round");
      const started = performance.now();
      await step("kick_off", { captain: null });
      let frames = 0, stops = [];
      for (;;) {
        const answer = await step("play", { count: 4 });
        frames += (answer.frames ?? []).length;
        if ("over" in answer) break;
        if ("stop" in answer) {
          const context = answer.stop.context;
          stops.push(context);
          const action = { set_piece: "taker", substitution_opportunity: "pass" }[context] ?? "play";
          await step("answer", { decision: answer.stop.decision, action });
        }
      }
      const seconds = (performance.now() - started) / 1000;
      await step("finish");
      await step("desk");
      const text = new TextEncoder().encode(JSON.stringify(replies));
      const digest = [...new Uint8Array(await crypto.subtle.digest("SHA-256", text))].map((b) => b.toString(16).padStart(2, "0")).join("");
      return { engine: loaded.engine, seconds, frames, stops, replies: replies.length, digest };
    }, [[...fs.readFileSync(goalDat)], [...fs.readFileSync(save)]]);
    console.log(JSON.stringify({ ...seen, errors }));
  } finally {
    await browser.close();
  }
})().catch((error) => { console.log(JSON.stringify({ failure: String(error.stack ?? error) })); });
