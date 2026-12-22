# /// script
# dependencies = ["cad[build123d]"]
# ///
"""The valance's 45-degree end must carry a chamfer: a flat face whose normal leans on all three axes."""
import sys, importlib; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import light_frame as lf

def diag_chamfers(body):
    n = 0
    for f in body.faces():
        if f.geom_type != lf.bd.GeomType.PLANE:
            continue
        v = f.normal_at()
        if all(abs(c) > 0.2 for c in (v.X, v.Y, v.Z)):
            n += 1
    return n
for name, mod in (("current", lf),):
    b = mod.crossbar_body(mod.CB_LEN, trim_end=mod.SOCK + 0.5)
    c = mod.crossbar_body(mod.CB_LEN, trim_start=mod.SOCK + 0.5)
    print(f"{name:18s} chamfer faces on the 45 deg edge: left end {diag_chamfers(b)}, right end {diag_chamfers(c)}")
