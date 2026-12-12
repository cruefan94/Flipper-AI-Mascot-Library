"""Genesis Companion Studio: isolated local preview and configuration foundation."""
import json
import base64
import tempfile
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock
import packs
import conversation
import speech
from display_runtime import Renderer, Render, text_frame, telemetry_lines
import display_playlist
import artwork_catalog
from pi_audit import telemetry
from time import monotonic
from math import isfinite
from behaviour import Behaviour, EVENTS, STATES, CHARACTERS as CHARACTER_IDS
from PIL import Image

CHARACTERS = {"01":"Chibi Idol","02":"Classic Anime","05":"Android Core","06":"Mechanic Girl","09":"Tactical Operator","11":"School Uniform","12":"Hacker Girl","14":"Medic AI"}
MODES = ("companion","hybrid","custom","music","original","off","playlist")
ANIMATIONS = ("automatic","idle","dance","talk","listen","think","happy","sad","sleep","alert","wave")
ROOT = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home()/".config")))/"genesis-companion"
CONFIG = ROOT/"settings.json"
BUILTIN = Path(__file__).resolve().parent/"assets"

def list_packs():
    builtins=packs.catalog(BUILTIN)
    reserved={p["id"] for p in builtins}
    return [dict(p,builtin=True) for p in builtins]+[dict(p,builtin=False) for p in packs.catalog(ROOT/"packs") if p["id"] not in reserved]

def get_pack(pack_id):
    if any(p["id"]==pack_id for p in packs.catalog(BUILTIN)):
        return packs.get(BUILTIN,pack_id)
    return packs.get(ROOT/"packs",pack_id)

DEFAULT = {"character":"01","mode":"original","animation":"automatic","fps":8,"voice":False,"music":True,"hardware_reactions":True}
LOCK = RLock()
BEHAVIOUR = Behaviour()
ROUTES = ROOT/"routes.json"
RENDERER = Renderer()
ROTATION = display_playlist.Rotation()

def load_playlist():
    with LOCK:
        try:
            with (ROOT/"display-playlist.json").open("rb") as f:
                return display_playlist.validate(json.loads(f.read(16385)))
        except (OSError,ValueError,TypeError,RecursionError):
            return [dict(i) for i in display_playlist.DEFAULT]

def save_playlist(items):
    display_playlist.validate(items)
    for item in items:
        if item["pack_id"] is not None:
            get_pack(item["pack_id"])
    with LOCK:
        ROOT.mkdir(parents=True,exist_ok=True)
        temp=ROOT/"display-playlist.tmp"
        temp.write_text(json.dumps(items,indent=2))
        temp.replace(ROOT/"display-playlist.json")
    with OUTPUT_LOCK:
        ROTATION.reset()
        RENDERER.invalidate()

OUTPUT_LOCK = RLock()
OUTPUT_CACHE = {"until":0,"catalog":[],"telemetry_until":0,"telemetry":{},"mouth":None,"mouth_until":0,"beat_phase":None,"beat_bpm":None,"beat_at":0}

def custom_id():
    try:
        with (ROOT/"custom-display.json").open("rb") as f:
            value=json.loads(f.read(2048))
        return value if isinstance(value,str) and packs.ID.fullmatch(value) else None
    except (OSError,ValueError,TypeError,RecursionError):
        return None

def set_custom(pack_id):
    get_pack(pack_id)
    with LOCK:
        ROOT.mkdir(parents=True,exist_ok=True)
        temp=ROOT/"custom-display.tmp"
        temp.write_text(json.dumps(pack_id))
        temp.replace(ROOT/"custom-display.json")
    invalidate_output()

def invalidate_output():
    with OUTPUT_LOCK:
        OUTPUT_CACHE["until"]=0
        RENDERER.invalidate()

def output_frame():
    settings=load()
    routes=load_routes()
    items=load_playlist() if settings["mode"]=="playlist" else None
    with OUTPUT_LOCK:
        now=monotonic()
        if now>=OUTPUT_CACHE["until"]:
            OUTPUT_CACHE["catalog"]=list_packs()
            OUTPUT_CACHE["until"]=now+1
        if now>=OUTPUT_CACHE["telemetry_until"]:
            OUTPUT_CACHE["telemetry"]=telemetry()
            OUTPUT_CACHE["telemetry_until"]=now+2
        state=BEHAVIOUR.snapshot(settings,OUTPUT_CACHE["catalog"],routes)
        mouth=OUTPUT_CACHE["mouth"] if now<OUTPUT_CACHE["mouth_until"] and "talk" in state["active_events"] else None
        age=now-OUTPUT_CACHE["beat_at"]
        phase=None
        if "music" in state["active_events"] and OUTPUT_CACHE["beat_phase"] is not None and 0<=age<0.8:
            phase=(OUTPUT_CACHE["beat_phase"]+age*OUTPUT_CACHE["beat_bpm"]/120)%1.0
        slot=None
        custom=custom_id()
        rendered=None
        if items is not None:
            warning=state["state"]=="alert"
            index,item,left,changed=ROTATION.current(items,paused=warning)
            slot={"index":index,"count":len(items),"kind":item["kind"],"remaining":round(left,1)}
            if changed:
                RENDERER.invalidate()
            kind=item["kind"]
            if warning:
                settings=dict(settings,mode="companion")
            elif kind in ("telemetry","cpu","memory","disk"):
                lines=telemetry_lines(OUTPUT_CACHE["telemetry"])
                if kind!="telemetry":
                    lines=[lines[("cpu","memory","disk").index(kind)]]
                rendered=Render("frame",text_frame(["GENESIS",*lines]),"telemetry",None,"Selected Genesis telemetry screen")
                RENDERER.invalidate()
            elif kind in ("animation","hybrid"):
                try:
                    selected=get_pack(item["pack_id"])
                    settings=dict(settings,mode="custom" if kind=="animation" else "hybrid",character=selected["character"])
                    state=dict(state,state="playlist",pack_id=selected["id"])
                    custom=selected["id"]
                except (OSError,ValueError,TypeError,KeyError):
                    rendered=Render("frame",text_frame(["GENESIS","Pack unavailable"]),"playlist",None,"Selected pack missing")
            else:
                settings=dict(settings,mode={"blank":"off"}.get(kind,kind))
        else:
            ROTATION.reset()
        if rendered is None:
            rendered=RENDERER.render(settings,state,get_pack,OUTPUT_CACHE["telemetry"],custom,mouth,phase)
        return {"playlist":slot,"intent":rendered.intent,"bitmap":base64.b64encode(rendered.bitmap).decode("ascii") if rendered.bitmap is not None else None,"state":rendered.state,"pack_id":rendered.pack_id,"reason":rendered.reason,"fps":settings["fps"],"physical_output":False}


def load_routes():
    with LOCK:
        try:
            with ROUTES.open("rb") as file:
                raw=json.loads(file.read(65537))
            if not isinstance(raw,dict):
                return {}
            return {tuple(k.split(":")):v for k,v in raw.items() if isinstance(k,str) and len(k.split(":"))==2 and k.split(":")[0] in CHARACTER_IDS and k.split(":")[1] in STATES and isinstance(v,str) and packs.ID.fullmatch(v)}
        except (OSError,ValueError,TypeError,RecursionError):
            return {}

def assign_route(character,state,pack_id):
    if character not in CHARACTER_IDS or state not in STATES:
        raise ValueError("Invalid route")
    if pack_id is not None:
        pack=get_pack(pack_id)
        if pack["character"]!=character:
            raise ValueError("Pack belongs to another character")
    with LOCK:
        routes=load_routes()
        if pack_id is None:
            routes.pop((character,state),None)
        else:
            routes[(character,state)]=pack_id
        ROOT.mkdir(parents=True,exist_ok=True)
        temp=ROUTES.with_suffix(".tmp")
        temp.write_text(json.dumps({":".join(k):v for k,v in routes.items()},indent=2))
        temp.replace(ROUTES)


def validate(data):
    if not isinstance(data, dict) or set(data) != set(DEFAULT):
        raise ValueError("Invalid settings fields")
    if data["character"] not in CHARACTERS or data["mode"] not in MODES or data["animation"] not in ANIMATIONS:
        raise ValueError("Invalid selection")
    if type(data["fps"]) is not int or not 1 <= data["fps"] <= 15:
        raise ValueError("Invalid FPS")
    if any(type(data[k]) is not bool for k in ("voice","music","hardware_reactions")):
        raise ValueError("Invalid toggle")
    return data

def load():
    with LOCK:
        try:
            return validate(json.loads(CONFIG.read_text()))
        except (OSError, ValueError, TypeError):
            return DEFAULT.copy()

def save(data):
    validate(data)
    with LOCK:
        ROOT.mkdir(parents=True, exist_ok=True)
        temp = CONFIG.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2))
        temp.replace(CONFIG)

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Genesis Companion Studio</title><style>body{font:16px system-ui;background:#15191e;color:#eee;max-width:640px;margin:32px auto;padding:16px}label{display:block;margin:16px 0}select,input,button{font:inherit}button{padding:10px}#status{color:#a8d5ba}</style>
<h1>Genesis Companion Studio</h1><p>Local companion studio — physical OLED output is not connected.</p>
<section><h2>OLED animation preview</h2><canvas id="oled" width="128" height="64" style="width:100%;max-width:512px;image-rendering:pixelated;background:#000"></canvas><label>Import original or personal PNG/GIF <input id="asset" type="file" accept=".png,.gif"></label><label>Sprite sheet rows <input id="rows" type="number" min="1" max="240" value="1"></label><label>Sprite sheet columns <input id="cols" type="number" min="1" max="240" value="1"></label><button id="preview">Preview import</button><p id="assetstatus">No artwork loaded. Preview only; does not control hardware.</p></section><section><h2>Animation library</h2><label>Pack ID <input id="packid" value="custom-animation" maxlength="48"></label><label>Title <input id="packtitle" value="Custom animation" maxlength="80"></label><label>Character <select id="packchar"><option value="custom">Custom</option><option value="01">Chibi Idol</option><option value="02">Classic Anime</option><option value="05">Android Core</option><option value="06">Mechanic Girl</option><option value="09">Tactical Operator</option><option value="11">School Uniform</option><option value="12">Hacker Girl</option><option value="14">Medic AI</option></select></label><button id="install">Save preview to library</button><label>Saved animations <select id="library"></select></label><button id="playpack">Play selected</button> <button id="exportpack">Export pack</button><label>Import saved JSON pack <input id="jsonpack" type="file" accept=".json"></label><button id="importpack">Import pack</button><p id="packstatus" role="status"></p></section><section><h2>Companion behaviour lab</h2><p>Local simulation only. Save character and animation settings below, then trigger events. Unavailable original art is shown as missing, not substituted.</p><canvas id="liveoled" width="128" height="64" style="width:100%;max-width:512px;image-rendering:pixelated;background:#000"></canvas><p id="livestatus" role="status"></p><label>Simulate event <select id="event"><option value="greet">Greeting</option><option value="music">Music</option><option value="listen">Listening</option><option value="think">Thinking</option><option value="talk">Talking</option><option value="success">Success</option><option value="failure">Failure</option><option value="warning">Warning</option><option value="sleep">Sleep</option></select></label><button id="signal">Trigger for 10 seconds</button> <button id="clearevents">Clear events</button><label>Animation state <select id="routestate"><option>idle</option><option>dance</option><option>listen</option><option>think</option><option>talk</option><option>happy</option><option>sad</option><option>sleep</option><option>alert</option><option>wave</option></select></label><button id="assignroute">Assign selected library pack to its character and state</button> <button id="resetroute">Reset route</button><p id="eventstatus" role="status"></p></section><section><h2>Local music reaction</h2><p>Choose audio stored on this browser device. Audio is not uploaded. This is not system-wide Pi or P4 audio capture.</p><input id="musicfile" type="file" accept="audio/*"><audio id="musicplayer" controls preload="metadata" style="width:100%"></audio><p id="musicstatus" role="status">No music loaded.</p></section><section><h2>Talk to your companion</h2><p>Uses your saved companion and local AI runtime. No cloud fallback. Microphone only records when requested; speech recognition requires a local Vosk model.</p><p id="chatcap">Checking configuration…</p><label><input type="checkbox" id="chathistory"> Remember this conversation in this tab only</label><div id="chatlog" role="log" aria-live="polite" style="white-space:pre-wrap;overflow-wrap:anywhere"></div><label>Message <textarea id="chatmessage" maxlength="1200" rows="3" style="width:100%;box-sizing:border-box"></textarea></label><button id="chatsend">Send message</button> <button id="chatclear">Clear conversation</button><label>Microphone <select id="micdevice"><option value="">Default microphone</option></select></label><button id="micstart">Start recording</button> <button id="micstop" disabled>Stop and transcribe</button><p id="chatstatus" role="status"></p><audio id="replyaudio" controls hidden style="width:100%"></audio><label>Speech amplitude <meter id="mouthlevel" min="0" max="1" value="0"></meter></label><p>Amplitude is a lip-sync input; the final mouth sprites are not yet available.</p></section><section><h2>Native display output</h2><p>Software preview of the selected display mode, including live local telemetry in hybrid mode. No physical OLED writes.</p><button id="setcustom">Use selected library pack in custom display mode</button><p id="customstatus" role="status"></p><label><input id="outputenable" type="checkbox"> Enable native renderer preview</label><canvas id="outputoled" width="128" height="64" style="width:100%;max-width:512px;image-rendering:pixelated;background:#000"></canvas><p id="outputstatus" role="status">Preview off. Original Pironman remains in control.</p></section><section><h2>OLED screen playlist</h2><p>Choose one or more screens and their order. Original mode delegates to the existing Pironman display. Individual telemetry pages below are Genesis renderings, not verified factory screen IDs.</p><label>Screen <select id="playlistkind"><option value="original">Original Pironman screens</option><option value="telemetry">Genesis system overview</option><option value="cpu">CPU temperature</option><option value="memory">RAM usage</option><option value="disk">Disk usage</option><option value="animation">Selected library animation</option><option value="hybrid">Selected animation + telemetry</option><option value="companion">Active reactive companion</option><option value="music">Music-reactive companion</option><option value="blank">Blank display</option></select></label><label>Seconds per screen <input id="playlistseconds" type="number" min="1" max="300" value="10"></label><button id="playlistadd">Add screen</button><ol id="playlistitems"></ol><button id="playlistsave">Save playlist and activate</button> <button id="playlistoriginal">Return to original display</button><p><button id="playlistprev">Previous screen</button> <button id="playlistnext">Next screen</button></p><p id="playlistcycle"></p><p id="playliststatus" role="status"></p></section><section><h2>Original artwork progress</h2><p>Installed and mapped core animations, not a count of completed unique poses. Unreviewed artwork is never installed automatically.</p><button id="artrefresh">Refresh artwork inventory</button><div id="artcoverage" role="status"></div></section><form id="settings"></form><button id="save">Save preferences</button><p id="status"></p>
<script src="/music.js"></script><script>
(async()=>{const r=await fetch('/api/settings');const d=await r.json();const f=document.querySelector('#settings');
for(const [k,v] of Object.entries(d.settings)){const l=document.createElement('label');l.textContent=k.replaceAll('_',' ')+' ';let el;
if(d.options[k]){el=document.createElement('select');for(const [key,name] of Object.entries(d.options[k])){const o=document.createElement('option');o.value=key;o.textContent=name;el.append(o)}el.value=v}
else{el=document.createElement('input');el.type=typeof v==='boolean'?'checkbox':'number';if(el.type==='checkbox')el.checked=v;else{el.min=1;el.max=15;el.value=v}}
el.name=k;l.append(el);f.append(l)}
document.querySelector('#save').onclick=async()=>{const s={};for(const el of f.elements)s[el.name]=el.type==='checkbox'?el.checked:el.type==='number'?Number(el.value):el.value;const r=await fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(s)});document.querySelector('#status').textContent=r.ok?'Saved locally. No hardware changes.':'Save failed.'}
})().catch(()=>document.querySelector('#status').textContent='Unable to load settings');

let animationToken=0, latestFrames=null;
const byId=id=>document.getElementById(id);
async function result(r){const d=await r.json();if(!r.ok)throw new Error(d.error||'Request failed');return d}
function playFrames(frames){const token=++animationToken;const ctx=byId('oled').getContext('2d'),img=ctx.createImageData(128,64);let i=0;
 function draw(){if(token!==animationToken)return;const frame=frames[i],bytes=atob(frame.bitmap);
 for(let p=0;p<8192;p++){let c=(bytes.charCodeAt(p>>3)&(128>>(p&7)))?255:0;img.data.set([c,c,c,255],p*4)}
 ctx.putImageData(img,0,0);i=(i+1)%frames.length;setTimeout(draw,frame.duration_ms)}
 draw()}
async function refreshLibrary(){const d=await result(await fetch('/api/packs'));const el=byId('library'),previous=el.value;el.replaceChildren();for(const p of d.packs){const o=document.createElement('option');o.value=p.id;o.textContent=p.title+' ('+p.frame_count+' frames'+(p.builtin?', built-in':'')+')';el.append(o)}if([...el.options].some(o=>o.value===previous))el.value=previous}
async function installPack(pack){await result(await fetch('/api/packs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(pack)}));await refreshLibrary();byId('library').value=pack.id;byId('packstatus').textContent='Saved '+pack.title}
function action(id,fn){byId(id).onclick=async()=>{try{await fn()}catch(e){byId('packstatus').textContent=e.message||'Operation failed'}}}
action('install',async()=>{if(!latestFrames)throw new Error('Preview an animation first');await installPack({schema:1,id:byId('packid').value,title:byId('packtitle').value,character:byId('packchar').value,frames:latestFrames})});
action('playpack',async()=>{const id=byId('library').value;if(!id)throw new Error('No saved animation');const p=await result(await fetch('/api/packs/'+encodeURIComponent(id)));latestFrames=p.frames;byId('packid').value=p.id;byId('packtitle').value=p.title;byId('packchar').value=p.character;playFrames(p.frames);byId('assetstatus').textContent=p.title+' — '+p.frames.length+' frames'});
action('exportpack',async()=>{const id=byId('library').value;if(!id)throw new Error('No saved animation');const p=await result(await fetch('/api/packs/'+encodeURIComponent(id)));const url=URL.createObjectURL(new Blob([JSON.stringify(p)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
action('importpack',async()=>{const f=byId('jsonpack').files[0];if(!f||f.size>400000)throw new Error('Choose a JSON pack up to 400 KB');await installPack(JSON.parse(await f.text()))});
refreshLibrary().then(()=>{if(byId('library').value)byId('playpack').click()}).catch(e=>byId('packstatus').textContent=e.message);
document.querySelector('#preview').onclick=async()=>{
 const status=document.querySelector('#assetstatus'),file=document.querySelector('#asset').files[0];
 if(!file||file.size>4194304){status.textContent='Select a PNG/GIF up to 4 MiB.';return}
 const token=++animationToken;latestFrames=null;
 try{
 const rows=Number(document.querySelector('#rows').value),columns=Number(document.querySelector('#cols').value);
 const params=new URLSearchParams({rows,columns});
 const r=await fetch('/api/preview?'+params,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
 const d=await r.json();if(token!==animationToken)return;
 if(!r.ok)throw new Error(d.error);
 latestFrames=d.frames;playFrames(d.frames);
 status.textContent=d.frames.length+' native monochrome frame(s). Local preview only.';
 }catch(e){if(token===animationToken)status.textContent=e.message||'Import failed'}
};

const postJSON=(path,data)=>fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}).then(result);
function eventAction(id,fn){byId(id).onclick=async()=>{try{await fn();byId('eventstatus').textContent='Updated local behaviour'}catch(e){byId('eventstatus').textContent=e.message}}}
eventAction('signal',()=>postJSON('/api/events',{event:byId('event').value,seconds:10}));
eventAction('clearevents',()=>postJSON('/api/events',{event:'clear'}));
async function updateRoute(reset){const id=byId('library').value;if(!id)throw new Error('Choose a library pack');const p=await result(await fetch('/api/packs/'+encodeURIComponent(id)));await postJSON('/api/routes',{character:p.character,state:byId('routestate').value,pack_id:reset?null:id});liveKey=null}
eventAction('assignroute',()=>updateRoute(false));eventAction('resetroute',()=>updateRoute(true));
let liveKey=null,liveToken=0;
const beatTracker=new GenesisBeatTracker();
let audioContext=null,analyser=null,musicURL=null,musicEpoch=0,musicTimer=null,musicRequest=Promise.resolve(),musicActive=false;
const player=byId('musicplayer');
function musicSignal(active){musicRequest=musicRequest.catch(()=>{}).then(()=>postJSON('/api/events',active?{event:'music',seconds:4}:{event:'clear',name:'music'})).catch(e=>byId('musicstatus').textContent='Music event unavailable: '+e.message)}
function stopMusic(){musicEpoch++;clearInterval(musicTimer);musicTimer=null;musicActive=false;beatTracker.reset();musicSignal(false);byId('musicstatus').textContent='Music stopped'}
byId('musicfile').onchange=()=>{player.pause();if(musicURL)URL.revokeObjectURL(musicURL);const file=byId('musicfile').files[0];if(!file)return;musicURL=URL.createObjectURL(file);player.src=musicURL;byId('musicstatus').textContent='Ready — press play'};
player.addEventListener('play',async()=>{
 const epoch=++musicEpoch;clearInterval(musicTimer);beatTracker.reset();
 try{
 if(!audioContext){audioContext=new (window.AudioContext||window.webkitAudioContext)();analyser=audioContext.createAnalyser();analyser.fftSize=2048;analyser.smoothingTimeConstant=0.15;const source=audioContext.createMediaElementSource(player);source.connect(analyser);analyser.connect(audioContext.destination)}
 await audioContext.resume();if(epoch!==musicEpoch||player.paused)return;
 musicActive=true;musicSignal(true);let lastSignal=performance.now(),lastBeatPost=0,beatPending=false;const bins=new Uint8Array(analyser.frequencyBinCount);
 musicTimer=setInterval(()=>{if(epoch!==musicEpoch||player.paused)return;
 analyser.getByteFrequencyData(bins);const low=Math.max(1,Math.round(45*analyser.fftSize/audioContext.sampleRate)),high=Math.min(bins.length-1,Math.ceil(180*analyser.fftSize/audioContext.sampleRate));let energy=0;for(let i=low;i<=high;i++)energy+=bins[i]/255;energy/=Math.max(1,high-low+1);
 beatTracker.sample(audioContext.currentTime,energy);
 const phase=beatTracker.phase(audioContext.currentTime);if(phase!==null&&beatTracker.bpm&&!beatPending&&performance.now()-lastBeatPost>=200){lastBeatPost=performance.now();beatPending=true;postJSON('/api/display/beat',{phase,bpm:beatTracker.bpm}).catch(()=>{}).finally(()=>{beatPending=false})}
 byId('musicstatus').textContent=beatTracker.bpm?'Estimated tempo: '+beatTracker.bpm+' BPM':'Listening for musical onsets…';
 if(performance.now()-lastSignal>1500){lastSignal=performance.now();musicSignal(true)}
 },30);
 }catch(e){stopMusic();byId('musicstatus').textContent='Audio analysis unavailable: '+e.message}
});
for(const event of ['pause','ended','error','emptied'])player.addEventListener(event,stopMusic);

const liveCtx=byId('liveoled').getContext('2d');
async function refreshLive(){
 try{
 const d=await result(await fetch('/api/behaviour'));
 byId('livestatus').textContent=d.character+' / '+d.state+(d.artwork_missing?' — original animation not available':' — '+d.pack_id)+(d.display_enabled?'':' — physical display mode: '+d.mode);
 const key=JSON.stringify([d.character,d.state,d.pack_id]);
 if(key!==liveKey){liveKey=key;const token=++liveToken;liveCtx.clearRect(0,0,128,64);
 if(d.pack_id){const p=await result(await fetch('/api/packs/'+encodeURIComponent(d.pack_id)));const img=liveCtx.createImageData(128,64);let i=0;function draw(){if(token!==liveToken)return;const phase=d.state==="dance"&&musicActive&&audioContext?beatTracker.phase(audioContext.currentTime):null;const index=phase===null?i:Math.min(p.frames.length-1,Math.floor(phase*p.frames.length));const f=p.frames[index],bytes=atob(f.bitmap);for(let j=0;j<8192;j++){const c=(bytes.charCodeAt(j>>3)&(128>>(j&7)))?255:0;img.data.set([c,c,c,255],j*4)}liveCtx.putImageData(img,0,0);i=(i+1)%p.frames.length;setTimeout(draw,phase===null?f.duration_ms:50)}draw()}}
 }catch(e){liveKey=null;++liveToken;liveCtx.clearRect(0,0,128,64);byId('livestatus').textContent='Behaviour preview unavailable'}
 finally{setTimeout(refreshLive,500)}
}
refreshLive();

byId('setcustom').onclick=async()=>{try{const id=byId('library').value;if(!id)throw Error('Choose an animation first');await postJSON('/api/display/custom',{pack_id:id});byId('customstatus').textContent='Saved custom display pack: '+id+'. Select custom mode and save settings.'}catch(e){byId('customstatus').textContent=e.message}};
const outputCtx=byId('outputoled').getContext('2d');
async function refreshOutput(){
 let delay=250;
 try{
 if(!byId('outputenable').checked){outputCtx.clearRect(0,0,128,64);byId('outputstatus').textContent='Preview off. No hardware control.';return}
 const d=await result(await fetch('/api/display/frame'));
 byId('outputstatus').textContent=d.intent+' · '+d.state+' · '+d.reason+(d.playlist?' · Screen '+(d.playlist.index+1)+'/'+d.playlist.count+' ('+d.playlist.remaining+'s)':'');
 outputCtx.clearRect(0,0,128,64);
 if(d.bitmap){const bytes=atob(d.bitmap),img=outputCtx.createImageData(128,64);for(let i=0;i<8192;i++){const c=(bytes.charCodeAt(i>>3)&(128>>(i&7)))?255:0;img.data.set([c,c,c,255],i*4)}outputCtx.putImageData(img,0,0)}
 delay=Math.max(67,Math.ceil(1000/d.fps));
 }catch(e){outputCtx.clearRect(0,0,128,64);byId('outputstatus').textContent='Renderer unavailable';delay=1000}
 finally{setTimeout(refreshOutput,delay)}
}
refreshOutput();

async function refreshArtwork(){const el=byId('artcoverage');try{const d=await result(await fetch('/api/artwork/coverage'));el.replaceChildren();const heading=document.createElement('p');heading.textContent=d.builtin_core_slots+'/'+d.core_slots+' built-in core state assignments; '+d.mapped_core_slots+' total including user imports. Target: '+d.animation_target+' animations and '+d.emotion_target+' emotions per character.';el.append(heading);for(const c of d.characters){const row=document.createElement('p');const name=byId('packchar').querySelector('option[value="'+c.character+'"]')?.textContent||c.character;row.textContent=name+': '+c.builtin_states.length+' built-in; missing '+(c.missing_states.join(', ')||'none')+'; '+c.library_packs+' installed pack(s).';el.append(row)}}catch(e){el.textContent='Artwork inventory unavailable'}}
byId('artrefresh').onclick=refreshArtwork;refreshArtwork();
</script><script src="/dialogue.js"></script><script src="/playlist.js"></script>"""

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime="application/json"):
        body = (json.dumps(data) if mime=="application/json" else data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)
    def local_host(self):
        return self.headers.get("Host") in ("127.0.0.1:8765","localhost:8765")
    def setup(self):
        super().setup()
        self.connection.settimeout(15)
    def do_GET(self):
        if not self.local_host():
            return self.reply(403,{"error":"Local host only"})
        if self.path in ("/music.js","/dialogue.js","/playlist.js"):
            return self.reply(200,(Path(__file__).resolve().parent/self.path[1:]).read_text(),"application/javascript")
        if self.path == "/api/chat/status":
            settings=load()
            return self.reply(200,{"character":settings["character"],"name":CHARACTERS[settings["character"]],"voice_enabled":settings["voice"],**speech.capabilities(settings["character"])})
        if self.path == "/api/artwork/coverage":
            return self.reply(200,artwork_catalog.coverage(list_packs(),load_routes()))
        if self.path == "/api/display/playlist":
            return self.reply(200,{"items":load_playlist(),"kinds":display_playlist.KINDS})
        if self.path == "/api/display/frame":
            return self.reply(200,output_frame())
        if self.path == "/api/behaviour":
            return self.reply(200,BEHAVIOUR.snapshot(load(),list_packs(),load_routes()))
        if self.path == "/api/packs":
            return self.reply(200,{"packs":list_packs()})
        if self.path.startswith("/api/packs/"):
            try:
                return self.reply(200,get_pack(self.path.removeprefix("/api/packs/")))
            except (ValueError,OSError,TypeError,RecursionError):
                return self.reply(404,{"error":"Pack not found"})
        if self.path == "/":
            self.reply(200,PAGE,"text/html")
        elif self.path == "/api/settings":
            self.reply(200,{"settings":load(),"options":{"character":CHARACTERS,"mode":{x:x for x in MODES},"animation":{x:x for x in ANIMATIONS}}})
        else:
            self.reply(404,{"error":"Not found"})
    def preview(self):
        from urllib.parse import urlsplit, parse_qs
        if self.headers.get_content_type() != "application/octet-stream" or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
            return self.reply(403,{"error":"Local binary requests only"})
        try:
            from animation import import_animation, import_sheet
        except ImportError:
            return self.reply(503,{"error":"Install Pillow in the project environment first"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            q=parse_qs(urlsplit(self.path).query)
            rows=int(q.get("rows",["1"])[0]); cols=int(q.get("columns",["1"])[0])
            if not 0<n<=4194304 or not 1<=rows*cols<=240 or min(rows,cols)<1:
                raise ValueError("Invalid import limits")
            with tempfile.TemporaryDirectory() as directory:
                source=Path(directory)/"image"
                source.write_bytes(self.rfile.read(n))
                frames=import_sheet(source,rows,cols) if rows*cols>1 else import_animation(source)
            self.reply(200,{"frames":[{"bitmap":base64.b64encode(f.bitmap).decode("ascii"),"duration_ms":f.duration_ms} for f in frames]})
        except (OSError,ValueError,TypeError,OverflowError,Image.DecompressionBombError):
            self.reply(400,{"error":"Invalid or unsupported image"})
    def chat(self):
        if not conversation.CHAT_LOCK.acquire(blocking=False):
            return self.reply(409,{"error":"Companion is busy"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=65000:
                raise ValueError("Invalid request size")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict) or set(data)!={"character","message","history"}:
                raise ValueError("Invalid chat request")
            settings=load()
            if settings["character"]!=data["character"]:
                return self.reply(409,{"error":"Companion selection changed; please retry"})
            character=settings["character"]
            conversation.build_messages(character,data["message"],data["history"])
            BEHAVIOUR.signal("think",120)
            try:
                text=conversation.complete(character,data["message"],data["history"])
                response={"character":character,"name":CHARACTERS[character],"text":text,"audio":None,"voice_error":None}
                if settings["voice"]:
                    try:
                        response["audio"]=base64.b64encode(speech.synthesize(character,text)).decode("ascii")
                    except speech.SpeechError as exc:
                        response["voice_error"]=str(exc)
                return self.reply(200,response)
            except conversation.ConversationError as exc:
                return self.reply(503,{"error":str(exc)})
            finally:
                BEHAVIOUR.clear("think")
        except (ValueError,TypeError,RecursionError):
            return self.reply(400,{"error":"Invalid chat request"})
        finally:
            conversation.CHAT_LOCK.release()

    def recognize(self):
        if not conversation.CHAT_LOCK.acquire(blocking=False):
            return self.reply(409,{"error":"Companion is busy"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=speech.MAX_WAV:
                raise ValueError("Invalid audio size")
            BEHAVIOUR.signal("listen",120)
            return self.reply(200,{"text":speech.transcribe(self.rfile.read(n))})
        except ValueError as exc:
            return self.reply(400,{"error":str(exc)})
        except speech.SpeechError as exc:
            return self.reply(503,{"error":str(exc)})
        finally:
            BEHAVIOUR.clear("listen")
            conversation.CHAT_LOCK.release()

    def do_POST(self):
        if not self.local_host():
            return self.reply(403,{"error":"Local host only"})
        if self.path in ("/api/chat","/api/transcribe"):
            expected="application/json" if self.path=="/api/chat" else "audio/wav"
            if self.headers.get_content_type()!=expected or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
                return self.reply(403,{"error":"Local requests only"})
            return self.chat() if self.path=="/api/chat" else self.recognize()
        if self.path in ("/api/display/custom","/api/display/mouth","/api/display/beat","/api/display/playlist","/api/display/step"):
            if self.headers.get_content_type()!="application/json" or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
                return self.reply(403,{"error":"Local JSON requests only"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=(16384 if self.path=="/api/display/playlist" else 2048):
                    raise ValueError("Invalid request size")
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError("Invalid display request")
                if self.path=="/api/display/playlist" and set(data)=={"items"}:
                    save_playlist(data["items"])
                elif self.path=="/api/display/step" and set(data)=={"direction"}:
                    settings=load()
                    if settings["mode"]!="playlist":
                        return self.reply(409,{"error":"Activate the playlist first"})
                    items=load_playlist()
                    with OUTPUT_LOCK:
                        state=BEHAVIOUR.snapshot(settings,[],{})
                        if state["state"]=="alert":
                            return self.reply(409,{"error":"Warning active; rotation paused"})
                        ROTATION.step(items,data["direction"])
                        RENDERER.invalidate()
                elif self.path=="/api/display/custom" and set(data)=={"pack_id"}:
                    set_custom(data["pack_id"])
                elif self.path=="/api/display/mouth" and set(data)=={"level"}:
                    level=data["level"]
                    if type(level) not in (int,float) or not isfinite(level) or not 0<=level<=1:
                        raise ValueError("Invalid mouth level")
                    with OUTPUT_LOCK:
                        OUTPUT_CACHE["mouth"]=level
                        OUTPUT_CACHE["mouth_until"]=monotonic()+0.8
                elif self.path=="/api/display/beat" and set(data)=={"phase","bpm"}:
                    phase,bpm=data["phase"],data["bpm"]
                    if any(type(x) not in (int,float) or not isfinite(x) for x in (phase,bpm)) or not 0<=phase<1 or not 40<=bpm<=200:
                        raise ValueError("Invalid beat")
                    with OUTPUT_LOCK:
                        OUTPUT_CACHE.update(beat_phase=phase,beat_bpm=bpm,beat_at=monotonic())
                else:
                    raise ValueError("Invalid display request")
                return self.reply(200,{"saved":True})
            except (ValueError,TypeError,KeyError,FileNotFoundError,RecursionError):
                return self.reply(400,{"error":"Invalid display request"})
            except OSError:
                return self.reply(500,{"error":"Display preference unavailable"})
        if self.path in ("/api/events","/api/routes"):
            if self.headers.get_content_type() != "application/json" or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
                return self.reply(403,{"error":"Local JSON requests only"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=8192:
                    raise ValueError("Invalid size")
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError("Invalid request")
                if self.path=="/api/events":
                    if data=={"event":"clear"}:
                        BEHAVIOUR.clear()
                    elif set(data)=={"event","name"} and data["event"]=="clear":
                        BEHAVIOUR.clear(data["name"])
                    elif set(data)=={"event","seconds"}:
                        BEHAVIOUR.signal(data["event"],data["seconds"])
                    else:
                        raise ValueError("Invalid event")
                elif set(data)=={"character","state","pack_id"}:
                    assign_route(data["character"],data["state"],data["pack_id"])
                    invalidate_output()
                else:
                    raise ValueError("Invalid route")
            except (ValueError,TypeError,KeyError,FileNotFoundError,RecursionError):
                return self.reply(400,{"error":"Invalid event or animation route"})
            except OSError:
                return self.reply(500,{"error":"Cannot save animation route"})
            return self.reply(200,{"saved":True})
        if self.path == "/api/packs":
            if self.headers.get_content_type() != "application/json" or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
                return self.reply(403,{"error":"Local JSON requests only"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=packs.MAX_PACK_BYTES:
                    raise ValueError("Invalid size")
                pack=packs.parse(self.rfile.read(n))
                if any(p["id"]==pack["id"] for p in packs.catalog(BUILTIN)):
                    return self.reply(409,{"error":"Built-in artwork is read-only; choose a new pack ID"})
                packs.install(ROOT/"packs",pack)
                invalidate_output()
            except (ValueError,TypeError,RecursionError):
                return self.reply(400,{"error":"Invalid animation pack"})
            except OSError:
                return self.reply(500,{"error":"Cannot save animation pack"})
            return self.reply(200,{"saved":True})
        if self.path.startswith("/api/preview?"):
            return self.preview()
        if self.path != "/api/settings":
            return self.reply(404,{"error":"Not found"})
        if self.headers.get_content_type() != "application/json" or self.headers.get("Origin") not in (None,"http://127.0.0.1:8765","http://localhost:8765"):
            return self.reply(403,{"error":"Local JSON requests only"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192:
                raise ValueError("Invalid request size")
            save(json.loads(self.rfile.read(n)))
        except (ValueError,TypeError):
            return self.reply(400,{"error":"Invalid settings"})
        except OSError:
            return self.reply(500,{"error":"Cannot save settings"})
        self.reply(200,{"saved":True})

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
