"""T414 (#1235): team tactics and team info show the names that fit the country, the left side in lower case and the two extra places."""
import unittest

from goal2.tests import requires
from goal2.tests.test_ui_desk_t164 import tearDownModule  # noqa: F401


@requires.need(modules=("PySide6",))
class Names(unittest.TestCase):
    def test_a_countrys_roster_is_named_and_coded_as_the_desks(self):
        from goal2.core import views
        from goal2.desktop.native_team_info import NativeTeamInfoView

        rows = [{"player": 1, "name": "A Stock", "position": 3, "code": "B", "line": "defence"}, {"player": 2, "name": "B Stock", "position": 4, "code": "B", "line": "defence"}]
        pool = {"rows": [{"player": 9, "name": "C Pool", "position": 7, "code": "M", "line": "midfield"}, {"player": 10, "name": "D Pool", "position": 8, "code": "M", "line": "midfield"}]}
        view = NativeTeamInfoView(0, "", 16, None, (), (), None, "names", (10,))
        seen = []

        def shown(answer):
            def read(*_):
                seen.append(views._display_names.get())
                return [dict(row) for row in answer] if isinstance(answer, list) else answer
            return read
        from unittest import mock
        with mock.patch.object(views, "Memory", lambda image: None), mock.patch.object(views, "squad", shown(rows)), mock.patch.object(views, "pool", shown(pool)):
            own, other = view.roster(16), view.roster(7)
        self.assertEqual(set(seen), {"names"}, "read with the names that fit the country")
        self.assertEqual([row["player"] for row in own], [1, 2, 10], "the filled extra place is the manager's own")
        self.assertEqual([row["player"] for row in other], [1, 2])
        from goal2.desktop.core_roles import LEFT
        for row in own:
            self.assertEqual(row["code"].islower(), row["position"] in LEFT, row)
        self.assertTrue(any(row["code"].islower() for row in own))


if __name__ == "__main__":
    unittest.main()
