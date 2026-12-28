"""[designed: T170b/#652] Transient ownership of the accepted sealed route.

[confirmed: archaeology 0f9f, original_match/route.py] One play_round call may
hold an ordinary Match; only its own completed Match may resume that call.
This module adds detached observations, not a calendar or match decision policy.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import hashlib
from itertools import count
import json
from threading import Lock

from goal2.engine.original_match import route
from goal2.engine.original_match.image import Image
from goal2.engine.original_match.port.tables import from_record,to_record,TablesError
from goal2.game import engine_tables, rust_match


def canonical_hash(state):
    """[designed: T170b] Hash the canonical JSON form of an accepted state/2."""
    return hashlib.sha256(json.dumps(state,sort_keys=True,separators=(',',':'),ensure_ascii=True,
                                     allow_nan=False).encode('ascii')).hexdigest()


@dataclass(frozen=True)
class SeasonObservation:
    """Detached boundary data; mutable nested values never alias the session.

    Deltas belong only to the advance/resume return that first exposes them.
    observe() is a pure snapshot with empty deltas. Match results retain their
    own pre-tail seeds; rng_words here are the current route boundary's words.
    """
    call_number: int
    status: str
    input_hash: str
    output_hash: str
    played_fixtures: tuple
    news_pages: tuple
    rng_words: tuple


@dataclass(frozen=True)
class TwentyProposal:
    """[designed: T183f/#775] An in-process capability for one staged selection."""
    id: int
    input_hash: str
    output_hash: str


_proposal_ids = count(1)


class SeasonSession:
    """Own state/2, verified tables, persistent keys and a live continuation.

    advance() starts exactly one original call. While it holds a match, the
    caller drives pending_match normally and passes that same object to resume.
    No active-session serialization, automatic team choice or annual advance.
    """
    def __init__(self,state,tables=None,keys=None):
        accepted=engine_tables.load()
        # A caller's mutable Tables object is neither trusted nor retained.
        checked=from_record(to_record(accepted if tables is None else tables))
        if (checked.sha256,checked.ds,checked.code_data)!=(accepted.sha256,accepted.ds,accepted.code_data):
            raise TablesError('season tables differ from the accepted engine tables')
        value=deepcopy(state)
        Image.from_state(value,checked)  # Validate before retaining any state.
        self._tables=checked
        self._state=value
        # [designed: T355, #570] A policy that answers the watch question from the player's ticks is the host's explicit
        # choice (`watch_keys.WatchKeys`, the worker's `open` with `watch`); with none, the route's own default says N.
        self._keys=keys if isinstance(keys,route.Keys) else route.Keys(route.DEFAULT_KEYS if keys is None else keys)
        self._pending=None
        self._continuation=None
        self._status='ready'
        self._call_number=0
        self._input_hash=canonical_hash(value)
        self._fixture_cursor=self._news_cursor=0
        self._mutation = Lock()
        self._staged_twenty = None

    @property
    def state(self):
        return deepcopy(self._state)

    @property
    def pending_match(self):
        """The actual ordinary Match, intentionally retained within this process."""
        return self._pending

    def _observation(self,fixtures=(),pages=(),*,state=None):
        value=self._state if state is None else state
        image=Image.from_state(value,self._tables)
        memory=image.memory;ds=image.DS*16
        words=tuple(int.from_bytes(memory[ds+off:ds+off+2],'little') for off in route.SEEDS.values())
        return SeasonObservation(self._call_number,self._status,self._input_hash,canonical_hash(value),
                                 deepcopy(tuple(fixtures)),deepcopy(tuple(pages)),words)

    def observe(self):
        """Read detached current boundary data without delivering deltas again."""
        return self._observation()

    @contextmanager
    def _mutating(self):
        # [designed: T183f] The callback can observe but cannot reenter an active operation.
        if not self._mutation.acquire(blocking=False):
            raise ValueError('a season operation is already in progress')
        try:
            yield
        finally:
            self._mutation.release()

    def _require_no_proposal(self):
        if self._staged_twenty is not None:
            raise ValueError('commit or abort the staged assistant proposal first')

    def prepare_twenty(self, check_cancel=None, *, prepared_page=False, extra_places=0):
        """[designed: T183f] Return a detached candidate and leave the live boundary intact. [designed: T338] With
        `extra_places` 2 the selection also names the two extra places of a 22-place squad."""
        if type(prepared_page) is not bool:
            raise ValueError('prepared page must be boolean')
        if type(extra_places) is not int or extra_places not in (0, 2):
            raise ValueError('additional assistant places must be 0 or 2')
        with self._mutating():
            return self._prepare_twenty(check_cancel, prepared_page=prepared_page, extra_places=extra_places)

    def _prepare_twenty(self, check_cancel, *, prepared_page=False, extra_places=0):
        self._require_no_proposal()
        if (self._status not in ('ready','complete') or self._pending is not None
                or self._continuation is not None):
            raise ValueError('the assistant needs a completed manager boundary without a held match')
        if check_cancel is not None and not callable(check_cancel):
            raise ValueError('assistant cancellation must be a callback')
        from goal2.game.best_twenty import recommend
        options = {}
        if check_cancel is not None:
            options['check_cancel'] = check_cancel
        if prepared_page:
            options['prepared_page'] = True
        if extra_places:
            options['extra_places'] = extra_places
        answer = recommend(deepcopy(self._state), **options)
        allowed=answer['allowed']
        if type(allowed) is not bool:
            raise ValueError('invalid assistant completion')
        selection=deepcopy(dict(allowed=allowed,refusal=answer['refusal'],
                                country=answer['country'],manager=answer['manager'],
                                changed=answer['changed'] if allowed else False,
                                recruited=answer['recruited'] if allowed else []))
        if extra_places:   # [designed: T338] the original's strength scores over the pool the new twenty leaves
            selection['extra_squad']=list(answer['extra_squad']) if allowed else [None]*extra_places
        if not allowed:
            if check_cancel is not None:
                check_cancel()
            return dict(selection=selection, observation=self.observe(), proposal=None, state=None)

        candidate = deepcopy(answer['state'])
        observation = self._observation(state=candidate)
        proposal = TwentyProposal(next(_proposal_ids), canonical_hash(self._state), observation.output_hash)
        prepared = dict(selection=selection, observation=observation, proposal=proposal, state=candidate)
        detached = deepcopy(prepared)
        if check_cancel is not None:
            check_cancel()
        self._staged_twenty = prepared
        return detached

    def _matching_twenty(self, proposal):
        prepared = self._staged_twenty
        if (prepared is None or type(proposal) is not TwentyProposal or type(proposal.id) is not int
                or type(proposal.input_hash) is not str or type(proposal.output_hash) is not str
                or proposal != prepared['proposal'] or proposal.input_hash != canonical_hash(self._state)):
            raise ValueError('the assistant proposal does not match the current season boundary')
        return prepared

    def commit_twenty(self, proposal):
        """[designed: T183f] Retain the private candidate once and return its accepted observation."""
        with self._mutating():
            return self._commit_twenty(proposal)

    def _commit_twenty(self, proposal):
        prepared = self._matching_twenty(proposal)
        result = dict(selection=prepared['selection'], observation=prepared['observation'])
        self._state = prepared['state']
        self._staged_twenty = None
        return result

    def abort_twenty(self, proposal):
        """[designed: T183f] Discard the matching proposal and keep the current boundary."""
        with self._mutating():
            self._matching_twenty(proposal)
            self._staged_twenty = None

    def select_twenty(self):
        """[designed: T183e/T183f] Apply synchronously with the existing result format."""
        with self._mutating():
            prepared = self._prepare_twenty(None)
            if prepared['proposal'] is not None:
                return self._commit_twenty(prepared['proposal'])
            return dict(selection=prepared['selection'], observation=prepared['observation'])

    def _arm(self,value):
        arm=getattr(self._keys,'arm',None)
        if arm is not None:arm(value,self._tables)

    def _accept(self,step,new_call=False,input_hash=None):
        # Upstream observations are shallow. Copy every nested published value.
        value=deepcopy(step.state)
        fixtures=deepcopy(step.played_fixtures)
        pages=deepcopy(step.news_pages)
        fixture_start=0 if new_call else self._fixture_cursor
        page_start=0 if new_call else self._news_cursor
        if new_call:
            self._call_number+=1
            self._input_hash=input_hash
        self._state=value
        self._status=step.status
        # [designed: owner, 2026-12-28, step 6] the engine of the pending match: Rust's face on it when installed (rust_match)
        self._pending=(None if step.match is None
                       else rust_match.wrap(step.match,step.continuation.pending_context))
        self._continuation=step.continuation
        self._fixture_cursor=len(fixtures)
        self._news_cursor=len(pages)
        return self._observation(fixtures[fixture_start:],pages[page_start:])

    def advance(self):
        with self._mutating():
            self._require_no_proposal()
            if self._status not in ('ready','complete'):
                raise ValueError('complete the pending match and resume its original call first')
            value=deepcopy(self._state)
            input_hash=canonical_hash(value)
            self._arm(value)
            step=route.play_round(value,self._tables,self._keys)
            return self._accept(step,new_call=True,input_hash=input_hash)

    # [designed: T170ci/#705] The statuses a press can leave besides a played round: the retirement scan or the
    # finals-squad news ended it before play_round (upstream T140), or it moved to the next manager.
    PRESS_PAUSES=('retirements','finals_news','next_manager')

    def press(self):
        """One press of the manager menu's Play action, the original's own order (retirement scan, finals-squad
        news, then play_round for the last manager): see route.play_action. A press that ends before the round
        (status 'retirements', 'finals_news' or 'next_manager') leaves a boundary the next press() starts from;
        advance() and the assistant refuse it, since they know only a completed round. A match is resumed as for
        advance()."""
        with self._mutating():
            self._require_no_proposal()
            if self._status not in ('ready','complete')+self.PRESS_PAUSES:
                raise ValueError('complete the pending match and resume its original call first')
            value=deepcopy(self._state)
            input_hash=canonical_hash(value)
            self._arm(value)
            step=route.play_action(value,self._tables,self._keys)
            return self._accept(step,new_call=True,input_hash=input_hash)

    def resume(self,match):
        with self._mutating():
            self._require_no_proposal()
            # Reject before entering the backend, changing counters or consuming keys.
            if self._status!='match' or self._pending is None or match is not self._pending:
                raise ValueError('foreign or already consumed season match')
            if not match.over:
                raise ValueError('season match is incomplete')
            step=route.resume_round(self._continuation,rust_match.resumable(match))
            return self._accept(step)
