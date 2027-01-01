#!/usr/bin/env python3
"""CABLE CLIPS: wall holders for round cables (network cable), for 1 to 5 cables side by side.

The cable is pushed in from the front and snaps behind two lips.  The flat back is glued to the wall with
double-sided tape.  Every cable has its own pair of arms with a gap to the next pair, so a cable can be put in
or taken out while the others stay where they are.

    python cable_clips.py                 7 mm cable, clips for 1, 2, 3, 4 and 5 cables
    python cable_clips.py --cable 6       another cable diameter
    python cable_clips.py --no-export     sizes + self-test only

Every run writes STL + STEP to stl/cable_clips/.  Or open in CQ-editor (F5).
"""
import sys
from pathlib import Path
import cadquery as cq
from cadquery import exporters

# ---------------- SETTINGS (mm) ----------------
EXPORT = '--no-export' not in sys.argv
CABLE_COUNTS = [1, 2, 3, 4, 5]   # one clip is made for each number

CABLE_D = 7.0                    # outside diameter of the cable
if '--cable' in sys.argv:
    CABLE_D = float(sys.argv[sys.argv.index('--cable') + 1])

CABLE_CLEARANCE = 0.2            # the seat is this much larger than the cable, on the diameter
OPENING_RATIO = 0.87             # opening between the lips / cable diameter.  Smaller = holds harder
ARM_T = 1.4                      # thickness of the arms.  Thicker = stiffer
ARM_GAP = 1.0                    # free space between the arms of two neighbours
BASE_T = 2.4                     # plate between the cable and the wall
CLIP_LEN = 20.0                  # length along the cable = width of the tape
MIN_BASE_W = 20.0                # the single clip gets a wider plate, for more tape

# ---------------- CALCULATED ----------------
SEAT_R = (CABLE_D + CABLE_CLEARANCE) / 2
ARM_R = SEAT_R + ARM_T           # outside radius of the arms
OPENING = CABLE_D * OPENING_RATIO
PITCH = 2 * ARM_R + ARM_GAP      # distance between two cables
CABLE_Y = BASE_T + SEAT_R        # distance from the wall to the middle of the cable

HERE = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
OUT = HERE.parent / 'stl' / 'cable_clips'


def cable_positions(count):
    """X of every cable; the row is centred on x = 0."""
    first = -PITCH * (count - 1) / 2
    return [first + PITCH * i for i in range(count)]


def make_clip(count):
    """The wall is the plane y = 0, the cables run along Z.  Printed as it stands: the profile lies on the bed."""
    positions = cable_positions(count)
    base_w = max(positions[-1] - positions[0] + 2 * ARM_R, MIN_BASE_W)

    # 1. flat plate for the tape
    clip = cq.Workplane('XY').center(0, BASE_T / 2).rect(base_w, BASE_T).extrude(CLIP_LEN)

    # 2. a round tube for every cable
    for x in positions:
        clip = clip.union(cq.Workplane('XY').center(x, CABLE_Y).circle(ARM_R).extrude(CLIP_LEN))

    # 3. the tubes reach a little behind the wall plane when BASE_T is thinner than ARM_T: cut that off
    clip = clip.cut(cq.Workplane('XY').center(0, -50).rect(1000, 100).extrude(CLIP_LEN))

    # 4. seat of the cable and the opening in front, with 45 degree slopes that guide the cable in
    half = OPENING / 2
    slope_start = CABLE_Y + SEAT_R * 0.75
    slope_end = CABLE_Y + ARM_R + 1
    slope = slope_end - slope_start
    for x in positions:
        seat = cq.Workplane('XY').center(x, CABLE_Y).circle(SEAT_R).extrude(CLIP_LEN)
        opening = (cq.Workplane('XY')
                   .polyline([(x - half, CABLE_Y), (x + half, CABLE_Y),
                              (x + half, slope_start), (x + half + slope, slope_end),
                              (x - half - slope, slope_end), (x - half, slope_start)])
                   .close().extrude(CLIP_LEN))
        clip = clip.cut(seat).cut(opening)
    return clip


CLIPS = {count: make_clip(count) for count in CABLE_COUNTS}


# ====================== self-test ======================
def common_volume(a, b):
    return a.intersect(b).val().Volume()


def make_cables(count, move_y=0.0):
    cables = cq.Workplane('XY')
    for x in cable_positions(count):
        cables = cables.union(cq.Workplane('XY').center(x, CABLE_Y + move_y).circle(CABLE_D / 2).extrude(CLIP_LEN))
    return cables


def run_checks():
    """Returns a list of (passed, message)."""
    results = []
    for count, clip in CLIPS.items():
        name = '%d cable(s): ' % count
        box = clip.val().BoundingBox()
        back = clip.faces('<Y').val()
        results.append((clip.solids().size() == 1 and clip.val().isValid(), name + 'one valid solid'))
        results.append((abs(box.ymin) < 0.01 and abs(back.Area() - box.xlen * CLIP_LEN) < 0.1,
                        name + 'flat back for the tape, %.0f x %.0f mm' % (box.xlen, CLIP_LEN)))
        results.append((common_volume(make_cables(count), clip) < 0.01, name + 'cables fit in their seats'))
        results.append((common_volume(make_cables(count, move_y=2.0), clip) > 1.0, name + 'lips hold the cables'))
        results.append((max(box.xlen, box.ylen, box.zlen) < 200, name + 'fits the bed'))
    squeeze = CABLE_D - OPENING
    results.append((0.4 <= squeeze <= 1.5, 'opening %.1f mm, %.1f mm narrower than the cable' % (OPENING, squeeze)))
    return results


def report():
    print('CABLE CLIPS for %g mm cable   pitch %.1f mm   %.1f mm high from the wall' % (CABLE_D, PITCH, CLIPS[1].val().BoundingBox().ymax))
    results = run_checks()
    for passed, message in results:
        print('  %s  %s' % ('ok   ' if passed else 'FAIL ', message))
    problems = sum(1 for passed, _ in results if not passed)
    print('SELF-TEST: %s (%d problems)' % ('PASS' if problems == 0 else 'FAIL', problems))
    return problems == 0


def export_files():
    OUT.mkdir(parents=True, exist_ok=True)
    for count, clip in CLIPS.items():
        name = 'cable_clip_%gmm_x%d' % (CABLE_D, count)
        exporters.export(clip, str(OUT / (name + '.step')))
        exporters.export(clip, str(OUT / (name + '.stl')), tolerance=0.02, angularTolerance=0.1)
    print('Exported:', OUT)


all_ok = True
if 'show_object' in globals():                # opened in CQ-editor or another viewer
    for row, (clip_count, clip_part) in enumerate(CLIPS.items()):
        show_object(clip_part.translate((0, 0, row * 30)), name='clip_x%d' % clip_count, options={'color': 'orange'})
elif __name__ == '__main__':
    all_ok = report()

if EXPORT:
    export_files()

if __name__ == '__main__' and 'show_object' not in globals():
    raise SystemExit(0 if all_ok else 1)
