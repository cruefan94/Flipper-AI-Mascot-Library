"""Headless browser integration test; requires playwright and Chromium."""
import os
import tempfile
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from test_dialogue import ModelStub
import studio

def start(port,handler):
    s=ThreadingHTTPServer(("127.0.0.1",port),handler)
    t=Thread(target=s.serve_forever,daemon=True)
    t.start()
    return s,t

def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        model,mt=start(0,ModelStub)
        with patch.dict(os.environ,{"GENESIS_AI_URL":f"http://127.0.0.1:{model.server_port}/v1/chat/completions"}),patch.object(studio,"ROOT",root),patch.object(studio,"CONFIG",root/"settings.json"),patch.object(studio,"ROUTES",root/"routes.json"):
            studio.invalidate_output()
            server,st=start(8765,studio.Handler)
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True)
                    page=browser.new_page()
                    errors=[]
                    page.on("pageerror",lambda exc:errors.append(str(exc)))
                    page.goto("http://127.0.0.1:8765")
                    expect(page.locator("#assetstatus")).to_contain_text("8 frames")
                    expect(page.locator("#settings select[name=mode]")).to_have_value("original")
                    page.locator("#settings select[name=mode]").select_option("companion")
                    page.locator("#settings select[name=animation]").select_option("dance")
                    page.locator("#save").click()
                    expect(page.locator("#status")).to_contain_text("Saved")
                    page.locator("#outputenable").check()
                    expect(page.locator("#outputstatus")).to_contain_text("frame · dance")
                    page.wait_for_function("document.getElementById('outputoled').getContext('2d').getImageData(0,0,128,64).data.some((v,i)=>i%4===0&&v===255)")
                    page.locator("#setcustom").click()
                    expect(page.locator("#customstatus")).to_contain_text("chibi-idol-dance")
                    page.locator("#settings select[name=mode]").select_option("custom")
                    page.locator("#save").click()
                    page.wait_for_function("document.getElementById('outputstatus').textContent.includes('frame')")
                    page.locator("#settings select[name=mode]").select_option("original")
                    page.locator("#save").click()
                    expect(page.locator("#outputstatus")).to_contain_text("release")
                    expect(page.locator("#playlistitems li")).to_have_count(1)
                    page.locator("#playlistkind").select_option("animation")
                    expect(page.locator("#playlistpack")).to_have_value("chibi-idol-dance")
                    page.locator("#playlistseconds").fill("60")
                    page.locator("#playlistadd").click()
                    expect(page.locator("#playlistitems li")).to_have_count(2)
                    page.locator("#playlistitems li").nth(1).get_by_role("button",name="Up",exact=True).click()
                    page.locator("#playlistsave").click()
                    expect(page.locator("#playliststatus")).to_contain_text("Saved and activated")
                    expect(page.locator("#outputstatus")).to_contain_text("Screen 1/2")
                    expect(page.locator("#outputstatus")).to_contain_text("frame")
                    page.locator("#playlistnext").click()
                    expect(page.locator("#outputstatus")).to_contain_text("Screen 2/2")
                    expect(page.locator("#outputstatus")).to_contain_text("release")
                    page.locator("#playlistprev").click()
                    expect(page.locator("#outputstatus")).to_contain_text("Screen 1/2")
                    expect(page.locator("#outputstatus")).to_contain_text("frame")
                    page.locator("#playlistoriginal").click()
                    expect(page.locator("#outputstatus")).to_contain_text("release")
                    page.reload()
                    expect(page.locator("#playlistitems li")).to_have_count(2)
                    expect(page.locator("#playlistitems li").first).to_contain_text("Chibi Idol")
                    page.locator("#chatmessage").fill("Hello")
                    page.locator("#chatsend").click()
                    expect(page.locator("#chatlog")).to_contain_text("Local test response")
                    assert not errors,errors
                    browser.close()
            finally:
                server.shutdown();st.join(5);server.server_close()
                model.shutdown();mt.join(5);model.server_close()
    print("Chromium Studio smoke test passed")

if __name__=="__main__":main()
