"""[designed: #673, T290] Every screen of the new window carries the original's corner block instead of a title bar.

[confirmed: title-load-prompt.png, t156-013-hub.png, m244-squad.png, team-tactics.png] Every original screen has the
corner at its top left. Each screen's own grid test places the corner; this sweep guards that no screen class in
`goal2.ui` falls back to the base title bar. The exceptions below are named with their reasons.
"""
import importlib
import inspect
import pkgutil
import unittest

from goal2.tests import requires

requires.require(modules=("PySide6",))

import goal2.ui  # noqa: E402
from goal2.ui.screen import Screen  # noqa: E402

EXCEPTIONS = {
    # the screenshot tool's placeholder under S01; no player route opens it [designed: T162, T164]
    "goal2.ui.home.HomeScreen",
    # S21's prompts take the bar setting of the screen under them [designed: T266]
    "goal2.ui.s21_save.BoxScreen", "goal2.ui.s21_save.QuestionScreen", "goal2.ui.s21_save.SaveScreen",
    # the native track's (#566) retained-match screens, not yet on the shipped route: tracked on #673
    "goal2.ui.native_match_day.NativeMatchOpening", "goal2.ui.native_review.NativeReviewScreen",
    "goal2.ui.native_half_time.NativeEditableStopScreen", "goal2.ui.native_half_time.NativeTacticStopScreen",
    "goal2.ui.native_half_time.NativeHalfTimeScreen", "goal2.ui.native_half_time.NativeSubstitutionScreen",
    "goal2.ui.native_half_time.NativeExtraTimeScreen", "goal2.ui.native_pause.NativePauseScreen",
}


def screen_classes():
    found = {}
    for info in pkgutil.iter_modules(goal2.ui.__path__):
        if info.name == "__main__":
            continue
        module = importlib.import_module(f"goal2.ui.{info.name}")
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Screen) and cls is not Screen and cls.__module__ == module.__name__:
                found[f"{cls.__module__}.{cls.__qualname__}"] = cls
    return found


class CornerEverywhere(unittest.TestCase):
    def test_every_screen_class_hides_the_title_bar_for_the_corner(self):
        classes = screen_classes()
        self.assertGreater(len(classes), 40, "the sweep saw the screens")
        with_bar = sorted(name for name, cls in classes.items() if cls.shows_title_bar)
        self.assertEqual([name for name in with_bar if name not in EXCEPTIONS], [])

    def test_every_exception_still_exists_and_still_needs_its_place(self):
        classes = screen_classes()
        for name in sorted(EXCEPTIONS):
            with self.subTest(name=name):
                self.assertIn(name, classes)
                self.assertTrue(classes[name].shows_title_bar, "remove the exception once the screen has the corner")


if __name__ == "__main__":
    unittest.main()
