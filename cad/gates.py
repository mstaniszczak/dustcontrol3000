"""Dust Control 3000 -- two servo blast gates in one editable CadQuery script.

SLIDE GATE (DS3218MG servo): a solid blade with a gear rack, driven by a pinion beside the bore.  Three flat
plates (base / frame / roof) form the blade slot; the frame thickness is the slot.  The open gate leaves the
full bore free, so it suits chips and shavings.  A clean-out cap at the far end of the blade pocket lets you
remove the dust the blade pushes there: mount the gate with that side facing down.

BUTTERFLY GATE (MG90S servo): a clamshell split along the pipe axis with a disc on a printed shaft.  The disc
seals against two printed seat inserts (they are different: left and right) with TPU cord in their grooves.
Small and cheap, for pipes up to BFLY_MAX_FLOW (the MG90S is too weak for a bigger disc).

PIPE SIZE is a setting: PIPE = 'DRAIN50' | 'DRAIN75' | 'DRAIN110' | 'CUSTOM' (then PIPE_OD / PIPE_ID / FLOW_D),
or on the command line:  python gates.py --pipe DRAIN110.  The slide gate scales by itself (TEETH = 0
picks the pinion for the stroke); other sizes export to stl/slide_<OD>/.  BED_SIZE: the self-test fails when a
part does not fit your printer bed.

GASKETS are plain 1.75 mm TPU filament (95A-96A) pressed into grooves; GASKET_GROOVE_WIDTH / DEPTH set the press
fit (check it with gasket_groove_test.py).  Pipe sockets: SOCKET_DIAMETER_CLEARANCE (check it with
pipe_fit_test.py).  Every M3 screw goes into a heat-set insert (M3_INSERT_PILOT_D / M3_INSERT_DEPTH).

The built-in self-test checks collisions over the whole stroke, assembly order, screw access, wall thickness and
bed size.  Run `python gates.py` (sizes + self-test, then the print set for each gate in ../stl/; --no-export:
test only), or open the file in CQ-editor (F5).  Re-run it after every parameter change.

HARDWARE
  slide:     8x M3x16 + 8 inserts (base, pressed from below), 3x M3x8 + 3 inserts (pod),
             4x M3x8 servo ear screws into M3 inserts in the cap, 2 horn screws + horn centre screw,
             TPU cord ~2x 0.45 m,
             1 printed clean-out plug + ~0.12 m TPU cord for it
  butterfly: 6x M3x14 + 6 inserts (right half, pressed from outside), TPU cord ~0.18 m (case)
             + 2x ~60 mm (seat cords)
PRINT ORIENTATION (no supports)
  base, roof: inner (blade) face on the bed.  frame, blade: flat.  pinion: gear on the bed.
  cap: top face on the bed.  hub and clean-out plug: flange on the bed.  butterfly halves: split face on the
  bed.  rotor: shaft flat + disc face on the bed.
ASSEMBLY, SLIDE
  base -> cord -> frame -> blade + pinion -> cord -> roof -> 8 screws.  On the bench: servo
  through the cap window, ear screws, horn screwed to hub, hub+horn onto the servo, centre
  screw through the hub bore.  Drop the cap unit onto the pinion tenon, 3 screws.
ASSEMBLY, BUTTERFLY
  horn+hub onto the servo, hub onto the rotor tenon, lay rotor+servo into the left half,
  cord into the right half, close, 6 screws.
Servo end points must be calibrated in firmware (spline indexing is 17 deg per tooth).

Prototype.  Every SERVO_* / HORN_* value is nominal: measure YOUR servo before printing.
Open in CQ-editor (F5).  POSITION: OPEN/MID/CLOSED;  EXPLODED: True/False.
"""
import math
import sys
from itertools import combinations
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
POSITION = 'OPEN'            # 'OPEN', 'CLOSED', 'MID' (both gates)
EXPLODED = False
EXPLODE_MM = 24.0
SHOW_SERVOS = True           # reference MG90S + horn sweep envelope
SHOW_PIPES = False           # ghost reference pipes in the sockets
SHOW_ONLY = 'BOTH'           # 'BOTH', 'BUTTERFLY', 'SLIDE'
SHOW_GASKETS = True          # reference TPU cord; use real filament, not a printed gasket
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
EXPORT_STL = True            # also write an STL next to every STEP
RUN_CHECKS = False           # True: self-test inside CQ-editor (takes a minute or two)

# ---------------- PIPE / COMMON FITS ----------------
PIPE = 'DRAIN50'             # preset from PIPE_PRESETS, or 'CUSTOM' to use PIPE_OD / PIPE_ID / FLOW_D below
if '--pipe' in sys.argv[:-1]:   # command line: python gates.py --pipe DRAIN110
    PIPE = sys.argv[sys.argv.index('--pipe') + 1].upper()
PIPE_PRESETS = {             # (pipe outer d, pipe inner d, bore of the gate) -- grey / white indoor drain pipe (HT)
    'DRAIN50': (50.0, 46.4, 46.0),
    'DRAIN75': (75.0, 71.2, 70.0),
    'DRAIN110': (110.0, 104.6, 100.0),   # bore 100, not 104: keeps the slide base inside a 256 mm bed
}
BED_SIZE = 256.0             # printer bed (Bambu Lab P2S / X1 / P1: 256).  The self-test fails if a part is larger
BFLY_MAX_FLOW = 60.0         # the MG90S butterfly is exported only up to this bore
PIPE_OD = 50.0
PIPE_ID = 46.4               # MEASURE (50x1.8 drain pipe).  The butterfly disc swings into the pipe ends
SOCKET_DIAMETER_CLEARANCE = 0.3   # chosen with the numbered fit rings (pipe_fit_test.py) on real pipes; was 0.6
SOCKET_DEPTH = 20.0
NOZZLE_WALL = 4.0
FLOW_D = 46.0
if PIPE != 'CUSTOM':
    PIPE_OD, PIPE_ID, FLOW_D = PIPE_PRESETS[PIPE]
PIPE_TAG = '' if abs(PIPE_OD - 50.0) < 0.01 else '_%d' % round(PIPE_OD)      # export folder suffix
M3_HOLE_D = 3.4
M3_HEAD_D = 6.0
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5
TPU_FILAMENT_DIAMETER = 1.75
GASKET_GROOVE_WIDTH = 1.7    # press fit for the 1.75 mm cord, it must not fall out (was 2.1: loose).  The grooves
                             # in the slide base and the butterfly half print on the bed: elephant foot makes
                             # the mouth a little narrower still, which only helps to hold the cord.
                             # Cord will not go in at all -> 1.8.  Still falls out -> 1.6.
                             # Print gasket_groove_test.py first (a small coupon with 1.5 / 1.6 / 1.7 / 1.8 mm grooves).
GASKET_GROOVE_DEPTH = 1.65   # cord stands 0.10 mm proud (hard 96A cord; was 1.5 / 0.25).  Keep WIDTH x DEPTH >= 2.45 mm2
                             # (cord cross-section 2.41), or the cord has nowhere to go and the parts stay apart
POD_WALL = 2.4

# ---------------- SERVO (nominal MG90S -- MEASURE YOURS) ----------------
SERVO_BODY_L = 22.8          # along the long axis
SERVO_BODY_W = 12.4
SERVO_BODY_H = 22.7          # base to top of the case (without the gearbox turret)
SERVO_EAR_SPAN = 32.3        # tip to tip
SERVO_EAR_T = 2.5
SERVO_EAR_BELOW_TOP = 4.2    # case top -> ear face on the shaft side
SERVO_HOLE_SPACING = 27.8    # ear screw holes, centre to centre
SERVO_SHAFT_OFFSET = 5.9     # output shaft axis -> nearest end of the body
SERVO_TURRET_D = 11.8
SERVO_TURRET_H = 4.3
SERVO_HORN_FACE_FROM_EAR = 10.5   # ear face (shaft side) -> outer face of the pressed-on horn (measured: nominal 14.5 was 4 mm off)
SERVO_FIT = 0.25             # clearance per side in windows / pockets
SERVO_EAR_SCREW_PILOT_D = 1.6
SERVO_SWEEP_MAX_DEG = 170.0  # what you trust the servo to do (needs ~500-2400 us pulses)

# ---------------- SHARED HORN HUB ----------------
HORN_SWEEP_R = 12.5          # trim the horn arms to <= 25 mm tip to tip; 17.0 fits an untrimmed double
                             # horn (pods grow by 9 mm, outer envelopes stay the same)
HORN_ARM_T = 2.3
HORN_SCREW_R = 7.0           # two screws through horn arm holes into the hub flange
HORN_SCREW_PILOT_D = 1.7     # pilot for the ~2 mm self-tapping screws from the MG90S kit (1.3 was too tight in PLA)
HORN_CENTER_BORE_D = 5.2     # screwdriver / screw-head access to the horn centre screw
HUB_LEN = 14.0               # was 10.0; + SERVO_HORN_FACE_FROM_EAR = distance hub seat -> servo ears (keep the sum)
HUB_BODY_D = 14.0
HUB_FLANGE_D = 24.0
HUB_FLANGE_T = 3.0
HUB_SOCKET_DEPTH = 7.5
SPLINE_HUB_LEN = 17.3        # butterfly_spline_hub: pressed onto the servo shaft, replaces hub + kit horn
SPLINE_BORE_D = 4.7          # plain socket for the MG90S spline (about 4.8 over the teeth): the teeth bite into the print
SPLINE_DEPTH = 4.0           # socket depth (the spline is about 3 mm long)
SPLINE_WEB = 1.5             # floor of the socket, the centre screw clamps it to the shaft
SPLINE_SCREW_D = 2.8         # clearance for the kit centre screw (M2 / M2.5)
SPLINE_HEAD_D = 6.0          # room for its head and the screwdriver, reached through the tenon socket
TENON_AF = 5.2               # square drive tenon, across flats (same on pinion and rotor)
TENON_CLEAR = 0.35           # total, socket vs tenon
HUB_END_GAP = 2.0            # axial slack at both ends of the hub: SERVO_HORN_FACE_FROM_EAR may be +/-2 mm off

# ---------------- SLIDE SERVO: DS3218MG, standard size, 25T spline (nominal -- MEASURE YOURS) ----------------
DS_BODY_L = 40.0
DS_BODY_W = 20.0
DS_BODY_H = 38.0             # base to top of the case (without the output boss)
DS_EAR_SPAN = 54.0           # tip to tip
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
DS_EAR_BOSS_R = 3.2          # unchanged (pod size depends on it); 4 of the 5.5 mm of insert sit in the cap plate itself
DS_EAR_INSERT = True         # M3 heat-set inserts for the ear screws (False: 2.5 mm pilots for self-tapping screws)
DS_SWEEP_MAX_DEG = 175.0     # 180 deg version with 500-2500 us; the 270 deg version has plenty
DS_HORN_SWEEP_R = 12.5       # round 25T horn from the kit, d <= 25
DS_HORN_T = 2.2              # measured at the screw holes
DS_HORN_SCREW_R = 7.2        # two opposite holes of the round horn: 14.4 mm centre to centre (measured)
DS_HORN_SCREW_PILOT_D = 1.9  # DS kit horn screws (soft, ~2 mm): 1.7 was too tight, the heads stripped
DS_HORN_CENTER_BORE_D = 6.5  # access to the M3 horn centre screw
DS_HUB_LEN = 12.0
DS_HUB_BODY_D = 20.0
DS_HUB_FLANGE_D = 26.0
DS_HUB_FLANGE_T = 3.0
DS_HUB_SOCKET_DEPTH = 8.0
DS_TENON_AF = 8.0            # square drive tenon of the pinion, across flats

# ---------------- SLIDE GATE ----------------
BLADE_THICK = 3.2
SLOT_Z_CLEARANCE = 0.5       # total; frame thickness = blade + this
PLATE_THICK = 5.0            # base and roof
RIM_WIDTH = 5.5              # frame wall, carries the gasket
SEAL_OVERLAP = 5.0           # blade beyond the bore edge when closed
OPEN_CLEARANCE = 1.0         # blade edge behind the bore edge when open
BLADE_SIDE_CLEARANCE = 0.25  # per side, blade edge / tooth tips vs frame rails
END_POCKET = 1.5             # free length beyond the blade at each end of travel (dust margin)
BLADE_CORNER_R = 2.5
CAVITY_CORNER_R = 2.0
RAIL_END_R = 8.0             # rounding where the rail opens into the pinion pocket
MODULE = 1.5
TEETH = 0                    # pinion teeth; 0 = automatic: smallest even number that needs <= 155 deg of the servo
                             # (26 teeth at 50 mm pipe -> 153 deg, 54 at 110 mm -> 150 deg)
PRESSURE_ANGLE_DEG = 20
RACK_BACKLASH = 0.22         # tooth-thickness relief on the rack
PINION_BACKLASH = 0.16       # tooth-thickness relief on the pinion
RACK_END_MARGIN = 8.0        # rack continues this far past the pitch point at both ends
PINION_POCKET_CLEARANCE = 1.0
PINION_SHAFT_D = 12.0        # must hold the square tenon of the slide servo (8 mm AF -> 11.3 mm diagonal)
PINION_SHAFT_CLEAR = 0.15    # radial
BEARING_BOSS_H = 5.0         # roof boss: 10 mm long pinion bearing
EAR_R = 5.5                  # case screw lugs
EAR_OFFSET = 2.5             # lug centre outside the rim
CAP_THICK = 4.0              # carries the DS3218 ears
POST_R = 4.6                 # pod posts with inserts for the cap
POST_OFFSET = 3.2
EAR_BOSS_R = 2.7             # bosses under the cap for the servo ear screws
EAR_BOSS_H = 4.0
SLIDE_POD_PIPE_CLEAR_MIN = 8.0   # servo pod must stay this far from the pipe socket
CLEANOUT_SIDE = 'BASE'       # 'BASE' (opposite the servo), 'ROOF' or 'NONE': plate with the dust clean-out
CLEANOUT_LEN = 50.0          # slot length across the blade pocket
CLEANOUT_W = 7.0             # slot width along the blade travel
CLEANOUT_COLLAR_H = 3.0      # raised rim around the slot: stiffens the plate end, longer plug seat
CLEANOUT_COLLAR_W = 3.0
CLEANOUT_PLUG_INTERFERENCE = 0.3   # TPU plug stem oversize (total); tune for a firm push fit
CLEANOUT_PLUG_FLANGE_T = 1.6
CLEANOUT_PLUG = 'CAP'        # 'CAP': cap over the collar + TPU cord inside its skirt (v1.8) | 'CORD': rigid plug + TPU
                             # cord in a stem groove (v1.7) | 'TPU': plug printed in TPU
CLEANOUT_CAP_COLLAR_H = 6.0  # CAP: collar height (the cord needs a wall to grip)
CLEANOUT_CAP_WALL = 3.0      # CAP: skirt wall
CLEANOUT_CAP_TOP_T = 1.6     # CAP: ceiling
CLEANOUT_PLUG_CLEAR = 0.3    # CORD: stem smaller than the slot, per side
CLEANOUT_CORD_SQUEEZE = 0.15 # CORD: the cord is this much prouder than the gap it has to close, per side
CLEANOUT_CORD_GROOVE_H = 1.9 # CORD: flat part of the groove along the stem

# ---------------- BUTTERFLY ----------------
DISC_THICK = 2.7
DISC_RADIAL_GAP = 0.6        # disc rim to bore wall.  With FACE seats the cords seal on the disc faces, so this gap
                             # does not leak; it only has to let the offset disc turn freely (was 0.35: it caught the wall)
BFLY_SEAL = 'FACE'           # 'FACE': flat disc lands on two cord seats (v1.6) | 'RIM': cord in the bore wall +
                             # spherical disc (v1.5) | 'NONE': plain flat disc (v1.4)
SEAT_WALL = 3.0              # FACE: radial thickness of the half sleeve = width of the seat face
SEAT_FIT = 0.15              # FACE: radial play of the sleeve in the bore
SEAT_FLANGE_T = 1.6          # FACE: washer between the socket floor and the pipe end
SEAT_ZMIN = 4.5              # FACE: the sleeves keep this far from the shaft axis plane
SEAT_CORD_PROUD = 0.35       # FACE: cord stands this far above the seat face
SEAT_GROOVE_W = 1.6          # FACE: cord groove, a light press fit for 1.75 mm filament (add a drop of CA glue)
SEAT_KEY_W = 2.6             # FACE: anti-rotation keys on the washer / slots in the socket floor
SEAT_KEY_D = 1.5
SEAL_PROTRUDE = 0.45         # cord stands this far into the bore = clearance between the disc rim and the PETG wall
SEAL_INTERFERENCE = 0.0      # disc rim radius beyond the cord surface.  0 = line-to-line.  Tune in 0.05 steps
SEAL_AXIAL_SQUEEZE = 0.15    # the two halves clamp the cord by this much, so it cannot creep out of the groove
SEAL_END_GAP = 0.6           # groove ends this far from the shaft bore, at both ends of the shaft
ROTOR_SHAFT_D = 6.0
ROTOR_SHAFT_UNDERSIZE = 0.4  # the rotor shaft is printed this much thinner (diameter); the bearing bores keep their size
DISC_CHAMFER_BED = 0.8       # rim edge of the disc face that lies on the bed (the far corner from the shaft axis)
DISC_CHAMFER_TOP = 0.5       # rim edge of the other face
BEARING_CLEARANCE = 0.3      # diametral
ROTOR_COLLAR_D = 11.0
ROTOR_COLLAR_T = 2.5
BFLY_CENTER_HALF = 8.0       # bore length each side of the split, between the sockets
BFLY_BLOCK_HALF = 7.0        # flange / lug / neck thickness each side of the split
BFLY_FLANGE_EXTRA = 3.2      # flange radius beyond the socket OD (room for the gasket)
BFLY_LUG_R = 5.0
BFLY_POD_GAP = 4.0           # air gap between the flange and the servo pod
BFLY_NECK_HALF_W = 10.0
BFLY_CABLE_GAP = 3.0         # free space behind the servo base

# ---------------- servo specs (built from the values above) ----------------
MG90S = dict(name='mg90s', body_l=SERVO_BODY_L, body_w=SERVO_BODY_W, body_h=SERVO_BODY_H, ear_span=SERVO_EAR_SPAN,
             ear_t=SERVO_EAR_T, ear_below_top=SERVO_EAR_BELOW_TOP, hole_spacing=SERVO_HOLE_SPACING, hole_dy=(0.0,),
             shaft_offset=SERVO_SHAFT_OFFSET, turret_d=SERVO_TURRET_D, turret_h=SERVO_TURRET_H, bump=(7.4, 2.8),
             spline_r=2.4, spline_h=3.0, horn_face_from_ear=SERVO_HORN_FACE_FROM_EAR,
             ear_screw_pilot_d=SERVO_EAR_SCREW_PILOT_D, ear_boss_r=EAR_BOSS_R, sweep_max_deg=SERVO_SWEEP_MAX_DEG,
             horn_sweep_r=HORN_SWEEP_R, horn_t=HORN_ARM_T, horn_boss_r=3.6, horn_screw_r=HORN_SCREW_R,
             horn_screw_pilot_d=HORN_SCREW_PILOT_D, horn_screw_depth=HUB_LEN + 0.1,   # through: the kit screws are long
             horn_center_bore_d=HORN_CENTER_BORE_D, hub_len=HUB_LEN, hub_body_d=HUB_BODY_D,
             hub_flange_d=HUB_FLANGE_D, hub_flange_t=HUB_FLANGE_T, hub_socket_depth=HUB_SOCKET_DEPTH, tenon_af=TENON_AF)
DS3218 = dict(name='ds3218', body_l=DS_BODY_L, body_w=DS_BODY_W, body_h=DS_BODY_H, ear_span=DS_EAR_SPAN,
              ear_t=DS_EAR_T, ear_below_top=DS_EAR_BELOW_TOP, hole_spacing=DS_HOLE_SPACING,
              hole_dy=(-DS_HOLE_DY / 2, DS_HOLE_DY / 2), shaft_offset=DS_SHAFT_OFFSET, turret_d=DS_TURRET_D,
              turret_h=DS_TURRET_H, bump=None, spline_r=3.0, spline_h=4.5, horn_face_from_ear=DS_HORN_FACE_FROM_EAR,
              ear_screw_pilot_d=DS_EAR_SCREW_PILOT_D if DS_EAR_INSERT else 2.5, ear_boss_r=DS_EAR_BOSS_R, ear_insert=DS_EAR_INSERT,
              sweep_max_deg=DS_SWEEP_MAX_DEG, ear_rib=(DS_EAR_RIB_W, DS_EAR_RIB_H),
              horn_sweep_r=DS_HORN_SWEEP_R, horn_t=DS_HORN_T, horn_boss_r=5.0, horn_screw_r=DS_HORN_SCREW_R,
              horn_screw_pilot_d=DS_HORN_SCREW_PILOT_D, horn_screw_depth=DS_HUB_LEN + 0.1,   # through, like the butterfly hub
              horn_center_bore_d=DS_HORN_CENTER_BORE_D, hub_len=DS_HUB_LEN, hub_body_d=DS_HUB_BODY_D,
              hub_flange_d=DS_HUB_FLANGE_D, hub_flange_t=DS_HUB_FLANGE_T, hub_socket_depth=DS_HUB_SOCKET_DEPTH,
              tenon_af=DS_TENON_AF)
# Slide gate servo.  'AUTO' picks the first of SLIDE_SERVO_MODELS that can slide the blade open against VACUUM_KPA
# (blade pressed onto the plate face by the vacuum, FRICTION) with SERVO_MARGIN to spare: the DS3218MG for 50 and
# 75 mm pipe, the 270 deg DS3235 for 110 mm (its wider sweep allows a smaller pinion, which needs less torque).
# All are the same standard size with a 25T spline and run on 5 V; set a model name to force one.
SLIDE_SERVO_CHOICE = 'AUTO'
VACUUM_KPA = 20.0            # worst case: a shop vacuum against a closed gate
FRICTION = 0.5               # plastic on plastic with some dust: pessimistic on purpose
SERVO_MARGIN = 1.2           # stall torque at 5 V must be this many times the worst case
SLIDE_SERVO_MODELS = {       # model: (stall torque kg*cm at 5 V, usable sweep deg, case height mm).  MEASURE YOURS
    'DS3218': (19.0, 175.0, 38.0),
    'DS3218-270': (19.0, 250.0, 38.0),
    'DS3235': (29.0, 175.0, 38.5),
    'DS3235-270': (29.0, 250.0, 38.5),
}
SLIDE_TRAVEL = FLOW_D + SEAL_OVERLAP + OPEN_CLEARANCE


def _ds_servo(model):
    torque, sweep, body_h = SLIDE_SERVO_MODELS[model]
    return dict(DS3218, name=model, torque_kgcm=torque, sweep_max_deg=sweep, body_h=body_h,
                teeth_limit_deg=min(155.0, sweep - 20.0) if sweep < 200 else sweep - 20.0)


def _auto_teeth(servo):
    n = 12
    while math.degrees(SLIDE_TRAVEL / (n * MODULE / 2.0)) > servo['teeth_limit_deg']:
        n += 2
    return n


def slide_torque_needed(teeth):
    """kg*cm to slide the blade open with VACUUM_KPA across the closed gate."""
    force_n = VACUUM_KPA * 1e3 * math.pi * (FLOW_D / 2000.0) ** 2
    return FRICTION * force_n * (teeth * MODULE / 2.0) / 1000.0 / 9.81 * 100


def _pick_slide_servo():
    names = list(SLIDE_SERVO_MODELS) if SLIDE_SERVO_CHOICE.upper() == 'AUTO' else [SLIDE_SERVO_CHOICE.upper()]
    for name in names:
        s = _ds_servo(name)
        n = TEETH or _auto_teeth(s)
        if SLIDE_SERVO_CHOICE.upper() != 'AUTO' or s['torque_kgcm'] >= SERVO_MARGIN * slide_torque_needed(n):
            return s, n
    raise SystemExit('No servo in SLIDE_SERVO_MODELS can open this slide gate at %g kPa' % VACUUM_KPA)


SLIDE_SERVO, TEETH_N = _pick_slide_servo()   # (MG90S restored the v1.3.1 drive: PINION_SHAFT_D = 8, CAP_THICK = 3)

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl'
FRACTION = {'OPEN': 1.0, 'MID': 0.5, 'CLOSED': 0.0}[POSITION.upper()]


# ====================== helpers ======================
def bx(x0, x1, y0, y1, z0, z1):
    """Box by its min/max corners."""
    return (cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))

def cz(r, h, x=0, y=0, z=0):
    return cq.Workplane('XY').center(x, y).circle(r).extrude(h).translate((0, 0, z))

def cx(r, h, x=0, y=0, z=0):
    return cq.Workplane('YZ').center(y, z).circle(r).extrude(h).translate((x, 0, 0))

def cy(r, h, x=0, y=0, z=0):
    # CadQuery XZ normal is -Y; create y..y+h along +Y
    return cq.Workplane('XZ').center(x, z).circle(r).extrude(h).translate((0, y + h, 0))

def prism_y(pts_xz, y0, y1):
    """Polygon given as (x, z) points extruded from y0 to y1.  Z is mirrored: use z-symmetric shapes."""
    return (cq.Workplane('XY').polyline(pts_xz).close().extrude(y1 - y0)
            .rotate((0, 0, 0), (1, 0, 0), -90).translate((0, y0, 0)))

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


# ====================== gears ======================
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


# ====================== servo, horn, hub ======================
def servo_ref(s=None):
    """Reference servo.  Local frame: output shaft = +Z through the origin, case top at z=0,
    long axis = +X (the body starts at x = -shaft_offset)."""
    s = s or MG90S
    so, L, W, H = s['shaft_offset'], s['body_l'], s['body_w'], s['body_h']
    ee = (s['ear_span'] - L) / 2
    b = bx(-so, L - so, -W / 2, W / 2, -H, 0)
    b = b.union(bx(-so - ee, L - so + ee, -W / 2, W / 2, -s['ear_below_top'] - s['ear_t'], -s['ear_below_top']))
    if s.get('ear_rib'):          # rib on the shaft side of each ear, between its holes
        rw, rh = s['ear_rib']
        for xa, xb in ((-so - ee, -so + 0.01), (L - so - 0.01, L - so + ee)):
            b = b.union(bx(xa, xb, -rw / 2, rw / 2, -s['ear_below_top'] - 0.01, -s['ear_below_top'] + rh))
    b = b.union(cz(s['turret_d'] / 2, s['turret_h']))
    if s['bump']:
        b = b.union(cz(s['bump'][1], s['turret_h'], x=s['bump'][0]))     # idler gear bump
    b = b.union(cz(s['spline_r'], s['spline_h'], z=s['turret_h'] - 0.1))  # splined shaft
    return b

def mg90s():
    return servo_ref(MG90S)

def horn_ref(s=None):
    """Envelope swept by the horn, in the servo frame."""
    s = s or MG90S
    zf = s['horn_face_from_ear'] - s['ear_below_top']
    z0 = s['turret_h'] + 0.4
    return (cz(s['horn_sweep_r'], s['horn_t'], z=zf - s['horn_t'])
            .union(cz(s['horn_boss_r'], zf - s['horn_t'] - z0 + 0.05, z=z0)))

def horn_hub(s=None):
    """Printed adapter: square socket (z=0, towards the driven shaft) -> flange for the horn
    (z=hub_len).  Print flange down."""
    s = s or MG90S
    L, ft = s['hub_len'], s['hub_flange_t']
    hub = cz(s['hub_body_d'] / 2, L).union(cz(s['hub_flange_d'] / 2, ft, z=L - ft))
    h = (s['tenon_af'] + TENON_CLEAR) / 2
    hub = hub.cut(bx(-h, h, -h, h, -0.1, s['hub_socket_depth']))
    hub = hub.cut(cz(s['horn_center_bore_d'] / 2, L + 0.2, z=-0.1))
    for sx in (-s['horn_screw_r'], s['horn_screw_r']):
        hub = hub.cut(cz(s['horn_screw_pilot_d'] / 2, s['horn_screw_depth'] + 0.1, x=sx, z=L - s['horn_screw_depth']))
    return hub


ALTERNATIVE_PARTS = {'butterfly_spline_hub'}    # exported, but not part of the assembly scene (used INSTEAD of another part)


def spline_hub(s=None):
    """Printed hub that is pressed straight onto the servo spline (no horn).  z=0: square socket for the
    rotor tenon; z=SPLINE_HUB_LEN: round socket for the spline.  Print with z=0 on the bed."""
    s = s or MG90S
    L = SPLINE_HUB_LEN
    z_web = L - SPLINE_DEPTH - SPLINE_WEB
    assert z_web >= s['hub_socket_depth'] + 1.0, 'spline hub too short for tenon socket + screw head + spline socket'
    hub = cz(s['hub_body_d'] / 2, L)
    h = (s['tenon_af'] + TENON_CLEAR) / 2
    hub = hub.cut(bx(-h, h, -h, h, -0.1, s['hub_socket_depth']))
    hub = hub.cut(cz(SPLINE_HEAD_D / 2, z_web - s['hub_socket_depth'] + 0.05, z=s['hub_socket_depth'] - 0.05))
    hub = hub.cut(cz(SPLINE_SCREW_D / 2, SPLINE_WEB + 0.2, z=z_web - 0.1))
    hub = hub.cut(cz(SPLINE_BORE_D / 2, SPLINE_DEPTH + 0.1, z=L - SPLINE_DEPTH))
    lead = cq.Workplane('XY').add(cq.Solid.makeCone(SPLINE_BORE_D / 2, SPLINE_BORE_D / 2 + 0.5, 0.5)).translate((0, 0, L - 0.5))
    hub = hub.cut(lead)                                      # lead-in for the spline
    hub = hub.cut(bx(-h - 0.4, h + 0.4, -h - 0.4, h + 0.4, -0.1, 0.4))   # relief for the elephant foot at the tenon mouth
    return hub


# ====================== SLIDE GATE ======================
def slide_gate():
    """Blade slides along +X to open.  Pipe axis = Z, bore centre at the origin.

    Layers: base (z<-gap) / frame (-gap..gap, hard stop + blade rails + pinion pocket) /
    roof (z>gap, carries the pinion bearing and the servo pod).
    """
    gap = (BLADE_THICK + SLOT_Z_CLEARANCE) / 2.0
    bore = FLOW_D / 2.0
    socket_r = (PIPE_OD + SOCKET_DIAMETER_CLEARANCE) / 2.0
    nozzle_r = socket_r + NOZZLE_WALL
    travel = FLOW_D + SEAL_OVERLAP + OPEN_CLEARANCE
    rp = TEETH_N * MODULE / 2.0
    ro = rp + MODULE
    pitch = math.pi * MODULE
    sweep = math.degrees(travel / rp)
    s = SLIDE_SERVO
    assert sweep <= s['sweep_max_deg'], 'pinion too small: %.0f deg of servo needed' % sweep

    # ---- blade in CLOSED pose; rack on the -Y edge
    bx0 = -(bore + SEAL_OVERLAP)
    by = bore + SEAL_OVERLAP
    gear_x = bx0 + travel + RACK_END_MARGIN          # pitch point never runs off the rack
    bx1 = max(gear_x + RACK_END_MARGIN, bore + SEAL_OVERLAP)
    rack_pitch_y = -by - 1.25 * MODULE
    tip_y = rack_pitch_y - MODULE
    gear_y = rack_pitch_y - rp
    # ---- cavity in the frame = blade channel + pinion pocket
    cx0, cx1 = bx0 - END_POCKET, bx1 + travel + END_POCKET
    cy0, cy1 = tip_y - BLADE_SIDE_CLEARANCE, by + BLADE_SIDE_CLEARANCE
    pocket_r = ro + PINION_POCKET_CLEARANCE
    cav_sk = (cq.Sketch().push([((cx0 + cx1) / 2, (cy0 + cy1) / 2)]).rect(cx1 - cx0, cy1 - cy0)
              .reset().vertices().fillet(CAVITY_CORNER_R).reset()
              .push([(gear_x, gear_y)]).circle(pocket_r).clean())
    cav = _offset(_offset(_outer_wire(cav_sk), RAIL_END_R), -RAIL_END_R)   # round the rail ends
    outline = _offset(cav, RIM_WIDTH)
    assert nozzle_r <= min(-(cx0 - RIM_WIDTH), cy1 + RIM_WIDTH, -(cy0 - RIM_WIDTH)), 'nozzle overhangs the plates'

    z_b0 = -gap - PLATE_THICK            # outer face of the base
    z_r1 = gap + PLATE_THICK             # outer face of the roof
    base = _prism(outline, z_b0, PLATE_THICK)
    frame = _prism(outline, -gap, 2 * gap).cut(_prism(cav, -gap - 0.1, 2 * gap + 0.2))
    roof = _prism(outline, gap, PLATE_THICK)

    # ---- case screws: lugs outside the gasket line (4 corners, 2 on the long edge, 2 on the pocket)
    eo = RIM_WIDTH + EAR_OFFSET
    k = (CAVITY_CORNER_R + eo) / math.sqrt(2) - CAVITY_CORNER_R
    screws_xy = [(cx0 - k, cy1 + k), (cx1 + k, cy1 + k), (cx0 - k, cy0 - k), (cx1 + k, cy0 - k),
                 (cx0 + (cx1 - cx0) / 3, cy1 + eo), (cx0 + 2 * (cx1 - cx0) / 3, cy1 + eo)]
    for ang in (225.0, 315.0):
        a = math.radians(ang)
        screws_xy.append((gear_x + (pocket_r + eo) * math.cos(a), gear_y + (pocket_r + eo) * math.sin(a)))
    base_ear_t = M3_INSERT_DEPTH + 2.5   # insert pressed from below, pulled against a 2.5 mm shoulder
    for ex, ey in screws_xy:
        base = base.union(cz(EAR_R, base_ear_t, ex, ey, -gap - base_ear_t))
        frame = frame.union(cz(EAR_R, 2 * gap, ex, ey, -gap))
        roof = roof.union(cz(EAR_R, PLATE_THICK, ex, ey, gap))

    # ---- pipe sockets
    base = base.union(cz(nozzle_r, SOCKET_DEPTH, z=z_b0 - SOCKET_DEPTH))
    roof = roof.union(cz(nozzle_r, SOCKET_DEPTH, z=z_r1))

    # ---- dust clean-out: slot in one plate at the far end of the blade pocket + TPU plug
    co_side = CLEANOUT_SIDE.upper()
    assert co_side in ('BASE', 'ROOF', 'NONE')
    ym = (cy0 + cy1) / 2
    if co_side != 'NONE':
        assert CLEANOUT_LEN <= (cy1 - cy0) - 8.0, 'clean-out slot wider than the blade pocket'
        sx1 = cx1 - 0.5                               # slot ends just before the end wall
        sxm = sx1 - CLEANOUT_W / 2
        sgn = -1 if co_side == 'BASE' else 1          # outward direction of that plate
        z_face = z_b0 if co_side == 'BASE' else z_r1  # its outer face
        z_in = sgn * gap                              # its inner face
        assert CLEANOUT_PLUG in ('CAP', 'CORD', 'TPU')
        collar_h = CLEANOUT_CAP_COLLAR_H if CLEANOUT_PLUG == 'CAP' else CLEANOUT_COLLAR_H
        z_col = z_face + sgn * collar_h               # outer end of the collar
        cw = CLEANOUT_COLLAR_W
        def stadium(length, width, za, zb):
            lo, hi = min(za, zb), max(za, zb)
            return (cq.Workplane('XY').center(sxm, ym).slot2D(length, width, 90)
                    .extrude(hi - lo).translate((0, 0, lo)))
        collar = stadium(CLEANOUT_LEN + 2 * cw, CLEANOUT_W + 2 * cw, z_face - sgn * 0.01, z_col)
        if co_side == 'BASE':
            base = base.union(collar)
        else:
            roof = roof.union(collar)

    # ---- drive stack above the roof (all heights follow the servo parameters)
    z_bb = z_r1 + BEARING_BOSS_H                 # top of the pinion bearing boss
    z_hb = z_bb + HUB_END_GAP                    # hub bottom (socket opening)
    z_ht = z_hb + s['hub_len']                   # hub top = horn face
    z_ear = z_ht + s['horn_face_from_ear']       # servo ears rest here = cap top
    z_cap0 = z_ear - CAP_THICK                   # cap underside = top of the pod wall
    z_tb = z_bb + 0.5                            # tenon starts
    z_tt = z_hb + s['hub_socket_depth'] - HUB_END_GAP   # tenon ends short of the socket bottom

    # ---- servo pod on the roof: round horn chamber + tail under the far servo ear
    f = SERVO_FIT
    ebr, dys = s['ear_boss_r'], s['hole_dy']
    dy_max = max(abs(v) for v in dys)
    u_mid = s['body_l'] / 2 - s['shaft_offset']             # body centre along the long axis (+X)
    u_near, u_far = u_mid - s['hole_spacing'] / 2, u_mid + s['hole_spacing'] / 2
    # round chamber: horn sweep, and the bosses under the near ear
    r1i = max(s['horn_sweep_r'] + 1.0, math.hypot(u_near, dy_max) + ebr + 0.3)
    r1 = r1i + POD_WALL
    # tail: far end of the body and the bosses under the far ear
    r2i = max(7.6, s['body_w'] / 2 + f + 0.6, dy_max + ebr + 0.3)
    d2 = max(u_far - math.sqrt((r2i - ebr - 0.5) ** 2 - dy_max ** 2),
             s['body_l'] - s['shaft_offset'] + f - math.sqrt(r2i ** 2 - (s['body_w'] / 2 + f) ** 2))
    r2 = r2i + POD_WALL
    g = (gear_x, gear_y)
    pod_h = z_cap0 - z_r1
    pod = teardrop(r1, r2, d2, g, z_r1, pod_h)
    tangent_deg = math.degrees(math.acos((r1 - r2) / d2))
    post_xy = []
    for ang in (max(75.0, tangent_deg + 6), 180.0, min(285.0, 354 - tangent_deg)):
        a = math.radians(ang)
        post_xy.append((gear_x + (r1 + POST_OFFSET) * math.cos(a), gear_y + (r1 + POST_OFFSET) * math.sin(a)))
    for px, py in post_xy:
        pod = pod.union(cz(POST_R, pod_h, px, py, z_r1))
    pod = pod.cut(teardrop(r1i, r2i, d2, g, z_r1 - 0.1, pod_h + 0.2))
    # pod floor: a big servo pod overhangs the roof plate, so it gets its own floor (prints on the bed)
    pod = pod.union(teardrop(r1, r2, d2, g, gap, PLATE_THICK + 0.01))
    for px, py in post_xy:
        pod = pod.union(cz(POST_R, PLATE_THICK + 0.01, px, py, gap))
    roof = roof.union(pod)
    roof = roof.union(cz(PINION_SHAFT_D / 2 + 3.5, BEARING_BOSS_H + 0.01, gear_x, gear_y, z_r1 - 0.01))
    pod_clear = min([math.hypot(*g) - r1] + [math.hypot(px, py) - POST_R for px, py in post_xy]) - nozzle_r
    assert pod_clear >= SLIDE_POD_PIPE_CLEAR_MIN, 'servo pod only %.1f mm from the pipe socket' % pod_clear

    # ---- cap = servo mounting plate
    cap = teardrop(r1, r2, d2, g, z_cap0, CAP_THICK)
    for px, py in post_xy:
        cap = cap.union(cz(POST_R, CAP_THICK, px, py, z_cap0))
    for u in (u_near, u_far):
        for dy in dys:
            cap = cap.union(cz(ebr, EAR_BOSS_H + 0.01, gear_x + u, gear_y + dy, z_cap0 - EAR_BOSS_H))

    # ================= all cuts AFTER all unions =================
    base = base.cut(cz(bore, PLATE_THICK + 0.2, z=z_b0 - 0.1))
    base = base.cut(cz(socket_r, SOCKET_DEPTH + 0.1, z=z_b0 - SOCKET_DEPTH - 0.1))
    roof = roof.cut(cz(bore, PLATE_THICK + 0.2, z=gap - 0.1))
    roof = roof.cut(cz(socket_r, SOCKET_DEPTH + 0.1, z=z_r1))
    roof = roof.cut(cz(PINION_SHAFT_D / 2 + PINION_SHAFT_CLEAR, z_bb - gap + 0.2, gear_x, gear_y, gap - 0.1))
    for px, py in post_xy:
        roof = roof.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, px, py, z_cap0 - M3_INSERT_DEPTH))
        cap = cap.cut(cz(M3_HOLE_D / 2, CAP_THICK + 0.2, px, py, z_cap0 - 0.1))
    for ex, ey in screws_xy:
        roof = roof.cut(cz(M3_HOLE_D / 2, PLATE_THICK + 0.2, ex, ey, gap - 0.1))
        frame = frame.cut(cz(M3_HOLE_D / 2, 2 * gap + 0.2, ex, ey, -gap - 0.1))
        base = base.cut(cz(M3_HOLE_D / 2, base_ear_t + 0.2, ex, ey, -gap - base_ear_t - 0.1))
        base = base.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, ex, ey, -gap - base_ear_t - 0.1))
    plug = probe = None
    if co_side != 'NONE':
        slot = stadium(CLEANOUT_LEN, CLEANOUT_W, z_in - sgn * 0.1, z_col + sgn * 0.1)
        if co_side == 'BASE':
            base = base.cut(slot)
        else:
            roof = roof.cut(slot)
        i = CLEANOUT_PLUG_INTERFERENCE
        z_fl = z_col + sgn * CLEANOUT_PLUG_FLANGE_T
        # stem stops 0.4 mm short of the blade slot; the flange is the positive stop on the collar
        plug_cord = None
        if CLEANOUT_PLUG == 'TPU':
            plug = stadium(CLEANOUT_LEN + i, CLEANOUT_W + i, z_in + sgn * 0.4, z_col + sgn * 0.01)
            plug = plug.union(stadium(CLEANOUT_LEN + 2 * cw, CLEANOUT_W + 2 * cw, z_col, z_fl))
            plug = plug.union(bx(sx1, cx1 + RIM_WIDTH + 4.5, ym - 6, ym + 6, min(z_col, z_fl), max(z_col, z_fl)))  # pull tab
        elif CLEANOUT_PLUG == 'CAP':
            # cap, built in its print frame: ceiling on z = 0..tt, skirt above it, then placed over the collar
            tt, c, wall = CLEANOUT_CAP_TOP_T, CLEANOUT_PLUG_CLEAR, CLEANOUT_CAP_WALL
            gd = TPU_FILAMENT_DIAMETER - c - CLEANOUT_CORD_SQUEEZE # groove depth: cord stands c + squeeze proud
            gh = CLEANOUT_CORD_GROOVE_H
            skirt = collar_h - 0.5                                 # skirt ends 0.5 mm short of the plate
            il, iw = CLEANOUT_LEN + 2 * cw + 2 * c, CLEANOUT_W + 2 * cw + 2 * c      # inside of the skirt
            zg = tt + 1.2                                          # groove starts 1.2 mm below the collar top
            assert wall - gd >= 1.5, 'clean-out cap wall too thin behind the cord groove'
            assert zg + gh + gd <= tt + skirt - 0.8, 'clean-out collar too low for the cord groove'
            def lstad(length, width, za, h, taper=0):
                w = cq.Workplane('XY').center(sxm, ym).slot2D(length, width, 90)
                return (w.extrude(h, taper=taper) if taper else w.extrude(h)).translate((0, 0, za))
            local = lstad(il + 2 * wall, iw + 2 * wall, 0, tt + skirt)
            local = local.union(bx(sxm + iw / 2, sxm + iw / 2 + wall + 7.0, ym - 6, ym + 6, 0, tt))   # pull tab
            local = local.cut(lstad(il, iw, tt, skirt + 1))
            # groove in the skirt: flat ring gh high, then a 45 deg wall back in (prints without support)
            local = local.cut(lstad(il + 2 * gd, iw + 2 * gd, zg, gh))
            local = local.cut(lstad(il + 2 * gd, iw + 2 * gd, zg + gh - 0.01, gd, taper=45))
            proud = c + CLEANOUT_CORD_SQUEEZE
            cord_l = (lstad(il + 2 * gd, iw + 2 * gd, zg + (gh - TPU_FILAMENT_DIAMETER) / 2, TPU_FILAMENT_DIAMETER)
                      .cut(lstad(il - 2 * proud, iw - 2 * proud, zg - 0.2, gh + 0.4)))
            z_fl = z_col + sgn * tt
            def place(obj):                                        # print frame -> gate: ceiling outside, skirt inwards
                if sgn < 0:
                    return obj.translate((0, 0, z_fl))
                return obj.rotate((0, ym, 0), (1, ym, 0), 180).translate((0, 0, z_fl))
            plug, plug_cord = place(local), place(cord_l)
        else:
            # rigid plug, built in its print frame: flange on z = 0..ft, stem above it, then placed in the gate
            ft = CLEANOUT_PLUG_FLANGE_T
            c = CLEANOUT_PLUG_CLEAR
            depth = abs(z_col - z_in)                              # collar top -> blade slot
            gd = TPU_FILAMENT_DIAMETER - c - CLEANOUT_CORD_SQUEEZE # groove depth: cord stands c + squeeze proud
            gh = CLEANOUT_CORD_GROOVE_H
            sl, sw = CLEANOUT_LEN - 2 * c, CLEANOUT_W - 2 * c      # stem outline
            assert sw - 2 * gd >= 3.0, 'clean-out plug stem too thin for the cord groove'
            zg = ft + depth / 2 - gh / 2                           # groove sits half-way down the slot
            assert zg + gh + gd <= ft + depth - 0.4 - 0.8, 'clean-out slot too shallow for the cord groove'
            def lstad(length, width, za, h, taper=0):
                w = cq.Workplane('XY').center(sxm, ym).slot2D(length, width, 90)
                return (w.extrude(h, taper=taper) if taper else w.extrude(h)).translate((0, 0, za))
            local = lstad(CLEANOUT_LEN + 2 * cw, CLEANOUT_W + 2 * cw, 0, ft)
            local = local.union(bx(sx1, cx1 + RIM_WIDTH + 4.5, ym - 6, ym + 6, 0, ft))             # pull tab
            local = local.union(lstad(sl, sw, ft - 0.01, depth - 0.4 + 0.01))
            # groove: flat-bottomed ring gh high, then a 45 deg wall back out to the stem (prints without support)
            local = local.cut(lstad(sl + 1, sw + 1, zg, gh).cut(lstad(sl - 2 * gd, sw - 2 * gd, zg - 0.1, gh + 0.2)))
            local = local.cut(lstad(sl + 1, sw + 1, zg + gh - 0.01, gd)
                              .cut(lstad(sl - 2 * gd, sw - 2 * gd, zg + gh - 0.02, gd + 0.04, taper=-45)))
            proud = c + CLEANOUT_CORD_SQUEEZE
            cord_l = (lstad(sl + 2 * proud, sw + 2 * proud, zg + (gh - TPU_FILAMENT_DIAMETER) / 2, TPU_FILAMENT_DIAMETER)
                      .cut(lstad(sl - 2 * gd, sw - 2 * gd, zg - 0.2, gh + 0.4)))
            def place(obj):                                        # print frame -> gate: flange outside, stem inwards
                if sgn < 0:
                    return obj.translate((0, 0, z_fl))
                return obj.rotate((0, ym, 0), (1, ym, 0), 180).translate((0, 0, z_fl))
            plug, plug_cord = place(local), place(cord_l)
        probe = stadium(CLEANOUT_LEN - 0.6, CLEANOUT_W - 0.6, z_in - sgn * 1.0, z_col + sgn * 1.0)
    # servo window + ear screw pilots in the cap (the window also trims the ear bosses)
    cap = cap.cut(bx(gear_x - s['shaft_offset'] - f, gear_x + s['body_l'] - s['shaft_offset'] + f,
                     gear_y - s['body_w'] / 2 - f, gear_y + s['body_w'] / 2 + f,
                     z_cap0 - EAR_BOSS_H - 0.1, z_ear + 0.1))
    if s.get('ear_rib'):          # grooves for the ear ribs
        rw, rh = s['ear_rib']
        ee = (s['ear_span'] - s['body_l']) / 2
        for xa, xb in ((-s['shaft_offset'] - ee - 0.6, -s['shaft_offset'] + 0.5),
                       (s['body_l'] - s['shaft_offset'] - 0.5, s['body_l'] - s['shaft_offset'] + ee + 0.6)):
            cap = cap.cut(bx(gear_x + xa, gear_x + xb, gear_y - rw / 2 - 0.35, gear_y + rw / 2 + 0.35,
                             z_ear - rh - 0.4, z_ear + 0.1))
    for u in (u_near, u_far):
        for dy in dys:
            cap = cap.cut(cz(s['ear_screw_pilot_d'] / 2, CAP_THICK + EAR_BOSS_H + 0.2,
                             gear_x + u, gear_y + dy, z_cap0 - EAR_BOSS_H - 0.1))
            if s.get('ear_insert'):                 # insert pressed in from the ear side
                cap = cap.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, gear_x + u, gear_y + dy, z_ear - M3_INSERT_DEPTH))
    # TPU cord grooves: base inner face and frame top face (both face up during assembly)
    d_in = (RIM_WIDTH - GASKET_GROOVE_WIDTH) / 2
    def ring(da, db, z0, h):
        return _prism(_offset(cav, db), z0, h).cut(_prism(_offset(cav, da), z0 - 0.05, h + 0.1))
    base = base.cut(ring(d_in, d_in + GASKET_GROOVE_WIDTH, -gap - GASKET_GROOVE_DEPTH, GASKET_GROOVE_DEPTH + 0.05))
    frame = frame.cut(ring(d_in, d_in + GASKET_GROOVE_WIDTH, gap - GASKET_GROOVE_DEPTH, GASKET_GROOVE_DEPTH + 0.05))
    g_in = d_in + (GASKET_GROOVE_WIDTH - TPU_FILAMENT_DIAMETER) / 2
    gasket_base = ring(g_in, g_in + TPU_FILAMENT_DIAMETER, -gap - GASKET_GROOVE_DEPTH, TPU_FILAMENT_DIAMETER)
    gasket_frame = ring(g_in, g_in + TPU_FILAMENT_DIAMETER, gap - GASKET_GROOVE_DEPTH, TPU_FILAMENT_DIAMETER)

    # ---- blade with rack
    blade = (cq.Workplane('XY').sketch().push([((bx0 + bx1) / 2, 0)]).rect(bx1 - bx0, 2 * by)
             .reset().vertices().fillet(BLADE_CORNER_R).finalize()
             .extrude(BLADE_THICK).translate((0, 0, -BLADE_THICK / 2)))
    root_half = (math.pi * MODULE / 2 - RACK_BACKLASH) / 2 + 1.25 * MODULE * math.tan(math.radians(PRESSURE_ANGLE_DEG))
    rack_centers = []
    for j in range(-80, 80):
        x = gear_x + (j + 0.5) * pitch       # a rack GAP is centred on the pinion at CLOSED
        if bx0 + BLADE_CORNER_R + root_half <= x <= bx1 - BLADE_CORNER_R - root_half:
            rack_centers.append(x)
            tooth = (cq.Workplane('XY').polyline(rack_tooth_polygon(x, rack_pitch_y)).close()
                     .extrude(BLADE_THICK).translate((0, 0, -BLADE_THICK / 2)))
            blade = blade.union(tooth)
    assert min(rack_centers) < gear_x - travel and max(rack_centers) > gear_x, 'rack too short'

    # ---- pinion: gear + shaft through the roof + square tenon (passes the roof hole)
    af = s['tenon_af']
    assert af * math.sqrt(2) <= PINION_SHAFT_D + 1e-6, 'pinion shaft too thin for the square tenon'
    pinion = (cq.Workplane('XY').polyline(involute_gear_profile()).close()
              .extrude(BLADE_THICK).translate((0, 0, -BLADE_THICK / 2)))
    pinion = pinion.union(cz(PINION_SHAFT_D / 2, z_tb - BLADE_THICK / 2 + 0.1, z=BLADE_THICK / 2 - 0.1))
    pinion = pinion.union(bx(-af / 2, af / 2, -af / 2, af / 2, z_tb - 0.1, z_tt))

    # ---- reference servo (shaft down) and horn
    z_ct = z_ear - s['ear_below_top']
    servo = servo_ref(s).rotate((0, 0, 0), (1, 0, 0), 180).translate((gear_x, gear_y, z_ct))
    horn = horn_ref(s).rotate((0, 0, 0), (1, 0, 0), 180).translate((gear_x, gear_y, z_ct))
    hub0 = horn_hub(s)

    def pose(frac):
        """Moving parts at `frac` of the stroke (0 = closed, 1 = open)."""
        theta = math.degrees(frac * travel / rp)
        return {'blade': blade.translate((frac * travel, 0, 0)),
                # the rack is on +Y of the pinion: +X travel = clockwise seen from +Z
                'pinion': pinion.rotate((0, 0, 0), (0, 0, 1), -theta).translate((gear_x, gear_y, 0)),
                'hub': hub0.rotate((0, 0, 0), (0, 0, 1), -theta).translate((gear_x, gear_y, z_hb))}

    printables = {'slide_base': base, 'slide_frame': frame, 'slide_roof': roof,
                  'slide_blade_rack': blade, 'slide_pinion': pinion, 'slide_servo_cap': cap,
                  'slide_horn_hub': hub0}
    print_map = {'base': 'slide_base', 'frame': 'slide_frame', 'roof': 'slide_roof', 'blade': 'slide_blade_rack',
                 'pinion': 'slide_pinion', 'cap': 'slide_servo_cap', 'hub': 'slide_horn_hub'}
    scene = {'base': base, 'gasket_base': gasket_base, 'frame': frame, 'gasket_frame': gasket_frame,
             **pose(FRACTION), 'roof': roof, 'cap': cap, 'servo': servo, 'horn': horn}
    if plug is not None:
        plug_name = {'TPU': 'slide_cleanout_plug_TPU', 'CORD': 'slide_cleanout_plug', 'CAP': 'slide_cleanout_cap'}[CLEANOUT_PLUG]
        printables[plug_name] = plug
        print_map['plug'] = plug_name
        scene['plug'] = plug
        if plug_cord is not None:
            scene['gasket_plug'] = plug_cord
    head_r = M3_HEAD_D / 2
    screws = [{'name': 'case M3x16 @(%.0f,%.0f)' % (ex, ey), 'head': (ex, ey, z_r1), 'axis': (0, 0, -1), 'len': 16.0}
              for ex, ey in screws_xy]
    screws += [{'name': 'cap M3x8 @(%.0f,%.0f)' % (px, py), 'head': (px, py, z_ear), 'axis': (0, 0, -1), 'len': 8.0}
               for px, py in post_xy]
    meta = {'pose': pose, 'screws': screws, 'travel': travel, 'servo_sweep_deg': sweep,
            'pinion_center': g, 'pod_to_pipe_socket_mm': pod_clear, 'rack_teeth': len(rack_centers),
            'nozzle_r': nozzle_r, 'z_range': (z_b0 - SOCKET_DEPTH, z_ear + s['body_h'] - s['ear_below_top']), 'servo': s['name'],
            'head_r': head_r, 'pipe_z': (z_b0 - SOCKET_DEPTH, z_r1),
            'cleanout_side': None if plug is None else co_side.lower(), 'cleanout_probe': probe,
            'print_map': print_map}
    return printables, scene, meta


# ====================== BUTTERFLY ======================
def butterfly_gate():
    """Air along X, shaft along +Y, clamshell split at X=0 through pipe, bearing and servo pod.

    The rotor is laid into the left half together with the servo; the right half closes
    over them.  Servo long axis = X (across the split), so each half holds one ear in a pocket.
    """
    bore = FLOW_D / 2.0
    socket_r = (PIPE_OD + SOCKET_DIAMETER_CLEARANCE) / 2.0
    nozzle_r = socket_r + NOZZLE_WALL
    half = BFLY_CENTER_HALF + SOCKET_DEPTH
    B = BFLY_BLOCK_HALF
    rs = ROTOR_SHAFT_D / 2
    rbr = rs + BEARING_CLEARANCE / 2
    hf = TENON_AF / 2                    # rotor print plane: x = -hf (shaft flat, disc face, tenon face)
    assert hf < rs
    if BFLY_SEAL == 'RIM':
        disc_r = bore - SEAL_PROTRUDE + SEAL_INTERFERENCE     # sphere radius: the rim keeps it at every angle
        assert SEAL_PROTRUDE - SEAL_INTERFERENCE >= 0.2, 'disc rim would rub the bore wall'
        assert 0.2 <= SEAL_PROTRUDE <= TPU_FILAMENT_DIAMETER / 2, 'cord must sit more than half-way in its groove'
    else:
        disc_r = bore - DISC_RADIAL_GAP
        assert math.hypot(disc_r, hf) + 0.1 <= bore, 'offset disc rubs the bore while turning'
    flange_r = nozzle_r + BFLY_FLANGE_EXTRA
    g_ro = flange_r - 2.0
    g_ri = g_ro - GASKET_GROOVE_WIDTH
    blind_y = -(g_ri - 1.9)              # blind bearing ends INSIDE the gasket ring
    assert -blind_y - bore >= 3.0
    lug_c = flange_r + 3.0
    so, L, W, H = SERVO_SHAFT_OFFSET, SERVO_BODY_L, SERVO_BODY_W, SERVO_BODY_H
    ee = (SERVO_EAR_SPAN - L) / 2
    f = SERVO_FIT

    # ---- stations along the shaft (+Y)
    y_p0 = flange_r + BFLY_POD_GAP       # pod outer wall
    y_c0 = y_p0 + POD_WALL               # hub chamber starts
    y_col0 = y_c0 + 0.25                 # rotor thrust collar (axial location, with the blind end)
    y_col1 = y_col0 + ROTOR_COLLAR_T
    y_hb = y_col1 + HUB_END_GAP          # hub bottom
    y_t1 = y_hb + HUB_SOCKET_DEPTH - HUB_END_GAP   # tenon end
    y_ht = y_hb + HUB_LEN                # horn face
    y_e = y_ht + SERVO_HORN_FACE_FROM_EAR    # ear face, shaft side
    y_ct = y_e - SERVO_EAR_BELOW_TOP     # servo case top
    y_base = y_ct + H                    # servo base
    y_c1 = y_base + BFLY_CABLE_GAP
    y_p1 = y_c1 + POD_WALL
    # ---- hub chamber section (X-Z): circle + 45 deg roof with a short flat = prints unsupported
    r_ch = HORN_SWEEP_R + 1.0
    flat = 4.5
    q = r_ch / math.sqrt(2)
    ch_x = r_ch * math.sqrt(2) - flat
    X1, Z1 = ch_x + POD_WALL, r_ch + POD_WALL
    xl = -(so + ee + f + 0.25 + POD_WALL)
    xr = (L - so) + ee + f + 0.25 + POD_WALL
    Z2 = W / 2 + f + POD_WALL
    assert xr <= half and X1 <= half

    # ---- one solid, split only after all cuts
    case = cx(nozzle_r, 2 * half, x=-half)
    case = case.union(cx(flange_r, 2 * B, x=-B))
    lugs = [(lug_c * math.cos(math.radians(a)), lug_c * math.sin(math.radians(a))) for a in (45, 135, 225, 315)]
    for y, z in lugs:                                    # on the diagonals: inside the flange's bounding box
        case = case.union(cx(BFLY_LUG_R, 2 * B, x=-B, y=y, z=z))
    case = case.union(bx(-B, B, bore, y_c0, -BFLY_NECK_HALF_W, BFLY_NECK_HALF_W))     # neck = long bearing
    case = case.union(bx(-X1, X1, y_p0, y_ct, -Z1, Z1))                               # hub chamber housing
    # servo housing: starts 2 walls before the case top so it overlaps the hub chamber housing --
    # the servo pocket is wider than that housing and would otherwise open a slit along the step
    case = case.union(bx(xl, xr, y_ct - 2 * POD_WALL, y_p1, -Z2, Z2))
    pod_lugs = [(y_base - 6.0, s * (Z2 + 4.2)) for s in (-1, 1)]
    for y, z in pod_lugs:
        s = 1 if z > 0 else -1
        case = case.union(cx(4.6, 2 * B, x=-B, y=y, z=z))
        case = case.union(bx(-B, B, y - 4.6, y + 4.6, min(s * (Z2 - 0.5), z), max(s * (Z2 - 0.5), z)))

    case = case.cut(cx(bore, 2 * half + 0.2, x=-half - 0.1))
    case = case.cut(cx(socket_r, SOCKET_DEPTH + 0.1, x=-half - 0.1))
    case = case.cut(cx(socket_r, SOCKET_DEPTH + 0.1, x=BFLY_CENTER_HALF))
    octa = [(q, q), (ch_x, flat), (ch_x, -flat), (q, -q), (-q, -q), (-ch_x, -flat), (-ch_x, flat), (-q, q)]
    y_ch1 = y_ct - POD_WALL
    case = case.cut(cy(r_ch, y_ch1 - y_c0, y=y_c0).union(prism_y(octa, y_c0, y_ch1)))
    case = case.cut(bx(-so - f, L - so + f, y_ch1 - 0.1, y_c1, -W / 2 - f, W / 2 + f))               # servo body
    for x0, x1 in ((-so - ee - f - 0.25, -so), (L - so, L - so + ee + f + 0.25)):
        case = case.cut(bx(x0, x1, y_e - 0.25, y_e + SERVO_EAR_T + 0.25, -W / 2 - f, W / 2 + f))      # ear pockets
    case = case.cut(bx(-so - f - 2.2, L - so + f + 2.2, y_base - 8.0, y_c1, -4.5, 4.5))             # cable, either end
    case = case.cut(bx(-1.6, 1.6, y_c1 - 0.1, y_p1 + 0.1, -4.5, 4.5))                               # cable exit on the split
    case = case.cut(cy(rbr, y_c0 + 0.1 - blind_y, y=blind_y))                                       # bearing bore

    # disc seal: cord groove in the bore wall on the split plane = a step on the bed face of each half
    seal = None
    if BFLY_SEAL == 'RIM':
        cord_r = TPU_FILAMENT_DIAMETER / 2
        seal_R = bore - SEAL_PROTRUDE + cord_r                # cord centre line
        gw = TPU_FILAMENT_DIAMETER - SEAL_AXIAL_SQUEEZE
        keep = rbr + SEAL_END_GAP                             # no groove this close to the shaft, at both ends
        seal_groove = (cx(seal_R + cord_r + 0.05, gw, x=-gw / 2).cut(cx(bore - 0.01, gw + 0.2, x=-gw / 2 - 0.1))
                       .cut(bx(-5, 5, -100, 100, -keep, keep)))
        case = case.cut(seal_groove)
        torus = cq.Workplane('XY').add(cq.Solid.makeTorus(seal_R, cord_r, cq.Vector(0, 0, 0), cq.Vector(1, 0, 0)))
        seal = torus.cut(bx(-5, 5, -100, 100, -keep - 0.3, keep + 0.3))

    # FACE seats: key slots in both socket floors (cut before the split; they open towards the socket = up in print)
    assert BFLY_SEAL in ('FACE', 'RIM', 'NONE')
    C = BFLY_CENTER_HALF
    if BFLY_SEAL == 'FACE':
        kw = SEAT_KEY_W / 2 + 0.2
        for sgn in (-1, 1):                 # -1 = left socket floor at x = -C, +1 = right at x = +C
            xa, xb = sorted((sgn * (C + 0.01), sgn * (C - SEAT_KEY_D)))
            for ys in (-1, 1):
                ya, yb = sorted((ys * (bore - 0.1), ys * (socket_r + 0.05)))
                case = case.cut(bx(xa, xb, ya, yb, -kw, kw))

    left = case.intersect(bx(-300, 0, -300, 300, -300, 300))
    right = case.intersect(bx(0, 300, -300, 300, -300, 300))
    for y, z in lugs + pod_lugs:
        left = left.cut(cx(M3_HOLE_D / 2, B + 0.2, x=-B - 0.1, y=y, z=z))
        right = right.cut(cx(M3_HOLE_D / 2, B + 0.2, x=-0.1, y=y, z=z))
        right = right.cut(cx(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 0.1, x=B - M3_INSERT_DEPTH, y=y, z=z))
    # C-ring cord groove in the right half; open only where the shaft enters the neck
    brk = bx(-1, 3, bore, flange_r + 1, -(rbr + 1.2), rbr + 1.2)
    groove = (cx(g_ro, GASKET_GROOVE_DEPTH + 0.05, x=-0.05)
              .cut(cx(g_ri, GASKET_GROOVE_DEPTH + 0.3, x=-0.15)).cut(brk))
    right = right.cut(groove)
    gm = (GASKET_GROOVE_WIDTH - TPU_FILAMENT_DIAMETER) / 2
    gasket = (cx(g_ro - gm, TPU_FILAMENT_DIAMETER, x=GASKET_GROOVE_DEPTH - TPU_FILAMENT_DIAMETER)
              .cut(cx(g_ri + gm, TPU_FILAMENT_DIAMETER + 0.2, x=GASKET_GROOVE_DEPTH - TPU_FILAMENT_DIAMETER - 0.1))
              .cut(brk.translate((-1, 0, 0))))

    # ---- rotor: offset disc + shaft + collar + square tenon, all resting on the plane x=-hf
    y_r0 = blind_y + 0.25
    if BFLY_SEAL == 'RIM':      # slice of a sphere, symmetric about the split plane, as thick as the tenon (hidden behind the shaft)
        rotor = cq.Workplane('XY').sphere(disc_r).intersect(bx(-hf, hf, -100, 100, -100, 100))
    else:
        rotor = cx(disc_r, DISC_THICK, x=-hf)
        rotor = rotor.faces('<X').chamfer(DISC_CHAMFER_BED).faces('>X').chamfer(DISC_CHAMFER_TOP)
        assert DISC_CHAMFER_BED + DISC_CHAMFER_TOP <= DISC_THICK - 1.0, 'disc rim: keep at least 1 mm of land'
        swept = max(math.hypot(hf, disc_r - DISC_CHAMFER_BED), math.hypot(hf - DISC_CHAMFER_BED, disc_r))
        assert bore - swept >= 0.45, 'offset disc: its far rim corner sweeps too close to the bore wall'
        assert disc_r - DISC_CHAMFER_BED >= bore - SEAT_FIT - SEAT_WALL / 2 + 0.2, 'seat cord would land on the disc chamfer'
    rotor = rotor.union(cy(rs - ROTOR_SHAFT_UNDERSIZE / 2, y_col1 - y_r0, y=y_r0))
    rotor = rotor.union(cy(ROTOR_COLLAR_D / 2, y_col1 - y_col0, y=y_col0))
    rotor = rotor.union(bx(-hf, hf, y_col1 - 0.05, y_t1, -hf, hf))
    rotor = rotor.cut(bx(-60, -hf, -100, 200, -60, 60))

    servo = mg90s().rotate((0, 0, 0), (1, 0, 0), 90).translate((0, y_ct, 0))     # shaft points to -Y
    horn = horn_ref().rotate((0, 0, 0), (1, 0, 0), 90).translate((0, y_ct, 0))
    hub0 = horn_hub().rotate((0, 0, 0), (1, 0, 0), -90).translate((0, y_hb, 0))

    def pose(frac):
        """Moving parts at `frac` of the stroke (0 = closed, 1 = open = 90 deg)."""
        ang = 90.0 * frac
        return {'rotor': rotor.rotate((0, 0, 0), (0, 1, 0), ang),
                'hub': hub0.rotate((0, 0, 0), (0, 1, 0), ang)}

    # ---- FACE seats: washer on the socket floor + half sleeve through the bore, cord on the end face
    def seat_insert(sgn):
        """sgn = -1: left insert, sleeve on z > 0, seat behind the -X face of the disc.
        sgn = +1: right insert, sleeve on z < 0, seat in front of the +X face."""
        r_so = bore - SEAT_FIT
        r_si = r_so - SEAT_WALL
        r_g = (r_so + r_si) / 2
        cord_r = TPU_FILAMENT_DIAMETER / 2
        x_disc = -hf if sgn < 0 else -hf + DISC_THICK            # disc face the cord touches
        x_face = x_disc + sgn * SEAT_CORD_PROUD                   # seat face of the sleeve
        xf = sgn * C                                              # socket floor
        def ring(r0, r1, xa, xb):
            xa, xb = sorted((xa, xb))
            return cx(r1, xb - xa, x=xa).cut(cx(r0, xb - xa + 0.2, x=xa - 0.1))
        zside = (bx(-100, 100, -100, 100, SEAT_ZMIN, 100) if sgn < 0 else bx(-100, 100, -100, 100, -100, -SEAT_ZMIN))
        # washer lip and keys reach 1 mm into the bore, but never closer than 0.4 mm to the rim of the OPEN disc
        # (on a large pipe the disc edge is nearly straight there and would touch them)
        r_lip = min(r_so, max(r_so - 1.0, math.sqrt(max(disc_r ** 2 - C ** 2, 0.0)) + 0.4))
        r_key = min(r_so, max(r_so - 1.0, math.sqrt(max(disc_r ** 2 - (C - SEAT_KEY_D) ** 2, 0.0)) + 0.4))
        ins = ring(r_lip, socket_r - 0.2, xf, xf + sgn * SEAT_FLANGE_T)                           # washer
        # under the sleeve the washer must be as wide as the sleeve, or the sleeve prints in mid-air
        ins = ins.union(ring(r_si, socket_r - 0.2, xf, xf + sgn * SEAT_FLANGE_T).intersect(zside))
        ins = ins.union(ring(r_si, r_so, xf + sgn * 0.01, x_face).intersect(zside))               # half sleeve
        for ys in (-1, 1):                                                                         # keys
            ya, yb = sorted((ys * r_key, ys * (socket_r - 0.25)))
            xa, xb = sorted((xf + sgn * 0.01, xf - sgn * (SEAT_KEY_D - 0.2)))
            ins = ins.union(bx(xa, xb, ya, yb, -SEAT_KEY_W / 2, SEAT_KEY_W / 2))
        gd = TPU_FILAMENT_DIAMETER - SEAT_CORD_PROUD
        zg = (bx(-100, 100, -100, 100, SEAT_ZMIN + 1.0, 100) if sgn < 0 else bx(-100, 100, -100, 100, -100, -SEAT_ZMIN - 1.0))
        # the groove goes INTO the sleeve (towards the socket floor, +sgn), starting just outside the seat face
        ins = ins.cut(ring(r_g - SEAT_GROOVE_W / 2, r_g + SEAT_GROOVE_W / 2, x_face - sgn * 0.05, x_face + sgn * gd).intersect(zg))
        zc = (bx(-100, 100, -100, 100, -100, SEAT_ZMIN + 1.3) if sgn < 0 else bx(-100, 100, -100, 100, -SEAT_ZMIN - 1.3, 100))
        cord = (cq.Workplane('XY').add(cq.Solid.makeTorus(r_g, cord_r, cq.Vector(x_disc + sgn * cord_r, 0, 0), cq.Vector(1, 0, 0)))
                .cut(zc))
        assert disc_r >= r_g + cord_r, 'disc does not cover the seat cord'
        assert abs(x_face - xf) >= gd + 1.2, 'seat sleeve too short for the cord groove'
        return ins, cord

    printables = {'butterfly_half_left': left, 'butterfly_half_right': right, 'butterfly_rotor': rotor,
                  'butterfly_horn_hub': horn_hub(), 'butterfly_spline_hub': spline_hub()}
    print_map = {'left': 'butterfly_half_left', 'right': 'butterfly_half_right', 'rotor': 'butterfly_rotor',
                 'hub': 'butterfly_horn_hub'}
    scene = {'left': left, **pose(FRACTION), 'servo': servo, 'horn': horn, 'gasket': gasket, 'right': right}
    pipe_inset = 0.0
    if BFLY_SEAL == 'FACE':
        pipe_inset = SEAT_FLANGE_T
        for sgn, side in ((-1, 'left'), (1, 'right')):
            ins, cord = seat_insert(sgn)
            printables['butterfly_seat_' + side] = ins
            print_map['seat_' + side] = 'butterfly_seat_' + side
            scene['seat_' + side] = ins
            scene['gasket_seat_' + side] = cord
    if seal is not None:
        scene['gasket_seal'] = seal
    screws = [{'name': 'M3x14 @(y%.0f,z%.0f)' % (y, z), 'head': (-B, y, z), 'axis': (1, 0, 0), 'len': 14.0}
              for y, z in lugs + pod_lugs]
    if BFLY_SEAL == 'RIM':      # open strips between the cord ends and the shaft, at both shaft ends
        leak = 4 * (rbr + SEAL_END_GAP + 0.3 - rs) * SEAL_PROTRUDE / (math.pi * bore ** 2)
    elif BFLY_SEAL == 'FACE':   # rim gap between the two cord ends, at both shaft ends
        leak = 2 * (2 * math.asin((SEAT_ZMIN + 1.3) / bore) * bore) * (bore - disc_r) / (math.pi * bore ** 2)
    else:
        leak = 1.0 - (disc_r / bore) ** 2
    meta = {'pose': pose, 'screws': screws, 'leak_fraction_closed': leak, 'half_len': half,
            'pod_gap_mm': BFLY_POD_GAP, 'y_range': (-flange_r, y_p1), 'head_r': M3_HEAD_D / 2,
            'bearing_len': y_c0 - bore, 'print_map': print_map,
            'pod_y': (y_p0, y_c1, y_p1), 'flange_r': flange_r, 'pipe_inset': pipe_inset, 'seal': BFLY_SEAL}
    return printables, scene, meta


slide_parts, slide_scene, slide_meta = slide_gate()
butterfly_parts, butterfly_scene, butterfly_meta = butterfly_gate()
_socket_r = (PIPE_OD + SOCKET_DIAMETER_CLEARANCE) / 2.0
shared_parts = {'pipe_fit_coupon': cz(_socket_r + NOZZLE_WALL, 8).cut(cz(_socket_r, 8.3, z=-.1))}   # optional fit test

def is_reference(key):
    """Scene entries that are NOT printed: bought parts and the TPU cord."""
    return key in ('servo', 'horn') or key.startswith('gasket') or key.startswith('pipe')

PRINT_NOTES = {   # how to print each exported part
    'slide_base': 'inner (blade) face on the bed',
    'slide_frame': 'flat',
    'slide_roof': 'inner (blade) face on the bed',
    'slide_blade_rack': 'flat',
    'slide_pinion': 'gear on the bed, shaft up',
    'slide_servo_cap': 'top face on the bed',
    'slide_horn_hub': 'flange on the bed',
    'slide_cleanout_plug_TPU': 'TPU, flange on the bed',
    'slide_cleanout_plug': 'flange on the bed, stem up; a loop of TPU cord goes into the stem groove',
    'slide_cleanout_cap': 'ceiling on the bed, skirt up; a loop of TPU cord goes into the groove inside the skirt',
    'butterfly_half_left': 'split face on the bed',
    'butterfly_half_right': 'split face on the bed',
    'butterfly_rotor': 'shaft flat + disc face on the bed',
    'butterfly_horn_hub': 'flange on the bed (MG90S hub, NOT the same as slide_horn_hub)',
    'butterfly_spline_hub': 'ALTERNATIVE to butterfly_horn_hub + kit horn: square tenon socket on the bed, round spline socket up',
    'butterfly_seat_left': 'washer on the bed, sleeve and seat groove up; goes into the LEFT socket',
    'butterfly_seat_right': 'washer on the bed, sleeve and seat groove up; goes into the RIGHT socket',
    'pipe_fit_coupon': 'optional: test ring for the pipe socket fit',
}

def reference_pipes():
    """Pipes pushed fully into the sockets (wall from PIPE_OD / PIPE_ID)."""
    z0, z1 = slide_meta['pipe_z']
    def tube_z(za): return cz(PIPE_OD / 2, 30, z=za).cut(cz(PIPE_ID / 2, 30.2, z=za - .1))
    def tube_x(xa): return cx(PIPE_OD / 2, 30, x=xa).cut(cx(PIPE_ID / 2, 30.2, x=xa - .1))
    h = butterfly_meta['half_len']
    i = butterfly_meta['pipe_inset']         # the seat washers sit between the socket floor and the pipe end
    return ({'pipe_top': tube_z(z1), 'pipe_bottom': tube_z(z0 + SOCKET_DEPTH - 30)},
            {'pipe_in': tube_x(-h + SOCKET_DEPTH - 30 - i), 'pipe_out': tube_x(h - SOCKET_DEPTH + i)})


# ====================== self-test ======================
def _bb(o):
    return o.val().BoundingBox()

def interference(a, b):
    """Common volume of two parts in mm3 (0 when the bounding boxes do not even touch)."""
    p, q = _bb(a), _bb(b)
    if (p.xmax < q.xmin or q.xmax < p.xmin or p.ymax < q.ymin or q.ymax < p.ymin
            or p.zmax < q.zmin or q.zmax < p.zmin):
        return 0.0
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0

def _rod(p, axis, r, h):
    """Cylinder of radius r starting at p, running h along +/-X or +/-Z."""
    x, y, z = p
    if axis[2]:
        return cz(r, h, x, y, z if axis[2] > 0 else z - h)
    return cx(r, h, x if axis[0] > 0 else x - h, y, z)

def run_checks(tol=0.05, verbose=True):
    """Collisions over the stroke, assembly order, guidance and screw access for both gates.
    Returns the list of problems (empty = pass)."""
    problems, passed = [], []
    def note(ok, msg):
        (passed if ok else problems).append(msg)
    def collide(tag, parts, allowed=()):
        worst = 0.0
        for a, b in combinations(parts, 2):
            if frozenset((a, b)) in allowed:
                continue
            v = interference(parts[a], parts[b])
            worst = max(worst, v)
            if v > tol:
                problems.append('%s: %s x %s overlap %.2f mm3' % (tag, a, b, v))
        return worst
    def sweep(tag, movers, statics, direction, dist=60.0, step=2.5):
        bad = 0.0
        for i in range(1, int(dist / step) + 1):
            shift = tuple(c * i * step for c in direction)
            for m in movers.values():
                mm = m.translate(shift)
                for s in statics.values():
                    bad = max(bad, interference(mm, s))
        note(bad <= tol, 'assembly: %s (%.2f mm3)' % (tag, bad))
    def screw_check(tag, screws, parts, head_r):
        for s in screws:
            away = tuple(-c for c in s['axis'])
            access = _rod(s['head'], away, head_r + 0.3, 45.0)
            shank = _rod(s['head'], s['axis'], 1.4, s['len'] - 0.5)
            a = max(interference(access, p) for p in parts.values())
            b = max(interference(shank, p) for p in parts.values())
            note(a <= tol, '%s %s: head/driver access (%.1f mm3 blocked)' % (tag, s['name'], a))
            note(b <= tol, '%s %s: hole open over the screw length (%.1f mm3 blocked)' % (tag, s['name'], b))
    for name, part in {**slide_parts, **butterfly_parts, **shared_parts}.items():
        v = part.val()
        note(len(v.Solids()) == 1 and v.isValid(), 'part %s is one valid solid' % name)
    for gname, gparts in (('slide', slide_parts), ('butterfly', butterfly_parts)):
        if gname == 'butterfly' and FLOW_D > BFLY_MAX_FLOW:
            continue
        big, worst = [], (0.0, 0.0, '')
        for n, p in gparts.items():
            bbp = p.val().BoundingBox()
            d = sorted((bbp.xlen, bbp.ylen, bbp.zlen))
            worst = max(worst, (d[2], d[1], n))
            if d[2] > BED_SIZE + 0.01:
                big.append('%s %.0f mm' % (n, d[2]))
        note(not big, '%s: every part fits the %g mm bed (largest: %s, %.0f x %.0f mm)%s'
             % (gname, BED_SIZE, worst[2], worst[0], worst[1], '' if not big else ' -- TOO LARGE: ' + ', '.join(big)))
    sh = butterfly_parts['butterfly_spline_hub']
    shb = sh.val().BoundingBox()
    z_web = SPLINE_HUB_LEN - SPLINE_DEPTH - SPLINE_WEB
    note(abs(shb.zlen - SPLINE_HUB_LEN) < 0.01 and abs(shb.zmin) < 0.01 and shb.xlen <= 2 * HORN_SWEEP_R,
         'spline hub: %.1f mm long, d %.0f mm, fits the hub chamber (horn sweep d %.0f)' % (shb.zlen, shb.xlen, 2 * HORN_SWEEP_R))
    note((HUB_BODY_D - SPLINE_BORE_D) / 2 >= 3.0 and SPLINE_DEPTH >= 3.2 and 4.5 <= SPLINE_BORE_D <= 4.9,
         'spline hub: socket d %.1f x %.1f deep, %.1f mm of wall around it' % (SPLINE_BORE_D, SPLINE_DEPTH, (HUB_BODY_D - SPLINE_BORE_D) / 2))
    web = cz(SPLINE_HEAD_D / 2 - 0.1, SPLINE_WEB - 0.2, z=z_web + 0.1).cut(cz(SPLINE_SCREW_D / 2 + 0.1, SPLINE_WEB, z=z_web))
    note(interference(web, sh) >= 0.98 * web.val().Volume(), 'spline hub: %.1f mm web under the screw head' % SPLINE_WEB)
    axis = cz(SPLINE_SCREW_D / 2 - 0.1, SPLINE_HUB_LEN + 1, z=-0.5)
    note(interference(axis, sh) <= 0.01, 'spline hub: open along the axis (centre screw + screwdriver from the tenon side)')
    for gate, scene, parts, meta in (('slide', slide_scene, slide_parts, slide_meta),
                                     ('butterfly', butterfly_scene, butterfly_parts, butterfly_meta)):
        to_print = [k for k in scene if not is_reference(k)]
        missing = [k for k in to_print if meta['print_map'].get(k) not in parts]
        unused = sorted(set(parts) - set(meta['print_map'].values()) - ALTERNATIVE_PARTS)
        note(not missing and not unused, '%s: every printed part of the assembly is in the export set (%d parts)%s'
             % (gate, len(parts), '' if not (missing or unused) else ' missing %s, stray %s' % (missing, unused)))
    pipes_s, pipes_b = reference_pipes()
    fracs = (0.0, 0.25, 0.5, 0.75, 1.0)

    # ---------- slide ----------
    S, M = slide_scene, slide_meta
    static = {k: S[k] for k in ('base', 'frame', 'roof', 'cap', 'servo', 'horn')}
    static.update(pipes_s)
    ok_pairs = {frozenset(p) for p in (('servo', 'horn'), ('pipe_top', 'roof'), ('pipe_bottom', 'base'))}
    if M['cleanout_side']:
        host = M['cleanout_side']
        static['plug'] = S['plug']
        ok_pairs.add(frozenset(('plug', host)))          # TPU stem is an interference fit by design
        if 'gasket_plug' in S:                           # rigid plug with a cord: positive controls
            out = (0, 0, -1) if host == 'base' else (0, 0, 1)
            note(interference(S['plug'], S[host]) <= tol, 'slide: rigid clean-out plug has clearance in its slot')
            note(interference(S['gasket_plug'], S[host]) > tol, 'slide: plug cord is squeezed against the slot wall')
            note(interference(S['plug'].translate(tuple(12 * v for v in out)), S[host]) <= tol,
                 'slide: clean-out plug pulls straight out')
            note(interference(S['plug'].translate(tuple(-0.3 * v for v in out)), S[host]) > tol,
                 'slide: plug flange stops on the collar')
            note(all(interference(S['plug'].translate(d), S[host]) > tol for d in ((0.6, 0, 0), (0, 0.6, 0))),
                 'slide: plug stem is located by the slot')
        note(interference(M['cleanout_probe'], S[host]) <= tol and interference(M['cleanout_probe'], S['frame']) <= tol,
             'slide: clean-out slot is open from the outside into the blade pocket')
    before = len(problems)
    collide('slide static', static, ok_pairs)
    for fr in fracs:
        mv = M['pose'](fr)
        collide('slide @%.2f moving' % fr, mv)
        for k, v in mv.items():
            for sk, sv in static.items():
                x = interference(v, sv)
                if x > tol:
                    problems.append('slide @%.2f: %s x %s overlap %.2f mm3' % (fr, k, sk, x))
            for gk in ('gasket_base', 'gasket_frame'):
                if interference(v, S[gk]) > tol:
                    problems.append('slide @%.2f: %s touches %s' % (fr, k, gk))
    note(len(problems) == before, 'slide: no collisions at %d positions' % len(fracs))
    pitch_frac = math.pi * MODULE / M['travel']
    worst = max(interference(*[M['pose'](0.4 + pitch_frac * i / 12)[k] for k in ('blade', 'pinion')]) for i in range(12))
    note(worst <= tol, 'slide: rack/pinion mesh free through one tooth pitch (%.2f mm3)' % worst)
    mid = M['pose'](0.5)
    off_phase = M['pose'](0.5 + pitch_frac / 2)['pinion']        # positive control: teeth really engage
    note(interference(mid['blade'], off_phase) > tol, 'slide: rack and pinion are in mesh')
    for d in ((0, 0.6, 0), (0, -0.6, 0)):       # positive controls: the rails must stop the blade
        note(interference(mid['blade'].translate(d), S['frame']) > tol, 'slide: blade guided in Y (%+.1f)' % d[1])
    note(interference(mid['blade'].translate((0, 0, 0.4)), S['roof']) > tol
         and interference(mid['blade'].translate((0, 0, -0.4)), S['base']) > tol, 'slide: blade held in Z')
    for fr in (0.0, 1.0):                        # blade really closes / clears the bore
        b = M['pose'](fr)['blade']
        v = interference(b, cz(FLOW_D / 2, 2.0, z=-1.0))
        full = math.pi * (FLOW_D / 2) ** 2 * 2.0
        note(abs(v - (full if fr == 0 else 0.0)) < 1.0, 'slide: bore %s' % ('covered when closed' if fr == 0 else 'free when open'))
    mv = M['pose'](0.0)
    up = (0, 0, 1)
    sweep('frame onto base', {'frame': S['frame']}, {'base': S['base']}, up)
    sweep('blade into frame', {'blade': mv['blade']}, {k: S[k] for k in ('base', 'frame')}, up)
    sweep('pinion into pocket', {'pinion': mv['pinion']}, {'base': S['base'], 'frame': S['frame'], 'blade': mv['blade']}, up)
    sweep('roof over pinion shaft', {'roof': S['roof']}, {'base': S['base'], 'frame': S['frame'], 'blade': mv['blade'], 'pinion': mv['pinion']}, up)
    sweep('servo through cap window', {'servo': S['servo']}, {'cap': S['cap']}, up)
    sweep('cap unit onto pod and tenon', {'cap': S['cap'], 'servo': S['servo'], 'horn': S['horn'], 'hub': mv['hub']},
          {'roof': S['roof'], 'pinion': mv['pinion']}, up)
    screw_check('slide', M['screws'], {**static, **{k: mv[k] for k in mv}}, M['head_r'])

    # ---------- butterfly ----------
    S, M = butterfly_scene, butterfly_meta
    static = {k: S[k] for k in ('left', 'right', 'servo', 'horn', 'seat_left', 'seat_right') if k in S}
    static.update(pipes_b)
    ok_pairs = {frozenset(p) for p in (('servo', 'horn'), ('pipe_in', 'left'), ('pipe_out', 'right'))}
    before = len(problems)
    collide('butterfly static', static, ok_pairs)
    for fr in fracs:
        mv = M['pose'](fr)
        collide('butterfly @%.2f moving' % fr, mv)
        for k, v in mv.items():
            for sk, sv in list(static.items()) + [(g, S[g]) for g in S if g.startswith('gasket')]:
                x = interference(v, sv)
                if x > tol:
                    problems.append('butterfly @%.2f: %s x %s overlap %.2f mm3' % (fr, k, sk, x))
    note(len(problems) == before, 'butterfly: no collisions at %d positions (pipes ID %.1f included)' % (len(fracs), PIPE_ID))
    mv = M['pose'](0.0)
    if 'seat_left' in S:                         # FACE seats: positive controls
        over = mv['rotor'].rotate((0, 0, 0), (0, 1, 0), -1.5)        # 1.5 deg past closed
        for side in ('left', 'right'):
            note(interference(over, S['gasket_seat_' + side]) > tol, 'butterfly: closed disc lands on the %s seat cord' % side)
            cord = S['gasket_seat_' + side]
            buried = interference(cord, S['seat_' + side]) / cord.val().Volume()
            note(buried < 0.25, 'butterfly: %s seat insert has a groove for the cord (%.0f%% of the cord inside solid print)'
                 % (side, 100 * buried))
            ins = S['seat_' + side]
            note(max(interference(ins.rotate((0, 0, 0), (1, 0, 0), a), S[side]) for a in (6, -6)) > tol,
                 'butterfly: %s seat insert cannot turn (keys)' % side)
            sgn = -1 if side == 'left' else 1
            note(interference(ins.translate((-sgn * 0.5, 0, 0)), S[side]) > tol
                 and interference(ins.translate((sgn * 0.5, 0, 0)), pipes_b['pipe_in' if side == 'left' else 'pipe_out']) > tol,
                 'butterfly: %s seat insert is clamped between the socket floor and the pipe' % side)
            note(interference(ins.translate((sgn * 30, 0, 0)), S[side]) <= tol, 'assembly: %s seat insert drops in through the socket' % side)
            # printability: washer on the bed, sleeve up.  Walk up in 0.4 mm slices; every slice must lie on the one below
            b = _bb(ins)
            x_bed = b.xmin if sgn < 0 else b.xmax                 # pipe-side face of the washer = bed
            height = b.xmax - b.xmin
            def layer(h):
                xa = x_bed - sgn * h
                return ins.intersect(bx(min(xa, xa - sgn * 0.2), max(xa, xa - sgn * 0.2), -100, 100, -100, 100))
            worst, h = 0.0, 0.4
            while h < height - 0.2:
                hang = layer(h).cut(layer(h - 0.4).translate((-sgn * 0.4, 0, 0)))
                solids = hang.val().Solids() if hang.vals() else []
                worst = max(worst, sum(sd.Volume() for sd in solids) / 0.2)      # mm2 of unsupported area
                h += 0.4
            note(worst <= 1.0, 'print: %s seat insert has no material starting in mid-air (worst %.1f mm2)' % (side, worst))
    if 'gasket_seal' in S:                       # positive controls: the closed disc really reaches the cord
        note(all(interference(mv['rotor'].translate((0, 0, dz)), S['gasket_seal']) > tol for dz in (0.25, -0.25)),
             'butterfly: closed disc rim meets the seal cord (both arcs)')
        open_rotor = M['pose'](1.0)['rotor']
        note(max(interference(open_rotor.translate((0, 0, dz)), S[k]) for dz in (0.15, -0.15) for k in ('left', 'right')) <= tol,
             'butterfly: open disc keeps clear of the bore wall')
    # positive control: rotor located axially.  Towards the pipe the thrust collar stops it after 0.25 mm; towards
    # the servo it is held by the hub on the servo shaft, and at the latest by the disc rim after DISC_RADIAL_GAP.
    for dy in (DISC_RADIAL_GAP + 0.15, -0.5):
        hit = max(interference(mv['rotor'].translate((0, dy, 0)), S[k]) for k in ('left', 'right'))
        note(hit > tol, 'butterfly: rotor located axially (%+.2f)' % dy)
    # pod sealed: with the cable exit plugged, the space around the pod must split into
    # 'outside' and 'inside' (the inside reaches the duct only through the shaft bore)
    y_p0, y_c1, y_p1 = M['pod_y']
    shell = S['left'].union(S['right']).union(bx(-4, 4, y_p1 - 1.5, y_p1 + 1.0, -7, 7))
    bbs = _bb(shell)
    y_lo = M['flange_r'] + 1.0
    probe = bx(bbs.xmin - 2, bbs.xmax + 2, y_lo, bbs.ymax + 2, bbs.zmin - 2, bbs.zmax + 2).cut(shell)
    voids = len(probe.val().Solids())
    note(voids >= 2, 'butterfly: servo pod is sealed from the outside (%d separate air spaces)' % voids)
    out = (1, 0, 0)
    unit = {'rotor': mv['rotor'], 'hub': mv['hub'], 'servo': S['servo'], 'horn': S['horn']}
    sweep('rotor + servo unit into left half', unit, {'left': S['left']}, out)
    sweep('right half over rotor and servo', {'right': S['right']}, {**unit, 'left': S['left']}, out)
    screw_check('butterfly', M['screws'], {**static, **mv}, M['head_r'])

    if verbose:
        for m in passed:
            print('  ok   ', m)
        for m in problems:
            print('  FAIL ', m)
        print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not problems else 'FAIL', len(passed), len(problems)))
    return problems

def report():
    def size(parts):
        bbs = [_bb(p) for p in parts.values()]
        return tuple(round(max(getattr(b, a + 'max') for b in bbs) - min(getattr(b, a + 'min') for b in bbs), 1) for a in 'xyz')
    sm, bm = slide_meta, butterfly_meta
    print('SLIDE      envelope %s mm incl. servo (%s) | stroke %.1f mm = %.0f deg of servo | pod to pipe socket %.1f mm'
          % (size({k: v for k, v in slide_scene.items()}), sm['servo'], sm['travel'], sm['servo_sweep_deg'], sm['pod_to_pipe_socket_mm']))
    print('           clean-out: %s' % ('none' if not sm['cleanout_side'] else
          '%.0f x %.0f mm slot in the %s, %s' % (CLEANOUT_LEN, CLEANOUT_W, sm['cleanout_side'],
             {'TPU': 'printed TPU plug', 'CORD': 'rigid plug with a TPU cord', 'CAP': 'cap over the collar with a TPU cord'}[CLEANOUT_PLUG])))
    print('BUTTERFLY  envelope %s mm | closed leak %.1f%% of bore area | shaft bearing %.1f mm'
          % (size(butterfly_scene), 100 * bm['leak_fraction_closed'], bm['bearing_len']))
    if FLOW_D > BFLY_MAX_FLOW:
        print('           NOT EXPORTED at this pipe size: the MG90S is too weak for a %g mm disc' % FLOW_D)
    print('PIPE       %s: outer %g, inner %g, gate bore %g mm | pinion %d teeth' % (PIPE, PIPE_OD, PIPE_ID, FLOW_D, TEETH_N))
    need = slide_torque_needed(TEETH_N)
    print('SLIDE SERVO %s (%.0f kg*cm at 5 V, %s): needs about %.1f kg*cm against %g kPa -> %.1f x margin'
          % (SLIDE_SERVO['name'], SLIDE_SERVO['torque_kgcm'],
             'automatic pick' if SLIDE_SERVO_CHOICE.upper() == 'AUTO' else 'forced', need, VACUUM_KPA,
             SLIDE_SERVO['torque_kgcm'] / need))


# ====================== display / export ======================
PALETTE = {'base': 'lightgray', 'frame': 'tan', 'roof': 'skyblue', 'blade': 'gold', 'pinion': 'orange',
           'hub': 'limegreen', 'cap': 'mediumseagreen', 'servo': 'salmon', 'horn': 'white',
           'left': 'lightgray', 'right': 'skyblue', 'rotor': 'gold',
           'plug': 'dimgray', 'gasket': 'darkorange', 'gasket_base': 'darkorange', 'gasket_frame': 'darkorange', 'gasket_seal': 'orangered',
           'gasket_plug': 'orangered',
           'seat_left': 'mediumseagreen', 'seat_right': 'mediumseagreen',
           'gasket_seat_left': 'orangered', 'gasket_seat_right': 'orangered'}
EXPLODE_SLIDE = {'base': 0, 'gasket_base': .3, 'frame': 1, 'blade': 1.7, 'pinion': 2.3, 'gasket_frame': 1.3,
                 'roof': 3.2, 'hub': 4.4, 'horn': 4.8, 'cap': 5.6, 'servo': 6.6,       # along +Z
                 'plug': -1.2 if CLEANOUT_SIDE.upper() == 'BASE' else 4.2}
EXPLODE_BFLY = {'left': 0, 'rotor': 1.2, 'hub': 1.2, 'horn': 1.2, 'servo': 1.6, 'gasket': 2.2, 'gasket_seal': 2.0, 'right': 3.0,
                'seat_left': -1.6, 'gasket_seat_left': -1.2, 'seat_right': 4.6, 'gasket_seat_right': 4.2}  # along +X

def display_part(obj, name, rgb, shift, alpha=0.9):
    if 'show_object' not in globals():
        return
    show_object(obj.translate(shift), name=name, options={'color': rgb, 'alpha': alpha})

def unpack_scene(scene, dx, prefix, explode, axis):
    for k, v in scene.items():
        if k in ('servo', 'horn') and not SHOW_SERVOS:
            continue
        if k.startswith('gasket') and not SHOW_GASKETS:
            continue
        e = EXPLODE_MM * explode.get(k, 0) if EXPLODED else 0.0
        shift = (dx + e, 0, 0) if axis == 'x' else (dx, 0, e)
        display_part(v, '%s_%s' % (prefix, k), PALETTE.get(k, 'white'), shift, 0.45 if k == 'horn' else 0.9)

_pipes_slide, _pipes_bfly = reference_pipes() if SHOW_PIPES else ({}, {})
if SHOW_ONLY.upper() in ('BOTH', 'SLIDE'):
    slide_dx = -110 if SHOW_ONLY.upper() == 'BOTH' else 0
    unpack_scene(slide_scene, slide_dx, 'slide', EXPLODE_SLIDE, 'z')
    for k, v in _pipes_slide.items():
        display_part(v, 'slide_' + k, 'gray', (slide_dx, 0, 0), 0.35)
if SHOW_ONLY.upper() in ('BOTH', 'BUTTERFLY'):
    butterfly_dx = 110 if SHOW_ONLY.upper() == 'BOTH' else 0
    unpack_scene(butterfly_scene, butterfly_dx, 'butterfly', EXPLODE_BFLY, 'x')
    for k, v in _pipes_bfly.items():
        display_part(v, 'butterfly_' + k, 'gray', (butterfly_dx, 0, 0), 0.35)

def export_all():
    """One folder per gate with every part to print, an assembly STEP per gate, and a print list."""
    def write(part, stem):
        exporters.export(part, str(stem) + '.step')
        if EXPORT_STL:
            exporters.export(part, str(stem) + '.stl', tolerance=0.08, angularTolerance=0.16)
    lines = ['Dust Control 3000 -- print list (one of each unless noted)', '']
    lines[0] += ', pipe %g mm' % PIPE_OD
    for gate, parts, scene in (('slide', slide_parts, slide_scene), ('butterfly', butterfly_parts, butterfly_scene)):
        if gate == 'butterfly' and FLOW_D > BFLY_MAX_FLOW:
            lines += ['butterfly: NOT exported for this pipe (MG90S is too weak for a %g mm disc)' % FLOW_D, '']
            continue
        folder = OUT / (gate + PIPE_TAG)
        folder.mkdir(exist_ok=True, parents=True)
        lines.append('%s/' % (gate + PIPE_TAG))
        for name, part in parts.items():
            write(part, folder / name)
            lines.append('  %-28s %s' % (name + '.stl', PRINT_NOTES.get(name, '')))
        asm = cq.Assembly(name=gate)
        for key, val in scene.items():
            asm.add(val, name=('REF_' + key) if is_reference(key) else key)
        target = str(OUT / ('%s%s_%s_assembly.step' % (gate, PIPE_TAG, POSITION.lower())))
        getattr(asm, 'export', asm.save)(target)
        servo_txt = {'slide': '%s servo with the round 25T horn from its kit' % SLIDE_SERVO['name'],
                     'butterfly': 'MG90S servo with its stock horn'}[gate]
        lines += ['  not printed: %s, TPU cord, M3 screws and inserts' % servo_txt, '']
    lines.append('optional')
    for name, part in shared_parts.items():
        write(part, OUT / (name + PIPE_TAG))
        lines.append('  %-28s %s' % (name + PIPE_TAG + '.stl', PRINT_NOTES.get(name, '')))
    (OUT / ('PRINT_LIST%s.txt' % PIPE_TAG)).write_text('\n'.join(lines) + '\n')
    print('Exported:', OUT)
    print('\n'.join(lines))

_cli = 'show_object' not in globals() and __name__ == '__main__'
if _cli:
    report()
if RUN_CHECKS or (_cli and '--no-checks' not in sys.argv):
    run_checks()
if EXPORT:                       # after the self-test: meshing for STL alters cached bounding boxes
    export_all()
