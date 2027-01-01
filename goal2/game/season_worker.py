"""[designed: T170o/#735] Child-owned season operations on the existing engine pipe.

[confirmed: T170b/T170n] The session and PrematchSeam retain the actual route Match.
No window policy, reconstructed Match, private engine writes or implicit answers.
"""
from copy import deepcopy
from dataclasses import asdict
from secrets import token_hex

from goal2.game.season import SeasonSession, canonical_hash
from goal2.game.prematch_seam import PrematchSeam

FIELDS = {'open': {'state', 'keys', 'watch'}, 'advance': set(), 'press': set(), 'observe': set(),
          'configure': {'captain', 'substitutions','frames','post_match_review','extra_players'}, 'next': {'count'},
          'answer': {'decision', 'answer', 'half_time_edit', 'choice_answer', 'pause_edit', 'substitution_edit',
                     'extra_time_edit'},
          'preview': {'decision'}, 'stopped_preview': {'decision'},
          'pause': set(), 'quick': set(), 'completed_preview': set(), 'watched_preview': set(), 'resume': set(), 'discard': set()}
ANSWER_FIELDS = {'substitutions', 'tactics', 'positions', 'marking', 'own_tactics',
                 'quick', 'speed', 'shootout_order', 'taker', 'edit_only',
                 'request_substitution', 'opportunity', 'captain', 'post_match_exit', 'names'}


class SeasonRequestError(ValueError):
    """A known pure request-validation refusal; the session stays held."""


def validate_request(header):
    action = header.get('action')
    if (header.get('op') != 'season' or type(header.get('request')) is not int
            or header['request'] < 1 or not isinstance(action, str) or action not in FIELDS
            or set(header) - ({'op', 'request', 'action'} | FIELDS[action])):
        raise SeasonRequestError('invalid season request')
    if action in ('preview','stopped_preview') and (type(header.get('decision')) is not int or header['decision'] < 1):
        raise SeasonRequestError('preview needs a positive decision number')
    if action=='configure' and type(header.get('frames',False)) is not bool:
        raise SeasonRequestError('frames must be boolean')
    if action == 'configure' and type(header.get('post_match_review', False)) is not bool:
        raise SeasonRequestError('post_match_review must be boolean')
    if action == 'configure' and 'extra_players' in header:
        # [designed: T335] the selected extra places of a 22-place squad: the sealed engine takes up to four distinct player words; the host
        # holds at most two (native_extended.CAPACITIES is 20 or 22), so the looser bound here is the engine's own, not a squad size
        extras = header['extra_players']
        if (type(extras) is not list or not 1 <= len(extras) <= 4 or len(set(extras)) != len(extras)
                or any(type(word) is not int or not 1 <= word <= 3060 for word in extras)):
            raise SeasonRequestError('extra_players must be one to four distinct player words')
    if action == 'answer' and 'half_time_edit' in header and header['half_time_edit'] is not True:
        raise SeasonRequestError('half_time_edit must be true when supplied')
    if action == 'answer' and 'choice_answer' in header:
        if header['choice_answer'] is not True or 'half_time_edit' in header:
            raise SeasonRequestError('choice_answer must be true and separate from edits')
    if action == 'answer' and 'pause_edit' in header:
        if header['pause_edit'] is not True or {'half_time_edit', 'choice_answer'} & header.keys():
            raise SeasonRequestError('pause_edit must be true and supplied by itself')
    if action == 'answer' and 'substitution_edit' in header:
        if header['substitution_edit'] is not True or {'half_time_edit', 'choice_answer', 'pause_edit'} & header.keys():
            raise SeasonRequestError('substitution_edit must be true and supplied by itself')
    if action == 'answer' and 'extra_time_edit' in header:
        if header['extra_time_edit'] is not True or {'half_time_edit', 'choice_answer', 'pause_edit',
                                                    'substitution_edit'} & header.keys():
            raise SeasonRequestError('extra_time_edit must be true and supplied by itself')
    return action


class SeasonWorker:
    def __init__(self, *, prematch_factory=PrematchSeam):
        self.session = None
        self._prematch_factory = prematch_factory
        self._reset_match()
        self._decision_number = 0
        self._assistant_instance = token_hex(16)
        self._assistant_request = 0
        self._assistant_proposal = None

    @property
    def assistant_pending(self):
        return self._assistant_proposal is not None

    def assistant(self, header, *, check_cancel=None):
        """[designed: T183g/#1000] Own a staged proposal across numbered worker requests."""
        action, number = header.get('action'), header.get('request')
        field = 'input_hash' if action == 'prepare' else 'proposal'
        fields = {'op', 'request', 'action', field}
        prepared_page = header.get('prepared_page', False)
        extra_places = header.get('extra_places', 0)
        if action == 'prepare' and 'prepared_page' in header:
            fields.add('prepared_page')
        if action == 'prepare' and 'extra_places' in header:
            fields.add('extra_places')
        if (header.get('op') != 'season_assistant' or action not in ('prepare', 'commit', 'abort')
                or set(header) != fields or type(prepared_page) is not bool
                or type(extra_places) is not int or extra_places not in (0, 2)
                or type(number) is not int or number <= self._assistant_request):
            raise SeasonRequestError('invalid or stale native assistant request')
        self._assistant_request = number
        if self.session is None:
            raise SeasonRequestError('explicitly open a season before requesting the assistant')
        if action == 'prepare':
            return self._prepare_assistant(number, header['input_hash'], check_cancel, prepared_page, extra_places)

        binding = header['proposal']
        if self._assistant_proposal is None or not isinstance(binding, dict):
            raise SeasonRequestError('the native assistant needs its current proposal')
        expected, proposal = self._assistant_proposal
        if (binding.keys() != expected.keys()
                or any(type(binding[key]) is not type(value) or binding[key] != value for key, value in expected.items())):
            raise SeasonRequestError('native assistant proposal binding differs')
        result = dict(request=number, action=action, proposal=dict(expected))
        if action == 'commit':
            accepted = self.session.commit_twenty(proposal)
            result.update(selection=accepted['selection'], observation=asdict(accepted['observation']),
                          state=self.session.state)
        else:
            self.session.abort_twenty(proposal)
        self._assistant_proposal = None
        return result

    def _prepare_assistant(self, number, input_hash, check_cancel, prepared_page, extra_places=0):
        if self.assistant_pending:
            raise SeasonRequestError('resolve the staged assistant proposal first')
        if type(input_hash) is not str or input_hash != self.session.observe().output_hash:
            raise SeasonRequestError('native assistant input hash differs from the live boundary')
        prepared = self.session.prepare_twenty(check_cancel, prepared_page=prepared_page, extra_places=extra_places)
        proposal = prepared['proposal']
        result = dict(request=number, action='prepare', selection=prepared['selection'],
                      observation=asdict(prepared['observation']), proposal=None, state=prepared['state'])
        if proposal is not None:
            binding = dict(asdict(proposal), worker=self._assistant_instance, prepare_request=number)
            self._assistant_proposal = (binding, proposal)
            result['proposal'] = dict(binding)
        return result

    def _reset_match(self):
        self.seam = self.stream = None
        self.decision = None
        self.exhausted = False
        self.frames=False;self.frame_sequence=0;self.frame_watermark=0;self.event_count=0
        self.interval = False   # [T401] the last event read is a computer match's half time

    def close(self):
        from goal2.game.rust_match import discard
        if self.session is not None:
            discard(self.session.pending_match)
        self.session = None
        self._reset_match()

    def dispatch(self, header):
        action = validate_request(header)
        if self.assistant_pending and action != 'observe':
            raise SeasonRequestError('resolve the staged assistant proposal first')
        result = {'request': header['request'], 'action': action}
        if action == 'discard':
            self.close()
            return result
        if action == 'open':
            # Construct/validate before replacing the current holding.
            keys = header.get('keys')
            if 'watch' in header:
                # [designed: T355, #570] The player's ticks answer the watch question (`watch_keys.WatchKeys`): the host asks
                # for it when it can show a computer match; an explicit key policy and the flag are not both given.
                if header['watch'] is not True or keys is not None:
                    raise SeasonRequestError('watch must be true and without a key policy')
                from goal2.game.watch_keys import WatchKeys
                keys = WatchKeys()
            session = SeasonSession(header.get('state'), keys=keys)
            self.close()
            self.session = session
        elif self.session is None:
            raise SeasonRequestError('no season is open; explicitly open a state/2')
        session = self.session
        observation = None
        if action in ('advance', 'press'):
            if session.pending_match is not None:
                raise SeasonRequestError(f'complete and resume the held match before {action}ing')
            # [designed: T303] advance keeps refusing a press pause as a pure refusal; only
            # press carries the three statuses the Play pre-step can leave (T170ci).
            if action == 'advance' and session.observe().status in SeasonSession.PRESS_PAUSES:
                raise SeasonRequestError('this boundary ended before its round; the Play action needs press')
            observation = session.press() if action == 'press' else session.advance()
            self._reset_match()
        elif action in ('configure', 'next', 'answer', 'preview', 'stopped_preview', 'completed_preview', 'watched_preview',
                        'pause', 'quick', 'resume'):
            match = session.pending_match
            if match is None:
                raise SeasonRequestError('no season match is pending')
            if action == 'configure':
                if self.seam is not None or self.stream is not None:
                    raise SeasonRequestError('the held match is already configured')
                if getattr(match, 'side', 0) is None:
                    # [designed: T356, #570; confirmed: T146's probe of #570] A computer match the player asked to watch has no managed
                    # side, no pre-match decision and no edits: only the tick stops (frames) can be declared.
                    if set(header) - {'op', 'request', 'action', 'frames'}:
                        raise SeasonRequestError('a watched computer match takes only the frames flag')
                    match.configure_route_entry(ticks=header.get('frames', False))
                    self.frames = header.get('frames', False)
                    self.stream = iter(match.events())
                    return deepcopy(dict(result, watched=True))
                extras = header.get('extra_players')
                if extras:
                    # [designed: T335] the Play pre-step (retirements, the finals squad) may have taken a selected extra
                    # out of the made pool since the campaign state: the engine plays those that are still in it
                    pool, core = set(match._pool()), set(match._squad(match.opts['managed']))
                    extras = [word for word in extras if word in pool and word not in core] or None
                self.seam = self._prematch_factory(match, captain=header.get('captain'),
                                         substitutions=header.get('substitutions'),frames=header.get('frames',False),
                                         post_match_review=header.get('post_match_review',False),
                                         extra_players=extras)
                self.frames=header.get('frames',False)
                self.stream = iter(match.events())
            elif action == 'next':
                count = header.get('count', 32)
                if type(count) is not int or not 1 <= count <= 32:
                    raise SeasonRequestError('season event count must be 1..32')
                if self.stream is None or self.decision is not None:
                    raise SeasonRequestError('configure the match and answer its waiting decision first')
                events = []
                frames=[]
                self.interval = False
                for _ in range(count):
                    try:
                        event = next(self.stream)
                    except StopIteration:
                        self.exhausted = True
                        break
                    if self.frames and event.kind=='tick':
                        from goal2.game.watched_pitch import snapshot,validate
                        frame=snapshot(match,event,self.frame_sequence,self.event_count)
                        validate(frame,self.frame_sequence,self.frame_watermark)
                        frames.append(frame);self.frame_sequence+=1;self.frame_watermark=frame['watermark']
                        continue
                    events.append(asdict(event));self.event_count+=1
                    if getattr(match, 'side', 0) is None and event.kind == 'half_time':
                        # [T401, #1222; confirmed: opengoal2 98663526, pre_half_sequence 0791:9A32] the original waits at the board of a
                        # computer match too, where the engine asks nothing: the batch ends here, so that the board can be read
                        self.interval = True
                        break
                    if event.kind == 'decision':
                        self._decision_number += 1
                        self.decision = self._decision_number
                        break
                result.update(events=events, decision=self.decision, over=match.over,
                              exhausted=self.exhausted)
                if self.frames:result.update(frames=frames,event_count=self.event_count)
            elif action=='pause':
                if self.seam is None or not self.frames or self.exhausted or self.decision is not None:
                    raise SeasonRequestError('pause needs an active sampled match without a waiting decision')
                from goal2.engine.original_match.match import MatchError
                try:match.pause()
                except MatchError as exc:result.update(paused=False,reason=str(exc))
                else:result.update(paused=True)
            elif action == 'quick':
                # [confirmed: goal2-archaeology T148, #756] R in play, with or without a managed side (0791:9372, 92FC); a
                # watched computer match has a stream and no pre-match seam
                if self.stream is None or not self.frames or self.exhausted or self.decision is not None:
                    raise SeasonRequestError('quick needs an active sampled match without a waiting decision')
                from goal2.engine.original_match.match import MatchError
                try: match.quick()
                except MatchError as exc: result.update(quick=False, reason=str(exc))
                else: result.update(quick=True)
            elif action == 'completed_preview':
                # [confirmed: T170ag/a492059d] Current completed records and
                # the recorded whistle board are distinct public reads.
                if (self.seam is None or self.stream is None or not match.over or not self.exhausted
                        or self.decision is not None or match.waiting is not None):
                    raise SeasonRequestError('completed preview needs the drained completed match')
                from goal2.game.completed_view import completed_result_hash
                current=match.records_after();completed=deepcopy(match.result())
                result.update(state=current,result=completed,preview=dict(schema='goal2/completed-preview/1',
                    managed_country=match.opts['managed'],event_count=self.event_count,frame_sequence=self.frame_sequence,
                    state_hash=canonical_hash(current),result_hash=completed_result_hash(completed)))
            elif action == 'watched_preview':
                # [designed: T401, #1222] The records and memory of a watched computer match at its half time or its end, where the
                # original draws its board. A pure read, as `completed_preview`. [measured: T401's test] After the half-time event is
                # read in play, every counter and both bars are still the board's.
                if (getattr(match, 'side', 0) is not None or self.stream is None or not (self.interval or (match.over and self.exhausted))):
                    raise SeasonRequestError('watched preview needs a computer match at half time or complete')
                current = match.records_after()
                result.update(state=current, preview=dict(schema='goal2/watched-preview/1', event_count=self.event_count,
                                                          over=match.over, state_hash=canonical_hash(current)))
            elif action == 'stopped_preview':
                # [confirmed: T170ae, archaeology87d92501] Both public reads
                # observe the stopped generator; neither runs it or publishes.
                from goal2.game.stopped_snapshot import CONTEXTS
                if (self.seam is None or self.decision is None
                        or header['decision'] != self.decision or match.waiting is None
                        or match.waiting.get('context') not in CONTEXTS):
                    raise SeasonRequestError('stopped preview needs the current in-match decision')
                current=match.records_after();data=deepcopy(match.waiting)
                result.update(preview=dict(schema='goal2/stopped-preview/1',decision=self.decision,
                    managed_country=match.opts['managed'],state_hash=canonical_hash(current),
                    data_hash=canonical_hash(data)),state=current,data=data)
            elif action == 'preview':
                # [designed: T170s/#746; confirmed: T170r audit, fb6d3093]
                # Read current records without consuming the stopped generator.
                # A preview never changes the session's route-boundary state.
                if (self.seam is None or self.decision is None
                        or type(header.get('decision')) is not int
                        or header['decision'] != self.decision
                        or match.waiting is None or match.waiting.get('context') != 'pre_match'):
                    raise SeasonRequestError('preview needs the current pre-match decision')
                current = match.records_after()
                result.update(preview={'schema': 'goal2/prematch-preview/1',
                                       'decision': self.decision, 'state_hash': canonical_hash(current)},
                              state=current)
            elif action == 'answer':
                answer = header.get('answer')
                if (self.decision is None or type(header.get('decision')) is not int
                        or header['decision'] != self.decision):
                    raise SeasonRequestError('stale or consumed season decision')
                if not isinstance(answer, dict) or set(answer) - ANSWER_FIELDS:
                    raise SeasonRequestError('invalid season answer')
                # [confirmed: T139] Exit belongs only to the current review.
                at_review = (getattr(match, 'waiting', None) or {}).get('context') == 'post_match'
                if at_review or 'post_match_exit' in answer:
                    if not at_review or set(answer) != {'post_match_exit'} or answer['post_match_exit'] is not True:
                        raise SeasonRequestError('post-match review requires an explicit Exit by itself')
                waiting = getattr(match, 'waiting', None) or {}
                if header.get('choice_answer') is True:
                    from goal2.game.native_choice import validate_choice
                    try:
                        validate_choice(waiting, answer)
                    except ValueError as exc:
                        raise SeasonRequestError(str(exc)) from exc
                if header.get('half_time_edit') is True or header.get('substitution_edit') is True:
                    from goal2.game.half_time_edit import validate_edit, validate_substitution
                    from goal2.game.live_marking import worker_marking_targets
                    validate = validate_edit if header.get('half_time_edit') else validate_substitution
                    try:
                        validate(waiting, answer, mark_targets=lambda word: worker_marking_targets(match, word))
                    except ValueError as exc:
                        raise SeasonRequestError(str(exc)) from exc
                if header.get('pause_edit') is True:
                    from goal2.game.live_marking import worker_marking_targets
                    from goal2.game.pause_edit import validate_pause_edit
                    try:
                        validate_pause_edit(waiting, answer, mark_targets=lambda word: worker_marking_targets(match, word))
                    except ValueError as exc:
                        raise SeasonRequestError(str(exc)) from exc
                if header.get('extra_time_edit') is True:
                    from goal2.game.half_time_edit import validate_extra_time
                    try:
                        validate_extra_time(waiting, answer)
                    except ValueError as exc:
                        raise SeasonRequestError(str(exc)) from exc
                answer = deepcopy(answer)
                # [designed: packet JSON] JSON object keys are text, Match expects integer elements.
                for field in ('tactics', 'positions', 'marking', 'own_tactics', 'names'):
                    if field in answer and isinstance(answer[field], dict):
                        try:
                            answer[field] = {int(k): v for k, v in answer[field].items()}
                        except (TypeError, ValueError) as exc:
                            raise SeasonRequestError('invalid season answer element') from exc
                try:
                    match.answer(**answer)
                except ValueError as exc:
                    # [confirmed: goal2-archaeology #754, T147] Personal pause edits are validated before consumption.
                    if (header.get('pause_edit') is True and match.waiting is waiting
                            and ('own_tactics' in answer or 'marking' in answer or 'positions' in answer)):
                        raise SeasonRequestError(str(exc)) from exc
                    # [confirmed: archaeology T133-T137/#715/#717/#720/#722/#724] These input
                    # validations precede guest/replay consumption. A bad roster
                    # pair, position, own/marking value or captain can repair the same decision.
                    if ('captain' in answer or (('substitutions' in answer or 'positions' in answer or 'names' in answer
                                                or 'own_tactics' in answer or 'marking' in answer)
                                               and match.waiting is not None
                                               and match.waiting.get('context') == 'pre_match')):
                        raise SeasonRequestError(str(exc)) from exc
                    raise
                self.decision = None
            else:
                if not match.over or not self.exhausted or self.decision is not None:
                    raise SeasonRequestError('the held match is incomplete or has unread events')
                observation = session.resume(match)
                self._reset_match()
        if action in ('open', 'advance', 'press', 'observe', 'resume'):
            result.update(observation=asdict(observation or session.observe()), state=session.state)
        return deepcopy(result)
