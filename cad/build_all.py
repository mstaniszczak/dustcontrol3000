#!/usr/bin/env python3
"""Run every generator's self-test and write all print files to ../stl/.

    python cad/build_all.py              everything (takes several minutes)
    python cad/build_all.py gates hub    only the jobs whose name contains one of the words

Needs CadQuery: run cad/setup_venv.bat (Windows) or cad/setup_venv.sh once, then use .venv's Python.
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = [
    ("gates 50 mm (slide + butterfly)", ["gates.py"]),
    ("gates 110 mm (slide)", ["gates.py", "--pipe", "DRAIN110"]),
    ("open slide gate 50 mm", ["open_slide_gate.py"]),
    ("open slide gate 110 mm", ["open_slide_gate.py", "--pipe", "DRAIN110"]),
    ("pivot gate", ["pivot_gate.py"]),
    ("hub enclosure", ["hub_enclosure.py"]),
    ("hub enclosure, no button", ["hub_enclosure.py", "--no-button"]),
    ("hub HAT enclosure", ["hub_hat_enclosure.py"]),
    ("hub HAT enclosure, no button", ["hub_hat_enclosure.py", "--no-button"]),
    ("controller enclosure", ["controller_enclosure.py"]),
    ("remote enclosure", ["remote_enclosure.py"]),
    ("pipe reducer", ["pipe_reducer.py"]),
    ("magnetic hose tools", ["magnetic_tools.py"]),
    ("cable clips", ["cable_clips.py"]),
    ("pipe fit test rings", ["pipe_fit_test.py"]),
    ("gasket groove test", ["gasket_groove_test.py"]),
    ("insert fit test", ["insert_fit_test.py"]),
    ("WAGO junction box", ["wago_box.py"]),
]


def main():
    words = [w.lower() for w in sys.argv[1:]]
    failed = []
    for name, cmd in JOBS:
        if words and not any(w in name for w in words):
            continue
        t0 = time.time()
        print("== %s" % name, flush=True)
        p = subprocess.run([sys.executable] + cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        tail = [l for l in p.stdout.splitlines() if l.strip()][-3:]
        print("   %s in %.0f s   %s" % ("ok" if p.returncode == 0 else "FAILED", time.time() - t0, " | ".join(tail)))
        if p.returncode != 0:
            failed.append(name)
            print(p.stdout[-3000:])
    if failed:
        sys.exit("Failed: " + ", ".join(failed))
    print("All done.  Print files are in %s" % (HERE.parent / "stl"))


if __name__ == "__main__":
    main()
