"""Isolated full-library browser integration check, never a deployment tool.

Default: generated non-art test fixtures. --archive: owner-supplied review ZIP.
Run only on a development workstation or CI. No live Pi services are needed.
"""
import argparse
import hashlib
import json
import secrets
import tempfile
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from zipfile import ZipFile
from playwright.sync_api import sync_playwright, expect
from animation import Frame
from behaviour import Behaviour, CHARACTERS, STATES
from display_runtime import Renderer
from display_playlist import Rotation
from verify_review_archive import verify
import packs
import studio

EVENTS = {"listen":"listen","think":"think","talk":"talk","dance":"music",
          "happy":"success","sad":"failure","sleep":"sleep","alert":"warning","wave":"greet"}
BASE = "http://127.0.0.1:8765"

def load_candidates(archive):
    if archive:
        report=verify(archive)
        with ZipFile(archive) as z:
            routes=json.loads(z.read("out/review-routes.json"))["routes"]
            library={key:packs.parse(z.read("out/packs/"+key+".json"))
                     for states in routes.values() for key in states.values()}
        return routes,library,report["archive_sha256"]
    routes={};library={}
    for char in CHARACTERS:
        routes[char]={}
        for state in STATES:
            key=f"test-{char}-{state}"
            if (char,state)==("01","dance"):
                key="chibi-idol-dance"
                pack=packs.get(studio.BUILTIN,key)
            else:
                fs=[Frame(hashlib.sha256(f"{key}-{i}".encode()).digest()*32,140)
                    for i in range(3 if state=="talk" else 2)]
                pack=packs.from_frames(key,"Synthetic test only "+key,char,fs)
            routes[char][state]=key;library[key]=pack
    return routes,library,None

def run(archive=None, executable=None):
    routes,library,digest=load_candidates(archive)
    original=packs.get(studio.BUILTIN,"chibi-idol-dance")
    assert library["chibi-idol-dance"]==original,"Approved dance differs"
    token=secrets.token_urlsafe(32)
    class Guarded(studio.Handler):
        # The real display bridge does not send this token. It receives 403,
        # even if it attempts to connect while the isolated test is running.
        def local_host(self):
            return super().local_host() and self.headers.get("X-Genesis-Test")==token
        def log_message(self,*args):
            pass
    with tempfile.TemporaryDirectory(prefix="genesis-browser-review-") as d:
        root=Path(d)
        with patch.multiple(studio,ROOT=root,CONFIG=root/"settings.json",ROUTES=root/"routes.json",
                            BEHAVIOUR=Behaviour(),RENDERER=Renderer(),ROTATION=Rotation()):
            studio.invalidate_output()
            server=ThreadingHTTPServer(("127.0.0.1",8765),Guarded)
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True,**({"executable_path":executable} if executable else {}))
                    try:
                        plain=browser.new_context()
                        assert plain.request.get(BASE+"/api/display/frame").status==403
                        plain.close()
                        ctx=browser.new_context(extra_http_headers={"X-Genesis-Test":token})
                        page=ctx.new_page();errors=[]
                        page.on("pageerror",lambda exc:errors.append(str(exc)))
                        page.goto(BASE)
                        expect(page.locator("#assetstatus")).to_contain_text("8 frames")
                        def get(path):
                            response=ctx.request.get(BASE+path)
                            assert response.ok,(path,response.status,response.text())
                            return response.json()
                        def post(path,data,status=200):
                            response=ctx.request.post(BASE+path,data=data)
                            assert response.status==status,(path,response.status,response.text())
                            return response.json()
                        # Exercise the real upload widget for one candidate and
                        # the same HTTP import endpoint for the other 78.
                        first=routes["01"]["idle"]
                        page.locator("#jsonpack").set_input_files({"name":first+".json",
                            "mimeType":"application/json","buffer":json.dumps(library[first]).encode()})
                        page.locator("#importpack").click()
                        expect(page.locator("#packstatus")).to_contain_text("Saved ")
                        for key,pack in library.items():
                            if key not in (first,"chibi-idol-dance"):
                                post("/api/packs",pack)
                        post("/api/packs",original,409)
                        assert len(get("/api/packs")["packs"])==80
                        for char,states in routes.items():
                            for state,key in states.items():
                                # Warning art may be simulated in this guarded,
                                # disposable instance only; remove it after checks.
                                post("/api/routes",{"character":char,"state":state,"pack_id":key})
                        post("/api/routes",{"character":"02","state":"idle","pack_id":first},400)
                        page.reload()
                        expect(page.locator("#artcoverage")).to_contain_text("80 total including user imports")
                        expect(page.locator("#library option")).to_have_count(80)
                        def select_character(char):
                            page.locator("#settings select[name=character]").select_option(char)
                            page.locator("#settings select[name=mode]").select_option("companion")
                            page.locator("#settings select[name=animation]").select_option("automatic")
                            page.locator("#save").click()
                            page.wait_for_function("(c)=>fetch('/api/settings').then(r=>r.json()).then(d=>d.settings.character===c&&d.settings.mode==='companion'&&d.settings.animation==='automatic')",arg=char)
                        checked=0
                        for char in CHARACTERS:
                            select_character(char)
                            for state,key in routes[char].items():
                                post("/api/events",{"event":"clear"})
                                if state!="idle":
                                    post("/api/events",{"event":EVENTS[state],"seconds":120})
                                out=get("/api/display/frame")
                                assert out["state"]==state and out["pack_id"]==key and out["intent"]=="frame",(char,state,out)
                                assert out["bitmap"] in {f["bitmap"] for f in library[key]["frames"]}
                                assert not out["physical_output"]
                                checked+=1
                            # Restore warning text before testing priority.
                            post("/api/routes",{"character":char,"state":"alert","pack_id":None})
                            post("/api/events",{"event":"clear"})
                            for ev in ("music","talk","warning"):
                                post("/api/events",{"event":ev,"seconds":120})
                            out=get("/api/display/frame")
                            assert out["state"]=="alert" and out["reason"]=="Alert text fallback"
                        post("/api/events",{"event":"clear"})
                        page.locator("#outputenable").check()
                        expect(page.locator("#outputstatus")).to_contain_text("frame")
                        page.wait_for_function("document.getElementById('outputoled').getContext('2d').getImageData(0,0,128,64).data.some((v,i)=>i%4===0&&v===255)")
                        # Mix two different characters and the factory display.
                        a,b=routes["02"]["idle"],routes["14"]["dance"]
                        playlist=[{"kind":"animation","seconds":120,"pack_id":a},
                                  {"kind":"animation","seconds":120,"pack_id":b},
                                  {"kind":"original","seconds":120,"pack_id":None}]
                        post("/api/display/playlist",{"items":playlist})
                        settings=get("/api/settings")["settings"]
                        post("/api/settings",dict(settings,mode="playlist"))
                        page.reload()
                        expect(page.locator("#playlistitems li")).to_have_count(3)
                        page.locator("#outputenable").check()
                        expect(page.locator("#outputstatus")).to_contain_text("Screen 1/3")
                        assert get("/api/display/frame")["pack_id"]==a
                        page.locator("#playlistnext").click()
                        expect(page.locator("#outputstatus")).to_contain_text("Screen 2/3")
                        assert get("/api/display/frame")["pack_id"]==b
                        page.locator("#playlistnext").click()
                        expect(page.locator("#outputstatus")).to_contain_text("release")
                        assert get("/api/display/frame")["intent"]=="release"
                        page.locator("#playlistprev").click()
                        expect(page.locator("#outputstatus")).to_contain_text("Screen 2/3")
                        page.locator("#playlistoriginal").click()
                        expect(page.locator("#outputstatus")).to_contain_text("release")
                        assert get("/api/settings")["settings"]["mode"]=="original"
                        assert not errors,errors
                        assert packs.get(studio.BUILTIN,"chibi-idol-dance")==original
                    finally:
                        browser.close()
            finally:
                server.shutdown();thread.join(5);server.server_close();studio.invalidate_output()
    return {"scope":"isolated browser integration; no physical validation or artwork approval",
            "fixture":"owner review archive" if archive else "synthetic test-only frames",
            "archive_sha256":digest,"core_routes":checked,"imports":79,
            "built_in_read_only":True,"external_bridge_denied":True,
            "warning_fallback":True,"mixed_character_playlist":True,"original_release":True}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--chromium-executable")
    args=parser.parse_args()
    print(json.dumps(run(args.archive,args.chromium_executable),indent=2))
