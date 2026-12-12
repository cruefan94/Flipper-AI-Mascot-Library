"""Create an optional per-user launcher; no system service or hardware access."""
import os
import sys
from pathlib import Path

MARKER="# Genesis Companion Studio managed launcher"
FILENAME="genesis-companion-studio.desktop"

def quote_exec(path):
    s=str(path)
    if any(c in s for c in ('"','\\','`','$','\n','\r','\t')):
        raise ValueError("Unsupported character in launcher path")
    return '"'+s.replace('%','%%')+'"'

def install(directory,project):
    project=Path(project).resolve()
    interpreter=project/".venv/bin/python"
    launcher=project/"launch.py"
    if not interpreter.is_file() or not launcher.is_file():
        raise ValueError("Run setup_local.sh before creating the launcher")
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    target=directory/FILENAME
    body=f"""[Desktop Entry]
{MARKER}
Type=Application
Name=Genesis Companion Studio
Comment=Local animation and AI companion manager
Exec={quote_exec(interpreter)} {quote_exec(launcher)}
Terminal=true
Icon=applications-graphics
Categories=Utility;
"""
    if target.is_symlink() or (target.exists() and MARKER not in target.read_text()):
        raise ValueError("Existing unrelated desktop entry; refusing overwrite")
    target.write_text(body)
    target.chmod(0o644)
    return target

def main():
    home=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
    target=home/"applications"/FILENAME
    if sys.argv[1:]==["--remove"]:
        if target.is_symlink() or (target.exists() and MARKER not in target.read_text()):
            raise SystemExit("Unrelated shortcut; refusing removal")
        target.unlink(missing_ok=True)
        print("Genesis menu shortcut removed. Application and data retained.")
    elif not sys.argv[1:]:
        print("Created:",install(target.parent,Path(__file__).resolve().parent))
    else:
        raise SystemExit("Usage: install_desktop.py [--remove]")

if __name__=="__main__":main()
