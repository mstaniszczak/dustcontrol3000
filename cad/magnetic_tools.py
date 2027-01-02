#!/usr/bin/env python3
"""MAGNETIC COUPLER for the end of a flexible hose, and the nozzles that snap onto it.

  coupler_hose       stays on the hose: the hose goes over its spigot and is held by a hose clamp
                     (or, with HOSE_MOUNT = 'SOCKET', a smooth cuff / pipe goes into it)
  nozzle_crevice     long and narrow, tip cut at an angle
  nozzle_flat        the classic vacuum cleaner nozzle: round handle, then a flat body that tapers to the tip
  nozzle_bench       wide and flat (mouth 150 x 20 mm), lies on the bench; a dog underneath goes into a bench dog hole
  bench_dog          the dog, with an O-ring, one file per diameter in DOG_SIZES; screwed to the nozzle with M3, so it
                     can be swapped for another diameter without printing the nozzle again
  centring_ring      one per nozzle, glued into its face: it enters the coupler and takes the side load, so the
                     magnets only have to pull
  fit_test           short slice of the spigot (or socket) plus one magnet pocket: print it first

Every face that touches another part is printed on the bed, nothing needs supports.  The magnets go in from
the BACK of the flange and rest against a thin skin at the mating face: they pull themselves against it and
cannot jump out, the glue only keeps them from falling back.

POLARITY: all magnets of the coupler show the same pole to the face, all magnets of every nozzle the
opposite one.  A nozzle then fits in any of the N positions.

    python magnetic_tools.py                        50 mm hose (INSIDE diameter)
    python magnetic_tools.py --hose 40              another hose
    python magnetic_tools.py --socket 49.5          socket for a smooth cuff or pipe of that OUTSIDE diameter
    python magnetic_tools.py --dog 19,20,25         bench dogs for these hole diameters
    python magnetic_tools.py --no-export            sizes + self-test only

Parts made for different --hose / --socket values do not fit each other; regenerate the whole set.
Every run writes STL + STEP to stl/magnetic_tools/.  Or open in CQ-editor (F5).
"""
import math
import sys
from pathlib import Path
import cadquery as cq
from cadquery import exporters


def _arg(name, default):
    return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


# ---------------- WHAT TO BUILD ----------------
EXPORT = '--no-export' not in sys.argv
RUN_CHECKS = False           # True: self-test inside CQ-editor

# ---------------- THE HOSE ----------------
HOSE_MOUNT = 'SOCKET' if '--socket' in sys.argv else 'SPIGOT'
HOSE_ID = _arg('--hose', 50.0)        # SPIGOT: inside diameter of the hose (spiral hoses are sold by it)
SPIGOT_CLEARANCE = 0.4                # spigot is this much smaller than the hose, on the diameter
SPIGOT_LEN = 35.0                     # room for the hose and a clamp
SPIGOT_BEAD = 0.5                     # height of the bead that keeps the hose from sliding off under the clamp
CUFF_OD = _arg('--socket', 49.5)      # SOCKET: outside diameter of the cuff or pipe
CUFF_WALL = 2.0
CUFF_CLEARANCE = 0.3                  # as SOCKET_DIAMETER_CLEARANCE in the gate scripts
SOCKET_DEPTH = 30.0
WALL = 2.4                            # spigot, socket and nozzle walls

# ---------------- MAGNETS (disc, neodymium) ----------------
MAGNET_D = 8.0
MAGNET_T = 3.0
MAGNET_CLEARANCE = 0.3                # pocket larger than the magnet, on the diameter
MAGNETS = 0                           # per face; 0 = automatic (6 up to 60 mm, 8 above)
SKIN = 0.6                            # plastic between magnet and mating face (3 layers of 0.2)

# ---------------- COUPLING ----------------
FLANGE_T = 7.0
RING_WALL = 2.0                       # centring ring
RING_IN_NOZZLE = 4.0                  # glued part
RING_OUT = 3.6                        # part that enters the coupler
RING_GLUE_CLEARANCE = 0.2             # on the diameter, nozzle side
RING_SLIDE_CLEARANCE = 0.6            # on the diameter, coupler side

# ---------------- CREVICE NOZZLE ----------------
CREVICE_LEN = 190.0                   # flange face to tip
CREVICE_W, CREVICE_H = 45.0, 12.0     # opening, inside
CREVICE_TIP_ANGLE = 40.0              # tip cut, degrees from square

# ---------------- BENCH NOZZLE ----------------
BENCH_W, BENCH_H = 150.0, 20.0        # opening, inside
BENCH_STRAIGHT = 25.0                 # straight part behind the mouth
BENCH_LIP = 10.0                      # the floor reaches this much further than the ceiling, like a scoop
BENCH_FLOOR_EDGE = 0.9                # thickness of the floor at its front edge

# ---------------- FLAT NOZZLE ----------------
FLAT_LEN = 230.0                      # flange face to tip
FLAT_HANDLE_LEN = 75.0                # round part, to hold it
# The next sizes are fractions of the bore, so the nozzle keeps its shape with every hose.
FLAT_TRANSITION = 1.0                 # length of the change from round to flat
FLAT_BODY_W, FLAT_BODY_H = 1.03, 0.58 # inside width and height where the flat part begins
FLAT_TIP_W, FLAT_TIP_H = 0.94, 0.36   # inside width and height at the tip
FLAT_TIP_ANGLE = 12.0                 # both halves of the tip slope back, so it cannot suck itself flat onto a surface

# ---------------- BENCH DOG ----------------
DOG_SIZES = [19.0, 20.0]              # diameters of the dog HOLES in the bench; one dog is made for each
if '--dog' in sys.argv:
    DOG_SIZES = [float(text) for text in sys.argv[sys.argv.index('--dog') + 1].split(',')]
DOG_CLEARANCE = 0.3                   # dog is this much smaller than the hole, on the diameter
DOG_LEN = 24.0
ORING_CS = 2.5                        # thickness of the O-ring; its inside diameter follows from the dog
ORING_SQUEEZE = 0.6                   # O-ring stands out this much more than the hole, on the diameter (more = more friction)
ORING_Z = 6.5                         # middle of the groove below the bench top
DOG_TWO_SCREWS_FROM = 18.5            # thinner dogs have room for one screw only
DOG_MIN, DOG_MAX = 12.0, 35.0
DOG_SCREW_SPACING = 8.0
DOG_SCREW_LEN = 16.0                  # M3x16
M3_HOLE_D = 3.4
M3_HEAD_D = 6.2
M3_INSERT_PILOT_D = 4.4               # M3 x 5 x 5: pick it with insert_fit_test.stl
M3_INSERT_DEPTH = 5.5

BED = 250.0                           # also the tallest part

# ---------------- derived ----------------
if HOSE_MOUNT == 'SPIGOT':
    R_SPIGOT = (HOSE_ID - SPIGOT_CLEARANCE) / 2
    R_BORE = R_SPIGOT - WALL
    R_BACK = R_SPIGOT                                   # what stands behind the coupler flange
    NAME = 'hose_%g' % HOSE_ID
else:
    R_SOCK = (CUFF_OD + CUFF_CLEARANCE) / 2
    R_BORE = CUFF_OD / 2 - CUFF_WALL
    R_BACK = R_SOCK + WALL
    NAME = 'socket_%g' % CUFF_OD
N = MAGNETS or (6 if 2 * R_BORE <= 60 else 8)
R_POCKET = (MAGNET_D + MAGNET_CLEARANCE) / 2
R_RECESS = R_BORE + RING_WALL
R_PITCH = max(R_RECESS + 1.6, R_BACK + 0.8) + R_POCKET
R_FLANGE = R_PITCH + R_POCKET + 2.0
ANGLES = [-90 + 180 / N + 360 * i / N for i in range(N)]  # the lowest point is always between two magnets
NECK = MAGNET_T + 9.0                                    # straight neck behind a nozzle flange: room to insert magnets
TABLE = R_FLANGE                                         # bench top below the nozzle axis
DOG_AXIS = FLANGE_T + 11.0                               # dog axis behind the nozzle face
PAD_W = min(20.0, 2 * (R_PITCH * math.sin(math.pi / N) - R_POCKET - 0.6))
PAD_L = 21.0
HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'magnetic_tools'


def cyl(r, z0, z1, x=0.0, y=0.0):
    return cq.Workplane('XY').workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)

def revolve(pts):
    return cq.Workplane('XZ').polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))

def magnet_points():
    return [(R_PITCH * math.cos(math.radians(a)), R_PITCH * math.sin(math.radians(a))) for a in ANGLES]


# ====================== coupler (mating face at z = 0, on the bed) ======================
def flange():
    f = cyl(R_FLANGE, 0, FLANGE_T).faces('<Z or >Z').edges().chamfer(0.6)
    for x, y in magnet_points():
        f = f.cut(cyl(R_POCKET, SKIN, FLANGE_T + 1, x, y))
    return f

def ring_recess(clearance, depth):
    r = R_RECESS + clearance / 2
    c = 0.5                                              # lead-in, also hides the first squashed layer
    roof = RING_WALL + clearance / 2                     # 45 deg roof back to the bore: prints without supports
    return revolve([(0, -1), (r + c + 1, -1), (r, c), (r, depth), (r - roof, depth + roof), (0, depth + roof)])

def make_coupler():
    body = flange()
    if HOSE_MOUNT == 'SPIGOT':
        z1 = FLANGE_T + SPIGOT_LEN
        b = SPIGOT_BEAD
        r = R_SPIGOT
        body = body.union(revolve([(0, 1), (r, 1), (r, z1 - 9), (r + b, z1 - 7.5), (r + b, z1 - 6), (r - 1.2, z1), (0, z1)]))
        void = cyl(R_BORE, -1, z1 + 1)
    else:
        zs = FLANGE_T + 1.0                              # start of the 45 deg stop of the cuff
        z2 = zs + (R_SOCK - R_BORE)
        z1 = z2 + SOCKET_DEPTH
        body = body.union(revolve([(0, 1), (R_BACK, 1), (R_BACK, z1), (0, z1)]))
        void = revolve([(0, -1), (R_BORE, -1), (R_BORE, zs), (R_SOCK, z2), (R_SOCK, z1 - 0.8), (R_SOCK + 1.8, z1 + 1), (0, z1 + 1)])
    return body.cut(void).cut(ring_recess(RING_SLIDE_CLEARANCE, RING_OUT + 0.4)), z1

def make_ring():
    """Glued end on the bed; its 45 deg cone fills the roof of the recess, so no dust pocket stays behind it."""
    c = RING_WALL - 1.0
    h = c + RING_IN_NOZZLE + RING_OUT
    return revolve([(R_BORE, 0), (R_RECESS - c, 0), (R_RECESS, c), (R_RECESS, h - 1.6), (R_BORE + 0.9, h), (R_BORE, h)])


# ====================== nozzles (mating face at z = 0, air comes from +z) ======================
def _section(w, h, r, y, z):
    """Rounded rectangle, always 8 edges, so that every pair of sections lofts cleanly."""
    r = min(r, w / 2 - 0.05, h / 2 - 0.05)
    a, b = w / 2, h / 2
    k = r * (1 - math.sqrt(0.5))
    P = lambda x, yy: cq.Vector(x, yy + y, z)
    L, A = cq.Edge.makeLine, cq.Edge.makeThreePointArc
    return cq.Wire.assembleEdges([
        L(P(-a + r, -b), P(a - r, -b)), A(P(a - r, -b), P(a - k, -b + k), P(a, -b + r)),
        L(P(a, -b + r), P(a, b - r)), A(P(a, b - r), P(a - k, b - k), P(a - r, b)),
        L(P(a - r, b), P(-a + r, b)), A(P(-a + r, b), P(-a + k, b - k), P(-a, b - r)),
        L(P(-a, b - r), P(-a, -b + r)), A(P(-a, -b + r), P(-a + k, -b + k), P(-a + r, -b))])

def duct(w, h, r, y, z_end, z_total, grow, steps=16):
    """Round bore at the flange -> w x h opening (centre at y), constant from z_end to z_total."""
    d = 2 * R_BORE
    secs = [_section(d + 2 * grow, d + 2 * grow, 999, 0, 0 if grow else -1)]
    for i in range(steps + 1):
        t = i / steps
        s = t * t * (3 - 2 * t)
        mix = lambda p, q: p + (q - p) * s
        secs.append(_section(mix(d, w) + 2 * grow, mix(d, h) + 2 * grow, mix(d / 2, r) + grow,
                             y * s, FLANGE_T + NECK + (z_end - FLANGE_T - NECK) * t))
    secs.append(_section(w + 2 * grow, h + 2 * grow, r + grow, y, z_total if grow else z_total + 1))
    return cq.Workplane(obj=cq.Solid.makeLoft(secs, True))

def make_crevice():
    z_end = FLANGE_T + NECK + max(60.0, 1.5 * abs(2 * R_BORE - CREVICE_H) / 2 / math.tan(math.radians(35)))
    args = (CREVICE_W, CREVICE_H, 4.0, 0.0, z_end, CREVICE_LEN)
    n = flange().union(duct(*args, WALL)).cut(duct(*args, 0)).cut(ring_recess(RING_GLUE_CLEARANCE, RING_IN_NOZZLE + 0.2))
    half = CREVICE_W / 2 + WALL                          # slanted tip: cut across the width
    drop = 2 * half * math.tan(math.radians(CREVICE_TIP_ANGLE))
    return n.cut(cq.Workplane('XZ').polyline([(-half - 1, CREVICE_LEN + 1), (-half, CREVICE_LEN), (half, CREVICE_LEN - drop), (half + 1, CREVICE_LEN - drop), (half + 1, CREVICE_LEN + 1)])
                 .close().extrude(200, both=True)), z_end

def flat_duct(grow):
    """Inside of the flat nozzle (grow = 0) or its outside (grow = WALL)."""
    bore = 2 * R_BORE
    body_w, body_h = FLAT_BODY_W * bore, FLAT_BODY_H * bore
    tip_w, tip_h = FLAT_TIP_W * bore, FLAT_TIP_H * bore
    z_handle = FLANGE_T + FLAT_HANDLE_LEN
    z_body = z_handle + FLAT_TRANSITION * bore
    extra = 0 if grow else 1                             # the inside is a bit longer, so that it cuts cleanly
    sections = [_section(bore + 2 * grow, bore + 2 * grow, 999, 0, -extra)]
    steps = 16
    for i in range(steps + 1):                           # round handle -> flat body
        t = i / steps
        s = t * t * (3 - 2 * t)                          # starts and ends gently
        w = bore + (body_w - bore) * s
        h = bore + (body_h - bore) * s
        corner = R_BORE + (0.18 * bore - R_BORE) * s
        sections.append(_section(w + 2 * grow, h + 2 * grow, corner + grow, 0, z_handle + FLAT_TRANSITION * bore * t))
    k = (FLAT_LEN + extra - z_body) / (FLAT_LEN - z_body)          # straight taper to the tip
    w = body_w + (tip_w - body_w) * k
    h = body_h + (tip_h - body_h) * k
    sections.append(_section(w + 2 * grow, h + 2 * grow, 0.11 * bore + grow, 0, FLAT_LEN + extra))
    return cq.Workplane(obj=cq.Solid.makeLoft(sections, True))

def make_flat():
    nozzle = flange().union(flat_duct(WALL)).cut(flat_duct(0))
    nozzle = nozzle.cut(ring_recess(RING_GLUE_CLEARANCE, RING_IN_NOZZLE + 0.2))
    half = FLAT_TIP_W * R_BORE + WALL + 2
    drop = half * math.tan(math.radians(FLAT_TIP_ANGLE))
    above_tip = (cq.Workplane('XZ').polyline([(-half, FLAT_LEN - drop), (0, FLAT_LEN), (half, FLAT_LEN - drop), (half, FLAT_LEN + 2), (-half, FLAT_LEN + 2)])
                 .close().extrude(100, both=True))
    return nozzle.cut(above_tip)

Y_MOUTH = -TABLE + WALL + BENCH_H / 2                    # the floor of the nozzle lies on the bench
_spread = max((BENCH_W / 2 - R_BORE), abs(Y_MOUTH) + abs(R_BORE - BENCH_H / 2))
Z_BENCH_END = FLANGE_T + NECK + max(70.0, 1.5 * _spread / math.tan(math.radians(35)))      # walls at most 35 deg from vertical
Z_BENCH = Z_BENCH_END + BENCH_STRAIGHT + BENCH_LIP

def dog_screws():
    return [(0.0, DOG_AXIS - DOG_SCREW_SPACING / 2), (0.0, DOG_AXIS + DOG_SCREW_SPACING / 2)]

def make_bench():
    args = (BENCH_W, BENCH_H, 4.0, Y_MOUTH, Z_BENCH_END, Z_BENCH)
    n = flange().union(duct(*args, WALL))
    # pad for the dog: from the flange along the neck, ends in a 45 deg slope
    z1 = FLANGE_T - 1 + PAD_L                            # starts on the bed, so that its corners do not hang
    top = -R_BORE - 1.0
    pad = (cq.Workplane('YZ').polyline([(-TABLE, 0), (-TABLE, z1), (top, z1 + (top + TABLE)), (top, 0)])
           .close().extrude(PAD_W / 2, both=True))
    n = n.union(pad).cut(duct(*args, 0)).cut(ring_recess(RING_GLUE_CLEARANCE, RING_IN_NOZZLE + 0.2))
    # the flange must not stick out below the bench top
    n = n.cut(cq.Workplane('XY').box(4 * BENCH_W, 20, 4 * Z_BENCH).translate((0, -TABLE - 10, 0)))
    # mouth: ceiling and sides slope back, the floor is a thin scoop edge
    yf, yc = -TABLE + WALL, -TABLE + 2 * WALL + BENCH_H
    n = n.cut(cq.Workplane('YZ').polyline([(yf, Z_BENCH), (yc, Z_BENCH - BENCH_LIP), (yc + 1, Z_BENCH - BENCH_LIP), (yc + 1, Z_BENCH + 1), (yf, Z_BENCH + 1)])
              .close().extrude(BENCH_W, both=True))
    n = n.cut(cq.Workplane('YZ').polyline([(-TABLE + BENCH_FLOOR_EDGE, Z_BENCH + 0.01), (yf + 0.01, Z_BENCH - 12), (yf + 0.01, Z_BENCH + 0.01)])
              .close().extrude(BENCH_W / 2 - 4, both=True))
    for x, z in dog_screws():
        n = n.cut(cq.Workplane('XZ').workplane(offset=TABLE - M3_INSERT_DEPTH).center(x, z).circle(M3_INSERT_PILOT_D / 2).extrude(M3_INSERT_DEPTH + 1))
    return n

DOG_HEAD_Z = DOG_SCREW_LEN - 5.0                         # plastic under the screw heads; 5 mm of thread in the insert

def oring_groove_d(hole_d):
    """Diameter at the bottom of the O-ring groove."""
    return hole_d + ORING_SQUEEZE - 2 * ORING_CS

def oring_id(hole_d):
    """Inside diameter of the O-ring to buy: the next whole millimetre below the groove, so that it sits stretched."""
    return math.floor(oring_groove_d(hole_d))

def dog_screw_offsets(hole_d):
    """Position of the screws from the middle of the dog."""
    if hole_d >= DOG_TWO_SCREWS_FROM:
        return [-DOG_SCREW_SPACING / 2, DOG_SCREW_SPACING / 2]
    return [0.0]

def make_dog(hole_d):
    """Mounting face (against the nozzle) at z = 0 on the bed; z = depth below the bench top."""
    r = (hole_d - DOG_CLEARANCE) / 2
    groove_r = oring_groove_d(hole_d) / 2
    groove_top = ORING_Z - (ORING_CS + 0.6) / 2
    groove_bottom = ORING_Z + (ORING_CS + 0.6) / 2 - 0.4
    dog = revolve([(0, 0), (r - 0.4, 0), (r, 0.4),
                   (r, groove_top), (groove_r, groove_top),
                   (groove_r, groove_bottom), (r, groove_bottom + r - groove_r),      # 45 deg: prints without supports
                   (r, DOG_LEN - 2.5), (r - 2.0, DOG_LEN), (0, DOG_LEN)])
    for x in dog_screw_offsets(hole_d):
        dog = dog.cut(cyl(M3_HOLE_D / 2, -1, DOG_LEN + 1, x))
        dog = dog.cut(cyl(M3_HEAD_D / 2, DOG_HEAD_Z, DOG_LEN + 1, x))
    return dog

def mount_dog(dog, hole_d):
    """Turns a dog from its print position to its place under the bench nozzle."""
    z = DOG_AXIS
    if len(dog_screw_offsets(hole_d)) == 1:              # one screw: it uses the insert farther from the flange
        z += DOG_SCREW_SPACING / 2
    return dog.rotate((0, 0, 0), (0, 0, 1), 90).rotate((0, 0, 0), (1, 0, 0), 90).translate((0, -TABLE, z))

def make_fit_test():
    """12 mm of the coupler's hose end (with the bead) and one magnet pocket on a tab."""
    h = 12.0
    c = COUPLER.intersect(cyl(R_BACK + SPIGOT_BEAD + 0.1, Z_COUPLER - h, Z_COUPLER + 1)).translate((0, 0, -(Z_COUPLER - h)))
    t = MAGNET_T + SKIN + 0.8
    x = R_BACK + R_POCKET + 1.5
    tab = cyl(R_POCKET + 2, 0, t, x).union(cq.Workplane('XY').box(6, 8, 1.2, centered=(True, True, False)).translate((R_BACK + 0.5, 0, 0)))
    return c.union(tab.cut(cyl(R_BACK - 0.5, -1, 9))).cut(cyl(R_POCKET, SKIN, t + 1, x))


COUPLER, Z_COUPLER = make_coupler()
RING = make_ring()
CREVICE, Z_CREVICE_END = make_crevice()
BENCH = make_bench()
FLAT = make_flat()
DOGS = {size: make_dog(size) for size in DOG_SIZES}
FIT = make_fit_test()
PRINTABLES = {'coupler_' + NAME: COUPLER, 'centring_ring_' + NAME: RING, 'nozzle_crevice_' + NAME: CREVICE,
              'nozzle_flat_' + NAME: FLAT, 'nozzle_bench_' + NAME: BENCH, 'fit_test_' + NAME: FIT}
for _size, _dog in DOGS.items():
    PRINTABLES['bench_dog_%g' % _size] = _dog
# mounted position, nozzle face at z = 0
COUPLER_ON = COUPLER.rotate((0, 0, 0), (0, 1, 0), 180)   # the magnets are symmetric about the YZ plane
RING_ON = RING.rotate((0, 0, 0), (0, 1, 0), 180).translate((0, 0, RING_IN_NOZZLE + RING_WALL - 1.0))
DOGS_ON = {size: mount_dog(dog, size) for size, dog in DOGS.items()}


# ====================== self-test ======================
def inter(a, b):
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0

def steep(part, limit=50.0):
    """Area of faces that hang more than `limit` degrees from vertical and are not on the bed (from the mesh)."""
    vs, ts = part.val().tessellate(0.1, 0.2)
    zmin, area = min(v.z for v in vs), 0.0
    for i, j, k in ts:
        n = (vs[j] - vs[i]).cross(vs[k] - vs[i])
        if n.Length > 1e-9 and n.z / n.Length < -math.sin(math.radians(limit)) and max(vs[i].z, vs[j].z, vs[k].z) > zmin + 0.05:
            area += n.Length / 2
    return area

def run_checks(tol=0.05):
    ok, bad = [], []
    note = lambda c, m: (ok if c else bad).append(m)
    for n, p in PRINTABLES.items():
        v, b = p.val(), p.val().BoundingBox()
        note(len(p.solids().vals()) == 1 and v.isValid(), '%s is one valid solid' % n)
        note(abs(b.zmin) < 0.02 and max(b.xlen, b.ylen, b.zlen) <= BED, '%s fits the bed: %.0f x %.0f x %.0f mm' % (n, b.xlen, b.ylen, b.zlen))
        if p is BENCH:                                   # the two small horizontal insert holes bridge on their own
            for x, z in dog_screws():
                p = p.union(cq.Workplane('XZ').workplane(offset=TABLE - M3_INSERT_DEPTH).center(x, z).circle(M3_INSERT_PILOT_D / 2).extrude(M3_INSERT_DEPTH))
        a = steep(p)
        note(a < 1.0, '%s prints without supports (%.1f mm2 too steep)' % (n, a))
    bore = cyl(R_BORE - 0.05, -Z_COUPLER - 5, FLANGE_T + NECK)
    for n, p in (('coupler', COUPLER_ON), ('ring', RING_ON), ('crevice', CREVICE), ('flat', FLAT), ('bench', BENCH)):
        note(inter(bore, p) <= tol, '%s: clear %.1f mm bore, no step for chips' % (n, 2 * R_BORE))
    for n, p in (('crevice', CREVICE), ('flat', FLAT), ('bench', BENCH)):
        note(inter(COUPLER_ON, p) <= tol, '%s: sits flat on the coupler' % n)
        note(inter(COUPLER_ON.translate((0, 0, 0.3)), p) > tol, '%s: faces really touch (positive control)' % n)
        note(inter(RING_ON, p) <= tol, '%s: centring ring goes in' % n)
        for (x, y) in magnet_points():
            way = cyl(MAGNET_D / 2, SKIN, FLANGE_T + MAGNET_T + 1, x, y)
            note(inter(way, p) <= tol, '%s: magnet (%.0f, %.0f) can be put in from the back' % (n, x, y))
    note(inter(RING_ON, COUPLER_ON) <= tol, 'centring ring enters the coupler')
    note(inter(RING_ON.translate((RING_SLIDE_CLEARANCE, 0, 0)), COUPLER_ON) > tol, 'centring ring takes the side load (positive control)')
    for x, y in magnet_points():
        note(inter(cyl(MAGNET_D / 2, SKIN, 200, x, y), COUPLER) <= tol, 'coupler: magnet (%.0f, %.0f) can be put in from the back' % (x, y))
    note(R_PITCH - R_POCKET - (R_RECESS + RING_SLIDE_CLEARANCE / 2) >= 1.2, 'wall between ring recess and magnets %.1f mm' % (R_PITCH - R_POCKET - R_RECESS - RING_SLIDE_CLEARANCE / 2))
    if HOSE_MOUNT == 'SPIGOT':
        note(R_SPIGOT - R_BORE >= 2.0, 'spigot wall %.1f mm' % (R_SPIGOT - R_BORE))
    # bench nozzle on the bench
    below = cq.Workplane('XY').box(900, 50, 900).translate((0, -TABLE - 25, 0))
    note(inter(below, BENCH) <= tol and inter(below, COUPLER_ON) <= tol, 'bench nozzle and coupler lie on the bench top')
    flat = BENCH.intersect(cq.Workplane('XY').box(900, 0.2, 900).translate((0, -TABLE + 0.1, 0))).val().Volume() / 0.2
    note(flat > 2000, 'bench nozzle rests on %.0f mm2' % flat)
    for x, z in dog_screws():
        pil = lambda r, l: cq.Workplane('XZ').workplane(offset=TABLE - l).center(x, z).circle(r).extrude(l)
        ring = pil(M3_INSERT_PILOT_D / 2 + 1.5, M3_INSERT_DEPTH + 1).cut(pil(M3_INSERT_PILOT_D / 2, M3_INSERT_DEPTH))
        got = inter(ring, BENCH) / ring.val().Volume()
        note(got > 0.99, 'dog insert at z %.0f has 1.5 mm of plastic around and 1 mm above it (%.0f %%)' % (z, 100 * got))
    for size, dog in DOGS_ON.items():
        name = 'dog %g: ' % size
        note(DOG_MIN <= size <= DOG_MAX, name + 'diameter between %g and %g mm' % (DOG_MIN, DOG_MAX))
        note(inter(dog, BENCH) <= tol and inter(dog, COUPLER_ON) <= tol, name + 'sits against the nozzle, clear of the coupler')
        open_screws = 0                                  # inserts whose screw passes through this dog
        for x, z in dog_screws():
            screw = cq.Workplane('XZ').workplane(offset=TABLE).center(x, z).circle(1.5).extrude(DOG_LEN)
            if inter(screw, dog) <= tol:
                open_screws += 1
        note(open_screws >= len(dog_screw_offsets(size)), name + '%d screw(s) meet the inserts' % len(dog_screw_offsets(size)))
        groove_r = oring_groove_d(size) / 2
        web = groove_r - max(dog_screw_offsets(size)) - M3_HOLE_D / 2
        note(web >= 1.2, name + '%.1f mm between O-ring groove and screws' % web)
        rim = (size - DOG_CLEARANCE) / 2 - max(dog_screw_offsets(size)) - M3_HEAD_D / 2
        note(rim >= 1.2, name + '%.1f mm around the screw heads' % rim)
        groove_end = ORING_Z + (ORING_CS + 0.6) / 2 - 0.4 + (size - DOG_CLEARANCE) / 2 - groove_r
        note(DOG_HEAD_Z >= groove_end, name + 'screw heads are below the groove')
        stretch = 100 * (oring_groove_d(size) / oring_id(size) - 1)
        note(0 <= stretch <= 10, name + 'O-ring %g x %g sits stretched by %.0f %%' % (oring_id(size), ORING_CS, stretch))
    # smallest true wall of the ducts: the vertical offset is WALL, a slope makes it thinner
    for n, p, w, h, y, ze in (('crevice', CREVICE, CREVICE_W, CREVICE_H, 0, Z_CREVICE_END), ('bench', BENCH, BENCH_W, BENCH_H, Y_MOUTH, Z_BENCH_END)):
        l = ze - FLANGE_T - NECK
        t = 1.5 * max(abs(w / 2 - R_BORE), abs(y) + abs(R_BORE - h / 2)) / l
        note(WALL * math.cos(math.atan(t)) >= 1.75, '%s: wall at the steepest place %.1f mm' % (n, WALL * math.cos(math.atan(t))))
    return ok, bad


def report():
    area = math.pi * R_BORE ** 2
    print('MAGNETIC TOOLS %s   bore %.1f mm   flange %.1f mm   %d magnets %g x %g per face'
          % (NAME, 2 * R_BORE, 2 * R_FLANGE, N, MAGNET_D, MAGNET_T))
    print('  crevice: opening %g x %g mm = %.0f %% of the bore area, %.0f mm long' % (CREVICE_W, CREVICE_H, 100 * CREVICE_W * CREVICE_H / area, CREVICE_LEN))
    print('  flat:    opening %.0f x %.0f mm = %.0f %% of the bore area, %.0f mm long' % (2 * R_BORE * FLAT_TIP_W, 2 * R_BORE * FLAT_TIP_H, 100 * FLAT_TIP_W * FLAT_TIP_H * 4 * R_BORE ** 2 / area, FLAT_LEN))
    print('  bench:   opening %g x %g mm = %.0f %% of the bore area, %.0f mm long' % (BENCH_W, BENCH_H, 100 * BENCH_W * BENCH_H / area, Z_BENCH))
    ok, bad = run_checks()
    for m in ok:
        print('  ok    ' + m)
    for m in bad:
        print('  FAIL  ' + m)
    print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not bad else 'FAIL', len(ok), len(bad)))
    return not bad


_ok = True
if 'show_object' in globals():
    for _dx, _noz, _n in ((0, BENCH, 'nozzle_bench'), (200, CREVICE, 'nozzle_crevice'), (300, FLAT, 'nozzle_flat')):
        show_object(_noz.translate((_dx, 0, 0)), name=_n, options={'color': 'orange'})
        show_object(RING_ON.translate((_dx, 0, 0)), name='ring_' + _n, options={'color': 'gold'})
        show_object(COUPLER_ON.translate((_dx, 0, -25)), name='coupler_' + _n, options={'color': 'gray'})
    show_object(DOGS_ON[DOG_SIZES[0]], name='bench_dog', options={'color': 'steelblue'})
    if RUN_CHECKS:
        report()
elif __name__ == '__main__':
    _ok = report()

if EXPORT:                       # after the self-test: meshing for STL alters cached bounding boxes
    OUT.mkdir(parents=True, exist_ok=True)
    for _n, _p in PRINTABLES.items():
        exporters.export(_p, str(OUT / (_n + '.step')))
        exporters.export(_p, str(OUT / (_n + '.stl')), tolerance=0.03, angularTolerance=0.12)
    _hose = 'hose %g mm inside' % HOSE_ID if HOSE_MOUNT == 'SPIGOT' else 'cuff %g mm outside' % CUFF_OD
    _lines = ['Dust Control 3000 -- magnetic hose coupler and nozzles (%s)' % _hose, '',
              '  fit_test_%s.stl         print first: hose / cuff fit and one magnet pocket' % NAME,
              '  coupler_%s.stl          1 per hose' % NAME,
              '  nozzle_flat_%s.stl      classic nozzle with a round handle (use a brim: tall part)' % NAME,
              '  nozzle_crevice_%s.stl   thin, for narrow gaps (use a brim: tall part)' % NAME,
              '  nozzle_bench_%s.stl     wide, for the bench top' % NAME,
              '  centring_ring_%s.stl    1 per NOZZLE, glued in, cone end first' % NAME]
    for _size in DOG_SIZES:
        _screws = len(dog_screw_offsets(_size))
        _lines.append('  bench_dog_%g.stl   for a %g mm hole: O-ring %g x %g, %d x M3x%g + insert' % (_size, _size, oring_id(_size), ORING_CS, _screws, DOG_SCREW_LEN))
    _lines += ['', '  Print only the nozzles and the bench dog you need.  All parts are in print orientation, no supports.', '',
               '  not printed: %d magnets %g x %g mm per coupler and per nozzle; hose clamp' % (N, MAGNET_D, MAGNET_T), '',
               '  POLARITY: same pole to the face on the whole coupler, the OPPOSITE pole on every nozzle.', '']
    (OUT / ('PRINT_LIST_%s.txt' % NAME)).write_text('\n'.join(_lines), encoding='utf-8')
    print('Exported:', OUT)

if __name__ == '__main__' and 'show_object' not in globals():
    raise SystemExit(0 if _ok else 1)
