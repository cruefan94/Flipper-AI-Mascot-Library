import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import display_playlist as pl
import studio

def item(kind,seconds=10,pack_id=None):
    return {"kind":kind,"seconds":seconds,"pack_id":pack_id}

class PlaylistTests(unittest.TestCase):
    def test_rotation(self):
        now=[0]
        r=pl.Rotation(lambda:now[0])
        items=[item("original",3),item("animation",5,"chibi-idol-dance"),item("cpu",2)]
        self.assertEqual(r.current(items)[0],0)
        now[0]=3
        self.assertEqual(r.current(items)[0],1)
        now[0]=8
        self.assertEqual(r.current(items)[0],2)
        now[0]=10
        self.assertEqual(r.current(items)[0],0)
        now[0]=12
        self.assertEqual(r.current(items,paused=True)[0],0)
        now[0]=13
        self.assertEqual(r.current(items,paused=True)[0],0)
        now[0]=15
        self.assertEqual(r.current(items)[0],0)
        now[0]=18
        self.assertEqual(r.current(items)[0],1)
        self.assertEqual(r.step(items,1),2)
        self.assertEqual(r.current(items)[0],2)
        self.assertEqual(r.step(items,1),0)
        self.assertEqual(r.current(items)[0],0)
        self.assertEqual(r.step(items,-1),2)
        self.assertEqual(r.current(items)[0],2)
        r.reset()
        self.assertEqual(r.current(items)[0],0)
    def test_validation(self):
        for bad in ([],[item("unknown")],[item("original",True)],[item("animation",10,"../invalid")],[item("original",0)],[item("cpu",10,"unexpected")]):
            with self.assertRaises(ValueError):pl.validate(bad)
    def test_persistence_and_output(self):
        with tempfile.TemporaryDirectory() as d,patch.object(studio,"ROOT",Path(d)),patch.object(studio,"load_routes",return_value={}),patch.object(studio,"load",return_value=dict(studio.DEFAULT,mode="playlist")):
            studio.BEHAVIOUR.clear()
            try:
                self.assertEqual(studio.load_playlist(),pl.DEFAULT)
                studio.save_playlist([item("original"),item("animation",10,"chibi-idol-dance")])
                self.assertEqual(len(studio.load_playlist()),2)
                self.assertEqual(studio.output_frame()["intent"],"release")
                studio.save_playlist([item("animation",10,"chibi-idol-dance")])
                d=studio.output_frame()
                self.assertEqual(d["pack_id"],"chibi-idol-dance")
                self.assertEqual(d["intent"],"frame")
                studio.save_playlist([item("hybrid",10,"chibi-idol-dance")])
                self.assertEqual(studio.output_frame()["pack_id"],"chibi-idol-dance")
                studio.save_playlist([item("blank")])
                self.assertEqual(studio.output_frame()["intent"],"blank")
                studio.BEHAVIOUR.signal("warning",10)
                self.assertEqual(studio.output_frame()["state"],"alert")
                self.assertEqual(studio.output_frame()["intent"],"frame")
                studio.BEHAVIOUR.clear()
                self.assertEqual(studio.output_frame()["intent"],"blank")
                studio.save_playlist([item("cpu")])
                self.assertEqual(studio.output_frame()["state"],"telemetry")
                with patch.object(studio,"load",return_value=studio.DEFAULT):
                    self.assertEqual(studio.output_frame()["intent"],"release")
                self.assertEqual(studio.load_playlist(),[item("cpu")])
            finally:
                studio.BEHAVIOUR.clear()
                studio.ROTATION.reset()
                studio.invalidate_output()

if __name__=="__main__":unittest.main()
