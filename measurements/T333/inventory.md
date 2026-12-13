# T333 inventory: tests that reached the template career in the new window

Method: the template mode was removed first (`Window.start` template branch, `start_native`, `open_native_save`, S01's
template row, S04's browser/`new_career`), then every module importing `goal2.ui` (134) was run (`discovery.txt`: 98 passed,
36 non-zero, of which 2 are helper modules with no tests). Each failure is below with what became of its coverage.

| Module | Reached the template by | Outcome |
|---|---|---|
| test_native_friendly_t332, test_rollover_vendor_t330, test_ui_native_desk_play_t170bc, test_ui_native_desk_t170bb | `Window.start_native()` | renamed to `start()`; t170bb's control (no saves lists nothing) now lists the native save |
| test_ui_native_saves_t170az | `Window(open_native_save=True)` | `Window(target)` |
| test_ui_native_default_t329 | `window(native=False)` template row and control | replaced by "S01 asks for GOAL.DAT alone" and "a template in the offered folder is neither checked nor copied" |
| test_ui_native_new_career_t328 | template-mode control | replaced by a spy control proving the spy sees a template file opened |
| test_ui_foundation_t162, test_ui_title_music_t319 | S01's template row / manifest | stand-ins are GOAL.DAT alone |
| test_ui_start_t163 | S04 browser career, `reference()`, manifest | native journey (desk is `NativeDeskScreen`), the default-year test is t328's, manifest test rewritten |
| test_ui_desk_t164 | S04 browser career | native landing; the dataset-coincidence card age check dropped (it compared the template's ages) |
| test_team_card_panels_t198, test_country_header_render_t201, test_ui_grid_screens_t211b | `screen.browser` template card | `read_card(screen.native_world(n), n)`; byte-compare of `screen.worlds` replaces the state deep-copy |
| **test_ui_new_career_22_t316** | S04's template career has 22 places | **deleted**: native careers start with 20 places (owner, 2026-12-04; T328 deferred). Coverage that native lacks: the 22-place squad. Filed as an audit gap |
| ~19 modules using `kits.for_fixture` (S15/S17 pitch, bench, substitutions, cues) | template-model `prematch_kits` fallback | **kept**: `for_fixture` keeps its template fallback, so the template-model S15-S20 tests stand; native has not been shown to cover live pitch, bench and substitution. Follow-up issue |
| `goal2/ui/__main__.py` screenshots (t209, t210 slow) | template journey with the match day | rewritten native; the match day's pictures (S14-S20) leave the journey, a native match takes minutes |
