"""Dust Control 3000 -- small junction box for WAGO 221-2411 inline connectors.

Joins the servo lead of a gate to the cable from the gate controller (e.g. one twisted pair per wire: signal,
+5 V, GND), so the servo cable does not have to reach the controller.  Two bodies, print the one you need:
  wago_box_body       screw it to the wall or a stud next to the gate, two wood screws (up to 4 mm) through the lugs
  wago_box_body_tape  no lugs, a flat back for double-sided tape (foam mounting tape; clean, dry wall)

Both cables come in through notches open at the top of the end walls, so they can be laid in from above; the
lid closes the notches.  Behind each notch a zip tie goes under a small bridge on the floor and round the
cable: a pull on the cable stops at the tie, not at the WAGO.  The lid slides in from the servo end in grooves
in the walls and snaps behind the end wall; lift the tab at that end to slide it out.

Run:  python wago_box.py      (self-test, then ../stl/wago_box/*.stl + .step; --no-export: test only)
or open it in a CAD viewer that provides show_object (Untitled 3000's OCP CAD Preview, CQ-editor).

PRINT (no supports): body floor on the bed (the floor is the back that goes on the wall); lid top face on the bed,
hook up.  One lid fits both bodies.
"""
import sys
from itertools import combinations
from pathlib import Path

import cadquery as cq
from cadquery import exporters

# ---------------- USER SWITCHES ----------------
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)
RUN_CHECKS = False           # True: self-test inside a CAD viewer as well
SHOW_WAGOS = True            # reference connectors in the preview
EXPLODED = False

WAGOS = 3                    # number of connectors side by side
WAGO_W, WAGO_L, WAGO_H = 8.1, 35.5, 8.9    # WAGO 221-2411, levers closed.  MEASURE YOURS
WAGO_SIDE_ROOM = 3.0         # free space beside the row of connectors, each side
WIRE_ROOM = 13.0             # free space at each end of the connectors for the wire bends
IN_H = 14.0                  # floor -> underside of the lid
FLOOR_T = 2.0
WALL = 2.4
LID_T = 1.8
GROOVE = 1.0                 # lid edges run in grooves this deep in the walls
LID_CLEAR = 0.15             # per side, lid in its grooves
HOOK = 0.8                   # snap hook under the lid tab: how far it drops behind the end wall
TAB_L, TAB_W = 16.0, 7.0     # flexing tab in the lid that carries the hook
SERVO_NOTCH_W = 5.0          # flat servo cable (3 wires)
SERVO_NOTCH_FLOOR = 3.0      # notch bottom above the floor
CABLE_NOTCH_W = 6.5          # controller cable (twisted pair: 5-6 mm)
CABLE_NOTCH_FLOOR = 2.0
TIE_W, TIE_H = 4.0, 1.8      # tunnel under each zip-tie bridge (ties up to 3.6 mm wide)
TIE_BRIDGE_T = 1.6           # bridge thickness over the tunnel
TIE_FROM_WALL = 5.0          # inner face of the end wall -> tunnel centre
LUG_R = 6.0                  # wall-mount lugs on the long sides
LUG_T = 4.0
SCREW_D = 4.4                # wood screw up to 4 mm (or M4)
SCREW_HEAD_D = 8.0           # countersink
BED_SIZE = 256.0

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'wago_box'


def bx(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))


def cz(r, h, x=0, y=0, z=0):
    return cq.Workplane('XY').center(x, y).circle(r).extrude(h).translate((0, 0, z))


def notch(xc, w, z_bottom, y0, y1, z_top):
    """U-notch through a wall that runs along X (y0..y1), round bottom, open to z_top."""
    r = w / 2
    n = bx(xc - r, xc + r, y0, y1, z_bottom + r, z_top)
    return n.union(cq.Workplane('XZ').center(xc, z_bottom + r).circle(r).extrude(-(y1 - y0)).translate((0, y0, 0)))


def wago_box(lugs=True):
    """Floor on z = 0, inside from z = FLOOR_T.  Connectors along Y.  The servo cable comes in at +Y (the lid
    end), the controller cable at -Y."""
    w = WALL
    in_w = WAGOS * WAGO_W + 2 * WAGO_SIDE_ROOM
    in_l = WAGO_L + 2 * WIRE_ROOM
    x0, x1 = -in_w / 2 - w, in_w / 2 + w
    y0, y1 = -in_l / 2 - w, in_l / 2 + w
    zb = FLOOR_T
    z_lid0 = zb + IN_H
    z_top = z_lid0 + LID_T + 1.2
    body = bx(x0, x1, y0, y1, 0, z_top).edges('|Z').fillet(1.0)
    lugs_xy = [(x0 - LUG_R + 1.0, 0.0), (x1 + LUG_R - 1.0, 0.0)] if lugs else []
    for lx, ly in lugs_xy:
        body = body.union(cz(LUG_R, LUG_T, lx, ly).union(bx(min(lx, 0), max(lx, 0), -LUG_R, LUG_R, 0, LUG_T)))
    # ---- cuts
    body = body.cut(bx(x0 + w, x1 - w, y0 + w, y1 - w, zb, z_top + 1))
    # zip-tie bridges on the floor (after hollowing the box!), one behind each end wall
    tie_ys = (y0 + w + TIE_FROM_WALL, y1 - w - TIE_FROM_WALL)
    bridge_w = TIE_W + 2 * 1.6
    for ty in tie_ys:
        body = body.union(bx(-7.0, 7.0, ty - bridge_w / 2, ty + bridge_w / 2, zb - 0.01, zb + TIE_H + TIE_BRIDGE_T))
    for ty in tie_ys:              # tunnel across the box (along X) under the bridge
        body = body.cut(bx(-8.0, 8.0, ty - TIE_W / 2, ty + TIE_W / 2, zb - 0.01, zb + TIE_H))
    g_hi = z_lid0 + LID_T + 2 * LID_CLEAR
    # grooves in the long walls and the far (-Y) end wall; the +Y end wall is cut down to the lid underside
    body = body.cut(bx(x0 + w - GROOVE, x1 - w + GROOVE, y0 + w - GROOVE, y1 + 1, z_lid0, g_hi))
    body = body.cut(bx(x0 + w - GROOVE, x1 - w + GROOVE, y1 - w - 0.01, y1 + 1, z_lid0, z_top + 1))
    # cable notches, open at the top: the lid closes them
    tx = 0.0                                             # lid tab in the middle of the +Y end
    xs = TAB_W / 2 + 1.5 + SERVO_NOTCH_W / 2 + 1.0       # servo notch beside the tab
    body = body.cut(notch(xs, SERVO_NOTCH_W, zb + SERVO_NOTCH_FLOOR, y1 - w - 0.1, y1 + 0.1, z_top + 1))
    body = body.cut(notch(0.0, CABLE_NOTCH_W, zb + CABLE_NOTCH_FLOOR, y0 - 0.1, y0 + w + 0.1, z_top + 1))
    for lx, ly in lugs_xy:
        body = body.cut(cz(SCREW_D / 2, LUG_T + 0.2, lx, ly, -0.1))
        cone = cq.Solid.makeCone(SCREW_D / 2, SCREW_HEAD_D / 2 + 0.01, (SCREW_HEAD_D - SCREW_D) / 2 + 0.01,
                                 cq.Vector(lx, ly, LUG_T - (SCREW_HEAD_D - SCREW_D) / 2), cq.Vector(0, 0, 1))
        body = body.cut(cq.Workplane('XY').add(cone))
    # ---- lid: slides in from +Y, edges in the grooves; a flexing tab with a hook snaps behind the end wall
    c = LID_CLEAR
    lx0, lx1 = x0 + w - GROOVE + c, x1 - w + GROOVE - c
    ly0, ly1 = y0 + w - GROOVE + c, y1
    lz0 = z_lid0 + c
    lid = bx(lx0, lx1, ly0, ly1, lz0, lz0 + LID_T)
    t0 = y1 - w - TAB_L
    for sx in (-1, 1):                                   # two slots free the tab, open at the +Y end
        lid = lid.cut(bx(tx + sx * TAB_W / 2 - 0.5, tx + sx * TAB_W / 2 + 0.5, t0, ly1 + 1, lz0 - 1, lz0 + LID_T + 1))
    hook_y1 = y1 - w - 0.25                              # vertical face that catches the wall
    hook = (cq.Workplane('YZ').polyline([(hook_y1 - 3.0, 0), (hook_y1, 0), (hook_y1, -HOOK)]).close()
            .extrude(TAB_W - 1.0).translate((tx - (TAB_W - 1.0) / 2, 0, lz0 + 0.01)))
    lid = lid.union(hook)
    lid = lid.cut(bx(tx - TAB_W / 2 + 0.5, tx + TAB_W / 2 - 0.5, ly1 - 2.6, ly1 - 1.4,
                     lz0 + LID_T - 0.7, lz0 + LID_T + 0.1))     # nail groove (the top face stays flat)
    # reference connectors
    wx0 = -WAGOS * WAGO_W / 2
    wagos = None
    for i in range(WAGOS):
        b = bx(wx0 + i * WAGO_W, wx0 + (i + 1) * WAGO_W - 0.05, -WAGO_L / 2, WAGO_L / 2, zb + 0.01, zb + WAGO_H)
        wagos = b if wagos is None else wagos.union(b)
    meta = dict(x0=x0, x1=x1, y0=y0, y1=y1, w=w, zb=zb, z_lid0=z_lid0, z_top=z_top, in_w=in_w, in_l=in_l,
                xs=xs, tie_ys=tie_ys, lugs=lugs_xy, lid_z=lz0)
    return body, lid, wagos, meta


body, lid, wagos, meta = wago_box()
body_tape = wago_box(lugs=False)[0]
lid_print = lid.mirror('XY').translate((0, 0, lid.val().BoundingBox().zmax))   # top face on the bed, hook up
parts = {'wago_box_body': body, 'wago_box_body_tape': body_tape, 'wago_box_lid': lid_print}


# ====================== self-test ======================
def _bb(o):
    return o.val().BoundingBox()


def interference(a, b):
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0


def run_checks(tol=0.05, verbose=True):
    problems, passed = [], []

    def note(ok, msg):
        (passed if ok else problems).append(msg)
    m = meta
    for name, p in parts.items():
        v = p.val()
        note(len(v.Solids()) == 1 and v.isValid(), 'part %s is one valid solid' % name)
        b = _bb(p)
        touch = sum(f.Area() for f in v.Faces() if f.geomType() == 'PLANE' and abs(f.Center().z - b.zmin) < 0.01
                    and abs(f.normalAt().z) > 0.99)
        worst = max(interference(p, bx(b.xmin - 1, b.xmax + 1, b.ymin - 1, b.ymax + 1, b.zmin + d - 0.05,
                                       b.zmin + d + 0.05)) / 0.1 for d in (0.5, 1.5) if d < b.zlen)
        note(touch >= 0.9 * worst, 'part %s lies flat on the bed (%.0f mm2 touching, %.0f mm2 above it)'
             % (name, touch, worst))
        note(max(b.xlen, b.ylen) <= BED_SIZE, 'part %s fits the bed' % name)
    note(interference(wagos, body) <= tol and interference(wagos, lid) <= tol,
         '%d WAGO 221-2411 fit (inside %.1f x %.1f x %.1f mm)' % (WAGOS, m['in_w'], m['in_l'], IN_H))
    note(interference(lid, body) <= tol, 'lid in place: no overlap with the box')
    vt = body_tape.val().Volume()
    bt = _bb(body_tape)
    note(abs(interference(body_tape, body) - vt) < 0.5 and bt.xlen <= m['x1'] - m['x0'] + 0.01,
         'tape body = the same box without the lugs (back %.0f x %.0f mm for the tape)' % (bt.xlen, bt.ylen))
    note(interference(lid.translate((0, 0, 0.6)), body) > tol and interference(lid.translate((0, 0, -0.6)), body) > tol,
         'lid held in its grooves')
    note(interference(lid.translate((0, 1.0, 0)), body) > tol, 'hook stops the lid sliding out')
    note(interference(lid.translate((0, -0.6, 0)), body) > tol, 'lid stops against the far end wall')
    flat = lid.cut(bx(m['x0'], m['x1'], m['y1'] - m['w'] - 4, m['y1'] + 1, m['z_lid0'] - 2, m['z_lid0'] + 0.1))
    bad = max(interference(flat.translate((0, d, 0)), body) for d in range(2, 80, 2))
    note(bad <= tol, 'lid slides out with the tab lifted (%.2f mm3)' % bad)
    # cable notches open below the lid, and the lid closes them from above
    zl = m['z_lid0']
    for name, xc, y0, y1, zf in (('servo', m['xs'], m['y1'] - m['w'] - 1, m['y1'] + 1, SERVO_NOTCH_FLOOR),
                                 ('controller', 0.0, m['y0'] - 1, m['y0'] + m['w'] + 1, CABLE_NOTCH_FLOOR)):
        probe = bx(xc - 1, xc + 1, y0, y1, m['zb'] + zf + 0.5, zl - 0.1)
        note(interference(probe, body) <= tol, '%s cable notch open from %.1f mm above the floor to the lid' % (name, zf))
        cover = bx(xc - 1, xc + 1, y0 + 0.5, y1 - 0.5, zl, zl + LID_T + 1.0)
        note(interference(cover, lid) > tol, 'lid closes the %s cable notch' % name)
    for ty in m['tie_ys']:
        probe = bx(-8.5, 8.5, ty - TIE_W / 2 + 0.2, ty + TIE_W / 2 - 0.2, m['zb'] + 0.1, m['zb'] + TIE_H - 0.1)
        roof_ = bx(-6.0, 6.0, ty - TIE_W / 2, ty + TIE_W / 2, m['zb'] + TIE_H + 0.1, m['zb'] + TIE_H + TIE_BRIDGE_T - 0.1)
        note(interference(probe, body) <= tol and interference(roof_, body) > 0.9 * 12 * TIE_W * (TIE_BRIDGE_T - 0.2),
             'zip-tie bridge at y=%.0f: tunnel open under a solid bridge' % ty)
        note(interference(bx(-6, 6, ty - 1, ty + 1, m['zb'] + TIE_H + TIE_BRIDGE_T + 0.1, m['zb'] + 9), body) <= tol
             and interference(wagos, bx(-20, 20, ty - TIE_W / 2 - 1.6, ty + TIE_W / 2 + 1.6, 0, 30)) <= tol,
             'zip-tie bridge at y=%.0f clear of the WAGOs' % ty)
    for lx, ly in m['lugs']:
        rod = cz(SCREW_HEAD_D / 2, 60, lx, ly, LUG_T)
        note(interference(rod, body) <= tol and interference(rod, lid) <= tol,
             'wall screw at (%.0f, %.0f): head and driver access with the lid on' % (lx, ly))
        note(interference(cz(SCREW_D / 2 - 0.1, LUG_T, lx, ly), body) <= tol, 'wall screw hole open')
    if verbose:
        for s in passed:
            print('  ok   ', s)
        for s in problems:
            print('  FAIL ', s)
        print('SELF-TEST: %s (%d checks passed, %d problems)' % ('PASS' if not problems else 'FAIL', len(passed), len(problems)))
    return problems


def report():
    b = _bb(body)
    bt = _bb(body_tape)
    print('WAGO BOX  %d x WAGO 221-2411 | inside %.1f x %.1f x %.1f mm | outside %.0f x %.0f x %.0f mm incl. lugs'
          % (WAGOS, meta['in_w'], meta['in_l'], IN_H, b.xlen, b.ylen, b.zlen + 0.0))
    print('          servo cable notch %.1f mm, controller cable notch %.1f mm, 2 zip ties up to %.1f mm wide, '
          '2 wall screws up to %.0f mm' % (SERVO_NOTCH_W, CABLE_NOTCH_W, TIE_W - 0.4, SCREW_D - 0.4))
    print('          tape version: no lugs, %.0f x %.0f mm flat back' % (bt.xlen, bt.ylen))


def preview():
    dz = 30.0 if EXPLODED else 0.0
    show_object(body, name='body', options={'color': 'skyblue'})
    show_object(lid.translate((0, 0, dz)), name='lid', options={'color': 'steelblue', 'alpha': 0.7})
    if SHOW_WAGOS:
        show_object(wagos, name='wago', options={'color': 'orange'})


def export_all():
    OUT.mkdir(exist_ok=True, parents=True)
    notes = {'wago_box_body': 'floor on the bed (screw lugs)  -- print this OR the tape body',
             'wago_box_body_tape': 'floor on the bed (flat back for double-sided tape)',
             'wago_box_lid': 'top face on the bed, hook up (fits both bodies)'}
    lines = ['Dust Control 3000 -- junction box for %d WAGO 221-2411 (one per gate)' % WAGOS, '']
    for name, p in parts.items():
        exporters.export(p, str(OUT / (name + '.step')))
        exporters.export(p, str(OUT / (name + '.stl')), tolerance=0.05, angularTolerance=0.15)
        lines.append('  %-23s %s' % (name + '.stl', notes[name]))
    lines += ['', '  not printed: %d x WAGO 221-2411, 2 zip ties, 2 wood screws up to %.0f mm or double-sided foam tape'
              % (WAGOS, SCREW_D - 0.4)]
    (OUT / 'PRINT_LIST.txt').write_text('\n'.join(lines) + '\n')
    print('Exported:', OUT)


if 'show_object' in globals():          # CAD viewer
    preview()
    if RUN_CHECKS and run_checks():
        EXPORT = False
    if EXPORT:
        export_all()
elif __name__ == '__main__':
    report()
    if '--no-checks' not in sys.argv and run_checks():
        sys.exit(1)
    if EXPORT:
        export_all()
