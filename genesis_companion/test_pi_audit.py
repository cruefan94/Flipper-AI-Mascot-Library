import hashlib
import tempfile
import unittest
from pathlib import Path
from pi_audit import inspect_display_source

class AuditTests(unittest.TestCase):
    def test_vendor_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            raw=b"raise RuntimeError('Never execute this')\ndef draw_screen():\n    pass\ndef fan_control():\n    pass\n"
            (root/"main.py").write_bytes(raw)
            (root/"oled.py").write_text("invalid python !!!")
            found=inspect_display_source(root)
            self.assertEqual(len(found),1)
            self.assertEqual(found[0]["sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual([x["name"] for x in found[0]["symbols"]],["draw_screen","fan_control"])
            self.assertEqual(inspect_display_source(root/"missing"),[])
if __name__=="__main__":unittest.main()
