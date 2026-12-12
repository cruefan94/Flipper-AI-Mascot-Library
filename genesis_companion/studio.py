"""Genesis Companion Studio: isolated local preview and configuration foundation."""
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock

CHARACTERS = {"01":"Chibi Idol","02":"Classic Anime","05":"Android Core","06":"Mechanic Girl","09":"Tactical Operator","11":"School Uniform","12":"Hacker Girl","14":"Medic AI"}
MODES = ("companion","hybrid","custom","music","original","off")
ANIMATIONS = ("automatic","idle","dance","talk","listen","think","happy","sad","sleep","alert","wave")
ROOT = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home()/".config")))/"genesis-companion"
CONFIG = ROOT/"settings.json"
DEFAULT = {"character":"01","mode":"original","animation":"automatic","fps":8,"voice":False,"music":True,"hardware_reactions":True}
LOCK = RLock()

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
<h1>Genesis Companion Studio</h1><p>Local configuration foundation — OLED and audio are not connected.</p>
<form id="settings"></form><button id="save">Save preferences</button><p id="status"></p>
<script>
(async()=>{const r=await fetch('/api/settings');const d=await r.json();const f=document.querySelector('#settings');
for(const [k,v] of Object.entries(d.settings)){const l=document.createElement('label');l.textContent=k.replaceAll('_',' ')+' ';let el;
if(d.options[k]){el=document.createElement('select');for(const [key,name] of Object.entries(d.options[k])){const o=document.createElement('option');o.value=key;o.textContent=name;el.append(o)}el.value=v}
else{el=document.createElement('input');el.type=typeof v==='boolean'?'checkbox':'number';if(el.type==='checkbox')el.checked=v;else{el.min=1;el.max=15;el.value=v}}
el.name=k;l.append(el);f.append(l)}
document.querySelector('#save').onclick=async()=>{const s={};for(const el of f.elements)s[el.name]=el.type==='checkbox'?el.checked:el.type==='number'?Number(el.value):el.value;const r=await fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(s)});document.querySelector('#status').textContent=r.ok?'Saved locally. No hardware changes.':'Save failed.'}
})().catch(()=>document.querySelector('#status').textContent='Unable to load settings');
</script>"""

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime="application/json"):
        body = (json.dumps(data) if mime=="application/json" else data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == "/":
            self.reply(200,PAGE,"text/html")
        elif self.path == "/api/settings":
            self.reply(200,{"settings":load(),"options":{"character":CHARACTERS,"mode":{x:x for x in MODES},"animation":{x:x for x in ANIMATIONS}}})
        else:
            self.reply(404,{"error":"Not found"})
    def do_POST(self):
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
