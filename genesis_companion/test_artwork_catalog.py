import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import artwork_catalog as art

class ArtworkTests(unittest.TestCase):
    def test_coverage(self):
        catalog=[{"id":"chibi-idol-dance","character":"01","builtin":True},
                 {"id":"imported","character":"05","builtin":False}]
        d=art.coverage(catalog,{("05","idle"):"imported",("02","idle"):"imported"})
        self.assertEqual(d["core_slots"],80)
        self.assertEqual(d["builtin_core_slots"],1)
        self.assertEqual(d["mapped_core_slots"],2)
        self.assertGreaterEqual(d["emotion_target"],20)
        self.assertGreaterEqual(d["animation_target"],40)
    def test_review_export(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.png"
            Image.new("1",(128,64),1).save(source)
            dest=art.prepare_preview(source,root/"review","01","test-idle","Test candidate")
            review=json.loads((dest/"review.json").read_text())
            self.assertFalse(review["installed"])
            self.assertEqual(review["approval"],"pending owner review")
            self.assertEqual(review["unique_frames"],1)
            self.assertTrue((dest/"review.gif").exists())
            self.assertTrue((dest/"candidate.json").exists())
if __name__=="__main__":unittest.main()
