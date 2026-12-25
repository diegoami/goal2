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

from goal2.desktop.native_match_model import HeldModel
from goal2.ui.match_day import MatchDay,action_replay_setting,asks_watch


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
