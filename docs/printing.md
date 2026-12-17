# Printing

Ready-to-print STL files for 50 mm (and 110 mm slide) gates are in [`stl/`](../stl). They are already turned to their
print orientation: **no supports are needed** for any part. The parametric generators that made them are in
[`cad/`](../cad); see [Changing the parts](#changing-the-parts) below.

## Settings

| | |
|---|---|
| Material | PETG (parts near the vacuum, remote) or PLA (everything else works) |
| Layer height | 0.2 mm |
| Walls | 3–4 perimeters; the screw bosses and pipe sockets carry load |
| Infill | 25–40 % |
| Bed | the largest part (slide gate base, 110 mm pipe) is 252 × 215 mm; everything else fits a 220 mm bed |
| Heat-set inserts | M3, pilot hole 4.0 mm, 5.5 mm deep (`M3_INSERT_PILOT_D`, `M3_INSERT_DEPTH` in each script) |

## Print these first

Small test pieces that save filament on the big parts:

| File | What it tells you |
|---|---|
| `stl/pipe_fit_test/pipe_fit_set_all.stl` | Numbered rings with different socket clearances. Push each onto the bare end of **your** pipe and pick the one with light, even friction. Its number is `SOCKET_DIAMETER_CLEARANCE` (the STLs use 0.3). |
| `stl/test_coupons/gasket_groove_test.stl` | Grooves 1.5 / 1.6 / 1.7 / 1.8 mm wide for the 1.75 mm TPU cord, printed on the bed side and on the top. Pick the narrowest one the cord can be pressed into and stays in. |
| `stl/hub_enclosure/panel_fit_coupon.stl` | A thin slice of the hub front: check the LCD window, the corner ribs and the encoder seat before printing the shell. |
| `stl/pipe_fit_coupon.stl` | One ring at the chosen clearance, for a quick check on another pipe. |

If your rings or grooves come out different from the defaults, change the value in the script and regenerate
(see below).

## Gates

Print one complete set per gate. `stl/PRINT_LIST.txt` (50 mm) and `stl/PRINT_LIST_110.txt` (110 mm) list every
part with its orientation.

**Butterfly gate** — `stl/butterfly/`, 50 mm pipe, MG90S servo

| Part | Qty | Bed side |
|---|---|---|
| `butterfly_half_left`, `butterfly_half_right` | 1 + 1 | split face |
| `butterfly_rotor` | 1 | shaft flat + disc face |
| `butterfly_seat_left`, `butterfly_seat_right` | 1 + 1 | washer; **they are different**: the left one goes into the left socket |
| `butterfly_horn_hub` **or** `butterfly_spline_hub` | 1 | horn hub = used with the servo's horn; spline hub = pressed straight onto the servo shaft |

**Slide gate** — `stl/slide/` (50 mm) or `stl/slide_110/` (110 mm), DS3218MG servo

| Part | Qty | Bed side |
|---|---|---|
| `slide_base`, `slide_roof` | 1 + 1 | inner (blade) face |
| `slide_frame`, `slide_blade_rack` | 1 + 1 | flat |
| `slide_pinion` | 1 | gear |
| `slide_servo_cap` | 1 | top face |
| `slide_horn_hub` | 1 | flange |
| `slide_cleanout_cap` | 1 | ceiling, skirt up |

The 110 mm blade is 3.2 mm thick; with a strong vacuum (not a shop vacuum) make it thicker (`BLADE_THICK`).

**Pivot gate** — `stl/pivot/`, 50 mm pipe, DS3218MG servo

| Part | Qty | Bed side |
|---|---|---|
| `pivot_base`, `pivot_cover` | 1 + 1 | flat face, socket up |
| `pivot_spacer` | 1 | flat |
| `pivot_plate` | 1 | flat (horn) side |
| `pivot_port_lid_print4` | 1 file = 4 lids | outer face |

## Enclosures

| Folder | Parts |
|---|---|
| `stl/hub_enclosure/` (with the 22 mm button hole) or `stl/hub_enclosure_no_button/` | `panel_shell` (front on the bed), `panel_back`, `panel_lcd_fork_clamp` (or the pair `panel_lcd_clamp_print2`) |
| `stl/controller_enclosure/` | `esp_tray`, `esp_lid`, `esp_board_clamp_print2` (2 clamps), `esp_usb_plug` |
| `stl/remote_enclosure/` | `remote_body` (as it stands, button face on the bed), `remote_lid` (outer face on the bed) |

The controller box has slots for 4 thin servo cables, 1 thick one (DS3218), a button and the power cable. With more
gates, stack two flat servo cables in one slot, or edit `SLOTS` in `cad/controller_enclosure.py`.

## Extras

`stl/pipe_reducer/` — 50 → 40 mm reducers for a hose or a machine port: a straight cone, a one-piece elbow, and the
same elbow split in two halves that print flat (screwed with M3, sealed with a bead of silicone).

## Changing the parts

Every generator is a plain [CadQuery](https://cadquery.readthedocs.io) script with its settings at the top and a
self-test that checks for collisions, wall thickness, screw access, bed size and assembly order.

First create the Python environment: `cad\setup_venv.bat` on Windows, `bash cad/setup_venv.sh` on Linux / macOS
(a `.venv` with CadQuery; details in [cad/README.md](../cad/README.md#python-environment)). Then, with `python`
meaning `.venv\Scripts\python` (Windows) or `.venv/bin/python`:

```bash
python cad/gates.py                          # sizes + self-test
python cad/gates.py --export                 # self-test, then write stl/slide/, stl/butterfly/
python cad/gates.py --export --pipe DRAIN75  # other pipe size (DRAIN50, DRAIN75, DRAIN110, or CUSTOM in the file)
python cad/hub_enclosure.py --export --no-button
python cad/build_all.py                      # everything, a few minutes
```

To see the model: Untitled 3000 with its OCP CAD Preview plugin (**CAD: Show 3D Preview**), or
[CQ-editor](https://github.com/CadQuery/CQ-editor) and F5.

Values worth measuring before you print, all at the top of their script:

| Script | Measure |
|---|---|
| `gates.py`, `pivot_gate.py` | `PIPE_OD` / `PIPE_ID` of your pipe, `SOCKET_DIAMETER_CLEARANCE` (fit rings), servo dimensions (`SERVO_*`, `DS_*`), especially `SERVO_HORN_FACE_FROM_EAR` / `DS_HORN_FACE_FROM_EAR` |
| `hub_enclosure.py` | `LCD_PANEL_T`, `LCD_BACK_CLEAR`, `ENC_BODY_X/Y`, `PI_HEADER_H`, `NOTCH_W` |
| `controller_enclosure.py` | `BOARD_L/W` (perfboard), `ESP_L/W`, `USB_Z_ABOVE_BOARD` (after soldering the headers), `SLOTS` |
| `remote_enclosure.py` | `HOLDER_*` (battery holder), `SW_*` (microswitch) |
| every script | `M3_INSERT_PILOT_D` for your heat-set inserts |
