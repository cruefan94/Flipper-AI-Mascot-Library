import hashlib
import tempfile
import unittest
from pathlib import Path
from pi_audit import inspect_display_source,display_owner_candidates
from unittest.mock import patch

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
    def test_service_owner_candidates(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"main.py").write_text("def draw_oled():\n    pass\n")
            response={"status":"ok","output":"WorkingDirectory="+d+"\nMainPID=0\nActiveState=active\nSubState=running\n"}
            with patch("pi_audit.command",return_value=response) as command:
                result=display_owner_candidates([["pironman.service","loaded","active","running"],["genesis.service","loaded","active","running"]])
                self.assertEqual(len(result["units"]),1)
                self.assertEqual(result["units"][0]["unit"],"pironman.service")
                self.assertTrue(any(x["path"]==str(root/"main.py") for x in result["source_candidates"]))
                self.assertEqual(command.call_count,1)
                self.assertNotIn("Environment",str(command.call_args))
                self.assertNotIn("ExecStart",str(command.call_args))

if __name__=="__main__":unittest.main()
