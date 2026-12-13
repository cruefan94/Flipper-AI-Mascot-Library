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

    def test_face_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            im=Image.new("1",(128,64))
            im.putpixel((0,0),1)
            frames=[]
            for x,y in ((40,20),(41,20),(40,21)):
                cel=im.copy()
                cel.putpixel((x,y),1)
                frames.append(Frame(cel.tobytes(),140))
            p=packs.install(root,packs.from_frames("face","Face","02",frames))
            report=verify(p,"talk",face_box=(40,20,42,22))
            self.assertEqual(report["changed_pixels_vs_first"],[2,2])
            with self.assertRaisesRegex(ValueError,"outside face"):
                verify(p,"talk",face_box=(40,20,41,22))
            with self.assertRaisesRegex(ValueError,"Invalid face"):
                verify(p,"talk",face_box=(0,0,129,64))
            # Static pixels outside the face are allowed; moving them is not.
            cel=Image.frombytes("1",(128,64),frames[-1].bitmap)
            cel.putpixel((127,63),1)
            frames[-1]=Frame(cel.tobytes(),140)
            p=packs.install(root,packs.from_frames("face","Face","02",frames))
            with self.assertRaisesRegex(ValueError,r"127,63"):
                verify(p,"talk",face_box=(40,20,42,22))
