"""Dust Control 3000 -- bench remote enclosure: 3 x AAA holder + ESP32-C3 SuperMini + microswitch.

The button is a flexing tongue cut into the solid face of the body, flush with the surface: a flat object cannot
press it, a fingertip can.  The microswitch sits in a cradle on the inside of the screwed back lid, plunger towards
the tongue.

TWO printed parts, no supports:
  remote_body open-top box, printed as it stands: the button face lies on the bed, so the layers run
              along the arm.  Battery holder at one end, electronics bay at the other (USB-C in the end wall).
  remote_lid  back plate that drops into the body, hooked with two tabs at the holder end and screwed
              at the USB end.  Carries the switch cradle.  Print OUTSIDE FACE DOWN (the STL is already flipped).

HARDWARE (not printed)
  3 x AAA holder with leads, ESP32-C3 SuperMini, subminiature microswitch WITHOUT lever (D2F size),
  2 x M3 heat-set insert, 2 x M3x8 countersunk screw.

ASSEMBLY
  Solder the wires to the switch first, push it into the lid cradle terminals-first (a drop of glue keeps
  it there), lead the wires out through the notch.  Leave them long enough to open the lid.
  The board rests on four corner posts: fix it with a drop of hot glue.

WIRING (firmware: POWER_BY_BUTTON = True)
  holder +  -> switch COM,   switch NO -> board pin 5V,   holder -  -> board GND.   Never the BAT pads.

MEASURE YOUR PARTS FIRST: holders and microswitches differ between makers.  Set HOLDER_* and SW_* below
and run the script again; the self-test stops with a message if something no longer fits.

Run:  python remote_enclosure.py          (self-test, then writes stl/remote_enclosure/; --no-export: test only)
      In a CAD viewer that provides show_object (Untitled 3000's OCP CAD Preview, CQ-editor) the script shows
      the parts, runs the self-test and writes the files too (EXPORT = False: preview only).
"""
import math
import os
import sys

import cadquery as cq

# ----------------------------------------------------------------------------- parts you bought
HOLDER_L = 53.0          # 3 x AAA holder, outer size.  MEASURE YOURS.
HOLDER_W = 38.0
HOLDER_H = 13.0

BOARD_L = 22.5           # ESP32-C3 SuperMini, USB-C on one short edge
BOARD_W = 18.0
BOARD_T = 1.0            # bare PCB thickness
BOARD_SEAT = 3.0         # PCB underside above the floor (solder joints + the arm moving underneath)
USB_Z_ABOVE_PCB = 1.6    # centre of the USB-C socket above the PCB top face

SW_L = 12.8              # microswitch body, D2F size.  MEASURE YOURS.
SW_W = 5.8
SW_H = 6.5
SW_PLUNGER = 1.2         # how far the plunger stands above the body when free
SW_PLUNGER_OFFSET = 0.0  # plunger position along the body, from the body centre (+ = towards the USB end)
SW_TERMINAL = 3.5        # length of the solder terminals under the body

M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5

# ----------------------------------------------------------------------------- enclosure
FIT = 0.2                # clearance per side around the holder
FLOOR = 1.4              # floor = tongue thickness
WALL = 2.4               # wall below the lid ledge
LEDGE = 0.8              # ledge the lid rests on (wall above the ledge is WALL - LEDGE)
LID_T = 1.6
LID_FIT = 0.2            # clearance per side between lid and body
GUARD = 1.0              # body rim above the lid (the wall over the tab slots)
CORNER_R = 3.0           # outer vertical corners
PARTITION_T = 1.2        # low rib between holder and electronics bay
PARTITION_H = 4.0        # stays below the switch cradle that hangs from the lid
BAY_L = 23.5             # electronics bay, along the enclosure
PILLAR = 7.3             # square pillars with the inserts (bay corners at the USB end)
PILLAR_R = 3.0           # rounded pillar corner towards the bay
LID_BOSS_H = 1.4         # lid is thicker at the screws so a countersunk head sits flush
LID_BOSS_D = 6.4
CSK_D = 6.2              # countersink for an M3 countersunk screw
M3_CLEAR_D = 3.4
TAB_W = 6.0              # lid tabs hooked into the holder-end wall
TAB_OUT = 1.6
USB_OPEN_W = 13.0        # big enough for the plug overmould (the socket sits behind the wall)
USB_OPEN_H = 7.0

# ----------------------------------------------------------------------------- button (tongue in the floor)
PAD_D = 15.0             # round pad, about a fingertip
ARM_W = 9.0
SLOT = 1.0               # width of the cut around the tongue (first layer squish narrows it)
TONGUE_ROOT_X = 3.0      # where the arm joins the lid (from the cavity side wall)
NUB_D = 5.0              # flat nub on the pad; wider than the plunger so it stops on the switch body
NUB_H = 1.5
NUB_GAP = 0.3            # free gap between nub and plunger
PAD_BAY_Y = 8.6          # pad centre measured from the start of the bay
SW_X = 29.6              # switch / pad centre across the enclosure
BOARD_X0 = 7.45          # board left edge across the enclosure
BOARD_EDGE_POST_X = 21.5 # support under the short board edge, clear of the pad

BED_SIZE = 256.0
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False: off)

# ----------------------------------------------------------------------------- preview (CAD viewer only)
SHOW_REFS = True         # show the battery holder, board and switch the enclosure is checked against
EXPLODED = False         # lift the lid off the body
EXPLODE_MM = 25.0
EXPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stl', 'remote_enclosure')

# ----------------------------------------------------------------------------- derived
CW = HOLDER_W + 2 * FIT                      # cavity width  (x: 0 .. CW)
HL = HOLDER_L + 2 * FIT                      # holder pocket length (y: 0 .. HL)
Y_BAY = HL + PARTITION_T                     # bay starts here
CL = Y_BAY + BAY_L                           # cavity length (y: 0 .. CL), USB wall at y = CL
INNER_H = HOLDER_H + 0.6                     # floor top (z = 0) to lid underside
ZL = INNER_H                                 # lid underside
Z_TOP = ZL + LID_T + GUARD                   # body rim
OUT_W = CW + 2 * WALL
OUT_L = CL + 2 * WALL
OUT_H = FLOOR + Z_TOP
PAD_X = SW_X
PAD_Y = Y_BAY + PAD_BAY_Y
SW_Y = PAD_Y - SW_PLUNGER_OFFSET             # switch body centre
SW_TIP = NUB_H + NUB_GAP                     # free plunger tip above the floor
SW_FACE = SW_TIP + SW_PLUNGER                # plunger face of the switch body
SW_BACK = SW_FACE + SW_H                     # terminal face of the switch body (rests on the cradle rails)
SW_WELL = ZL - SW_BACK                       # room for the terminals between switch and lid
CRADLE_WALL = 1.0
CRADLE_BOTTOM = SW_BACK - 4.0                # cradle walls grip 4 mm of the switch body
BOARD_Y0 = CL - BOARD_L - 0.2                # board against the USB wall
PILLAR_TOP = ZL - LID_BOSS_H
SCREWS = [(PILLAR / 2, CL - PILLAR / 2), (CW - PILLAR / 2, CL - PILLAR / 2)]
TABS_X = [CW * 0.25, CW * 0.75]
TONGUE_L = PAD_X - TONGUE_ROOT_X             # flexing length, root to pad centre
PRESS_TRAVEL = NUB_GAP + SW_PLUNGER          # nub travel until it rests on the switch body


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def rbox(x0, x1, y0, y1, z0, z1, r):
    b = box(x0, x1, y0, y1, z0, z1)
    return b.edges('|Z').fillet(r) if r > 0.05 else b


def cyl(d, z0, z1, x, y):
    return cq.Workplane('XY').circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


# ----------------------------------------------------------------------------- tongue
def tongue_2d(grow, z0, z1):
    """Tongue outline (pad + arm), grown by 'grow', as a solid between z0 and z1."""
    pad = cyl(PAD_D + 2 * grow, z0, z1, PAD_X, PAD_Y)
    arm = box(TONGUE_ROOT_X - 20, PAD_X, PAD_Y - ARM_W / 2 - grow, PAD_Y + ARM_W / 2 + grow, z0, z1)
    return pad.union(arm)


def tongue_slot(z0, z1):
    """U-shaped cut: (tongue grown by SLOT) minus tongue, only on the pad side of the root."""
    slot = tongue_2d(SLOT, z0, z1).cut(tongue_2d(0.0, z0 - 1, z1 + 1))
    slot = slot.intersect(box(TONGUE_ROOT_X, CW + 5, PAD_Y - 50, PAD_Y + 50, z0, z1))
    for sgn in (-1, 1):                                                        # round stress relief at the root
        slot = slot.union(cyl(SLOT * 2, z0, z1, TONGUE_ROOT_X, PAD_Y + sgn * (ARM_W / 2 + SLOT)))
    return slot


# ----------------------------------------------------------------------------- body
def make_body():
    body = rbox(-WALL, CW + WALL, -WALL, CL + WALL, -FLOOR, Z_TOP, CORNER_R)
    body = body.faces('<Z').edges().chamfer(0.6)
    # cavity below the ledge, wider opening above it (the lid drops in and rests on the ledge)
    body = body.cut(rbox(0, CW, 0, CL, 0, ZL + 0.01, CORNER_R - WALL))
    body = body.cut(rbox(-LEDGE, CW + LEDGE, -LEDGE, CL + LEDGE, ZL, Z_TOP + 0.1, CORNER_R - WALL + LEDGE))

    add = box(0, CW, HL, Y_BAY, 0, PARTITION_H)                               # partition
    for sx, sy in SCREWS:                                                      # insert pillars
        pil = box(sx - PILLAR / 2, sx + PILLAR / 2, CL - PILLAR, CL, 0, PILLAR_TOP)
        # round the corner that points into the bay: the pressed pad passes just beside it
        sgn = 1 if sx < CW / 2 else -1
        ix, iy = sx + sgn * PILLAR / 2, CL - PILLAR
        corner = box(min(ix, ix - sgn * PILLAR_R), max(ix, ix - sgn * PILLAR_R), iy, iy + PILLAR_R, 0, PILLAR_TOP)
        pil = pil.cut(corner.cut(cyl(2 * PILLAR_R, 0, PILLAR_TOP, ix - sgn * PILLAR_R, iy + PILLAR_R)))
        add = add.union(pil)
    # board supports: seat under the PCB edge, fence outside it.  The corner next to the pad has no post
    # (it would stand on the tongue); the short edge gets a post further in and the long edge a fence stub.
    bx0, bx1, by0, by1 = BOARD_X0, BOARD_X0 + BOARD_W + 0.2, BOARD_Y0, CL
    post_top = BOARD_SEAT + BOARD_T + 1.0
    for cx_, cy_ in ((bx0, by0), (bx0, by1), (bx1, by1), (BOARD_EDGE_POST_X, by0)):
        add = add.union(box(cx_ - 1.4, cx_ + 1.4, cy_ - 1.4, min(cy_ + 1.4, CL), 0, post_top))
    add = add.union(box(bx1, bx1 + 1.3, CL - 6.7, CL - 4.5, 0, post_top))     # fence stub, clear of the pad slot
    add = add.union(cyl(NUB_D, -0.01, NUB_H, PAD_X, PAD_Y))                    # nub on the pad
    body = body.union(add)

    # --- all cuts after all unions
    body = body.cut(box(bx0, bx1, by0, CL, BOARD_SEAT, ZL))                    # board
    body = body.cut(tongue_slot(-FLOOR - 1, 0.001))                            # U-shaped slot in the floor
    for sx, sy in SCREWS:                                                      # inserts
        body = body.cut(cyl(M3_INSERT_PILOT_D, PILLAR_TOP - M3_INSERT_DEPTH, PILLAR_TOP + 0.1, sx, sy))
    ux = BOARD_X0 + (BOARD_W + 0.2) / 2                                        # USB opening
    uz = BOARD_SEAT + BOARD_T + USB_Z_ABOVE_PCB
    usb = box(ux - USB_OPEN_W / 2, ux + USB_OPEN_W / 2, CL - 0.1, CL + WALL + 0.1,
              uz - USB_OPEN_H / 2, uz + USB_OPEN_H / 2).edges('|Y').fillet(1.5)
    body = body.cut(usb)
    for tx in TABS_X:                                                          # slots for the lid tabs
        body = body.cut(box(tx - TAB_W / 2 - 0.2, tx + TAB_W / 2 + 0.2, -WALL - 0.1, -LEDGE + 0.1,
                            ZL - 0.05, ZL + LID_T + 0.25))
    return body


# ----------------------------------------------------------------------------- lid
def make_lid():
    r = CORNER_R - WALL + LEDGE - LID_FIT
    lid = rbox(-LEDGE + LID_FIT, CW + LEDGE - LID_FIT, -LEDGE + LID_FIT, CL + LEDGE - LID_FIT,
               ZL, ZL + LID_T, r)
    for tx in TABS_X:
        lid = lid.union(box(tx - TAB_W / 2, tx + TAB_W / 2, -LEDGE - TAB_OUT + LID_FIT, 0, ZL, ZL + LID_T))
    for sx, sy in SCREWS:
        lid = lid.union(cyl(LID_BOSS_D, PILLAR_TOP, ZL + 0.01, sx, sy))
    # switch cradle hanging from the lid: the switch goes in terminals-first, plunger towards the floor
    hx = SW_W / 2 + 0.15 + CRADLE_WALL
    hy = SW_L / 2 + 0.15 + CRADLE_WALL
    lid = lid.union(box(SW_X - hx, SW_X + hx, SW_Y - hy, SW_Y + hy, CRADLE_BOTTOM, ZL + 0.01))
    lid = lid.cut(box(SW_X - SW_W / 2 - 0.15, SW_X + SW_W / 2 + 0.15,          # switch body
                      SW_Y - SW_L / 2 - 0.15, SW_Y + SW_L / 2 + 0.15, CRADLE_BOTTOM - 0.1, SW_BACK))
    lid = lid.cut(box(SW_X - SW_W / 2 + 0.8, SW_X + SW_W / 2 - 0.8,            # terminal well (0.8 mm rails stay)
                      SW_Y - SW_L / 2 - 0.15, SW_Y + SW_L / 2 + 0.15, CRADLE_BOTTOM - 0.1, ZL))
    lid = lid.cut(box(SW_X - 1.5, SW_X + 1.5, SW_Y - hy - 0.1,                 # wire exit, holder side
                      SW_Y - SW_L / 2, CRADLE_BOTTOM - 0.1, ZL))
    for sx, sy in SCREWS:
        lid = lid.cut(cyl(M3_CLEAR_D, PILLAR_TOP - 0.1, ZL + LID_T + 0.1, sx, sy))
        cone = (cq.Workplane('XY').circle(CSK_D / 2).workplane(offset=-(CSK_D - M3_CLEAR_D) / 2)
                .circle(M3_CLEAR_D / 2).loft().translate((sx, sy, ZL + LID_T + 0.001)))
        lid = lid.cut(cone)
    return lid


# ----------------------------------------------------------------------------- bought parts (for checks only)
def dummies():
    holder = box(FIT, FIT + HOLDER_W, FIT, FIT + HOLDER_L, 0, HOLDER_H)
    board = box(BOARD_X0 + 0.1, BOARD_X0 + 0.1 + BOARD_W, BOARD_Y0 + 0.1, BOARD_Y0 + 0.1 + BOARD_L,
                BOARD_SEAT, BOARD_SEAT + BOARD_T + 3.3)
    sw = box(SW_X - SW_W / 2, SW_X + SW_W / 2, SW_Y - SW_L / 2, SW_Y + SW_L / 2, SW_FACE, SW_BACK)
    sw = sw.union(cyl(2.0, SW_TIP, SW_FACE + 0.1, PAD_X, PAD_Y))
    return holder, board, sw


def vol(s):
    return s.val().Volume()


def common(a, b):
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0


# ----------------------------------------------------------------------------- self-test
def selftest(body, lid):
    holder, board, sw = dummies()
    results = []

    def check(name, ok, info=''):
        results.append(ok)
        print('  [%s] %s%s' % ('ok' if ok else 'FAIL', name, ('  (' + info + ')') if info else ''))

    bb = body.val().BoundingBox()
    lb = lid.val().BoundingBox()
    check('body is one solid', len(body.val().Solids()) == 1)
    check('lid is one solid', len(lid.val().Solids()) == 1)
    check('outer size', abs(bb.xlen - OUT_W) < 0.01 and abs(bb.ylen - OUT_L) < 0.01 and abs(bb.zlen - OUT_H) < 0.01,
          '%.1f x %.1f x %.1f mm' % (bb.xlen, bb.ylen, bb.zlen))
    check('fits the printer bed', max(bb.xlen, bb.ylen, lb.xlen, lb.ylen) <= BED_SIZE - 10)
    check('lid does not collide with the body', common(body, lid) < 0.05, '%.3f mm3' % common(body, lid))
    check('holder fits', common(body, holder) < 0.01 and common(lid, holder) < 0.01)
    check('board fits', common(body, board) < 0.01 and common(lid, board) < 0.01)
    check('switch fits', common(body, sw) < 0.01 and common(lid, sw) < 0.01)
    # the lid rests on the ledge all round and on both pillars
    probe = box(-LEDGE, CW + LEDGE, -LEDGE, CL + LEDGE, ZL - 0.2, ZL - 0.01).cut(box(0, CW, 0, CL, ZL - 1, ZL + 1))
    check('ledge under the lid is complete', common(body, probe) > 0.9 * vol(probe))
    for i, (sx, sy) in enumerate(SCREWS):
        check('lid boss %d sits on its pillar' % (i + 1),
              common(lid, cyl(LID_BOSS_D - 1, PILLAR_TOP, PILLAR_TOP + 0.2, sx, sy)) > 1.0
              and common(body, cyl(PILLAR - 0.5, PILLAR_TOP - 0.2, PILLAR_TOP - 0.01, sx, sy)) > 1.0)
        wall = (PILLAR - M3_INSERT_PILOT_D) / 2
        diag = PILLAR_R + (PILLAR / 2 - PILLAR_R) * math.sqrt(2) - M3_INSERT_PILOT_D / 2
        check('pillar %d wall around the insert >= 1.4' % (i + 1), min(wall, diag) >= 1.4,
              'side %.2f, rounded corner %.2f' % (wall, diag))
        ring_ = cyl(M3_INSERT_PILOT_D + 2.4, PILLAR_TOP - M3_INSERT_DEPTH, PILLAR_TOP - 0.01, sx, sy).cut(
            cyl(M3_INSERT_PILOT_D + 0.02, 0, ZL, sx, sy))
        check('pillar %d insert is surrounded by material' % (i + 1), common(body, ring_) > 0.995 * vol(ring_))
    check('screw thread left under the countersink', LID_T + LID_BOSS_H - (CSK_D - M3_CLEAR_D) / 2 >= 1.0)
    for i, tx in enumerate(TABS_X):
        tab = box(tx - TAB_W / 2, tx + TAB_W / 2, -LEDGE - TAB_OUT + LID_FIT, -LEDGE, ZL, ZL + LID_T)
        check('tab %d enters its slot' % (i + 1), common(lid, tab) > 0.9 * vol(tab) and common(body, tab) < 0.01)
    # button
    check('nub is on the pad', common(body, cyl(NUB_D - 0.5, 0.05, NUB_H - 0.05, PAD_X, PAD_Y)) > 10)
    gap = SW_TIP - NUB_H
    check('free gap nub / plunger', abs(gap - NUB_GAP) < 1e-6, '%.2f mm' % gap)
    check('nub wider than the plunger, narrower than the switch', 2.5 < NUB_D <= SW_W + 0.5)
    check('room for the switch terminals under the lid', SW_WELL >= SW_TERMINAL + 0.3,
          'room %.1f, terminals %.1f -- raise HOLDER_H or lower NUB_H' % (SW_WELL, SW_TERMINAL))
    check('switch rests on the cradle rails', common(lid, box(SW_X - SW_W / 2, SW_X + SW_W / 2, SW_Y - SW_L / 2,
                                                             SW_Y + SW_L / 2, SW_BACK + 0.01, SW_BACK + 0.3)) > 3.0)
    check('cradle grips the switch on all four sides', all(
        common(lid, box(SW_X + dx - 0.3, SW_X + dx + 0.3, SW_Y + dy - 0.3, SW_Y + dy + 0.3, SW_BACK - 3, SW_BACK - 1)) > 0.3
        for dx, dy in ((SW_W / 2 + 0.7, 0), (-SW_W / 2 - 0.7, 0), (2.5, SW_L / 2 + 0.7), (-2.5, SW_L / 2 + 0.7),
                       (2.5, -SW_L / 2 - 0.7), (-2.5, -SW_L / 2 - 0.7))))
    check('cradle hangs above the partition and the nub', CRADLE_BOTTOM >= max(NUB_H, PARTITION_H) + 0.5,
          'bottom at %.1f mm' % CRADLE_BOTTOM)
    check('board rests on three corners and the short edge', all(
        common(body, box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, BOARD_SEAT - 0.3, BOARD_SEAT - 0.01)) > 0.25
        for x, y in ((BOARD_X0 + 0.7, BOARD_Y0 + 0.7), (BOARD_X0 + 0.7, CL - 0.7),
                     (BOARD_X0 + BOARD_W - 0.5, CL - 0.7), (BOARD_EDGE_POST_X, BOARD_Y0 + 0.7))))
    check('board is fenced on both long edges at both ends', all(
        common(body, box(x - 0.4, x + 0.4, y - 0.5, y + 0.5, BOARD_SEAT + 0.2, BOARD_SEAT + 1.5)) > 0.5
        for x, y in ((BOARD_X0 - 0.6, BOARD_Y0 + 0.7), (BOARD_X0 - 0.6, CL - 0.7),
                     (BOARD_X0 + BOARD_W + 0.8, CL - 0.7), (BOARD_X0 + BOARD_W + 0.8, CL - 5.6))))
    pad_core = cyl(PAD_D - 0.4, -FLOOR + 0.05, -0.05, PAD_X, PAD_Y)
    check('pad is solid', common(body, pad_core) > 0.99 * vol(pad_core))
    ring = cyl(PAD_D + 2 * SLOT - 0.2, -FLOOR + 0.05, -0.05, PAD_X, PAD_Y).cut(
        cyl(PAD_D + 0.2, -FLOOR, 0, PAD_X, PAD_Y)).intersect(
        box(PAD_X + 1, CW + 5, PAD_Y - 20, PAD_Y + 20, -FLOOR, 0))
    check('slot round the pad is cut through', common(body, ring) < 0.01)
    root = box(TONGUE_ROOT_X - 2, TONGUE_ROOT_X - 0.2, PAD_Y - ARM_W / 2, PAD_Y + ARM_W / 2, -FLOOR + 0.05, -0.05)
    check('arm is joined to the floor at the root', common(body, root) > 0.99 * vol(root))
    check('slot stays inside the cavity (not under a wall)',
          PAD_X + PAD_D / 2 + SLOT <= CW - 0.3 and TONGUE_ROOT_X >= 1.5,
          'right edge %.1f of %.1f' % (PAD_X + PAD_D / 2 + SLOT, CW))
    check('pad is flush with the face', abs(bb.zmin + FLOOR) < 0.01)
    # moving tongue: everything above it must be free.  Beyond the nub the pad edge travels further
    # than the nub: about 1 + 1.5 * (PAD_D / 2) / TONGUE_L times.
    edge_travel = PRESS_TRAVEL * (1 + 1.5 * (PAD_D / 2) / TONGUE_L)
    above = tongue_2d(SLOT, 0.01, edge_travel + 0.2).intersect(box(TONGUE_ROOT_X, CW, 0, CL, 0, ZL))
    above = above.cut(cyl(NUB_D + 0.6, 0, ZL, PAD_X, PAD_Y))
    check('nothing stands on the tongue or its slot', common(body, above) < 0.01, '%.3f mm3' % common(body, above))
    check('nothing above the moving tongue', common(lid, above) < 0.01 and common(board, above) < 0.01
          and common(holder, above) < 0.01 and common(sw, above) < 0.01)
    arm_rise = PRESS_TRAVEL * 1.0
    check('arm stays below the board solder joints', BOARD_SEAT - arm_rise >= 1.4,
          '%.1f mm left under the PCB at full press' % (BOARD_SEAT - arm_rise))
    pressed = cyl(NUB_D + 0.6, NUB_H, NUB_H + PRESS_TRAVEL, PAD_X, PAD_Y)
    check('pressed nub touches only the switch', common(lid, pressed) < 0.01 and common(body, pressed) < 0.01)
    strain = 3 * FLOOR * PRESS_TRAVEL / (2 * TONGUE_L ** 2)
    check('tongue strain at full press < 1 %', strain < 0.01, '%.2f %%, arm %.1f mm' % (strain * 100, TONGUE_L))
    e_pla = 3000.0
    force = 3 * e_pla * (ARM_W * FLOOR ** 3 / 12) * PRESS_TRAVEL / TONGUE_L ** 3
    check('tongue force at full press 0.5 .. 4 N (without the switch)', 0.5 <= force <= 4.0, '%.1f N' % force)
    # USB
    ux = BOARD_X0 + (BOARD_W + 0.2) / 2
    uz = BOARD_SEAT + BOARD_T + USB_Z_ABOVE_PCB
    check('USB opening goes through the wall', common(body, box(ux - 4, ux + 4, CL, CL + WALL, uz - 1.5, uz + 1.5)) < 0.01)
    check('USB opening clear of pillars and floor', ux - USB_OPEN_W / 2 >= PILLAR + 0.5 and uz - USB_OPEN_H / 2 >= 0.3)
    check('board clear of the pillars', BOARD_X0 >= PILLAR + 0.1 and BOARD_X0 + BOARD_W + 0.2 <= CW - PILLAR)
    check('board clear of the switch cradle', SW_X - SW_W / 2 - 0.15 - (BOARD_X0 + BOARD_W + 0.2) >= 0.8)
    check('guard rim above the lid', abs(bb.zmax - lb.zmax - GUARD) < 0.01, '%.1f mm' % (bb.zmax - lb.zmax))
    n_ok = sum(results)
    print('self-test: %d / %d ok' % (n_ok, len(results)))
    return n_ok == len(results)


def main():
    body, lid = make_body(), make_lid()
    print('remote enclosure v1.1: outer %.1f x %.1f x %.1f mm, tongue %.1f mm, pad %.0f mm'
          % (OUT_W, OUT_L, OUT_H, TONGUE_L, PAD_D))
    if not selftest(body, lid):
        print('NOT EXPORTED: fix the settings above.')
        sys.exit(1)
    if EXPORT:
        export_files(body, lid)


def export_files(body, lid):
    os.makedirs(EXPORT_DIR, exist_ok=True)
    lid_print = lid.rotate((0, 0, 0), (0, 1, 0), 180).translate((CW, 0, ZL + LID_T))   # outside face on the bed
    for name, shape in (('remote_body', body), ('remote_lid', lid_print)):
        cq.exporters.export(shape, os.path.join(EXPORT_DIR, name + '.step'))
        cq.exporters.export(shape, os.path.join(EXPORT_DIR, name + '.stl'), tolerance=0.02, angularTolerance=0.1)
    holder, board, sw = dummies()
    asm = cq.Assembly()
    for name, shape, col in (('body', body, 'gray'), ('lid', lid, 'orange'), ('holder', holder, 'black'),
                             ('board', board, 'blue'), ('switch', sw, 'red')):
        asm.add(shape, name=name, color=cq.Color(col))
    asm.save(os.path.join(EXPORT_DIR, 'remote_assembly.step'))
    print('exported to', EXPORT_DIR)


def preview():
    body, lid = make_body(), make_lid()
    ok = selftest(body, lid)             # prints the checks; the parts are shown even when one fails
    show_object(body, name='body', options={'color': 'gray', 'alpha': 0.45})
    show_object(lid.translate((0, 0, EXPLODE_MM if EXPLODED else 0.0)), name='lid', options={'color': 'orange'})
    if SHOW_REFS:
        holder, board, sw = dummies()
        show_object(holder, name='ref_holder', options={'color': 'black', 'alpha': 0.6})
        show_object(board, name='ref_board', options={'color': 'blue', 'alpha': 0.8})
        show_object(sw, name='ref_switch', options={'color': 'red', 'alpha': 0.8})
    if EXPORT:
        if ok:
            export_files(body, lid)
        else:
            print('NOT EXPORTED: fix the settings above.')


if 'show_object' in globals():          # CAD viewer: show, test, export
    preview()
elif __name__ == '__main__':
    main()
