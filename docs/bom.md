# Bill of materials

Quantities are per unit, so you can scale them to your shop: one hub and one gate controller, then one gate per
branch, one power-meter plug per machine and one remote per bench you want to switch by hand. The example
configuration has 3 machines and 2 benches (5 gates, 3 plugs).

Part names are the ones the design was built and tested with. Close equivalents usually work, but
**measure your parts before printing**: every generator has its key dimensions at the top of the script and a
self-test that tells you when something no longer fits.

Every **M3 heat-set insert** in this list is the common knurled brass M3 × 5 × 5 (5 mm long, 5 mm outer
diameter). For other inserts check the hole size with `stl/test_coupons/insert_fit_test.stl` first.

## Hub (wall panel with screen and knob)

| Part | Qty | Notes |
|---|---|---|
| Raspberry Pi Zero W or Zero 2 W, **with** the 2×20 pin header | 1 | Wi-Fi is required. Runs the logic, the MQTT broker, the screen and the stats page |
| microSD card, 8 GB or more | 1 | |
| Waveshare 2.4" LCD Module (ILI9341, SPI, 320×240) | 1 | comes with an 8-pin PH2.0 cable |
| Rotary encoder module with push button (pins GND, S1, S2, KEY, VCC) | 1 | EC11-style module with M7 thread |
| Knob for the encoder | 1 | |
| 5 V power supply, ≥ 1.2 A, micro-USB | 1 | not shared with the servos |
| 22 mm push button, normally open (e.g. Schneider XB7NA31) | 0–1 | optional bench button on the hub (`cad/hub_enclosure.py`; `--no-button` gives the box without it) |
| Hookup wire, about 10 cm pieces | 13 | soldered to the Pi header pins |
| Heat-shrink tube, 1.5–2 mm | 15 cm | one piece on every soldered pin |
| M3 heat-set insert + M3×8 screw | 5 + 5 | 4 for the back plate, 1 for the LCD clamp |
| M2.5×5 self-tapping screw | 4 | Pi on the printed standoffs |
| Wall screw (head ≤ 8.5 mm, shank ≤ 4.5 mm) + plug | 2 | keyholes, 70 mm apart |

## Gate controller (box near the gates)

| Part | Qty | Notes |
|---|---|---|
| ESP32 DevKit (ESP-WROOM-32, CP2102 or CH340 USB), 30 or 38 pins | 1 | not an S2/S3/C3: the firmware uses the classic ESP32 pin map |
| Perfboard 50 × 70 mm | 1 | measure it, the box is built around it |
| Female pin header strips (1×15 or 1×19, to match your DevKit) | 2 | socket for the ESP32 |
| Male pin header 1×3 | 1 per gate | servo connectors |
| 2-pin screw terminal, 5 mm pitch | 1–2 | 5 V input (+ a wired bench button, optional) |
| Electrolytic capacitor 1000–2200 µF, ≥ 10 V, ≤ 20 mm tall | 1 | across the 5 V input |
| Ceramic capacitor 100 nF | 1 | |
| Schottky diode 1N5819 | 1 | 5 V supply → ESP32 VIN (USB alone then cannot power the servos) |
| Resistor 330 Ω | 1 per gate | in series with each servo signal |
| 5 V power supply, 5 A (more for many large servos) | 1 | powers the servos and the ESP32 |
| Wire for the 5 V rails, ≥ 0.75 mm² | 30 cm | |
| M3 heat-set insert + M3×8 screw | 6 + 6 | 4 for the lid, 2 for the board clamps |
| Screw Ø4 mm | 2 | mounting ears |
| Cable ties 2.5 mm | 1 per cable | strain relief at the slots |

## Gates (one row per gate)

Pick a gate type per branch. All four work with the same controller and the same calibration.

**Which servo.** The gate scripts pick the servo themselves: the first one that can open the gate against a shop
vacuum pulling 20 kPa on a closed gate, with friction 0.5 and 20 % to spare (`VACUUM_KPA`, `FRICTION`,
`SERVO_MARGIN`; set `SERVO` to force one). They all have the same standard 40 × 20 mm case and 25T spline and run on
the 5 V servo supply: DS3218MG (19 kg·cm at 5 V) and DS3235 (29 kg·cm at 5 V, draws up to 1.9 A when stalled). For
110 mm pipe they pick the **270° version** of the DS3235: its wider sweep allows a smaller pinion, which needs less
torque. The script prints which servo it chose, and the `PRINT_LIST.txt` of each folder names it.

| Gate | Servo | Best for | Pipe sizes |
|---|---|---|---|
| **Butterfly** (`cad/gates.py`) | MG90S (metal gear, 9 g) | machines with fine dust; compact and cheap, but it does not seal completely when closed | bore up to 60 mm (50 mm drain pipe) |
| **Slide** (`cad/gates.py`) | DS3218MG (20 kg); DS3235 270° at 110 mm | shavings and chips: fully open bore, nothing in the airflow | 50, 75 and 110 mm drain pipe |
| **Open slide** (`cad/open_slide_gate.py`) | DS3218MG (20 kg); DS3235 270° at 110 mm | the blade leaves a small housing: little filament, no dust pocket, state visible at a glance; the vacuum pulls the blade onto a cord ring, so it seals better the harder it pulls. The blade has a window, so even open the gate leaks only through the play over the cord rings (about 3 % of the bore area at 50 mm, about 1.3 % at 110 mm, instead of about 16 % with a plain blade). The servo lies under the housing; the housing is 80 mm long at 50 mm pipe. Needs free space on both sides for the blade | 50, 75 and 110 mm |
| **Pivot** (`cad/pivot_gate.py`) | DS3218MG (20 kg) | a swinging plate in a flat housing; seals on either face | 50 mm |

**Butterfly gate, per gate**

| Part | Qty |
|---|---|
| MG90S servo with its horn and screws | 1 |
| M3 heat-set insert + M3×14 screw | 6 + 6 |
| TPU filament 1.75 mm (95A–96A) as gasket cord | ≈ 0.3 m |

**Slide gate, per gate**

| Part | Qty |
|---|---|
| DS3218MG servo with the round 25T horn from its kit (110 mm: DS3235, 270° version) | 1 |
| M3 heat-set inserts | 15 |
| M3×16 screws (case) | 8 |
| M3×8 screws (servo pod 3, servo ears 4) | 7 |
| TPU filament 1.75 mm as gasket cord | ≈ 1.1 m |

**Open slide gate, per gate**

| Part | Qty |
|---|---|
| DS3218MG servo (110 mm: DS3235, 270° version) with the round 25T horn from its kit and 2–4 self-tapping screws ≈ 2 mm (MG90S kit screws, 7.5 mm, are the right length) | 1 |
| M3 heat-set inserts | 14 |
| M3×16 screws (housing) | 6 |
| M3×8 screws (servo cap 4, servo ears 4) | 8 |
| TPU filament 1.75 mm as gasket cord | ≈ 0.35 m (50 mm pipe), ≈ 0.7 m (110 mm) |
| optional: 4 mm acrylic for a laser-cut blade (instead of printing it) | 1 |

**Junction box, per gate** (`wago_box`: joins the servo lead to the cable from the controller; fits any gate)

| Part | Qty |
|---|---|
| WAGO 221-2411 inline connectors | 3 |
| zip ties up to 3.6 mm wide (strain relief) | 2 |
| wood screws up to 4 mm (to the wall), or double-sided foam tape for `wago_box_body_tape` | 2 |

**Pivot gate, per gate**

| Part | Qty |
|---|---|
| DS3218MG servo with the round 25T horn from its kit | 1 |
| M3 heat-set inserts | 24 |
| M3×16 screws (housing) | 12 |
| M3×8 screws (clean-out lids 8, servo ears 4) | 12 |
| TPU filament 1.75 mm as gasket cord | ≈ 1.5 m |

**Servo cables.** Standard servo extension cable is fine for MG90S. For a DS3218 more than a metre or two from
the controller use 3 × 0.5 mm² cable (it draws 2–3 A when stalled) and solder a 470 µF capacitor across 5 V and
GND at the servo. Keep servo cables away from 230 V wiring. Twisted-pair network cable (Cat5/6) also works if you
use a whole pair for +5 V and another for GND (two wires twisted together in each WAGO) and one wire for the signal.

## Magnetic hose tools (optional)

| Part | Qty | Notes |
|---|---|---|
| Neodymium disc magnets 8 × 3 mm | 6 per coupler + 6 per nozzle | 24 for the coupler and all three nozzles (8 per face above a 60 mm bore) |
| Hose clamp | 1 | a bridge ("spiro") clamp for spiral hoses |
| O-ring 14 × 2.5 mm (19 mm dog) or 15 × 2.5 mm (20 mm dog) | 1 | bench dog; the print list names the one for other sizes |
| M3 heat-set inserts + M3×16 socket head screws | 2 + 2 | bench dog |

## Machines, vacuum and pipes

| Part | Qty | Notes |
|---|---|---|
| Shelly Plug PM Gen3 (power meter) | 1 per machine | tells the hub when the machine runs. Check its rating against your machine, motors draw a large inrush current |
| Shelly Plug S Gen3 (relay) | 0–1 | optional: switches the vacuum. Without it the hub only shows when to switch the vacuum on |
| Shop vacuum or dust extractor | 1 | for automatic start it must run as soon as power comes on |
| Cyclone separator | 1 | recommended in front of the vacuum |
| Drain pipe (HT / PVC), fittings, hose | | the gates are made for 50, 75 or 110 mm drain pipe (other sizes: `PIPE = 'CUSTOM'`) |
| Wi-Fi network, 2.4 GHz | | everything connects to it; the Pi needs a fixed address (DHCP reservation) |

## Bench remote (optional, one per bench)

| Part | Qty | Notes |
|---|---|---|
| ESP32-C3 SuperMini (or Seeed XIAO ESP32-C3) | 1 | |
| Omron D2F microswitch, pin plunger, **no** lever | 1 | not D2F-01 (contacts too weak), not D2FC (mouse switch) |
| 3 × AAA battery holder with leads | 1 | with `POWER_BY_BUTTON = True` the button switches the battery |
| M3 heat-set insert + M3×8 countersunk screw | 2 + 2 | |
| LED + 330 Ω resistor | 0–1 | optional confirmation blink |

## Printing

| Material | Used for |
|---|---|
| PETG or PLA | every printed part (PETG for the parts near the vacuum and for the remote) |
| TPU 95A–96A, 1.75 mm | gasket cord (used as filament, not printed) and the optional TPU clean-out plug |

The print list with orientations is in [printing.md](printing.md).
