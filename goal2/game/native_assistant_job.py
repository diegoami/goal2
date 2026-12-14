"""[designed: T183i/#1007] Owner-thread acceptance and publication of a native assistant selection."""

from queue import Empty, Queue
from threading import Event, Thread, current_thread

from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, native_extended
from goal2.game.native_season import NativeSeasonOwner
from goal2.game.native_squad_menu import active_manager
from goal2.game.season import canonical_hash


class NativeAssistantJob:
    """Hold one shared native season until the staged request is resolved and retired."""

    def __init__(self, owner, revision, *, prepared_page=False):
        if type(prepared_page) is not bool:
            raise ValueError('Prepared page must be boolean.')
        self._owner = owner
        self._thread = current_thread()
        self._campaign = owner.campaign
        self._revision = revision
        self._prepared_page = prepared_page
        # [designed: T338] A 22-place squad asks for its two extra places too: the original's strength scores over the
        # pool the new twenty leaves, balanced across the lines (extended_squad.balanced_extras).
        self._places = self._campaign.squad_capacity - 20
        self._state, _ = self._campaign.committed_snapshot()
        self._input_hash = canonical_hash(self._state)
        if not self._current():
            raise ValueError('The squad recommendation is stale.')
        image = Image.from_state(self._state, engine_tables.load())
        self._manager = active_manager(image)[:2]
        self._replies = Queue()
        self._cancelled = Event()
        self._accepted = Event()
        self._stale = False
        Thread(target=self._run, name='goal2-native-assistant', daemon=False).start()

    def _current(self):
        return (self._owner.campaign is self._campaign and type(self._revision) is int
                and self._campaign.squad_capacity - 20 == self._places
                and self._campaign.revision == self._revision
                and self._campaign.canonical_hash == self._input_hash)

    def cancel(self):
        """[designed: T183i] Invalidate publication and let the job retire its own worker lease."""
        self._require_owner()
        self._cancelled.set()

    def _require_owner(self):
        if current_thread() is not self._thread:
            raise RuntimeError('Native assistant delivery requires the owner thread.')

    def poll(self):
        """[designed: T183i] Accept a current offer. Publish only after a commit acknowledgement."""
        self._require_owner()
        try:
            kind, reply = self._replies.get_nowait()
        except Empty:
            return None
        if kind == 'prepared':
            if not self._cancelled.is_set():
                if self._current():
                    self._accepted.set()
                else:
                    self._stale = True
                    self.cancel()
            return None
        if self._stale:
            return 'error', 'The squad recommendation is stale.'
        if self._cancelled.is_set():
            return 'cancelled', None
        if kind != 'committed':
            return kind, reply
        if not self._current():
            return 'error', 'The squad recommendation is stale.'
        extras = reply['selection'].get('extra_squad') if self._places else None
        try:
            if extras is not None:
                # the places are checked against the state they will hold, before anything is published
                native_extended.validate(self._campaign.squad_capacity, extras, reply['state'])
            record = self._campaign.publish_management(
                reply['state'], action='select-twenty', revision=self._revision, input_hash=self._input_hash,
                output_hash=reply['observation']['output_hash'])
            if extras is not None:
                self._campaign.set_extra_squad(extras)
        except (RuntimeError, ValueError) as exc:
            return 'error', str(exc)
        return 'committed', dict(action='select-twenty', record=record, selection=reply['selection'])

    def _run(self):
        result = ('cancelled', None)
        try:
            if not self._cancelled.is_set():
                native = NativeSeasonOwner(self._owner, self._state)
                try:
                    result = self._select(native)
                finally:
                    native.close()
                    native.wait_disposed()
        except Exception as exc:
            result = ('error', str(exc))
        # [designed: T183i] The terminal delivery follows discard or process exit.
        self._replies.put(result)

    def _select(self, native):
        while native.poll() == 'opening':
            if self._cancelled.wait(.02):
                return 'cancelled', None
        if self._cancelled.is_set():
            return 'cancelled', None
        if native.status != 'boundary':
            raise ValueError(native.message or 'The native career could not be opened for the assistant.')
        engine = native.shared.engine
        number = engine.prepare_season_assistant(self._input_hash, prepared_page=self._prepared_page,
                                                 extra_places=self._places)
        kind, reply = self._receive(native, number, 'prepare')
        if kind != 'prepared':
            return kind, reply
        if not self._cancelled.is_set():
            self._replies.put(('prepared', None))
            while not self._accepted.wait(.05) and not self._cancelled.is_set():
                self._check_waiting_worker(native)
        if self._cancelled.is_set():
            engine.cancel_season_assistant(number)
            return self._receive(native, number, 'abort')
        engine.commit_season_assistant(number)
        return self._receive(native, number, 'commit')

    @staticmethod
    def _check_waiting_worker(native):
        try:
            kind, _ = native.replies.get_nowait()
        except Empty:
            return
        if kind == 'death':
            raise ValueError('The native assistant worker stopped.')
        raise ValueError('Unexpected native assistant reply while awaiting acceptance.')

    def _receive(self, native, number, action):
        cancelling = action == 'abort'
        while True:
            if self._cancelled.is_set():
                if action == 'commit':
                    return 'cancelled', None  # The private session is retired before terminal delivery.
                if not cancelling:
                    native.shared.engine.cancel_season_assistant(number)
                    cancelling = True
            try:
                kind, reply = native.replies.get(timeout=.05)
            except Empty:
                continue
            if kind == 'death':
                raise ValueError('The native assistant worker stopped.')
            if not isinstance(reply, dict) or reply.get('request') != number:
                raise ValueError('Unexpected native assistant reply.')
            if kind == 'season_assistant_error':
                return 'error', reply['error']
            if kind == 'season_assistant_cancelled':
                return 'cancelled', None
            if kind != 'season_assistant' or reply.get('action') != action:
                raise ValueError('Unexpected native assistant action.')
            selection = reply['selection']
            if (selection['country'], selection['manager']) != self._manager:
                raise ValueError('The recommendation belongs to a different manager.')
            if not selection['allowed']:
                return 'refused', selection
            if not cancelling:
                return ('prepared' if action == 'prepare' else 'committed'), reply
            # An offer queued before cancellation is stale. Wait for the acknowledged abort.
