# Gate controller HAT

A carrier board for a **30-pin ESP32 DevKit V1**: 15 servo outputs with push-in terminals, the servo supply input
with a fuse, and a servo supply measurement. Replaces the perfboard in the controller box.

![top](render_top.png)

| | |
|---|---|
| Size | 100 × 68 mm, 2 layers, 4 × M3 holes in the corners |
| Servo outputs | 15 × Degson DG250-3.5-03P (push-in, no screwdriver): **1 signal, 2 +5 V, 3 GND** |
| Signals | ESP32 GPIO → 330 Ω → terminal (GPIO 23 22 21 19 18 17 16 4 13 14 27 26 25 33 32, printed next to each terminal) |
| Servo supply | J1 (5 V, screw terminal) → 4 A resettable fuse → +5 V ring through every terminal; 1N5822 across the rail trips the fuse on reversed polarity; 1000 µF bulk |
| ESP32 supply | three ways: its own USB (the board leaves a gap at the USB end), **its own 5 V supply on J19 (ESP 5V)**, or close JP2 (ESP<-SERVO) to run it from the servo supply. J19 and JP2 feed VIN through a 1N5819, which keeps them apart from the USB 5 V. With two supplies a servo stalling or the servo supply dipping cannot reset the ESP32 |
| Grounds | JP1 joins the ESP32 ground and the servo ground. Keep it closed, also with two supplies: the servos read the signal against their own ground, so the two grounds must meet (the currents still stay apart) |
| Measurement | servo +5 V → 10k/10k divider → GPIO34 (ADC1) |
| ESP32 socket | J2 one row, J3 the other row in two positions: 0.9 in (22.86 mm) or 1.0 in (25.4 mm) between the rows. Solder the female header into the one that fits your DevKit |

Files: `dustcontrol_hat.kicad_pro` (KiCad 7 or newer), schematic PDF, `dustcontrol_hat_gerbers.zip` (Gerber + Excellon,
ready for JLCPCB, PCBWay, ...), `bom.csv` (parts with TME order codes).

Assembly: low parts first (the resistors and C3 sit under the ESP32), then the diodes, capacitors, fuse, headers and the
terminals. The terminals must be pushed fully down before soldering, wire entries facing the board edge.

The hub only needs the GPIO number of each gate (`gates:` → `pin` in `hub/config.yaml`); it is printed next to each
terminal (CH1 IO23 ... CH15 IO32). The CH numbers are just for finding the terminal.
