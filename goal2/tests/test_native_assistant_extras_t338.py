"""[designed: owner, 2026-12-13, #1103; T338] The assistant's two extra places on a native 22-place career.

The claims this protects [designed: owner, 2026-11-18, #777; docs/extended-squads.md "The original assistant"]:
- the original's recommended twenty stays authoritative; on a 22-place career the same request also fills the two extra
  places from the pool the new twenty leaves: outfield players who are available, outside the twenty, different lines where
  the candidates allow, scored by the original's own strength call (`1771:377E`, `balanced_extras`);
- the places are published with the twenty, checked against the new state, kept in the `.g2game`, and a choice the player
  made before is replaced wholesale (the Python route's behaviour);
- a twenty-place career asks and gets nothing more than before (no `extra_squad` in its selection, no places).
"""
import unittest

from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, eligibility, native_extended, native_season_save
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import test_native_assistant_job_t183i as _job


class Extras(_job.JobTests):
    # `JobTests`' own tests are t183i's: only its helpers (opening, start, until, finish) are borrowed.
    locals().update({name: None for name in dir(_job.JobTests) if name.startswith('test_')})

    def ask(self, owner):
        job = self.start(owner)
        kind, result = self.finish(job)
        return kind, result

    def lines(self, state, words):
        from goal2.core.views import pool
        image = Image.from_state(state, engine_tables.load())
        rows = {row['player']: row for row in pool(image)['rows'] if row['player']}
        return [rows[word]['line'] for word in words]

    def test_a_twenty_two_place_career_gets_two_balanced_outfield_extras_with_its_twenty(self):
        initial, driver = self.opening()
        owner = NativeSaveOwner(SeasonCampaign.new_career(initial))
        campaign = owner.campaign
        self.assertEqual(campaign.extra_squad, (None, None))
        kind, result = self.ask(owner)
        self.assertEqual(kind, 'committed', result)
        extras = result['selection']['extra_squad']
        self.assertEqual(campaign.extra_squad, tuple(extras))
        self.assertTrue(all(word is not None for word in extras), 'both places filled')
        state = campaign.state
        core, made = native_extended.words(state)
        self.assertEqual(len(set(extras)), 2)
        self.assertFalse(set(extras) & set(core), 'outside the new twenty')
        self.assertTrue(set(extras) <= set(made), 'in the pool the new twenty leaves')
        players = Image.from_state(state, engine_tables.load()).players()
        self.assertFalse([w for w in extras if eligibility.reasons(players[w])], 'available')
        lines = self.lines(state, extras)
        self.assertNotIn('goalkeeper', lines, 'outfield players (balanced_extras excludes keepers)')
        self.assertEqual(len(set(lines)), 2, 'two different lines when the candidates allow')
        native_extended.validate(22, campaign.extra_squad, state)

    def test_the_places_ride_in_the_save_with_the_twenty(self):
        initial, driver = self.opening()
        owner = NativeSaveOwner(SeasonCampaign.new_career(initial))
        kind, result = self.ask(owner)
        self.assertEqual(kind, 'committed', result)
        back = native_season_save.decode(native_season_save.encode(owner.campaign))
        self.assertEqual((back.squad_capacity, back.extra_squad), (22, owner.campaign.extra_squad))
        self.assertEqual(back.state, owner.campaign.state)

    def test_a_choice_the_player_made_before_is_replaced_wholesale(self):
        initial, driver = self.opening()
        owner = NativeSaveOwner(SeasonCampaign.new_career(initial))
        campaign = owner.campaign
        _, pool = native_extended.words(campaign.state)
        players = Image.from_state(campaign.state, engine_tables.load()).players()
        mine = [w for w in pool if not eligibility.reasons(players[w])][-2:]
        campaign.fill_extra(0, mine[0])
        campaign.fill_extra(1, mine[1])
        kind, result = self.ask(owner)
        self.assertEqual(kind, 'committed', result)
        self.assertEqual(campaign.extra_squad, tuple(result['selection']['extra_squad']))

    def test_a_twenty_place_career_asks_and_gets_nothing_more_than_before(self):
        initial, driver = self.opening()
        owner = NativeSaveOwner(SeasonCampaign(initial))
        kind, result = self.ask(owner)
        self.assertEqual(kind, 'committed', result)
        self.assertNotIn('extra_squad', result['selection'])
        self.assertEqual((owner.campaign.squad_capacity, owner.campaign.extra_squad), (20, ()))


class Screen(_job.JobTests):
    locals().update({name: None for name in dir(_job.JobTests) if name.startswith('test_')})

    def test_the_squad_screen_says_how_many_places_the_assistant_filled_and_shows_them(self):
        import shutil
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from goal2.desktop import data_setup
        from goal2.tests import requires
        requires.require(modules=('PySide6',))
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from goal2.ui.native_squad import NativeSquadScreen
        from goal2.ui.squad_card import full_name
        from goal2.ui.window import Window
        from goal2.tests.ui_assertions import assert_fits

        app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = data_setup.paths(Path(folder.name))
        target.data.mkdir()
        shutil.copyfile(requires.CACHE / data_setup.DATA_NAME, target.data / data_setup.DATA_NAME)
        initial, driver = self.opening()
        owner = NativeSaveOwner(SeasonCampaign.new_career(initial))
        window = Window(target)
        window.show()
        self.addCleanup(lambda: (window.leave(), window.deleteLater(), app.processEvents()))
        desk = window.open_career(owner)
        self.assertEqual(len(desk.strip.shown_texts()), 20)
        QTest.keyClick(window, Qt.Key.Key_Space)
        app.processEvents()
        screen = window.current()
        self.assertIsInstance(screen, NativeSquadScreen)
        screen.assistant()
        self.until(lambda: screen._assistant_token is None, step=lambda: (QTest.qWait(5), app.processEvents()), timeout=90)
        self.assertIn('Filled 2 of 2 extra places', screen.note.text())
        extras = owner.campaign.extra_squad
        self.assertTrue(all(extras))
        rows = screen.rows('squad')
        self.assertEqual([row['id'] for row in rows[20:]], list(extras), 'the places show their players')
        self.assertFalse(set(extras) & {row['id'] for row in screen.rows('pool')}, 'selected players leave the pool list')
        expected = [(row['role'], full_name(screen.model, row['id'])) for row in rows[20:]]
        QTest.keyClick(window, Qt.Key.Key_Escape)
        app.processEvents()
        self.assertIs(window.current(), desk)
        displayed = [tuple(row) for row in desk.strip.shown_texts()]
        self.assertEqual(displayed[20:], expected)
        self.assertIn('22, 0 free', desk.select_squad_option.text_label.text())
        assert_fits(self, window)

        owner.campaign.resize_squad(20)
        desk.refresh()
        self.assertEqual(len(desk.strip.shown_texts()), 20)
        assert_fits(self, window)


if __name__ == '__main__':
    unittest.main()
