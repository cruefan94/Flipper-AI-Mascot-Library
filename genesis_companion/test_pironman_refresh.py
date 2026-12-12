import unittest
from PIL import Image
from display_bridge import Output
from pironman_refresh import IdleRefresh
from pironman_stage import transform,blob_sha
from test_pironman_stage import FIXTURE
from unittest.mock import patch

class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.now=0.0
        self.draws=[]
        self.refresh=IdleRefresh(lambda:self.now,self.sleep)
        self.original=Image.new("1",(128,64))
    def sleep(self,seconds):
        self.now+=max(seconds,0.000001)
    def draw(self,image):
        self.draws.append((self.now,image.tobytes()))
        self.now+=0.01
    def read(self):
        return Output("frame",bytes([int(self.now*10)%256])*1024,10)
    def test_frame_budget(self):
        self.refresh.run(.5,self.read,self.draw,lambda:True,self.original)
        self.assertGreaterEqual(len(self.draws),3)
        self.assertAlmostEqual(self.now,.5)
        self.assertFalse(self.refresh.disabled)
    def test_static_and_sleep(self):
        self.refresh.run(.5,lambda:Output("blank",bytes(1024),8),self.draw,lambda:True,self.original)
        self.assertEqual(len(self.draws),1)
        self.refresh.run(.5,self.read,self.draw,lambda:False,self.original)
        self.assertEqual(len(self.draws),1)
        self.assertAlmostEqual(self.now,1)
    def test_release(self):
        self.refresh.last_bitmap=bytes([255])*1024
        self.refresh.run(.5,lambda:Output("release",None,4),self.draw,lambda:True,self.original)
        self.assertEqual(len(self.draws),1)
        self.assertEqual(self.draws[0][1],self.original.tobytes())
        self.assertAlmostEqual(self.now,.5)
    def test_overrun(self):
        def slow(image):self.now+=.8
        self.refresh.run(.5,self.read,slow,lambda:True,self.original)
        self.assertTrue(self.refresh.disabled)
        self.assertEqual(self.refresh.overruns,1)
        self.refresh.run(.5,self.read,self.draw,lambda:True,self.original)
        self.assertEqual(self.draws,[])
    def test_fault(self):
        def broken():raise OSError("fault")
        self.refresh.run(.5,broken,self.draw,lambda:True,self.original)
        self.assertTrue(self.refresh.disabled)
        self.assertAlmostEqual(self.now,.5)
    def test_fast_patch(self):
        raw=FIXTURE+b"        time.sleep(update_frequency)\n"
        # Fixture's trailing statement must belong to the function at four spaces.
        raw=FIXTURE.replace(b"    fan.on()",b"        time.sleep(update_frequency)\n    fan.on()")
        with patch("pironman_stage.VENDOR_BLOB",blob_sha(raw)):
            _,patched=transform(raw,True)
        self.assertIn("idle_sleep(update_frequency, oled, image",patched)
        self.assertIn("not power_key_ok or power_key.value != 0",patched)
        self.assertIn("fan.on()",patched)
        self.assertEqual(patched.count("oled.image(image_or_original(image))"),1)
        self.assertEqual(patched.count("oled.image(image)"),1)
if __name__=="__main__":unittest.main()
