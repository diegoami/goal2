"""[designed: T332] The watched bridge of a native standalone friendly (`native_friendly`).

It is the watched bridge (`WatchedJobs`) that S17's controller drives, with two differences:

- the engine opens the owner's `template_bytes`, which hold the native friendly's document (`native_friendly.document`),
  as it is, not a session save of the state and a template;
- the completion publishes nothing: the friendly is never a career and nothing is saved, so the owner's state stays the
  new game's, and only the outcome (the result, the events) is kept, as `outcome`.
"""
from __future__ import annotations

import copy
import secrets

from goal2.game.watched_jobs import WatchedJobs
from goal2.game.watched_publication import WatchedJob


class _Done:
    """A completion with nothing to compute."""
    ready = True
    error = None

    def __init__(self, outcome):
        self.outcome = outcome

    def run(self):
        return None


class NativeFriendlyPublication:
    """Begins one friendly at a time and publishes nothing into the owner."""

    def __init__(self, owner):
        self.owner = owner
        self._pending = None
        self._preparation = None

    def begin(self, fixture):
        if self._pending is not None:
            raise ValueError('a watched job is already pending')
        job = WatchedJob(secrets.token_hex(24), copy.deepcopy(self.owner.state), copy.deepcopy(fixture))
        self._pending = job.token
        return job

    def _check(self, token):
        if self._pending is None or token != self._pending:
            raise ValueError('unknown or consumed watched completion token')

    def prepare_completion(self, token, outcome):
        self._check(token)
        if self._preparation is not None:
            raise ValueError('watched completion is already preparing')
        self._preparation = _Done(outcome)
        return self._preparation

    def publish_prepared(self, token, preparation):
        self._check(token)
        if preparation is not self._preparation:
            raise ValueError('unknown or consumed watched completion preparation')
        self.cancel()
        return None

    def cancel(self):
        self._pending = None
        self._preparation = None


class NativeFriendlyJobs(WatchedJobs):
    _encoder = staticmethod(lambda state, document: bytes(document))

    def __init__(self, owner, *, command=None):
        if getattr(owner, '_watched_jobs', None) is not None:
            raise ValueError('active game already has a watched bridge')
        owner._watched_jobs = self
        self._setup(owner, NativeFriendlyPublication(owner), command)
