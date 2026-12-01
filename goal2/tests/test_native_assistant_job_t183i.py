"""[designed: T183i/#1007] Owner-thread acceptance and native career publication."""
import hashlib
import json
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.game.native_season_save import load, save
from goal2.tests import requires
from goal2.tests import test_best_twenty_t183a as original


class JobTests(unittest.TestCase):
    def opening(self):
        driver = original.OriginalAction().source()
        state = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        return state, driver

    def start(self, owner):
        from goal2.game.native_assistant_job import NativeAssistantJob
        job = NativeAssistantJob(owner, owner.campaign.revision)
        self.addCleanup(job.cancel)
        return job

    def until(self, condition, *, step=None, timeout=45):
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() >= deadline:
                self.fail('Native assistant did not reach the expected boundary.')
            if step is not None:
                step()
            time.sleep(.01)

    def finish(self, job):
        result = []
        def poll():
            reply = job.poll()
            if reply is not None:
                result.append(reply)
        self.until(lambda: bool(result), step=poll)
        return result[0]

    def test_real_selection_waits_for_owner_then_publishes_and_roundtrips(self):
        initial, driver = self.opening()
        expected = original.OriginalAction().compare(driver)
        owner = NativeSaveOwner(SeasonCampaign(initial))
        campaign = owner.campaign
        job = self.start(owner)
        self.until(lambda: job._replies.qsize() > 0)
        self.assertEqual(campaign.committed_snapshot(), (initial, ()))
        self.assertIsNotNone(owner._match_engine.match)
        self.assertTrue(owner._match_engine.engine.busy)
        errors = Queue()

        def poll_off_thread():
            try:
                job.poll()
            except RuntimeError as exc:
                errors.put(str(exc))

        thread = threading.Thread(target=poll_off_thread)
        thread.start()
        thread.join(5)
        self.assertIn('owner thread', errors.get_nowait())
        publish = campaign.publish_management

        def verified_publish(*args, **kwargs):
            self.assertIs(threading.current_thread(), threading.main_thread())
            return publish(*args, **kwargs)

        with patch.object(campaign, 'publish_management', side_effect=verified_publish) as installed:
            kind, result = self.finish(job)
        self.assertEqual(kind, 'committed')
        installed.assert_called_once()
        self.assertEqual(result['action'], 'select-twenty')
        self.assertIsNone(job.poll())
        self.assertEqual(campaign.committed_snapshot()[1][0].action, 'select-twenty')
        self.assertEqual(original.records(Image.from_state(campaign.state, engine_tables.load())),
                         original.records(Image.from_state(expected['state'], engine_tables.load())))
        self.assertIsNone(getattr(owner, '_match_engine', None))
        with TemporaryDirectory() as folder:
            filename = Path(folder) / 'recommended.g2season'
            save(filename, campaign)
            self.assertEqual(load(filename).committed_snapshot(), campaign.committed_snapshot())

    def test_cancel_before_acceptance_and_replaced_campaign_are_pure(self):
        initial, _ = self.opening()
        for replace in (False, True):
            with self.subTest(replace=replace):
                old = SeasonCampaign(initial)
                owner = NativeSaveOwner(old)
                job = self.start(owner)
                self.until(lambda: job._replies.qsize() > 0)
                if replace:
                    owner.campaign = SeasonCampaign(initial)
                else:
                    job.cancel()
                kind, _ = self.finish(job)
                self.assertEqual(kind, 'error' if replace else 'cancelled')
                self.assertEqual(old.committed_snapshot(), (initial, ()))
                self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))
                self.assertIsNone(getattr(owner, '_match_engine', None))

    def test_stale_or_cancelled_acknowledgement_cannot_publish(self):
        initial, _ = self.opening()
        from goal2.game.native_manager_name import rename_manager
        rival = rename_manager(initial, 'M Navarro')
        from goal2.game.season import canonical_hash
        for stale in (False, True):
            with self.subTest(stale=stale):
                owner = NativeSaveOwner(SeasonCampaign(initial))
                campaign = owner.campaign
                job = self.start(owner)
                self.until(lambda: job._replies.qsize() > 0)
                self.assertIsNone(job.poll())
                self.until(lambda: job._replies.qsize() > 0)
                if stale:
                    campaign.publish_management(rival['state'], action='manager-name', revision=0,
                                                input_hash=canonical_hash(initial),
                                                output_hash=canonical_hash(rival['state']))
                else:
                    job.cancel()
                before = campaign.committed_snapshot()
                kind, _ = self.finish(job)
                self.assertEqual(kind, 'error' if stale else 'cancelled')
                self.assertEqual(campaign.committed_snapshot(), before)
                self.assertIsNone(getattr(owner, '_match_engine', None))

    def test_genuine_finals_refusal_leaves_campaign_untouched(self):
        from goal2.core import Core
        from goal2.core.driver import Driver
        from goal2.tests.test_best_twenty_finals_t183d import FIXTURE, REPORT
        requires.require(modules=('unicorn',), files=(FIXTURE, 'GOAL.DAT'))
        raw = (requires.CACHE / FIXTURE).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), json.loads(REPORT.read_text())['fixture']['sha256'])
        driver = Driver(Core.load(raw, goal_dat=requires.CACHE / 'GOAL.DAT'))
        initial = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        owner = NativeSaveOwner(SeasonCampaign(initial))
        kind, selection = self.finish(self.start(owner))
        self.assertEqual((kind, selection['refusal']), ('refused', 'finals'))
        self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))
        self.assertIsNone(getattr(owner, '_match_engine', None))

    def test_existing_bridge_is_reusable_only_after_discard(self):
        from goal2.game.watched_jobs import MatchEngine

        initial, _ = self.opening()
        owner = NativeSaveOwner(SeasonCampaign(initial))
        existing_bridge = object()
        shared = MatchEngine.join(owner, existing_bridge)
        self.addCleanup(shared.leave, owner, existing_bridge)
        job = self.start(owner)
        self.until(lambda: job._replies.qsize() > 0)
        self.assertTrue(shared.engine.season_active)
        pid = shared.engine.pid
        contested = self.start(owner)
        self.assertEqual(self.finish(contested)[0], 'error')
        self.assertIsNotNone(shared.match)
        job.cancel()
        self.assertEqual(self.finish(job)[0], 'cancelled')
        self.assertIsNone(shared.match)
        self.assertFalse(shared.engine.season_active)
        self.assertFalse(shared.engine.busy)
        self.assertEqual(shared.engine.pid, pid)
        self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))

    def test_process_loss_while_prepared_preserves_the_native_career(self):
        initial, _ = self.opening()
        owner = NativeSaveOwner(SeasonCampaign(initial))
        job = self.start(owner)
        self.until(lambda: job._replies.qsize() > 0)
        owner._match_engine.engine.process.kill()
        self.until(lambda: job._replies.qsize() > 1)
        self.assertEqual(self.finish(job)[0], 'error')
        self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))
        self.assertIsNone(getattr(owner, '_match_engine', None))
