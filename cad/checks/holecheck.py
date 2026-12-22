# /// script
# dependencies = ["cad[build123d]"]
# ///
"""Pilot holes line up with the clearance holes in the elbows and feet, on both sides; camera base flush."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import build123d as bd
import light_frame as lf

def solid_at(shape, p):
    return shape.is_inside(bd.Vector(*p))

ok = True
for side in ("left", "right"):
    sgn = -1 if side == "left" else 1
    outer_x = sgn * (lf.X_OUT - lf.INSET - (lf.TS - lf.INSET) / 2)          # middle of the tenon outer wall
    inner_x = sgn * (lf.X_OUT - lf.A + lf.INSET + (lf.TS - lf.INSET) / 2)   # middle of the tenon inner wall
    up = [lf.upright_loc(side, k) * lf.upright_body(side, k) for k in (0, 1)]
    zs = [lf.FOOT_TOP + lf.HOLE_IN, lf.FOOT_TOP + lf.FOOT_SOCK - 8 if False else None]
    # elbow screw (into the upper tenon) and foot screw (into the lower tenon)
    checks = [(up[1], lf.ZC - lf.A / 2 - lf.HOLE_IN, "elbow screw"), (up[0], lf.FOOT_TOP + lf.HOLE_IN, "foot screw")]
    for body, z, what in checks:
        hole = not solid_at(body, (outer_x, lf.YC, z))
        print(f"{side:5s} {what:12s} pilot in outer wall: {'yes' if hole else 'NO'}")
        ok &= hole
    fault = not solid_at(up[1], (inner_x, lf.YC, lf.ZC - lf.A / 2 - lf.HOLE_IN))
    print(f"{side:5s} planted fault (inner wall at the same height is a hole?): {fault} (expect False)")
    ok &= not fault
cam = lf.camera_mount_body()
xi = lf.X_U + lf.A / 2
base_face = max(f.bounding_box().max.X for f in cam.faces() if abs(f.bounding_box().max.X - f.bounding_box().min.X) < 1e-6 and f.bounding_box().max.X < xi + 0.01)
print("camera base face x - upright face x:", round(base_face - xi, 3), "mm")
upl = lf.upright_loc("left", 1) * lf.upright_body("left", 1)
pocket_floor = xi - lf.CAM_BASE
print("upright solid just behind pocket floor:", solid_at(upl, (pocket_floor - 0.2, lf.YC, lf.CAM_Z)),
      " pocket open just above floor:", not solid_at(upl, (pocket_floor + 0.2, lf.YC + 8, lf.CAM_Z)))
print("wall left behind pocket:", round(lf.TS - lf.CAM_BASE, 2), "mm")
ce = lf.crossbar_end_left().shape
print("crossbar_end_left faces:", len(ce.faces()))
print("ALL OK" if ok else "PROBLEM")
