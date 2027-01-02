# Hub HAT, files for JLCPCB assembly

The board is identical to the [hub HAT](../hub-hat); this folder adds what JLCPCB needs to solder it: a parts list with
their part numbers and the part positions. Connectors, wiring and software are described there.

![top](render_top.png)

## Order

1. [jlcpcb.com](https://jlcpcb.com) → upload `dustcontrol_hub_hat_jlc_gerbers.zip`. 2 layers, 1.6 mm, default options, 5 pieces.
2. Turn on **PCB Assembly**: Economic, top side, 2 pieces (the minimum), *Confirm Parts Placement*: yes.
3. Upload `jlc_bom.csv` and `jlc_cpl.csv`.
4. Parts list: every line must be found and in stock.
5. Placement preview: compare it with the picture below. **Red dot = pin 1 (cathode of D1), red arrow = side where the
   wire goes in.** Look twice at U1 and D1, and at the open side of the JST connectors. Turn a part in the preview if it
   differs, or describe it in the order remark.
6. Order remark: *"J1 and J4 are not assembled. Please keep their holes free of solder."*

![assembly](assembly_top.png)

## What you solder yourself

**J1**, the 2×20 female header (8.5 mm), on the **bottom** side. Economic assembly covers one side only, and the
two-sided service costs more than these 40 joints are worth. J4 is optional (display with pins instead of the cable).

| File | |
|---|---|
| `dustcontrol_hub_hat_jlc.kicad_pro`, `.kicad_sch`, `.kicad_pcb` | KiCad 7 project, part numbers in the LCSC field |
| `dustcontrol_hub_hat_jlc_gerbers.zip` | Gerbers and drill files |
| `jlc_bom.csv`, `jlc_cpl.csv` | parts list and part positions |
| `dustcontrol_hub_hat_jlc_schematic.pdf` | schematic |

F1 is the 24 V version of the same fuse (MF-MSMF110/24X-2); the 6 V one is out of production. Not built yet: order the
smallest quantity first.
