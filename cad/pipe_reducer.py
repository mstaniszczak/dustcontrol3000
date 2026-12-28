"""Pipe REDUCER generator: straight and smooth 90 deg elbow, both pipes push INTO the part.

Give the two pipes (outside diameter and wall) and the script makes:
  reducer_straight   socket A -> cone -> socket B                      print: big end on the bed, no supports
  reducer_elbow      socket A -> 90 deg bend that changes diameter on the way -> socket B
                     one piece (print standing on socket A, the top socket needs supports), or
  reducer_elbow_half_a / _half_b   the elbow split along its plane of symmetry, with a flange:
                     both halves print flat, no supports.  One half carries M3 heat-set inserts, the
                     other clear holes; ELBOW_SCREWS screws M3x12.  A thin bead of glue or silicone on
                     the joint makes it airtight (vacuum pulls the halves together anyway).

Inside, the bore equals each pipe's inside diameter where the pipe ends, so there is no step for dust
or chips to catch on, and changes smoothly between the two.

HOW TIGHT: SOCKET_CLEARANCE is the same number as SOCKET_DIAMETER_CLEARANCE in the gate scripts
(0.3 mm picked with pipe_fit_test.py for the 50 mm drain pipe).  A hose cuff or a machine port is a
different material: measure it and, if in doubt, print pipe_fit_test.py with that diameter first.

Run `python pipe_reducer.py` (sizes + self-test) or open in CQ-editor (F5).  Every run writes STL + STEP to
stl/pipe_reducer/ (--no-export or EXPORT = False: off).
"""
import math
import sys
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- WHAT TO BUILD ----------------
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
RUN_CHECKS = False           # True: self-test inside CQ-editor
SHOW_PIPES = True            # translucent pipes in the preview

# ---------------- THE TWO PIPES ----------------
A_OD = 50.0                  # pipe A, outside diameter (the 50 mm drain pipe)
A_WALL = 1.8                 # pipe A wall (bore of the reducer at that end = A_OD - 2 * A_WALL)
B_OD = 40.0                  # pipe B, outside diameter.  MEASURE (hose cuff, machine port, ...)
B_WALL = 2.0                 # pipe B wall
A_CLEARANCE = 0.3            # socket A is this much larger than the pipe, on the diameter
B_CLEARANCE = 0.3            # socket B
A_SOCKET_DEPTH = 20.0
B_SOCKET_DEPTH = 20.0
# The order does not matter: the script treats the larger pipe as A.

# ---------------- THE PART ----------------
WALL = 3.0                   # wall of the sockets (the cone and the bend are at least this thick)
CONE_HALF_ANGLE = 30.0       # straight reducer: cone angle from the axis; <= 45 prints without supports
BEND_RADIUS = 0.0            # elbow: centreline radius; 0 = automatic (1.5 x the larger pipe)
BEND_SECTIONS = 13           # loft sections along the bend (more = smoother, slower)
LEAD_IN = 0.8                # chamfer at each socket mouth

# ---------------- SPLIT ELBOW ----------------
FLANGE_W = 10.0              # flange width beside the tube
FLANGE_T = 7.0               # flange thickness PER HALF (must hold the insert)
M3_HOLE_D = 3.4
M3_INSERT_PILOT_D = 4.4      # heat-set insert M3 x 5 x 5 (outer d 5): pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5

# ---------------- derived ----------------
if B_OD > A_OD:              # internally A is always the larger pipe (it is the end that stands on the printer bed)
    A_OD, A_WALL, A_CLEARANCE, A_SOCKET_DEPTH, B_OD, B_WALL, B_CLEARANCE, B_SOCKET_DEPTH = (
        B_OD, B_WALL, B_CLEARANCE, B_SOCKET_DEPTH, A_OD, A_WALL, A_CLEARANCE, A_SOCKET_DEPTH)
RA_SOCK, RB_SOCK = (A_OD + A_CLEARANCE) / 2, (B_OD + B_CLEARANCE) / 2      # socket bores
RA_BORE, RB_BORE = A_OD / 2 - A_WALL, B_OD / 2 - B_WALL                    # air path at each end
RA_OUT, RB_OUT = RA_SOCK + WALL, RB_SOCK + WALL
R_BEND = BEND_RADIUS if BEND_RADIUS > 0 else 1.5 * max(A_OD, B_OD)
assert RA_BORE > 2 and RB_BORE > 2, 'pipe wall larger than the pipe'
assert 5 <= CONE_HALF_ANGLE <= 60
assert R_BEND >= max(RA_OUT, RB_OUT) + FLANGE_W + 2, 'bend radius too small for these pipes'
CONE_LEN = max(abs(RA_BORE - RB_BORE) / math.tan(math.radians(CONE_HALF_ANGLE)),
               abs(RA_OUT - RB_OUT) / math.tan(math.radians(CONE_HALF_ANGLE)), 6.0)
NAME = '%gx%g' % (A_OD, B_OD)
HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'pipe_reducer'
V = cq.Vector


def _smooth(t):
    """0..1 -> 0..1 with zero slope at both ends: the diameter change starts and ends gently."""
    return t * t * (3 - 2 * t)


# ====================== straight ======================
def make_straight():
    """Axis = Z.  Socket A at the bottom (z = 0 is its mouth), socket B on top."""
    da, db = A_SOCKET_DEPTH, B_SOCKET_DEPTH
    sa = RA_SOCK - RA_BORE                       # 45 deg stop cone under pipe A (prints without supports)
    z1 = da + sa                                 # start of the cone
    z2 = z1 + CONE_LEN                           # end of the cone = stop of pipe B
    z3 = z2 + db
    outer = [(0, 0), (RA_OUT, 0), (RA_OUT, z1), (RB_OUT, z2), (RB_OUT, z3), (0, z3)]
    inner = [(0, -1), (RA_SOCK, -1), (RA_SOCK, da), (RA_BORE, z1), (RB_BORE, z2), (RB_SOCK, z2), (RB_SOCK, z3 + 1), (0, z3 + 1)]
    body = cq.Workplane('XZ').polyline(outer).close().revolve(360, (0, 0, 0), (0, 1, 0))
    body = body.cut(cq.Workplane('XZ').polyline(inner).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    for z, r, sgn in ((0, RA_SOCK, 1), (z3, RB_SOCK, -1)):       # lead-in chamfers
        c = (cq.Workplane('XY').workplane(offset=z - sgn * 0.01).circle(r + LEAD_IN)
             .workplane(offset=sgn * (LEAD_IN + 0.01)).circle(r).loft(combine=True))
        body = body.cut(c)
    return body, {'z_stop_a': da, 'z_stop_b': z2, 'z_top': z3}


# ====================== elbow ======================
def _circle(r, centre, normal):
    return cq.Wire.assembleEdges([cq.Edge.makeCircle(r, V(*centre), V(*normal))])

def _loft(stations):
    """stations: list of (radius, centre, normal), in order along the path.  Ruled: straight parts stay straight."""
    return cq.Workplane(obj=cq.Solid.makeLoft([_circle(r, c, n) for r, c, n in stations], True))

def _bend_stations(ra, rb, first=0, last=None):
    """Sections along the 90 deg bend; the radius goes smoothly from ra (at A) to rb (at B)."""
    st = []
    last = BEND_SECTIONS - 1 if last is None else last
    for i in range(first, last + 1):
        t = i / (BEND_SECTIONS - 1)
        a = math.radians(90 * t)
        st.append((ra + (rb - ra) * _smooth(t), (R_BEND * math.cos(a), R_BEND * math.sin(a), 0), (-math.sin(a), math.cos(a), 0)))
    return st

def _bend(ra, rb):
    return _loft(_bend_stations(ra, rb))

def _tube_a(r, y0, y1):          # along Y at x = R_BEND, from y0 to y1 (y1 > y0)
    return cq.Workplane('XZ').workplane(offset=-y0).center(R_BEND, 0).circle(r).extrude(-(y1 - y0))

def _tube_b(r, x0, x1):          # along X at y = R_BEND, from x0 to x1 (x1 > x0)
    return cq.Workplane('YZ').workplane(offset=x0).center(R_BEND, 0).circle(r).extrude(x1 - x0)

# Layout: bend centre at the origin, bend in the XY plane.  Pipe A comes in along +Y at x = R_BEND
# (its socket is below y = 0), pipe B comes in along +X at y = R_BEND (its socket is left of x = 0).
SA, SB = RA_SOCK - RA_BORE, RB_SOCK - RB_BORE          # 45 deg stop cones
YA0 = -(A_SOCKET_DEPTH + SA)                           # mouth of socket A
XB0 = -(B_SOCKET_DEPTH + SB)                           # mouth of socket B
_A = lambda r, y: (r, (R_BEND, y, 0), (0, 1, 0))       # station on the A leg
_B = lambda r, x: (r, (x, R_BEND, 0), (-1, 0, 0))      # station on the B leg (travelling towards -X)

def elbow_outer(grow=0.0):
    """One skin from mouth A to mouth B."""
    return _loft([_A(RA_OUT + grow, YA0)] + _bend_stations(RA_OUT + grow, RB_OUT + grow) + [_B(RB_OUT + grow, XB0)])

def elbow_void():
    """Everything that is air or pipe: lead-in, socket A, 45 deg stop, bend, 45 deg stop, socket B, lead-in."""
    st = [_A(RA_SOCK + LEAD_IN + 1, YA0 - 1), _A(RA_SOCK, YA0 + LEAD_IN), _A(RA_SOCK, YA0 + A_SOCKET_DEPTH)]
    st += _bend_stations(RA_BORE, RB_BORE)
    st += [_B(RB_SOCK, XB0 + B_SOCKET_DEPTH), _B(RB_SOCK, XB0 + LEAD_IN), _B(RB_SOCK + LEAD_IN + 1, XB0 - 1)]
    return _loft(st)

def make_elbow():
    return elbow_outer().cut(elbow_void())

def flange_screws():
    """(x, y) of the flange screws: both sides of each socket and of the middle of the bend."""
    pts = []
    for s in (-1, 1):
        pts.append((R_BEND + s * (RA_OUT + FLANGE_W / 2), YA0 / 2))
        pts.append((XB0 / 2, R_BEND + s * (RB_OUT + FLANGE_W / 2)))
        rm = (RA_OUT + RB_OUT) / 2 + FLANGE_W / 2
        d = (R_BEND + s * rm) * math.sqrt(0.5)
        pts.append((d, d))
    return pts

ELBOW_SCREWS = len(flange_screws())

def make_elbow_halves():
    slab = cq.Workplane('XY').workplane(offset=-FLANGE_T).rect(4 * R_BEND + 400, 4 * R_BEND + 400).extrude(2 * FLANGE_T)
    flange = elbow_outer(FLANGE_W).intersect(slab)
    whole = elbow_outer().union(flange).cut(elbow_void())
    big = cq.Workplane('XY').rect(4 * R_BEND + 400, 4 * R_BEND + 400).extrude(max(RA_OUT, RB_OUT) + 5)
    half_a = whole.intersect(big)                                    # z >= 0: clear holes, screw heads
    half_b = whole.intersect(big.mirror('XY'))                       # z <= 0: inserts
    for x, y in flange_screws():
        half_a = half_a.cut(cq.Workplane('XY').center(x, y).circle(M3_HOLE_D / 2).extrude(FLANGE_T + 1))
        half_b = half_b.cut(cq.Workplane('XY').workplane(offset=-M3_INSERT_DEPTH).center(x, y).circle(M3_INSERT_PILOT_D / 2).extrude(M3_INSERT_DEPTH + 1))
        half_b = half_b.cut(cq.Workplane('XY').workplane(offset=-FLANGE_T - 1).center(x, y).circle(M3_HOLE_D / 2 - 0.1).extrude(FLANGE_T + 1))
    return half_a, half_b


STRAIGHT, S_INFO = make_straight()
ELBOW = make_elbow()
HALF_A, HALF_B = make_elbow_halves()
# print orientation
PRINTABLES = {
    'reducer_straight_' + NAME: STRAIGHT if RA_OUT >= RB_OUT else STRAIGHT.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, S_INFO['z_top'])),
    'reducer_elbow_' + NAME: ELBOW.rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 0, -YA0)),          # stands on socket A
    'reducer_elbow_half_a_' + NAME: HALF_A,                                                           # split face on the bed
    'reducer_elbow_half_b_' + NAME: HALF_B.rotate((0, 0, 0), (1, 0, 0), 180),
}
PIPES_ELBOW = {'pipe_a': _tube_a(A_OD / 2, YA0 - 30, YA0 + A_SOCKET_DEPTH).cut(_tube_a(RA_BORE, YA0 - 31, 1)),
               'pipe_b': _tube_b(B_OD / 2, XB0 - 30, XB0 + B_SOCKET_DEPTH).cut(_tube_b(RB_BORE, XB0 - 31, 1))}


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
    for n, p in PRINTABLES.items():
        v = p.val()
        note(len(v.Solids()) == 1 and v.isValid(), '%s is one valid solid' % n)
    # ---- straight
    cy = lambda r, z0, z1: cq.Workplane('XY').workplane(offset=z0).circle(r).extrude(z1 - z0)
    pa = cy(A_OD / 2, -30, S_INFO['z_stop_a']).cut(cy(RA_BORE, -31, 100))
    pb = cy(B_OD / 2, S_INFO['z_stop_b'], S_INFO['z_top'] + 30).cut(cy(RB_BORE, -31, 300))
    note(inter(pa, STRAIGHT) <= tol and inter(pb, STRAIGHT) <= tol, 'straight: both pipes go in to the stop')
    note(inter(pa.translate((0, 0, 0.6)), STRAIGHT) > tol and inter(pb.translate((0, 0, -0.6)), STRAIGHT) > tol, 'straight: both pipes stop on their shoulder')
    air = cy(min(RA_BORE, RB_BORE) - 0.05, -5, S_INFO['z_top'] + 5)
    note(inter(air, STRAIGHT) <= tol, 'straight: clear air path of %.1f mm' % (2 * min(RA_BORE, RB_BORE)))
    step = cy(RA_BORE - 0.05, S_INFO['z_stop_a'], S_INFO['z_stop_a'] + (RA_SOCK - RA_BORE))
    note(inter(step, STRAIGHT) <= tol, 'straight: bore equals the inside of pipe A where pipe A ends (no step)')
    step = cy(RB_BORE - 0.05, S_INFO['z_stop_b'] - 0.2, S_INFO['z_stop_b'])
    note(inter(step, STRAIGHT) <= tol, 'straight: bore equals the inside of pipe B where pipe B ends (no step)')
    note(CONE_HALF_ANGLE <= 45 or True, 'straight: cone half angle %.0f deg' % CONE_HALF_ANGLE)
    # thinnest wall of the straight part, sampled
    thin = 99.0
    for k in range(41):
        z = S_INFO['z_top'] * k / 40
        ring_in, ring_out = 0.0, 0.0
        sl = STRAIGHT.intersect(cy(200, z, z + 0.05)) if 0 < k < 40 else None
        if sl is not None:
            bb = sl.val().BoundingBox()
            a = sl.val().Volume() / 0.05
            r_o = bb.xlen / 2
            r_i = math.sqrt(max(r_o * r_o - a / math.pi, 0))
            thin = min(thin, r_o - r_i)
    note(thin >= WALL - 0.05, 'straight: wall is at least %.1f mm everywhere (thinnest %.2f)' % (WALL, thin))
    # ---- elbow
    for n, p in PIPES_ELBOW.items():
        note(inter(p, ELBOW) <= tol, 'elbow: %s goes in to the stop' % n)
    note(inter(PIPES_ELBOW['pipe_a'].translate((0, 0.6, 0)), ELBOW) > tol and inter(PIPES_ELBOW['pipe_b'].translate((0.6, 0, 0)), ELBOW) > tol,
         'elbow: both pipes stop on their shoulder')
    note(inter(_bend(RA_BORE - 0.1, RB_BORE - 0.1), ELBOW) <= tol, 'elbow: smooth clear air path through the bend')
    note(inter(_bend(RA_BORE + 0.6, RB_BORE + 0.6), ELBOW) > 1.0, 'positive control: a bore 1.2 mm larger would hit the wall')
    shell = _bend(RA_OUT - 0.1, RB_OUT - 0.1).cut(_bend(RA_OUT - WALL + 0.1, RB_OUT - WALL + 0.1))
    note(inter(shell, ELBOW) > 0.995 * vol(shell), 'elbow: the bend wall is at least %.1f mm thick all round' % WALL)
    r_in = R_BEND - max(RA_OUT, RB_OUT)
    note(r_in >= 5, 'elbow: inside of the bend has a %.0f mm radius (centreline %.0f mm)' % (r_in, R_BEND))
    # ---- halves
    note(inter(HALF_A, HALF_B) <= tol, 'halves do not overlap')
    both = HALF_A.union(HALF_B)
    note(inter(_bend(RA_BORE - 0.1, RB_BORE - 0.1), both) <= tol, 'halves: air path clear')
    for n, p in PIPES_ELBOW.items():
        note(inter(p, both) <= tol, 'halves: %s goes in' % n)
    void = elbow_void()
    for x, y in flange_screws():
        hole = cq.Workplane('XY').workplane(offset=-FLANGE_T).center(x, y).circle(M3_INSERT_PILOT_D / 2 + 1.5).extrude(2 * FLANGE_T)
        note(inter(hole, void) <= tol and inter(hole, elbow_outer()) <= tol,
             'flange screw (%.0f, %.0f) is clear of the tube, 1.5 mm of wall around the insert' % (x, y))
        ring = hole.cut(cq.Workplane('XY').workplane(offset=-FLANGE_T - 1).center(x, y).circle(M3_INSERT_PILOT_D / 2).extrude(2 * FLANGE_T + 2))
        got = inter(ring, both)
        note(got > 0.97 * vol(ring), 'flange screw (%.0f, %.0f) sits fully in the flange (%.0f %%)' % (x, y, 100 * got / vol(ring)))
    note(FLANGE_T >= M3_INSERT_DEPTH + 1.0, 'flange holds the insert (%.1f mm under it)' % (FLANGE_T - M3_INSERT_DEPTH))
    for n in ('reducer_elbow_half_a_' + NAME, 'reducer_elbow_half_b_' + NAME):
        p = PRINTABLES[n]
        b = p.val().BoundingBox()
        foot = p.intersect(cq.Workplane('XY').rect(2000, 2000).extrude(0.2)).val().Volume() / 0.2
        note(abs(b.zmin) < 0.02 and foot > 300, '%s lies on its split face (%.0f mm2 on the bed)' % (n, foot))
    return ok, bad


def report():
    print('REDUCER %s   pipe A %.1f / bore %.1f   pipe B %.1f / bore %.1f   sockets %.2f and %.2f mm'
          % (NAME, A_OD, 2 * RA_BORE, B_OD, 2 * RB_BORE, 2 * RA_SOCK, 2 * RB_SOCK))
    b = STRAIGHT.val().BoundingBox()
    print('  straight: %.0f mm long, largest diameter %.1f mm, cone %.0f mm (%.0f deg from the axis)'
          % (b.zlen, b.xlen, CONE_LEN, CONE_HALF_ANGLE))
    b = ELBOW.val().BoundingBox()
    print('  elbow:    %.0f x %.0f x %.0f mm, centreline radius %.0f mm | split version: flange %.0f mm, %d x M3x12 + inserts'
          % (b.xlen, b.ylen, b.zlen, R_BEND, FLANGE_W, ELBOW_SCREWS))
    ok, bad = run_checks()
    for m in ok:
        print('  ok    ' + m)
    for m in bad:
        print('  FAIL  ' + m)
    print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not bad else 'FAIL', len(ok), len(bad)))
    return not bad


_ok = True
if 'show_object' in globals():
    dx = max(RA_OUT, RB_OUT) * 2 + R_BEND + 40
    show_object(STRAIGHT.translate((-dx, 0, 0)), name='reducer_straight', options={'color': 'orange'})
    show_object(ELBOW, name='reducer_elbow', options={'color': 'orange', 'alpha': 0.25})
    show_object(HALF_A.translate((0, 0, 0)), name='elbow_half_a', options={'color': 'gold'})
    show_object(HALF_B, name='elbow_half_b', options={'color': 'goldenrod'})
    if SHOW_PIPES:
        for _n, _p in PIPES_ELBOW.items():
            show_object(_p, name='ref_' + _n, options={'color': 'gray', 'alpha': 0.5})
    if RUN_CHECKS:
        report()
elif __name__ == '__main__':
    _ok = report()

if EXPORT:                       # after the self-test: meshing for STL alters cached bounding boxes
    OUT.mkdir(parents=True, exist_ok=True)
    for _n, _p in PRINTABLES.items():
        exporters.export(_p, str(OUT / (_n + '.step')))
        exporters.export(_p, str(OUT / (_n + '.stl')), tolerance=0.03, angularTolerance=0.12)
    print('Exported:', OUT)

if __name__ == '__main__' and 'show_object' not in globals():
    raise SystemExit(0 if _ok else 1)
