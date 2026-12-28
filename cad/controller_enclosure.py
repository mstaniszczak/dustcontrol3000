"""Dust Control 3000 -- gate controller box for an ESP32 DevKit on a 50 x 70 mm perfboard.

A junction box for the ESP32 DevKit that drives the gate servos.  The electronics live on one
50 x 70 mm perfboard (ESP32 in female headers, a 3-pin header per servo, power terminal, capacitor),
so the box does not depend on which DevKit variant you have (30 or 38 pin).

  TRAY  floor + walls.  The perfboard rests on 4 corner pads between locating ribs and is held by
        2 clamps on its short edges (board holes are NOT used).  Seven cable slots in the bottom wall,
        open towards the lid: 4 thin servo cables, 1 thick cable for a DS3218, a bench button
        and the 5 V supply.  Window for the ESP32 micro-USB in the left wall.
        Two mounting ears, so the box can be screwed on with the lid closed.
  LID   flat plate with a locating lip, 4 M3 screws into inserts in the corner posts.  It closes the
        cable slots from above.
  CLAMP 2x.   USB PLUG 1x: closes the USB window when no cable is in.

FRAME   X = right, Y = up (looking at the open box, cables leave downwards), Z = towards the lid.
        Floor inner face is z = 0, lid inner face z = DEPTH.

HARDWARE
  4x M3x8 + 4 inserts (corner posts, lid)      2x M3x8 + 2 inserts (board clamps)
  2x screw d4 for the ears
PRINT ORIENTATION (no supports; the USB window is a 13 mm bridge)
  tray: floor on the bed.  lid: outer face on the bed.  clamps and USB plug: flat / flange down.
  The exported STL/STEP files are already turned this way.

BOARD_* / USB_* / SLOTS are nominal: MEASURE your perfboard, your header stack and your cables.
Run `python controller_enclosure.py` (prints sizes + self-test and writes the print files; --no-export: test only) or open in CQ-editor (F5).
"""
import sys
from itertools import combinations
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
EXPLODED = False
EXPLODE_MM = 30.0
SHOW_REFS = True             # reference perfboard / ESP32 / plugs
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
RUN_CHECKS = False           # True: self-test inside CQ-editor

# ---------------- PERFBOARD "5 x 7 cm" ----------------
BOARD_L = 70.0               # MEASURE (some are 70.5 or 72)
BOARD_W = 50.0               # MEASURE
BOARD_T = 1.6
BOARD_FIT = 0.3              # per side, board edge vs locating ribs
PAD_H = 4.0                  # board underside above the floor: room for solder joints and wire links
PAD = 5.0                    # corner pad size
TOP_CLEAR = 22.0             # board top face -> top of a servo plug standing on a pin header, with its wire bend

# ---------------- ESP32 DevKit on the board (reference + USB window) ----------------
ESP_L = 52.0                 # DevKit PCB, MEASURE (30-pin ~51.5, 38-pin ~55)
ESP_W = 28.5
ESP_Y = 10.0                 # DevKit centre line above the board centre line.  The USB end is flush with the LEFT board edge
ESP_PCB_Z = 9.5              # board top face -> DevKit PCB underside (female header 8.5 + pin shoulder)
USB_Z_ABOVE_BOARD = 12.5     # board top face -> micro-USB centre.  MEASURE on your header stack
USB_WINDOW_W = 13.0          # micro-USB plug overmould + play
USB_WINDOW_H = 9.0
USB_WINDOW = True            # False: no window (flash over Wi-Fi / open the lid)

# ---------------- CABLE SLOTS in the bottom wall, left to right: (label, width, depth) ----------------
# Thin slots fit a standard servo extension (MG90S); thick ones a 3 x 0.5 mm2 cable (DS3218) or the 5 V supply.
# A thin slot also takes two flat servo cables stacked, if you have more gates than slots.
SLOTS = [('G1 servo', 4.6, 3.6), ('G2 servo', 4.6, 3.6), ('G3 servo', 4.6, 3.6), ('G4 servo', 4.6, 3.6),
         ('G5 DS3218', 6.5, 6.0), ('button', 4.6, 3.6), ('5V', 6.5, 6.0)]
SLOT_GAP = 4.5               # wall left between two slots
CABLE_ZONE = 13.0            # board edge -> bottom wall: room for the cable bend and a zip-tie stopper

# ---------------- BOX ----------------
WALL = 2.4
FLOOR_T = 2.4
LID_T = 2.4
CORNER_R = 4.0
POST = 7.5                   # corner post, square, from the inner corner
CLAMP_BOSS_X = 7.4          # >= insert hole + 2 x 1.5 mm wall
CLAMP_BOSS_Y = 14.0
CLAMP_Y = -12.0              # clamp centre vs board centre line (below the USB window)
CLAMP_NOSE = 3.0
CLAMP_T = 2.4
SIDE_M = CLAMP_BOSS_X + 1.5  # board short edge -> side wall
TOP_M = 2.0                  # board top edge -> top wall
RIB_T = 1.2
RIB_LEG = 7.0
LIP_T = 1.4
LIP_H = 2.5
LIP_CLEAR = 0.3
EAR_L = 13.0                 # mounting ears
EAR_W = 18.0
EAR_T = 3.0
EAR_HOLE_D = 4.5
M3_HOLE_D = 3.4
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'controller_enclosure'


# ====================== helpers ======================
def bx(x0, x1, y0, y1, z0, z1):
    """Box by its min/max corners."""
    return (cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))

def cz(r, h, x=0, y=0, z=0):
    return cq.Workplane('XY').center(x, y).circle(r).extrude(h).translate((0, 0, z))

def cy(r, h, x=0, y=0, z=0):
    """Cylinder along +Y from y to y+h."""
    return cq.Workplane('XZ').center(x, z).circle(r).extrude(h).translate((0, y + h, 0))


# ====================== layout ======================
W = BOARD_L + 2 * SIDE_M                         # cavity width
H = TOP_M + BOARD_W + CABLE_ZONE                 # cavity height
Z_BOARD = PAD_H                                  # board underside
Z_BOARD_TOP = PAD_H + BOARD_T
DEPTH = Z_BOARD_TOP + TOP_CLEAR + 1.0            # floor inner face -> lid inner face
WO, HO = W + 2 * WALL, H + 2 * WALL
X0, X1, Y0, Y1 = -W / 2, W / 2, -H / 2, H / 2

B_X0, B_X1 = -BOARD_L / 2, BOARD_L / 2
B_Y1 = Y1 - TOP_M
B_Y0 = B_Y1 - BOARD_W
B_CY = (B_Y0 + B_Y1) / 2
USB_Y = B_CY + ESP_Y
USB_Z = Z_BOARD_TOP + USB_Z_ABOVE_BOARD

SCREWS_XY = [(sx * (W / 2 - POST / 2), sy * (H / 2 - POST / 2)) for sx in (-1, 1) for sy in (-1, 1)]
CLAMPS = [(X0 + CLAMP_BOSS_X / 2, 1), (X1 - CLAMP_BOSS_X / 2, -1)]          # (boss centre x, nose direction)
CLAMP_CY = B_CY + CLAMP_Y

_total = sum(s[1] for s in SLOTS) + SLOT_GAP * (len(SLOTS) - 1)
SLOT_X = []
_x = -_total / 2
for _lab, _w, _d in SLOTS:
    SLOT_X.append(_x + _w / 2)
    _x += _w + SLOT_GAP

assert _total <= W - 2 * POST - 2.0, 'cable slots do not fit between the corner posts'
assert max(s[2] for s in SLOTS) <= DEPTH - Z_BOARD_TOP, 'cable slot deeper than the wall above the board'
assert USB_Y - USB_WINDOW_W / 2 >= CLAMP_CY + CLAMP_BOSS_Y / 2 + 1.0, 'USB window over the board clamp: move CLAMP_Y or ESP_Y'
assert USB_Y + USB_WINDOW_W / 2 <= Y1 - POST - 1.0, 'USB window runs into the corner post: lower ESP_Y'
assert USB_Z + USB_WINDOW_H / 2 <= DEPTH - LIP_H - 1.5, 'USB window too close to the lid'
assert ESP_PCB_Z + 6.0 <= TOP_CLEAR, 'ESP32 does not fit under the lid'


# ====================== parts ======================
def make_tray():
    tray = bx(-WO / 2, WO / 2, -HO / 2, HO / 2, -FLOOR_T, DEPTH).edges('|Z').fillet(CORNER_R)
    tray = tray.cut(bx(X0, X1, Y0, Y1, 0, DEPTH + 1))
    for sx in (-1, 1):                                   # mounting ears
        xa = sx * WO / 2
        ear = bx(min(xa - sx * CORNER_R, xa + sx * EAR_L), max(xa - sx * CORNER_R, xa + sx * EAR_L),
                 -EAR_W / 2, EAR_W / 2, -FLOOR_T, -FLOOR_T + EAR_T)
        ear = ear.union(cz(EAR_W / 2, EAR_T, xa + sx * EAR_L, 0, -FLOOR_T))
        tray = tray.union(ear)
    for sx in (-1, 1):                                   # corner posts
        for sy in (-1, 1):
            xa, ya = sx * W / 2, sy * H / 2
            tray = tray.union(bx(min(xa, xa - sx * POST), max(xa, xa - sx * POST),
                                 min(ya, ya - sy * POST), max(ya, ya - sy * POST), -0.01, DEPTH))
    for sx, xe in ((-1, B_X0), (1, B_X1)):               # board pads and locating ribs
        for sy, ye in ((-1, B_Y0), (1, B_Y1)):
            tray = tray.union(bx(min(xe, xe - sx * PAD), max(xe, xe - sx * PAD),
                                 min(ye, ye - sy * PAD), max(ye, ye - sy * PAD), -0.01, Z_BOARD))
            xo, yo = xe + sx * BOARD_FIT, ye + sy * BOARD_FIT
            rib_h = Z_BOARD_TOP - 0.2
            tray = tray.union(bx(min(xo, xo + sx * RIB_T), max(xo, xo + sx * RIB_T),
                                 min(yo + sy * RIB_T, yo - sy * RIB_LEG), max(yo + sy * RIB_T, yo - sy * RIB_LEG), -0.01, rib_h))
            tray = tray.union(bx(min(xo + sx * RIB_T, xo - sx * RIB_LEG), max(xo + sx * RIB_T, xo - sx * RIB_LEG),
                                 min(yo, yo + sy * RIB_T), max(yo, yo + sy * RIB_T), -0.01, rib_h))
    for bxc, _ in CLAMPS:                                # clamp bosses, grown out of the side walls
        tray = tray.union(bx(bxc - CLAMP_BOSS_X / 2 - 0.01, bxc + CLAMP_BOSS_X / 2 + 0.01,
                             CLAMP_CY - CLAMP_BOSS_Y / 2, CLAMP_CY + CLAMP_BOSS_Y / 2, -0.01, Z_BOARD_TOP))

    # ---- all cuts after all unions
    for sxy in SCREWS_XY:
        tray = tray.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 1.0, sxy[0], sxy[1], DEPTH - M3_INSERT_DEPTH - 0.9))
    pilot = min(M3_INSERT_DEPTH + 0.3, Z_BOARD_TOP + FLOOR_T - 1.2)
    for bxc, _ in CLAMPS:
        tray = tray.cut(cz(M3_INSERT_PILOT_D / 2, pilot + 0.1, bxc, CLAMP_CY, Z_BOARD_TOP - pilot))
    for sx in (-1, 1):
        tray = tray.cut(cz(EAR_HOLE_D / 2, EAR_T + 0.2, sx * (WO / 2 + EAR_L), 0, -FLOOR_T - 0.1))
    for xs, (_lab, w, d) in zip(SLOT_X, SLOTS):          # cable slots: round bottom, open towards the lid
        r = w / 2
        zc = DEPTH - d + r
        slot = bx(xs - r, xs + r, Y0 - WALL - 0.1, Y0 + 0.1, zc, DEPTH + 0.1)
        slot = slot.union(cy(r, WALL + 0.2, xs, Y0 - WALL - 0.1, zc))
        tray = tray.cut(slot)
    if USB_WINDOW:
        tray = tray.cut(bx(X0 - WALL - 0.1, X0 + 0.1, USB_Y - USB_WINDOW_W / 2, USB_Y + USB_WINDOW_W / 2,
                           USB_Z - USB_WINDOW_H / 2, USB_Z + USB_WINDOW_H / 2))
    return tray

def make_lid():
    lid = bx(-WO / 2, WO / 2, -HO / 2, HO / 2, DEPTH, DEPTH + LID_T).edges('|Z').fillet(CORNER_R)
    c, t = LIP_CLEAR, LIP_T
    lip = bx(X0 + c, X1 - c, Y0 + c, Y1 - c, DEPTH - LIP_H, DEPTH + 0.01)
    lip = lip.cut(bx(X0 + c + t, X1 - c - t, Y0 + c + t, Y1 - c - t, DEPTH - LIP_H - 1, DEPTH + 1))
    for sxy in SCREWS_XY:                                # broken at the corner posts
        lip = lip.cut(bx(sxy[0] - POST / 2 - 0.6, sxy[0] + POST / 2 + 0.6, sxy[1] - POST / 2 - 0.6, sxy[1] + POST / 2 + 0.6,
                         DEPTH - LIP_H - 1, DEPTH + 1))
    lip = lip.cut(bx(X0, X1, Y0 - 1, Y0 + c + t + 1, DEPTH - LIP_H - 1, DEPTH + 1))     # no lip along the cable wall
    lid = lid.union(lip)
    for sxy in SCREWS_XY:
        lid = lid.cut(cz(M3_HOLE_D / 2, LID_T + 0.2, sxy[0], sxy[1], DEPTH - 0.1))
    return lid

def make_clamp(direction=1):
    """Flat tab: sits on the boss, nose reaches over the board edge.  Local origin = boss centre, z = 0 bottom."""
    x_far = CLAMP_BOSS_X / 2 + 1.5 + CLAMP_NOSE
    c = bx(-CLAMP_BOSS_X / 2, x_far, -CLAMP_BOSS_Y / 2, CLAMP_BOSS_Y / 2, 0, CLAMP_T)
    c = c.cut(cz(M3_HOLE_D / 2, CLAMP_T + 0.2, 0, 0, -0.1))
    return c if direction > 0 else c.mirror('YZ')

def make_usb_plug():
    """Push-in cover for the USB window.  Local frame: flange on z = 0..1.2, stem above."""
    w, h = USB_WINDOW_W - 0.3, USB_WINDOW_H - 0.3
    p = bx(-w / 2 - 2.0, w / 2 + 2.0, -h / 2 - 2.0, h / 2 + 2.0, 0, 1.2)
    p = p.union(bx(-w / 2, w / 2, -h / 2, h / 2, 1.19, 1.2 + WALL + 1.0))
    return p.cut(bx(-w / 2 + 1.2, w / 2 - 1.2, -h / 2 + 1.2, h / 2 - 1.2, 1.2, 1.2 + WALL + 1.1))   # hollow stem = springy


# ====================== reference parts ======================
def references():
    refs = {}
    refs['board'] = bx(B_X0, B_X1, B_Y0, B_Y1, Z_BOARD, Z_BOARD_TOP)
    esp = bx(B_X0, B_X0 + ESP_L, USB_Y - ESP_W / 2, USB_Y + ESP_W / 2, Z_BOARD_TOP + ESP_PCB_Z, Z_BOARD_TOP + ESP_PCB_Z + 5.0)
    esp = esp.union(bx(B_X0 + 2, B_X0 + ESP_L - 2, USB_Y - ESP_W / 2, USB_Y - ESP_W / 2 + 2.6, Z_BOARD_TOP, Z_BOARD_TOP + ESP_PCB_Z))
    esp = esp.union(bx(B_X0 + 2, B_X0 + ESP_L - 2, USB_Y + ESP_W / 2 - 2.6, USB_Y + ESP_W / 2, Z_BOARD_TOP, Z_BOARD_TOP + ESP_PCB_Z))
    refs['esp32'] = esp
    # servo plugs standing on pin headers along the bottom board edge
    refs['servo_plugs'] = bx(B_X0 + 8, B_X1 - 8, B_Y0 + 2.0, B_Y0 + 10.0, Z_BOARD_TOP, Z_BOARD_TOP + TOP_CLEAR)
    if USB_WINDOW:
        refs['usb_plug_cable'] = bx(X0 - WALL - 20.0, B_X0 - 0.5, USB_Y - (USB_WINDOW_W - 1.5) / 2, USB_Y + (USB_WINDOW_W - 1.5) / 2,
                                    USB_Z - (USB_WINDOW_H - 1.5) / 2, USB_Z + (USB_WINDOW_H - 1.5) / 2)
    return refs


TRAY = make_tray()
LID = make_lid()
REFS = references()
SCENE = {'tray': TRAY, 'lid': LID,
         'clamp_left': make_clamp(CLAMPS[0][1]).translate((CLAMPS[0][0], CLAMP_CY, Z_BOARD_TOP)),
         'clamp_right': make_clamp(CLAMPS[1][1]).translate((CLAMPS[1][0], CLAMP_CY, Z_BOARD_TOP))}
# print orientation: tray floor on the bed, lid outer face on the bed
PRINTABLES = {'esp_tray': TRAY.translate((0, 0, FLOOR_T)),
              'esp_lid': LID.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, DEPTH + LID_T)),
              'esp_board_clamp_print2': make_clamp(1)}
if USB_WINDOW:
    PRINTABLES['esp_usb_plug'] = make_usb_plug()


# ====================== self-test ======================
def _bb(o):
    return o.val().BoundingBox()

def interference(a, b):
    p, q = _bb(a), _bb(b)
    if (p.xmax < q.xmin or q.xmax < p.xmin or p.ymax < q.ymin or q.ymax < p.ymin
            or p.zmax < q.zmin or q.zmax < p.zmin):
        return 0.0
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0

def run_checks(tol=0.05, verbose=True):
    problems, passed = [], []
    def note(ok, msg):
        (passed if ok else problems).append(msg)
    for name, part in PRINTABLES.items():
        v = part.val()
        note(len(v.Solids()) == 1 and v.isValid(), 'part %s is one valid solid' % name)
    for a, b in combinations(SCENE, 2):
        v = interference(SCENE[a], SCENE[b])
        note(v <= tol, 'printed parts %s x %s do not overlap (%.2f mm3)' % (a, b, v))
    for r, rv in REFS.items():
        for s, sv in SCENE.items():
            v = interference(rv, sv)
            note(v <= tol, '%s clear of %s (%.2f mm3)' % (r, s, v))
    for a, b in combinations(REFS, 2):
        if {a, b} == {'esp32', 'usb_plug_cable'}:
            continue
        v = interference(REFS[a], REFS[b])
        note(v <= tol, 'components %s x %s do not overlap (%.2f mm3)' % (a, b, v))
    board = REFS['board']
    for d in ((0.9, 0, 0), (-0.9, 0, 0), (0, 0.9, 0), (0, -0.9, 0)):
        note(interference(board.translate(d), TRAY) > tol, 'board located by the ribs (%+.1f, %+.1f)' % d[:2])
    note(interference(board.translate((0, 0, -0.5)), TRAY) > tol, 'board rests on the corner pads')
    for k in ('clamp_left', 'clamp_right'):
        note(interference(board.translate((0, 0, 0.5)), SCENE[k]) > tol, 'board held down by %s' % k)
    note(interference(board.translate((0, 0, 20)), TRAY) <= tol, 'board drops in from above')
    for xs, (lab, w, d) in zip(SLOT_X, SLOTS):           # a cable of the nominal size passes each slot under the closed lid
        r = min(w, d) / 2 - 0.25
        cable = cy(r, WALL + 12.0, xs, Y0 - WALL - 6.0, DEPTH - d + w / 2 if d >= w else DEPTH - d / 2)
        hit = max(interference(cable, TRAY), interference(cable, LID))
        note(hit <= tol, 'slot "%s": cable d%.1f passes (%.2f mm3 blocked)' % (lab, 2 * r, hit))
        note(interference(cable.translate((w, 0, 0)), TRAY) > tol, 'slot "%s": wall on both sides' % lab)
    note(interference(LID.translate((0, 0, -0.5)), TRAY) > tol, 'lid rests on the walls')
    note(interference(LID.translate((1.0, 0, 0)), TRAY) > tol and interference(LID.translate((0, 1.0, 0)), TRAY) > tol,
         'lid located by its lip')
    if verbose:
        for m in passed:
            print('  ok   ', m)
        for m in problems:
            print('  FAIL ', m)
        print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not problems else 'FAIL', len(passed), len(problems)))
    return problems

def report():
    print('ESP BOX  outer %.1f x %.1f x %.1f mm (+ ears: %.1f mm wide, holes %.1f mm apart) | cavity %.1f x %.1f x %.1f mm'
          % (WO, HO, FLOOR_T + DEPTH + LID_T, WO + 2 * EAR_L + EAR_W, WO + 2 * EAR_L, W, H, DEPTH))
    print('         cable slots, left to right, x from the box centre:')
    for xs, (lab, w, d) in zip(SLOT_X, SLOTS):
        print('           %+6.1f  %-22s %.1f x %.1f mm' % (xs, lab, w, d))


# ====================== display / export ======================
PALETTE = {'tray': 'lightgray', 'lid': 'skyblue', 'clamp_left': 'gold', 'clamp_right': 'gold',
           'board': 'seagreen', 'esp32': 'black', 'servo_plugs': 'salmon', 'usb_plug_cable': 'dimgray'}
EXPLODE = {'lid': 1.5}

def display_part(obj, name, rgb, dz, alpha=0.9):
    if 'show_object' not in globals():
        return
    show_object(obj.translate((0, 0, dz)), name=name, options={'color': rgb, 'alpha': alpha})

for _k, _v in SCENE.items():
    display_part(_v, _k, PALETTE[_k], EXPLODE_MM * EXPLODE.get(_k, 0) if EXPLODED else 0.0,
                 0.4 if _k == 'lid' else 0.9)
if SHOW_REFS:
    for _k, _v in REFS.items():
        display_part(_v, 'ref_' + _k, PALETTE[_k], 0.0, 0.5 if _k == 'servo_plugs' else 0.8)

if EXPORT:
    OUT.mkdir(exist_ok=True, parents=True)
    for name, part in PRINTABLES.items():
        exporters.export(part, str(OUT / (name + '.step')))
        exporters.export(part, str(OUT / (name + '.stl')), tolerance=0.05, angularTolerance=0.15)
    asm = cq.Assembly(name='esp_box')
    for key, val in SCENE.items():
        asm.add(val, name=key)
    getattr(asm, 'export', asm.save)(str(OUT / 'esp_box_assembly.step'))
    print('Exported:', OUT)

_cli = 'show_object' not in globals() and __name__ == '__main__'
if _cli:
    report()
if RUN_CHECKS or (_cli and '--no-checks' not in sys.argv):
    run_checks()
