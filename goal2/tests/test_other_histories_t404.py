"""T404 (#1230): the history of every country, from your own as in the original."""
import unittest

from goal2.tests import requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from PySide6.QtCore import Qt


def with_records(raw, country):
    """The reference career with a title and a season of its own for `country`."""
    from goal2.core.views import COUNTRIES, COUNTRY_SIZE, Memory
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    image = Image.from_bytes(raw)
    at = Memory(image).far(COUNTRIES) + COUNTRY_SIZE * country
    image.memory[at + 0x33] = 7                                    # seven first places in one of its two competitions
    image.memory[at + 0x3B:at + 0x41] = bytes((2, 9, 8, 7, 66, 55))  # its last season: won 9, drawn 8, lost 7, 66-55
    return image.state(engine_tables.load())


class Histories(unittest.TestCase):
    from goal2.tests.test_ui_native_desk_play_t170bc import Play as _Play
    setUp, close_window, key = _Play.setUp, _Play.close_window, _Play.key
    del _Play

    def test_enter_leads_from_your_history_to_the_countries_and_theirs(self):
        from goal2.tests.test_native_desk_t170ba import reference_raw
        from goal2.ui.native_history import NativeHistoryScreen
        from goal2.ui.native_history_countries import NativeHistoryCountriesScreen
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season_publication import SeasonCampaign
        desk = self.window.open_career(NativeSaveOwner(SeasonCampaign(with_records(reference_raw(), 20))))
        before = desk.model.campaign.committed_snapshot()
        desk.history()
        own = self.window.current()
        self.assertIsInstance(own, NativeHistoryScreen)
        self.assertEqual((own.model['country'], own.enter_hint_text()), (desk.model.desk_view().team.country, 'Other countries'))
        self.key(Qt.Key.Key_Return)
        listing = self.window.current()
        self.assertIsInstance(listing, NativeHistoryCountriesScreen)
        self.assertEqual((listing.chosen()[0], listing.enter_hint_text()), (own.model['country'], 'Team history'))
        seen = {}
        for country in (20, 44, own.model['country']):              # Holland, another, and your own from the list
            listing.index = next(i for i, row in enumerate(listing.order) if row[0] == country)
            listing._show()
            self.key(Qt.Key.Key_Return)
            page = self.window.current()
            self.assertIsInstance(page, NativeHistoryScreen)
            self.assertEqual(page.model['name'], listing.chosen()[1])
            seen[country] = page
            self.assertEqual(page.enter_hint_text(), '')
            self.assertIn((('Esc',), 'countries'), page.key_texts())
            texts = page.shown_texts()
            sevens = [row.texts() for row in page.successes]
            self.assertEqual(any('7' in row for row in sevens), country == 20)
            self.assertEqual(any(row[2:7] == ('9', '8', '7', '66', '55') for row in texts), country == 20)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), listing)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), own)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.model.campaign.committed_snapshot(), before)

    def test_a_country_out_of_range_is_refused(self):
        from goal2.desktop.native_history import read
        from goal2.tests.test_native_desk_t170ba import fixture_owner, reference_raw
        campaign = fixture_owner(reference_raw()).campaign
        for country in (0, 129, '7', True):
            with self.subTest(country=country), self.assertRaises(ValueError):
                read(campaign, country=country)


if __name__ == '__main__':
    unittest.main()
