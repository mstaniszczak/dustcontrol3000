# Gate controller HAT, version for JLCPCB assembly

The same circuit as the [hand-soldered HAT](../gate-controller-hat), changed so that JLCPCB can deliver it soldered.
Plug in the ESP32, set the jumpers, done. Size, mounting holes, GPIO order and firmware are the same.

![top](render_top.png)

## What is different

| | Hand-soldered | This one |
|---|---|---|
| Resistors, C2, C3, diodes | through-hole | SMD: 1206 and SMA, all from JLCPCB's basic library |
| R1–R15 | 330 Ω | 300 Ω (a basic part; anything from 220 to 470 Ω works) |
| Servo terminals | Degson DG250-3.5-03P | Kefa KF250-3.5-3P**-2**: same holes, wires enter from the board edge |
| ESP32 socket, upper row | one row, 0.9 or 1.0 in | 2×15 socket, fits DevKits with either row spacing |

**Terminals: order the variant ending in `-2` only.** `-1` has the pins the other way round; in this board its wire
entries would face the middle of the board.

## Order

1. [jlcpcb.com](https://jlcpcb.com) → upload `dustcontrol_hat_jlc_gerbers.zip`. 2 layers, 1.6 mm, default options, 5 pieces.
2. Turn on **PCB Assembly**: Economic, top side, 2 pieces (the minimum), *Confirm Parts Placement*: yes.
3. Upload `jlc_bom.csv` and `jlc_cpl.csv`.
4. Parts list: every line must be found and in stock. The one to watch is the terminal (C475164): a board needs 15 and
   only a few hundred were in stock when this was made.
5. Placement preview: compare it with the picture below. **Red dot = pin 1 (cathode of the diodes, + of C1), red arrow
   = side where the wire goes in.** Rotations of through-hole parts are the least certain; turn a part in the preview
   if it differs, or describe it in the order remark.

![assembly](assembly_top.png)

Not in the order: the ESP32 DevKit (30 pins) and two 2.54 mm jumper caps. JP1 (GND LINK) stays closed, always.

| File | |
|---|---|
| `dustcontrol_hat_jlc.kicad_pro`, `.kicad_sch`, `.kicad_pcb` | KiCad 7 project, part numbers in the LCSC field |
| `dustcontrol_hat_jlc_gerbers.zip` | Gerbers and drill files |
| `jlc_bom.csv`, `jlc_cpl.csv` | parts list and part positions |
| `dustcontrol_hat_jlc_schematic.pdf` | schematic |

The layout passes KiCad's design rule check and has the same connections as the hand-soldered board. It has not been
built yet: order the smallest quantity first, and check for shorts between 5 V and GND before connecting a supply.
