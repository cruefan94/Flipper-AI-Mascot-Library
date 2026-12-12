import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from behaviour import Behaviour
import studio

class BehaviourTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.engine=Behaviour(lambda:self.now)
        self.settings=dict(studio.DEFAULT,mode="companion")
        self.catalog=[{"id":"chibi-idol-dance","character":"01"},{"id":"custom-medic","character":"14"}]
    def snapshot(self,**changes):
        return self.engine.snapshot(dict(self.settings,**changes),self.catalog)
    def test_music_and_priority(self):
        self.engine.signal("music",20)
        self.assertEqual(self.snapshot()["pack_id"],"chibi-idol-dance")
        self.engine.signal("talk",3)
        self.assertEqual(self.snapshot()["state"],"talk")
        self.assertIsNone(self.snapshot()["pack_id"])
        self.engine.signal("warning",1)
        self.assertEqual(self.snapshot(animation="dance")["state"],"alert")
        self.now=2
        self.assertEqual(self.snapshot()["state"],"talk")
        self.now=4
        self.assertEqual(self.snapshot()["state"],"dance")
        self.now=21
        self.assertEqual(self.snapshot()["state"],"idle")
    def test_missing_art_and_settings(self):
        self.engine.signal("music",10)
        self.assertIsNone(self.snapshot(character="14")["pack_id"])
        self.assertEqual(self.snapshot(music=False)["state"],"idle")
        self.assertFalse(self.snapshot(mode="original")["display_enabled"])
        self.assertFalse(self.snapshot(mode="off")["display_enabled"])
        self.assertFalse(self.snapshot()["hardware_output"])
        with self.assertRaises(ValueError):
            self.engine.signal("music",float("nan"))
    def test_assigned_route(self):
        self.engine.signal("music",10)
        route={("14","dance"):"custom-medic"}
        result=self.engine.snapshot(dict(self.settings,character="14"),self.catalog,route)
        self.assertEqual(result["pack_id"],"custom-medic")
        wrong=self.engine.snapshot(self.settings,self.catalog,{("01","dance"):"custom-medic"})
        self.assertIsNone(wrong["pack_id"])
    def test_persistent_route(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(studio,"ROOT",root),patch.object(studio,"ROUTES",root/"routes.json"):
                studio.assign_route("01","dance","chibi-idol-dance")
                self.assertEqual(studio.load_routes(),{("01","dance"):"chibi-idol-dance"})
                with self.assertRaises(ValueError):
                    studio.assign_route("14","dance","chibi-idol-dance")
                studio.assign_route("01","dance",None)
                self.assertEqual(studio.load_routes(),{})

if __name__=="__main__":
    unittest.main()
