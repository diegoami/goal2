"""[designed: T396] What the match board (S20) shows, for the window and for the web app; moved unchanged out of goal2/ui/s20_board.py
and goal2/ui/native_review.py, which need the window's library."""
from goal2.engine.original_match.image import Image

# The design's nine counters, in the original board's order. [confirmed: the kit's STAT_NAMES; s20-board.html]
COUNTERS = (("corners", "corners"), ("free_kicks", "free kicks"), ("penalties", "penalties"), ("shots", "shots"),
            ("on_target", "on target"), ("saves", "saves"), ("fouls", "fouls"), ("bookings", "bookings"),
            ("red_cards", "red cards"))
EVENT_COUNTERS = {"bookings": "booking", "red_cards": "sending_off"}   # counted from the events at half time
BAR_CELLS = 24   # [confirmed: 0791:006C] the bar's cells


def minutes_left(phase, minute=None):
    """The big clock at a stop whose match says nothing of it: 45 at half time, 15 at that of extra time, 0 at the end and before extra time (T435, #1273).
    [confirmed: t156-119-halftime-board.png, t156-270-quick-halftime.png, m244-extra-time-halftime.png, m244-extra-time-menu.png, t156-192-fulltime-board.png;
    opengoal2 98663526, `first_half` 0791:998C, `play_first_extra_time_half` 0791:9B0C] In play it runs down from 91, in extra time from 31;
    None where no minute is known."""
    if phase == "full":
        return 0
    if phase in ("half", "extra"):                              # both stops of extra time are "extra" to the apps (T439, #1286): at 90 and at 105
        return 15 if (minute or 0) >= 100 else 45 if phase == "half" else 0
    return None if minute is None else max(0, (121 if minute > 90 else 91) - minute)


def player_line(state, word):
    """The line a player stands in, which gives his name its colour, or None where the state does not say. [confirmed: 0791:1289 `player_name_colour`]"""
    from goal2.game import roles
    try:
        return roles.role(state, state.players[word][6])[1]
    except (AttributeError, IndexError, KeyError, TypeError):
        return None                                            # a saved summary has the names alone


def recent_lines(events):
    """[T419] The last lines of the commentary, [words, the side each is about]: the original's pages have them in the band over a match."""
    return [[e["data"].get("text", ""), e["data"].get("team")] for e in events if e["kind"] == "commentary"][-3:]


def clock(controller, phase):
    """[T435, #1273] The minutes left at a stop of a watched match: the shown sample's, but after R no sample is drawn any more and its number is old, and at
    the end of a half the last sample still has a minute to go: 46 where the original's board has 45 (T439, #1283)."""
    frame, events = getattr(controller.display, "frame", None) or {}, controller.shown()
    if "remaining" in frame and not controller.quick and phase not in ("half", "extra", "full"):
        return frame["remaining"]
    return minutes_left(phase, events[-1]["minute"] if events else None)


def moment(controller, phase):
    """[T420] What the band over a match says while it waits: the last lines of the commentary, and the minutes left."""
    return recent_lines(controller.shown()), clock(controller, phase)


def summary_bar(first, second):
    """[confirmed: 0791:006C, T123's port] The cells of team 1's colour among the bar's 24 (the rest are team 0's), from the
    statistic's two words: LOW16(second * 24) // the wrapped 16-bit sum (XOR DX,DX discards the product's high word);
    None when the sum wraps to 0, where the original writes nothing."""
    total = (first + second) & 0xFFFF
    if total == 0:
        return None
    return ((second * BAR_CELLS) & 0xFFFF) // total


def board(events, phase, quick, *, final_board=None, stop_board=None):
    """The board's data from the events shown (dicts with kind, minute, score, data): {'score' [team 0, team 1],
    'half_time' (or None), 'scorers' [[(name, minute)] per team], 'counters' {name: [t0, t1] or None},
    'bars' [[t0, t1], [t0, t1]] or None, 'man_of_the_match' (word or None), 'quick'}.
    A verified retained full-time board takes precedence over the displayed events' totals."""
    score = list(events[-1]["score"]) if events else [0, 0]
    half = next((list(e["score"]) for e in events if e["kind"] == "half_time"), None)
    scorers = [[], []]
    for e in events:
        # [confirmed: the kit's Match._flush] a goal taken back is a `goal` event with no scorer row (player 0)
        if e["kind"] == "goal" and e["data"].get("player"):
            scorers[e["data"]["team"]].append((e["data"].get("player"), e["minute"]))
    full = None
    if phase == "full":
        full = final_board if final_board is not None else next(
            (e["data"] for e in events if e["kind"] == "full_time"), None
        )
    elif stop_board is not None:
        # [T379] a stop's board: the counters and bars as the stopped match holds them; no man of the match yet
        full = {"statistics": stop_board["statistics"], "bars": stop_board["bars"], "man_of_the_match": None}
    counters = {}
    for key, _ in COUNTERS:
        if full is not None:
            counters[key] = list(full["statistics"][key])
        elif key in EVENT_COUNTERS:
            counters[key] = [sum(1 for e in events if e["kind"] == EVENT_COUNTERS[key] and e["data"].get("team") == t)
                             for t in (0, 1)]
        else:
            counters[key] = None
    if full is not None:
        score = list(full["final_score"]) if phase == "full" else score
    return {"score": score, "half_time": half, "recent": recent_lines(events), "scorers": scorers, "counters": counters,
            "bars": [list(b) for b in full["bars"]] if full is not None else None,
            # [confirmed: t156-310-quick-fulltime.png; finding F014 (A-MATCH-6): a quick result names no man of the match]
            "man_of_the_match": full["man_of_the_match"] if full is not None and not quick else None, "quick": quick}


def stopped_board(mem):
    """[T379; confirmed: the vendored `Match._board` (STATS DS:7B7E, ten bytes a side in STAT_NAMES order; BARS DS:80F2,
    DS:80F6), 0791:0106 draw_match_summary, t156-119-halftime-board.png] The board's counters and bars as a stopped match's
    memory holds them: what the original's half-time board draws."""
    from goal2.engine.original_match.match import BARS, STATS, STAT_NAMES

    image = Image.from_memory_component(mem)
    stats = [image.rd(STATS + k, 1) for k in range(20)]
    return {"statistics": {name: [stats[k], stats[10 + k]] for k, name in enumerate(STAT_NAMES)},
            "bars": [[image.rd(at), image.rd(at + 2)] for at in BARS]}
