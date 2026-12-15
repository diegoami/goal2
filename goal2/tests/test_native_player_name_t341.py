"""[designed: T341, #1103] The original's F2 on a native career: a player's new name, from the vendored port to the campaign.

[confirmed: goal2-archaeology `static/goal-exe/named/seg_1771_04.c`, 1771:4859] F2 stores a typed name in the game's own name
arrays. [measured: T341, the reference state under PyPy, `measurements/T341/`] The editor capitalises the first character and
each one after a space; the routine takes the first character as the initial and the rest, without one following space, as
the surname (at most 10 characters, its first character capitalised). `EXPECTED` is that measured table for the reference
state's first squad player, `P Schmeichel`; the model (`native_player_name.renamed`) must agree with it and the port with both.

This module imports no PySide6: the PyPy child imports it by name (`goal2.tests.test_pypy_child_targets_t339`)."""
import json
import queue
import sys
import unittest
from unittest.mock import patch

from goal2.core.views import Memory, pool
from goal2.engine.original_match import Image
from goal2.game import engine_tables, native_player_name as names, native_season_save
from goal2.game.engine_process import EngineProcess
from goal2.game.engine_server import read_packet, write_packet
from goal2.game.native_management_wire import player_name_check
from goal2.game.season import canonical_hash
from goal2.game.season_publication import PublishedManagementEdit, SeasonCampaign
from goal2.tests.pypy_engine import call
from goal2.tests.test_prematch_preview_t170s import reference_raw

# typed text -> the name the original leaves on 'P Schmeichel' [measured: T341]
EXPECTED = {
    'X Zorro': 'X Zorro', 'q jones': 'Q Jones', 'Pele': 'P Ele', 'Z': 'Z Schmeichel', 'q': 'Q Schmeichel',
    'ab cd': 'A B Cd', 'X ZORRO': 'X ZORRO', 'x  Zorro': 'X  Zorro', 'A B C D': 'A B C D', '1 23': '1 23',
    'X Abcdefghij': 'X Abcdefghij', 'XAbcdefghijk': 'X Abcdefghij', 'z-y': 'Z -y', 'p ele': 'P Ele',
    'p schmeichel': 'P Schmeichel',
}
UNCHANGED = ('p schmeichel',)          # the editor's text equals his name: the original stores nothing


def fixture():
    image = Image.from_bytes(reference_raw())
    tables = engine_tables.load()
    country, = image.managed_countries()
    pool_word = next(row['player'] for row in pool(image)['rows'] if row['player'])
    return image.state(tables), image.squad(country), pool_word


def produce(state, word, texts):
    """Under PyPy: one candidate per typed text, each checked as the campaign checks it."""
    import sys
    assert sys.implementation.name == 'pypy'
    tables = engine_tables.load()
    source = Image.from_state(state, tables)
    out = {}
    for text in texts:
        try:
            result = names.rename_player(state, word, text)
        except ValueError as exc:
            out[text] = ('refused', str(exc))
            continue
        edited = Image.from_state(result['state'], tables)
        names.verify_player_name_edit(source, edited)
        out[text] = ('named', result['name'], Memory(edited).raw_player_name(word), result['output_hash'])
    return out


class Model(unittest.TestCase):
    def test_the_model_agrees_with_the_measured_table(self):
        for text, name in EXPECTED.items():
            with self.subTest(text=text):
                self.assertEqual(names.renamed('P Schmeichel', text), name)

    def test_the_editor_capitalises_the_first_character_and_each_one_after_a_space_and_lowers_nothing(self):
        self.assertEqual(names.editor_text('ab cd ef'), 'Ab Cd Ef')
        self.assertEqual(names.editor_text('X ZORRO'), 'X ZORRO')
        self.assertEqual(names.editor_text('z-y'), 'Z-y')
        # the temporaries behind the measured names `A B Cd` and `Z -y` (editor_text's docstring; milestone review #1119)
        self.assertEqual(names.editor_text('ab cd'), 'Ab Cd')
        self.assertEqual(names.renamed('X XXXX', 'ab cd'), 'A B Cd')
        self.assertEqual(names.renamed('X XXXX', 'z-y'), 'Z -y')

    def test_text_the_editor_cannot_take_is_refused_before_any_port_runs(self):
        state, squad, _ = fixture()
        for bad in (None, b'X Y', 7, '', ' X Y', 'X' * 13, 'X ü', 'X\tY', 'X \x7f'):
            with self.subTest(text=bad), patch('goal2.game.native_player_name.PortMachine',
                                               side_effect=AssertionError('port entered')):
                with self.assertRaises(ValueError):
                    names.rename_player(state, squad[0], bad)

    def test_a_player_outside_the_squad_and_pool_or_a_name_already_his_is_refused_before_any_port_runs(self):
        state, squad, pool_word = fixture()
        image = Image.from_state(state, engine_tables.load())
        country, = image.managed_countries()
        domain = set(image.squad(country)) | {row['player'] for row in pool(image)['rows']}
        foreign = next(w for w in range(1, 3061) if w not in domain)
        with patch('goal2.game.native_player_name.PortMachine', side_effect=AssertionError('port entered')):
            for bad in (0, True, None, 3061, foreign):
                with self.subTest(player=bad), self.assertRaises(ValueError):
                    names.rename_player(state, bad, 'X Zorro')
            with self.assertRaisesRegex(ValueError, 'already that'):
                names.rename_player(state, squad[0], 'p schmeichel')
            with self.assertRaisesRegex(ValueError, 'already that'):
                names.rename_player(state, squad[0], 'P Schmeichel')


class Original(unittest.TestCase):
    """The vendored port of 1771:4859 and its editor 214B:1086, run under PyPy with the typed keys."""

    @classmethod
    def setUpClass(cls):
        cls.state, cls.squad, cls.pool_word = fixture()

    def test_every_measured_text_leaves_the_original_s_name_and_only_that_name(self):
        result = call('goal2.tests.test_native_player_name_t341:produce', self.state, self.squad[0], list(EXPECTED))
        for text, name in EXPECTED.items():
            with self.subTest(text=text):
                if text in UNCHANGED:
                    self.assertEqual(result[text][0], 'refused')
                    self.assertIn('already that', result[text][1])
                else:
                    self.assertEqual(result[text][:3], ('named', name, name))

    def test_a_pool_player_is_renamed_as_a_squad_player_is(self):
        before = Memory(Image.from_state(self.state, engine_tables.load())).raw_player_name(self.pool_word)
        result = call('goal2.tests.test_native_player_name_t341:produce', self.state, self.pool_word,
                      ['X Zorro', 'Pele', 'Z', 'ab cd'])
        for text in ('X Zorro', 'Pele', 'Z', 'ab cd'):
            with self.subTest(text=text):
                self.assertEqual(result[text][:3], ('named', names.renamed(before, text), names.renamed(before, text)))
        self.assertEqual(result['Z'][1], 'Z ' + before[2:])


def tamper(state, change):
    """The candidate `state` with one more edit, as a corrupt or hostile worker's reply could hold."""
    image = Image.from_state(state, engine_tables.load())
    change(image)
    return image.state(engine_tables.load())


class Checks(unittest.TestCase):
    """The host's checks of a worker's reply (`player_name_check`) and of the campaign's publication, on a real candidate."""

    @classmethod
    def setUpClass(cls):
        cls.state, cls.squad, _ = fixture()
        cls.word = cls.squad[0]
        cls.result = call('goal2.tests.test_native_player_name_t341:candidate', cls.state, cls.word, 'X Zorro')
        cls.fields = {'name': 'X Zorro'}

    def verify(self, state, fields=None):
        return player_name_check(self.state, self.word, 'X Zorro')(state, self.fields if fields is None else fields)

    def test_the_real_candidate_passes_and_publishes(self):
        self.verify(self.result['state'])
        campaign = SeasonCampaign(self.state)
        record = campaign.publish_management(self.result['state'], action='player-name', revision=campaign.revision,
                                             input_hash=self.result['input_hash'], output_hash=self.result['output_hash'])
        self.assertEqual(record.action, 'player-name')
        self.assertEqual(Memory(Image.from_state(campaign.state, engine_tables.load())).raw_player_name(self.word),
                         'X Zorro')

    def test_a_reply_that_changes_more_than_the_one_name_is_refused(self):
        from goal2.core.views import PLAYER_INITIALS, PLAYER_NAMES
        other = self.squad[1]

        def initial_of_another(image):
            image.memory[Memory(image).far(PLAYER_INITIALS) + other] ^= 1

        def surname_of_another(image):
            image.memory[Memory(image).far(PLAYER_NAMES) + 11 * other + 2] ^= 1

        def a_career_byte(image):
            image.memory[image.DS * 16 + 0x100] ^= 1                  # DS:0100, outside every name byte

        def his_record(image):
            from goal2.engine.original_match.image import PLAYERS_PTR, PLAYER_SIZE
            image.memory[image.far(PLAYERS_PTR) + PLAYER_SIZE * self.word + 6] ^= 1

        for label, change in (('another initial', initial_of_another), ('another surname', surname_of_another),
                              ('a career byte', a_career_byte), ('his record', his_record)):
            with self.subTest(change=label):
                state = tamper(self.result['state'], change)
                with self.assertRaises(ValueError):
                    self.verify(state)
                campaign = SeasonCampaign(self.state)
                with self.assertRaises(ValueError):
                    campaign.publish_management(state, action='player-name', revision=campaign.revision,
                                                input_hash=canonical_hash(self.state), output_hash=canonical_hash(state))

    def test_a_reply_with_another_name_or_fields_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.verify(self.result['state'], {'name': 'X Zorra'})
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.verify(self.result['state'], {'name': 'X Zorro', 'extra': 1})
        with self.assertRaisesRegex(ValueError, 'saved name differs'):
            self.verify(self.state)            # the input state returned as the candidate

    def test_the_campaign_refuses_a_second_name_in_one_edit(self):
        from goal2.core.views import PLAYER_INITIALS

        def two(image):
            image.memory[Memory(image).far(PLAYER_INITIALS) + self.squad[1]] ^= 1
        state = tamper(self.result['state'], two)
        campaign = SeasonCampaign(self.state)
        with self.assertRaisesRegex(ValueError, 'exactly one player'):
            campaign.publish_management(state, action='player-name', revision=campaign.revision,
                                        input_hash=canonical_hash(self.state), output_hash=canonical_hash(state))


def candidate(state, word, text):
    import sys
    assert sys.implementation.name == 'pypy'
    return names.rename_player(state, word, text)


def controlled_worker():
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer
    mode = sys.argv[-1]
    header, raw = read_packet(incoming)
    if mode == 'dead':
        return
    binding = {field: header[field] for field in ('request', 'revision', 'input_hash', 'player', 'text')}
    write_packet(outgoing, {'kind': 'ready', 'value': {}})
    if mode == 'timeout':
        read_packet(incoming)
        return
    state = json.loads(raw)
    expected = names.renamed(Memory(Image.from_state(state, engine_tables.load())).raw_player_name(binding['player']),
                             binding['text'])
    value = dict(binding, output_hash=canonical_hash(state), name=expected)
    if mode == 'stale':
        value['request'] -= 1
    elif mode == 'revision':
        value['revision'] += 1
    elif mode == 'player':
        value['player'] += 1
    elif mode == 'text':
        value['text'] = 'Other'
    elif mode == 'hash':
        value['output_hash'] = 'wrong'
    elif mode == 'name':
        value['name'] = 'X Other'
    elif mode == 'unchanged':
        pass                       # the input state back as the candidate: the name did not change
    elif mode == 'malformed':
        raw = b'{'
    write_packet(outgoing, {'kind': 'player_name', 'value': value}, raw)
    read_packet(incoming)


class Worker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state, cls.squad, cls.pool_word = fixture()

    def engine(self, command=None, **options):
        replies = queue.Queue()
        worker = EngineProcess(lambda kind, value: replies.put((kind, value)), command=command, **options)
        self.addCleanup(worker.close)
        return worker, replies

    def reply(self, replies, kind):
        actual, value = replies.get(timeout=30)
        if actual == 'ready' and kind != 'ready':
            actual, value = replies.get(timeout=30)
        self.assertEqual(actual, kind, value)
        return value

    def rename(self, worker, word, text='X Zorro', revision=0, state=None):
        return worker.rename_player(self.state if state is None else state, revision=revision, player=word, text=text)

    def test_real_pypy_rename_matches_direct_publishes_once_and_survives_a_saved_reload(self):
        worker, replies = self.engine()
        campaign = SeasonCampaign(self.state)
        word, text = self.squad[0], 'q jones'
        state, revision = campaign.state, campaign.revision
        control = call('goal2.tests.test_native_player_name_t341:candidate', state, word, text)
        request = self.rename(worker, word, text, revision, state)
        result = self.reply(replies, 'player_name')
        self.assertEqual(worker.ready['implementation'], 'PyPy')
        self.assertEqual(result, dict(control, request=request, revision=revision))
        self.assertEqual(result['name'], 'Q Jones')
        self.assertEqual(campaign.state, state)
        fields = {k: result[k] for k in ('revision', 'input_hash', 'output_hash')}
        record = campaign.publish_management(result['state'], action='player-name', **fields)
        self.assertEqual(campaign.state, result['state'])
        with self.assertRaisesRegex(ValueError, 'stale'):
            campaign.publish_management(result['state'], action='player-name', **fields)
        # the name is in the saved state: a .g2game written now and read back holds it, with the edit in its history
        raw = native_season_save.encode(campaign)
        reloaded = native_season_save.decode(raw)
        self.assertEqual(reloaded.state, campaign.state)
        self.assertEqual(Memory(Image.from_state(reloaded.state, engine_tables.load())).raw_player_name(word), 'Q Jones')
        _, history = reloaded.committed_snapshot()
        self.assertEqual([row.action for row in history if isinstance(row, PublishedManagementEdit)], [record.action])

    def test_real_refusals_and_cancel_keep_the_child_for_the_next_explicit_rename(self):
        worker, replies = self.engine()
        with self.assertRaises(ValueError):
            self.rename(worker, self.squad[0], 'p schmeichel')            # already his name: refused before the pipe
        self.assertFalse(worker.busy)
        with worker._lock:
            request = self.rename(worker, self.squad[0])
            self.assertFalse(worker.cancel_player_name(request + 1))
            self.assertTrue(worker.cancel_player_name(request))
            self.assertTrue(worker.busy)
            with self.assertRaisesRegex(ValueError, 'pending'):
                self.rename(worker, self.squad[0])
        self.assertEqual(self.reply(replies, 'player_name_cancelled'), {'request': request})
        self.assertFalse(worker.busy)
        next_request = self.rename(worker, self.pool_word)
        self.assertGreater(next_request, request)
        self.assertEqual(self.reply(replies, 'player_name')['request'], next_request)
        self.assertEqual(worker.generation, 1)

    def test_bad_replies_and_death_clear_pending_without_replay(self):
        for mode in ('stale', 'revision', 'player', 'text', 'hash', 'name', 'unchanged', 'malformed', 'dead'):
            with self.subTest(mode=mode):
                worker, replies = self.engine([sys.executable, '-m', __name__, mode])
                request = self.rename(worker, self.squad[0])
                death = self.reply(replies, 'death')
                if mode != 'dead':
                    self.assertIn('player_name', death['error'])
                self.assertFalse(worker.busy)
                self.assertFalse(worker.cancel_player_name(request))
                self.assertIsNone(worker.pid)
        worker.command = None
        next_request = self.rename(worker, self.squad[0])
        self.assertGreater(next_request, request)
        self.assertEqual(self.reply(replies, 'player_name')['request'], next_request)
        self.assertEqual(worker.generation, 2)

    def test_cancel_timeout_ends_an_unresponsive_child(self):
        worker, replies = self.engine([sys.executable, '-m', __name__, 'timeout'], cancel_deadline=1)
        request = self.rename(worker, self.squad[0])
        self.reply(replies, 'ready')
        self.assertTrue(worker.cancel_player_name(request))
        self.reply(replies, 'death')
        self.assertFalse(worker.busy)


if __name__ == '__main__':
    controlled_worker()
