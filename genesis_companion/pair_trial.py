"""Isolated two-character release candidate; preserves the normal Studio profile.
Browser-only on 8766 by default. Bridge port is opt-in, not an installer.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import webbrowser

import packs
from behaviour import STATES

PAIR={"01":"Chibi Idol","11":"School Uniform"}
CHOICE=re.compile(r"[a-z0-9][a-z0-9-]{0,47}",re.ASCII)
DIGEST=re.compile(r"[0-9a-f]{64}",re.ASCII)

def read_limited(path,limit):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe file: "+str(path))
    with path.open("rb") as f:
        data=f.read(limit+1)
    if len(data)>limit:
        raise ValueError("Oversize file: "+str(path))
    return data

def load_bundle(bundle):
    bundle=Path(bundle)
    raw=read_limited(bundle/"pair-manifest.json",65536)
    m=json.loads(raw)
    if not isinstance(m,dict) or m.get("schema")!=1 or m.get("characters")!=PAIR:
        raise ValueError("Expected two-model schema 1 bundle")
    keys=m["packs"];choices=m["choices"];routes=m["routes"]
    if not isinstance(keys,dict) or not 1<=len(keys)<=100 or set(choices)!=set(PAIR):
        raise ValueError("Invalid catalog")
    library={}
    for k,digest in keys.items():
        if not packs.ID.fullmatch(k) or not DIGEST.fullmatch(digest) or k=="chibi-idol-dance":
            raise ValueError("Invalid or reserved pack ID")
        data=read_limited(bundle/"packs"/(k+".json"),packs.MAX_PACK_BYTES)
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError("Pack hash mismatch: "+k)
        p=packs.parse(data)
        if p["id"]!=k or p["character"] not in PAIR:
            raise ValueError("Invalid pack identity")
        if any(not any(f.bitmap) for f in packs.to_frames(p)):
            raise ValueError("Blank artwork")
        library[k]=data
    selected=set()
    for char,items in choices.items():
        if not isinstance(items,dict) or not {"idle","speech","happy","thinking","sad","sleepy"}<=set(items):
            raise ValueError("Incomplete expression choices")
        for name,k in items.items():
            if not CHOICE.fullmatch(name) or k not in library or packs.parse(library[k])["character"]!=char or k in selected:
                raise ValueError("Invalid expression choice")
            selected.add(k)
    if selected!=set(keys):
        raise ValueError("Unlisted pack")
    required={c+":"+s for c in PAIR for s in ("idle","listen","think","talk","happy","sad","sleep","wave")}
    if not isinstance(routes,dict) or not required<=set(routes) or not set(routes)<=required|{"11:dance"}:
        raise ValueError("Unsafe/incomplete automatic routes; alerts reserved")
    for key,k in routes.items():
        c,s=key.split(":")
        if c not in PAIR or s not in STATES or k not in library:
            raise ValueError("Invalid route")
        p=packs.parse(library[k])
        if p["character"]!=c or (s=="talk" and len(p["frames"])!=3):
            raise ValueError("Wrong character or speech mouth count")
    return hashlib.sha256(raw).hexdigest(),m,library

def prepare(bundle,base):
    digest,m,library=load_bundle(bundle)
    base=Path(base).expanduser()
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    profile=base/digest
    if profile.exists():
        if profile.is_symlink() or not profile.is_dir():
            raise ValueError("Unsafe profile")
        if read_limited(profile/"bundle.sha256",128).decode()!=digest:
            raise ValueError("Profile does not match bundle")
        # Do not silently replace user edits. Original package remains intact.
        for k,data in library.items():
            if read_limited(profile/"packs"/(k+".json"),packs.MAX_PACK_BYTES)!=data:
                raise ValueError("Trial pack changed: "+k+"; use a different profile base")
        return profile,m
    temp=Path(tempfile.mkdtemp(prefix=".pair-",dir=base))
    try:
        (temp/"packs").mkdir()
        for k,data in library.items():
            (temp/"packs"/(k+".json")).write_bytes(data)
        (temp/"routes.json").write_text(json.dumps(m["routes"],indent=2))
        (temp/"bundle.sha256").write_text(digest)
        temp.rename(profile)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    return profile,m

def pair_html(page,m,bridge=False):
    for char in ("02","05","06","09","12","14"):
        page=re.sub(r'<option value="'+char+r'">[^<]*</option>',"",page)
    panel="""<section style="border:1px solid #798b99;padding:14px;border-radius:10px"><h2>Two companion trial</h2>
<p>Chibi Idol and School Uniform. Select an expression or automatic mode. Original returns the stock display.</p>
<label>Companion <select id="pairchar"><option value="01">Chibi Idol</option><option value="11">School Uniform</option></select></label>
<label>Expression <select id="pairexpression"></select></label>
<button id="pairplay">Play expression</button> <button id="pairauto">Automatic companion</button> <button id="pairoriginal">Original display</button>
<p id="pairstatus" role="status"></p></section>"""
    marker="<h1>Genesis Companion Studio</h1>"
    if marker not in page:
        raise ValueError("Unexpected Studio interface")
    notice=("Bridge enabled by explicit request; existing installed hook may display these frames." if bridge else "Isolated browser-only trial, no physical OLED output.")
    page=page.replace(marker,marker+"<p>"+notice+"</p>"+panel,1)
    choices=dict(m["choices"])
    choices["01"]=dict(choices["01"],dance="chibi-idol-dance")
    js=r"""
(()=>{const choices=CHOICES;const $=id=>document.getElementById(id);
const c=$('pairchar'),e=$('pairexpression'),s=$('pairstatus');
async function api(path,data){const r=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
function options(){e.replaceChildren();for(const [name,id] of Object.entries(choices[c.value])){const o=document.createElement('option');o.value=id;o.textContent=name.replaceAll('-',' ');e.append(o)}}
c.onchange=options;options();
api('/api/settings').then(d=>{c.value=d.settings.character;options()}).catch(()=>{});
async function apply(mode){const d=await api('/api/settings');const v={...d.settings,character:c.value,mode,animation:'automatic'};
if(mode==='custom')await api('/api/display/custom',{pack_id:e.value});
await api('/api/settings',v);
for(const el of $('settings').elements){if(el.name in v){if(el.type==='checkbox')el.checked=v[el.name];else el.value=v[el.name]}}
if(mode==='custom'){$('library').value=e.value;$('playpack').click()}
$('outputenable').checked=true;s.textContent=mode==='original'?'Original display released':mode==='custom'?'Playing selected expression':'Automatic companion active'}
for(const [id,mode] of [['pairplay','custom'],['pairauto','companion'],['pairoriginal','original']])$(id).onclick=()=>apply(mode).catch(err=>s.textContent=err.message)
})();
""".replace("CHOICES",json.dumps(choices).replace("<","\\u003c"))
    return page+"<script>"+js+"</script>"

def run(bundle,base,bridge=False,commission_report=None,no_browser=False):
    if hasattr(os,"geteuid") and os.geteuid()==0:
        raise ValueError("Run as the normal Pi user, not root")
    if bridge:
        if commission_report is None:
            raise ValueError("Bridge requires a reviewed commissioning report")
        report=json.loads(read_limited(commission_report,1_000_000))
        if report.get("vendor",{}).get("staging_allowed") is not True or report.get("stage_variants",{}).get("conservative",{}).get("integrity_verified") is not True:
            raise ValueError("Vendor compatibility/staging not verified")
    profile,m=prepare(bundle,base)
    import studio
    studio.ROOT=profile;studio.CONFIG=profile/"settings.json";studio.ROUTES=profile/"routes.json"
    studio.CHARACTERS=PAIR.copy()
    # Preserve stock warning text even if a prior trial profile contains
    # an old user-defined alert mapping. No other profile is touched.
    original_load_routes=studio.load_routes
    original_assign_route=studio.assign_route
    def safe_routes():
        return {key:value for key,value in original_load_routes().items()
                if key[0] in PAIR and key[1]!="alert"}
    def safe_assign(character,state,pack_id):
        if character not in PAIR or (state=="alert" and pack_id is not None):
            raise ValueError("Trial warning artwork is reserved")
        return original_assign_route(character,state,pack_id)
    studio.load_routes=safe_routes
    studio.assign_route=safe_assign
    studio.PAGE=pair_html(studio.PAGE,m,bridge)
    settings=studio.load()
    if settings["character"] not in PAIR:
        settings=studio.DEFAULT.copy()
    # Every launch begins in Original mode, never takes over by starting.
    studio.save(dict(settings,mode="original",animation="automatic"))
    port=8765 if bridge else 8766
    hosts=(f"127.0.0.1:{port}",f"localhost:{port}")
    origins=tuple("http://"+h for h in hosts)
    class TrialHandler(studio.Handler):
        def local_host(self):
            return self.headers.get("Host") in hosts
        def do_POST(self):
            if not self.local_host() or self.headers.get("Origin") not in (None,*origins):
                return self.reply(403,{"error":"Local trial requests only"})
            # Studio's existing POST guards accept 8765. Translate only a
            # validated same-origin request on our isolated port.
            if self.headers.get("Origin") is not None and port!=8765:
                self.headers.replace_header("Origin","http://127.0.0.1:8765")
            return super().do_POST()
    url=f"http://127.0.0.1:{port}"
    server=studio.ThreadingHTTPServer(("127.0.0.1",port),TrialHandler)
    print("Genesis two-model trial:",url,flush=True)
    print("Profile:",profile,flush=True)
    print("Original mode at startup. Ctrl+C stops Studio.",flush=True)
    try:
        if not no_browser:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("--profile-base",type=Path,default=Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))/"genesis-two-model-trial")
    p.add_argument("--validate-only",action="store_true")
    p.add_argument("--no-browser",action="store_true")
    p.add_argument("--oled-bridge",action="store_true",help="Use bridge port only after supervised vendor integration")
    p.add_argument("--commission-report",type=Path)
    a=p.parse_args()
    if a.validate_only:
        digest,m,library=load_bundle(a.bundle)
        print(json.dumps({"manifest_sha256":digest,"packs":len(library),"routes":len(m["routes"]),"physical_activation":False},indent=2))
    else:
        run(a.bundle,a.profile_base,a.oled_bridge,a.commission_report,a.no_browser)
