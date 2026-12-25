"""[designed: T396] What the match day's screens read of a native match and need no window library for: the desktop's S14 to S20 and the web
app (goal2/webapp/match.py) use the same. Moved unchanged out of goal2/ui's squad_card, s17_pitch, match_day, s18_stop, native_half_time,
native_pitch, held_prematch and native_desk; what they need, and the names their importers use, stay importable there.
"""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

from goal2.core.views import Memory
from goal2.engine.original_match.image import Image
from goal2.game.player_card import card as player_card

# [confirmed: goal2-archaeology F030 at 1bd066ca, 0791:E80D] The kinds the original asks "Do you want to watch this
# match?" for at the second stage whatever the fixture's mark: 8, 200, 201, 203, and 101, 103 when the second
# country's continent has a manager. The managed country's friendlies and qualifiers are never asked (T156-R1 steps
# 42, 264); the first stage asks only for a marked fixture of two computer sides.
WATCH_ASKED = (8, 200, 201, 203)
WATCH_ASKED_MANAGED_CONTINENT = (101, 103)


def full_name(model, word):
    """[confirmed: F008] The card's name: the initial and the surname (renames applied, T92)."""
    goaldat = model.goaldat
    initial = goaldat.player_initials[word] if word < len(goaldat.player_initials) else ""
    return (initial + " " if initial else "") + goaldat.player_names[word]


def suggested_captain(state):
    """The original's best leader in the eleven, as T143 picks it (`best_leader`), on the Python route's records; None
    when nobody is available: the original then picks at kick-off [designed: T143]."""
    eleven = set(state.starting_eleven or state.managed_squad[:11])
    return best_leader(state.players, [w for w in state.managed_squad if w in eleven])


def best_leader(players, eleven):
    """T143's rule over player records: the eleven in squad order, the available players (positive signed energy,
    status elements 8, 6 and 3 clear), leadership the Pascal remainder of (rating - profile) / 8 as a word, halved
    below 21, the first of equals [derived: F029, archaeology 2ec0fff4; 0791:1F3C, 1771:3216; goal2/core/views.py
    `_captain_recommendation`, which reads the same records from the Core's memory and needs Unicorn to import]."""
    best_word, best = None, 0xFFFF
    for word in eleven[:11]:
        player = players[word]
        energy = player[0x0E] - 256 if player[0x0E] > 127 else player[0x0E]
        if energy <= 0 or any(player[0x10] >> (element - 1) & 1 for element in (8, 6, 3)):
            continue
        difference = player[3] - player[5]
        leadership = (difference - int(difference / 8) * 8) & 0xFFFF
        if player[1] < 21:
            leadership //= 2
        if (best - 0x10000 if best > 0x7FFF else best) < 0 or best < leadership:
            best_word, best = word, leadership
    return best_word


def asks_watch(model, fixture):
    """Whether the original asks *Do you want to watch this match?* before this managed fixture. [confirmed: F030]"""
    if fixture.kind in WATCH_ASKED:
        return True
    return (fixture.kind in WATCH_ASKED_MANAGED_CONTINENT
            and model.continent(fixture.side_b) == model.continent(model.state.managed_country))


def substitution_text(model, decision):
    """The SUBSTITUTION OPPORTUNITY's detail: who is injured, or the substitutions asked for at a pause.
    [confirmed: the kit's Match._on_notice: the original offers the notice after an injury or a requested
    substitution (0791:8062)]"""
    data = decision.data
    injured = [w for w in data.get("injured") or [] if w in (data.get("eleven") or [])]
    parts = []
    if injured:
        parts.append(", ".join(full_name(model, w) for w in injured) + (" is" if len(injured) == 1 else " are")
                     + " injured.")
    if data.get("requested"):
        parts.append("Your requested substitutions can be made now.")
    if data.get("refused"):
        # [confirmed: the kit's Match._on_menu] the original refused the eleven: offered again, with its message
        parts.append(f"The original refused the eleven: {data['refused']}.")
    return " ".join(parts) or "Your side may make a substitution."


def stopped_card(state, data, view, word):
    """[confirmed: goal2-archaeology static/goal-exe/named/seg_1771_03.c, 1771:42BC; mark-named-opponent.png] A player's card at a
    verified stop, with the man he marks by name: one routine draws it on every page of the original. [T388] It was the bench's alone;
    the taker's page said *Protect zone P* for a named man."""
    player = player_card(state, word, data, in_match=True)   # [T380]
    if word in view.squad and view.record(word)[6] >= 2:
        target = view.marking_word(word)
        if 0 < target < len(data.player_names):
            protected = ' P' if view.record(word)[16] & 0x40 else ''
            # [designed: owner playtest, 2026-12-20] the marked opponent's role code in brackets, as the squad
            # strip prints it (roles.role), with the name the card already showed.
            from goal2.game import roles
            code = roles.role(state, view.record(target)[6])[0]
            role = f' ({code})' if code != '?' else ''
            player['mark'] = f'{data.player_initials[target]} {data.player_names[target]}{role}{protected}'
    return player


class NativeRoundIdentity:
    """[designed: T170bc] Names and manager identity for the retained round's screens."""

    def __init__(self, data, view, name_intent):
        self.goaldat = data
        self.name_intent = name_intent
        self.state = SimpleNamespace(managed_country=view.team.country,
                                     manager_name=view.manager.name, player_renames={})

    def rename_player(self, *_):
        raise ValueError('Player renaming is unavailable during a native round.')


def watched_state(image, identities):
    """[designed: T356, #570] Decoder-only state of a watched computer match: both squads and the roles come from the route
    boundary's own memory, the names and renames from the career's identity (the pre-match view does this for a managed match)."""
    from goal2.game.state import GameState
    managed = image.managed_countries()[0]
    squad = list(image.squad(managed))
    countries = list(image.countries())
    state = GameState(list(image.players()), countries, managed, squad, image.rd(0x7B62), image.rd(0x8336), {}, b'',
                      image.memory_component(), starting_eleven=squad[:11], country_tactics=countries[managed][0x2D])
    state.player_renames = deepcopy(identities.player_renames)
    state.manager_name = identities.manager_name
    return state


def lineups(state, sides, name):
    """[T386, #1194] Both sides' formation and eleven as the match menu lists them (`MenuScreen._lineup`), for the goals saved
    from a watched match. [confirmed: F008, F024] The first eleven words of a country's record are its eleven."""
    from goal2.game import roles
    codes, lines = roles.tables(state)
    result = {}
    for side, country in enumerate(sides):
        record = state.countries[country]
        eleven = [int.from_bytes(record[2 * k:2 * k + 2], 'little') for k in range(11)]
        positions = [state.players[word][6] for word in eleven]
        formation = '-'.join(str(sum(1 for p in positions if p < 14 and lines[p] == line)) for line in (1, 2, 3))
        result[str(side)] = (formation, [(codes[p] if p < 14 else '?', name(word)) for word, p in zip(eleven, positions)])
    return result


class NativeEventNames:
    """[designed: #1144] Rename only the presentation copy of a native match event."""

    def __init__(self, image, goaldat, driver):
        from goal2.desktop.core_names import NamesPolicy
        from goal2.engine.original_match.image import names_and_templates

        self.driver = driver
        self.kickoff = Memory(image)
        self.policy = NamesPolicy(goaldat) if goaldat is not None else None
        self.templates = () if self.policy is None else names_and_templates(
            self.kickoff.read_bytes, image.DS, image.far)[1]
        self._memory = self._resolver = None

    def names(self, word):
        memory = self.driver.names_memory
        if self._resolver is None or self._memory is not memory:
            self._memory = memory
            self._view = self.kickoff if memory is None else Memory(Image.from_memory_component(memory))
            if self.policy is not None:
                self._resolver = self.policy.resolver(self._view, self.driver.name_intent)
        original = self._view.raw_player_name(word)
        return original, original if self._resolver is None else self._resolver(word, original)

    def event(self, event):
        from goal2.engine.original_match.image import N_PLAYERS
        from goal2.game.pool_names import FIRST

        rendered = deepcopy(event)
        data = rendered['data']
        if event['kind'] == 'commentary':
            players, template = data.get('players'), data.get('template')
            if (isinstance(players, (list, tuple)) and len(players) == 2
                    and type(template) is int and 0 <= template < len(self.templates)):
                text = self.templates[template]
                # [confirmed: Match._flush, commentary ring] Unused player words need not identify a player.
                named = [(marker, word) for marker, word in zip(('\x01', '\x02'), players) if marker in text]
                if (all(type(word) is int and 0 <= word < N_PLAYERS for _, word in named)
                        and any(word >= FIRST for _, word in named)):
                    for marker, word in named:
                        surname = self.names(word)[1].partition(' ')[2] if word else ''
                        text = text.replace(marker, f' {surname} ')
                    data['text'] = ' '.join(text.split())
        else:
            for id_field, name_field in (('player', 'name'), ('off', 'off_name'), ('on', 'on_name')):
                word = data.get(id_field)
                if type(word) is int and FIRST <= word < N_PLAYERS and name_field in data:
                    original, shown = self.names(word)
                    if data[name_field] == original.partition(' ')[2]:
                        data[name_field] = shown.partition(' ')[2]
        return rendered


def next_player_tactic(view, word, line):
    """[confirmed: F010, 1771:4B61, 1771:49B8] The edit that steps a line of a player's own tactics (S09) at a verified stop: 1 to 4 from the
    team's to his own two and back, 5 to the next man he can mark, the protected zone first; None when the line cannot step."""
    if line > 4:
        targets = view.marking_targets(word)
        if not targets:
            return None
        current = view.marking_word(word)
        inherited = view.snapshot.data['context'] == 'pause' and not view.record(word)[16] & 0x40
        value = targets[(targets.index(current) + 1) % len(targets)] if not inherited and current in targets else targets[0]
        return {'marking': {word: value}} if inherited or current != value else None
    byte = view.record(word)[15]
    personal = bool(byte & (1 << (line + 3)))
    value = (None if byte & (1 << (line - 1)) else True) if personal else False
    return {'own_tactics': {word: {line: value}}}


class SubstitutionOffers:
    """[T388] Which substitution offers a match after R passes. Its user has `quick` and `driver`, the match's NativeMatchDriver."""

    _offers_from = 0        # the answers given up to the last shown offer's

    def passes_offer(self, data):
        """[designed: owner playtest, #1202; T388] After R an ordinary substitution offer is passed at once, with no notice and no wait.

        [confirmed: goal2-archaeology static/goal-exe/named/seg_0791_08.c, 0791:8062 `check_substitutions`; seg_0791_12.c, 0791:D733] the
        original offers a substitution while its request byte DS:9B40 is set, at each dead ball of a watched half and at each
        minute without a goal of a quick one; a pass leaves the byte set, so a quick result asks again every minute. [confirmed:
        seg_0791_07.c, 0791:7FCF `timed_notice`] With no key it plays on by itself after the notice's time, which is the answer
        given here: the match is the original's, without the waits. Two offers are still shown: a missing goalkeeper, whose menu
        8062 opens whatever the key, and [designed: owner, 2026-12-23, #1204] the first one after the player's own request, made
        before R or after it, for the original's time. An injury's offers are passed."""
        return (self.quick and data.get('context') == 'substitution_opportunity' and data.get('keeper_unavailable') is False
                and not self._own_request())

    def _own_request(self):
        """Whether the player asked for a substitution and has not been shown an offer, changed the team or cancelled since."""
        for _, values in reversed(self.driver.choices[self._offers_from:]):
            if values.get('substitutions'):
                return False
            if 'request_substitution' in values:
                return values['request_substitution']
        return False

    def offer_answered(self):
        """A shown offer was answered: after R, the next ones are passed until the player asks again."""
        self._offers_from = len(self.driver.choices)


class HeldModel:
    held_prematch=True

    def __init__(self,flow,owner):
        self.flow,self.owner=flow,owner
        self._last=flow.controller.view;self._named=None

    @property
    def snapshot(self):
        if self.flow.controller.view is not None:self._last=self.flow.controller.view
        return self._last

    @property
    def state(self):
        state = self.snapshot.display_state(self.owner.state)
        extras = self.snapshot.extras
        state.squad_capacity = max(self.flow.squad_capacity, 20 + len(extras))
        state.extra_squad = list(extras) + [None] * (state.squad_capacity - 20 - len(extras))
        return state

    @property
    def goaldat(self):
        """[designed: T349, #1133] The owner's GOAL.DAT with every player's name and initial read from the held view's
        memory, so a rename of the native squad or pool screen (T341/T342) shows here: the screens format names through
        `model.goaldat`. Country names and the rest stay the file's. Read once per snapshot object (an edit's reply is a
        new one) and per owner GOAL.DAT. A rename the owner itself holds (`owner.state.player_renames`) is laid over."""
        snapshot=self.snapshot
        base=getattr(self.owner, "_goaldat", None) or self.owner.goaldat
        cached=self._named
        if cached is None or cached[0] is not snapshot or cached[1] is not base:
            from dataclasses import replace
            from goal2.game.memory_names import overlay
            value=overlay(base,snapshot.display_state().mem,explicit=getattr(self.flow, 'name_intent', None))
            renames=getattr(self.owner.state,'player_renames',None)
            if renames:
                names=list(value.player_names)
                for word,name in renames.items():names[word]=name
                value=replace(value,player_names=names)
            cached=self._named=(snapshot,base,value)
        return cached[2]

    @property
    def held_block_reason(self):
        c=self.flow.controller
        return '' if c.status=='ready' else ('Applying changes. Please wait.' if c.pending else c.message or 'This held session is not ready.')

    @property
    def team_tactics(self):return self.snapshot.countries[self.snapshot.managed_country][0x2D]

    @property
    def team_context(self):return self.snapshot.team_context

    @property
    def live_records(self):return {w:self.snapshot.record(w) for w in self.words() if w}

    @property
    def injured(self):return {w for w in self.words() if w and self.snapshot.record(w)[14]==0}

    @property
    def eleven(self):return self.snapshot.eleven

    def words(self):return [*self.snapshot.squad, *self.snapshot.extras]

    def position(self,w):return self.snapshot.record(w)[6]

    def can_mark(self,w):return self.snapshot.can_mark(w)

    def view(self):
        from goal2.game import roles
        state=self.state;table=roles.tables(state)
        return {'country_name':self.goaldat.country_names[state.managed_country],
                'squad_slots': [*state.managed_squad, *state.extra_squad],
                'players':[dict(id=w,role=roles.role(state,self.position(w),cache=table)[0],
                                line=roles.role(state,self.position(w),cache=table)[1]) for w in self.words()]}

    def pool_view(self,*,query='',position=None):
        from goal2.game import roles
        from goal2.game.campaign_pool import fold
        state=self.state;table=roles.tables(state);rows=[]
        for w in self.snapshot.pool:
            if not w or w in self.snapshot.extras:continue
            raw=self.snapshot.record(w);name=self.goaldat.player_names[w]
            if fold(query) not in fold(name) or (position is not None and raw[6]!=position):continue
            role,line=roles.role(state,raw[6],cache=table)
            rows.append(dict(id=w,name=name,position=raw[6],role=role,line=line))
        return {'reserves':rows}  # no guessed legacy pool permission

    def own_pick(self,w):
        """[measured: T312, the sealed engine under PyPy; confirmed: goal2-archaeology docs/engine-study/marking.md,
        1771:3EF8] The match's own mark at the pre-match stop: the opponent the engine picks for an unprotected player
        of role 2 or more. None without one: the bench, a keeper or sweeper, a protected choice, a zonal team."""
        raw=self.snapshot.record(w);target=self.snapshot.marking_word(w)
        return target if target and raw[6]>=2 and not raw[16]&64 else None

    def _mark_name(self,w):
        """The opponent the card's mark row names and whether the manager chose him; ('', False) where the engine
        picks nobody (the team's label stays)."""
        if w in self.snapshot.squad and self.snapshot.record(w)[6]>=2:
            target=self.snapshot.marking_word(w)
            if target:
                return full_name(self, target), bool(self.snapshot.record(w)[16] & 0x40)
        return '', False

    def _mark_code(self,w):
        """[designed: owner playtest, 2026-12-20] The marked opponent's role code in brackets, as the squad strip prints
        it (`roles.role`), for the card's mark row; '' where the row names nobody."""
        target=self.snapshot.marking_word(w)
        if not target:return ''
        from goal2.game import roles
        code=roles.role(self.state,self.snapshot.record(target)[6])[0]
        return f' ({code})' if code!='?' else ''

    def card(self,w):
        from goal2.game.player_card import card
        value=card(self.state,w,self.goaldat,in_match=True)   # [T380] the pre-match menu runs with the match set up
        name,protected=self._mark_name(w)
        if name:
            value['mark']=name+self._mark_code(w)+(' P' if protected else '')
        return value

    def mark_text(self,w):
        """S09's mark line. [designed: owner playtest, 2026-12-03; T309, T312] It starts at the match's own pick, by
        name, as mark-named-opponent.png shows it in a match. Otherwise the card's word: `<name> P` for a chosen
        opponent, *Protect zone P* for the protected zero, the team's label where the engine picks nobody.
        [designed: owner playtest, 2026-12-20] The line keeps the name alone: mark_role has the role for the line below."""
        name,protected=self._mark_name(w)
        if name:return name+(' P' if protected else '')
        from goal2.game.player_card import card
        return card(self.state,w,self.goaldat)['mark']

    def mark_role(self,w):
        """[confirmed: mark-named-opponent.png, `sweeper` under the mark line; T309] The role of the opponent the mark
        line names, for the line below it, whether he is the engine's pick or the player's choice; '' with none."""
        target=self.own_pick(w)
        if not target and self.snapshot.record(w)[16]&64:
            target=self.snapshot.marking_word(w)
        if not target:return ''
        from goal2.game import roles
        role=self.snapshot.record(target)[6];names=roles.names(self.state)
        return names[role] if 0<=role<len(names) else ''

    def _ready(self):
        if self.held_block_reason:raise ValueError(self.held_block_reason)
        self.flow._refusal=''

    def swap(self, a, b):
        if a in self.snapshot.extras:
            a, b = b, a
        self.exchange(a, b)

    def exchange(self, a, b):
        self._ready()
        if a not in self.snapshot.squad:
            raise ValueError('Change the extra squad places from the desk before opening the match.')
        self.flow.controller.exchange(a, b)

    def set_position(self,w,step):
        self._ready();self.flow.controller.set_position(w,(self.position(w)+step)%14)

    def club_position(self,w):self._ready();self.flow.controller.club_position(w)

    def own_tactic(self,w,element):
        self._ready();current=self.snapshot.own_override(w,element)
        following=False if current is None else True if current is False else None
        self.flow.controller.set_own_tactic(w,element,following)

    def step_mark(self,w):
        self._ready();options=(None,0,*self.snapshot.marking_targets)
        current=self.snapshot.marking_goal(w)
        following=options[(options.index(current)+1)%len(options)] if current in options else None
        self.flow.controller.set_marking(w,following)

    def rename_player(self,w,text):
        """[designed: T351/G6, #1129] F2 at the held bench is the original's own: the engine types the text into its name
        editor on the stopped team menu and the name arrays of the match memory change (checked by `held_rename`). The reply
        is asynchronous, as every held edit: the snapshot, and so `goaldat`, changes when it arrives."""
        self._ready();self.flow.controller.rename_player(w,text)

    def assistant_jobs(self):
        raise ValueError('Ask the assistant before starting this round. Held-match assistant support is pending.')

    def continent(self,country=None):return self.snapshot.countries[country or self.snapshot.managed_country][0x2C]

    @staticmethod
    def home(fixture):
        from goal2.desktop.model import DesktopModel
        return DesktopModel.home(fixture)

    def prematch_kits(self,fixture):
        from goal2.engine.original_match.image import Image
        from goal2.ui.kits import compute
        image=Image.from_memory_component(self.state.mem)
        return compute(lambda off:image.rd(off,1),fixture.side_a,fixture.side_b)
