# /// script
# dependencies = ["cad[build123d]"]
# ///
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
import light_frame as lf
for m in lf.PRINTED:
    s = m().shape
    sol = s.solids()
    bb = s.bounding_box()
    print(f"{m.__name__ if hasattr(m,'__name__') else m}: solids={len(sol)} size={bb.size.X:.1f}x{bb.size.Y:.1f}x{bb.size.Z:.1f}")
print("frame width (outer faces):", 2 * lf.X_OUT, "sill:", lf.SILL_W, "jack gap per side:", round((lf.SILL_W - 2 * lf.X_OUT) / 2, 2))
print("bar underside above soil:", round(lf.BAR_Z0 - lf.SOIL_Z, 1), "mm =", round((lf.BAR_Z0 - lf.SOIL_Z) / 25.4, 2), "in")
print("crossbar centre z:", lf.ZC, " upright seg:", round(lf.UP_LEN, 2), " crossbar seg:", round(lf.CB_LEN, 2))
print("frame top above sill:", round(lf.ZC + lf.A / 2, 1), "mm")
print("pot clearance to upright:", round(-lf.X_SLEEVE_IN - (1.5 * lf.POT_W + lf.POT_GAP), 1), "mm per side")
