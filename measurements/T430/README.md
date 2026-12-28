# T430: a round in Chromium, Rust and Python

[measured: 2026-12-28, headless Chromium in a cloud container] `GOAL2_SLOW=1 python3 -m unittest -v goal2.tests.test_rust_match_t430`
(`web_engine_t430.cjs`): one round of a new career saved by the page's own requests, the captain's default, every sample asked for four at a
time, every stop played on, then once more with `goal2_kit.wasm` removed. Every reply and the number of samples equal.

| Engine | The match, kick-off to its end |
|---|---|
| Rust (`goal2_kit.wasm`) | 20.6 s |
| Python (Pyodide, with the compiled part) | 138.3 s |

The time includes the page's round trips to its worker, four samples each.
