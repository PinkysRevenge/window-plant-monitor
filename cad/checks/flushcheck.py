# /// script
# dependencies = ["cad[build123d]"]
# ///
"""At every joint, the outer faces on both sides must lie in the same plane. For each joint,
probe the outer surface a few mm either side of the seam: the depth of material along an inward
ray must start at the same coordinate on both sides (difference = the visible step)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import build123d as bd
import light_frame as lf

asm = lf.frame_only().shape
parts = {c.label: c for c in asm.children}

def surface(part, origin, direction, reach=60):
    """Coordinate along `direction` where a ray from `origin` first enters the part."""
    o = bd.Vector(*origin); d = bd.Vector(*direction)
    best = None
    for f in part.faces():
        hits = f.find_intersection_points(bd.Axis(o, d)) if hasattr(f, "find_intersection_points") else []
        for p, _n in hits:
            t = (p - o).dot(d)
            if 0 <= t <= reach and (best is None or t < best):
                best = t
    return best

def step(name, a, pa, b, pb, direction):
    sa, sb = surface(parts[a], pa, direction), surface(parts[b], pb, direction)
    if sa is None or sb is None:
        print(f"{name:42s} probe missed ({a}: {sa}, {b}: {sb})"); return None
    print(f"{name:42s} step = {abs(sa - sb):5.2f} mm")
    return abs(sa - sb)

X0, Y0, ZB, ZT = -lf.X_OUT, lf.Y0, lf.CB_Z0, lf.CB_Z0 + lf.A
xs_in = lf.X_SLEEVE_IN
results = []
# left upright, outer face (x = -433), probed from outside along +x
results.append(step("upright/elbow  outer side", "upright_left_2", (X0 - 20, lf.YC, ZB - lf.SOCK - 6), "elbow_left", (X0 - 20, lf.YC, ZB - lf.SOCK + 6), (1, 0, 0)))
results.append(step("upright/foot   outer side", "upright_left_1", (X0 - 20, lf.YC, lf.FOOT_TOP + lf.FOOT_SOCK + 6), "foot_left", (X0 - 20, lf.YC, lf.FOOT_TOP + lf.FOOT_SOCK - 6), (1, 0, 0)))
# inner face (x = -403), probed from inside along -x
results.append(step("upright/elbow  inner side", "upright_left_2", (xs_in + 20, lf.YC, ZB - lf.SOCK - 1), "elbow_left", (xs_in + 20, lf.YC, ZB - lf.SOCK + 6), (-1, 0, 0)))
results.append(step("upright/foot   inner side", "upright_left_1", (xs_in + 20, lf.YC, lf.FOOT_TOP + lf.FOOT_SOCK + 6), "foot_left", (xs_in + 20, lf.YC, lf.FOOT_TOP + lf.FOOT_SOCK - 6), (-1, 0, 0)))
# front faces (y = Y0), probed from the room along +y
results.append(step("upright/elbow  front", "upright_left_2", (lf.X_U, Y0 - 20, ZB - lf.SOCK - 6), "elbow_left", (lf.X_U, Y0 - 20, ZB + 6), (0, 1, 0)))
results.append(step("upright/foot   front", "upright_left_1", (lf.X_U + 8, Y0 - 20, lf.FOOT_TOP + lf.FOOT_SOCK + 6), "foot_left", (lf.X_U + 8, Y0 - 20, lf.FOOT_TOP - 6), (0, 1, 0)))
results.append(step("crossbar/elbow front", "crossbar_1", (xs_in + lf.SOCK + 40, Y0 - 20, lf.ZC + 5), "elbow_left", (xs_in - 8, Y0 - 20, lf.ZC + 5), (0, 1, 0)))
# crossbar top (z = ZT), probed from above along -z; bottom (z = ZB) from below along +z (behind the valance)
results.append(step("crossbar/elbow top", "crossbar_1", (xs_in + lf.SOCK + 8, lf.YC, ZT + 20), "elbow_left", (xs_in + lf.SOCK - 8, lf.YC, ZT + 20), (0, 0, -1)))
results.append(step("crossbar/elbow bottom", "crossbar_1", (xs_in + lf.SOCK + 40, lf.YC + 8, ZB - 30), "elbow_left", (xs_in + lf.SOCK - 8, lf.YC + 8, ZB - 30), (0, 0, 1)))
print("-- planted fault (probe lands on the elbow's 1.2 mm front chamfer, must show a step):")
fault = step("FAULT TEST", "upright_left_2", (lf.X_U, Y0 - 20, ZB - 40), "elbow_left", (X0 + 0.4, Y0 - 20, lf.ZC), (0, 1, 0))
print("fault detected:", fault is not None and fault > 0.05)
bad = [r for r in results if r is None or r > 0.05]
print("FLUSH" if not bad else f"STEPS FOUND: {len(bad)}")
