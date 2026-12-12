import io
import json
import threading
import unittest
import wave
import os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import conversation
import speech
import studio

class ModelStub(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.received=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        raw=json.dumps({"choices":[{"message":{"content":"Local test response"}}]}).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

class DialogueTests(unittest.TestCase):
    def run_server(self,handler):
        server=ThreadingHTTPServer(("127.0.0.1",0),handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(thread.join,5);self.addCleanup(server.shutdown)
        return server
    def test_profiles(self):
        prompts={conversation.build_messages(c,"hello")[0]["content"] for c in conversation.PROFILES}
        self.assertEqual(len(prompts),8)
        with self.assertRaises(ValueError):
            conversation.build_messages("01","hello",[{"role":"system","content":"bad"}])
    def test_loopback_transport(self):
        server=self.run_server(ModelStub)
        with patch.dict(os.environ,{"GENESIS_AI_URL":f"http://127.0.0.1:{server.server_port}/v1/chat/completions"}):
            self.assertEqual(conversation.complete("06","Hello"),"Local test response")
            self.assertIn("Mechanic Girl",server.received["messages"][0]["content"])
            self.assertFalse(server.received["stream"])
        with patch.dict(os.environ,{"GENESIS_AI_URL":"https://example.com/v1/chat/completions"}):
            with self.assertRaises(conversation.ConversationError):
                conversation.complete("01","Hello")
    def make_wav(self,rate=16000):
        b=io.BytesIO()
        with wave.open(b,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(bytes(3200))
        return b.getvalue()
    def test_wav(self):
        self.assertEqual(len(speech.decode_pcm(self.make_wav())),3200)
        with self.assertRaises(ValueError):speech.decode_pcm(self.make_wav(44100))
        with self.assertRaises(ValueError):speech.decode_pcm(b"bad")
    def test_http(self):
        server=self.run_server(studio.Handler)
        def post(path,data,content="application/json"):
            req=Request(f"http://127.0.0.1:{server.server_port}"+path,data=data,headers={"Host":"127.0.0.1:8765","Content-Type":content})
            with urlopen(req,timeout=5) as r:return json.load(r)
        def complete(*args):
            self.assertIn("think",studio.BEHAVIOUR.snapshot(studio.DEFAULT,[])["active_events"])
            return "Test reply"
        payload=json.dumps({"character":"01","message":"hello","history":[]}).encode()
        with patch.object(studio,"load",return_value=dict(studio.DEFAULT,voice=True)),patch.object(conversation,"complete",side_effect=complete),patch.object(speech,"synthesize",side_effect=speech.SpeechError("No voice")):
            d=post("/api/chat",payload)
            self.assertEqual(d["text"],"Test reply")
            self.assertEqual(d["voice_error"],"No voice")
            self.assertNotIn("think",studio.BEHAVIOUR.snapshot(studio.DEFAULT,[])["active_events"])
        with patch.object(speech,"transcribe",return_value="hello"):
            self.assertEqual(post("/api/transcribe",self.make_wav(),"audio/wav")["text"],"hello")
        with patch.object(studio,"load",return_value=dict(studio.DEFAULT,character="05")):
            with self.assertRaises(HTTPError) as err:post("/api/chat",payload)
            self.assertEqual(err.exception.code,409)

if __name__=="__main__":unittest.main()
