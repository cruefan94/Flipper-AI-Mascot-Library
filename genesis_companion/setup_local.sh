#!/bin/sh
# Run explicitly with: sh setup_local.sh
# No sudo, global installation, service changes, or hardware activation.
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Genesis requires Python 3.10 or newer")'
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
.venv/bin/python -m pip install 'Pillow>=11,<13'
.venv/bin/python -m unittest -v
printf '\nSetup checks passed. To launch:\n  .venv/bin/python launch.py\n'
printf 'Optional desktop menu shortcut:\n  .venv/bin/python install_desktop.py\n'
printf 'Read-only Pi audit:\n  .venv/bin/python pi_audit.py\n'
