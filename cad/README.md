# Parametric generators

CadQuery scripts for every printed part. Each one has its settings at the top, prints the part sizes and runs a
self-test (collisions, wall thickness, screw access, assembly order, bed size) before it exports anything.

| Script | Makes |
|---|---|
| `gates.py` | slide gate (DS3218MG) and butterfly gate (MG90S); pipe size is a setting |
| `open_slide_gate.py` | open slide gate (DS3218MG): the blade leaves the housing, the horn from the servo kit is screwed straight onto the pinion, the servo lies under the housing; blade also as DXF for a laser cutter |
| `wago_box.py` | junction box for 3 WAGO 221-2411: joins a gate's servo lead to the cable from the controller; with screw lugs or with a flat back for double-sided tape |
| `pivot_gate.py` | pivot gate (DS3218MG) |
| `hub_enclosure.py` | wall panel for the Raspberry Pi, the 2.4" LCD and the encoder (`--no-button` without the 22 mm button) |
| `hub_hat_enclosure.py` | the same panel, deeper, for the Pi with the [hub HAT](../pcb/hub-hat) on it (`--no-button` as above) |
| `controller_enclosure.py` | box for the ESP32 gate controller |
| `remote_enclosure.py` | bench remote: 3 × AAA, ESP32-C3, microswitch |
| `pipe_reducer.py` | straight and elbow reducers between two pipe sizes |
| `magnetic_tools.py` | magnetic coupler for the end of a flexible hose, flat and crevice nozzles, wide bench nozzle with a bench dog (`--hose 40` for another hose, `--dog 19,25` for other dog holes, `--socket 49.5` for a smooth cuff) |
| `cable_clips.py` | snap-in wall clips for 1–5 network cables, for double-sided tape (`--cable 6` for another diameter) |
| `pipe_fit_test.py` | numbered rings for picking the pipe socket clearance |
| `gasket_groove_test.py` | coupon for picking the TPU cord groove width |
| `insert_fit_test.py` | coupon for picking the hole size of the M3 heat-set inserts |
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
.venv/bin/python cad/gates.py --pipe DRAIN75            # write the print set (STL + STEP) for 75 mm pipe
.venv/bin/python cad/build_all.py                       # everything
```

## Viewing the models

- [Untitled 3000](https://github.com/mstaniszczak/untitled3000) with its OCP CAD Preview plugin: open the repository
  as a project, open a script and run **CAD: Show 3D Preview**. The plugin uses `.venv` by itself; if the project
  has a `.untitled/project.json`, the setup script points its `"python"` setting at `.venv`.
- [CQ-editor](https://github.com/CadQuery/CQ-editor): open a script and press F5.

Every script calls `show_object(...)` only when an editor provides it, so running it with plain Python never fails on
it. More in [docs/printing.md](../docs/printing.md).
