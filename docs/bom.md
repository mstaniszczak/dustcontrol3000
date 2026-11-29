# Bill of materials

Quantities are per unit, so you can scale them to your shop: one hub and one gate controller, then one gate per
branch, one power-meter plug per machine and one remote per bench you want to switch by hand. The example
configuration has 3 machines and 2 benches (5 gates, 3 plugs).

Part names are the ones the design was built and tested with. Close equivalents usually work, but
**measure your parts before printing**: every generator has its key dimensions at the top of the script and a
self-test that tells you when something no longer fits.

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

Pick a gate type per branch. All three work with the same controller and the same calibration.

| Gate | Servo | Best for | Pipe sizes |
|---|---|---|---|
| **Butterfly** (`cad/gates.py`) | MG90S (metal gear, 9 g) | machines with fine dust; compact and cheap | bore up to 60 mm (50 mm drain pipe) |
| **Slide** (`cad/gates.py`) | DS3218MG (20 kg) | shavings and chips: fully open bore, nothing in the airflow | 50, 75 and 110 mm drain pipe |
| **Pivot** (`cad/pivot_gate.py`) | DS3218MG (20 kg) | a swinging plate in a flat housing; seals on either face | 50 and 75 mm (110 mm does not fit a 256 mm bed) |

**Butterfly gate, per gate**

| Part | Qty |
|---|---|
| MG90S servo with its horn and screws | 1 |
| M3 heat-set insert + M3×14 screw | 6 + 6 |
| TPU filament 1.75 mm (95A–96A) as gasket cord | ≈ 0.3 m |

**Slide gate, per gate**

| Part | Qty |
|---|---|
| DS3218MG servo with the round 25T horn from its kit | 1 |
| M3 heat-set inserts | 15 |
| M3×16 screws (case) | 8 |
| M3×8 screws (servo pod 3, servo ears 4) | 7 |
| TPU filament 1.75 mm as gasket cord | ≈ 1.1 m |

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
GND at the servo. Keep servo cables away from 230 V wiring.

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
