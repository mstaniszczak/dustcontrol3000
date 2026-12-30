"""Dust Control 3000 -- OPEN slide (guillotine) blast gate, standard-size servo (DS3218MG / DS3235).

The housing covers only the bore and the pinion: the blade leaves it through an open end, so there is no blade
pocket to fill with dust, the gate needs much less filament, and you can see from across the room whether it is
open (blade sticks out) or closed.

SEALING: a ring of TPU cord around the bore on BOTH faces of the blade slot.  Without suction the blade floats
between the two rings with a little play; with the gate closed and the vacuum on, the pressure difference
pushes the blade onto the ring on the vacuum side.  The harder the vacuum pulls, the better it seals, so the
gate does not depend on the servo holding it shut (the servo signal is cut after each move).

WINDOW BLADE (BLADE_WINDOW, 'AUTO' = whenever it fits the bed): the blade is longer and has a round window the size of the bore.  Closed, its
solid part covers the bore; open, the window lies over the bore and the blade fills the slot on both sides of it,
so the slot ends lead to the bore only past the cord rings.  Closed, the vacuum presses the blade onto the ring
on the vacuum side (tight).  Open, the window lets the vacuum reach BOTH faces of the blade, so nothing presses
it: air leaks in through the play over both rings (about 3 % of the bore area at 50 mm instead of about 16 % with
a plain blade and open slot ends; less in practice, the gaps are long and only 0.15 mm high).  A cord that stands
further proud (smaller GASKET_GROOVE_DEPTH) narrows that play, at the cost of more friction on every move.  The price: closed, the window end of the blade sticks out of the tip end of the housing too.

SELF-CLEANING: the slot is open at BOTH ends (TIP_END = 'OPEN'): the frame is two separate rails, so whatever the
blade pushes ahead of it -- dust or a chip -- goes straight out past the tip.  While the gate is open, air flows
in through both open ends into the pipe: about 16 % of the bore area at 50 mm (printed by the self-test).
TIP_END = 'VENTS' closes the tip end except for a few shallow channels (about 5 %), good for dust only.

SERVO = 'AUTO' (default) picks the first servo from SERVO_MODELS that can open the gate against VACUUM_KPA with
SERVO_MARGIN to spare: the DS3218MG (180 deg) for 50 and 75 mm pipe, the DS3235 270 deg version for 110 mm (its
wider sweep allows a smaller pinion, which needs less torque).  All of them are the same standard size with a 25T
spline and run on 5 V; set SERVO to a model name to force it.  The 270 deg versions use the same 500-2500 us
pulses, the calibration on the hub screen handles them.

Three flat plates (base / frame / roof) form the blade slot; the frame thickness is the slot.  The blade has a
gear rack on one edge, driven by a pinion.  DRIVE = 'HORN' (default), 'HUB', 'SPLINE', or 'AUTO' (SPLINE while the
gate needs at most SPLINE_MAX_KGCM -- 50 mm pipe -- else HORN).
DRIVE = 'HORN' (default): the pinion shaft is thick enough (about 20 mm) to take the round horn from the servo kit,
screwed straight onto its end with 2-4 small self-tapping screws.  The servo is pushed onto the horn's spline and
held down by the cap; no centre screw, no hub, no play.  For a blade change the cap with the servo lifts off and
the horn stays on the pinion.
DRIVE = 'SPLINE': the pinion shaft has a plain round socket
that is pressed straight onto the servo's 25T spline -- the teeth cut their own grooves in the print, no horn, no
hub, and the servo sits about 19 mm lower.  Pick the socket size with open_slide_spline_fit_test.stl (SPLINE_BORE_D).
DRIVE = 'HUB': the horn screwed to a printed hub that sits on a square tenon of the pinion (servo about 14 mm
higher than HORN, a little play in the tenon).

PIPE SIZE: PIPE = 'DRAIN50' | 'DRAIN75' | 'DRAIN110' | 'CUSTOM', or on the command line
  python open_slide_gate.py --pipe DRAIN110
Other sizes than 50 mm export to stl/open_slide_<OD>/.

COMPACT (default): the pinion sits beside the bore and the servo lies under the housing, pointing to the tip
side, so nothing but the blade sticks out of the housing.  The servo leads are joined to the controller cable
in a separate box (wago_box.py: 3 WAGO 221-2411, screwed to the wall next to the gate).

POSITION MARKS (MARKS = True): for a two-colour print the blade comes also as open_slide_blade_black +
open_slide_blade_marks (white).  One white mark shows right at the housing edge only when the blade is fully
CLOSED (tip side), the other only when it is fully OPEN (exit side); anywhere in between both are inside the
housing.  A missing mark at an end position = the gate did not get there.  Also handy for calibrating the end
positions.  The marks are 0.6 mm inlays on both faces, only at the blade edges: never across the cord rings.

BLADE: 4 mm thick (stiff and flat, strong rack teeth).  Print it flat in PLA/PETG, or cut it from 4 mm acrylic with
a laser (open_slide_blade.dxf) -- a cut sheet is perfectly flat, which is what the seal needs.  For acrylic set
BLADE_THICK to the measured sheet thickness and print the frame for it.

END STOP (STOP = 'SCREW'): a tab on the plain edge of the blade runs in a pocket in the straight rail.  The open
end of its travel is the end of the pocket; the closed end is an M3x16 screw through the housing (the one on the
rail beside the tab).  TO CHANGE THE BLADE: take the cap with the servo off (4 screws: the pinion then turns
freely), take that screw out and slide the blade out through the tip end; new blade in, screw back, servo back
(centred, blade half open), calibrate.  STOP = 'TAB': the pocket is closed at both ends (blade change = open the
housing).

HARDWARE
  the servo the script picks (printed by it; HORN / HUB: plus the round 25T horn from its kit, horn screws
  and centre screw)
  M3x16 + heat-set inserts for the housing (count printed by the script), 4x M3x8 + 4 inserts (cap),
  4x M3x8 servo ear screws into M3 inserts in the cap, TPU cord 1.75 mm: 2 rings (length printed by the script)
PRINT ORIENTATION (no supports)
  base, roof: inner (blade) face on the bed.  frame, blade: flat.  pinion: gear on the bed.
  cap: top face on the bed.  hub (DRIVE = 'HUB'): flange on the bed.
ASSEMBLY
  1. Press the TPU cord into the ring grooves of the base and the roof (a drop of CA glue at the joint).
  2. Base (grooved face up) -> frame -> blade + pinion -> roof -> housing screws (one of them is the end stop).
  3. Servo through the cap window, 4 ear screws.
  4. SPLINE: move the servo to the middle of its range (e.g. from the calibration screen) and slide the blade half
     open, then press the cap unit straight down onto the pinion (the spline cuts into the socket) and pull it home
     with the 4 cap screws.  HORN: horn screwed onto the pinion shaft end (before the servo), servo centred, blade
     half open, cap unit down so the servo spline goes into the horn, 4 cap screws.  HUB: horn screwed to the hub,
     hub onto the servo, centre screw through the hub bore, cap unit onto the pinion tenon, 4 cap screws.
  5. Calibrate the open / closed end points from the hub screen.
Keep fingers away from the blade exit: the servo is strong.

Run `python open_slide_gate.py` (sizes + self-test, then the print set in ../stl/open_slide/; --no-export: test only), or open it in a CAD viewer that provides show_object (Untitled 3000's OCP CAD
Preview, CQ-editor).  Every DS_* value is nominal: MEASURE YOUR SERVO before printing.
"""
import math
import sys
from itertools import combinations
from pathlib import Path

import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
POSITION = 'CLOSED'          # view: 'OPEN', 'CLOSED', 'MID'
EXPLODED = False
EXPLODE_MM = 24.0
SHOW_SERVO = True            # reference servo + horn sweep envelope
SHOW_GASKETS = True          # reference TPU cord rings
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
EXPORT_STL = True
RUN_CHECKS = False           # True: self-test inside a CAD viewer (takes a minute)

# ---------------- PIPE / COMMON FITS (same values as gates.py) ----------------
PIPE = 'DRAIN50'
if '--pipe' in sys.argv[:-1]:
    PIPE = sys.argv[sys.argv.index('--pipe') + 1].upper()
PIPE_PRESETS = {             # (pipe outer d, pipe inner d, bore of the gate) -- grey / white indoor drain pipe (HT)
    'DRAIN50': (50.0, 46.4, 46.0),
    'DRAIN75': (75.0, 71.2, 70.0),
    'DRAIN110': (110.0, 104.6, 100.0),
}
BED_SIZE = 256.0             # printer bed; the self-test fails if a part is larger
PIPE_OD = 50.0               # CUSTOM only
PIPE_ID = 46.4
FLOW_D = 46.0
if PIPE != 'CUSTOM':
    PIPE_OD, PIPE_ID, FLOW_D = PIPE_PRESETS[PIPE]
PIPE_TAG = '' if abs(PIPE_OD - 50.0) < 0.01 else '_%d' % round(PIPE_OD)
SOCKET_DIAMETER_CLEARANCE = 0.3   # check with pipe_fit_test.py
SOCKET_DEPTH = 20.0
NOZZLE_WALL = 4.0
M3_HOLE_D = 3.4
M3_HEAD_D = 6.0
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5
TPU_FILAMENT_DIAMETER = 1.75
GASKET_GROOVE_WIDTH = 1.7    # press fit for the 1.75 mm cord (check with gasket_groove_test.py)
GASKET_GROOVE_DEPTH = 1.65   # the cord stands 0.10 mm proud
POD_WALL = 2.4
SERVO_FIT = 0.25

# ---------------- SERVO: DS3218MG, standard size, 25T spline (nominal -- MEASURE YOURS) ----------------
DS_BODY_L = 40.0
DS_BODY_W = 20.0
DS_BODY_H = 38.0             # base to top of the case (without the output boss)
DS_EAR_SPAN = 54.0
DS_EAR_T = 2.6
DS_EAR_BELOW_TOP = 8.5       # case top -> ear face on the shaft side.  MEASURE
DS_EAR_RIB_W = 1.34          # stiffening rib on the shaft side of each ear, between its two holes (measured)
DS_EAR_RIB_H = 2.0           # it stands this far off the ear face: the seat gets a groove for it
DS_HOLE_SPACING = 49.5       # ear holes, centre to centre along the body
DS_HOLE_DY = 10.0            # the two holes of one ear, centre to centre across the body
DS_SHAFT_OFFSET = 10.0       # output shaft axis -> nearest end of the body
DS_TURRET_D = 13.0
DS_TURRET_H = 2.5
DS_HORN_FACE_FROM_EAR = 17.0 # ear face (shaft side) -> outer face of the round horn pushed fully on.  MEASURE
DS_EAR_SCREW_PILOT_D = 3.2   # M3 screw passes below the insert
DS_EAR_BOSS_R = 3.5
DS_EAR_INSERT = True
DS_SWEEP_MAX_DEG = 175.0
DS_HORN_SWEEP_R = 10.7       # round 25T horn from the kit: d 20.9 measured
DS_HORN_T = 2.2              # horn disc thickness at the screw holes (measured)
DS_HORN_BOSS_D = 8.7         # boss round the spline (measured)
DS_HORN_SCREW_R = 7.2        # screw holes: 14.4 mm centre to centre (15.8 over the outer edges of the 1.4 mm holes)
DS_HORN_SCREWS = 4           # 4 holes at 90 deg; 2 opposite ones are enough
DS_HORN_SCREW_PILOT_D = 1.9  # ~2 mm self-tapping screws from the DS kit (soft): 1.7 was too tight, the heads stripped
DS_HORN_CENTER_BORE_D = 6.5
DS_HUB_LEN = 12.0
DS_HUB_BODY_D = 20.0
DS_HUB_FLANGE_D = 26.0
DS_HUB_FLANGE_T = 3.0
DS_HUB_SOCKET_DEPTH = 8.0
DS_TENON_AF = 8.0
TENON_CLEAR = 0.35
HUB_END_GAP = 2.0
DRIVE = 'HORN'               # 'HORN' (default): kit horn screwed straight onto the pinion shaft | 'HUB': kit horn on a
                             # printed hub on a square tenon | 'SPLINE': pinion pressed straight onto the servo shaft |
                             # 'AUTO': SPLINE while the gate needs at most SPLINE_MAX_KGCM, else HORN
HORN_SCREW_DEPTH = 10.5      # HORN: pilot holes in the shaft end (the 10 mm DS kit screws go 7.8 mm in)
HORN_CENTER_HOLE_D = 5.5     # HORN: through the pinion axis (and the base below it), for the horn's centre screw
HORN_SHAFT_WALL = 1.6        # HORN: shaft wall outside the screw holes
SPLINE_MAX_KGCM = 8.0        # what a spline pressed into PLA can be trusted with (rough estimate, not measured)
SPLINE_BORE_D = 5.6          # SPLINE: plain socket for the 25T spline (about 5.9 over the teeth): the teeth bite in.
                             # Pick it with open_slide_spline_fit_test.stl: the hole the spline goes into with a firm
                             # push and that it cannot turn in.  Too loose -> 0.1 smaller, will not go in -> 0.1 larger
SPLINE_TEST_BORES = (5.4, 5.5, 5.6, 5.7, 5.8)
SPLINE_SOCKET_GAP = 0.5      # SPLINE: servo turret face above the end of the pinion shaft
SPLINE_TIP_CLEAR = 0.6       # SPLINE: free space under the end of the spline
SPLINE_SHAFT_ABOVE = 0.5     # SPLINE: pinion shaft end above the bearing boss

# ---------------- OPEN SLIDE GATE ----------------
BLADE_THICK = 4.0            # printed blade; for acrylic: the measured sheet thickness
SLOT_Z_CLEARANCE = 0.5       # total; frame thickness = blade + this (0.15 mm free each side of the cords)
PLATE_THICK = 5.0            # base and roof
RIM_WIDTH = 5.5              # frame rails
STRAIGHT_RAIL_SOLID = True   # the straight rail is solid out to the outer edge of its screw lugs: the end-stop pocket
                             # leaves only ~2.4 mm of plain rail, which bends and lets the blade run askew and jam
STRAIGHT_RAIL_RIB = 5.0      # ...and it stands this much higher than the frame beside the roof (a stiff beam; prints
                             # flat without supports).  0: frame height only
SEAL_RING_WALL = 1.5         # bore edge -> inner edge of the cord groove
SEAL_OVERLAP = 6.0           # blade beyond the bore edge when closed (covers the cord ring with margin)
OPEN_CLEARANCE = 1.0         # blade tip behind the bore edge when open
BLADE_SIDE_CLEARANCE = 0.25  # per side, blade edge / tooth tips vs frame rails
BLADE_TIP_CHAMFER = 0.6      # leading edge, both faces: rides over the cords instead of catching them
BLADE_TAIL_OUT = 5.0         # the blade end shows this much outside the housing when CLOSED, so it never has to
                             # find its way back into the exit slot: the pinion pushes on one edge and tilts the
                             # blade a little, and an end that has gone inside catches the slot edge on the way out
                             # (more than the servo can push).  Keep it > STOP_CLEAR.  None: shortest blade, the end
                             # goes inside the housing when closed (not recommended)
RACK_SIDE_EXTRA = 3.5        # the blade is this much wider on the rack edge: stiffer strip beside the window
END_POCKET = 2.0             # free slot past the blade tip
STOP_TAB_L = 6.0             # end stop: a tab on the plain edge of the blade runs in a pocket in the straight rail;
STOP_TAB_H = 3.0             # the pocket ends stop the blade STOP_CLEAR past closed and past open, so it cannot
STOP_TAB_FROM_TIP = 4.0      # slide out of either end (servo off, pinion slipped, bad calibration).  Normal moves
STOP_CLEAR = 1.5             # never touch them
STOP_TAB_HALF = True         # the tab is only on the upper half of the blade (printed upside down, so on the bed) and
                             # its pocket only in the upper half of the rail: the lower half still guides the plain edge
                             # along its whole length.  With a full-height pocket the blade could swing ~3.5 mm
                             # sideways and jam.  False for a blade laser-cut from acrylic (one thickness only)
MARKS = True                 # two-colour blade: white marks that show only at the fully open / closed position
MARK_W = 3.0                 # mark width along the blade
MARK_GAP = 0.5               # housing edge -> mark, in the end position
MARK_DEPTH = 0.6             # inlay depth on each face (3 layers of 0.2)
STOP = 'SCREW'               # 'SCREW': the closed-side stop is a removable housing screw (blade change without
                             # opening the housing) | 'TAB': both ends of the pocket are part of the rail
BLADE_WINDOW = 'AUTO'        # window blade, tight when open as well (see above) | False: plain blade | 'AUTO': the
                             # window blade if it fits BED_SIZE (at 110 mm it is 254 mm long), else a plain blade with
                             # the pinion past the bore (set True if you cut the blade from acrylic, open_slide_blade.dxf)
WINDOW_CLEAR = 0.3           # window radius beyond the bore
BLADE_TIP_EXTRA = 20.0       # window blade: this much longer at the window end, so that end still shows out of the
                             # tip end when OPEN and, like the exit end (BLADE_TAIL_OUT), never has to find its way
                             # back into the slot.  0: the window end goes into the housing when open
TIP_END = 'OPEN'             # 'OPEN': the slot is open past the tip too, the frame is two rails (chips go out) |
                             # 'VENTS': closed end with small vents (less leak while open, dust only)
if BLADE_WINDOW:
    TIP_END = 'OPEN'             # the window end of the blade runs out through the tip end
TIP_VENTS = 3                # vents from the slot end past the blade tip to the outside (0 = closed end): shallow
TIP_VENT_W = 5.0             # channels in the inner faces of base and roof, under the end of the frame
TIP_VENT_DEPTH = 1.2
BLADE_CORNER_R = 2.5
CAVITY_CORNER_R = 2.0
RAIL_END_R = 8.0
MODULE = 1.5
TEETH = 0                    # pinion teeth; 0 = automatic: smallest even number that needs <= 155 deg of the servo
PRESSURE_ANGLE_DEG = 20
RACK_BACKLASH = 0.22
PINION_BACKLASH = 0.16
RACK_END_MARGIN = 8.0        # rack continues this far past the pitch point at both ends of the stroke
PINION_POCKET_CLEARANCE = 1.0
PINION_SHAFT_D = 12.0
PINION_SHAFT_CLEAR = 0.15    # radial, in the roof bearing (HORN)
PINION_SHAFT_CLEAR_SPLINE = 0.4   # radial (SPLINE): the servo shaft centres the pinion, the roof only catches it
BEARING_BOSS_H = 5.0
EAR_R = 5.5                  # housing screw lugs
EAR_OFFSET = 2.5
CAP_THICK = 4.0
POST_R = 4.6
POST_OFFSET = 3.2
EAR_BOSS_H = 4.0
SLIDE_POD_PIPE_CLEAR_MIN = 3.0   # servo pod wall -> pipe socket wall (no narrow dust trap between them)
COMPACT = True               # pinion as close to the bore as the servo pod allows, servo body under the housing
                             # towards the tip side (needs the window blade; a plain blade puts the pinion past the bore)
# torque estimate (report only): worst case = full vacuum across a closed gate, TPU on plastic
VACUUM_KPA = 20.0            # worst case for picking the servo: a shop vacuum against a closed gate
FRICTION = 0.5               # TPU cord on plastic, a little dust: pessimistic on purpose
SERVO_MARGIN = 1.2           # the servo's stall torque at 5 V must be this many times the worst case
SERVO = 'AUTO'               # 'AUTO' or one of SERVO_MODELS
# model: (stall torque kg*cm at 5 V, servo sweep you can use in deg, case height mm) -- all 40 x 20 mm, 25T spline,
# same ear holes as the DS3218.  The '-270' versions are the 270 deg models of the same servo.  MEASURE YOURS.
SERVO_MODELS = {
    'DS3218': (19.0, 175.0, 38.0),
    'DS3218-270': (19.0, 250.0, 38.0),
    'DS3235': (29.0, 175.0, 38.5),
    'DS3235-270': (29.0, 250.0, 38.5),
}

def make_servo(model):
    torque, sweep, body_h = SERVO_MODELS[model]
    return dict(name=model, torque_kgcm=torque, teeth_limit_deg=sweep - 20.0,
              body_l=DS_BODY_L, body_w=DS_BODY_W, body_h=body_h, ear_span=DS_EAR_SPAN,
              ear_t=DS_EAR_T, ear_below_top=DS_EAR_BELOW_TOP, hole_spacing=DS_HOLE_SPACING,
              hole_dy=(-DS_HOLE_DY / 2, DS_HOLE_DY / 2), shaft_offset=DS_SHAFT_OFFSET, turret_d=DS_TURRET_D,
              turret_h=DS_TURRET_H, spline_r=3.0, spline_h=4.5, horn_face_from_ear=DS_HORN_FACE_FROM_EAR,
              ear_screw_pilot_d=DS_EAR_SCREW_PILOT_D if DS_EAR_INSERT else 2.5, ear_boss_r=DS_EAR_BOSS_R,
              ear_insert=DS_EAR_INSERT, sweep_max_deg=sweep, ear_rib=(DS_EAR_RIB_W, DS_EAR_RIB_H),
              horn_sweep_r=DS_HORN_SWEEP_R, horn_t=DS_HORN_T, horn_boss_r=DS_HORN_BOSS_D / 2, horn_screw_r=DS_HORN_SCREW_R,
              horn_screw_pilot_d=DS_HORN_SCREW_PILOT_D, horn_screw_depth=DS_HUB_LEN + 0.1,
              horn_center_bore_d=DS_HORN_CENTER_BORE_D, hub_len=DS_HUB_LEN, hub_body_d=DS_HUB_BODY_D,
              hub_flange_d=DS_HUB_FLANGE_D, hub_flange_t=DS_HUB_FLANGE_T, hub_socket_depth=DS_HUB_SOCKET_DEPTH,
              tenon_af=DS_TENON_AF)


TRAVEL = FLOW_D + SEAL_OVERLAP + OPEN_CLEARANCE
SEAL_R = FLOW_D / 2 + SEAL_RING_WALL + GASKET_GROOVE_WIDTH / 2      # mean radius of the cord ring


def _auto_teeth(servo):
    n = 12
    while math.degrees(TRAVEL / (n * MODULE / 2.0)) > servo['teeth_limit_deg']:
        n += 2
    return n


def torque_needed(teeth):
    """kg*cm to slide the blade off the cord with VACUUM_KPA across the closed gate."""
    force_n = VACUUM_KPA * 1e3 * math.pi * (SEAL_R / 1000.0) ** 2
    return FRICTION * force_n * (teeth * MODULE / 2.0) / 1000.0 / 9.81 * 100


def pick_servo():
    names = list(SERVO_MODELS) if SERVO.upper() == 'AUTO' else [SERVO.upper()]
    for name in names:
        s = make_servo(name)
        n = TEETH or _auto_teeth(s)
        if SERVO.upper() != 'AUTO' or s['torque_kgcm'] >= SERVO_MARGIN * torque_needed(n):
            return s, n
    raise SystemExit('No servo in SERVO_MODELS can open this gate: %.1f kg*cm x %.1f needed at %g kPa'
                     % (torque_needed(_auto_teeth(make_servo(names[-1]))), SERVO_MARGIN, VACUUM_KPA))


SERVO_CHOICE = SERVO
SERVO, TEETH_N = pick_servo()
DRIVE_CHOICE = DRIVE
if DRIVE.upper() == 'AUTO':
    DRIVE = 'SPLINE' if torque_needed(TEETH_N) <= SPLINE_MAX_KGCM else 'HORN'
HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / ('open_slide' + PIPE_TAG)
FRACTION = {'OPEN': 1.0, 'MID': 0.5, 'CLOSED': 0.0}[POSITION.upper()]


# ====================== helpers ======================
def bx(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))

def cz(r, h, x=0, y=0, z=0):
    return cq.Workplane('XY').center(x, y).circle(r).extrude(h).translate((0, 0, z))

def _outer_wire(sketch):
    return cq.Workplane('XY').placeSketch(sketch).extrude(1.0).faces('<Z').val().outerWire()

def _offset(wire, d):
    """2D offset with rounded corners; d > 0 always grows the outline."""
    if abs(d) < 1e-9:
        return wire
    for sign in (1, -1):
        res = wire.offset2D(sign * d, 'arc')
        if len(res) == 1 and (res[0].BoundingBox().xlen > wire.BoundingBox().xlen) == (d > 0):
            return res[0]
    raise ValueError('2D offset failed for d=%s' % d)

def _prism(wire, z0, h):
    return cq.Workplane('XY').add(wire).toPending().extrude(h).translate((0, 0, z0))

def teardrop(r1, r2, d, origin, z0, h):
    """Convex hull of circle r1 at origin and circle r2 at origin+(d,0), extruded z0..z0+h."""
    ox, oy = origin
    b = math.acos((r1 - r2) / d)
    p1 = (ox + r1 * math.cos(b), oy + r1 * math.sin(b))
    p2 = (ox + d + r2 * math.cos(b), oy + r2 * math.sin(b))
    return (cq.Workplane('XY').moveTo(*p1).lineTo(*p2)
            .threePointArc((ox + d + r2, oy), (p2[0], 2 * oy - p2[1]))
            .lineTo(p1[0], 2 * oy - p1[1])
            .threePointArc((ox - r1, oy), p1).close()
            .extrude(h).translate((0, 0, z0)))

def involute_gear_profile(n=TEETH_N, m=MODULE, backlash=PINION_BACKLASH, phase=math.pi / 2):
    """2D outline of an involute spur gear, one tooth centred on `phase`."""
    rp = n * m / 2.0
    rb = rp * math.cos(math.radians(PRESSURE_ANGLE_DEG))
    ro = rp + m
    rr = rp - 1.25 * m
    def inv(r):
        if r <= rb:
            return 0.0
        t = math.sqrt((r / rb) ** 2 - 1.0)
        return t - math.atan(t)
    half_pitch_angle = math.pi / (2 * n) + inv(rp) - backlash / (2 * rp)
    def half_angle(r):
        return half_pitch_angle - inv(max(r, rb))
    r0 = max(rr, rb)
    radials = [rr] + ([rb] if rb > rr else []) + [r0 + (ro - r0) * q / 10 for q in range(1, 11)]
    pts = []
    for k in range(n):
        mid = phase + k * 2 * math.pi / n
        for r in radials:
            ang = mid - half_angle(r)
            pts.append((r * math.cos(ang), r * math.sin(ang)))
        for q in range(1, 4):
            ang = mid - half_angle(ro) + 2 * half_angle(ro) * q / 3
            pts.append((ro * math.cos(ang), ro * math.sin(ang)))
        for r in reversed(radials[:-1]):
            ang = mid + half_angle(r)
            pts.append((r * math.cos(ang), r * math.sin(ang)))
        for q in range(1, 4):
            ang = mid + half_angle(rr) + (2 * math.pi / n - 2 * half_angle(rr)) * q / 4
            pts.append((rr * math.cos(ang), rr * math.sin(ang)))
    return pts

def rack_tooth_polygon(xc, pitch_y, embed=0.6):
    """Standard rack tooth pointing to -Y; the root is embedded `embed` into the blade."""
    m = MODULE
    tangent = math.tan(math.radians(PRESSURE_ANGLE_DEG))
    half_pitch = (math.pi * m / 2 - RACK_BACKLASH) / 2
    y_root = pitch_y + 1.25 * m
    y_tip = pitch_y - m
    root_half = half_pitch + 1.25 * m * tangent
    tip_half = half_pitch - m * tangent
    assert tip_half > 0.45 and root_half < math.pi * m / 2
    return [(xc - root_half, y_root + embed), (xc + root_half, y_root + embed),
            (xc + root_half, y_root), (xc + tip_half, y_tip),
            (xc - tip_half, y_tip), (xc - root_half, y_root)]

def servo_ref(s):
    """Reference servo.  Output shaft = +Z through the origin, case top at z=0, long axis = +X."""
    so, L, W, H = s['shaft_offset'], s['body_l'], s['body_w'], s['body_h']
    ee = (s['ear_span'] - L) / 2
    b = bx(-so, L - so, -W / 2, W / 2, -H, 0)
    b = b.union(bx(-so - ee, L - so + ee, -W / 2, W / 2, -s['ear_below_top'] - s['ear_t'], -s['ear_below_top']))
    if s.get('ear_rib'):          # rib on the shaft side of each ear, between its holes
        rw, rh = s['ear_rib']
        for xa, xb in ((-so - ee, -so + 0.01), (L - so - 0.01, L - so + ee)):
            b = b.union(bx(xa, xb, -rw / 2, rw / 2, -s['ear_below_top'] - 0.01, -s['ear_below_top'] + rh))
    b = b.union(cz(s['turret_d'] / 2, s['turret_h']))
    return b.union(cz(s['spline_r'], s['spline_h'], z=s['turret_h'] - 0.1))

def horn_ref(s):
    zf = s['horn_face_from_ear'] - s['ear_below_top']
    z0 = s['turret_h'] + 0.4
    return (cz(s['horn_sweep_r'], s['horn_t'], z=zf - s['horn_t'])
            .union(cz(s['horn_boss_r'], zf - s['horn_t'] - z0 + 0.05, z=z0)))

def horn_hub(s):
    """Square socket (z=0, towards the pinion) -> flange for the horn (z=hub_len).  Print flange down."""
    L, ft = s['hub_len'], s['hub_flange_t']
    hub = cz(s['hub_body_d'] / 2, L).union(cz(s['hub_flange_d'] / 2, ft, z=L - ft))
    h = (s['tenon_af'] + TENON_CLEAR) / 2
    hub = hub.cut(bx(-h, h, -h, h, -0.1, s['hub_socket_depth']))
    hub = hub.cut(cz(s['horn_center_bore_d'] / 2, L + 0.2, z=-0.1))
    for i in range(DS_HORN_SCREWS):            # on the flats of the square socket, not its corners
        a = math.radians(i * 360.0 / DS_HORN_SCREWS)
        hub = hub.cut(cz(s['horn_screw_pilot_d'] / 2, s['horn_screw_depth'] + 0.1, x=s['horn_screw_r'] * math.cos(a),
                         y=s['horn_screw_r'] * math.sin(a), z=L - s['horn_screw_depth']))
    wall = s['horn_screw_r'] - s['horn_screw_pilot_d'] / 2 - h
    assert wall >= 1.5, 'horn screw holes only %.1f mm from the tenon socket' % wall
    return hub


# ====================== the gate ======================
def open_slide_gate():
    """Pipe axis = Z, bore centre at the origin.  The blade slides along +X to open and leaves the housing at
    x = x_end.  Layers: base (z < -gap) / frame (-gap..gap) / roof (z > gap, pinion bearing + servo pod)."""
    s = SERVO
    gap = (BLADE_THICK + SLOT_Z_CLEARANCE) / 2.0
    bore = FLOW_D / 2.0
    socket_r = (PIPE_OD + SOCKET_DIAMETER_CLEARANCE) / 2.0
    nozzle_r = socket_r + NOZZLE_WALL
    travel = TRAVEL
    rp = TEETH_N * MODULE / 2.0
    ro = rp + MODULE
    pitch = math.pi * MODULE
    sweep = math.degrees(travel / rp)
    assert sweep <= s['sweep_max_deg'], 'pinion too small: %.0f deg of servo needed' % sweep
    ring_in = bore + SEAL_RING_WALL                     # cord groove, inner and outer radius
    ring_out = ring_in + GASKET_GROOVE_WIDTH
    assert ring_out + 1.5 <= bore + SEAL_OVERLAP, 'SEAL_OVERLAP too small to cover the cord ring'

    # ---- servo pod: round chamber around the pinion axis + tail under the far servo ear.  The servo body points
    # to the tip side (-X), under the housing
    assert DRIVE in ('SPLINE', 'HORN', 'HUB'), 'DRIVE must be SPLINE, HORN, HUB or AUTO'
    spline, hubmode, direct = DRIVE == 'SPLINE', DRIVE == 'HUB', DRIVE == 'HORN'
    shaft_d = PINION_SHAFT_D
    if direct:                    # thick enough for the horn screws
        shaft_d = max(PINION_SHAFT_D, math.ceil(2 * (s['horn_screw_r'] + s['horn_screw_pilot_d'] / 2 + HORN_SHAFT_WALL)))
    sd = -1.0                                           # direction of the servo body from its shaft
    f = SERVO_FIT
    ebr, dys = s['ear_boss_r'], s['hole_dy']
    dy_max = max(abs(v) for v in dys)
    u_mid = s['body_l'] / 2 - s['shaft_offset']
    u_near, u_far = u_mid - s['hole_spacing'] / 2, u_mid + s['hole_spacing'] / 2
    r1i = max((s['turret_d'] / 2 if spline else s['horn_sweep_r']) + 1.0, math.hypot(u_near, dy_max) + ebr + 0.3)
    r1 = r1i + POD_WALL
    r2i = max(7.6, s['body_w'] / 2 + f + 0.6, dy_max + ebr + 0.3)
    d2 = max(u_far - math.sqrt((r2i - ebr - 0.5) ** 2 - dy_max ** 2),
             s['body_l'] - s['shaft_offset'] + f - math.sqrt(r2i ** 2 - (s['body_w'] / 2 + f) ** 2))
    r2 = r2i + POD_WALL

    def post_list(gx, gy):        # cap screw posts round the servo: exit side, below, both sides of the tail.  The
        # pinion axis lies well inside them, so pressing the spline home cannot tip the cap
        return [(gx + r1 + POST_OFFSET, gy), (gx, gy - r1 - POST_OFFSET), (gx + sd * d2, gy - r2 - POST_OFFSET),
                (gx + sd * d2, gy + r2 + POST_OFFSET)]

    def pod_clear_at(gx, gy):
        d = [math.hypot(gx, gy) - r1, math.hypot(gx + sd * d2, gy) - r2]
        return min(d + [math.hypot(px, py) - POST_R for px, py in post_list(gx, gy)]) - nozzle_r

    # ---- blade in CLOSED pose; rack on the -Y edge
    bx0 = -(bore + SEAL_OVERLAP)
    by = bore + SEAL_OVERLAP                            # plain edge (+Y)
    by_r = by + RACK_SIDE_EXTRA                         # rack edge (-Y)
    rack_pitch_y = -by_r - 1.25 * MODULE
    tip_y = rack_pitch_y - MODULE
    gear_y = rack_pitch_y - rp
    pocket_r = ro + PINION_POCKET_CLEARANCE
    tab_x0 = bx0 + STOP_TAB_FROM_TIP                    # end-stop tab on the blade, pocket in the straight rail
    tab_h = BLADE_THICK / 2 - 0.2 if STOP_TAB_HALF else None  # tab height (upper half of the blade only)
    stop_end = tab_x0 + STOP_TAB_L + travel + STOP_CLEAR
    win_r = bore + WINDOW_CLEAR                         # window, centred at x = -travel when CLOSED
    bxa_w = -travel - win_r - SEAL_OVERLAP - BLADE_TIP_EXTRA   # blade end on the tip side, window blade

    root_half = (math.pi * MODULE / 2 - RACK_BACKLASH) / 2 + 1.25 * MODULE * math.tan(math.radians(PRESSURE_ANGLE_DEG))
    cx0 = bx0 - END_POCKET
    cy0, cy1 = tip_y - BLADE_SIDE_CLEARANCE, by + BLADE_SIDE_CLEARANCE
    eo = RIM_WIDTH + EAR_OFFSET
    k = (CAVITY_CORNER_R + eo) / math.sqrt(2) - CAVITY_CORNER_R
    tip_lug = (cx0 - k, cy0 - k)                        # housing screw at the tip end of the rack side

    def posts_ok(gx):             # pod clear of the pipe socket, cap screws clear of the housing screw heads
        far = min(math.hypot(px - tip_lug[0], py - tip_lug[1]) for px, py in post_list(gx, gear_y))
        return pod_clear_at(gx, gear_y) >= SLIDE_POD_PIPE_CLEAR_MIN and far >= POST_R + M3_HEAD_D / 2 + 2.0

    def blade_end(gx, x_end):     # +X end of the blade when CLOSED
        if BLADE_TAIL_OUT is None:  # just past the rack and the bore cover
            return max(bore + SEAL_OVERLAP, gx + RACK_END_MARGIN + root_half + BLADE_CORNER_R + 0.5)
        return x_end + BLADE_TAIL_OUT

    def housing_end(gx):          # the housing ends here (blade exit): past the stop pocket and the pinion pocket
        return max(stop_end + 3.0, gx + pocket_r + RIM_WIDTH, nozzle_r + 2.0)

    gx_plain = bx0 + travel + RACK_END_MARGIN           # plain blade: the rack must end behind the tip -> past the bore
    gear_x = gx_plain
    if COMPACT and BLADE_WINDOW:                        # window blade: the rack can run beside the window
        gx = 0.0
        while not posts_ok(gx):
            gx += 0.5
        gear_x = min(gx, gx_plain)
    x_end = housing_end(gear_x)
    bx1 = blade_end(gear_x, x_end)
    window = BLADE_WINDOW is True or (BLADE_WINDOW == 'AUTO' and bx1 - bxa_w <= BED_SIZE - 2.0)
    if not window and gear_x < gx_plain:
        gear_x = gx_plain
        x_end = housing_end(gear_x)
        bx1 = blade_end(gear_x, x_end)
    bxa = bxa_w if window else bx0
    compact = gear_x < gx_plain - 0.01
    # ---- slot in the frame = blade channel (open past x_end) + pinion pocket
    cx1 = x_end + 20.0
    cav_sk = (cq.Sketch().push([((cx0 + cx1) / 2, (cy0 + cy1) / 2)]).rect(cx1 - cx0, cy1 - cy0)
              .reset().vertices().fillet(CAVITY_CORNER_R).reset()
              .push([(gear_x, gear_y)]).circle(pocket_r).clean())
    cav = _offset(_offset(_outer_wire(cav_sk), RAIL_END_R), -RAIL_END_R)
    outline = _offset(cav, RIM_WIDTH)
    keep = bx(cx0 - RIM_WIDTH - 50, x_end, -500, 500, -500, 500)      # clip everything at the exit
    def plate(z0, h):
        return _prism(outline, z0, h).intersect(keep)
    assert nozzle_r <= min(-(cx0 - RIM_WIDTH), cy1 + RIM_WIDTH, -(cy0 - RIM_WIDTH), x_end), 'nozzle overhangs the plates'

    z_b0 = -gap - PLATE_THICK
    z_r1 = gap + PLATE_THICK
    base = plate(z_b0, PLATE_THICK)
    frame = plate(-gap, 2 * gap).cut(_prism(cav, -gap - 0.1, 2 * gap + 0.2))
    roof = plate(gap, PLATE_THICK)

    # ---- housing screws: lugs outside the rails
    x_free = gear_x - pocket_r                          # -Y rail runs from the tip to the pinion pocket
    screws_xy = [(cx0 - k, cy1 + k), (cx0 - k, cy0 - k),
                 ((cx0 + x_end) / 2, cy1 + eo), (x_end - EAR_R - 0.5, cy1 + eo)]
    if x_free - cx0 >= 40.0:                            # long rail between the tip and the pinion: one more
        screws_xy.append(((cx0 + x_free) / 2, cy0 - eo))
    stop_screw = None
    if STOP.upper() == 'SCREW':  # closed-side end stop: a housing screw through the tab pocket, just behind the tab
        stop_screw = (bx0 + STOP_TAB_FROM_TIP - STOP_CLEAR - 1.5, by + 2.4)
        assert by + 2.4 - M3_HOLE_D / 2 >= cy1 + 0.4, 'stop screw hole cuts into the blade channel'
        assert by + STOP_TAB_H >= by + 2.4 - 1.5 + 1.5, 'tab too low to catch the stop screw'
        screws_xy.remove((cx0 - k, cy1 + k))           # it takes over from the corner screw beside it
        screws_xy.append(stop_screw)
    for ang in (225.0, 315.0):
        a = math.radians(ang)
        screws_xy.append((gear_x + (pocket_r + eo) * math.cos(a), gear_y + (pocket_r + eo) * math.sin(a)))
    base_ear_t = M3_INSERT_DEPTH + 2.5
    for ex, ey in screws_xy:
        base = base.union(cz(EAR_R, base_ear_t, ex, ey, -gap - base_ear_t))
        frame = frame.union(cz(EAR_R, 2 * gap, ex, ey, -gap))
        roof = roof.union(cz(EAR_R, PLATE_THICK, ex, ey, gap))
    frame = frame.cut(_prism(cav, -gap - 0.1, 2 * gap + 0.2))   # the stop screw lug must not reach into the slot
    rail_band = None
    if STRAIGHT_RAIL_SOLID:       # fill the straight rail out to the outer edge of its lugs, end to end
        yb_out = cy1 + eo + EAR_R
        xa, xb = cx0 - RIM_WIDTH, x_end
        frame = frame.union(bx(xa, xb, cy1 + RIM_WIDTH - 0.5, yb_out, -gap, gap))
        if STRAIGHT_RAIL_RIB > 0:  # beside the roof: keep clear of the roof plate and of its screw lugs
            rib = bx(xa, xb, cy1 + RIM_WIDTH + 0.4, yb_out, gap - 0.01, gap + STRAIGHT_RAIL_RIB)
            for ex, ey in screws_xy:
                rib = rib.cut(cz(EAR_R + 0.4, STRAIGHT_RAIL_RIB + 0.2, ex, ey, gap - 0.1))
            frame = frame.union(rib)
        rail_band = (xa, xb, yb_out)

    # ---- pipe sockets
    base = base.union(cz(nozzle_r, SOCKET_DEPTH, z=z_b0 - SOCKET_DEPTH))
    roof = roof.union(cz(nozzle_r, SOCKET_DEPTH, z=z_r1))

    # ---- drive stack above the roof
    z_bb = z_r1 + BEARING_BOSS_H
    if spline:
        z_pt = z_bb + SPLINE_SHAFT_ABOVE                          # pinion shaft end
        z_ear = z_pt + SPLINE_SOCKET_GAP + s['turret_h'] + s['ear_below_top']
        sock_depth = s['spline_h'] - SPLINE_SOCKET_GAP + SPLINE_TIP_CLEAR
        assert sock_depth + 1.0 <= z_pt - z_r1 + PLATE_THICK, 'pinion shaft too short for the spline socket'
        assert (PINION_SHAFT_D - SPLINE_BORE_D) / 2 >= 2.5, 'pinion shaft wall around the spline socket too thin'
    elif direct:
        z_pt = z_bb + 0.5                                         # pinion shaft end = outer face of the horn
        z_ear = z_pt + s['horn_face_from_ear']
        assert z_pt - HORN_SCREW_DEPTH >= -BLADE_THICK / 2 + 1.0, 'pinion too short for the horn screw holes'
    else:
        z_hb = z_bb + HUB_END_GAP
        z_ht = z_hb + s['hub_len']
        z_ear = z_ht + s['horn_face_from_ear']
        z_tb = z_bb + 0.5
        z_tt = z_hb + s['hub_socket_depth'] - HUB_END_GAP
    z_cap0 = z_ear - CAP_THICK

    # ---- servo pod on the roof
    g = (gear_x, gear_y)

    def drop(ra, rb, z0, h):
        t = teardrop(ra, rb, d2, g, z0, h)
        return t.mirror('YZ', (gear_x, 0, 0)) if sd < 0 else t
    pod_h = z_cap0 - z_r1
    pod = drop(r1, r2, z_r1, pod_h)
    post_xy = post_list(gear_x, gear_y)
    for px, py in post_xy:
        pod = pod.union(cz(POST_R, pod_h, px, py, z_r1))
    pod = pod.cut(drop(r1i, r2i, z_r1 - 0.1, pod_h + 0.2))
    pod = pod.union(drop(r1, r2, gap, PLATE_THICK + 0.01))     # its own floor, on the bed
    for px, py in post_xy:
        pod = pod.union(cz(POST_R, PLATE_THICK + 0.01, px, py, gap))
    roof = roof.union(pod)
    roof = roof.union(cz(shaft_d / 2 + 3.5, BEARING_BOSS_H + 0.01, gear_x, gear_y, z_r1 - 0.01))
    pod_clear = pod_clear_at(gear_x, gear_y)
    assert pod_clear >= SLIDE_POD_PIPE_CLEAR_MIN, 'servo pod only %.1f mm from the pipe socket' % pod_clear

    # ---- cap = servo mounting plate
    cap = drop(r1, r2, z_cap0, CAP_THICK)
    for px, py in post_xy:
        cap = cap.union(cz(POST_R, CAP_THICK, px, py, z_cap0))
    for u in (u_near, u_far):
        for dy in dys:
            cap = cap.union(cz(ebr, EAR_BOSS_H + 0.01, gear_x + sd * u, gear_y + dy, z_cap0 - EAR_BOSS_H))

    # ================= all cuts AFTER all unions =================
    base = base.cut(cz(bore, PLATE_THICK + 0.2, z=z_b0 - 0.1))
    base = base.cut(cz(socket_r, SOCKET_DEPTH + 0.1, z=z_b0 - SOCKET_DEPTH - 0.1))
    roof = roof.cut(cz(bore, PLATE_THICK + 0.2, z=gap - 0.1))
    roof = roof.cut(cz(socket_r, SOCKET_DEPTH + 0.1, z=z_r1))
    shaft_clear = PINION_SHAFT_CLEAR_SPLINE if spline else PINION_SHAFT_CLEAR
    roof = roof.cut(cz(shaft_d / 2 + shaft_clear, z_bb - gap + 0.2, gear_x, gear_y, gap - 0.1))
    if direct:                    # screwdriver to the horn's centre screw, through the base and the pinion
        base = base.cut(cz(HORN_CENTER_HOLE_D / 2 + 0.25, PLATE_THICK + 20, gear_x, gear_y, -gap - PLATE_THICK - 19))
    for px, py in post_xy:
        roof = roof.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, px, py, z_cap0 - M3_INSERT_DEPTH))
        cap = cap.cut(cz(M3_HOLE_D / 2, CAP_THICK + 0.2, px, py, z_cap0 - 0.1))
    for ex, ey in screws_xy:
        roof = roof.cut(cz(M3_HOLE_D / 2, PLATE_THICK + 0.2, ex, ey, gap - 0.1))
        frame = frame.cut(cz(M3_HOLE_D / 2, 2 * gap + 0.2, ex, ey, -gap - 0.1))
        base = base.cut(cz(M3_HOLE_D / 2, base_ear_t + 0.2, ex, ey, -gap - base_ear_t - 0.1))
        base = base.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, ex, ey, -gap - base_ear_t - 0.1))
    wx_a, wx_b = gear_x - sd * (s['shaft_offset'] + f), gear_x + sd * (s['body_l'] - s['shaft_offset'] + f)
    cap = cap.cut(bx(min(wx_a, wx_b), max(wx_a, wx_b),
                     gear_y - s['body_w'] / 2 - f, gear_y + s['body_w'] / 2 + f,
                     z_cap0 - EAR_BOSS_H - 0.1, z_ear + 0.1))
    if s.get('ear_rib'):          # grooves for the ear ribs
        rw, rh = s['ear_rib']
        ee = (s['ear_span'] - s['body_l']) / 2
        for ua, ub in ((-s['shaft_offset'] - ee - 0.6, -s['shaft_offset'] + 0.5),
                       (s['body_l'] - s['shaft_offset'] - 0.5, s['body_l'] - s['shaft_offset'] + ee + 0.6)):
            xa, xb = gear_x + sd * ua, gear_x + sd * ub
            cap = cap.cut(bx(min(xa, xb), max(xa, xb), gear_y - rw / 2 - 0.35, gear_y + rw / 2 + 0.35,
                             z_ear - rh - 0.4, z_ear + 0.1))
    for u in (u_near, u_far):
        for dy in dys:
            cap = cap.cut(cz(s['ear_screw_pilot_d'] / 2, CAP_THICK + EAR_BOSS_H + 0.2,
                             gear_x + sd * u, gear_y + dy, z_cap0 - EAR_BOSS_H - 0.1))
            if s.get('ear_insert'):
                cap = cap.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, gear_x + sd * u, gear_y + dy,
                                 z_ear - M3_INSERT_DEPTH))
    # tip vents: channels in the inner faces of base and roof, from the slot end under the frame to the outside
    tip_open = TIP_END.upper() == 'OPEN'
    # end-stop pocket for the blade tab, in the straight rail
    pocket_x0 = cx0 - RIM_WIDTH - 1.0 if stop_screw else tab_x0 - STOP_CLEAR   # SCREW: open to the tip end
    frame = frame.cut(bx(pocket_x0, tab_x0 + STOP_TAB_L + travel + STOP_CLEAR,
                         cy1 - 0.1, by + STOP_TAB_H + 0.4,
                         (BLADE_THICK / 2 - tab_h - 0.3) if STOP_TAB_HALF else -gap - 0.1, gap + 0.1))
    assert by + STOP_TAB_H + 0.4 <= cy1 + RIM_WIDTH - 2.0, 'stop pocket leaves less than 2 mm of rail'
    assert tab_x0 + STOP_TAB_L + travel + STOP_CLEAR <= x_end - 3.0, 'stop pocket runs out of the rail'
    if tip_open:                                         # no end wall: the slot runs out past the tip as well
        frame = frame.cut(bx(cx0 - RIM_WIDTH - 1.0, cx0 + CAVITY_CORNER_R + 0.1, cy0, cy1, -gap - 0.1, gap + 0.1))
    vent_ys = [] if tip_open else [cy0 + (cy1 - cy0) * (i + 1) / (TIP_VENTS + 1) for i in range(TIP_VENTS)]
    vx0, vx1 = cx0 - RIM_WIDTH - 1.0, min(cx0 + 1.0, bx0 - 0.3)
    for vy in vent_ys:
        base = base.cut(bx(vx0, vx1, vy - TIP_VENT_W / 2, vy + TIP_VENT_W / 2, -gap - TIP_VENT_DEPTH, -gap + 0.1))
        roof = roof.cut(bx(vx0, vx1, vy - TIP_VENT_W / 2, vy + TIP_VENT_W / 2, gap - 0.1, gap + TIP_VENT_DEPTH))
    # cord rings around the bore, in both inner faces
    def annulus(r_in, r_out, z0, h):
        return cz(r_out, h, z=z0).cut(cz(r_in, h + 0.2, z=z0 - 0.1))
    base = base.cut(annulus(ring_in, ring_out, -gap - GASKET_GROOVE_DEPTH, GASKET_GROOVE_DEPTH + 0.05))
    roof = roof.cut(annulus(ring_in, ring_out, gap - 0.05, GASKET_GROOVE_DEPTH + 0.05))
    c_in = ring_in + (GASKET_GROOVE_WIDTH - TPU_FILAMENT_DIAMETER) / 2
    c_out = c_in + TPU_FILAMENT_DIAMETER
    proud = TPU_FILAMENT_DIAMETER - GASKET_GROOVE_DEPTH
    gasket_base = annulus(c_in, c_out, -gap - GASKET_GROOVE_DEPTH, TPU_FILAMENT_DIAMETER)
    gasket_roof = annulus(c_in, c_out, gap + GASKET_GROOVE_DEPTH - TPU_FILAMENT_DIAMETER, TPU_FILAMENT_DIAMETER)

    # ---- blade with rack (closed pose).  Teeth only where the pinion meets them over the stroke
    rack_lo, rack_hi = gear_x - travel - RACK_END_MARGIN, gear_x + RACK_END_MARGIN
    rack_centers = [gear_x + (j + 0.5) * pitch for j in range(-120, 120)]       # a rack GAP on the pinion at CLOSED
    rack_centers = [x for x in rack_centers if rack_lo <= x <= rack_hi
                    and bxa + BLADE_CORNER_R + root_half <= x <= bx1 - BLADE_CORNER_R - root_half]
    assert min(rack_centers) < gear_x - travel and max(rack_centers) > gear_x, 'rack too short'

    def blade_shape(z0, h, chamfer=0.0, tab_h=None):
        b = (cq.Workplane('XY').sketch().push([((bxa + bx1) / 2, (by - by_r) / 2)]).rect(bx1 - bxa, by + by_r)
             .reset().vertices().fillet(BLADE_CORNER_R).finalize().extrude(h).translate((0, 0, z0)))
        if chamfer and not window:
            b = b.faces('<X').edges('|Y').chamfer(chamfer)
        if window:                                       # the window; its edges cross the cords, so chamfered
            w = cz(win_r, h + 0.2, -travel, 0, z0 - 0.1)
            if chamfer:
                for zc, r0, r1 in ((z0 - 0.01, win_r + chamfer, win_r), (z0 + h + 0.01, win_r + chamfer, win_r)):
                    sgn = 1 if zc < z0 + h / 2 else -1
                    cone = cq.Solid.makeCone(r0, r1, chamfer, cq.Vector(-travel, 0, zc), cq.Vector(0, 0, sgn))
                    w = w.union(cq.Workplane('XY').add(cone))
            b = b.cut(w)
        for x in rack_centers:
            b = b.union(cq.Workplane('XY').polyline(rack_tooth_polygon(x, rack_pitch_y)).close()
                        .extrude(h).translate((0, 0, z0)))
        t0 = bx0 + STOP_TAB_FROM_TIP                     # end-stop tab on the plain edge
        b = b.union(cq.Workplane('XY').polyline([(t0, by - 0.5), (t0 + STOP_TAB_L, by - 0.5),
                                                  (t0 + STOP_TAB_L - 0.3, by + STOP_TAB_H),
                                                  (t0 + 0.3, by + STOP_TAB_H)]).close()
                    .extrude(tab_h or h).translate((0, 0, z0 + h - (tab_h or h))))
        return b
    blade = blade_shape(-BLADE_THICK / 2, BLADE_THICK, BLADE_TIP_CHAMFER, tab_h)
    blade_tall = blade_shape(-5.0, 10.0)                 # the blade outline, for the seal check

    # ---- position marks (two-colour blade): one shows just outside the housing only when CLOSED (tip side), the
    # other only when OPEN (exit side).  Inlays on both faces, kept off the cord rings
    marks, mark_parts = None, {}
    if MARKS:
        def edges(o):
            b = o.intersect(bx(-500, 500, -0.5, 0.5, -100, 100)).val().BoundingBox()
            return b.xmin, b.xmax
        hb = [edges(base), edges(roof)]
        edge_tip, edge_exit = min(e[0] for e in hb), max(e[1] for e in hb)

        def inlay(xa, xb):
            t = BLADE_THICK / 2
            return (bx(xa, xb, -by_r, by, -t - 0.01, -t + MARK_DEPTH)
                    .union(bx(xa, xb, -by_r, by, t - MARK_DEPTH, t + 0.01)))
        rings = cz(ring_out + 1.0, 20.0, z=-10.0)        # closed pose: blade-local = world
        for key, (xa, xb) in (('closed', (edge_tip - MARK_GAP - MARK_W, edge_tip - MARK_GAP)),
                              ('open', (edge_exit + MARK_GAP - travel, edge_exit + MARK_GAP + MARK_W - travel))):
            m_ = inlay(xa, xb).cut(rings).intersect(blade)
            if m_.solids().size() and m_.val().Volume() > 1.0:
                mark_parts[key] = m_
            else:
                print('NOTE: no blade material for the %s mark (plain blade?) -- left out' % key)
        if mark_parts:
            marks = None
            for m_ in mark_parts.values():
                marks = m_ if marks is None else marks.union(m_)
        mark_edges = (edge_tip, edge_exit)

    # ---- pinion: gear + shaft through the roof + square tenon
    pinion = (cq.Workplane('XY').polyline(involute_gear_profile()).close()
              .extrude(BLADE_THICK).translate((0, 0, -BLADE_THICK / 2)))
    if spline:
        pinion = pinion.union(cz(PINION_SHAFT_D / 2, z_pt - BLADE_THICK / 2 + 0.1, z=BLADE_THICK / 2 - 0.1))
        pinion = pinion.cut(cz(SPLINE_BORE_D / 2, sock_depth + 0.1, z=z_pt - sock_depth))
        lead = cq.Workplane('XY').add(cq.Solid.makeCone(SPLINE_BORE_D / 2, SPLINE_BORE_D / 2 + 0.5, 0.5))
        pinion = pinion.cut(lead.translate((0, 0, z_pt - 0.5)))          # lead-in for the spline
    elif direct:                  # thick shaft, the horn is screwed onto its end
        pinion = pinion.union(cz(shaft_d / 2, z_pt - BLADE_THICK / 2 + 0.1, z=BLADE_THICK / 2 - 0.1))
        for i in range(DS_HORN_SCREWS):
            a = math.radians(45.0 + i * 360.0 / DS_HORN_SCREWS)
            pinion = pinion.cut(cz(s['horn_screw_pilot_d'] / 2, HORN_SCREW_DEPTH + 0.1, s['horn_screw_r'] * math.cos(a),
                                   s['horn_screw_r'] * math.sin(a), z_pt - HORN_SCREW_DEPTH))
        pinion = pinion.cut(cz(s['horn_center_bore_d'] / 2, 2.0 + 0.1, z=z_pt - 2.0))   # relief under the horn centre
        pinion = pinion.cut(cz(HORN_CENTER_HOLE_D / 2, z_pt + BLADE_THICK + 1, z=-BLADE_THICK / 2 - 0.5))  # centre screw
    else:
        af = s['tenon_af']
        assert af * math.sqrt(2) <= PINION_SHAFT_D + 1e-6, 'pinion shaft too thin for the square tenon'
        pinion = pinion.union(cz(PINION_SHAFT_D / 2, z_tb - BLADE_THICK / 2 + 0.1, z=BLADE_THICK / 2 - 0.1))
        pinion = pinion.union(bx(-af / 2, af / 2, -af / 2, af / 2, z_tb - 0.1, z_tt))

    # ---- reference servo (shaft down) and horn.  SPLINE: the reference spline is drawn just inside the socket
    # (in reality its teeth cut 0.1-0.2 mm into the print)
    z_ct = z_ear - s['ear_below_top']
    s_ref = dict(s, spline_r=SPLINE_BORE_D / 2 - 0.05) if spline else s
    flip = (0, 1, 0) if sd < 0 else (1, 0, 0)            # shaft down; body towards -X (about Y) or +X (about X)
    servo = servo_ref(s_ref).rotate((0, 0, 0), flip, 180).translate((gear_x, gear_y, z_ct))
    horn = None if spline else horn_ref(s).rotate((0, 0, 0), flip, 180).translate((gear_x, gear_y, z_ct))
    hub0 = horn_hub(s) if hubmode else None

    def pose(frac):
        theta = math.degrees(frac * travel / rp)
        mv = {'blade': blade.translate((frac * travel, 0, 0)),
              'pinion': pinion.rotate((0, 0, 0), (0, 0, 1), -theta).translate((gear_x, gear_y, 0))}
        if hubmode:
            mv['hub'] = hub0.rotate((0, 0, 0), (0, 0, 1), -theta).translate((gear_x, gear_y, z_hb))
        return mv

    printables = {'open_slide_base': base, 'open_slide_frame': frame, 'open_slide_roof': roof,
                  'open_slide_blade': blade, 'open_slide_pinion': pinion, 'open_slide_servo_cap': cap}
    if marks is not None:         # two-colour version of the blade: load both files as ONE object with two parts
        printables['open_slide_blade_black'] = blade.cut(marks)
        printables['open_slide_blade_marks'] = marks
    print_map = {'base': 'open_slide_base', 'frame': 'open_slide_frame', 'roof': 'open_slide_roof',
                 'blade': 'open_slide_blade', 'pinion': 'open_slide_pinion', 'cap': 'open_slide_servo_cap',
                 'marks': 'open_slide_blade_marks'}
    if tip_open:                     # two rails: the straight one and the one around the pinion
        rails = sorted(frame.solids().vals(), key=lambda v: -v.Center().y)
        assert len(rails) == 2, 'frame should be two rails, got %d pieces' % len(rails)
        del printables['open_slide_frame']
        printables = {'open_slide_base': base, 'open_slide_frame_straight': cq.Workplane('XY').add(rails[0]),
                      'open_slide_frame_pinion': cq.Workplane('XY').add(rails[1]), **{k: v for k, v in printables.items()
                                                                                     if k != 'open_slide_base'}}
        print_map['frame'] = 'open_slide_frame_straight'
    if spline:     # test coupon: one socket per size, the number of notches beside a hole = its place in the list
        n = len(SPLINE_TEST_BORES)
        pitch_t = PINION_SHAFT_D + 2.0
        t = cq.Workplane('XY').box(n * pitch_t + 4, PINION_SHAFT_D + 6, sock_depth + 1.5).translate(
            ((n - 1) * pitch_t / 2, 0, (sock_depth + 1.5) / 2))
        for i, d in enumerate(SPLINE_TEST_BORES):
            t = t.cut(cz(d / 2, sock_depth + 0.1, x=i * pitch_t, z=1.5))
            for j in range(i + 1):
                t = t.cut(bx(i * pitch_t - 3.6 + 1.6 * j, i * pitch_t - 2.6 + 1.6 * j,
                             PINION_SHAFT_D / 2 + 3 - 1.5, PINION_SHAFT_D / 2 + 3.1, 1.5, sock_depth + 1.6))
        printables['open_slide_spline_fit_test'] = t
    elif hubmode:
        printables['open_slide_horn_hub'] = hub0
        print_map['hub'] = 'open_slide_horn_hub'
    scene = {'base': base, 'gasket_base': gasket_base, 'frame': frame, **pose(FRACTION),
             'gasket_roof': gasket_roof, 'roof': roof, 'cap': cap, 'servo': servo}
    if horn is not None:
        scene['horn'] = horn
    if marks is not None:
        scene['marks'] = marks.translate((FRACTION * travel, 0, 0))
    screws = [{'name': '%s M3x16 @(%.0f,%.0f)' % ('end-stop' if (ex, ey) == stop_screw else 'housing', ex, ey),
               'head': (ex, ey, z_r1), 'axis': (0, 0, -1), 'len': 16.0} for ex, ey in screws_xy]
    screws += [{'name': 'cap M3x8 @(%.0f,%.0f)' % (px, py), 'head': (px, py, z_ear), 'axis': (0, 0, -1), 'len': 8.0}
               for px, py in post_xy]
    # leak while OPEN: vents + the slot around the blade at the exit, as a fraction of the bore area
    vent_area = (cy1 - cy0) * 2 * gap if tip_open else len(vent_ys) * TIP_VENT_W * 2 * TIP_VENT_DEPTH
    if window:                       # open: the slot ends lead to the bore only past the cord rings, and the
        play = gap - BLADE_THICK / 2 - (TPU_FILAMENT_DIAMETER - GASKET_GROOVE_DEPTH)   # blade floats (vacuum on
        vent_area = 2 * 2 * math.pi * (ring_in + GASKET_GROOVE_WIDTH / 2) * play    # both faces): both rings leak
    slab = bx(x_end - 0.5, x_end + 0.5, -500, 500, -gap, gap)
    blade_sec = pose(1.0)['blade'].intersect(slab).val().Volume() / 1.0
    exit_area = 0.0 if window else (cy1 - cy0) * 2 * gap - blade_sec
    seal_r = (c_in + c_out) / 2
    force_n = VACUUM_KPA * 1e3 * math.pi * (seal_r / 1000.0) ** 2
    torque_kgcm = FRICTION * force_n * rp / 1000.0 / 9.81 * 100
    meta = {'pose': pose, 'screws': screws, 'travel': travel, 'servo_sweep_deg': sweep, 'gap': gap,
            'pinion_center': g, 'pod_to_pipe_socket_mm': pod_clear, 'rack_teeth': len(rack_centers),
            'nozzle_r': nozzle_r, 'servo': s['name'], 'head_r': M3_HEAD_D / 2, 'pipe_z': (z_b0 - SOCKET_DEPTH, z_r1),
            'print_map': print_map, 'x_end': x_end, 'posts': post_xy, 'stop_screw': stop_screw,
            'marks': mark_parts, 'mark_edges': mark_edges if marks is not None else None, 'blade_x1': bx1, 'tip_x': bx0, 'blade_tall': blade_tall,
            'blade_xa': bxa, 'tip_out': cx0 - RIM_WIDTH, 'window': window,
            'cord_proud': proud, 'cord_len_mm': 2 * math.pi * seal_r, 'seal_r': seal_r, 'vent_ys': vent_ys, 'cx0': cx0,
            'leak_open': (vent_area + exit_area) / (math.pi * bore ** 2), 'vent_area': vent_area, 'exit_area': exit_area,
            'torque_kgcm': torque_kgcm, 'n_screws': len(screws_xy), 'spline': spline, 'drive': DRIVE, 'shaft_d': shaft_d,
            'horn_face_z': None if spline or hubmode else z_pt,
            'socket': (gear_x, gear_y, z_pt - sock_depth, sock_depth) if spline else None, 'compact': compact,
            'gear_x': gear_x}
    return printables, scene, meta


parts, scene, meta = open_slide_gate()


def is_reference(key):
    return key in ('servo', 'horn') or key.startswith('gasket') or key.startswith('pipe')

PRINT_BED = {                # which face of the part (as modelled) lies on the bed
    'open_slide_base': '>Z', 'open_slide_frame': '<Z', 'open_slide_roof': '<Z', 'open_slide_blade': '>Z',
    'open_slide_frame_straight': '<Z', 'open_slide_frame_pinion': '<Z',
    'open_slide_pinion': '<Z', 'open_slide_servo_cap': '>Z', 'open_slide_horn_hub': '>Z',
    'open_slide_spline_fit_test': '<Z', 'open_slide_blade_black': '>Z',
}
PRINT_NOTES = {
    'open_slide_base': 'inner (blade) face on the bed',
    'open_slide_frame': 'flat',
    'open_slide_frame_straight': 'flat (rail on the plain side)',
    'open_slide_frame_pinion': 'flat (rail around the pinion)',
    'open_slide_roof': 'inner (blade) face on the bed',
    'open_slide_blade': 'flat, as exported (end-stop tab face on the bed; acrylic: see STOP_TAB_HALF)',
    'open_slide_blade_black': 'two colours instead of open_slide_blade: load together with the next file as ONE object',
    'open_slide_blade_marks': '... white: marks that show only at fully open / fully closed',
    'open_slide_pinion': 'gear on the bed, shaft up (HORN: the kit horn screws onto the shaft end, 2-4 screws ~2 mm)',
    'open_slide_servo_cap': 'top face on the bed',
    'open_slide_horn_hub': 'flange on the bed; the kit horn screws onto the flange (2-4 screws ~2 mm, 7.5 mm long)',
    'open_slide_spline_fit_test': 'flat; ONE per build, to pick SPLINE_BORE_D (1 notch = %.1f mm ... %d notches = %.1f mm)'
                                  % (SPLINE_TEST_BORES[0], len(SPLINE_TEST_BORES), SPLINE_TEST_BORES[-1]),
}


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

def _rod(p, axis, r, h):
    x, y, z = p
    return cz(r, h, x, y, z if axis[2] > 0 else z - h)

def reference_pipes():
    z0, z1 = meta['pipe_z']
    def tube(za):
        return cz(PIPE_OD / 2, 30, z=za).cut(cz(PIPE_ID / 2, 30.2, z=za - .1))
    return {'pipe_top': tube(z1), 'pipe_bottom': tube(z0 + SOCKET_DEPTH - 30)}

def run_checks(tol=0.05, verbose=True):
    problems, passed = [], []
    def note(ok, msg):
        (passed if ok else problems).append(msg)
    def sweep(tag, movers, statics, direction, dist=60.0, step=2.5):
        bad = 0.0
        for i in range(1, int(dist / step) + 1):
            shift = tuple(c * i * step for c in direction)
            for m in movers.values():
                mm = m.translate(shift)
                for st in statics.values():
                    bad = max(bad, interference(mm, st))
        note(bad <= tol, 'assembly: %s (%.2f mm3)' % (tag, bad))
    S, M = scene, meta
    for name, part in parts.items():
        v = part.val()
        n_ok = 1
        if name == 'open_slide_blade_marks':      # loose inlay pieces, printed inside the black blade
            note(v.isValid() and len(v.Solids()) >= 2, 'part %s: %d inlay pieces' % (name, len(v.Solids())))
            continue
        note(len(v.Solids()) == n_ok and v.isValid(), 'part %s is %s valid solid%s' % (name, 'one' if n_ok == 1 else 'two', 's' if n_ok > 1 else ''))
    # every part rests on the bed with the face named in PRINT_BED: the first 2.5 mm above the bed are no wider
    # than what touches the bed (no support needed)
    for name, part in parts.items():
        side = PRINT_BED.get(name)
        if side is None or name == 'open_slide_blade_marks':
            continue
        b = _bb(part)
        z_bed = b.zmin if side == '<Z' else b.zmax
        touch = sum(f.Area() for f in part.val().Faces()
                    if f.geomType() == 'PLANE' and abs(f.Center().z - z_bed) < 0.01
                    and abs(f.normalAt().z) > 0.99)
        worst = 0.0
        for d in (0.5, 1.5, 2.5):
            if d >= b.zlen:
                break
            z = z_bed + d if side == '<Z' else z_bed - d
            worst = max(worst, interference(part, bx(b.xmin - 1, b.xmax + 1, b.ymin - 1, b.ymax + 1, z - 0.05, z + 0.05)) / 0.1)
        note(touch >= 0.9 * worst, 'part %s lies flat on the bed (%s face: %.0f mm2 touching, %.0f mm2 above it)'
             % (name, 'bottom' if side == '<Z' else 'top', touch, worst))
    big, worst = [], (0.0, 0.0, '')
    for n, p in parts.items():
        b = _bb(p)
        d = sorted((b.xlen, b.ylen, b.zlen))
        worst = max(worst, (d[2], d[1], n))
        if d[2] > BED_SIZE + 0.01:
            big.append('%s %.0f mm' % (n, d[2]))
    note(not big, 'every part fits the %g mm bed (largest: %s, %.0f x %.0f mm)%s'
         % (BED_SIZE, worst[2], worst[0], worst[1], '' if not big else ' -- TOO LARGE: ' + ', '.join(big)))
    to_print = [k for k in S if not is_reference(k)]
    missing = [k for k in to_print if M['print_map'].get(k) not in parts]
    note(not missing, 'every printed part of the assembly is in the export set (%d parts)' % len(parts))

    static = {k: S[k] for k in ('base', 'frame', 'roof', 'cap', 'servo', 'horn') if k in S}
    static.update(reference_pipes())
    ok_pairs = {frozenset(p) for p in (('servo', 'horn'), ('pipe_top', 'roof'), ('pipe_bottom', 'base'))}
    before = len(problems)
    for a, b in combinations(static, 2):
        if frozenset((a, b)) not in ok_pairs and interference(static[a], static[b]) > tol:
            problems.append('static: %s x %s overlap' % (a, b))
    fracs = (0.0, 0.25, 0.5, 0.75, 1.0)
    for fr in fracs:
        mv = M['pose'](fr)
        for a, b in combinations(mv, 2):
            if interference(mv[a], mv[b]) > tol:
                problems.append('@%.2f: %s x %s overlap' % (fr, a, b))
        for k, v in mv.items():
            for sk, sv in list(static.items()) + [('gasket_base', S['gasket_base']), ('gasket_roof', S['gasket_roof'])]:
                x = interference(v, sv)
                if x > tol:
                    problems.append('@%.2f: %s x %s overlap %.2f mm3' % (fr, k, sk, x))
    note(len(problems) == before, 'no collisions at %d positions; the blade floats free of both cords' % len(fracs))
    pitch_frac = math.pi * MODULE / M['travel']
    w = max(interference(*[M['pose'](0.4 + pitch_frac * i / 12)[k] for k in ('blade', 'pinion')]) for i in range(12))
    note(w <= tol, 'rack/pinion mesh free through one tooth pitch (%.2f mm3)' % w)
    mid = M['pose'](0.5)
    note(interference(mid['blade'], M['pose'](0.5 + pitch_frac / 2)['pinion']) > tol, 'rack and pinion are in mesh')
    for fr in (0.0, 1.0):
        note(min(interference(M['pose'](fr)['pinion'], M['pose'](fr)['blade'].translate((d, 0, 0))) for d in (0.6, -0.6)) > tol,
             'pinion engages the rack at %s' % ('closed' if fr == 0 else 'open'))
    for d in ((0, 0.6, 0), (0, -0.6, 0)):
        note(interference(mid['blade'].translate(d), S['frame']) > tol, 'blade guided in Y (%+.1f)' % d[1])
    note(interference(mid['blade'].translate((0, 0, 0.4)), S['roof']) > tol
         and interference(mid['blade'].translate((0, 0, -0.4)), S['base']) > tol, 'blade held in Z')
    for fr in (0.0, 1.0):
        v = interference(M['pose'](fr)['blade'], cz(FLOW_D / 2, 2.0, z=-1.0))
        full = math.pi * (FLOW_D / 2) ** 2 * 2.0
        note(abs(v - (full if fr == 0 else 0.0)) < 1.0, 'bore %s' % ('covered when closed' if fr == 0 else 'free when open'))
    # seal: closed blade covers both cord rings completely, and touches each one when pushed towards it
    closed = M['pose'](0.0)['blade']
    for gk in ('gasket_base', 'gasket_roof'):
        cov = interference(M['blade_tall'], S[gk]) / S[gk].val().Volume()
        note(cov > 0.999, 'closed blade covers the whole %s ring (%.1f %%)' % (gk[7:], 100 * cov))
        if M['window']:
            cov = interference(M['blade_tall'].translate((M['travel'], 0, 0)), S[gk]) / S[gk].val().Volume()
            note(cov > 0.999, 'open: the frame round the window covers the whole %s ring (%.1f %%)' % (gk[7:], 100 * cov))
    push = M['gap'] - BLADE_THICK / 2 - M['cord_proud'] + 0.05
    note(interference(closed.translate((0, 0, -push)), S['gasket_base']) > tol
         and interference(closed.translate((0, 0, push)), S['gasket_roof']) > tol,
         'suction pushes the blade onto a cord after %.2f mm (either way)' % (push - 0.05))
    note(interference(closed.translate((0, 0, -push)), S['base']) <= tol
         and interference(closed.translate((0, 0, push)), S['roof']) <= tol,
         'the cord, not the plate, is what the blade lands on')
    # open end and vents
    probe_exit = bx(M['x_end'] - 0.5, M['x_end'] + 2, -10, 10, -0.5, 0.5)
    note(interference(probe_exit, S['frame']) <= tol and interference(probe_exit, S['base']) <= tol,
         'blade slot open at the exit')
    stop = S['frame']
    if M['stop_screw']:
        sx, sy = M['stop_screw']
        stop = stop.union(cz(1.5, 2 * M['gap'] + 2, sx, sy, -M['gap'] - 1))     # the screw shank
    for over, what in ((-(STOP_CLEAR + 1.0), 'past closed'), (STOP_CLEAR + 1.0, 'past open')):
        fr = (0.0 if over < 0 else 1.0) + over / M['travel']
        note(interference(M['pose'](fr)['blade'], stop) > tol,
             'end stop: the blade cannot run %.1f mm %s (it cannot fall out)' % (abs(over), what))
    # the blade cannot swing sideways in the slot (pushed at its free end it went askew and jammed)
    xm = (M['cx0'] + M['x_end']) / 2
    for fr, where in ((0.0, 'closed'), (1.0, 'open')):
        b = M['pose'](fr)['blade']
        free = [a for a in (0.6, -0.6)
                if interference(b.rotate((xm, 0, 0), (xm, 0, 1), a), stop) <= tol]
        note(not free, 'blade guided (%s): it cannot swing 0.6 deg in the slot' % where)
    if M['stop_screw']:
        blen = M['blade_x1'] - M['blade_xa']
        sweep('blade change: stop screw out, cap off -> the blade slides out through the tip end',
              {'blade': M['pose'](0.0)['blade']}, {k: S[k] for k in ('base', 'frame', 'roof')}, (-1, 0, 0),
              dist=blen + 5.0, step=2.5)
    if TIP_END.upper() == 'OPEN':
        note(interference(bx(M['cx0'] - RIM_WIDTH - 3, M['cx0'] + 0.5, -10, 10, -0.5, 0.5), S['frame']) <= tol,
             'slot open past the blade tip as well')
    elif TIP_VENTS:
        g = M['gap']
        ok = all(interference(bx(M['cx0'] - RIM_WIDTH - 3, M['cx0'] + 0.5, vy - 1, vy + 1, z0, z1), S[k]) <= tol
                 for vy in M['vent_ys'] for z0, z1, k in ((-g - 0.8, -g + 0.1, 'base'), (g - 0.1, g + 0.8, 'roof')))
        ok = ok and all(interference(bx(M['cx0'] - RIM_WIDTH - 3, M['cx0'] + 0.5, vy - 1, vy + 1, -g - 0.8, g + 0.8),
                                     S['frame']) > tol for vy in M['vent_ys'])     # under the frame, not through it
        note(ok, 'tip vents open from the slot end to the outside (%d)' % TIP_VENTS)
    if M['mark_edges']:            # each mark shows only in its own end position
        e_tip, e_exit = M['mark_edges']
        for key, fr in (('closed', 0.0), ('open', 1.0)):
            if key not in M['marks']:
                continue
            for f2 in (0.0, 1.0):
                b = _bb(M['marks'][key].translate((f2 * M['travel'], 0, 0)))
                outside = b.xmax <= e_tip - MARK_GAP + 0.01 if key == 'closed' else b.xmin >= e_exit + MARK_GAP - 0.01
                inside = b.xmin > e_tip + 0.3 and b.xmax < e_exit - 0.3
                if f2 == fr:
                    note(outside, '%s mark shows just outside the housing when the blade is %s' % (key, key))
                else:
                    note(inside, '%s mark hidden in the housing when the blade is %s' % (key, 'open' if key == 'closed' else 'closed'))
        hw = GASKET_GROOVE_WIDTH / 2 + 0.5
        ann = cz(M['seal_r'] + hw, 20, z=-10).cut(cz(M['seal_r'] - hw, 20, z=-10))
        note(all(interference(m_, ann) <= tol for m_ in M['marks'].values()),
             'marks stay off the cord rings when the blade is closed')
        tot = parts['open_slide_blade_black'].val().Volume() + parts['open_slide_blade_marks'].val().Volume()
        note(abs(tot - parts['open_slide_blade'].val().Volume()) < 1.0, 'black blade + marks = the whole blade')
    bb_closed, bb_open = _bb(closed), _bb(M['pose'](1.0)['blade'])
    if BLADE_TAIL_OUT is None:
        note(bb_closed.xmax < M['x_end'] - 1.0, 'closed: blade end %.0f mm inside the housing' % (M['x_end'] - bb_closed.xmax))
    else:
        note(bb_closed.xmax > M['x_end'] + 1.0, 'closed: blade end shows %.0f mm out of the housing' % (bb_closed.xmax - M['x_end']))
    # the cap screws surround the pinion axis: the spline reaction cannot tip the cap
    gx, gy = M['pinion_center']
    pts = M['posts']
    cx_, cy_ = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    pts = sorted(pts, key=lambda p: math.atan2(p[1] - cy_, p[0] - cx_))
    inside = min(((b[0] - a[0]) * (gy - a[1]) - (b[1] - a[1]) * (gx - a[0])) / math.hypot(b[0] - a[0], b[1] - a[1])
                 for a, b in zip(pts, pts[1:] + pts[:1]))
    note(inside >= 5.0, 'pinion axis %.1f mm inside the ring of cap screws' % inside)
    note(bb_open.xmax - M['x_end'] > 20.0, 'open: blade sticks out %.0f mm' % (bb_open.xmax - M['x_end']))
    if M['window'] and BLADE_TIP_EXTRA > 0:
        tip_open_out = M['tip_out'] - bb_open.xmin
        note(tip_open_out > 1.0, 'open: window end shows %.0f mm out of the tip end' % tip_open_out)
    mv = M['pose'](0.0)
    up = (0, 0, 1)
    sweep('frame onto base', {'frame': S['frame']}, {'base': S['base']}, up)
    sweep('blade into frame', {'blade': mv['blade']}, {k: S[k] for k in ('base', 'frame')}, up)
    sweep('pinion into pocket', {'pinion': mv['pinion']}, {'base': S['base'], 'frame': S['frame'], 'blade': mv['blade']}, up)
    sweep('roof over pinion shaft', {'roof': S['roof']},
          {'base': S['base'], 'frame': S['frame'], 'blade': mv['blade'], 'pinion': mv['pinion']}, up)
    sweep('servo through cap window', {'servo': S['servo']}, {'cap': S['cap']}, up)
    if M['spline']:
        sweep('cap unit + servo straight onto the pinion', {'cap': S['cap'], 'servo': S['servo']},
              {'roof': S['roof'], 'pinion': mv['pinion']}, up)
        gx, gy, z0, depth = M['socket']
        r = SPLINE_BORE_D / 2 - 0.1
        inside = interference(S['servo'], cz(r, depth, gx, gy, z0)) / (math.pi * r * r)
        note(inside >= 3.5, 'servo spline goes %.1f mm into the pinion socket' % inside)
        note(interference(S['servo'], cz(r, SPLINE_TIP_CLEAR - 0.1, gx, gy, z0)) <= tol,
             'free space under the spline tip (%.1f mm)' % SPLINE_TIP_CLEAR)
        note(interference(S['servo'].translate((0, 0, -SPLINE_SOCKET_GAP + 0.1)), S['roof']) <= tol,
             'servo does not sit on the roof: it can be pulled down by the cap screws')
    elif M['drive'] == 'HORN':
        sweep('cap unit + servo straight down onto the horn', {'cap': S['cap'], 'servo': S['servo']},
              {'roof': S['roof'], 'pinion': mv['pinion']}, up)
        note(interference(S['horn'], mv['pinion']) <= tol
             and interference(S['horn'].translate((0, 0, -0.2)), mv['pinion']) > tol,
             'horn sits on the end of the pinion shaft (d %.0f mm)' % M['shaft_d'])
        note(interference(S['horn'], S['roof']) <= tol and interference(S['horn'], S['cap']) <= tol,
             'horn turns free of the roof and the cap')
    else:
        sweep('cap unit onto pod and tenon', {'cap': S['cap'], 'servo': S['servo'], 'horn': S['horn'], 'hub': mv['hub']},
              {'roof': S['roof'], 'pinion': mv['pinion']}, up)
    allp = {**static, **mv}
    for sc in M['screws']:
        access = _rod(sc['head'], (0, 0, 1), M['head_r'] + 0.3, 45.0)
        shank = _rod(sc['head'], (0, 0, -1), 1.4, sc['len'] - 0.5)
        a = max(interference(access, p) for p in allp.values())
        b = max(interference(shank, p) for p in allp.values())
        note(a <= tol, '%s: head/driver access (%.1f mm3 blocked)' % (sc['name'], a))
        note(b <= tol, '%s: hole open over the screw length (%.1f mm3 blocked)' % (sc['name'], b))
    if verbose:
        for m in passed:
            print('  ok   ', m)
        for m in problems:
            print('  FAIL ', m)
        print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not problems else 'FAIL', len(passed), len(problems)))
    return problems


def report():
    bbs = [_bb(v) for v in scene.values()]
    size = tuple(round(max(getattr(b, a + 'max') for b in bbs) - min(getattr(b, a + 'min') for b in bbs), 1) for a in 'xyz')
    m = meta
    print('OPEN SLIDE  pipe %s (outer %g, inner %g, bore %g mm) | envelope %s mm closed, incl. servo (%s)'
          % (PIPE, PIPE_OD, PIPE_ID, FLOW_D, size, m['servo']))
    hb = [_bb(scene[k]) for k in ('base', 'frame', 'roof', 'cap', 'servo')]
    hs = tuple(max(getattr(b, a + 'max') for b in hb) - min(getattr(b, a + 'min') for b in hb) for a in 'xy')
    print('            housing incl. servo, without the blade: %.0f mm along the blade x %.0f mm across (%s layout, '
          'pinion %.0f mm from the bore axis)' % (hs[0], hs[1], 'compact' if m['compact'] else 'pinion past the bore',
                                                    abs(m['gear_x'])))
    out_c = m['blade_x1'] - m['x_end']
    print('            stroke %.1f mm = %.0f deg of servo (%d-tooth pinion) | blade end %s, %.0f mm out when open | blade %.0f mm long'
          % (m['travel'], m['servo_sweep_deg'], TEETH_N, ('%.0f mm inside the housing when closed' % -out_c) if out_c < 0
             else ('%.0f mm out when closed' % out_c), out_c + m['travel'], m['blade_x1'] - m['blade_xa']))
    if m['window']:
        print('            window blade: closed tight, open leaks at most %.1f %% of the bore area (play over both '
              'cord rings, %.0f mm2) | blade out of the tip end: %.0f mm closed, %.0f mm open'
              % (100 * m['leak_open'], m['vent_area'], m['tip_out'] - m['blade_xa'],
                 m['tip_out'] - m['blade_xa'] - m['travel']))
    else:
        print('            leak while open: %.1f %% of the bore area (tip end %.0f mm2 + slot around the blade %.0f mm2)'
              % (100 * m['leak_open'], m['vent_area'], m['exit_area']))
    st = SERVO['torque_kgcm']
    print('            SERVO %s (%.0f kg*cm at 5 V, %s pick): needs about %.1f kg*cm to open against %.0f kPa with '
          'friction %.1f -> %.1f x margin%s'
          % (SERVO['name'], st, 'automatic' if SERVO_CHOICE.upper() == 'AUTO' else 'forced',
             m['torque_kgcm'], VACUUM_KPA, FRICTION, st / m['torque_kgcm'],
             '' if st >= SERVO_MARGIN * m['torque_kgcm'] else '  -- TOO WEAK for this vacuum'))
    print('            TPU cord: 2 rings of %.0f mm | %d housing screws M3x16 + inserts, %d cap screws M3x8 + inserts'
          % (m['cord_len_mm'], m['n_screws'], len(m['posts'])))
    print('            drive: %s (%s)' % ('pinion pressed onto the servo spline, socket d %.2f mm' % SPLINE_BORE_D if m['spline']
                                           else ('kit horn screwed onto the pinion shaft (d %.0f mm)' % m['shaft_d']
                                                 if m['drive'] == 'HORN' else 'kit horn + printed hub on the pinion tenon'),
                                           'automatic: %.1f kg*cm %s %.0f' % (m['torque_kgcm'], '<=' if m['spline'] else '>',
                                                                              SPLINE_MAX_KGCM)
                                           if DRIVE_CHOICE.upper() == 'AUTO' else 'DRIVE = %s' % DRIVE))


# ====================== display / export ======================
PALETTE = {'base': 'lightgray', 'frame': 'tan', 'roof': 'skyblue', 'blade': 'dimgray', 'marks': 'white', 'pinion': 'orange',
           'hub': 'limegreen', 'cap': 'mediumseagreen', 'servo': 'salmon', 'horn': 'white',
           'gasket_base': 'orangered', 'gasket_roof': 'orangered'}
EXPLODE = {'base': 0, 'gasket_base': .3, 'frame': 1, 'blade': 1.7, 'marks': 1.7, 'pinion': 2.3, 'gasket_roof': 2.9,
           'roof': 3.2, 'hub': 4.4, 'horn': 4.8, 'cap': 5.6, 'servo': 6.6}


def preview():
    for k, v in scene.items():
        if k in ('servo', 'horn') and not SHOW_SERVO:
            continue
        if k.startswith('gasket') and not SHOW_GASKETS:
            continue
        dz = EXPLODE_MM * EXPLODE.get(k, 0) if EXPLODED else 0.0
        if k == 'blade' and 'marks' in scene:
            v = v.cut(scene['marks'])
        show_object(v.translate((0, 0, dz)), name=k,
                    options={'color': PALETTE.get(k, 'white'), 'alpha': 0.45 if k == 'horn' else 0.9})


def export_all():
    OUT.mkdir(exist_ok=True, parents=True)
    lines = ['Dust Control 3000 -- open slide gate, pipe %g mm (one of each)' % PIPE_OD, '']
    for name, part in parts.items():
        exporters.export(part, str(OUT / (name + '.step')))
        if EXPORT_STL:            # the blade STLs are turned over: the tab face goes on the bed
            flip = name.startswith('open_slide_blade') and STOP_TAB_HALF
            exporters.export(part.rotate((0, 0, 0), (1, 0, 0), 180) if flip else part, str(OUT / (name + '.stl')),
                             tolerance=0.08, angularTolerance=0.16)
        lines.append('  %-26s %s' % (name + '.stl', PRINT_NOTES.get(name, '')))
    # 2D outline of the blade for a laser cutter
    exporters.export(parts['open_slide_blade'].section(), str(OUT / 'open_slide_blade.dxf'))
    lines.append('  %-26s %s' % ('open_slide_blade.dxf', 'blade outline for a laser cutter (instead of printing it)'))
    asm = cq.Assembly(name='open_slide')
    for key, val in scene.items():
        asm.add(val, name=('REF_' + key) if is_reference(key) else key)
    getattr(asm, 'export', asm.save)(str(OUT / ('open_slide%s_%s_assembly.step' % (PIPE_TAG, POSITION.lower()))))
    lines += ['', '  not printed: %s servo%s, 2 rings of 1.75 mm TPU cord ' % (SERVO['name'], '' if meta['spline'] else ' with the round 25T horn from its kit') +
              '(%.0f mm each), %d x M3x16 + %d x M3x8, %d heat-set inserts M3'
              % (meta['cord_len_mm'], meta['n_screws'], len(meta['posts']) + 4, meta['n_screws'] + len(meta['posts']) + 4)]
    (OUT / 'PRINT_LIST.txt').write_text('\n'.join(lines) + '\n')
    print('Exported:', OUT)
    print('\n'.join(lines))


if 'show_object' in globals():          # CAD viewer
    preview()
    if RUN_CHECKS:
        run_checks()
    if EXPORT:
        export_all()
elif __name__ == '__main__':
    report()
    if '--no-checks' not in sys.argv and run_checks():
        sys.exit(1)
    if EXPORT:                          # after the self-test: meshing for STL alters cached bounding boxes
        export_all()
