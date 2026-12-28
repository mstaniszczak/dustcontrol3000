"""Dust Control 3000 -- pipe socket FIT SET: one ring per candidate clearance, each with its number on it.

Why: drain pipes are not exactly 50.0 mm and every printer makes holes a little different.  Print the
set, try every ring on the bare end of YOUR pipe and pick the one you like.  The number on that ring is
SOCKET_DIAMETER_CLEARANCE: put it into gates.py and pivot_gate.py (one line in each).

The rings have the same bore, wall and print orientation as the sockets of the gates (axis vertical), so
what you feel on the ring is what you get on the gate.  Only the depth is shorter (RING_H instead of
SOCKET_DEPTH), so a real socket grips a little more than the ring.

What to look for: the pipe goes in by hand with light, even friction and the ring stays on when you hold
the pipe vertically and shake it gently.  If you have to force it, it is too tight: a PLA socket splits
along the layers sooner or later.  Too loose is the smaller evil, a wrap of tape fixes it.

Run `python pipe_fit_test.py` or open in CQ-editor.  Writes stl/pipe_fit_test/ (--no-export: off).
"""
import sys
from pathlib import Path
import cadquery as cq
from cadquery import exporters

EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False or --no-export: off)

PIPE_OD = 50.0               # same as in the gate scripts
SOCKET_WALL = 3.0            # same as in the gate scripts
CLEARANCES = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5)   # on the diameter; the gates currently use 0.6
RING_H = 12.0
LEAD_IN = 0.6                # small chamfer at the mouth, like a pipe end needs
TAB_L = 16.0                 # label tab, sticks out radially
TAB_W = 22.0
TAB_T = 2.4
TEXT_H = 9.0
TEXT_DEPTH = 0.6
GRID_COLS = 2
GRID_GAP = 4.0

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'pipe_fit_test'


def label(c):
    return '%.1f' % c


def make_ring(c):
    r_in = (PIPE_OD + c) / 2
    r_out = r_in + SOCKET_WALL
    ring = cq.Workplane('XY').circle(r_out).extrude(RING_H)
    tab = (cq.Workplane('XY').center(r_out + TAB_L / 2 - 1.5, 0).rect(TAB_L + 3.0, TAB_W).extrude(TAB_T)
           .edges('|Z').fillet(2.0))
    ring = ring.union(tab)
    ring = ring.cut(cq.Workplane('XY').circle(r_in).extrude(RING_H))
    # lead-in chamfer at the top mouth (the bed side stays sharp: easier first layer)
    ring = ring.cut(cq.Workplane('XY').workplane(offset=RING_H - LEAD_IN).circle(r_in)
                    .workplane(offset=LEAD_IN).circle(r_in + LEAD_IN).loft(combine=True))
    try:
        txt = (cq.Workplane('XY').workplane(offset=TAB_T - TEXT_DEPTH)
               .center(r_out + TAB_L / 2 + 0.3, 0).transformed(rotate=(0, 0, 90))
               .text(label(c), TEXT_H, TEXT_DEPTH + 0.1, kind='bold', halign='center', valign='center'))
        ring = ring.cut(txt)
    except Exception:
        # no usable font: mark the clearance with notches on the tab edge, one per 0.1 mm
        for i in range(int(round(c * 10))):
            ring = ring.cut(cq.Workplane('XY').center(r_out + TAB_L - 0.5, -TAB_W / 2 + 3.0 + i * 3.2)
                            .rect(3.0, 1.4).extrude(TAB_T + 1))
    return ring


RINGS = {c: make_ring(c) for c in CLEARANCES}
PITCH_X = PIPE_OD + max(CLEARANCES) + 2 * SOCKET_WALL + TAB_L + GRID_GAP
PITCH_Y = PIPE_OD + max(CLEARANCES) + 2 * SOCKET_WALL + GRID_GAP


def plate():
    out = None
    for i, c in enumerate(CLEARANCES):
        p = RINGS[c].translate(((i % GRID_COLS) * PITCH_X, -(i // GRID_COLS) * PITCH_Y, 0))
        out = p if out is None else out.union(p)
    return out


PLATE = plate()


def report():
    bb = PLATE.val().BoundingBox()
    print('FIT SET  %d rings, clearance %s mm on the diameter | plate %.0f x %.0f x %.0f mm'
          % (len(CLEARANCES), ', '.join(label(c) for c in CLEARANCES), bb.xlen, bb.ylen, bb.zlen))
    ok = True
    for c in CLEARANCES:
        v = RINGS[c].val()
        b = v.BoundingBox()
        bore = cq.Workplane('XY').workplane(offset=1).circle((PIPE_OD + c) / 2 - 0.02).extrude(RING_H - 3)
        clear = bore.intersect(RINGS[c]).val().Volume() < 0.05
        solid = len(v.Solids()) == 1 and v.isValid() and abs(b.zmin) < 0.01
        wall_ok = cq.Workplane('XY').workplane(offset=2).circle((PIPE_OD + c) / 2 + SOCKET_WALL - 0.05).circle(
            (PIPE_OD + c) / 2 + 0.05).extrude(2).intersect(RINGS[c]).val().Volume()
        full = cq.Workplane('XY').workplane(offset=2).circle((PIPE_OD + c) / 2 + SOCKET_WALL - 0.05).circle(
            (PIPE_OD + c) / 2 + 0.05).extrude(2).val().Volume()
        good = clear and solid and wall_ok > 0.999 * full
        ok = ok and good
        print('  %s  ring %s: bore %.2f mm, one solid on the bed, wall %.1f mm all round'
              % ('ok  ' if good else 'FAIL', label(c), PIPE_OD + c, SOCKET_WALL))
    sizes = sorted(len(r.val().Solids()) for r in RINGS.values())
    print('SELF-TEST: %s' % ('PASS' if ok and sizes == [1] * len(CLEARANCES) and len(PLATE.val().Solids()) == len(CLEARANCES) else 'FAIL'))
    return ok


if 'show_object' in globals():
    show_object(PLATE, name='pipe_fit_set')
elif __name__ == '__main__':
    _ok = report()
else:
    _ok = True

if EXPORT:
    OUT.mkdir(parents=True, exist_ok=True)
    exporters.export(PLATE, str(OUT / 'pipe_fit_set_all.step'))
    exporters.export(PLATE, str(OUT / 'pipe_fit_set_all.stl'), tolerance=0.02, angularTolerance=0.1)
    for c, r in RINGS.items():
        exporters.export(r, str(OUT / ('pipe_fit_%s.stl' % label(c).replace('.', '_'))), tolerance=0.02, angularTolerance=0.1)
    print('Exported:', OUT)

if __name__ == '__main__' and 'show_object' not in globals():
    raise SystemExit(0 if _ok else 1)
