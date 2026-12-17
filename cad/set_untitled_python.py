"""Point an Untitled 3000 project at the repository's .venv (used by setup_venv.bat / setup_venv.sh).

Untitled 3000 runs a project's Python -- and the OCP CAD Preview plugin runs CadQuery scripts -- with the
interpreter named in .untitled/project.json under "python"; without that key it looks for <project>/.venv.
So a "python" key pointing anywhere else would hide the new .venv: this script sets it to ".venv".

Only touches an existing .untitled/project.json; with no .untitled folder there is nothing to do (the
editor finds .venv by itself).  Comments and other keys in the file are kept.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.join(ROOT, ".untitled", "project.json")
STRING = r'"(?:[^"\\]|\\.)*"'


def main():
    if not os.path.isfile(PROJECT):
        print("Untitled 3000: no .untitled/project.json -- the editor picks .venv by itself.")
        return 0
    with open(PROJECT, encoding="utf-8") as fh:
        text = fh.read()
    key = re.compile(r'("python"\s*:\s*)(%s|\{[^{}]*\})' % STRING)
    m = key.search(text)
    if m and m.group(2) == '".venv"':
        print("Untitled 3000: .untitled/project.json already uses .venv.")
        return 0
    if m:
        old = m.group(2)
        text = text[:m.start(2)] + '".venv"' + text[m.end(2):]
        print("Untitled 3000: \"python\" in .untitled/project.json changed from %s to \".venv\"." % old)
    else:
        brace = text.find("{")
        if brace < 0:
            print("Untitled 3000: .untitled/project.json is not a JSON object -- set \"python\": \".venv\" by hand.")
            return 1
        text = text[:brace + 1] + '\n  "python": ".venv",' + text[brace + 1:]
        print("Untitled 3000: added \"python\": \".venv\" to .untitled/project.json.")
    with open(PROJECT, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    print("Reopen the project (or restart the CAD backend) so the editor picks it up.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
