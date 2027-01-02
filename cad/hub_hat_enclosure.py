"""Dust Control 3000 -- hub wall panel for the HUB HAT (pcb/hub-hat): Raspberry Pi Zero W / Zero 2 W with the HAT
on it, Waveshare 2.4" LCD Module, rotary encoder.

The same panel as hub_enclosure.py (which stays for builds without the HAT), made deeper for the Pi + HAT stack.
The Pi sits BEHIND the LCD with the HAT towards the LCD, so the footprint is roughly the LCD plus the encoder.
No screws are visible from the front; the closed box hangs on two wall screws (keyholes).  Everything plugs into
the HAT: the LCD with its own PH2.0 cable, the encoder and the hub button with JST XH plugs.
The up / down / enter buttons are not in this box yet.

Options:
  HUB_BUTTON   optional 22 mm push button (Schneider Harmony XB7NA31) in the bottom wall, right of the encoder.
               The box is ~31 mm wider.  Wire the button BEFORE fitting it: wires on the terminals, push wires +
               body in from below, then the nut from inside.  `--no-button` on the command line turns it off.
  LCD_CLAMP    'FORK': one fork-shaped clamp presses the LCD board along its component-free edge, leaving the
               connector and its cable free.  'PAIR': two small clamps on the short edges.
The LCD's visible area is not centred on its PCB (LCD_ACTIVE_DX / DY): mount the LCD with the FPC (flat cable)
end AWAY from the encoder.

  SHELL  front + walls in one piece, printed face down.  Carries the LCD (glass against the front,
         behind a chamfered window, held by 2 clamps) and the encoder (its own M7 nut).
         Two notches in the bottom wall, open to the rear: the Pi's micro-USB plug and (POWER_NOTCH) the
         cable for the HAT's 5V IN screw terminal.  Use one of them.
  BACK   plate recessed into the rear of the shell.  Carries the Pi Zero on 4 standoffs (component side
         towards the LCD, ports down) and 1 post under the HAT's connector strip.  2 keyholes for the wall
         screws.  Fixed with 4 M3 screws from the rear into inserts in the shell corner posts; the skirt of the
         shell hides the heads.
  CLAMP  2x, hold the LCD board by its short edges (the LCD mounting holes are not used).

FRAME   X = right, Y = up (seen from the FRONT), Z = into the box.  Front inner face is z = 0,
        the back plate inner face z = DEPTH.  The Pi is seen from its component side from the front:
        SD card at the +X (encoder) end, PWR port at the -X end.

HARDWARE
  4x M3x8 + 4 inserts (shell corner posts, back plate screws)
  1x M3x8 + 1 insert (LCD fork clamp; the second boss stays empty)
  4x M2.5 standoff 11 mm, male-female: the male end through the Pi's holes into the printed standoffs
  5x M2.5x5 screw: 4 hold the HAT on the standoffs, 1 goes into the printed post under the connector strip
  2x wall screw, head d <= 8.5, shank d <= 4.5
PRINT ORIENTATION (no supports)
  shell: front face on the bed.  back: wall side on the bed.  clamps: flat.
  The exported STL/STEP files are already turned this way.
PRINT FIRST  panel_fit_coupon: thin slice of the front with the LCD window, corner ribs, clamp bosses
  and the encoder seat.  Check the LCD and the encoder in it before printing the shell.

Every LCD_* / ENC_* / PI_* / HAT_* value is nominal: MEASURE YOUR PARTS.  The ones that are pure guesses
(not in any datasheet I could read) are marked GUESS.
Run `python hub_hat_enclosure.py` (prints sizes + self-test and writes the print files, --no-export: test only,
--no-button the variant without the push button) or open in CQ-editor (F5).
"""
import sys
from itertools import combinations
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
EXPLODED = False
EXPLODE_MM = 30.0
SHOW_REFS = True             # reference LCD / Pi / encoder / USB plug
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
RUN_CHECKS = False           # True: self-test inside CQ-editor
HUB_BUTTON = '--no-button' not in sys.argv   # 22 mm push button in the bottom wall, right of the encoder
LCD_CLAMP = 'FORK'           # 'FORK': one long fork clamp on the boss away from the encoder | 'PAIR': two small clamps

# ---------------- WAVESHARE 2.4" LCD MODULE (ILI9341, 240x320) ----------------
LCD_PCB_L = 70.5             # datasheet
LCD_PCB_W = 43.3             # datasheet
LCD_PCB_T = 1.6
LCD_ACTIVE_L = 48.96         # datasheet, along the long side (320 px)
LCD_ACTIVE_W = 36.72         # datasheet (240 px)
LCD_FRAME_FROM_PCB_END = 5.45  # MEASURED: PCB edge -> white frame, at the "2.4inch LCD Module" end
LCD_PANEL_DX = round(LCD_PCB_L / 2 - LCD_FRAME_FROM_PCB_END - 60.41 / 2, 2)
                             # = -0.4: frame centre vs PCB centre, + = towards the encoder
LCD_AA_FROM_PANEL_END = 3.1  # panel datasheets: glass outline -> active area at the end opposite the FPC
LCD_ACTIVE_DX = round(LCD_PANEL_DX + 60.41 / 2 - LCD_AA_FROM_PANEL_END - LCD_ACTIVE_L / 2, 2)
                             # = 2.22: active-area centre vs PCB centre, + = towards the encoder (FPC end away from it)
LCD_ACTIVE_DY = 0.0          # same, across (looks centred on the real module)
LCD_PANEL_L = 60.41          # MEASURED: white frame, outside
LCD_PANEL_W = 42.8           # GUESS
LCD_PANEL_T = 3.3            # GUESS: front glass face -> PCB face.  Sets clamp boss and rib height.  MEASURE!
LCD_BACK_CLEAR = 7.0         # tallest thing behind the LCD PCB: PH2.0 connector with its plug and wire bend.  MEASURE
LCD_CONN_L = 9.0             # the PH2.0 connector sits at the encoder end of the LCD board, this far in.  GUESS
LCD_CONN_W = 14.0            # its width along the short edge.  GUESS
LCD_BACK_PARTS_H = 2.5       # everything else on the back of the LCD board.  GUESS
LCD_FIT = 0.25               # per side, PCB edge vs locating ribs
WINDOW_MARGIN = 0.8          # window larger than the active area, per side
WINDOW_CHAMFER = 1.4         # on the front face

# ---------------- ENCODER (EC11 on a 5-pin module: GND / S1 / S2 / KEY / VCC) ----------------
ENC_BUSH_D = 7.0             # threaded bushing M7x0.75
ENC_HOLE_CLEAR = 0.3
ENC_BODY_X = 12.2            # encoder body footprint, MEASURE
ENC_BODY_Y = 13.4            # MEASURE (longer side, incl. the metal frame tabs)
ENC_BODY_FIT = 0.3           # per side; the pocket also stops the body from turning
ENC_RECESS = 0.8             # body pocket depth: the front is FRONT_T - ENC_RECESS thick under the nut
ENC_MODULE_X = 20.0          # module PCB, reference + check only.  MEASURE
ENC_MODULE_Y = 31.0
ENC_DEPTH = 15.0             # front inner face -> rear end of the module / its pins (check only).  MEASURE

# ---------------- PUSH BUTTON Schneider Harmony XB7NA31 (22 mm, monolithic) ----------------
BTN_HOLE_D = 22.5            # datasheet: fixing hole 22.3 +0.4/0
BTN_BODY_D = 22.0            # datasheet
BTN_BODY_L = 43.5            # datasheet: behind the panel
BTN_HEAD_D = 29.0            # datasheet
BTN_HEAD_H = 8.0             # datasheet: in front of the panel
BTN_NUT_D = 29.5             # GUESS: fixing nut, across corners.  MEASURE
BTN_NUT_H = 8.0              # GUESS.  MEASURE
BTN_ENC_GAP = 1.5            # encoder module -> button body
BTN_NUT_RELIEF = 0.8         # shallow pocket in the front skin so the nut can turn

# ---------------- RASPBERRY PI ZERO W with its 2x20 header ----------------
PI_L = 65.0
PI_W = 30.0
PI_PCB_T = 1.5
PI_HOLE_DX = 58.0            # mounting holes, d2.75
PI_HOLE_DY = 23.0
PI_STANDOFF_H = 4.5          # the wall screw heads (KEY_HEAD_ROOM) fit under the Pi
PI_STANDOFF_D = 6.0
PI_SCREW_PILOT_D = 2.1       # the male thread of the M2.5 standoff screws into the print
PI_PARTS_H = 4.0             # tallest part on the component side (the ports)
PI_PWR_U = 54.0              # PWR micro-USB centre from the SD-card end of the board
PI_USB_Z = 1.4               # port centre above the component face
NOTCH_W = 13.0               # micro-USB plug overmould width + play; MEASURE your cable
NOTCH_HALF_H = 5.0           # half overmould thickness + play

# ---------------- HUB HAT (pcb/hub-hat), on the Pi's component side ----------------
# HAT coordinates (as in KiCad, seen from its top): hx from the Pi's SD-card end, hy from the header edge.
HAT_L = 65.0
HAT_W = 40.0                 # 10 mm more than the Pi: the connector strip hangs over the Pi's port edge
HAT_PCB_T = 1.6
HAT_GAP = 11.0               # Pi component face -> HAT bottom: 8.5 mm female header + 2.5 mm plastic of the Pi header
HAT_XH_H = 10.0              # JST XH header with the plug in.  MEASURE
HAT_WIRE_BEND = 4.0          # the wires leave the XH plugs towards the LCD and bend over
HAT_TERM_H = 10.5            # DG301 screw terminal of the optional 5V IN.  GUESS, MEASURE
HAT_PH_H = 8.5               # LCD PH2.0 connector with its plug / the 1x8 socket
HAT_EDGE_GAP = 1.5           # HAT connector edge -> bottom wall
HAT_POST_D = 6.0             # printed post under the connector strip (HAT hole H5; H6 sits over the USB plug)
# tall parts on the HAT: (hx0, hx1, hy0, hy1, height above the HAT)
HAT_PARTS = [(17.0, 57.5, 31.5, 39.0, HAT_XH_H + HAT_WIRE_BEND),     # ENCODER, BUTTONS, HUB BUTTON (XH)
             (0.9, 11.7, 6.5, 20.5, HAT_TERM_H),                     # 5V IN screw terminal
             (21.5, 43.5, 8.0, 18.5, HAT_PH_H)]                      # LCD connectors
HAT_POST_HOLES = [(3.5, 36.5)]   # HAT hole H5, at the SD-card end of the connector strip
POWER_NOTCH = True           # notch in the bottom wall for the 5V IN cable (beside the HAT, towards the encoder)
POWER_NOTCH_W = 7.0          # cable diameter + play
POWER_CABLE_GAP = 6.0        # HAT edge -> notch centre

# ---------------- BOX ----------------
WALL = 2.4
FRONT_T = 2.4
BACK_T = 2.4
REAR_SKIRT = 3.2             # walls run this far past the back plate and hide the M3 cap heads (0 for countersunk)
CORNER_R = 5.0               # vertical outer edges
FRONT_CHAMFER = 1.6          # outer edge of the front face
POST = 7.5                   # corner post, square, from the inner corner
CLAMP_BOSS_X = 7.4          # >= insert hole + 2 x 1.5 mm wall
CLAMP_BOSS_Y = 14.0
CLAMP_NOSE = 3.0             # clamp overlap on the LCD PCB
CLAMP_T = 2.4
FORK_T = 4.0                 # fork clamp thickness
FORK_PRONGS = (1,)           # +1 = prong along the top-wall edge of the LCD (clear of the Pi), -1 = bottom-wall edge
FORK_PRONG_ON_PCB = 3.5      # how far each prong reaches in from the long PCB edge (bare board there, seen on the photo)
FORK_PRONG_START = 14.0      # prongs touch the board from here ... (measured from the PCB end at the clamp boss)
FORK_PRONG_END = 63.0        # ... to here; stops short of the corner holes and the connector end
FORK_BRIDGE_X0 = 6.0         # cross bar, clear of the corner holes
FORK_LIFT = 1.0              # cross bar and neck ride this high above the board
FORK_PRELOAD = 0.4           # prongs are this much lower than the base: sprung when screwed down
FORK_WALL_GAP = 0.45         # prong -> box wall (stops the fork turning on its one screw)
SIDE_M = CLAMP_BOSS_X + 1.5  # LCD left edge -> left wall (the left clamp boss grows out of the wall)
EDGE_M = 2.0                 # LCD top / bottom edge -> wall
LCD_ENC_GAP = CLAMP_BOSS_X + 3.0   # LCD right edge -> encoder zone (right clamp boss lives here)
ENC_ZONE = 22.0
RIGHT_M = 3.0
RIB_T = 1.2
RIB_LEG = 7.0
BACK_FIT = 0.25              # per side, back plate in the shell
M3_HOLE_D = 3.4
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5
KEY_HEAD_D = 9.0             # keyhole entry (wall screw head + play)
KEY_SLOT_D = 4.8             # keyhole slot (screw shank + play)
KEY_TRAVEL = 5.0             # the box drops this far onto the screws
KEY_SPACING = 70.0           # between the two wall screws
KEY_SHIFT = 0.0              # the pair sits this far right of the middle
KEY_FROM_BOTTOM = 37.5       # keyhole entry centre above the inner bottom wall.  0 / 37.5 = the same places as in
                             # hub_enclosure.py: both boxes hang on the same wall screws (the heads go under the Pi)
KEY_HEAD_ROOM = 3.5          # screw head height inside the box (check only)

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / ('hub_hat_enclosure' if HUB_BUTTON else 'hub_hat_enclosure_no_button')


# ====================== helpers ======================
def bx(x0, x1, y0, y1, z0, z1):
    """Box by its min/max corners."""
    return (cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))

def cz(r, h, x=0, y=0, z=0):
    return cq.Workplane('XY').center(x, y).circle(r).extrude(h).translate((0, 0, z))

def frustum(x, y, w0, h0, w1, h1, z0, z1):
    """Rectangle w0 x h0 at z0 lofted to w1 x h1 at z1."""
    return (cq.Workplane('XY').workplane(offset=z0).center(x, y).rect(w0, h0)
            .workplane(offset=z1 - z0).rect(w1, h1).loft(combine=True))


# ====================== layout ======================
BTN_EXTRA = 0.0
if HUB_BUTTON:               # button body beside the encoder module, its nut clear of the right corner post
    BTN_EXTRA = (ENC_MODULE_X / 2 + BTN_ENC_GAP + BTN_BODY_D / 2 + BTN_NUT_D / 2 + 0.5 + POST) - (ENC_ZONE / 2 + RIGHT_M)
W = SIDE_M + LCD_PCB_L + LCD_ENC_GAP + ENC_ZONE + RIGHT_M + BTN_EXTRA        # cavity width
H = LCD_PCB_W + 2 * EDGE_M                                       # cavity height
Z_PCB = LCD_PANEL_T                       # LCD PCB front face
Z_PCB_BACK = LCD_PANEL_T + LCD_PCB_T      # = clamp boss top
# gap between the back of the LCD board and the HAT: the tallest HAT part plus what the LCD has behind it there
LCD_TO_HAT = 0.5 + max(HAT_XH_H + HAT_WIRE_BEND + LCD_BACK_PARTS_H,
                       HAT_TERM_H + LCD_BACK_CLEAR,          # the screw terminal sits under the LCD connector
                       HAT_PH_H + LCD_BACK_PARTS_H)
Z_HAT_TOP = Z_PCB_BACK + LCD_TO_HAT       # HAT component face (towards the LCD)
Z_HAT_BOT = Z_HAT_TOP + HAT_PCB_T
Z_PI_TOP = Z_HAT_BOT + HAT_GAP            # Pi component face (towards the HAT)
Z_PI_BACK = Z_PI_TOP + PI_PCB_T           # Pi solder face
DEPTH = Z_PI_BACK + PI_STANDOFF_H         # front inner face -> back plate inner face
Z_REAR = DEPTH + BACK_T + REAR_SKIRT      # rear edge of the walls = wall plane
WO, HO = W + 2 * WALL, H + 2 * WALL
X0, X1, Y0, Y1 = -W / 2, W / 2, -H / 2, H / 2

LCD_X0 = X0 + SIDE_M
LCD_X1 = LCD_X0 + LCD_PCB_L
LCD_Y0, LCD_Y1 = Y0 + EDGE_M, Y1 - EDGE_M
LCD_CX, LCD_CY = (LCD_X0 + LCD_X1) / 2, 0.0

ENC_X = LCD_X1 + LCD_ENC_GAP + ENC_ZONE / 2
ENC_Y = 0.0
BTN_X = ENC_X + ENC_MODULE_X / 2 + BTN_ENC_GAP + BTN_BODY_D / 2
BTN_Z = (Z_REAR - FRONT_T) / 2            # middle of the bottom wall, front to rear

PI_X0 = X0 + POST + 1.0                   # -X end of the Pi, clear of the corner post
PI_X1 = PI_X0 + PI_L                      # SD-card end (component side faces the LCD: the SD-card end is at +X)
PI_CX = PI_X0 + PI_L / 2
HAT_Y0 = Y0 + HAT_EDGE_GAP                # HAT connector edge
PI_Y1 = HAT_Y0 + HAT_W                    # header edge of the Pi and the HAT
PI_Y0 = PI_Y1 - PI_W                      # port edge of the Pi
PI_CY = (PI_Y0 + PI_Y1) / 2
USB_X = PI_X1 - PI_PWR_U
USB_Z = Z_PI_TOP - PI_USB_Z


def hat_xy(hx, hy):
    """HAT coordinates -> box coordinates (the HAT is seen from its top = from the front)."""
    return PI_X1 - hx, PI_Y1 - hy


POWER_X = PI_X1 + POWER_CABLE_GAP         # 5V IN cable notch; the terminal's wires point this way
POWER_Z = Z_HAT_TOP - HAT_TERM_H / 2      # cable height: the middle of the screw terminal

SCREWS_XY = [(sx * (W / 2 - POST / 2), sy * (H / 2 - POST / 2)) for sx in (-1, 1) for sy in (-1, 1)]
CLAMPS = [(X0 + CLAMP_BOSS_X / 2, 1), (LCD_X1 + 1.5 + CLAMP_BOSS_X / 2, -1)]     # (boss centre x, nose direction)
KEY_Y = Y0 + KEY_FROM_BOTTOM              # keyhole entry centre; the screw heads hang under the Pi
KEYS_X = (KEY_SHIFT - KEY_SPACING / 2, KEY_SHIFT + KEY_SPACING / 2)

assert ENC_X - ENC_MODULE_X / 2 >= CLAMPS[1][0] + CLAMP_BOSS_X / 2 + 0.3, 'encoder module hits the right clamp boss'
assert ENC_MODULE_Y <= H - 2 * POST - 0.5 or ENC_X + ENC_MODULE_X / 2 <= X1 - POST - 0.3, \
    'encoder module runs into the right corner posts'
assert PI_X1 <= X1 - POST - 0.5 and USB_X + NOTCH_W / 2 <= X1 - POST - 0.5 and USB_X - NOTCH_W / 2 >= X0 + POST + 0.5
assert PI_Y1 <= Y1 - 0.5, 'the Pi + HAT do not fit the cavity height'
assert KEY_Y - KEY_HEAD_D / 2 >= Y0 + BACK_FIT + 1.0, 'keyhole runs off the back plate: raise KEY_FROM_BOTTOM'
assert KEY_Y + KEY_TRAVEL + KEY_SLOT_D / 2 <= Y1 - BACK_FIT - 1.5, 'keyhole runs off the back plate: lower KEY_FROM_BOTTOM'
assert all(abs(kx) + KEY_HEAD_D / 2 <= W / 2 - POST - 0.5 for kx in KEYS_X), 'keyholes hit the corner posts'
assert KEY_HEAD_ROOM + 0.5 <= PI_STANDOFF_H, 'the wall screw heads hit the Pi: raise PI_STANDOFF_H'
assert USB_Z - NOTCH_HALF_H >= Z_HAT_BOT + 2.5, 'USB plug hits the pins under the HAT'
assert not POWER_NOTCH or POWER_X + POWER_NOTCH_W / 2 <= ENC_X - ENC_MODULE_X / 2 - 0.5, '5V IN notch hits the encoder'
assert FRONT_T - ENC_RECESS >= 1.4
if HUB_BUTTON:
    assert BTN_Z - BTN_HOLE_D / 2 >= 1.5 and BTN_Z + BTN_HOLE_D / 2 <= DEPTH, 'button hole does not fit the wall depth'
    assert BTN_Z - BTN_HEAD_D / 2 >= -FRONT_T and BTN_Z + BTN_HEAD_D / 2 <= Z_REAR, 'button head wider than the wall'
    assert BTN_Z - BTN_NUT_D / 2 >= -BTN_NUT_RELIEF and BTN_Z + BTN_NUT_D / 2 <= Z_REAR, 'button nut does not fit front to rear'
    assert BTN_BODY_L + 2.0 <= H, 'button body longer than the cavity height'
    assert ENC_MODULE_Y / 2 <= H / 2 - BTN_NUT_H, 'button nut hits the encoder module'


def cy(r, y0, y1, x, z):
    """Cylinder along Y."""
    return (cq.Workplane('XZ').center(x, z).circle(r).extrude(-(y1 - y0)).translate((0, y0, 0)))


# ====================== parts ======================
def make_shell():
    body = bx(-WO / 2, WO / 2, -HO / 2, HO / 2, -FRONT_T, Z_REAR).edges('|Z').fillet(CORNER_R)
    body = body.faces('<Z').chamfer(FRONT_CHAMFER)
    shell = body.cut(bx(X0, X1, Y0, Y1, 0, Z_REAR + 1))
    # corner posts for the back plate
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa, ya = sx * W / 2, sy * H / 2
            shell = shell.union(bx(min(xa, xa - sx * POST), max(xa, xa - sx * POST),
                                   min(ya, ya - sy * POST), max(ya, ya - sy * POST), -0.01, DEPTH))
    # LCD corner ribs (locate the PCB outline)
    rib_h = Z_PCB_BACK - 0.2
    for sx, xe in ((-1, LCD_X0), (1, LCD_X1)):
        for sy, ye in ((-1, LCD_Y0), (1, LCD_Y1)):
            xo, yo = xe + sx * LCD_FIT, ye + sy * LCD_FIT              # inner faces of the L
            shell = shell.union(bx(min(xo, xo + sx * RIB_T), max(xo, xo + sx * RIB_T),
                                   min(yo + sy * RIB_T, yo - sy * RIB_LEG), max(yo + sy * RIB_T, yo - sy * RIB_LEG), -0.01, rib_h))
            shell = shell.union(bx(min(xo + sx * RIB_T, xo - sx * RIB_LEG), max(xo + sx * RIB_T, xo - sx * RIB_LEG),
                                   min(yo, ye + sy * (EDGE_M + 0.01)), max(yo, ye + sy * (EDGE_M + 0.01)), -0.01, rib_h))
    # clamp bosses
    for bxc, _ in CLAMPS:
        shell = shell.union(bx(bxc - CLAMP_BOSS_X / 2 - 0.01, bxc + CLAMP_BOSS_X / 2,
                               -CLAMP_BOSS_Y / 2, CLAMP_BOSS_Y / 2, -0.01, Z_PCB_BACK))

    # ---- all cuts after all unions
    wx, wy = LCD_CX + LCD_ACTIVE_DX, LCD_CY + LCD_ACTIVE_DY
    ww, wh = LCD_ACTIVE_L + 2 * WINDOW_MARGIN, LCD_ACTIVE_W + 2 * WINDOW_MARGIN
    shell = shell.cut(bx(wx - ww / 2, wx + ww / 2, wy - wh / 2, wy + wh / 2, -FRONT_T - 0.1, 0.1))
    shell = shell.cut(frustum(wx, wy, ww + 2 * WINDOW_CHAMFER + 0.2, wh + 2 * WINDOW_CHAMFER + 0.2, ww, wh,
                              -FRONT_T - 0.1, -FRONT_T + WINDOW_CHAMFER))
    shell = shell.cut(cz((ENC_BUSH_D + ENC_HOLE_CLEAR) / 2, FRONT_T + 0.2, ENC_X, ENC_Y, -FRONT_T - 0.1))
    ex, ey = ENC_BODY_X / 2 + ENC_BODY_FIT, ENC_BODY_Y / 2 + ENC_BODY_FIT
    shell = shell.cut(bx(ENC_X - ex, ENC_X + ex, ENC_Y - ey, ENC_Y + ey, -ENC_RECESS, 0.1))
    for sxy in SCREWS_XY:
        shell = shell.cut(cz(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH + 1.0, sxy[0], sxy[1], DEPTH - M3_INSERT_DEPTH - 0.9))
    pilot = min(M3_INSERT_DEPTH + 0.3, Z_PCB_BACK + FRONT_T - 1.2)
    for bxc, _ in CLAMPS:
        shell = shell.cut(cz(M3_INSERT_PILOT_D / 2, pilot + 0.1, bxc, 0, Z_PCB_BACK - pilot))
    if HUB_BUTTON:
        shell = shell.cut(cy(BTN_HOLE_D / 2, Y0 - WALL - 0.1, Y0 + 0.1, BTN_X, BTN_Z))
        shell = shell.cut(bx(BTN_X - BTN_NUT_D / 2 - 0.75, BTN_X + BTN_NUT_D / 2 + 0.75, Y0 - 0.01, Y0 + BTN_NUT_H + 2.0,
                             -BTN_NUT_RELIEF, 0.1))
    # micro-USB notch in the bottom wall, open towards the rear
    shell = shell.cut(bx(USB_X - NOTCH_W / 2, USB_X + NOTCH_W / 2, Y0 - WALL - 0.1, Y0 + 0.1, USB_Z - NOTCH_HALF_H, Z_REAR + 0.1))
    if POWER_NOTCH:                         # 5V IN cable, also open towards the rear: the back plate comes out with it
        shell = shell.cut(bx(POWER_X - POWER_NOTCH_W / 2, POWER_X + POWER_NOTCH_W / 2, Y0 - WALL - 0.1, Y0 + 0.1,
                             POWER_Z - POWER_NOTCH_W / 2, Z_REAR + 0.1))
    return shell

def make_back():
    f = BACK_FIT
    back = bx(X0 + f, X1 - f, Y0 + f, Y1 - f, DEPTH, DEPTH + BACK_T).edges('|Z').fillet(max(CORNER_R - WALL - f, 0.6))
    pi_holes = [(PI_CX + sx * PI_HOLE_DX / 2, PI_CY + sy * PI_HOLE_DY / 2) for sx in (-1, 1) for sy in (-1, 1)]
    for px, py in pi_holes:
        back = back.union(cz(PI_STANDOFF_D / 2, PI_STANDOFF_H + 0.01, px, py, Z_PI_BACK))
    post_xy = [hat_xy(hx, hy) for hx, hy in HAT_POST_HOLES]         # post under the HAT's connector strip
    for px, py in post_xy:
        back = back.union(cz(HAT_POST_D / 2, DEPTH - Z_HAT_BOT + 0.01, px, py, Z_HAT_BOT))
    for px, py in pi_holes:
        back = back.cut(cz(PI_SCREW_PILOT_D / 2, PI_STANDOFF_H + BACK_T - 0.6, px, py, Z_PI_BACK - 0.1))
    for px, py in post_xy:
        back = back.cut(cz(PI_SCREW_PILOT_D / 2, 7.0, px, py, Z_HAT_BOT - 0.1))
    for sxy in SCREWS_XY:
        back = back.cut(cz(M3_HOLE_D / 2, BACK_T + 0.2, sxy[0], sxy[1], DEPTH - 0.1))
    if HUB_BUTTON:                          # the button nut is wider than the cavity is deep: let it through
        back = back.cut(bx(BTN_X - BTN_NUT_D / 2 - 0.75, BTN_X + BTN_NUT_D / 2 + 0.75, Y0 - 1, Y0 + BTN_NUT_H + 2.0,
                           DEPTH - 0.1, DEPTH + BACK_T + 0.1))
    for kx in KEYS_X:
        back = back.cut(cz(KEY_HEAD_D / 2, BACK_T + 0.2, kx, KEY_Y, DEPTH - 0.1))
        back = back.cut(cz(KEY_SLOT_D / 2, BACK_T + 0.2, kx, KEY_Y + KEY_TRAVEL, DEPTH - 0.1))
        back = back.cut(bx(kx - KEY_SLOT_D / 2, kx + KEY_SLOT_D / 2, KEY_Y, KEY_Y + KEY_TRAVEL, DEPTH - 0.1, DEPTH + BACK_T + 0.1))
    return back

def make_clamp(direction=1):
    """Flat tab: sits on the boss, nose reaches over the LCD PCB edge.  Local origin = boss centre, z = 0 bottom."""
    x_far = CLAMP_BOSS_X / 2 + 1.5 + CLAMP_NOSE
    c = bx(-CLAMP_BOSS_X / 2, x_far, -CLAMP_BOSS_Y / 2, CLAMP_BOSS_Y / 2, 0, CLAMP_T)
    c = c.cut(cz(M3_HOLE_D / 2, CLAMP_T + 0.2, 0, 0, -0.1))
    return c if direction > 0 else c.mirror('YZ')

def make_fork(preload=FORK_PRELOAD):
    """Fork clamp.  Local origin = boss centre, z = 0 = boss top = nominal PCB back, +x towards the LCD."""
    e = CLAMP_BOSS_X / 2 + 1.5                              # local x of the PCB end
    yo = H / 2 - FORK_WALL_GAP                              # outer edge of the prongs
    yi = LCD_PCB_W / 2 - FORK_PRONG_ON_PCB                  # inner edge of the prongs
    c = bx(-CLAMP_BOSS_X / 2, e + CLAMP_NOSE, -CLAMP_BOSS_Y / 2, CLAMP_BOSS_Y / 2, 0, FORK_T)                      # base + nose
    c = c.union(bx(e + CLAMP_NOSE - 0.01, e + FORK_PRONG_START, -CLAMP_BOSS_Y / 2, CLAMP_BOSS_Y / 2, FORK_LIFT, FORK_T))   # neck
    c = c.union(bx(e + FORK_BRIDGE_X0, e + FORK_PRONG_START, -yo, yo, FORK_LIFT, FORK_T))                           # cross bar
    for sgn in FORK_PRONGS:
        y0, y1 = sorted((sgn * yi, sgn * yo))
        c = c.union(bx(e + FORK_PRONG_START - 0.01, e + FORK_PRONG_END, y0, y1, -preload, FORK_T))
    c = c.cut(cz(M3_HOLE_D / 2, FORK_T + 0.2, 0, 0, -0.1))
    return c


def fit_coupon(shell):
    """Slice of the front: window, ribs, clamp bosses, encoder seat.  Front skin thinned to save time."""
    return shell.intersect(bx(X0 + 0.01, ENC_X + ENC_BODY_X / 2 + 4, Y0 + 0.01, Y1 - 0.01, -1.4, Z_PCB_BACK + 0.5))


# ====================== reference parts ======================
def references():
    refs = {}
    refs['lcd_pcb'] = bx(LCD_X0, LCD_X1, LCD_Y0, LCD_Y1, Z_PCB, Z_PCB_BACK)
    refs['lcd_panel'] = bx(LCD_CX + LCD_PANEL_DX - LCD_PANEL_L / 2, LCD_CX + LCD_PANEL_DX + LCD_PANEL_L / 2,
                           LCD_CY - LCD_PANEL_W / 2, LCD_CY + LCD_PANEL_W / 2, 0, Z_PCB)
    lcd_back = bx(LCD_X0 + 4, LCD_X1 - 4, LCD_Y0 + 2, LCD_Y1 - 2, Z_PCB_BACK, Z_PCB_BACK + LCD_BACK_PARTS_H)
    lcd_back = lcd_back.union(bx(LCD_X1 - LCD_CONN_L, LCD_X1 - 1.0, -LCD_CONN_W / 2, LCD_CONN_W / 2,
                                 Z_PCB_BACK, Z_PCB_BACK + LCD_BACK_CLEAR))            # PH2.0 connector + plug
    refs['lcd_back'] = lcd_back
    pi = bx(PI_X0, PI_X1, PI_Y0, PI_Y1, Z_PI_TOP, Z_PI_BACK)
    pi = pi.union(bx(PI_X0 + 1, PI_X1 - 1, PI_Y0 + 1, PI_Y1 - 7, Z_PI_TOP - PI_PARTS_H, Z_PI_TOP))          # parts
    pi = pi.union(bx(USB_X - 4.0, USB_X + 4.0, PI_Y0 - 1.0, PI_Y0 + 4.5, Z_PI_TOP - 2.8, Z_PI_TOP))          # PWR port
    refs['pi'] = pi
    # the Pi's 2x20 header + the HAT's female header between the two boards
    refs['hat_socket'] = bx(PI_X1 - 57.9, PI_X1 - 7.1, PI_Y1 - 6.05, PI_Y1 - 0.95, Z_HAT_BOT, Z_PI_TOP)
    hat = bx(PI_X0, PI_X1, PI_Y1 - HAT_W, PI_Y1, Z_HAT_TOP, Z_HAT_BOT)
    for hx0, hx1, hy0, hy1, h in HAT_PARTS:
        (xa, ya), (xb, yb) = hat_xy(hx0, hy0), hat_xy(hx1, hy1)
        hat = hat.union(bx(min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), Z_HAT_TOP - h, Z_HAT_TOP))
    refs['hat'] = hat
    stand = None                            # M2.5 standoffs between the Pi and the HAT
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = cz(2.5, HAT_GAP, PI_CX + sx * PI_HOLE_DX / 2, PI_CY + sy * PI_HOLE_DY / 2, Z_HAT_BOT)
            stand = s if stand is None else stand.union(s)
    refs['hat_standoffs'] = stand
    refs['usb_plug'] = bx(USB_X - (NOTCH_W - 1.5) / 2, USB_X + (NOTCH_W - 1.5) / 2, Y0 - WALL - 22.0, PI_Y0 - 1.2,
                          USB_Z - (NOTCH_HALF_H - 1.0), USB_Z + (NOTCH_HALF_H - 1.0))
    enc = bx(ENC_X - ENC_BODY_X / 2, ENC_X + ENC_BODY_X / 2, ENC_Y - ENC_BODY_Y / 2, ENC_Y + ENC_BODY_Y / 2, -ENC_RECESS, 6.0)
    enc = enc.union(bx(ENC_X - ENC_MODULE_X / 2, ENC_X + ENC_MODULE_X / 2, ENC_Y - ENC_MODULE_Y / 2, ENC_Y + ENC_MODULE_Y / 2, 6.0, ENC_DEPTH))
    enc = enc.union(cz(ENC_BUSH_D / 2, FRONT_T - ENC_RECESS + 6.0, ENC_X, ENC_Y, -FRONT_T - 6.0))
    enc = enc.union(cz(3.0, 14.0, ENC_X, ENC_Y, -FRONT_T - 20.0))
    refs['encoder'] = enc
    if HUB_BUTTON:
        b = cy(BTN_BODY_D / 2, Y0 - WALL, Y0 + BTN_BODY_L, BTN_X, BTN_Z)
        b = b.union(cy(BTN_NUT_D / 2, Y0 + 0.05, Y0 + BTN_NUT_H, BTN_X, BTN_Z))
        b = b.union(cy(BTN_HEAD_D / 2, Y0 - WALL - BTN_HEAD_H, Y0 - WALL - 0.05, BTN_X, BTN_Z))
        refs['hub_button'] = b
    heads = None
    for kx in KEYS_X:                       # wall screw heads in the hung position
        h = cz(KEY_HEAD_D / 2 - 0.4, KEY_HEAD_ROOM, kx, KEY_Y + KEY_TRAVEL, DEPTH - KEY_HEAD_ROOM)
        heads = h if heads is None else heads.union(h)
    refs['wall_screws'] = heads
    return refs


SHELL = make_shell()
BACK = make_back()
REFS = references()
assert LCD_CLAMP in ('FORK', 'PAIR')
SCENE = {'shell': SHELL, 'back': BACK}
if LCD_CLAMP == 'FORK':
    SCENE['clamp_fork'] = make_fork(0.0).translate((CLAMPS[0][0], 0, Z_PCB_BACK))      # shown sprung flat on the board
else:
    SCENE['clamp_left'] = make_clamp(CLAMPS[0][1]).translate((CLAMPS[0][0], 0, Z_PCB_BACK))
    SCENE['clamp_right'] = make_clamp(CLAMPS[1][1]).translate((CLAMPS[1][0], 0, Z_PCB_BACK))
# print orientation: shell front face on the bed, back plate wall side on the bed
PRINTABLES = {'panel_shell': SHELL.translate((0, 0, FRONT_T)),
              'panel_back': BACK.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, DEPTH + BACK_T)),
              'panel_lcd_clamp_print2': make_clamp(1),
              'panel_lcd_fork_clamp': make_fork().rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, FORK_T)),   # top face on the bed
              'panel_fit_coupon': fit_coupon(SHELL).translate((0, 0, 1.4))}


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
            if (r, s) == ('lcd_back', 'clamp_fork'):
                continue        # checked below: the prongs use only the bare edge strips of the board
            v = interference(rv, sv)
            note(v <= tol, '%s clear of %s (%.2f mm3)' % (r, s, v))
    for a, b in combinations(REFS, 2):
        if {a, b} in ({'lcd_pcb', 'lcd_panel'}, {'lcd_pcb', 'lcd_back'}, {'pi', 'usb_plug'}, {'pi', 'hat_socket'},
                      {'hat', 'hat_socket'}, {'hat', 'hat_standoffs'}, {'pi', 'hat_standoffs'}):
            continue
        v = interference(REFS[a], REFS[b])
        note(v <= tol, 'components %s x %s do not overlap (%.2f mm3)' % (a, b, v))
    # positive controls: the things that are supposed to hold really hold
    pcb = REFS['lcd_pcb']
    for d in ((0.8, 0, 0), (-0.8, 0, 0), (0, 0.8, 0), (0, -0.8, 0)):
        note(interference(pcb.translate(d), SHELL) > tol, 'LCD located by the ribs (%+.1f, %+.1f)' % d[:2])
    for k in ('clamp_left', 'clamp_right', 'clamp_fork'):
        if k in SCENE:
            note(interference(pcb.translate((0, 0, 0.5)), SCENE[k]) > tol, 'LCD held down by %s' % k)
    if LCD_CLAMP == 'FORK':
        fork = SCENE['clamp_fork']
        mid = bx(LCD_X0 + CLAMP_NOSE + 0.2, LCD_X1, LCD_Y0 + FORK_PRONG_ON_PCB + 0.2, LCD_Y1 - FORK_PRONG_ON_PCB - 0.2,
                 Z_PCB_BACK, Z_PCB_BACK + FORK_LIFT - 0.05)
        note(interference(mid, fork) <= tol, 'fork: nothing touches the middle of the LCD board (parts, connector)')
        far = bx(LCD_X0 + FORK_PRONG_END - 6, LCD_X0 + FORK_PRONG_END, LCD_Y0, LCD_Y1, Z_PCB_BACK - 0.6, Z_PCB_BACK - 0.1)
        note(interference(far.translate((0, 0, 0.6)), fork) > len(FORK_PRONGS) * 6 * FORK_PRONG_ON_PCB * 0.5 * 0.9,
             'fork: %d prong(s) press the board %.0f mm from the clamp end (board is %.1f mm long)' % (len(FORK_PRONGS), FORK_PRONG_END, LCD_PCB_L))
        if -1 not in FORK_PRONGS:
            low = bx(LCD_X0 + FORK_PRONG_START + 0.2, LCD_X1, -H / 2, 0.0, Z_PCB_BACK - 1, DEPTH)
            note(interference(low, fork) <= tol, 'fork: nothing along the bottom half of the LCD beyond the cross bar (Pi side)')
        corner = bx(LCD_X1 - 6.0, LCD_X1 + 1, LCD_Y0 - 1, LCD_Y1 + 1, Z_PCB_BACK, Z_PCB_BACK + 10)
        note(interference(corner, fork) <= tol, 'fork: stops short of the far corner holes and the connector end')
        near = bx(LCD_X0 - 0.5, LCD_X0 + FORK_BRIDGE_X0 - 0.2, LCD_Y0 - 1, LCD_Y1 + 1, Z_PCB_BACK, Z_PCB_BACK + 10)
        base = bx(LCD_X0 - 0.5, LCD_X0 + FORK_BRIDGE_X0, -CLAMP_BOSS_Y / 2 - 0.1, CLAMP_BOSS_Y / 2 + 0.1, Z_PCB_BACK - 1, Z_PCB_BACK + 10)
        note(interference(near.cut(base), fork) <= tol, 'fork: clear of the near corner holes')
        for sgn in (-1, 1):
            note(interference(fork.translate((0, sgn * (FORK_WALL_GAP + 0.3), 0)), SHELL) > tol, 'fork: the wall stops it turning (%+d)' % sgn)
        p = PRINTABLES['panel_lcd_fork_clamp']
        b = p.val().BoundingBox()
        def area(z):
            return p.intersect(bx(b.xmin - 1, b.xmax + 1, b.ymin - 1, b.ymax + 1, z, z + 0.2)).val().Volume() / 0.2
        flat = area(0.0)
        note(abs(b.zmin) < 0.02 and all(area(z) <= flat + 1.0 for z in (0.6, 1.5, 2.5, 3.2, FORK_T - 0.1, FORK_T + FORK_PRELOAD - 0.25)),
             'fork prints top face down, no supports (%.0f mm2 on the bed, nothing wider above it)' % flat)
    active = bx(LCD_CX + LCD_ACTIVE_DX - LCD_ACTIVE_L / 2, LCD_CX + LCD_ACTIVE_DX + LCD_ACTIVE_L / 2,
                LCD_CY + LCD_ACTIVE_DY - LCD_ACTIVE_W / 2, LCD_CY + LCD_ACTIVE_DY + LCD_ACTIVE_W / 2, -FRONT_T - 1, 1)
    note(interference(active, SHELL) <= tol, 'window shows the whole active area')
    note(interference(REFS['lcd_panel'].translate((0, 0, -0.5)), SHELL) > tol, 'glass rests on the front around the window')
    enc_body = bx(ENC_X - ENC_BODY_X / 2, ENC_X + ENC_BODY_X / 2, ENC_Y - ENC_BODY_Y / 2, ENC_Y + ENC_BODY_Y / 2, -ENC_RECESS, 0)
    note(interference(enc_body.rotate((ENC_X, ENC_Y, 0), (ENC_X, ENC_Y, 1), 12), SHELL) > tol, 'encoder body cannot turn in its pocket')
    note(interference(BACK.translate((0, 0, -0.5)), SHELL) > tol, 'back plate rests on the corner posts')
    for hx, hy in HAT_POST_HOLES:
        px, py = hat_xy(hx, hy)
        post = cz(HAT_POST_D / 2 - 0.2, 0.3, px, py, Z_HAT_BOT - 0.3)
        note(interference(post, REFS['hat']) > tol * 0.2, 'post under the HAT strip at hx=%.1f reaches the HAT' % hx)
    if POWER_NOTCH:
        cable = cy(POWER_NOTCH_W / 2 - 0.8, Y0 - WALL - 10, Y0 + 0.5, POWER_X, POWER_Z)
        note(interference(cable, SHELL) <= tol, '5V IN cable passes the bottom wall')
        note(interference(cable.translate((0, 0, 8)), SHELL) <= tol, '5V IN cable leaves with the back plate')
    note(interference(BACK.translate((0, 0, 8)), SHELL) <= tol, 'back plate (with the Pi) pulls straight out to the rear')
    plug = REFS['usb_plug']
    note(interference(plug.translate((0, 0, 8)), SHELL) <= tol, 'USB plug leaves through the notch together with the back plate')
    for kx in KEYS_X:                       # screw head must pass the entry and be caught by the slot
        head = cz(KEY_HEAD_D / 2 - 0.4, 1.0, kx, KEY_Y, DEPTH + 0.5)
        note(interference(head, BACK) <= tol, 'keyhole x=%+.0f: head passes the entry' % kx)
        note(interference(head.translate((0, KEY_TRAVEL, 0)), BACK) > tol, 'keyhole x=%+.0f: head caught by the slot' % kx)
    if verbose:
        for m in passed:
            print('  ok   ', m)
        for m in problems:
            print('  FAIL ', m)
        print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not problems else 'FAIL', len(passed), len(problems)))
    return problems

def report():
    print('PANEL  outer %.1f x %.1f x %.1f mm | cavity %.1f x %.1f x %.1f mm'
          % (WO, HO, FRONT_T + Z_REAR, W, H, DEPTH))
    print('       Pi + HAT: %.1f mm from the LCD board to the HAT, %.1f mm from the HAT to the Pi'
          % (LCD_TO_HAT, HAT_GAP))
    print('       window %.1f x %.1f mm | wall screws %.0f mm apart, %.1f mm below the top edge | USB plug %.1f mm from the right edge'
          % (LCD_ACTIVE_L + 2 * WINDOW_MARGIN, LCD_ACTIVE_W + 2 * WINDOW_MARGIN, KEY_SPACING,
             HO / 2 - (KEY_Y + KEY_TRAVEL), WO / 2 - USB_X))


# ====================== display / export ======================
PALETTE = {'shell': 'skyblue', 'back': 'lightgray', 'clamp_left': 'gold', 'clamp_right': 'gold', 'clamp_fork': 'gold',
           'lcd_pcb': 'seagreen', 'lcd_panel': 'black', 'lcd_back': 'white', 'pi': 'mediumseagreen',
           'usb_plug': 'dimgray', 'encoder': 'salmon', 'wall_screws': 'silver', 'hub_button': 'green',
           'hat': 'darkgreen', 'hat_socket': 'black', 'hat_standoffs': 'gold'}
EXPLODE = {'shell': -1.0, 'back': 1.6}

def display_part(obj, name, rgb, dz, alpha=0.9):
    if 'show_object' not in globals():
        return
    show_object(obj.translate((0, 0, dz)), name=name, options={'color': rgb, 'alpha': alpha})

for _k, _v in SCENE.items():
    display_part(_v, _k, PALETTE[_k], EXPLODE_MM * EXPLODE.get(_k, 0) if EXPLODED else 0.0)
if SHOW_REFS:
    for _k, _v in REFS.items():
        _dz = EXPLODE_MM * EXPLODE['back'] if (EXPLODED and _k in ('pi', 'hat', 'hat_socket', 'hat_standoffs', 'usb_plug',
                                                                  'wall_screws')) else 0.0
        display_part(_v, 'ref_' + _k, PALETTE[_k], _dz, 0.35 if _k == 'lcd_back' else 0.8)

if EXPORT:
    OUT.mkdir(exist_ok=True, parents=True)
    for name, part in PRINTABLES.items():
        exporters.export(part, str(OUT / (name + '.step')))
        exporters.export(part, str(OUT / (name + '.stl')), tolerance=0.05, angularTolerance=0.15)
    asm = cq.Assembly(name='panel')
    for key, val in SCENE.items():
        asm.add(val, name=key)
    getattr(asm, 'export', asm.save)(str(OUT / 'panel_assembly.step'))
    print('Exported:', OUT)

_cli = 'show_object' not in globals() and __name__ == '__main__'
if _cli:
    report()
if RUN_CHECKS or (_cli and '--no-checks' not in sys.argv):
    run_checks()
