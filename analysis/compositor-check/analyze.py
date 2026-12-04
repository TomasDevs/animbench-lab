import json, sys, collections, statistics as st
MAIN_NAMES = {'Layout','Paint','PrePaint','UpdateLayoutTree','FireAnimationFrame','TimerFire','Commit','Layerize','RunTask'}
KEEP = ('"anchor"','"TimeStamp"','"PipelineReporter"','"DrawFrame"','"Graphics.Pipeline.DrawAndSwap"','"thread_name"','"Layout"','"Paint"','"PrePaint"','"UpdateLayoutTree"','"FireAnimationFrame"','"TimerFire"','"Commit"','"Layerize"','"RunTask"')
def run(name):
    meta = json.load(open(f'{name}.result.json'))
    r = meta['result']; m = r['meta']
    lo, hi = m['steadyStateFromMs'], m['steadyStateToMs']
    ts = [t for t in r['timestamps'] if lo <= t <= hi]
    evs = []; threads = {}
    anchor = None
    with open(f'{name}.trace.json') as f:
        for line in f:
            if not any(k in line for k in KEEP): continue
            line = line.strip().rstrip(',')
            if not line.startswith('{'): continue
            try: e = json.loads(line)
            except Exception: continue
            n = e.get('name')
            if n == 'thread_name': threads[(e['pid'], e['tid'])] = e['args']['name']; continue
            if n == 'TimeStamp' and e.get('args',{}).get('data',{}).get('message') == 'anchor': anchor = e['ts']
            if n == 'anchor' and anchor is None: anchor = e['ts']
            evs.append(e)
    off = anchor/1000 - meta['anchor']
    a, b = (lo+off)*1000, (hi+off)*1000
    win_s = (hi-lo)/1000
    main = {k for k,v in threads.items() if v=='CrRendererMain'}
    comp = {k for k,v in threads.items() if v=='Compositor'}
    rpid = {k[0] for k in main}
    states = collections.Counter(); comp_anim = 0; main_anim = 0
    draw = 0; swaps = 0
    dur = collections.defaultdict(float); cnt = collections.Counter(); open_b = {}
    swap_ts = []
    for e in evs:
        t = e['ts']; n = e['name']; key = (e['pid'], e['tid'])
        if n == 'PipelineReporter' and e['ph']=='b' and e['pid'] in rpid and a<=t<=b:
            fr = e['args'].get('frame_reporter',{})
            if fr.get('frame_type') == 'FORKED': continue
            s = fr.get('state'); states[s]+=1
            if s and s.startswith('STATE_PRESENTED'):
                comp_anim += fr.get('has_compositor_animation',False); main_anim += fr.get('has_main_animation',False)
        elif n == 'DrawFrame' and e['pid'] in rpid and a<=t<=b: draw += 1
        elif n == 'Graphics.Pipeline.DrawAndSwap' and e['ph']=='b' and a<=t<=b: swaps += 1; swap_ts.append(t)
        elif n in MAIN_NAMES and key in main:
            if e['ph']=='X' and a<=t<=b: dur[n]+=e.get('dur',0)/1000; cnt[n]+=1
            elif e['ph']=='B': open_b[(key,n)] = t
            elif e['ph']=='E' and (key,n) in open_b:
                s0 = open_b.pop((key,n))
                if a<=s0<=b: dur[n]+=(t-s0)/1000; cnt[n]+=1
    hz = r['baseline']['refreshRateHz']
    iv = [y-x for x,y in zip(ts,ts[1:])]
    sw = [ (y-x)/1000 for x,y in zip(swap_ts,swap_ts[1:])]
    print(f'== {name}  window {win_s:.1f}s  refresh {hz} Hz')
    print(f'  probe rAF frames/s      {len(ts)/win_s:6.1f}  ratio {len(ts)/win_s/hz:.3f}  median gap {st.median(iv):.1f} ms')
    print(f'  viz DrawAndSwap/s       {swaps/win_s:6.1f}  median gap {st.median(sw) if sw else 0:.1f} ms')
    print(f'  renderer DrawFrame/s    {draw/win_s:6.1f}')
    print(f'  PipelineReporter states {dict(states)}')
    print(f'  presented with compositor anim {comp_anim}, with main anim {main_anim}')
    for k in sorted(dur, key=lambda k:-dur[k]):
        print(f'  main {k:20s} n/s {cnt[k]/win_s:7.1f}  busy {dur[k]/(win_s*1000)*100:5.1f} %  ({dur[k]/max(cnt[k],1):.2f} ms each)')
for n in sys.argv[1:]: run(n)
