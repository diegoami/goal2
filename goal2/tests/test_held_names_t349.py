"""[designed: T349, #1133] The held pre-match screens name players from the held view's memory.

A rename of the native squad or pool screen (T341/T342) is written into the season state's name arrays (DS:9B70 + w,
DS:9B6C + 11 w), never into GOAL.DAT. The held screens format names through `model.goaldat`; before T349 that was the
static file, so they showed the old name. The first class holds a real retained PyPy pipe (the `test_held_prematch_t170z`
harness) over a native state whose two players are renamed before the engine opens; the second needs no pipe.
"""
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock

from goal2.tests import test_held_prematch_t170z as T
from goal2.tests.test_prematch_preview_t170s import reference_raw

SQUAD_NAME, POOL_NAME = ('Q', 'Zxqwv'), ('R', 'Yxqwu')


def write_name(image, word, initial, surname):
    """The two places a T341 rename leaves: the initial byte and the Pascal surname record."""
    from goal2.core.views import Memory, PLAYER_INITIALS, PLAYER_NAMES
    view, record = Memory(image), surname.encode('cp437')
    at = view.far(PLAYER_NAMES) + 11 * word
    image.memory[at:at + 11] = bytes([len(record)]) + record.ljust(10, b'\0')
    image.memory[view.far(PLAYER_INITIALS) + word] = ord(initial)


def renamed_state(original):
    """`initial_state` of the t170z harness with one managed-squad word and one pool word renamed."""
    def make(raw, **keywords):
        from goal2.core.views import Memory, pool, squad
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.game.native_squad_menu import active_manager
        native, bad, source = original(raw, **keywords)
        image = Image.from_state(native, engine_tables.load())
        country = active_manager(image)[0]
        # the first squad player (the keeper is never `bad`) and the last pool player
        RENAMED['squad'] = next(row['player'] for row in squad(Memory(image), country) if row['player'] != bad)
        RENAMED['pool'] = next(row['player'] for row in reversed(pool(image)['rows']) if row['player'])
        write_name(image, RENAMED['squad'], *SQUAD_NAME)
        write_name(image, RENAMED['pool'], *POOL_NAME)
        return image.state(engine_tables.load()), bad, source
    return make


RENAMED = {}


class HeldNamesPipe(T.WindowPipe):
    """One retained session over the renamed state; the t170z cases are not run again here."""

    def setUp(self):
        with mock.patch.object(T, 'initial_state', renamed_state(T.initial_state)):
            super().setUp()
        self.squad_word, self.pool_word = RENAMED['squad'], RENAMED['pool']

    def test_the_renamed_players_show_their_new_names(self):
        from goal2.game.player_card import card
        from goal2.ui.squad_card import full_name
        model = self.flow.model
        self.assertIn(self.squad_word, self.c.view.squad)
        self.assertIn(self.pool_word, self.c.view.pool)
        # the held view's memory holds the new names; the static file still has the old ones
        self.assertNotEqual((self.owner.goaldat.player_initials[self.squad_word],
                             self.owner.goaldat.player_names[self.squad_word]), SQUAD_NAME)
        self.assertEqual((model.goaldat.player_initials[self.squad_word], model.goaldat.player_names[self.squad_word]),
                         SQUAD_NAME)
        self.assertEqual((model.goaldat.player_initials[self.pool_word], model.goaldat.player_names[self.pool_word]),
                         POOL_NAME)
        # the name line, the card, the squad strip and the pool list
        self.assertEqual(full_name(model, self.squad_word), 'Q Zxqwv')
        self.assertEqual(full_name(model, self.pool_word), 'R Yxqwu')
        self.assertEqual(model.card(self.squad_word)['full_name'], 'Q Zxqwv')
        self.assertEqual(model.card(self.pool_word)['full_name'], 'R Yxqwu')
        self.assertEqual(card(model.state, self.squad_word, model.goaldat)['name'], 'Zxqwv')
        self.assertEqual({row['id']: row['name'] for row in model.pool_view()['reserves']}[self.pool_word], 'Yxqwu')
        self.assertEqual([row['id'] for row in model.pool_view(query='xqwu')['reserves']], [self.pool_word])
        # the S08 screen opened on the held bench: the strip's rows, the filtered pool and the card
        s = self.squad()
        self.assertIn('Q Zxqwv', [texts[1] for texts in s.strip.shown_texts()])
        self.pick(s, self.squad_word)
        self.assertEqual(s.current(), self.squad_word)
        self.assertEqual(s.card.card['full_name'], 'Q Zxqwv')
        s.show_side('pool')
        s.query = 'xqwu'
        s.refresh()
        self.assertEqual(s.current(), self.pool_word)
        self.assertEqual([texts[1] for texts in s.strip.shown_texts()], ['R Yxqwu'])
        self.assertEqual(s.card.card['full_name'], 'R Yxqwu')

    def test_only_the_two_raw_names_change_and_the_view_keeps_country_aliases(self):
        from goal2.core.views import Memory
        from goal2.desktop.core_names import NamesPolicy
        from goal2.engine.original_match.image import Image
        from goal2.game.memory_names import read

        model = self.flow.model
        file, held = self.owner._goaldat, model.goaldat
        initials, surnames = read(model.state.mem)
        self.assertEqual(len(held.player_names), len(file.player_names))
        different = [w for w in range(len(file.player_names))
                     if (initials[w], surnames[w]) != (file.player_initials[w], file.player_names[w])]
        self.assertEqual(different, sorted({self.squad_word, self.pool_word}))
        image = Image.from_memory_component(model.state.mem)
        resolve = NamesPolicy(file).resolver(Memory(image))
        for word, (initial, surname) in enumerate(zip(initials, surnames)):
            self.assertEqual(f'{held.player_initials[word]} {held.player_names[word]}',
                             resolve(word, f'{initial} {surname}'))
        self.assertEqual(held.country_names, file.country_names)

    def test_a_snapshot_change_keeps_the_names_and_one_snapshot_reads_once(self):
        model = self.flow.model
        self.assertIs(model.goaldat, model.goaldat)
        before = model.goaldat
        view = self.c.view
        a = next(w for w in view.eleven if view.can_mark(w))
        b = next(w for w in view.bench if view.can_mark(w))
        self.c.swap(a, b)
        self.settle()
        self.assertIsNot(self.c.view, view)
        self.assertIsNot(model.goaldat, before)
        self.assertEqual(model.goaldat.player_names[self.squad_word], 'Zxqwv')


# The t170z cases are inherited and are not this module's: keep the harness, drop its tests.
for _name in [n for n in dir(T.WindowPipe) if n.startswith('test_')]:
    setattr(HeldNamesPipe, _name, None)
del _name


class Snapshots(unittest.TestCase):
    """The overlay's reading and cache, over the real reference memory and no pipe."""

    def setUp(self):
        from goal2.data.goaldat import load
        from goal2.engine.original_match.image import Image
        from goal2.tests import requires
        requires.require(files=('GOAL.DAT',))
        from pathlib import Path
        self.file = load((Path(__file__).resolve().parents[2] / '.cache/GOAL.DAT').read_bytes())
        self.image = Image.from_bytes(reference_raw())

    def snapshot(self):
        mem = self.image.memory_component()
        return SimpleNamespace(display_state=lambda *_: SimpleNamespace(mem=mem))

    def model(self, owner):
        from goal2.ui.held_prematch import HeldModel
        controller = SimpleNamespace(view=self.snapshot())
        return HeldModel(SimpleNamespace(controller=controller), owner), controller

    def test_a_later_snapshot_rereads_the_names_and_the_owners_rename_is_laid_over(self):
        owner = SimpleNamespace(goaldat=self.file, state=SimpleNamespace(player_renames={}))
        model, controller = self.model(owner)
        first = model.goaldat
        self.assertIs(model.goaldat, first)
        self.assertEqual(first.player_names[121], self.file.player_names[121])
        write_name(self.image, 121, 'Q', 'Zxqwv')
        self.assertIs(model.goaldat, first)  # the same snapshot object: not read again
        controller.view = self.snapshot()
        self.assertEqual((model.goaldat.player_initials[121], model.goaldat.player_names[121]), ('Q', 'Zxqwv'))
        owner.state.player_renames = {121: 'Typed'}  # a legacy owner's own rename (t170z) stays on top
        owner.goaldat = replace(self.file)  # the legacy owner's GOAL.DAT is a new object after a rename
        self.assertEqual(model.goaldat.player_names[121], 'Typed')
        self.assertEqual(model.goaldat.player_initials[121], 'Q')


if __name__ == '__main__':
    unittest.main()
