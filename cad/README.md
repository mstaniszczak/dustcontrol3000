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

```bash
pip install -r requirements.txt
python gates.py                           # sizes + self-test
python gates.py --export --pipe DRAIN75   # write the print set for 75 mm pipe
python build_all.py                       # everything
```

Or open a script in [CQ-editor](https://github.com/CadQuery/CQ-editor) and press F5. More in
[docs/printing.md](../docs/printing.md).
