// [designed: owner, 2026-12-28, step 6] The match engine in Rust (diegoami/goal2rust, crates/goal2-kit) as WebAssembly, for
// goal2/game/rust_match.py's BrowserBackend: a match session opened from the season's handoff, one event at a time.
export async function loadKit(url) {
  const reply = await fetch(url);
  if (!reply.ok) throw new Error(`${url}: ${reply.status}`);
  const { instance } = await WebAssembly.instantiate(await reply.arrayBuffer(), {});
  const x = instance.exports;
  // a view made anew at each use: the module's memory moves when it grows
  const view = (ptr, len) => new Uint8Array(x.memory.buffer, ptr >>> 0, len >>> 0);
  const given = (data) => {
    const ptr = x.kit_alloc(data.length) >>> 0;
    view(ptr, data.length).set(data);
    return [ptr, data.length];
  };
  const out = () => view(x.kit_out_ptr(), x.kit_out_len()).slice();
  const reply_of = (status) => [status, out()];
  return {
    open: (request) => [x.kit_open(...given(request)) >>> 0, out()],
    next: (match) => reply_of(x.kit_next(match)),
    answer: (match, data) => reply_of(x.kit_answer(match, ...given(data))),
    pause: (match) => reply_of(x.kit_pause(match)),
    quick: (match) => reply_of(x.kit_quick(match)),
    over: (match) => reply_of(x.kit_over(match)),
    result: (match) => reply_of(x.kit_result(match)),
    regs: (match) => reply_of(x.kit_regs(match)),
    read: (match, at, n) => {
      const start = x.kit_memory(match) >>> 0;
      if (!start || at + n > (x.kit_memory_len(match) >>> 0)) throw new Error(`no memory of match ${match} at ${at}+${n}`);
      return view(start + at, n).slice();
    },
    close: (match) => x.kit_close(match),
  };
}
