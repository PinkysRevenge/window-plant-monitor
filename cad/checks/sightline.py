# /// script
# dependencies = ["cad[build123d]"]
# ///
import sys, math; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import build123d as bd
import light_frame as lf

asm = lf.frame_only().shape
# lens centre, 0.5 mm below its assumed top, inside the enclosure: rays must leave through the lid's hole
loc = lf.cam_box_loc()
import os
lk = float(os.environ.get("LENS_K", lf.LENS_K))
lens = tuple((loc * lf.bd.Pos(lf.LENS_X, lf.LENS_Y, lk - 0.5)).position)
print("lens at", [round(v, 1) for v in lens])
targets = {}
for i, xc in enumerate((-(lf.POT_W + lf.POT_GAP), 0, lf.POT_W + lf.POT_GAP)):
    for frac in (-0.4, 0.0, 0.4):
        targets[f"pot{i+1} x{frac:+.1f} soil"] = (xc + frac * lf.POT_W, lf.YC, lf.SOIL_Z + 2)
        targets[f"pot{i+1} x{frac:+.1f} leaves(+75)"] = (xc + frac * lf.POT_W, lf.YC, lf.SOIL_Z + 75)
targets["FAULT TEST: point above the crossbar"] = (0, lf.YC, lf.ZC + 40)
skip = {"planter_1", "planter_2", "planter_3"}
blocked = 0
for name, p in targets.items():
    v = bd.Vector(*p) - bd.Vector(*lens)
    L = v.length
    beam = bd.Solid.make_cylinder(0.5, L - 3, bd.Plane(origin=lens, z_dir=v.normalized()))
    hits = []
    for ch in asm.children:
        if ch.label in skip and name.startswith(ch.label.replace("planter_", "pot")):
            continue
        if (beam & ch).volume > 1e-3 if hasattr(beam & ch, "volume") else False:
            hits.append(ch.label)
    ang = math.degrees(math.atan2(-(p[2] - lens[2]), p[0] - lens[0]))
    print(f"{name:28s} dist {L:6.0f} mm  angle below horiz {ang:5.1f}  blocked by: {hits or '-'}")
    blocked += bool(hits)
print("blocked rays:", blocked, "of", len(targets))
