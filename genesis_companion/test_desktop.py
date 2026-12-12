import tempfile
import unittest
from pathlib import Path
import install_desktop

class DesktopTests(unittest.TestCase):
    def test_install(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            project=root/"Studio Space"
            (project/".venv/bin").mkdir(parents=True)
            (project/".venv/bin/python").touch()
            (project/"launch.py").touch()
            dest=root/"applications"
            target=install_desktop.install(dest,project)
            self.assertIn(install_desktop.MARKER,target.read_text())
            self.assertIn('Exec="'+str(project/".venv/bin/python")+'"',target.read_text())
            self.assertEqual(install_desktop.install(dest,project),target)
            target.write_text("Unrelated entry")
            with self.assertRaises(ValueError):
                install_desktop.install(dest,project)
            self.assertEqual(target.read_text(),"Unrelated entry")
    def test_invalid_path(self):
        with self.assertRaises(ValueError):
            install_desktop.quote_exec('bad"name')
        self.assertEqual(install_desktop.quote_exec("a%b"),'"a%%b"')

if __name__=="__main__":unittest.main()
