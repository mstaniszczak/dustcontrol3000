"""Dust Control 3000 -- test coupon for the TPU cord grooves (1.75 mm filament used as a gasket).

Print it before the gate parts: a few grams and about 10 minutes instead of a wasted half.  The coupon has four
straight grooves on the BED face and the same four on the TOP face, 1.5 mm deep:

    notches on the edge:   1      2      3      4
    groove width (mm):     1.5    1.6    1.7    1.8

Push a piece of the TPU filament into each groove.  The right one lets the cord in with a firm push of a
blunt tool and keeps it there when the coupon is turned upside down and tapped on the table.

  bed face  -> GASKET_GROOVE_WIDTH in gates.py        (slide base, butterfly right half: groove printed on the bed)
  top face  -> PORT_GROOVE_W in pivot_gate.py      (lids: groove printed facing up)
               and the slide frame if you print it groove up

Run:  python gasket_groove_test.py     (writes stl/test_coupons/gasket_groove_test.stl)   or open it in CQ-editor.
"""
import sys
from pathlib import Path

import cadquery as cq

WIDTHS = (1.5, 1.6, 1.7, 1.8)
DEPTH = 1.5                  # same as GASKET_GROOVE_DEPTH
LENGTH = 22.0                # groove length
PITCH = 7.0
THICK = 5.0                  # two 1.5 mm grooves back to back need >= 2 mm between them
MARGIN = 5.0
EXPORT = '--no-export' not in sys.argv   # STL + STEP on every run, also from a CAD viewer (False: off)

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()


def make_coupon():
    w = PITCH * len(WIDTHS) + 2 * MARGIN - PITCH + 4
    l = LENGTH + 2 * MARGIN
    plate = cq.Workplane('XY').box(w, l, THICK, centered=(True, True, False)).edges('|Z').fillet(2.0)
    for i, gw in enumerate(WIDTHS):
        x = (i - (len(WIDTHS) - 1) / 2) * PITCH
        for z0 in (-0.1, THICK - DEPTH):                       # bed face and top face
            plate = plate.cut(cq.Workplane('XY').box(gw, LENGTH, DEPTH + 0.1, centered=(True, True, False))
                              .translate((x, 0, z0)))
        for k in range(i + 1):                                 # i + 1 notches on the front edge, through the plate
            nx = x + (k - i / 2) * 1.3
            plate = plate.cut(cq.Workplane('XY').box(0.7, 2.4, THICK + 0.2, centered=(True, True, False))
                              .translate((nx, -l / 2 + 0.6, -0.1)))
    return plate


coupon = make_coupon()

if 'show_object' in globals():
    show_object(coupon, name='gasket_groove_test')
if EXPORT and (__name__ == '__main__' or 'show_object' in globals()):
    out = HERE.parent / 'stl' / 'test_coupons'
    out.mkdir(exist_ok=True, parents=True)
    assert THICK - 2 * DEPTH >= 2.0
    bb = coupon.val().BoundingBox()
    cq.exporters.export(coupon, str(out / 'gasket_groove_test.step'))
    cq.exporters.export(coupon, str(out / 'gasket_groove_test.stl'))
    print('gasket_groove_test: %.0f x %.0f x %.0f mm, %.1f cm3' % (bb.xlen, bb.ylen, bb.zlen, coupon.val().Volume() / 1000))
