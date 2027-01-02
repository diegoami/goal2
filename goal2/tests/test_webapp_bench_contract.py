"""[designed: Goal2 Lab #4] Selected extras and verified browser bench exchanges."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from goal2.tests import pypy_engine, requires


def browser_bench(data_path, capacity, filled, exchanges=1):
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.match_contract import COMMAND
    from goal2.game.native_extended import words
    from goal2.tests.test_webapp_t395 import new_career
    from goal2.webapp.host import Host

    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        shutil.copyfile(data_path, folder / 'GOAL.DAT')
        shutil.copyfile(new_career(folder), folder / 'save.g2game')
        host = Host(folder)
        try:
            def ask(name, **args):
                result = json.loads(host.request(name, json.dumps(args)))
                assert 'error' not in result, result
                return result

            def send(view, action_id, action, value=None):
                command = dict(schema=COMMAND, identity=view['identity'], action_id=action_id, action=action, value=value)
                return ask('match_command', command=command)['receipt']

            ask('load')
            ask('open')
            campaign = host.career.campaign
            campaign.resize_squad(capacity)
            _, pool = words(campaign.state)
            records = Image.from_state(campaign.state, engine_tables.load()).players()
            extras = [word for word in pool if records[word][6] and 0 < records[word][14] < 128
                      and not records[word][16] & 0xA4][:filled]
            for slot, word in enumerate(extras):
                campaign.fill_extra(slot, word)
            menu = ask('round')['screens'][-1]
            held = ask('match_view')['view']
            assert all(word in held['observation']['own']['bench'] for word in extras)
            assert len(held['observation']['own']['bench']) == 9 + filled
            ask('kick_off', captain=menu['captain']['current'])
            for index in range(1200):
                played = ask('play', count=24, **({'key': 'quick'} if index == 0 else {}))
                if 'stop' not in played:
                    continue
                stop = played['stop']
                if stop['context'] == 'half_time':
                    break
                ask('answer', decision=stop['decision'], action='pass' if stop['context'] == 'substitution_opportunity' else 'taker')
            else:
                raise AssertionError('No native half-time bench')
            trace = []
            for index in range(exchanges):
                view = ask('match_view')['view']
                assert view['identity']['phase'] == 'half_time'
                own, limits = view['observation']['own'], view['actions']['exchange']
                players = {row['player']: row for row in own['players']}
                preferred = extras[index] if index < len(extras) else None
                incoming = next(w for w in ([preferred] if preferred is not None else limits['incoming'])
                                if w in limits['incoming'] and players[w]['position'])
                current = next(w for w in limits['outgoing'] if players[w]['position']
                               and players[w]['position'] != players[incoming]['position'] and w not in [edit['on'] for edit in trace])
                before = view['rules']['substitutions_left']
                applied = send(view, f'exchange-{index}', 'exchange', [current, incoming])
                assert applied['status'] == 'applied', applied
                next_view = ask('match_view')['view']
                assert current not in next_view['observation']['own']['eleven'] and incoming in next_view['observation']['own']['eleven']
                assert send(view, f'exchange-{index}', 'exchange', [current, incoming])['reason'] == 'duplicate'
                assert send(next_view, f'reentry-{index}', 'exchange', [incoming, current])['status'] == 'refused'
                assert ask('match_view')['view'] == next_view
                after = next_view['rules']['substitutions_left']
                assert after == before - 1
                row_after = next(row for row in next_view['observation']['own']['players'] if row['player'] == incoming)
                trace.append(dict(off=current, on=incoming, before=before, after=after, from_role=players[incoming]['position'],
                                  to_role=row_after['position'], outgoing_role=players[current]['position']))
            return dict(capacity=capacity, extras=extras, fixture=held['identity']['fixture'], bench=len(stop['players']) - 11, exchanges=trace)
        finally:
            host.leave()


class BrowserBench(unittest.TestCase):
    @requires.need(files=('GOAL.DAT',))
    def test_selected_extra_is_eligible_and_spent_once(self):
        result = pypy_engine.call(__name__ + ':browser_bench', str(requires.CACHE / 'GOAL.DAT'), 22, 1)
        self.assertEqual(result['bench'], 10)
        self.assertEqual(result['exchanges'][0]['on'], result['extras'][0])
        self.assertEqual(result['exchanges'][0]['before'], 255)
