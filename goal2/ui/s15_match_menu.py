"""S15 Match menu: before kick-off, at half time, before extra time and at full time.

[designed: owner, 2026-11-03, #526, #523; docs/design/ui-2026-11 S15 and its mockup s15-match-menu.html; T167, #541]
[confirmed: T156-R1 steps 42, 47-49, 68-73, 193-198, 264; t156-042-match-menu.png, t156-193-fulltime-menu.png; E031
C36, C37]

- **Shows** the score, the kind of match, the location (the home side's country, `DesktopModel.home`, #562;
  t156-042 "location: Norway"), the time (before kick-off, HALF TIME, EXTRA TIME, FULL TIME), and both sides'
  formations and elevens, the home side on the left, each name in its side's kit (#583).
- **The actions**, *play* highlighted first as in the original (step 42): each side's team tactics and players,
  tournament (S12), match stats (S20), and **play** (before and during) or **exit** (after the final whistle).
  *play* names what follows: "choose your captain, then kick-off" before the match, "second half" at half time,
  "extra time" before it [designed: #523].
- **Arrows** follow the visible menu rows and country columns: Up/Down keeps the selected country,
  initially the managed side; Left/Right selects the corresponding column on tactics/players rows
  [confirmed: T156-R1 steps69-73; owner playtest #596].
- **Your side** before kick-off: team tactics opens S10 (also **T**), players opens S08 (also **Space**), and what they
  change is the model's, before the engine is asked. At a break of the match (half time, before extra time, a
  substitution opportunity: phase "stop", after S18's key, T156-R1 step 68) *players* opens the bench, S19, in *make
  substitutions now* mode, and *play* sends the bench's answer [designed: T180, #574].
  [designed: owner #610] Managed team tactics remain editable during pauses and breaks, with the original
  confirming each change while stopped. After the final whistle, players and tactics are read only. The
  other side's are read only (E031 C36: "view only").
- **Ins** turns the automatic action replay on or off; the label names what Ins would do next, as the original's (E031 C37,
  t156-042: "Hit INS to turn automatic action replay OFF" on a new career, so the flag starts on). While it is on a watched goal
  asks *action replay?*; while it is off there is no question and no replay (0791:0C65) [T377]. The flag is stored in the data
  folder (`settings.json`, `action_replay`) [designed: T167]; the questions and the replay are T181's.
- **The watch question** [confirmed: F030 at 1bd066ca, `0791:E80D`]: where the original asks *Do you want to watch
  this match?* (`match_day.asks_watch`), the menu asks it before kick-off with **Y**/**N**; it has no timeout. N plays
  a quick result: S17 with R pressed (owner decision 3).
"""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.game.match_board import minutes_left
from goal2.ui import panels
from goal2.ui.kits import for_fixture
from goal2.ui.panel_parts import FootNote, MatchBand, PanelOption, PanelPage
from goal2.ui.pitch import HOME
from goal2.ui.screen import Clickable, Screen

NOTE_ROW = 25
INJURED_INK = 4   # [designed: T412] red, as on the bench: no line has it
TIMES = {"before": "before kick-off", "half": "HALF TIME", "extra": "EXTRA TIME", "full": "FULL TIME",
         "stop": "SUBSTITUTION OPPORTUNITY", "pause": "PAUSED"}
NEXT = {"before": "next: choose your captain, then kick-off", "half": "next: second half", "extra": "next: extra time",
        "stop": "next: play on", "pause": "resume the match"}
DURING = "These tactics and players are view only."
WATCH = "Do you want to watch this match? (Y/N)"   # [confirmed: E031 C35, "Do you want to watch this match ?"]


class Elevens:
    """Both elevens on the menu's sheet, the home side at the left: the name in its box, the formation, and each player with his position's letter in his line's
    colour. [confirmed: 0791:A75D `draw_match_lineups`]"""

    def __init__(self, page):
        self.page, self.sides = page, []
        (name_row, names), (row, formations), (first, elevens) = panels.MENU_NAMES, panels.MENU_FORMATIONS, panels.MENU_ELEVENS
        for name, formation, eleven in zip(names, formations, elevens):
            self.sides.append(SimpleNamespace(
                name=page.write(name_row, name, 15), at=(name_row, name), formation=page.write(row, formation - 6, 7, right=True),
                rows=[(page.write(first + i, eleven, panels.MENU_NAME_COLS), page.write(first + i, eleven + panels.MENU_CODE, 1)) for i in range(11)]))

    def show(self, side, country, ink, formation, players):
        """`players`: (letter, line, name, injured) of each of the eleven."""
        parts = self.sides[side]
        parts.name.setText(country, ink)
        self.page.lead(*parts.at, 15, country)
        parts.formation.setText(formation)
        for i, (name, code) in enumerate(parts.rows):
            letter, line, words, injured = players[i] if i < len(players) else ("", None, "", False)
            tone = panels.LINE_INK.get(line, 7)
            name.setText(words, INJURED_INK if injured else tone)
            code.setText(letter, tone)

    def texts(self, side):
        return [(code.text(), name.text()) for name, code in self.sides[side].rows]


class MenuScreen(Screen):
    GRID = True   # [designed: owner, #667; T213]
    escape_text = "select Play / Exit"
    shows_title_bar = False   # [designed: #673, #674, T256]

    def __init__(self, window, day, phase, score=(0, 0)):
        self.escape_text = ("resume match" if phase in ("pause", "half", "stop", "extra") else
                            "exit" if phase == "full" else "select Play / Exit")
        super().__init__(window)
        self.day, self.phase = day, phase
        model, fixture = day.model, day.fixture
        self.model = model
        names = model.goaldat.country_names
        sides = (fixture.side_a, fixture.side_b)
        self.home_country, self.away_country = sides[HOME], sides[1 - HOME]
        own = model.state.managed_country
        self.menu_country = own if own in sides else self.home_country   # [T401] neither side is yours in a watched computer match
        self.country_options, self.answers = {}, []
        self.title = f"match menu · {names[self.home_country]} v {names[self.away_country]}"
        self.name_label.setText(self.title)
        # [designed: owner, 2026-12-26, #1241; T420; confirmed: 0791:A75D, 0791:ED8A, t156-042-match-menu.png] The original's page: the band, both elevens, and
        # the choices in their boxes.
        page = self.area = PanelPage(panels.match_menu(), "matchBody")
        self.body_layout.addWidget(page, 1)
        self.band = MatchBand(page, [names[side] for side in sides], for_fixture(model, fixture), day.kind_name)
        self.score, self.situation = score, ""
        self._show_band(TIMES[phase])
        row, col = panels.MENU_LOCATION
        self.location = page.write(row, col, 15, 14)
        host = names[model.home(fixture)]
        self.location.setText(host, panels.country_ink(model.home(fixture), model.home(fixture) == own))
        page.lead(row, col, 15, host)
        self.elevens = Elevens(page)
        self._accepted_projection = None
        self.lineups, self.lineup_words = {}, {}
        for country in (self.home_country, self.away_country):
            self._lineup(country)

        def option(text, handler, place, *, key=None, enter, of=""):
            item = self.add_option(text, handler, enter=enter, make=PanelOption, pad=1)
            item.setAccessibleName(f"{of} {text}".strip())
            if key is not None:                       # the key bar already labels T and Space
                self.bind((key,), enter.lower(), lambda: self.activate(item))
            top, col, cols = place
            page.put(item, col, top, cols, 3)
            return item

        for country, tactics_at, players_at in zip((self.home_country, self.away_country), panels.MENU_TACTICS, panels.MENU_PLAYERS):
            mine = country == own
            only = "" if mine and phase != "full" else " (view only)"
            self.country_options[country] = (
                option("team tactics", lambda c=country: self.tactics(c), tactics_at, key=Qt.Key.Key_T if mine else None, enter="Team tactics" + only, of=names[country]),
                option("players", lambda c=country: self.players(c), players_at, key=Qt.Key.Key_Space if mine else None, enter="Players" + only, of=names[country]))
        tournament = option("tournament", self.tournament, panels.MENU_TOURNAMENT, enter="Tournament")
        stats = option("match stats", self.stats, panels.MENU_STATISTICS, enter="Match stats")
        self.play = option("exit", day.exit, panels.MENU_PLAY, enter="Exit") if phase == "full" else option("play", self.press_play, panels.MENU_PLAY, enter="Play")
        self.shared_options = (tournament, stats, self.play)
        # [confirmed: T156-R1 69-73; T184] Vertical keys follow visible rows. The two
        # country columns are horizontal alternatives, not extra vertical entries.
        for binding in self.bindings:
            if binding.keys == (Qt.Key.Key_Up,):
                binding.handler = lambda: self.move_row(-1)
            elif binding.keys == (Qt.Key.Key_Down,):
                binding.handler = lambda: self.move_row(1)
        self.bind((Qt.Key.Key_Left,), "", lambda: self.select_country(self.home_country),
                  captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.select_country(self.away_country),
                  captions=("→",), shown=False)
        self.bind((), "country", None, captions=("←", "→"))
        self.note = FootNote(page, NOTE_ROW, 90)
        self.say(None)
        self.replay_label = page.write(*panels.MENU_REPLAYS, 3)
        self.bind((Qt.Key.Key_Insert,), "action replay on/off", self.toggle_replay)
        self.watch_bindings = []
        self.highlight(self.options.index(self.play))
        self._show_replay()
        if phase == "before" and day.watch is None and day.asks_watch(model, fixture):
            self.wait_for(WATCH, "Y: watch on the pitch · N: quick result (same as R during play)")
            self.bind((Qt.Key.Key_Y,), "watch", lambda: self.answer_watch(True))
            self.bind((Qt.Key.Key_N,), "quick result", lambda: self.answer_watch(False))

    def wait_for(self, headline, detail=""):
        """The question whether to watch stands over the choices, as the original's; its two boxes take a click. [confirmed: 0791:E80D `ask_watch_match`]"""
        super().wait_for(headline, detail)
        self.wait_box.hide()
        asked = headline is not None
        self.say(detail or None)
        self.area.show_sheet(panels.match_menu("watch" if asked else "play"))
        for option in self.options:
            option.setVisible(not asked)
        if asked and not self.answers:
            for (row, col, cols), answer in ((panels.MENU_YES, True), (panels.MENU_NO, False)):
                box = Clickable("panelStripRow")
                box.clicked.connect(lambda answer=answer: self.answer_watch(answer))
                self.area.put(box, col, row, cols, 3)
                self.answers.append(box)
        for box in self.answers:
            box.setVisible(asked)

    def _lineup(self, country):
        """A side's formation and eleven: yours from the model's eleven, the other from its record (F008, F024)."""
        from goal2.game.country_card import card as country_card
        from goal2.game.player_card import card
        state, model = self.model.state, self.model
        info = country_card(state, country, model.goaldat)
        bench = self.day.bench if country == state.managed_country and self.phase != "before" else None
        if country == state.managed_country:
            eleven = list(bench.eleven if bench is not None else state.starting_eleven or state.managed_squad[:11])
            formation = self._formation([bench.position(w) if bench is not None else state.players[w][6] for w in eleven])
        else:
            eleven, formation = info["players"][:11], info["formation"]
        self._show_eleven(country, formation, eleven, bench, lambda word: card(state, word, model.goaldat, in_match=True))   # [T380]

    def _formation(self, positions):
        from goal2.game import roles
        _, lines = roles.tables(self.model.state)
        return "-".join(str(sum(1 for p in positions if p < 14 and lines[p] == line)) for line in (1, 2, 3))

    def _show_eleven(self, country, formation, eleven, bench, card):
        cards = [bench.card(word) if bench is not None else card(word) for word in eleven]
        injured = [bench is not None and word in bench.injured for word in eleven]
        self.elevens.show(int(country != self.home_country), self.model.goaldat.country_names[country],
                          panels.country_ink(country, country == self.model.state.managed_country), formation,
                          [(c["role"], c["line"], c["full_name"], hurt) for c, hurt in zip(cards, injured)])
        if bench is not None:
            self._accepted_projection = self._lineup_signature(bench)
        self.lineup_words[country] = list(eleven)
        self.lineups[country] = (formation, [(c["role"], c["full_name"] + (" · INJURED" if hurt else "")) for c, hurt in zip(cards, injured)])

    @staticmethod
    def _lineup_signature(bench):
        # Only these accepted fields affect these role/name/injury rows.
        # Request/tactics acknowledgements still refresh the status below.
        return (tuple(bench.eleven),tuple(bench.position(w) for w in bench.eleven),
                frozenset(w for w in bench.injured if w in bench.eleven))

    def refresh_accepted(self):
        """[designed: T203] Current accepted XI/cue after a stopped acknowledgement."""
        bench = self.day.bench
        if bench is None or self.phase == "before":
            return
        if self._lineup_signature(bench) != self._accepted_projection:
            self._show_eleven(self.model.state.managed_country, self._formation([bench.position(w) for w in bench.eleven]), bench.eleven, bench, None)
        self._show_band(TIMES[self.phase] if self.phase != "stop" or bench.opportunity_visible else "MATCH STOPPED")

    def _show_band(self, situation):
        """The goals, the last lines of the commentary under which the band says why the match waits, and the minutes left. Before the kick-off it says nothing."""
        recent, left = self.day.moment(self.phase) if self.phase != "before" and hasattr(self.day, "moment") else ((), None)
        recent, self.situation = [tuple(line) for line in recent], situation
        if self.phase != "before" and not any(situation in line for line, _ in recent):
            recent.append((f"---- {situation} ----", None))
        self.band.show(self.score, recent, minutes_left(self.phase) if left is None else left)

    def highlight(self, index):
        super().highlight(index)
        option = self.highlighted()
        for country, pair in getattr(self, 'country_options', {}).items():
            if option in pair:
                self.menu_country = country
                break

    def move_row(self, step):
        rows = (*self.country_options[self.menu_country], *self.shared_options)
        index = rows.index(self.highlighted())
        target = rows[max(0, min(index + step, len(rows) - 1))]
        self.highlight(self.options.index(target))

    def select_country(self, country):
        """←→: the same row in the other side's column; from a shared row (play, tournament, match stats) that side's
        team tactics. [owner playtest, 2026-12-03, #1056; designed: T300] Only the mouse reached a column from there."""
        current = self.highlighted()
        pair = self.country_options[self.menu_country]
        if current in pair:
            target = self.country_options[country][pair.index(current)]
        elif country in self.country_options:
            target = self.country_options[country][0]
        else:
            return
        self.highlight(self.options.index(target))

    def restore_navigation(self, previous):
        """Keep row/country when a changed pre-match lineup rebuilds the menu (T184)."""
        previous_rows = (*previous.country_options[previous.menu_country], *previous.shared_options)
        row = previous_rows.index(previous.highlighted())
        self.menu_country = previous.menu_country
        rows = (*self.country_options[self.menu_country], *self.shared_options)
        self.highlight(self.options.index(rows[row]))

    def say(self, text):
        """What the menu answers; else what *play* leads to [designed: #523]."""
        self.note.setText(text or NEXT.get(self.phase, "").capitalize())

    def _show_replay(self):
        on = self.day.replay_auto
        # [confirmed: t156-042-match-menu.png; E031 C37] the original's line names what Ins would do next [T377]
        self.replay_label.setText("OFF" if on else "ON")

    def toggle_replay(self):
        self.day.set_replay_auto(not self.day.replay_auto)
        self._show_replay()

    def answer_watch(self, watch):
        self.day.watch = bool(watch)
        self.wait_for(None)
        self.bindings = [b for b in self.bindings if b.keys not in ((Qt.Key.Key_Y,), (Qt.Key.Key_N,))]
        self._refresh_bar()
        self.say("You watch this match." if watch else "A quick result: the pitch shows HANG ON A TICK.")

    def escape(self):
        # [confirmed: original 0791:ED8A; measurements/610-live-team-tactics/original-esc-v1]
        # Active-menu Esc resumes through the same XI validation as Play.
        if self.phase in ("pause", "half", "stop", "extra"):
            return self.press_play()
        if self.phase == "full":   # [T401; confirmed: opengoal2 98663526, 0791:ED8A] Esc leaves every menu of a begun match
            return self.day.exit()
        self.highlight(self.options.index(self.play))
        self.say("Choose Play or press Enter to continue. The match stays stopped until you choose Play.")

    def press_play(self):
        if self.phase == "before" and self.day.watch is None and self.day.asks_watch(self.model, self.day.fixture):
            self.say("Answer the question first: Y to watch, N for a quick result.")
            return None
        return self.day.play(self)

    # The actions.
    def during(self):
        return self.phase != "before"

    def tactics(self, country):
        window, model = self.window_, self.model
        if country == model.state.managed_country and not self.during():
            if getattr(model, 'held_prematch', False):
                return self.day.open_team_tactics()
            from goal2.ui.s10_team_tactics import open_team_tactics
            return open_team_tactics(window, model, back="match menu")
        if country == model.state.managed_country and self.day.bench is not None and self.phase != "full":
            return self.day.open_team_tactics()
        from goal2.ui.s07_team_info import CountryTacticsScreen
        if country == model.state.managed_country:
            self.say(DURING)
        return window.push(CountryTacticsScreen(window, model, country))

    def players(self, country):
        window, model = self.window_, self.model
        if country == model.state.managed_country and not self.during():
            from goal2.ui.s08_squad import open_squad
            return open_squad(window, model, back="match menu")
        if country == model.state.managed_country and self.day.bench is not None:
            return self.day.open_bench()   # S19 at a break [designed: T180]
        from goal2.ui.s07_team_info import TeamPlayersScreen
        if country == model.state.managed_country:
            self.say(DURING)
            country = None
        return window.push(TeamPlayersScreen(window, model, model.goaldat.country_names[
            model.state.managed_country if country is None else country], country=country))

    def tournament(self):
        if getattr(self.model, 'held_prematch', False):
            return self.day.open_tournament()
        from goal2.ui.s12_tournament import TournamentScreen
        return self.window_.push(TournamentScreen(self.window_, self.model))

    def stats(self):
        return self.day.show_stats(self)

    def shown(self):
        """Back from S08 or S10 before kick-off: the elevens again (a swap may have changed yours)."""
        if self.phase == "before":
            self.day.refresh_menu(self)
        else:
            self.refresh_accepted()


class SavedGoalMenu(Screen):
    """[designed: T181; confirmed: t156-246-goal-replay-menu] S15 before a saved goal's S17 replay.

    The saved lineup display is frozen at kick-off. Live tactics, players and tournament actions are absent:
    this recording has no career or engine to change [designed: T181, #575].
    """
    GRID = True   # [designed: owner, #667; T213]
    title = 'match menu · saved goal'
    shows_title_bar = False   # [designed: #673, #674, T256]

    def __init__(self, window, model, record):
        super().__init__(window)
        self.record = record
        data = record['data']
        from goal2.ui.kits import Kits
        kits = Kits(tuple(data['kits']['shirt']), tuple(data['kits']['keeper']))
        page = self.area = PanelPage(panels.match_menu("saved"), "savedGoalBody")
        self.body_layout.addWidget(page, 1)
        self.band = MatchBand(page, data["countries"], kits, data["kind"])
        self.band.show(data["score"], [("saved goal", None), (f"{data['scorer']} {data['minute']}′", None)])
        self.elevens = Elevens(page)
        for side, team in enumerate((HOME, 1 - HOME)):
            formation, eleven = data.get("menu", {}).get(str(team), ["", []])
            self.elevens.show(side, data["countries"][team], kits.shirt[team], formation, [(role, None, name, False) for role, name in eleven])
        self.play = self.add_option("play", lambda: self.play_goal(window, model), enter="Play", make=PanelOption, pad=1)
        self.leave = self.add_option("exit", window.pop, enter="Exit", make=PanelOption, pad=1)
        for option, (top, col, cols) in ((self.play, panels.MENU_TOURNAMENT), (self.leave, panels.MENU_STATISTICS)):
            page.put(option, col, top, cols, 3)
        FootNote(page, NOTE_ROW, 90).setText("Saved goal: play the recording, or Esc back to the list.")
        self.highlight(0)

    def play_goal(self, window, model):
        from goal2.ui.replays import play_saved
        return play_saved(window, model, self.record)
