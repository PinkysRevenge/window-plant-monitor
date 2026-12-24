# /// script
# dependencies = ["cad[build123d]"]
# ///
"""Sensor clip: four 1.7 mm wires must run from the board's solder edge, down the post, back along the
cap and into the crossbar's rear slot, without cutting plastic."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import build123d as bd, light_frame as lf
xc = -150.0
frame = lf.frame_only().shape
near = [c for c in frame.children if c.label == "sensor_clip" or c.label.startswith(("crossbar", "coupler_cross", "cover_cross"))]
(oy, oz), t, n, zt = lf.sensor_frame()
yb = lf.Y0 + lf.D; zb = lf.CB_Z0 + lf.A + lf.FIT
yp = lf.Y0 + lf.SC_POST[0] + 1.6 + lf.SC_G / 2
zp = oz - (yp - oy) - 2.0 * 2 ** 0.5
def run(dy=0.0):
    bad = {}
    for i in range(4):
        x = xc + lf.SC_W / 2 - (lf.SC_STOP + 0.15 + lf.SC_BL - lf.SC_RELIEF + 0.95 + i * 1.72)      # side by side across the channel depth
        pts = [(yp + dy, zp), (yp + dy, zb + 1.8), (yb + 0.3 + 1.8 + dy, zb + 1.8), (yb + 0.3 + 1.8 + dy, lf.ZC - 2), (yb - 6, lf.ZC - 2)]
        for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
            a, b = bd.Vector(x, y0, z0), bd.Vector(x, y1, z1)
            w = bd.Solid.make_cylinder(0.85, (b - a).length, bd.Plane(origin=a, z_dir=(b - a)))
            for c in near:
                ov = c & w
                v = sum(q.volume for q in ov.solids()) if ov else 0
                if v > 0.01: bad[c.label] = round(bad.get(c.label, 0) + v, 2)
    return bad
print("4 wires, solder edge to crossbar slot:", run() or "clear")
print("planted fault (path moved 2 mm):", run(2.0))
s = lf.sensor_clip_body(0.0); bb = s.bounding_box()
print("solids", len(s.solids()), "width", round(bb.size.X, 2), "size", [round(v, 1) for v in bb.size], "volume cm3", round(s.volume / 1000, 1))
