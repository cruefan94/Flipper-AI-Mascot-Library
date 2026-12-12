import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from animation import Frame
import packs
import studio

class PackTests(unittest.TestCase):
    def setUp(self):
        self.pack=packs.from_frames("idol-test","Test only","01",[Frame(bytes(1024),120)])
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            packs.install(d,self.pack)
            self.assertEqual(packs.get(d,"idol-test"),self.pack)
            self.assertEqual(packs.catalog(d)[0]["frame_count"],1)
            self.assertEqual(packs.to_frames(self.pack)[0],Frame(bytes(1024),120))
    def test_invalid(self):
        for bad in (dict(self.pack,id="../escape"),dict(self.pack,schema=True),dict(self.pack,frames=[]),dict(self.pack,frames=[{"bitmap":"AAAA","duration_ms":100}])):
            with self.assertRaises(ValueError):
                packs.validate(bad)
    def test_http(self):
        with tempfile.TemporaryDirectory() as d, patch.object(studio,"ROOT",Path(d)):
            server=ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def request(path,data=None,host="127.0.0.1:8765"):
                req=Request("http://127.0.0.1:"+str(server.server_port)+path,data=data,headers={"Host":host,"Content-Type":"application/json"})
                with urlopen(req,timeout=5) as res:
                    return res.read()
            try:
                self.assertIn(b"Animation library",request("/"))
                request("/api/packs",json.dumps(self.pack).encode())
                self.assertEqual(json.loads(request("/api/packs/idol-test")),self.pack)
                catalog=json.loads(request("/api/packs"))["packs"]
                self.assertEqual({p["id"] for p in catalog},{"idol-test","chibi-idol-dance"})
                built=json.loads(request("/api/packs/chibi-idol-dance"))
                self.assertEqual(len(packs.to_frames(built)),8)
                self.assertTrue(all(f.duration_ms==120 for f in packs.to_frames(built)))
                with self.assertRaises(HTTPError) as protected:
                    request("/api/packs",json.dumps(built).encode())
                self.assertEqual(protected.exception.code,409)
                with self.assertRaises(HTTPError) as e:
                    request("/api/packs",host="external.invalid")
                self.assertEqual(e.exception.code,403)
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

if __name__=="__main__":
    unittest.main()
