import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import commission
import pironman_stage
from test_pironman_stage import FIXTURE

class CommissionTests(unittest.TestCase):
    def test_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            main=root/"main.py"
            main.write_bytes(FIXTURE)
            driver=b"driver fixture"
            (root/"oled.py").write_bytes(driver)
            with patch.object(pironman_stage,"VENDOR_BLOB",pironman_stage.blob_sha(FIXTURE)),patch.object(commission,"DRIVER_BLOB",pironman_stage.blob_sha(driver)):
                self.assertTrue(commission.inspect_vendor(main)["staging_allowed"])
                dest=root/"staged"
                pironman_stage.stage(main,dest)
                self.assertTrue(commission.verify_stage(dest))
                (dest/"main.py").write_text("changed")
                with self.assertRaises(ValueError):commission.verify_stage(dest)
                (root/"oled.py").write_bytes(b"other")
                self.assertFalse(commission.inspect_vendor(main)["staging_allowed"])
                self.assertEqual(main.read_bytes(),FIXTURE)
    def test_preparation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"main.py"
            raw=FIXTURE.replace(b"    fan.on()",b"    if True:\n        time.sleep(update_frequency)\n    fan.on()")
            source.write_bytes(raw)
            driver=b"driver fixture"
            (root/"oled.py").write_bytes(driver)
            with patch.object(pironman_stage,"VENDOR_BLOB",pironman_stage.blob_sha(raw)),patch.object(commission,"DRIVER_BLOB",pironman_stage.blob_sha(driver)),patch.object(commission.pi_audit,"audit",return_value={"test":True}),patch.object(commission.os,"geteuid",return_value=1000,create=True):
                report=commission.prepare(source,root/"commission")
                self.assertFalse(report["physical_activation"])
                self.assertTrue(report["stage_variants"]["conservative"]["integrity_verified"])
                self.assertTrue(report["stage_variants"]["fast-experimental"]["integrity_verified"])
                self.assertEqual(json.loads((root/"commission/commissioning.json").read_text()),report)
                self.assertEqual(source.read_bytes(),raw)

if __name__=="__main__":unittest.main()
