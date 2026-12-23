"""[designed: T170z/#776] Existing screens over an explicitly owned held session.

The caller owns bootstrap, the exclusive process lease, reply queue and disposal.
This adapter owns presentation only; no legacy Match construction/publication.

[designed: owner playtest, 2026-12-03; T309, T312] S09's mark line over a held pre-match session starts at the match's
own pick, by name with his role on the line below, as it does in a match. [measured: T312, the sealed engine under PyPy]
At the `pre_match` stop `S.MARKING` already holds 1771:3EF8's automatic picks, and they are the game's own: the team
editor's element-8 row clears them and rebuilds the same words. [designed: owner playtest, T375] The S08 card also
shows the assigned opponent when there is one; [designed: owner playtest, 2026-12-20] with his role code in brackets.
"""
from __future__ import annotations
import queue

from PySide6.QtCore import QObject,QTimer

from goal2.ui.match_day import MatchDay,action_replay_setting,asks_watch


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
                from goal2.ui.squad_card import full_name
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


class HeldPrematchFlow(QObject):
    """Bind an already-configured owner session; explicit callbacks keep its lease."""
    asks_watch=staticmethod(asks_watch)
    _settings_path=MatchDay._settings_path
    _settings=MatchDay._settings
    set_replay_auto=MatchDay.set_replay_auto

    def __init__(self,window,owner,controller,fixture,replies,*,on_handoff,on_close,on_tournament,on_stats,
                 watch=None,squad_capacity=20):
        super().__init__(window)
        if controller.status!='ready' or controller.view is None:raise ValueError('held pre-match view is not ready')
        if (fixture.side_a,fixture.side_b)!=controller.view.sides:raise ValueError('fixture does not match held sides')
        if owner.state.managed_country!=controller.managed_country:raise ValueError('career belongs to another country')
        if not all(callable(x) for x in (on_handoff,on_close,on_tournament,on_stats)):
            raise ValueError('explicit native session-owner callbacks are required')
        self.window,self.owner,self.controller,self.fixture,self.replies=window,owner,controller,fixture,replies
        self.squad_capacity = squad_capacity
        self.name_intent = dict(getattr(owner, "name_intent", {}))
        self.model=HeldModel(self,owner);self.bench=None;self.watch=watch
        self.on_handoff,self.on_close,self.on_tournament,self.on_stats=on_handoff,on_close,on_tournament,on_stats
        self.replay_auto=action_replay_setting(self._settings())   # [T377] as MatchDay's
        self.closed=False;self.handed_off=False;self._tactics=None;self._refusal=''
        self._seen_view=controller.view;self._seen_status=controller.status;self._seen_message=''
        self.timer=QTimer(self);self.timer.setInterval(20);self.timer.timeout.connect(self.poll)
        window.destroyed.connect(self.close)

    @property
    def message(self):return self.controller.message or self._refusal

    @property
    def kind_name(self):
        from goal2.desktop.model import kind_word
        return kind_word(self.fixture.kind,self.fixture.stage)

    def open(self):
        from goal2.ui.s15_match_menu import MenuScreen
        screen=MenuScreen(self.window,self,'before');screen._held_hash=self.model.snapshot.state_hash
        screen.closing=self.close  # existing Window.closeEvent lifecycle, including a covered menu
        self.timer.start();return self.window.push(screen)

    def refresh_menu(self,menu):
        if self.closed or self.window.current() is not menu:return
        if getattr(menu,'_held_hash',None)==self.model.snapshot.state_hash:return
        from goal2.ui.s15_match_menu import MenuScreen
        fresh=MenuScreen(self.window,self,'before');fresh._held_hash=self.model.snapshot.state_hash
        fresh.closing=self.close
        fresh.restore_navigation(menu)
        # Replace the current frame without invoking an intermediate screen's
        # shown callback (which could reopen a different route).
        self.window.stack.pop();self.window.page.removeWidget(menu);menu.deleteLater()
        self.window.push(fresh)

    def play(self,menu):
        if self.model.held_block_reason:return menu.say(self.model.held_block_reason)
        from goal2.ui.s16_choose import ChooseScreen
        from goal2.ui.s17_pitch import suggested_captain
        view=self.model.snapshot;current=suggested_captain(self.model.state)
        if current not in view.captain_choices:current=next(iter(view.captain_choices),view.eleven[0])
        names=self.model.goaldat.country_names
        return self.window.push(ChooseScreen(self.window,self.model,'captain',view.eleven,current,self.kick_off,
            available=view.captain_choices,computer=None,card_of=self.model.card,   # [T388] the bench's card, with the man he marks
            # [confirmed: t156-043-captain.png, NORWAY versus HOLLAND at Norway; F031 Venue: side B is the home side] [T381]
            match=f'{names[self.fixture.side_b]} v {names[self.fixture.side_a]}'))

    def kick_off(self,captain):
        self._refusal='';self.controller.play(captain=captain)

    def apply_tactic(self,screen,element,value):
        self._tactics=screen;self._refusal=''
        try:self.controller.set_team_tactic(element,value)
        except ValueError as exc:
            screen.pending=False;screen.message=str(exc);screen.refresh();self._tactics=None

    def open_team_tactics(self):
        from goal2.ui.s10_team_tactics import TeamTacticsScreen
        return self.window.push(TeamTacticsScreen(self.window,self.model,answer=self.model,apply=self.apply_tactic))

    def open_tournament(self):return self.on_tournament(self)

    def show_stats(self,menu):return self.on_stats(self,menu)

    def poll(self):
        if self.closed or self.handed_off:return
        old,status,message=self._seen_view,self._seen_status,self._seen_message
        if (self.replies.empty() and self.controller.view is old
                and self.controller.status==status and self.message==message):return
        from goal2.ui.s08_squad import SquadScreen
        from goal2.ui.s09_player_tactics import PlayerTacticsScreen
        screen=self.window.current();received=False
        # Help may cover the editor while the reply arrives. Preserve the
        # editor's word, rather than an index in the old native sort order.
        selected={s:s.current() for s in self.window.stack if isinstance(s,SquadScreen)}
        while True:
            try:kind,value=self.replies.get_nowait()
            except queue.Empty:break
            received=True
            self.controller.receive(kind,value)
            # [confirmed: T132/87d92501 Match._route_menu] EA09's XI refusal
            # is carried on the renewed decision, not necessarily a refused event.
            if kind=='season' and isinstance(value,dict) and isinstance(value.get('events'),list):
                for event in value['events']:
                    data=event.get('data') if isinstance(event,dict) else None
                    if isinstance(event,dict) and event.get('kind')=='decision' and isinstance(data,dict) and data.get('refused'):
                        self._refusal=str(data['refused'])
        c=self.controller
        from goal2.game.name_intent import from_events
        self.name_intent.update(from_events(c.take_events()))
        if c.view is not None:self.model._last=c.view
        self._seen_view,self._seen_status,self._seen_message=c.view,c.status,self.message
        if c.status=='handoff':
            self.handed_off=True;self.timer.stop()
            self.on_handoff(self,c.handoff,{'watch':self.watch,'replay_auto':self.replay_auto})
            return
        changed=received or c.view is not old or c.status!=status or self.message!=message
        if not changed:return
        if c.status=='ready' and self._tactics is not None:
            target,self._tactics=self._tactics,None
            target.applied(self.model,{})
            if self.message:target.message=self.message;target.refresh()
        elif c.status=='lost' and self._tactics is not None:
            target,self._tactics=self._tactics,None
            target.pending=False;target.message=c.message;target.refresh()
        from goal2.ui.s16_choose import ChooseScreen
        if c.status=='lost':
            for prompt in self.window.stack:
                if isinstance(prompt,ChooseScreen):
                    prompt.done=True;prompt.timer.stop()
                    prompt.wait_for('The held session disconnected.',c.message)
        if c.status=='ready' and isinstance(screen,ChooseScreen) and screen.done:
            self.window.pop();screen=self.window.current()
        for editor,word in selected.items():
            rows=editor.rows()
            if word is not None:
                found=next((i for i,r in enumerate(rows) if r['id']==word),None)
                if found is not None:editor.cursor[editor.side]=found
            if editor.picked:
                pane,w=editor.picked
                if w not in [r['id'] for r in editor.rows(pane)]:editor.picked=None
            editor.message=self.message or self.model.held_block_reason
            editor.refresh()
        for editor in self.window.stack:
            if isinstance(editor,PlayerTacticsScreen):
                editor.refresh()
                if self.message:editor.explain.setText(self.message)
        if isinstance(screen,(SquadScreen,PlayerTacticsScreen)):return
        if hasattr(screen,'refresh'):
            screen.refresh()
            if self.message and hasattr(screen,'explain'):screen.explain.setText(self.message)
        elif hasattr(screen,'phase'):
            self.refresh_menu(screen)
            self.window.current().say(self.message or self.model.held_block_reason)

    def close(self,*_):
        if self.closed:return
        self.closed=True;self.timer.stop();self.controller.detach()
        if not self.handed_off:self.on_close(self)
