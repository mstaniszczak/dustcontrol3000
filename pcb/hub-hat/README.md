# Hub HAT (Raspberry Pi Zero)

A small board that plugs onto the Raspberry Pi Zero W / Zero 2 W of the hub and replaces the wires soldered to
the header pins: connectors for the screen, the encoder, three buttons and the hub button, a filter on every input
and an optional 5 V input on screw terminals. KiCad 7 project, two layers, 65 × 40 mm (the Pi Zero's 65 × 30 plus a
10 mm strip for the connectors), one SMD part smaller than 1206 (the ideal diode, SOT-23-5).

<p align="center"><img src="render_top.png" width="48%" alt="top"> <img src="render_bottom.png" width="48%" alt="bottom"></p>

| File | |
|---|---|
| `dustcontrol_hub_hat.kicad_sch`, `.kicad_pcb`, `.kicad_pro` | KiCad project (standard KiCad libraries only) |
| `dustcontrol_hub_hat_gerbers.zip` | Gerbers + drill files, ready to order (2 layers, 1.6 mm) |
| `dustcontrol_hub_hat_schematic.pdf` | schematic |
| `bom.csv` | parts with TME order codes |

## Connectors

| Connector | Pins | Goes to |
|---|---|---|
| **J1** 2×20 female header, on the **bottom** side | | the Pi's header |
| **J3** LCD PH2.0 | VCC GND DIN CLK CS DC RST BL | the Waveshare 2.4" LCD cable as it comes |
| **J4** LCD 2.54 (optional) | the same, pin 1 = VCC (square pad) | a display module with pins, or Dupont wires |
| **J5** ENCODER, JST XH 5 | GND S1 S2 KEY VCC | the encoder module, pin for pin |
| **J6** BUTTONS, JST XH 4 | UP DOWN ENTER GND | three buttons, each from its pin to GND |
| **J7** HUB BUTTON, JST XH 2 | SIG GND | the 22 mm bench button on the hub |
| **J2** 5V IN (optional) | + (top) − | a 5 V supply instead of the micro-USB |

| Signal | Pi pin | BCM | Pull-up | Filter |
|---|---|---|---|---|
| encoder S1 / S2 | 29 / 31 | 5 / 6 | 10 kΩ | 1 kΩ + 10 nF |
| encoder KEY | 33 | 13 | 10 kΩ | 1 kΩ + 100 nF |
| UP / DOWN / ENTER | 36 / 38 / 40 | 16 / 20 / 21 | 10 kΩ | 1 kΩ + 100 nF |
| hub button | 37 | 26 | 1 kΩ (wetting current for industrial contacts) | 1 kΩ + 100 nF |
| LCD DIN, CLK, CS, DC, RST, BL | 19, 23, 24, 22, 13, 12 | 10, 11, 8, 25, 27, 18 | | |

The software is the same as with hand wiring; for the buttons set `buttons: enabled: true` in `hub/config.yaml`
([configuration](../../docs/configuration.md#buttons)).

## Why the encoder works better on it

The usual trouble with the knob is noise: long, loose wires next to each other, joints on neighbouring header pins,
and the Pi's weak internal pull-ups. On the HAT every input has a strong pull-up right at the connector, 1 kΩ in
series and a capacitor at the Pi pin (the Pi's inputs have Schmitt triggers), and the panel wires plug into locking
JST XH connectors. Use a short cable to the encoder (twisted or a ribbon is fine), and keep it away from mains wires.

## Power

5V IN → PTC fuse F1 (1.1 A) → SS34 to GND (a reversed supply makes it conduct and trips the fuse) → ideal diode U1
(MAX40200, 85 mV at 1 A) → the Pi's 5 V pins. Leave J2, F1, D1, U1, C1 and C2 off if you power the Pi by USB only.

U1 stops the Pi's USB supply from feeding back into J2. The Pi Zero itself has no such protection on its USB socket:
with both supplies connected the higher one powers the Pi and pushes a little current back into the other. A USB
charger does not mind; do not connect a computer's USB port while J2 is powered.

## Assembly

1. SMD parts first. The filter block (seven columns, one per input, from left: S1, S2, KEY, UP, DOWN, ENTER, HUB):
   top row **10 kΩ** ×6 and **1 kΩ** in the right-most column (hub button); middle row **1 kΩ** ×7; bottom row
   **10 nF** in the two left columns (S1, S2), **100 nF** in the other five.
2. U1 (pin 1 / dot at the top left, towards F1), D1 (band = cathode at the bottom end, as on the silkscreen),
   F1, C1, C2, C3.
3. The connectors on the top side; J1 (2×20 female header) on the **bottom** side, soldered from the top.
4. Standoffs: 11 mm M2.5 between the Pi Zero and the HAT (8.5 mm header + the Pi's 2.5 mm plastic). H5 / H6 near
   the connector strip are for the enclosure, so the board does not flex when you plug in a cable.

## Enclosure

`cad/hub_hat_enclosure.py` (print files in `stl/hub_hat_enclosure/`): the hub panel made deeper for the Pi + HAT.
Male-female M2.5 × 11 mm standoffs go through the Pi's holes into the back plate, the HAT is screwed onto them, and a
printed post holds the connector strip at H5. Notches in the bottom wall for the micro-USB plug or the 5V IN cable.
There are no holes for the up / down / enter buttons yet.

Check before plugging in: no short between 5 V, 3.3 V and GND (pins 2, 1 and 6 of J1).

## Licence

MIT, like the rest of the repository.
