# Hub HAT, files for JLCPCB assembly

The board is identical to the [hub HAT](../hub-hat); this folder adds what JLCPCB needs to solder it: a parts list with
their part numbers and the part positions. Connectors, wiring and software are described there.

![top](render_top.png)

## Order

1. [jlcpcb.com](https://jlcpcb.com) → upload `dustcontrol_hub_hat_jlc_gerbers.zip`. 2 layers, 1.6 mm, default options, 5 pieces.
2. Turn on **PCB Assembly** and set:

   | Option | Value |
   |---|---|
   | PCBA Type | Economic |
   | Assembly Side | Top Side |
   | PCBA Qty | 2 (the minimum) or 5 |
   | Confirm Parts Placement | **Yes** |
   | Other requirements | the text below |
   | everything else | leave as it is |

   ```text
   J1 and J4 are not assembled. Please keep their holes free of solder.
   ```

3. Go on to **Bill of Materials** and upload `jlc_bom.csv` (BOM) and `jlc_cpl.csv` (CPL) **from this folder**: the files
   of the other board have the same names.
4. Parts list: every line must be found and in stock. J1 and J4 are not on it, that is correct.
5. **Component Placements**: compare the preview with the picture below. **Red dot = pin 1 (cathode of D1),
   red arrow = side where the wire goes in.** Look twice at U1 and D1, and at J3, J5, J6, J7: the JST bodies must cover
   the white outlines exactly, with the slots towards the Raspberry Pi header. If a part differs, select it and turn it
   in the preview.
6. The price is complete only on the last page, with parts, shipping and tax.
7. A few hours after ordering, check the final placement in **Order History → DFM Analysis**, before production starts.

![assembly](assembly_top.png)

## What you solder yourself

**J1**, the 2×20 female header (8.5 mm), on the **bottom** side. Economic assembly covers one side only, and the
two-sided service costs more than these 40 joints are worth. J4 is optional (display with pins instead of the cable).

Put the header in from the bottom and solder it on the top; from the top side the pins would be mirrored and not fit
the Pi. To get it straight, push the header onto the Pi's pins, lay the HAT on it, solder two corner pins, check that
it sits flat, then take it off the Pi and solder the rest.

J3 takes a cable with a small white PH 2.0 mm plug. If yours ends in single female pins on the Pi side, solder a 1×8
male pin header into J4 and plug it in there.

| File | |
|---|---|
| `dustcontrol_hub_hat_jlc.kicad_pro`, `.kicad_sch`, `.kicad_pcb` | KiCad 7 project, part numbers in the LCSC field |
| `dustcontrol_hub_hat_jlc_gerbers.zip` | Gerbers and drill files |
| `jlc_bom.csv`, `jlc_cpl.csv` | parts list and part positions |
| `dustcontrol_hub_hat_jlc_schematic.pdf` | schematic |

F1 is the 24 V version of the same fuse (MF-MSMF110/24X-2); the 6 V one is out of production. Not built yet: order the
smallest quantity first.
