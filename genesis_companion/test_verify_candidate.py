import tempfile
import unittest
from pathlib import Path
from PIL import Image
from animation import Frame
import packs
from verify_candidate import verify

class CandidateTests(unittest.TestCase):
    def test_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            frames=[Frame(bytes([v])*1024,140) for v in (1,2,4)]
            p=packs.install(root,packs.from_frames("review","Review","02",frames))
            gif=root/"preview.gif"
            ims=[Image.frombytes("1",(128,64),f.bitmap) for f in frames]
            ims[0].save(gif,save_all=True,append_images=ims[1:],duration=140,loop=0)
            self.assertEqual(verify(p,"talk",gif)["distinct_frames"],3)
            self.assertEqual(verify(p,"dance",gif)["duration_ms"],420)
            with self.assertRaisesRegex(ValueError,"GIF"):
                verify(p,"dance",self.other_gif(root))
            for bad in ([frames[0]]*3,[Frame(bytes(1024),140),frames[1]],frames[:2]):
                p=packs.install(root,packs.from_frames("review","Review","02",bad))
                with self.assertRaises(ValueError):
                    verify(p,"talk")
    def other_gif(self,root):
        p=root/"other.gif"
        Image.new("1",(128,64),1).save(p,duration=140)
        return p
