"""[designed: T170bh/T170bk/T170bn/T170bq/T341] One detached edit on the native career owner's shared pipe."""

from queue import Empty, Queue
from threading import Event, Thread

from goal2.game.watched_jobs import MatchEngine


_OPERATIONS = {
    'position': ('edit_position', 'cancel_position'),
    'pool_pick': ('check_pool_pick', 'cancel_pool_pick'),
    'roster_move': ('move_roster', 'cancel_roster_move'),
    'own_tactic': ('cycle_own_tactic', 'cancel_own_tactic'),
    'team_tactic': ('toggle_team_tactic', 'cancel_team_tactic'),
    'player_name': ('rename_player', 'cancel_player_name'),
    'fixture_watch': ('toggle_fixture_watch', 'cancel_fixture_watch'),
    'friendly_edit': ('edit_friendly', 'cancel_friendly_edit'),
}


class NativeSquadJob:
    """Hold the lease through terminal delivery, independent of the screen's lifetime."""

    def __init__(self, owner, state, revision, operation, **selection):
        self.operation = operation
        self._send, self._cancel = _OPERATIONS[operation]
        self.replies = Queue()
        self.results = Queue()
        self.cancelled = Event()
        self.owner = owner
        self.shared = MatchEngine.join(owner, self)
        try:
            self.shared.claim(self)
            Thread(target=self._run, args=(state, revision, selection),
                   name='goal2-native-squad', daemon=False).start()
        except Exception:
            self._release()
            raise

    def put(self, kind, value):
        if kind in (self.operation, self.operation + '_error', self.operation + '_cancelled', 'death'):
            self.replies.put((kind, value))

    def cancel(self):
        self.cancelled.set()

    def poll(self):
        try:
            return self.results.get_nowait()
        except Empty:
            return None

    def _release(self):
        self.shared.release(self)
        self.shared.leave(self.owner, self)

    def _run(self, state, revision, selection):
        result = (self.operation + '_cancelled', None)
        try:
            if not self.cancelled.is_set():
                result = self._request(state, revision, selection)
        except Exception as exc:
            result = (self.operation + '_error', {'error': str(exc)})
        finally:
            self._release()
        self.results.put(result)

    def _request(self, state, revision, selection):
        engine = self.shared.engine
        try:
            request = getattr(engine, self._send)(state, revision=revision, **selection)
        except OSError:
            # A partial write makes the stream unusable. Retire the child before freeing the lease.
            process = engine.process
            if process is not None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                while self.replies.get()[0] != 'death':
                    pass
            raise
        cancelling = False
        while True:
            if not cancelling and self.cancelled.is_set():
                getattr(engine, self._cancel)(request)
                cancelling = True
            try:
                kind, value = self.replies.get(timeout=.05)
            except Empty:
                continue
            if self.cancelled.is_set():
                return self.operation + '_cancelled', None
            return kind, value
