"""Hardware-independent regression tests. Run from genesis_companion."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import animation
import studio

class AnimationTests(unittest.TestCase):
    def test_native_bitmap(self):
        frame = animation.convert(Image.new("RGB",(128,64),"white"))
        self.assertEqual(frame.bitmap, bytes([255])*1024)
        self.assertEqual(frame.duration_ms,125)

    def test_sheet_order_and_timing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sheet.png"
            im=Image.new("RGB",(256,64),"black")
            im.paste("white",(128,0,256,64))
            im.save(p)
            frames=animation.import_sheet(p,1,2,200)
            self.assertEqual(len(frames),2)
            self.assertEqual(frames[0].bitmap,bytes(1024))
            self.assertEqual(frames[1].bitmap,bytes([255])*1024)
            self.assertEqual(animation.frame_at(frames,200),frames[1])
            self.assertEqual(animation.frame_at(frames,400),frames[0])
            with self.assertRaises(ValueError):
                animation.import_sheet(p,1,3)

    def test_gif_timing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"motion.gif"
            a=Image.new("RGB",(128,64),"white")
            b=Image.new("RGB",(128,64),"black")
            a.save(p,save_all=True,append_images=[b],duration=[100,200],loop=0)
            frames=animation.import_animation(p)
            self.assertEqual([f.duration_ms for f in frames],[100,200])

    def test_alert_overrides_music_and_speech(self):
        self.assertEqual(animation.choose_animation(alert=True,speaking=True,music=True),"alert")
        self.assertEqual(animation.choose_animation(speaking=True,music=True),"talk")
        self.assertEqual(animation.choose_animation(music=True),"dance")

class SettingsTests(unittest.TestCase):
    def test_save_load_and_invalid_settings(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(studio,"ROOT",root),patch.object(studio,"CONFIG",root/"settings.json"):
                self.assertEqual(studio.load(),studio.DEFAULT)
                settings=dict(studio.DEFAULT,character="14",fps=10)
                studio.save(settings)
                self.assertEqual(studio.load(),settings)
                with self.assertRaises(ValueError):
                    studio.save(dict(settings,fps=16))
                self.assertEqual(studio.load(),settings)
                studio.CONFIG.write_text("{")
                self.assertEqual(studio.load(),studio.DEFAULT)

if __name__=="__main__":
    unittest.main()
