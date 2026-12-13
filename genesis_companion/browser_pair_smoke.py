"""Browser smoke for the isolated two-character application; synthetic frames by default."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect
from test_pair_trial import fixture

with tempfile.TemporaryDirectory() as d:
    root=Path(d);bundle=root/"bundle";bundle.mkdir();m=fixture(bundle)
    proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name("pair_trial.py")),str(bundle),"--profile-base",str(root/"profile"),"--no-browser"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    base="http://127.0.0.1:8766"
    try:
        for i in range(100):
            if proc.poll() is not None:raise RuntimeError("Trial process failed")
            try:
                with urlopen(base+"/api/settings",timeout=.2) as response:
                    assert json.load(response)["settings"]["mode"]=="original"
                break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("Trial did not start")
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            page=browser.new_page();errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(base)
            expect(page.locator("#settings select[name=character] option")).to_have_count(2)
            expect(page.locator("#pairchar option")).to_have_count(2)
            page.locator("#pairchar").select_option("11")
            page.locator("#pairexpression").select_option(m["choices"]["11"]["happy"])
            page.locator("#pairplay").click()
            expect(page.locator("#pairstatus")).to_have_text("Playing selected expression")
            frame=page.request.get(base+"/api/display/frame").json()
            assert frame["pack_id"]==m["choices"]["11"]["happy"] and frame["intent"]=="frame"
            page.locator("#pairauto").click()
            expect(page.locator("#pairstatus")).to_have_text("Automatic companion active")
            assert page.request.get(base+"/api/display/frame").json()["pack_id"]==m["choices"]["11"]["idle"]
            bad=page.request.post(base+"/api/routes",data={"character":"11","state":"alert","pack_id":m["choices"]["11"]["happy"]})
            assert bad.status==400
            assert page.request.post(base+"/api/events",data={"event":"warning","seconds":30}).ok
            assert page.request.get(base+"/api/display/frame").json()["reason"]=="Alert text fallback"
            page.locator("#pairoriginal").click()
            expect(page.locator("#pairstatus")).to_have_text("Original display released")
            assert page.request.get(base+"/api/display/frame").json()["intent"]=="release"
            denied=page.request.post(base+"/api/settings",headers={"Origin":"https://example.invalid"},data={})
            assert denied.status==403
            assert not errors,errors
            browser.close()
        print("Two-model Chromium UI smoke passed (synthetic frames).")
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
