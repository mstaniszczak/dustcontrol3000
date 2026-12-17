#!/usr/bin/env bash
# Dust Control 3000 -- Python environment for the CAD generators (Linux / macOS).
#
#   bash cad/setup_venv.sh
#
# Creates .venv in the repository root with CadQuery (cad/requirements.txt) and jedi, and checks that
# CadQuery imports.  Run it again at any time: it reuses the existing .venv and updates the packages.
# To start from scratch, delete the .venv folder first.
#
# Untitled 3000 and its OCP CAD Preview plugin use this .venv automatically; if the project has a
# .untitled/project.json, its "python" setting is pointed at .venv.
# Without an editor:  .venv/bin/python cad/gates.py   or   .venv/bin/python cad/build_all.py
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV="$ROOT/.venv"
PY_VENV="$VENV/bin/python"

ok_version() {   # Python 3.11-3.14: what CadQuery 2.8 and the Untitled 3000 CAD plugin support
    "$1" -c 'import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 14) else 1)' 2>/dev/null
}

if [ -x "$PY_VENV" ]; then
    if ! ok_version "$PY_VENV"; then
        echo "ERROR: the existing .venv uses $("$PY_VENV" -V 2>&1); CadQuery needs Python 3.11-3.14."
        echo "       Delete the .venv folder and run this script again."
        exit 1
    fi
    echo "Reusing .venv ($("$PY_VENV" -V 2>&1))."
else
    PY=""
    for cand in python3.13 python3.12 python3.14 python3.11 python3 python; do
        if command -v "$cand" >/dev/null 2>&1 && ok_version "$cand"; then
            PY="$cand"
            break
        fi
    done
    if [ -z "$PY" ]; then
        echo "ERROR: no Python 3.11-3.14 found.  Install one (e.g. sudo apt install python3.12 python3.12-venv)"
        echo "       and run this script again."
        exit 1
    fi
    echo "Creating .venv with $("$PY" -V 2>&1)..."
    if ! "$PY" -m venv "$VENV"; then
        echo "ERROR: could not create the venv.  On Debian / Ubuntu install the venv module first:"
        echo "       sudo apt install python3-venv   (or python3.X-venv for the version above)"
        rm -rf "$VENV"
        exit 1
    fi
fi

echo "Installing CadQuery (the first time this downloads a few hundred MB)..."
"$PY_VENV" -m pip install --quiet --upgrade pip
"$PY_VENV" -m pip install --upgrade -r cad/requirements.txt jedi

echo "Checking..."
if ! "$PY_VENV" -c "import cadquery; print('CadQuery', cadquery.__version__, 'is ready.')"; then
    echo "ERROR: CadQuery does not import (see above).  If it mentions libGL or libX11, install them:"
    echo "       sudo apt install libgl1 libxrender1 libxcursor1 libxinerama1"
    exit 1
fi

"$PY_VENV" cad/set_untitled_python.py

cat <<EOF

Done.  Python for the CAD scripts: $PY_VENV
  $PY_VENV cad/gates.py               sizes + self-test
  $PY_VENV cad/build_all.py           every print file into stl/
In Untitled 3000: open a script in cad/ and run "CAD: Show 3D Preview".
EOF
