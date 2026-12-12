"""Test Studio over real loopback HTTP with disposable configuration; no device I/O.

Run on a development computer from the repository root:
  python genesis_companion/verify_studio_http.py genesis_companion/studio.py /path/to/extracted-review/out
The review bundle is supplied separately. This verifier never publishes art.
"""
from contextlib import contextmanager
import base64, json, os, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

base='http://127.0.0.1:8765'
studio=Path(sys.argv[1]).resolve()
review=Path(sys.argv[2]).resolve()
routes=json.loads((review/'review-routes.json').read_text())['routes']
packs={p.stem:json.loads(p.read_text()) for p in (review/'packs').glob('*.json')}
events=dict(dance='music',talk='talk',listen='listen',think='think',happy='success',sad='failure',sleep='sleep',wave='greet')
summary={}
def http(path,body=None,code=200):
    headers={'Origin':base,'Content-Type':'application/json'} if body is not None else {}
    req=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    try:
        with urlopen(req,timeout=4) as response:
            assert response.status==code, (response.status,code,path)
            return response.read()
    except HTTPError as e:
        assert e.code==code,(e.code,code,path,e.read())
        return e.read()
def api(path,body=None,code=200):return json.loads(http('/api'+path,body,code))
def frame():
    x=api('/display/frame')
    assert x['physical_output'] is False
    return x
def settings(**kw): return api('/settings',api('/settings')['settings']|kw)
def event(name,seconds=20):api('/events',{'event':name,'seconds':seconds})
def clear(name=None):api('/events',{'event':'clear'}|({'name':name} if name else {}))
def wait(predicate,timeout=6):
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        f=frame()
        if predicate(f):return f
        time.sleep(.06)
    raise AssertionError(f)
@contextmanager
def server(config):
    # Wait until this exact child owns the tested port. Never send requests to
    # another Studio instance if 8765 is already occupied.
    import select
    boot = (
        "from studio import Handler, ThreadingHTTPServer;"
        "s=ThreadingHTTPServer(('127.0.0.1',8765),Handler);"
        "print('ISOLATED_READY',flush=True); s.serve_forever()"
    )
    assert studio.name == 'studio.py'
    p=subprocess.Popen([sys.executable,'-u','-c',boot],cwd=studio.parent,
        env={**os.environ,'XDG_CONFIG_HOME':config},
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    try:
        assert select.select([p.stdout],[],[],8)[0], 'Studio readiness timed out'
        assert p.stdout.readline().strip()=='ISOLATED_READY', 'Could not start isolated Studio; is port 8765 already occupied?'
        yield
    finally:
        p.terminate();p.wait(timeout=4)
with tempfile.TemporaryDirectory(prefix='genesis-http-') as conf:
    with server(conf):
        html=http('/').decode()
        assert all(f'id="{x}"' in html for x in ('importpack','library','assignroute','playlistsave','playlistoriginal','outputoled','artcoverage'))
        for js in ('playlist.js','dialogue.js','music.js'):assert len(http('/'+js))>500
        assert frame()['intent']=='release'
        initial=api('/packs')['packs']
        assert len(initial)==1 and initial[0]['id']=='chibi-idol-dance' and initial[0]['builtin']
        original=api('/packs/chibi-idol-dance')
        assert original==packs['chibi-idol-dance']
        for pid,p in packs.items():
            if p==original:api('/packs',p,409)
            else:api('/packs',p)
        catalog=api('/packs')['packs']
        assert len(catalog)==80 and sum(p['builtin'] for p in catalog)==1
        assert all(api('/packs/'+id)==p for id,p in packs.items())
        summary['exact_pack_reads']=len(catalog)
        for character, states in routes.items():
            for s,pid in states.items():
                if s=='alert' or pid==original['id']:continue
                api('/routes',dict(character=character,state=s,pack_id=pid))
        assert api('/artwork/coverage')['mapped_core_slots']==72
        assert api('/artwork/coverage')['builtin_core_slots']==1
        api('/routes',dict(character='02',state='dance',pack_id=original['id']),400)
        checked=mouths=0
        for c,ss in routes.items():
            settings(character=c,mode='companion',animation='automatic')
            for s,pid in ss.items():
                if s=='alert':continue
                clear()
                if s in events:event(events[s])
                f=frame()
                assert f['state']==s and f['pack_id']==pid,(c,s,f['state'],f['pack_id'])
                assert f['bitmap'] in {i['bitmap'] for i in packs[pid]['frames']}
                checked+=1
                if s=='talk':
                    for i,lev in enumerate((0,.3,.8)):
                        api('/display/mouth',{'level':lev})
                        assert frame()['bitmap']==packs[pid]['frames'][i]['bitmap']
                        mouths+=1
            event('warning');f=frame()
            assert f['state']=='alert' and f['pack_id'] is None and f['reason']=='Alert text fallback'
        summary.update(routed_art_states=checked,mouth_threshold_checks=mouths,stock_warning_cases=8)
        clear();settings(character='01',mode='playlist')
        first=routes['02']['dance']; second=routes['06']['dance']
        initial_list=[{'kind':'animation','seconds':1,'pack_id':first},{'kind':'animation','seconds':1,'pack_id':second},{'kind':'original','seconds':1,'pack_id':None}]
        api('/display/playlist',{'items':initial_list})
        assert frame()['pack_id']==first
        assert wait(lambda f:f['playlist']['index']==1)['pack_id']==second
        assert wait(lambda f:f['playlist']['index']==2)['intent']=='release'
        assert wait(lambda f:f['playlist']['index']==0)['pack_id']==first
        # First candidate has a 1.92 s native loop; a 1 s slot rotates mid-loop.
        summary['verified_playlist_timer_limitation']={'candidate_loop_ms':sum(f['duration_ms'] for f in packs[first]['frames']),'seconds_per_screen':1,'actual':'rotation at dwell, not at animation loop end'}
        items=[dict(i,seconds=10) for i in initial_list]
        api('/display/playlist',{'items':items})
        assert frame()['playlist']['index']==0
        api('/display/step',{'direction':1});assert frame()['pack_id']==second
        api('/display/step',{'direction':-1});assert frame()['pack_id']==first
        event('warning',1.1); f=frame()
        assert f['state']=='alert' and f['reason']=='Alert text fallback' and f['playlist']['index']==0
        api('/display/step',{'direction':1},409)
        assert wait(lambda f:f['state']!='alert')['pack_id']==first
        settings(mode='original');f=frame()
        assert f['intent']=='release' and f['bitmap'] is None and f['playlist'] is None
        assert api('/display/playlist')['items']==items
    with server(conf):
        assert frame()['intent']=='release'
        assert api('/display/playlist')['items']==items
        assert api('/packs/chibi-idol-dance')==original
        assert api('/artwork/coverage')['mapped_core_slots']==72
    summary.update(playlist_auto_step_wrap=True,warning_pause_resume=True,original_release_persisted=True,browser_ui_tested=False,hardware_tested=False,source_revision='9eb47632be3f3585cc93188f1735718f5e03645d')
print(json.dumps(summary,indent=2))
