# Parametric generators

CadQuery scripts for every printed part. Each one has its settings at the top, prints the part sizes and runs a
self-test (collisions, wall thickness, screw access, assembly order, bed size) before it exports anything.

| Script | Makes |
|---|---|
| `gates.py` | slide gate (DS3218MG) and butterfly gate (MG90S); pipe size is a setting |
| `pivot_gate.py` | pivot gate (DS3218MG) |
| `hub_enclosure.py` | wall panel for the Raspberry Pi, the 2.4" LCD and the encoder (`--no-button` without the 22 mm button) |
| `controller_enclosure.py` | box for the ESP32 gate controller |
| `remote_enclosure.py` | bench remote: 3 × AAA, ESP32-C3, microswitch |
| `pipe_reducer.py` | straight and elbow reducers between two pipe sizes |
| `pipe_fit_test.py` | numbered rings for picking the pipe socket clearance |
| `gasket_groove_test.py` | coupon for picking the TPU cord groove width |
| `build_all.py` | runs all of the above and writes `../stl/` |

## Python environment

The scripts need Python 3.11–3.14 and CadQuery 2.8 or newer. The setup scripts create a `.venv` in the
repository root with everything installed, and check that CadQuery works:

| | |
|---|---|
| Windows | double-click `cad\setup_venv.bat` (or run it from a terminal) |
| Linux / macOS | `bash cad/setup_venv.sh` |

Run them again to update; delete `.venv` to start over. The first run downloads a few hundred MB.

```bash
.venv/bin/python cad/gates.py                           # sizes + self-test   (Windows: .venv\Scripts\python)
.venv/bin/python cad/gates.py --export --pipe DRAIN75   # write the print set for 75 mm pipe
.venv/bin/python cad/build_all.py                       # everything
```

## Viewing the models

- [Untitled 3000](https://github.com/mstaniszczak/untitled3000) with its OCP CAD Preview plugin: open the repository
  as a project, open a script and run **CAD: Show 3D Preview**. The plugin uses `.venv` by itself; if the project
  has a `.untitled/project.json`, the setup script points its `"python"` setting at `.venv`.
- [CQ-editor](https://github.com/CadQuery/CQ-editor): open a script and press F5.

Every script calls `show_object(...)` only when an editor provides it, so running it with plain Python never fails on
it. More in [docs/printing.md](../docs/printing.md).
