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
| Heat-set inserts | M3 × 5 mm long × 5 mm outer diameter (the common knurled brass kind), hole 4.4 mm, 5.5 mm deep (`M3_INSERT_PILOT_D`, `M3_INSERT_DEPTH` in each script). Other inserts: check with the test coupon below |

## Print these first

Small test pieces that save filament on the big parts:

| File | What it tells you |
|---|---|
| `stl/pipe_fit_test/pipe_fit_set_all.stl` | Numbered rings with different socket clearances. Push each onto the bare end of **your** pipe and pick the one with light, even friction. Its number is `SOCKET_DIAMETER_CLEARANCE` (the STLs use 0.3). |
| `stl/test_coupons/gasket_groove_test.stl` | Grooves 1.5 / 1.6 / 1.7 / 1.8 mm wide for the 1.75 mm TPU cord, printed on the bed side and on the top. Pick the narrowest one the cord can be pressed into and stays in. |
| `stl/test_coupons/insert_fit_test.stl` | Blind holes 4.0 / 4.2 / 4.4 / 4.6 / 4.8 mm (1–5 notches) for your M3 heat-set inserts. Melt one into each: the right hole takes it with light pressure, pushes up only a thin ring of plastic and holds it when you tighten a screw. That size is `M3_INSERT_PILOT_D` (the STLs use 4.4). |
| `stl/hub_enclosure/panel_fit_coupon.stl` | A thin slice of the hub front: check the LCD window, the corner ribs and the encoder seat before printing the shell (the same front in `stl/hub_hat_enclosure/`). |
| `stl/pipe_fit_coupon.stl` | One ring at the chosen clearance, for a quick check on another pipe. |

If your rings, grooves or insert holes come out different from the defaults, change the value in the script and regenerate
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

**Open slide gate** — `stl/open_slide/` (50 mm) or `stl/open_slide_110/` (110 mm), DS3218MG servo; each folder
has its own `PRINT_LIST.txt`

| Part | Qty | Bed side |
|---|---|---|
| `open_slide_base`, `open_slide_roof` | 1 + 1 | inner (blade) face |
| `open_slide_frame_straight`, `open_slide_frame_pinion` | 1 + 1 | flat (the frame is two rails: the slot is open at both ends) |
| `open_slide_blade` | 1 | flat (exported turned over: the small end-stop tab is on the bed face; the long blade with the window: 146 mm at 50 mm pipe, 254 mm at 110 mm; on a bed smaller than that the script makes a plain blade and moves the pinion past the bore) |
| or `open_slide_blade_black` + `open_slide_blade_marks` | 1 | two colours instead of `open_slide_blade`, see below |
| `open_slide_pinion` | 1 | gear |
| `open_slide_servo_cap` | 1 | top face |

Drive (`DRIVE = 'HORN'`, the default): the pinion has a 20 mm shaft and the round horn from the servo kit is
screwed straight onto its end (2–4 self-tapping screws of about 2 mm; the 7.5 mm ones from an MG90S kit are the
right length, the 10 mm ones from the DS kit fit too). The servo is pushed onto the horn's spline and held by the
cap. It carries far more torque than a spline pressed into plastic, has no play, and for a blade change the servo
lifts off while the horn stays on the pinion. `DRIVE = 'HUB'` makes the older version with `open_slide_horn_hub`
on a square tenon (servo about 14 mm higher).

Option for 50 mm (`DRIVE = 'SPLINE'`, or `'AUTO'`: spline while the gate needs at most 8 kg·cm): the pinion is
pressed straight onto the servo's 25T spline, no horn, and the servo sits about 19 mm lower. The script then also
makes `open_slide_spline_fit_test`: push a servo into each hole (1 notch = 5.4 mm … 5 notches = 5.8 mm), take the
one it goes into with a firm push and cannot turn in, set `SPLINE_BORE_D` and regenerate; then check it holds
(servo in that hole, coupon in a vice, let the servo stall against it — it must not slip).

The seal depends on a flat blade; it is 4 mm thick (stiffer and flatter than 3 mm, stronger rack teeth). Instead
of printing it you can cut it from 4 mm acrylic with a laser (`open_slide_blade.dxf`); set `BLADE_THICK` in `cad/open_slide_gate.py` to the measured sheet thickness and print
the frame from the regenerated files.

Position marks (two-colour printer, e.g. with an AMS): print `open_slide_blade_black` in black and
`open_slide_blade_marks` in white instead of `open_slide_blade`. Load both files at once and let the slicer
treat them as one object with two parts (Bambu Studio / OrcaSlicer ask about it), then give the marks part the
white filament. The marks are 0.6 mm inlays on both faces, at the blade edges only (never across the cord
rings). One shows right at the housing edge only when the blade is fully closed (tip side), the other only when
it is fully open (exit side); in between both are hidden in the housing. A missing mark at an end = the gate did
not get there. `MARKS = False` in the script switches them off.

**Junction box** — `stl/wago_box/`, one per gate (3 × WAGO 221-2411, screwed or taped to the wall next to the gate)

| Part | Qty | Bed side |
|---|---|---|
| `wago_box_body` (screw lugs) or `wago_box_body_tape` (flat back for double-sided tape) | 1 | floor |
| `wago_box_lid` | 1 | top face, hook up (fits both bodies) |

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
| `stl/hub_hat_enclosure/` or `stl/hub_hat_enclosure_no_button/`: the same panel, deeper, for the [hub HAT](../pcb/hub-hat) | the same parts; the back plate has the standoffs for the Pi + HAT |
| `stl/controller_enclosure/` | `esp_tray`, `esp_lid`, `esp_board_clamp_print2` (2 clamps), `esp_usb_plug` |
| `stl/remote_enclosure/` | `remote_body` (as it stands, button face on the bed), `remote_lid` (outer face on the bed) |

The controller box has slots for 4 thin servo cables, 1 thick one (DS3218), a button and the power cable. With more
gates, stack two flat servo cables in one slot, or edit `SLOTS` in `cad/controller_enclosure.py`.

## Extras

`stl/pipe_reducer/` — 50 → 40 mm reducers for a hose or a machine port: a straight cone, a one-piece elbow, and the
same elbow split in two halves that print flat (screwed with M3, sealed with a bead of silicone).

![coupler, nozzles, centring ring and bench dogs](img/magnetic_tools.png)

`stl/magnetic_tools/` — a magnetic coupler for the end of a flexible hose and nozzles that snap onto it: the
classic flat one with a round handle, a thin crevice nozzle, and a wide one (150 × 20 mm mouth) that lies on the bench
and is held by a bench dog with an O-ring. The dog is a separate part for a 19 or 20 mm hole; `--dog 16,25` makes
other diameters (12 to 35 mm), and all of them fit the same nozzle. The files are for a hose of **50 mm inside** diameter; `python cad/magnetic_tools.py --hose 40` makes the set
for another hose, `--socket 49.5` for a smooth cuff of that outside diameter (parts of different sets do not fit
each other). The folder has its own print list.

1. Print `fit_test_hose_50` first: the hose must go over it, a magnet must drop into the pocket.
2. Magnets (8 × 3 mm, 6 per face) go in from the **back** of the flange, down to the thin skin, with a drop of glue.
   All magnets of the coupler show the same pole to the face, those of every nozzle the opposite one. Mark one side of
   the whole magnet stack with a pen before taking it apart, and check the first pair by hand before gluing.
3. Glue a centring ring into each nozzle, cone end first. The coupler gets no ring.
4. Bench dog: two M3 inserts into the nozzle, two M3×16 from below (dogs under 18.5 mm: one screw), then the O-ring.

![cable clips](img/cable_clips.png)

`stl/cable_clips/` — wall clips for 1, 2, 3, 4 or 5 network cables of **7 mm** diameter, side by side; the cables are
just pushed in from the front. The flat back takes 19–20 mm wide double-sided tape. Print them as they stand (profile
on the bed): lying on their back the arms would break off along the layers. PETG is better than PLA here, the arms
have to bend. `python cad/cable_clips.py --cable 6` makes them for another cable; if they hold too hard or too
loosely, change `OPENING_RATIO`.

## Changing the parts

Every generator is a plain [CadQuery](https://cadquery.readthedocs.io) script with its settings at the top and a
self-test that checks for collisions, wall thickness, screw access, bed size and assembly order.

First create the Python environment: `cad\setup_venv.bat` on Windows, `bash cad/setup_venv.sh` on Linux / macOS
(a `.venv` with CadQuery; details in [cad/README.md](../cad/README.md#python-environment)). Then, with `python`
meaning `.venv\Scripts\python` (Windows) or `.venv/bin/python`:

```bash
python cad/gates.py                          # sizes + self-test, then STL + STEP in stl/slide/, stl/butterfly/
python cad/gates.py --pipe DRAIN75           # other pipe size (DRAIN50, DRAIN75, DRAIN110, or CUSTOM in the file)
python cad/gates.py --no-export              # sizes + self-test only
python cad/hub_enclosure.py --no-button
python cad/build_all.py                      # everything, a few minutes
```

Every script writes its STL and STEP files on every run, also when you run it in a CAD viewer (set `EXPORT = False`
at the top for preview only). From the command line the self-test runs first; in a viewer it does not, so run the
script once from the command line (or `build_all.py`) before you print. STEP files are not kept in git.

To see the model: Untitled 3000 with its OCP CAD Preview plugin (**CAD: Show 3D Preview**), or
[CQ-editor](https://github.com/CadQuery/CQ-editor) and F5.

Values worth measuring before you print, all at the top of their script:

| Script | Measure |
|---|---|
| `gates.py`, `open_slide_gate.py`, `pivot_gate.py` | `PIPE_OD` / `PIPE_ID` of your pipe, `SOCKET_DIAMETER_CLEARANCE` (fit rings), servo dimensions (`SERVO_*`, `DS_*`), especially `SERVO_HORN_FACE_FROM_EAR` / `DS_HORN_FACE_FROM_EAR` |
| `hub_enclosure.py` | `LCD_PANEL_T`, `LCD_BACK_CLEAR`, `ENC_BODY_X/Y`, `PI_HEADER_H`, `NOTCH_W` |
| `hub_hat_enclosure.py` | as above (without `PI_HEADER_H`), plus `HAT_XH_H`, `HAT_TERM_H`, `LCD_CONN_L/W` |
| `controller_enclosure.py` | `BOARD_L/W` (perfboard), `ESP_L/W`, `USB_Z_ABOVE_BOARD` (after soldering the headers), `SLOTS` |
| `remote_enclosure.py` | `HOLDER_*` (battery holder), `SW_*` (microswitch) |
| every script | `M3_INSERT_PILOT_D` for your heat-set inserts |
