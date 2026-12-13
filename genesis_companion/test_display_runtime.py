import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from threading import Thread
from http.server import ThreadingHTTPServer
from animation import Frame
from display_runtime import Renderer,BLANK
from display_bridge import decode,owner_tick,Output,fetch
import packs
import studio

class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.renderer=Renderer(lambda:self.now)
        self.settings=dict(studio.DEFAULT,mode="companion")
        self.state={"state":"dance","pack_id":"chibi-idol-dance"}
        self.pack=packs.from_frames("chibi-idol-dance","Test","01",[Frame(bytes(1024),120),Frame(bytes([255])*1024,120)])
    def render(self,**kwargs):
        return self.renderer.render(self.settings,self.state,lambda _:self.pack,**kwargs)
    def test_modes_and_timing(self):
        self.assertEqual(self.render().bitmap,BLANK)
        self.now=.15
        self.assertEqual(self.render().bitmap,bytes([255])*1024)
        self.settings["mode"]="hybrid"
        hybrid=self.render(telemetry={"cpu_temp_c":54,"ram_percent":25,"disk_percent":45})
        self.assertEqual(len(hybrid.bitmap),1024)
        self.assertNotEqual(hybrid.bitmap,BLANK)
        self.settings["mode"]="off"
        self.assertEqual(self.render().intent,"blank")
        self.assertEqual(self.render().bitmap,BLANK)
        self.settings["mode"]="original"
        self.assertEqual(self.render().intent,"release")
        self.assertIsNone(self.render().bitmap)
    def test_custom_and_warning(self):
        self.settings["mode"]="custom"
        self.pack=packs.from_frames("other","Custom","custom",[Frame(bytes([255])*1024,120)])
        self.assertEqual(self.render(custom_pack="other").pack_id,"other")
        self.state={"state":"alert","pack_id":None}
        alert=self.render(custom_pack="other")
        self.assertIsNone(alert.pack_id)
        self.assertEqual(alert.reason,"Alert text fallback")
        self.assertNotEqual(alert.bitmap,BLANK)
    def test_invalid_alert_art_preserves_warning_and_recovers(self):
        self.settings["mode"]="custom"
        self.state={"state":"alert","pack_id":"broken-alert"}
        telemetry={"cpu_temp_c":54,"ram_percent":25,"disk_percent":45}
        self.state["pack_id"]=None
        expected=self.render(telemetry=telemetry,custom_pack="other")
        self.state["pack_id"]="broken-alert"
        def missing(_):
            raise OSError("missing")
        for fetch_pack in (missing,lambda _: {},lambda _: {"character":"14"}):
            result=self.renderer.render(self.settings,self.state,fetch_pack,
                                        telemetry=telemetry,custom_pack="other")
            self.assertEqual(result,expected)
        self.state={"state":"talk","pack_id":"talk"}
        self.settings["mode"]="companion"
        self.pack=packs.from_frames("talk","Test only","01",[Frame(bytes([n])*1024,120) for n in (0,127,255)])
        self.assertEqual(self.render(mouth=.8).bitmap,bytes([255])*1024)
        self.settings["mode"]="original"
        self.assertEqual(self.render().intent,"release")
    def test_character_isolation_and_missing(self):
        self.settings["character"]="14"
        self.assertIsNone(self.render().pack_id)
        self.assertEqual(self.render().reason,"Invalid or unavailable pack")
        self.state["pack_id"]=None
        self.assertEqual(self.render().reason,"Animation not available")
    def test_mouth_frames(self):
        self.state={"state":"talk","pack_id":"talk"}
        self.pack=packs.from_frames("talk","Test only","01",[Frame(bytes([n])*1024,120) for n in (0,127,255)])
        for level,value in ((0,0),(.25,127),(.8,255)):
            self.assertEqual(self.render(mouth=level).bitmap,bytes([value])*1024)
    def test_beat_phase(self):
        self.assertEqual(self.render(dance_phase=0.1).bitmap,BLANK)
        self.assertEqual(self.render(dance_phase=0.75).bitmap,bytes([255])*1024)
        self.settings["mode"]="original"
        self.assertIsNone(self.render(dance_phase=0.75).bitmap)
    def test_bridge(self):
        calls=[]
        draw_original=lambda:calls.append("original")
        draw_bitmap=lambda frame:calls.append(frame)
        valid=decode({"intent":"frame","bitmap":base64.b64encode(BLANK).decode(),"fps":8,"physical_output":False})
        self.assertEqual(owner_tick(draw_original,draw_bitmap,lambda:valid),("companion",8))
        self.assertEqual(calls[-1],BLANK)
        self.assertEqual(owner_tick(draw_original,draw_bitmap,lambda:Output("release",None,8)),("original",8))
        self.assertEqual(calls[-1],"original")
        def failed():raise OSError("disconnected")
        self.assertEqual(owner_tick(draw_original,draw_bitmap,failed),("fallback",4))
        with self.assertRaises(ValueError):
            decode({"intent":"blank","bitmap":"bad","fps":8,"physical_output":False})
    def test_output_http(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as d,patch.object(studio,"ROOT",Path(d)),patch.object(studio,"load",return_value=dict(studio.DEFAULT,mode="custom")),patch.object(studio,"load_routes",return_value={}):
                req=Request(f"http://127.0.0.1:{server.server_port}/api/display/custom",data=json.dumps({"pack_id":"chibi-idol-dance"}).encode(),headers={"Host":"127.0.0.1:8765","Content-Type":"application/json"})
                with urlopen(req,timeout=5) as res:self.assertTrue(json.load(res)["saved"])
                self.assertEqual(studio.custom_id(),"chibi-idol-dance")
                output=fetch(server.server_port,timeout=5)
                self.assertEqual(output.intent,"frame")
                self.assertEqual(len(output.bitmap),1024)
        finally:
            server.shutdown();thread.join(5);server.server_close();studio.invalidate_output()

if __name__=="__main__":unittest.main()
