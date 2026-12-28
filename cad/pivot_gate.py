"""Dust Control 3000 -- enclosed PIVOT blast gate for a standard-size servo, 50 mm drain pipe.

Idea: a flat plate with a hole swings on the servo axis between two flat faces.  The plate ALWAYS
covers the pipe bore region, either with its hole (open) or with its solid part (closed), so there is no
pocket for dust and no mechanism in the air stream.  Unlike the hand-operated gates, the plate is fully
enclosed, so no false air is drawn in.  Vacuum presses the plate against the face on the vacuum side.

PARTS (all PLA, all print flat, no supports)
  pivot_base    flat plate + pipe socket + screw bosses          print: flat face on the bed, socket up
  pivot_spacer  frame that forms the plate cavity                print: flat
  pivot_cover   flat plate + pipe socket + servo tower           print: flat face on the bed, socket up
  pivot_plate   swinging plate with the hole and the hub boss    print: flat side (horn side) on the bed
  pivot_port_lid   x4, clean-out lid                             print: outer face on the bed, groove up
HARDWARE  24 x M3 heat-set insert | 12 x M3x16 (housing), 8 x M3x8 (lids), 4 x M3x8 (servo ears),
          2 x horn screws from the servo kit, the round 25T horn from the kit.

ASSEMBLY
  1. Screw the round horn to the flat side of pivot_plate (2 kit screws into the 1.7 mm holes; cut the
     tips flush with the boss if they stick out).
  2. Put pivot_spacer on pivot_base, drop the plate in (boss into the round seat), check it swings freely.
  3. Put pivot_cover on, 12 screws.  Do not overtighten: the plate must still swing.
  4. Push the servo in shaft-first (spline into the horn), 4 screws through the ears.  No horn centre
     screw is needed: the horn cannot leave the spline.
  5. Calibrate open / closed in software (about 50 deg apart).  The cavity ends are NOT meant as stops.
The VACUUM side does not matter mechanically; the plate seals on whichever face the vacuum pulls it to.

PIPE SIZE: only 50 mm so far (PIPE_PRESETS).  At 75 mm the low dust pits run into the housing screws (the
self-test says where), and 110 mm does not fit a 256 mm bed: use the slide gates for bigger pipe.
SERVO = 'AUTO' picks the first of SERVO_MODELS that can swing the plate open against VACUUM_KPA (the plate is
pressed onto the housing face; FRICTION, at PIVOT_R) with SERVO_MARGIN to spare: the DS3218MG at 50 mm.  A bigger
pipe would get the DS3235 (same standard size, 25T spline, 5 V); set a model name to force one.

Every DS_* value is nominal (same as gates.py).  MEASURE DS_HORN_FACE_FROM_EAR on your servo.
Run `python pivot_gate.py` (sizes + self-test, writes the print files; --no-export: test only) or open in CQ-editor.
"""
import math
import sys
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
PLATE_ANGLE = 0.0            # view only: 0 = open ... SWING_DEG = closed
SHOW_REFS = True
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
RUN_CHECKS = False

# ---------------- PIPE (same as gates.py) ----------------
PIPE = 'DRAIN50'
if '--pipe' in sys.argv[:-1]:
    PIPE = sys.argv[sys.argv.index('--pipe') + 1].upper()
PIPE_PRESETS = {             # (pipe outer d, pipe inner d, servo axis -> pipe axis)
    'DRAIN50': (50.0, 46.4, 60.0),
}
PIPE_OD, PIPE_ID, PIVOT_R = PIPE_PRESETS[PIPE]
PIPE_TAG = '' if PIPE == 'DRAIN50' else '_%d' % round(PIPE_OD)
BED_SIZE = 256.0             # printer bed; the self-test fails if a part is larger
SOCKET_DIAMETER_CLEARANCE = 0.3   # chosen with the numbered fit rings (pipe_fit_test.py) on real pipes; was 0.6
SOCKET_DEPTH = 20.0
SOCKET_WALL = 3.0

# ---------------- DS3218MG (same nominal values as gates.py) ----------------
DS_BODY_L = 40.0
DS_BODY_W = 20.0
DS_BODY_H = 38.0
DS_EAR_SPAN = 54.0
DS_EAR_T = 2.6
DS_EAR_RIB_W = 1.34          # stiffening rib on the shaft side of each ear, between its two holes (measured)
DS_EAR_RIB_H = 2.0           # it stands this far off the ear face: the seat gets a groove for it
DS_EAR_BELOW_TOP = 8.5       # case top -> ear face on the shaft side.  MEASURE
DS_HOLE_SPACING = 49.5
DS_HOLE_DY = 10.0
DS_SHAFT_OFFSET = 10.0
DS_TURRET_D = 13.0
DS_TURRET_H = 2.5
DS_HORN_FACE_FROM_EAR = 17.0 # ear face (shaft side) -> outer face of the round horn pushed fully on.  MEASURE
DS_HORN_D = 25.0             # round 25T horn, d <= 25
DS_HORN_T = 2.2              # measured at the screw holes
DS_HORN_SCREW_R = 7.2        # 14.4 mm centre to centre (measured)
DS_HORN_SCREW_PILOT_D = 1.9  # DS kit horn screws (soft, ~2 mm): 1.7 was too tight
DS_EAR_SCREW_PILOT_D = 3.2    # M3 screw passes below the insert
DS_FIT = 0.3                 # per side, servo body in the tower window
VACUUM_KPA = 20.0            # worst case for picking the servo: a shop vacuum against a closed gate
FRICTION = 0.5               # plate on the housing face with some dust: pessimistic on purpose
SERVO_MARGIN = 1.2           # stall torque at 5 V must be this many times the worst case
SERVO = 'AUTO'               # 'AUTO' or one of SERVO_MODELS
SERVO_MODELS = {             # model: (stall torque kg*cm at 5 V, case height mm) -- 40 x 20 mm, 25T, same ears
    'DS3218': (19.0, 38.0),
    'DS3235': (29.0, 38.5),
}
TORQUE_NEEDED = FRICTION * VACUUM_KPA * 1e3 * math.pi * (PIPE_ID / 2000.0) ** 2 * PIVOT_R / 1000.0 / 9.81 * 100
SERVO_CHOICE = SERVO
for SERVO in (SERVO_MODELS if SERVO_CHOICE.upper() == 'AUTO' else [SERVO_CHOICE.upper()]):
    if SERVO_CHOICE.upper() != 'AUTO' or SERVO_MODELS[SERVO][0] >= SERVO_MARGIN * TORQUE_NEEDED:
        break
else:
    raise SystemExit('No servo in SERVO_MODELS can open this pivot gate: %.1f kg*cm x %.1f needed' % (TORQUE_NEEDED, SERVO_MARGIN))
SERVO_TORQUE, DS_BODY_H = SERVO_MODELS[SERVO]
SERVO_NAME = SERVO
HORN_FLOAT = 0.5             # horn sits this much short of "fully on", so the servo never presses the plate down

# ---------------- GATE ----------------
# PIVOT_R (servo axis -> pipe axis) comes with the pipe preset above
SEAL_OVERLAP = 5.0           # plate overlaps the bore edge by this much, all round, open and closed
PLATE_T = 3.0
PLATE_AXIAL_PLAY = 0.3       # total, with the joints closed flush; +0.2 if the gasket cords do not give (0.3 ... 0.5)
PLATE_EDGE_PLAY = 1.0        # plate edge -> cavity wall (radial)
END_PLAY_DEG = 1.5           # cavity is this much longer than the swing, each end
HUB_R = 14.0                 # plate disc around the pivot
BOSS_D = 20.0                # plate boss = pivot bearing, runs in a seat in the base
BOSS_H = 2.4
BOSS_FIT = 0.2               # per side
BASE_T = 4.0
COVER_T = 3.2
FLANGE = 10.5                # housing rim around the cavity (carries the gasket and the screws)
HOUSE_GROOVE_IN = 1.5        # wall between the cavity and the gasket groove
HOUSE_GROOVE_W = 1.7         # groove in base and cover, both print with it on the bed (same as GASKET_GROOVE_WIDTH
HOUSE_GROOVE_D = 1.65        # and GASKET_GROOVE_DEPTH in gates.py; pick the width with gasket_groove_test.py, bed side)
HOUSE_GROOVE_BLEND = 6.0     # radius that blends the detour around the low pits into the arc
SCREW_OFF = HOUSE_GROOVE_IN + HOUSE_GROOVE_W + 1.0 + 3.4 / 2     # screw axis from the cavity edge (5.9)
SCREW_HOLE_D = 3.4
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5
SCREW_BOSS_D = 8.5
SCREW_BOSS_H = 6.0
TOWER_WALL = 3.5
SUMP_DEG = 12.0              # each cavity end continues this far as a dust sump
SUMP_R_IN = 22.0             # sump starts this far from the pivot (the step near the hub is the hard stop)
PORT_L = 14.0                # opening, along the line of the two lid screws
PORT_W = 12.0                # opening, across
PORT_PAD_H = SCREW_BOSS_H    # raised pad around the opening, level with the screw bosses
PORT_GROOVE_W = 1.6          # groove in the lid: press fit for 1.75 mm TPU filament (was 1.9: the cord fell out)
PORT_GROOVE_D = 1.65         # cord stands 0.1 mm proud (hard 96A cord).  Keep W x D >= 2.45 mm2 (cord 2.41) or the lid cannot close
PORT_GROOVE_GAP = 2.3        # opening edge -> groove (GAP + W kept at 3.9, so lid and pads did not change)
PORT_LID_T = 3.5
PORT_SCREW_PILOT_D = 3.2     # M3 screw passes below the insert
PORT_SCREW_DEPTH = 6.0       # blind, from the pad top (M3x8 through the lid reaches 4.5; was 7.5, the housing
                             # gasket groove now passes over some of these holes)
PIT_BELOW_ARC = 5.0          # low pits reach this far below the arc wall
CORD_D = 1.75

# ---------------- derived ----------------
BORE_R = PIPE_ID / 2
SOCK_IR = (PIPE_OD + SOCKET_DIAMETER_CLEARANCE) / 2
SOCK_OR = SOCK_IR + SOCKET_WALL
ALPHA = math.degrees(math.asin((BORE_R + SEAL_OVERLAP) / PIVOT_R))             # half angle of the hole + margin
SWING_DEG = math.degrees(2 * math.asin((2 * BORE_R + SEAL_OVERLAP) / (2 * PIVOT_R)))   # open -> closed
PLATE_R = PIVOT_R + BORE_R + SEAL_OVERLAP
CAV_R = PLATE_R + PLATE_EDGE_PLAY
CAV_HALF = SWING_DEG + ALPHA + END_PLAY_DEG                                    # cavity spans +-CAV_HALF
CAV_H = PLATE_T + PLATE_AXIAL_PLAY
HOUSE_HALF = CAV_HALF + SUMP_DEG                                               # housing outline follows the sumps
PORT_SCREW_X = PORT_L / 2 + PORT_GROOVE_GAP + PORT_GROOVE_W + 2.0 + 3.0        # lid screw from the port centre
PORT_HALF_L = PORT_SCREW_X + 4.0                                               # pad = lid outline, half length
PORT_HALF_W = PORT_W / 2 + PORT_GROOVE_GAP + PORT_GROOVE_W + 2.5               # half width
LOW_DEG = 36.0 if ALPHA + 6.5 <= 36.0 else ALPHA + 8.0                         # low pits: angle from the pipe axis, past the plate edge
Z_CAV0, Z_CAV1 = -CAV_H / 2, CAV_H / 2
Z_BASE0 = Z_CAV0 - BASE_T
Z_PAD = Z_BASE0 - PORT_PAD_H                                                   # pad top (lid seat), base outer side
Z_COVER1 = Z_CAV1 + COVER_T
Z_PLATE_TOP = PLATE_T / 2
Z_EAR = Z_PLATE_TOP + DS_HORN_FACE_FROM_EAR + HORN_FLOAT                       # ear seat = tower top
Z_CASE = Z_EAR - DS_EAR_BELOW_TOP                                              # servo case top (points down)
SERVO_Y0, SERVO_Y1 = -(DS_BODY_L - DS_SHAFT_OFFSET), DS_SHAFT_OFFSET           # body lies along Y, tangentially
SERVO_YC = (SERVO_Y0 + SERVO_Y1) / 2
TOWER_X = DS_BODY_W / 2 + DS_FIT + TOWER_WALL
TOWER_Y0, TOWER_Y1 = SERVO_YC - DS_EAR_SPAN / 2 - 2.5, SERVO_YC + DS_EAR_SPAN / 2 + 2.5
EAR_HOLES = [(sx * DS_HOLE_DY / 2, SERVO_YC + sy * DS_HOLE_SPACING / 2) for sx in (-1, 1) for sy in (-1, 1)]

def _pol(r, deg):
    return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))

def _edge_screw(r, sign):
    """Screw beside a straight cavity edge, SCREW_OFF outside it."""
    a = sign * HOUSE_HALF
    x, y = _pol(r, a)
    nx, ny = _pol(SCREW_OFF, a + sign * 90)
    return (x + nx, y + ny)

SCREWS = ([_pol(CAV_R + SCREW_OFF, a) for a in (-72, -54, -17, 0, 17, 54, 72)]
          + [_edge_screw(r, s) for s in (-1, 1) for r in (50.0, 80.0)]
          + [(-(HUB_R + 1 + SCREW_OFF), 0.0)])
# clean-out ports: (name, centre x, y, direction of the lid screw line in degrees)
PORTS = []
for _s in (-1, 1):
    _a = _s * (CAV_HALF + SUMP_DEG / 2)
    PORTS.append(('end sump %s' % ('A' if _s < 0 else 'B'),) + _pol(78.0, _a) + (_a,))                     # screws on a radius
for _s in (-1, 1):
    _a = _s * LOW_DEG
    PORTS.append(('low pit %s' % ('A' if _s < 0 else 'B'),) + _pol(CAV_R + PIT_BELOW_ARC - PORT_W / 2, _a) + (_a + 90,))   # screws along the arc

def _in_pad(x, y, grow=0.0):
    for _n, px, py, pa in PORTS:
        c, sn = math.cos(math.radians(pa)), math.sin(math.radians(pa))
        u, v = (x - px) * c + (y - py) * sn, -(x - px) * sn + (y - py) * c
        if abs(u) <= PORT_HALF_L + grow and abs(v) <= PORT_HALF_W + grow:
            return True
    return False

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / ('pivot' + PIPE_TAG)


# ====================== helpers ======================
def cyl(r, z0, z1, x=0.0, y=0.0):
    return cq.Workplane('XY').workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)

def bx(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').workplane(offset=z0).center((x0 + x1) / 2, (y0 + y1) / 2).rect(x1 - x0, y1 - y0).extrude(z1 - z0)

def sector(r, a0, a1, z0, z1, grow=0.0):
    """Pie sector about the pivot; grow > 0 offsets the outline outwards (rounded)."""
    w = (cq.Workplane('XY').workplane(offset=z0).moveTo(0, 0).lineTo(*_pol(r, a0))
         .threePointArc(_pol(r, (a0 + a1) / 2), _pol(r, a1)).close())
    if grow > 0:
        w = w.offset2D(grow, 'arc')
    return w.extrude(z1 - z0)

def outline_shape(z0, z1):
    """Housing outline: the cavity incl. sumps, grown by FLANGE."""
    return sector(CAV_R, -HOUSE_HALF, HOUSE_HALF, z0, z1, FLANGE).union(cyl(HUB_R + 1 + FLANGE, z0, z1))

def _wet_region(grow, z0, z1, with_ports):
    """Everything that is open to the air stream on a joint face (cavity incl. sumps and hub; on the base also
    the port openings, the low pits reach under the flange), grown by `grow`.  Hollows of the grown outline
    are blended with HOUSE_GROOVE_BLEND so the cord never has to turn a sharp inside corner."""
    wet = sector(CAV_R, -HOUSE_HALF, HOUSE_HALF, 0, 1).union(cyl(HUB_R + 1, 0, 1))
    if with_ports:
        for _n, px, py, pa in PORTS:
            wet = wet.union(_place(rbox(PORT_L / 2, PORT_W / 2, 0, 1, 2.0), px, py, pa))
    faces = wet.faces('<Z').vals()
    assert len(faces) == 1, 'wet region is not one flat face'
    wire = faces[0].outerWire()
    r = HOUSE_GROOVE_BLEND
    wire = wire.offset2D(grow + r, 'arc')[0].offset2D(-r, 'arc')[0]
    solid = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, 0, z1 - z0))
    return cq.Workplane('XY').add(solid).translate((0, 0, z0))

def house_groove(z0, z1, with_ports, grow=0.0):
    """Closed gasket track around the wet region.  with_ports=True: base side."""
    g = HOUSE_GROOVE_IN
    return (_wet_region(g + HOUSE_GROOVE_W + grow, z0, z1, with_ports)
            .cut(_wet_region(g - grow, z0 - 1, z1 + 1, with_ports)))

def cavity_shape(z0, z1):
    c = sector(CAV_R, -CAV_HALF, CAV_HALF, z0, z1).union(cyl(HUB_R + 1, z0, z1))
    for s in (-1, 1):
        a0, a1 = sorted((s * (CAV_HALF - 0.5), s * (CAV_HALF + SUMP_DEG)))
        c = c.union(sector(CAV_R, a0, a1, z0, z1).cut(cyl(SUMP_R_IN, z0 - 1, z1 + 1)))
    return c

def _place(obj, px, py, pa):
    return obj.rotate((0, 0, 0), (0, 0, 1), pa).translate((px, py, 0))

def rbox(half_l, half_w, z0, z1, r):
    return (cq.Workplane('XY').workplane(offset=z0).rect(2 * half_l, 2 * half_w).extrude(z1 - z0).edges('|Z').fillet(r))

def port_screws(px, py, pa):
    c, sn = math.cos(math.radians(pa)), math.sin(math.radians(pa))
    return [(px + s * PORT_SCREW_X * c, py + s * PORT_SCREW_X * sn) for s in (-1, 1)]

def groove_ring(z0, z1, grow=0.0):
    """Closed track for the TPU cord, in port coordinates."""
    g = PORT_GROOVE_GAP
    outer = rbox(PORT_L / 2 + g + PORT_GROOVE_W + grow, PORT_W / 2 + g + PORT_GROOVE_W + grow, z0, z1, 3.5 + grow)
    inner = rbox(PORT_L / 2 + g - grow, PORT_W / 2 + g - grow, z0 - 1, z1 + 1, 1.6)
    return outer.cut(inner)

def make_port_lid():
    """Print position: outer face on the bed, groove up.  Mating face = top (z = PORT_LID_T)."""
    p = rbox(PORT_HALF_L, PORT_HALF_W, 0, PORT_LID_T, 3.0)
    p = p.cut(groove_ring(PORT_LID_T - PORT_GROOVE_D, PORT_LID_T + 1))
    for s in (-1, 1):
        p = p.cut(cyl(SCREW_HOLE_D / 2, -1, PORT_LID_T + 1, s * PORT_SCREW_X, 0))
    return p

def lid_at(px, py, pa):
    """Lid screwed on: mating face on the pad top."""
    return _place(PORT_LID.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, Z_PAD)), px, py, pa)

def make_base():
    p = outline_shape(Z_BASE0, Z_CAV0)
    p = p.union(cyl(SOCK_OR, Z_BASE0 - SOCKET_DEPTH, Z_BASE0 + 0.01, PIVOT_R))
    for x, y in SCREWS:
        p = p.union(cyl(SCREW_BOSS_D / 2, Z_BASE0 - SCREW_BOSS_H, Z_BASE0 + 0.01, x, y))
    for _n, px, py, pa in PORTS:
        p = p.union(_place(rbox(PORT_HALF_L, PORT_HALF_W, Z_PAD, Z_BASE0 + 0.01, 3.0), px, py, pa))
    p = p.cut(cyl(SOCK_IR, Z_BASE0 - SOCKET_DEPTH - 1, Z_BASE0, PIVOT_R))
    p = p.cut(cyl(BORE_R, Z_BASE0 - 1, Z_CAV0 + 1, PIVOT_R))
    p = p.cut(cyl(BOSS_D / 2 + BOSS_FIT, Z_CAV0 - BOSS_H - 0.3, Z_CAV0 + 1))            # pivot seat
    for _n, px, py, pa in PORTS:
        p = p.cut(_place(rbox(PORT_L / 2, PORT_W / 2, Z_PAD - 1, Z_CAV0 + 1, 2.0), px, py, pa))
        for x, y in port_screws(px, py, pa):                    # blind: never reach the cavity
            p = p.cut(cyl(PORT_SCREW_PILOT_D / 2, Z_PAD - 1, Z_PAD + PORT_SCREW_DEPTH, x, y))
            p = p.cut(cyl(M3_INSERT_PILOT_D / 2, Z_PAD - 1, Z_PAD + M3_INSERT_DEPTH, x, y))
    for x, y in SCREWS:
        zb = Z_BASE0 - SCREW_BOSS_H                             # boss end: the insert goes in from here
        p = p.cut(cyl(SCREW_HOLE_D / 2, zb - 1, Z_CAV0 + 1, x, y))
        p = p.cut(cyl(M3_INSERT_PILOT_D / 2, zb - 1, zb + M3_INSERT_DEPTH, x, y))
    p = p.cut(house_groove(Z_CAV0 - HOUSE_GROOVE_D, Z_CAV0 + 1, True))                  # housing gasket
    return p

def make_spacer():
    p = outline_shape(Z_CAV0, Z_CAV1).cut(cavity_shape(Z_CAV0 - 1, Z_CAV1 + 1))
    for x, y in SCREWS:
        p = p.cut(cyl(SCREW_HOLE_D / 2, Z_CAV0 - 1, Z_CAV1 + 1, x, y))
    return p

def make_cover():
    p = outline_shape(Z_CAV1, Z_COVER1)
    p = p.union(bx(-TOWER_X, TOWER_X, TOWER_Y0, TOWER_Y1, Z_CAV1, Z_EAR))                # servo tower
    p = p.union(cyl(SOCK_OR, Z_COVER1 - 0.01, Z_COVER1 + SOCKET_DEPTH, PIVOT_R))
    p = p.cut(cyl(SOCK_IR, Z_COVER1, Z_COVER1 + SOCKET_DEPTH + 1, PIVOT_R))
    p = p.cut(cyl(BORE_R, Z_CAV1 - 1, Z_COVER1 + 1, PIVOT_R))
    # horn well: cylinder, then a 45 deg cone so the window above it prints without supports
    r_h, r_w = DS_HORN_D / 2 + 1.0, DS_BODY_W / 2 + DS_FIT
    z_win = Z_CASE - 1.0                                                                  # window floor
    z_cone = z_win - (r_h - r_w)
    p = p.cut(cyl(r_h, Z_CAV1 - 1, z_cone))
    p = p.cut(cq.Workplane('XY').workplane(offset=z_cone).circle(r_h)
              .workplane(offset=r_h - r_w).circle(r_w).loft(combine=True))
    p = p.cut(cyl(r_w, z_win - 0.01, Z_EAR + 1))
    p = p.cut(bx(-r_w, r_w, SERVO_Y0 - DS_FIT, SERVO_Y1 + DS_FIT, z_win, Z_EAR + 1))      # body window
    for ya, yb in ((SERVO_YC - DS_EAR_SPAN / 2 - 0.6, SERVO_Y0 + 0.5), (SERVO_Y1 - 0.5, SERVO_YC + DS_EAR_SPAN / 2 + 0.6)):
        p = p.cut(bx(-DS_EAR_RIB_W / 2 - 0.35, DS_EAR_RIB_W / 2 + 0.35, ya, yb, Z_EAR - DS_EAR_RIB_H - 0.4, Z_EAR + 1))
    for x, y in EAR_HOLES:
        p = p.cut(cyl(DS_EAR_SCREW_PILOT_D / 2, Z_EAR - 9, Z_EAR + 1, x, y))
        p = p.cut(cyl(M3_INSERT_PILOT_D / 2, Z_EAR - M3_INSERT_DEPTH, Z_EAR + 1, x, y))
    for x, y in SCREWS:
        p = p.cut(cyl(SCREW_HOLE_D / 2, Z_CAV1 - 1, Z_COVER1 + 1, x, y))
    p = p.cut(house_groove(Z_CAV1 - 1, Z_CAV1 + HOUSE_GROOVE_D, False))                  # housing gasket
    return p

def make_plate():
    p = sector(PLATE_R, -SWING_DEG - ALPHA, ALPHA, -PLATE_T / 2, PLATE_T / 2).union(cyl(HUB_R, -PLATE_T / 2, PLATE_T / 2))
    p = p.union(cyl(BOSS_D / 2, -PLATE_T / 2 - BOSS_H, -PLATE_T / 2 + 0.01))
    p = p.cut(cyl(BORE_R, -PLATE_T, PLATE_T, PIVOT_R))
    for s in (-1, 1):
        p = p.cut(cyl(DS_HORN_SCREW_PILOT_D / 2, -PLATE_T / 2 - BOSS_H - 1, PLATE_T, 0, s * DS_HORN_SCREW_R))
    return p

def servo_ref():
    s = bx(-DS_BODY_W / 2, DS_BODY_W / 2, SERVO_Y0, SERVO_Y1, Z_CASE, Z_CASE + DS_BODY_H)
    s = s.union(bx(-DS_BODY_W / 2, DS_BODY_W / 2, SERVO_YC - DS_EAR_SPAN / 2, SERVO_YC + DS_EAR_SPAN / 2, Z_EAR, Z_EAR + DS_EAR_T))
    for ya, yb in ((SERVO_YC - DS_EAR_SPAN / 2, SERVO_Y0 + 0.01), (SERVO_Y1 - 0.01, SERVO_YC + DS_EAR_SPAN / 2)):
        s = s.union(bx(-DS_EAR_RIB_W / 2, DS_EAR_RIB_W / 2, ya, yb, Z_EAR - DS_EAR_RIB_H, Z_EAR + 0.01))   # ear ribs
    s = s.union(cyl(DS_TURRET_D / 2, Z_CASE - DS_TURRET_H, Z_CASE + 0.01))
    horn = cyl(DS_HORN_D / 2, Z_PLATE_TOP + HORN_FLOAT, Z_PLATE_TOP + HORN_FLOAT + DS_HORN_T)
    horn = horn.union(cyl(4.5, Z_PLATE_TOP + HORN_FLOAT + DS_HORN_T - 0.01, Z_CASE - DS_TURRET_H))
    return s, horn

def plate_at(deg):
    return PLATE.rotate((0, 0, 0), (0, 0, 1), deg)


PORT_LID = make_port_lid()
BASE, SPACER, COVER, PLATE = make_base(), make_spacer(), make_cover(), make_plate()
SERVO, HORN = servo_ref()
PRINTABLES = {'pivot_base': BASE.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, Z_CAV0)),
              'pivot_spacer': SPACER.translate((0, 0, -Z_CAV0)),
              'pivot_cover': COVER.translate((0, 0, -Z_CAV1)),
              'pivot_plate': PLATE.translate((0, 0, PLATE_T / 2 + BOSS_H)).rotate((0, 0, 0), (1, 0, 0), 180)
                                  .translate((0, 0, PLATE_T + BOSS_H)),
              'pivot_port_lid_print4': PORT_LID}


# ====================== self-test ======================
def vol(o):
    try:
        return o.val().Volume()
    except Exception:
        return 0.0

def inter(a, b):
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0

def run_checks(tol=0.05):
    ok, bad = [], []
    def note(c, msg):
        (ok if c else bad).append(msg)
    big = max((max(p.val().BoundingBox().xlen, p.val().BoundingBox().ylen), n) for n, p in PRINTABLES.items())
    note(big[0] <= BED_SIZE, 'every part fits the %g mm bed (largest: %s, %.0f mm)' % (BED_SIZE, big[1], big[0]))
    for n, p in PRINTABLES.items():
        v = p.val()
        note(len(v.Solids()) == 1 and v.isValid(), 'part %s is one valid solid' % n)
        bb = v.BoundingBox()
        note(abs(bb.zmin) < 0.1, 'part %s sits on the bed (zmin %.2f)' % (n, bb.zmin))
    # print orientation: the bed face of every part is its largest flat face (no supports)
    for n in ('pivot_base', 'pivot_cover'):
        p = PRINTABLES[n]
        foot = p.intersect(bx(-300, 300, -300, 300, 0, 0.2)).val().Volume() / 0.2
        need = vol(outline_shape(0, 1)) * 0.55
        note(foot > need, '%s stands on a large flat face (%.0f mm2)' % (n, foot))
    # nothing above a void: every slice of base/cover is supported by the slice below (within 45 deg)
    for n in ('pivot_base', 'pivot_cover', 'pivot_plate', 'pivot_port_lid_print4'):
        p = PRINTABLES[n]
        zmax = p.val().BoundingBox().zmax
        worst, z = 0.0, 0.2
        prev = p.intersect(bx(-300, 300, -300, 300, 0.0, 0.2))
        while z < zmax - 0.2:
            cur = p.intersect(bx(-300, 300, -300, 300, z, z + 0.2))
            grown = prev.translate((0, 0, 0.2))
            over = vol(cur.cut(grown)) / 0.2                      # area with nothing directly below
            worst = max(worst, over)
            prev, z = cur, z + 0.2
        # allowed: 45 deg cone steps, the bridged roof of the pivot seat / window floor and, on base and cover,
        # the roof of the gasket groove (a 1.7 mm bridge)
        lim = 420.0 if n == 'pivot_base' else 60.0
        if n in ('pivot_base', 'pivot_cover'):
            lim += 1.05 * vol(house_groove(0, 1, n == 'pivot_base'))
        note(worst < lim, '%s printable without supports (largest unsupported area per layer %.0f mm2)' % (n, worst))
    for a, b, na in ((BASE, SPACER, 'base x spacer'), (SPACER, COVER, 'spacer x cover'), (BASE, COVER, 'base x cover')):
        note(inter(a, b) <= tol, 'housing parts %s do not overlap' % na)
    for deg in (0.0, SWING_DEG / 2, SWING_DEG, -END_PLAY_DEG * 0.8, SWING_DEG + END_PLAY_DEG * 0.8):
        pl = plate_at(deg)
        for part, nm in ((BASE, 'base'), (SPACER, 'spacer'), (COVER, 'cover')):
            v = inter(pl, part)
            note(v <= tol, 'plate at %.1f deg clear of %s (%.2f mm3)' % (deg, nm, v))
    note(inter(plate_at(SWING_DEG + END_PLAY_DEG + 3), SPACER) > 1.0, 'positive control: plate past the cavity end hits the spacer')
    bore = cyl(BORE_R - 0.05, -10, 10, PIVOT_R)
    note(inter(plate_at(0), bore) <= tol, 'open: bore completely free')
    ring = cyl(BORE_R + SEAL_OVERLAP - 0.3, -PLATE_T / 2 + 0.2, PLATE_T / 2 - 0.2, PIVOT_R)
    for deg, nm in ((SWING_DEG, 'closed'), (SWING_DEG - 1.5, 'closed -1.5 deg'), (SWING_DEG + 1.0, 'closed +1 deg')):
        got = inter(plate_at(deg), ring)
        note(got > 0.995 * vol(ring) if nm == 'closed' else got > 0.97 * vol(ring),
             '%s: solid plate covers the bore + %.1f mm overlap (%.1f %%)' % (nm, SEAL_OVERLAP, 100 * got / vol(ring)))
    opn = ring.cut(cyl(BORE_R, -10, 10, PIVOT_R))
    note(inter(plate_at(0), opn) > 0.995 * vol(opn), 'open: plate rim surrounds the bore all round (no pocket)')
    for part, nm in ((COVER, 'cover'), (SPACER, 'spacer'), (BASE, 'base')):
        note(inter(SERVO, part) <= tol, 'servo clear of %s (%.2f mm3)' % (nm, inter(SERVO, part)))
        note(inter(HORN, part) <= tol, 'horn clear of %s' % nm)
    note(inter(HORN, plate_at(0)) <= tol, 'horn sits on the plate, not in it')
    seat = bx(-DS_BODY_W / 2, DS_BODY_W / 2, SERVO_YC - DS_EAR_SPAN / 2, SERVO_YC + DS_EAR_SPAN / 2, Z_EAR - 0.5, Z_EAR)
    note(inter(seat, COVER) > 20, 'servo ears rest on the tower')
    for x, y in EAR_HOLES:
        ring = cyl(M3_INSERT_PILOT_D / 2 + 1.6, Z_EAR - M3_INSERT_DEPTH, Z_EAR - 0.3, x, y).cut(
            cyl(M3_INSERT_PILOT_D / 2, Z_EAR - 9, Z_EAR + 1, x, y))
        note(inter(ring, COVER) > 0.8 * vol(ring), 'ear insert (%.1f, %.1f): %.0f %% of a 1.6 mm wall around it'
             % (x, y, 100 * inter(ring, COVER) / vol(ring)))
    cav = cavity_shape(Z_CAV0, Z_CAV1)
    for x, y in SCREWS:
        note(inter(cyl(SCREW_HOLE_D / 2 + 0.8, Z_CAV0, Z_CAV1, x, y), cav) <= tol, 'housing screw (%.0f, %.0f) outside the cavity' % (x, y))
        head = cyl(3.2, Z_COVER1, Z_COVER1 + 3, x, y)
        note(inter(head, COVER) <= tol and inter(head, SERVO) <= tol, 'housing screw (%.0f, %.0f): head and driver reachable' % (x, y))
    note(inter(cyl(BOSS_D / 2, -PLATE_T / 2 - BOSS_H, -PLATE_T / 2, 0, 0), BASE) <= tol, 'plate boss turns in its seat')
    note(Z_CASE - DS_TURRET_H - (Z_PLATE_TOP + HORN_FLOAT + DS_HORN_T) > 1.0, 'room for the horn hub under the servo')
    # dust sumps
    for i, s in enumerate((-1, 1)):
        a0, a1 = sorted((s * (CAV_HALF + 0.5), s * (CAV_HALF + SUMP_DEG)))
        sump = sector(CAV_R, a0, a1, Z_CAV0, Z_CAV1).cut(cyl(SUMP_R_IN, Z_CAV0 - 1, Z_CAV1 + 1))
        v = vol(sump)
        note(v > 2000 and inter(sump, SPACER) <= tol and inter(sump, BASE) <= tol and inter(sump, COVER) <= tol,
             'sump %d is an open pocket of %.1f cm3' % (i + 1, v / 1000))
        for deg in (0.0, SWING_DEG):
            note(inter(plate_at(deg), sump) <= tol, 'plate at %.1f deg never enters sump %d' % (deg, i + 1))
    # clean-out ports
    lids = []
    for n, px, py, pa in PORTS:
        lid = lid_at(px, py, pa)
        lids.append(lid)
        hole = _place(rbox(PORT_L / 2 - 0.3, PORT_W / 2 - 0.3, Z_PAD - 3, Z_CAV0, 1.7), px, py, pa)
        note(inter(hole, BASE) <= tol, '%s: opening is clear through the pad and the base' % n)
        note(inter(lid, BASE) <= tol and inter(lid, COVER) <= tol and inter(lid, SERVO) <= tol,
             '%s: lid seats on its pad, clear of bosses, socket and servo (%.2f mm3)' % (n, inter(lid, BASE)))
        seat = _place(rbox(PORT_HALF_L - 0.2, PORT_HALF_W - 0.2, Z_PAD, Z_PAD + 0.4, 2.8), px, py, pa)
        open_a = _place(rbox(PORT_L / 2, PORT_W / 2, Z_PAD - 1, Z_PAD + 1, 2.0), px, py, pa)
        holes = sum(vol(cyl(M3_INSERT_PILOT_D / 2, Z_PAD, Z_PAD + 0.4, x, y)) for x, y in port_screws(px, py, pa))
        holes += sum(vol(cyl(M3_INSERT_PILOT_D / 2, Z_PAD, Z_PAD + 0.4)) for x, y in SCREWS if _in_pad(x, y, 2.0))
        note(inter(seat, BASE) > vol(seat) - inter(seat, open_a) - holes - 0.5, '%s: pad is solid under the whole lid' % n)
        track = _place(groove_ring(Z_PAD, Z_PAD + 0.4), px, py, pa)
        note(inter(track, BASE) > 0.995 * vol(track), '%s: the gasket lies on solid pad all the way round' % n)
        for x, y in port_screws(px, py, pa):
            pil = cyl(PORT_SCREW_PILOT_D / 2 - 0.1, Z_PAD, Z_PAD + PORT_SCREW_DEPTH - 0.2, x, y)
            note(inter(pil, BASE) <= tol, '%s: lid screw pilot (%.0f, %.0f) is open' % (n, x, y))
            under = cyl(PORT_SCREW_PILOT_D / 2, Z_PAD + PORT_SCREW_DEPTH + 0.1, Z_CAV0 - HOUSE_GROOVE_D - 0.1, x, y)
            note(inter(under, BASE) > 0.98 * vol(under) and Z_CAV0 - HOUSE_GROOVE_D - Z_PAD - PORT_SCREW_DEPTH >= 2.0,
                 '%s: lid screw (%.0f, %.0f) is blind, %.1f mm of floor left even under the gasket groove'
                 % (n, x, y, Z_CAV0 - HOUSE_GROOVE_D - Z_PAD - PORT_SCREW_DEPTH))
            ring = cyl(M3_INSERT_PILOT_D / 2 + 1.6, Z_PAD + 0.3, Z_PAD + M3_INSERT_DEPTH, x, y).cut(
                cyl(M3_INSERT_PILOT_D / 2, Z_PAD - 1, Z_PAD + 9, x, y))
            note(inter(ring, BASE) > 0.97 * vol(ring), '%s: lid insert (%.0f, %.0f) has a full 1.6 mm wall (%.0f %%)'
                 % (n, x, y, 100 * inter(ring, BASE) / vol(ring)))
            d = min(math.hypot(sx - x, sy - y) for sx, sy in SCREWS)
            note(d > M3_INSERT_PILOT_D + 1.5, '%s: lid screw (%.0f, %.0f) is %.1f mm from the nearest housing screw' % (n, x, y, d))
        note(inter(hole, SERVO) <= tol and math.hypot(px - PIVOT_R, py) > SOCK_OR + 2, '%s: opening clear of the pipe socket' % n)
    for a in range(len(lids)):
        for b in range(a + 1, len(lids)):
            note(inter(lids[a], lids[b]) <= tol, 'lids %d and %d do not overlap' % (a + 1, b + 1))
    for i, s in enumerate((-1, 1)):                             # end sumps: the opening is inside the pocket
        a0, a1 = sorted((s * (CAV_HALF + 0.3), s * (CAV_HALF + SUMP_DEG)))
        sump = sector(CAV_R, a0, a1, Z_CAV0, Z_CAV1).cut(cyl(SUMP_R_IN, Z_CAV0 - 1, Z_CAV1 + 1))
        n, px, py, pa = PORTS[i]
        mouth = _place(rbox(PORT_L / 2, PORT_W / 2, Z_CAV0, Z_CAV1, 2.0), px, py, pa)
        note(inter(mouth, sump) > 0.97 * vol(mouth), '%s: opening lies inside the sump, off the plate path (%.0f %%)'
             % (n, 100 * inter(mouth, sump) / vol(mouth)))
    for i in (2, 3):                                            # low pits: lower than the arc wall, next to the cavity
        n, px, py, pa = PORTS[i]
        r_out = math.hypot(px, py) + PORT_W / 2
        note(r_out >= CAV_R + PIT_BELOW_ARC - 0.1, '%s: pit reaches %.1f mm below the arc wall' % (n, r_out - CAV_R))
        mouth = _place(rbox(PORT_L / 2, PORT_W / 2, Z_CAV0, Z_CAV1, 2.0), px, py, pa)
        note(inter(mouth, cavity_shape(Z_CAV0, Z_CAV1)) > 0.3 * vol(mouth), '%s: opening is open to the cavity' % n)
        a_edge = abs(math.degrees(math.atan2(py, px))) - math.degrees((PORT_L / 2) / math.hypot(px, py))
        note(a_edge > ALPHA + 1.0, '%s: pit starts %.1f deg above the plate edge (dust reaches the pit first)' % (n, a_edge - ALPHA))
    # housing inserts
    for x, y in SCREWS:
        zb = Z_BASE0 - SCREW_BOSS_H
        ring = cyl(M3_INSERT_PILOT_D / 2 + 1.6, zb + 0.3, zb + M3_INSERT_DEPTH, x, y).cut(cyl(M3_INSERT_PILOT_D / 2, zb - 1, zb + 9, x, y))
        note(inter(ring, BASE) > 0.97 * vol(ring), 'housing insert (%.0f, %.0f) has a full 1.6 mm wall (%.0f %%)'
             % (x, y, 100 * inter(ring, BASE) / vol(ring)))
        thru = cyl(SCREW_HOLE_D / 2 - 0.1, zb - 1, Z_COVER1 + 1, x, y)
        note(inter(thru, BASE) <= tol and inter(thru, SPACER) <= tol and inter(thru, COVER) <= tol,
             'housing screw (%.0f, %.0f): clear hole from the cover down to the insert' % (x, y))
        for n, px, py, pa in PORTS:
            mouth = _place(rbox(PORT_L / 2 + 1.0, PORT_W / 2 + 1.0, zb - 1, Z_CAV0 + 1, 2.5), px, py, pa)
            if inter(cyl(M3_INSERT_PILOT_D / 2, zb - 1, Z_CAV0 + 1, x, y), mouth) > tol:
                bad.append('housing insert (%.0f, %.0f) breaks into the opening of %s' % (x, y, n))
    stack = COVER_T + CAV_H + BASE_T + SCREW_BOSS_H
    note(16.0 <= stack + 0.01 and 16.0 - (stack - M3_INSERT_DEPTH) >= 3.5,
         'housing: M3x16 ends %.1f mm inside the boss, %.1f mm of it in the insert' % (stack - 16.0, 16.0 - (stack - M3_INSERT_DEPTH)))
    note(Z_CAV0 - (Z_PAD + PORT_SCREW_DEPTH) >= 2.0 and PORT_LID_T + M3_INSERT_DEPTH >= 8.0 > PORT_LID_T + 3.5,
         'lids: M3x8 has %.1f mm in the insert and the hole stays %.1f mm short of the cavity'
         % (8.0 - PORT_LID_T, Z_CAV0 - (Z_PAD + PORT_SCREW_DEPTH)))
    # housing gasket: base and cover each press a cord against the spacer
    area = 3.14159 * CORD_D ** 2 / 4
    note(CORD_D - 0.25 <= HOUSE_GROOVE_W < CORD_D + 0.001 and HOUSE_GROOVE_W * HOUSE_GROOVE_D >= area + 0.04
         and 0.08 <= CORD_D - HOUSE_GROOVE_D <= 0.5,
         'housing gasket: press fit, room to be clamped flat (%.2f mm2 for %.2f mm2 of cord), %.2f mm proud'
         % (HOUSE_GROOVE_W * HOUSE_GROOVE_D, area, CORD_D - HOUSE_GROOVE_D))
    note(BASE_T - HOUSE_GROOVE_D >= 2.0 and COVER_T - HOUSE_GROOVE_D >= 1.4,
         'housing gasket: %.1f / %.1f mm of plate left under the groove (base / cover)'
         % (BASE_T - HOUSE_GROOVE_D, COVER_T - HOUSE_GROOVE_D))
    wet_cover = cavity_shape(-50, 50)
    wet_base = wet_cover
    for _n, px, py, pa in PORTS:
        wet_base = wet_base.union(_place(rbox(PORT_L / 2, PORT_W / 2, -50, 50, 2.0), px, py, pa))
    for n, part, zc, sgn, ports in (('base', BASE, Z_CAV0, -1, True), ('cover', COVER, Z_CAV1, 1, False)):
        za, zb = sorted((zc + sgn * 0.1, zc + sgn * (HOUSE_GROOVE_D - 0.1)))
        track = house_groove(za, zb, ports, -0.1)
        tv = vol(track)
        note(tv > 0 and inter(track, part) <= tol, 'housing gasket (%s): groove is open all the way round' % n)
        g = HOUSE_GROOVE_IN
        inner = (_wet_region(g - 0.05, za, zb, ports).cut(_wet_region(g - 0.75, za - 1, zb + 1, ports)))
        outer = (_wet_region(g + HOUSE_GROOVE_W + 0.75, za, zb, ports)
                 .cut(_wet_region(g + HOUSE_GROOVE_W + 0.05, za - 1, zb + 1, ports)))
        note(inter(inner, part) >= 0.995 * vol(inner), 'housing gasket (%s): solid wall between the groove and everything wet' % n)
        note(inter(outer, part) >= 0.995 * vol(outer), 'housing gasket (%s): solid wall outside the groove (screws, outline)' % n)
        note(inter(house_groove(-50, 50, ports, 0.3), wet_base if ports else wet_cover) <= tol, 'housing gasket (%s): track encloses the wet region without touching it' % n)
        seat = house_groove(Z_CAV0 + 0.1, Z_CAV1 - 0.1, ports, 0.3)
        note(inter(seat, SPACER) >= 0.995 * vol(seat), 'housing gasket (%s): the cord lies on solid spacer all the way round' % n)
        length = tv / ((HOUSE_GROOVE_W - 0.2) * (zb - za))
        note(True, 'housing gasket (%s): about %.0f mm of cord' % (n, length))
    # lid + cord
    lidv = PORT_LID
    note(len(lidv.val().Solids()) == 1, 'lid is one solid')
    cord_len = 2 * (PORT_L + PORT_W) + 4 * 2 * (PORT_GROOVE_GAP + PORT_GROOVE_W / 2)
    note(PORT_LID_T - PORT_GROOVE_D >= 1.8, 'lid: %.2f mm of plastic left under the groove' % (PORT_LID_T - PORT_GROOVE_D))
    note(0.08 <= CORD_D - PORT_GROOVE_D <= 0.7 and CORD_D - 0.25 <= PORT_GROOVE_W < CORD_D
         and PORT_GROOVE_W * PORT_GROOVE_D >= 3.14159 * CORD_D ** 2 / 4 + 0.04,
         'lid: 1.75 mm cord is a press fit in the groove, has room to be clamped flat and stands %.2f mm proud (about %.0f mm of cord per lid)' % (CORD_D - PORT_GROOVE_D, cord_len))
    ring = groove_ring(PORT_LID_T - PORT_GROOVE_D + 0.05, PORT_LID_T - 0.05, -0.15)
    note(inter(ring, lidv) <= tol, 'lid: groove is open all the way round')
    for sgn in (-1, 1):
        note(PORT_SCREW_X - SCREW_HOLE_D / 2 - (PORT_L / 2 + PORT_GROOVE_GAP + PORT_GROOVE_W) >= 1.5, 'lid: screw hole clear of the groove')
    return ok, bad


def report():
    ok, bad = run_checks()
    for m in ok:
        print('  ok    ' + m)
    for m in bad:
        print('  FAIL  ' + m)
    print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not bad else 'FAIL', len(ok), len(bad)))
    return not bad


def sizes():
    bb = BASE.union(SPACER).union(COVER).val().BoundingBox()
    print('PIVOT GATE  housing %.0f x %.0f mm, %.0f mm thick between the sockets, %.0f mm over the servo tower'
          % (bb.xlen, bb.ylen, Z_COVER1 - Z_BASE0, Z_EAR - Z_BASE0))
    print('            swing %.1f deg open -> closed | plate R %.0f mm, %.0f deg wide | pivot %.0f mm from the pipe axis'
          % (SWING_DEG, PLATE_R, SWING_DEG + 2 * ALPHA, PIVOT_R))
    print('            pipe %s | SERVO %s (%.0f kg*cm at 5 V, %s): needs about %.1f kg*cm against %g kPa -> %.1f x margin'
          % (PIPE, SERVO_NAME, SERVO_TORQUE, 'automatic pick' if SERVO_CHOICE.upper() == 'AUTO' else 'forced',
             TORQUE_NEEDED, VACUUM_KPA, SERVO_TORQUE / TORQUE_NEEDED))
    for n, p in PRINTABLES.items():
        b = p.val().BoundingBox()
        print('            %-13s %5.0f x %5.0f x %4.1f mm' % (n, b.xlen, b.ylen, b.zlen))


if EXPORT:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, part in PRINTABLES.items():
        exporters.export(part, str(OUT / (name + '.step')))
        exporters.export(part, str(OUT / (name + '.stl')), tolerance=0.05, angularTolerance=0.15)
    asm = cq.Assembly()
    for name, part, col in (('base', BASE, 'gray'), ('spacer', SPACER, 'orange'), ('cover', COVER, 'gray'),
                            ('plate', plate_at(0), 'yellow'), ('servo', SERVO, 'red'), ('horn', HORN, 'white')):
        asm.add(part, name=name, color=cq.Color(col))
    getattr(asm, 'export', asm.save)(str(OUT / 'pivot_open_assembly.step'))
    print('Exported:', OUT)

if 'show_object' in globals():
    show_object(BASE, name='base', options={'color': 'gray', 'alpha': 0.3})
    show_object(SPACER, name='spacer', options={'color': 'orange'})
    show_object(COVER, name='cover', options={'color': 'gray', 'alpha': 0.6})
    show_object(plate_at(PLATE_ANGLE), name='plate', options={'color': 'yellow'})
    if SHOW_REFS:
        show_object(SERVO, name='ref_servo', options={'color': 'red', 'alpha': 0.5})
        show_object(HORN, name='ref_horn', options={'color': 'white'})
    if RUN_CHECKS:
        report()
elif __name__ == '__main__':
    sizes()
    raise SystemExit(0 if report() else 1)
