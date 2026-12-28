"""Dust Control 3000 -- test coupon for the M3 heat-set insert holes.

Five blind holes from 4.0 to 4.8 mm; the number of notches beside a hole is its place in the list (1 = 4.0 mm).
Melt an insert into each one at your usual temperature.  The right hole takes the insert with light pressure,
pushes up only a thin ring of plastic around it, and holds it so a screw can be tightened without the insert
turning.  Set M3_INSERT_PILOT_D in the scripts to that size (every script has the same setting).

Run:  python insert_fit_test.py    (writes ../stl/test_coupons/insert_fit_test.stl + .step)
"""
from pathlib import Path

import sys

import cadquery as cq

SIZES = (4.0, 4.2, 4.4, 4.6, 4.8)
DEPTH = 5.5                  # M3_INSERT_DEPTH of the scripts (inserts 5 mm long)
FLOOR = 1.5
PITCH = 10.0
WIDTH = 12.0
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False: off)

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'test_coupons'


def coupon():
    n = len(SIZES)
    h = DEPTH + FLOOR
    c = cq.Workplane('XY').box(n * PITCH, WIDTH, h).translate(((n - 1) * PITCH / 2, 0, h / 2)).edges('|Z').fillet(1.5)
    for i, d in enumerate(SIZES):
        c = c.cut(cq.Workplane('XY').center(i * PITCH, -1.0).circle(d / 2).extrude(DEPTH + 0.1).translate((0, 0, FLOOR)))
        for j in range(i + 1):                     # notches on the edge: count = place in the list
            x = i * PITCH - (i * 1.6) / 2 + j * 1.6
            c = c.cut(cq.Workplane('XY').box(0.9, 1.6, h + 1).translate((x, WIDTH / 2, h / 2)))
    return c


part = coupon()
if 'show_object' in globals():
    show_object(part, name='insert_fit_test')
if EXPORT and (__name__ == '__main__' or 'show_object' in globals()):
    v = part.val()
    assert len(v.Solids()) == 1 and v.isValid(), 'coupon is not one valid solid'
    OUT.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(part, str(OUT / 'insert_fit_test.step'))
    cq.exporters.export(part, str(OUT / 'insert_fit_test.stl'), tolerance=0.02, angularTolerance=0.1)
    print('insert fit test: holes %s mm, %.1f mm deep -> %s' % (', '.join('%.1f' % d for d in SIZES), DEPTH,
                                                              OUT / 'insert_fit_test.stl'))
