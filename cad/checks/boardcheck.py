# /// script
# dependencies = ["cad[build123d]"]
# ///
"""The board seat of each mount must be empty: a slab the size of the board, lying on the face,
must not overlap the printed part. Also run once against a planted fault."""
import sys, math; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import build123d as bd
import light_frame as lf

def seat(origin, t, n, width_dir, L, W, thick):
    """Box spanning s in [0,L] along t, k in [0.05, thick] along n, width W along width_dir, centred."""
    o = bd.Vector(*origin) + bd.Vector(*n) * 0.05
    pl = bd.Plane(origin=o, x_dir=t, z_dir=n)
    return pl * bd.Box(L, W, thick - 0.05, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))

c = math.sqrt(0.5)
# sensor clip (xc = 0): the real board seated against the stop, solder on its back, wires turning into the channel
sens = lf.sensor_clip_body(0.0)
O3, t2, n2, zt = lf.sensor_frame()
def slab(u0, u1, s0, s1, k0, k1):
    P = lambda s_, k: (O3[0] + s_ * t2[0] + k * n2[0], O3[1] + s_ * t2[1] + k * n2[1])
    X = lambda u: lf.SC_W / 2 - u
    return lf.yz_prism([P(s0, k0), P(s1, k0), P(s1, k1), P(s0, k1)], X(u1), X(u0))
ub = lf.SC_STOP + 0.1
s0 = 2.5 + 0.1
board_s = slab(ub, ub + lf.SC_BL, s0, s0 + lf.SC_BW, 0.05, 1.65)
parts_s = slab(ub + 10.4, ub + lf.SC_BL - 0.3, s0 + 0.3, s0 + lf.SC_BW - 0.3, 1.65, 3.0)      # face components
solder_s = slab(ub + lf.SC_BL - 4.5, ub + lf.SC_BL + 2.4, s0 + 0.4, s0 + lf.SC_BW - 0.4, -3.5, 0.05)  # joints and wire turns
board_s = board_s + parts_s + solder_s
# camera mount: plate in the x-z plane
# camera: the board stack (assumed 40.5 x 27, 16 mm tall at its edges) plus the lens module
# (9 mm square, up to LENS_K) must fit in the closed box, tray and lid together
loc = lf.cam_box_loc()
cam = lf.camera_mount_body() + lf.camera_lid_body()
# measured stack: 40 x 29.5, board body up to ~16.5 above the floor, camera module 11 mm square up to the lens front
hy = lf.BOX_LY / 2 - lf.BOX_WALL
board_c = loc * (lf.box(lf.LENS_X - 14.75, lf.LENS_X + 14.75, -hy + 1.0, -hy + 41.0, 0.05, lf.LENS_K - 6.7)
                 + lf.box(lf.LENS_X - 5.5, lf.LENS_X + 5.5, lf.LENS_Y - 5.5, lf.LENS_Y + 5.5, 0.05, lf.LENS_MODULE_TOP)
                 + lf.bd.Pos(lf.LENS_X, lf.LENS_Y, 0.05) * lf.bd.Cylinder(3.85, lf.LENS_K - 0.05, align=(lf.bd.Align.CENTER, lf.bd.Align.CENTER, lf.bd.Align.MIN))
                 + lf.box(lf.LENS_X - 5.15, lf.LENS_X + 5.15, -hy - 30, -hy + 1.0, 7.0 - 3.07, 7.0 + 3.07))   # plug, 22 mm + cable

for name, body, slab in (("sensor clip", sens, board_s), ("camera mount", cam, board_c)):
    ov = body & slab
    v = sum(x.volume for x in ov.solids()) if ov else 0.0
    print(f"{name}: overlap with the board seat = {v:.2f} mm^3 -> {'CLEAR' if v < 0.01 else 'BLOCKED'}")
# planted fault: a block standing on the sensor tray face
fault = sens + (bd.Pos(0, O3[0] + 6 * c, O3[1] - 6 * c) * bd.Box(6, 4, 4))
ov = fault & board_s
print("planted fault detected:", sum(x.volume for x in ov.solids()) > 0.01 if ov else False)
for name, body, slab in (("sensor clip", sens, board_s), ("camera mount", cam, board_c)):
    print(f"{name}: gap between seat slab and part = {body.distance_to(slab):.3f} mm")
# the USB plug and 30 mm of cable behind the box must also clear the frame itself
frame = lf.frame_only().shape
plug = loc * lf.box(lf.LENS_X - 5.15, lf.LENS_X + 5.15, -hy - 30, -hy - 2.0, 7.0 - 3.07, 7.0 + 3.07)
hits = [c.label for c in frame.children if c.label != "camera_mount" and (plug & c).volume > 1e-3]
print("USB plug + cable vs frame:", hits or "clear")
bad = lf.bd.Pos(-30, -40, 0) * plug
hits = [c.label for c in frame.children if (bad & c).volume > 1e-3]
print("planted fault (plug moved into the upright) hits:", hits)
