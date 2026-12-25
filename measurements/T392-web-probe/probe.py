import time, json, hashlib, sys
def h(v): return hashlib.sha256(json.dumps(v, sort_keys=True, default=list).encode()).hexdigest()[:16]
def policy(d):
    c = d.get('context')
    return {'opportunity': 'dismiss'} if c == 'substitution_opportunity' else {'captain': None} if c == 'pre_match' else {}
def run(goal_dat, say=print):
    T = time.perf_counter
    out = {'python': sys.version.split()[0] + ' ' + sys.implementation.name}
    def mark(name, t, **kw):
        out[name] = dict(s=round(T() - t, 2), **kw); say(json.dumps({name: out[name]}))
    t = T()
    from goal2.engine.original_match import route
    from goal2.game import engine_tables, season_worker
    from goal2.game.season_worker import SeasonWorker
    tables = engine_tables.load(); mark('import_and_tables', t)
    t = T(); state = route.new_game(goal_dat, tables, date='1992-12-24', time=(12, 0, 0, 0), country=7, manager_name='PROBE')
    mark('new_game', t, hash=h(state))
    w = SeasonWorker(); n = 0
    def ask(action, **kw):
        nonlocal n
        n += 1; return w.dispatch(dict(op='season', request=n, action=action, **kw))
    t = T(); ask('open', state=state); mark('open', t)
    for rnd, quick in ((1, False), (2, True)):
        t = T(); p = ask('press'); hops = 1
        while p['observation']['status'] != 'match' and hops < 12: p = ask('press'); hops += 1
        mark(f'r{rnd}_press_to_match', t, presses=hops, status=p['observation']['status'])
        t = T(); ask('configure', frames=True); events = []; frames = 0; gaps = []; first = None; last = None; digest = hashlib.sha256(); asked = False
        while True:
            a = T(); p = ask('next', count=32); b = T()
            events += p['events']; f = p.get('frames', [])
            if f:
                if first is None: first = round(b - t, 2)
                gaps.append((b - a) / len(f)); frames += len(f); digest.update(h(f).encode())
            if p['decision'] is not None: ask('answer', decision=p['decision'], answer=policy(p['events'][-1]['data']))
            elif quick and f and not asked: asked = ask('quick')['quick']
            if p['exhausted']: break
        gaps.sort()
        mark(f'r{rnd}_match', t, quick=quick, frames=frames, events=len(events), first_frames=first, ms_per_frame_median=round(1000 * gaps[len(gaps) // 2], 1),
             ms_per_frame_p95=round(1000 * gaps[int(len(gaps) * .95)], 1), events_hash=h(events), frames_hash=digest.hexdigest()[:16])
        t = T(); p = ask('resume'); mark(f'r{rnd}_rest_of_round', t, status=p['observation']['status'], state_hash=h(p['state']))
    return json.dumps(out)
