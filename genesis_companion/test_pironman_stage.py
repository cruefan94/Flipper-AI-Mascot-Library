import importlib
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import pironman_stage as stage
from display_bridge import Output

FIXTURE=b"""from oled import SSD1306_128_64

def main():
    if oled_ok and oled_stat == True:
            # draw the image buffer.
            oled.image(image)
            oled.display()
    fan.on()
    strip.clear()
    oled.image(image)
    oled.display()
"""

class StageTests(unittest.TestCase):
    def test_unknown_revision(self):
        with self.assertRaises(ValueError):
            stage.transform(b"print('unknown')")

    def test_stage_and_hook(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            src=root/"main.py"
            src.write_bytes(FIXTURE)
            target=root/"staged"
            with patch.object(stage,"VENDOR_BLOB",stage.blob_sha(FIXTURE)):
                stage.stage(src,target)
                with self.assertRaises(FileExistsError):stage.stage(src,target)
            self.assertEqual(src.read_bytes(),FIXTURE)
            self.assertEqual((target/"main.py.original").read_bytes(),FIXTURE)
            patched=(target/"main.py").read_text()
            self.assertEqual(patched.count("oled.image(image_or_original(image))"),1)
            self.assertEqual(patched.count("oled.image(image)"),1)
            self.assertIn("fan.on()",patched)
            self.assertIn("strip.clear()",patched)
            sys.path.insert(0,str(target))
            hook=None
            try:
                hook=importlib.import_module("genesis_display_hook")
                original=Image.new("1",(128,64))
                class Cache:
                    def read(self):return Output("frame",bytes([255])*1024,8)
                class Worker:
                    cache=Cache()
                    def start(self):pass
                    def stop(self):pass
                with patch.object(hook,"FrameWorker",Worker):
                    self.assertEqual(hook.image_or_original(original).tobytes(),bytes([255])*1024)
                    with patch.object(hook._worker.cache,"read",return_value=Output("release",None,4)):
                        self.assertIs(hook.image_or_original(original),original)
                    with patch.object(hook._worker.cache,"read",side_effect=OSError):
                        self.assertIs(hook.image_or_original(original),original)
            finally:
                if hook:hook.close()
                sys.path.remove(str(target))
                for name in ("genesis_display_hook","genesis_display_bridge"):
                    sys.modules.pop(name,None)

if __name__=="__main__":unittest.main()
