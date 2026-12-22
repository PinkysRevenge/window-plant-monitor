"""Fit-test coupons for the window light frame: short pieces cut from the same geometry as the
real parts, so a good fit here means a good fit there. Print in PETG, same settings as the frame.

  test_tenon    50 mm upright stub: socket tenon on one end, plain end takes the real coupler,
                rear slot takes the cover strip, one screw pilot. Printed rear-down like the uprights.
  test_socket   elbow/foot-style socket (side + front walls, open rear) on a block with the
                1/4"-20 jack bolt hole and nut slot and a #6 clearance hole. Printed block-down.
  test_crossbar 60 mm crossbar stub with the valance and ledge: hang a bar with the real bar_hanger,
                try the sensor_clip. Printed front-down like the crossbar.
  test_cover    40 mm cover strip.
Print also the real coupler, bar_hanger, sensor_clip, camera_mount and camera_lid (all small).
Check: cad model dfm "$ID" --process printing --technology fdm --material petg
"""
import build123d as bd
from cad import model
import light_frame as lf

TL = 50.0                 # tenon coupon length
BLOCK = 16.0              # socket coupon base block


def tenon_local():
    return lf.channel_body(TL, tenon_end=lf.SOCK)


def socket_local():
    """In the channel's own frame (x along the channel, y across, z from the front face),
    seated on the tenon coupon's tenon end."""
    h, w = lf.A / 2, lf.SWW
    x0, x1 = TL - lf.SOCK, TL
    s = lf.box(x0, x1, h - w, h, 0, lf.D) + lf.box(x0, x1, -h, -h + w, 0, lf.D)       # side walls
    s += lf.box(x0, x1, -h, h, 0, w)                                                  # front wall
    s += lf.box(x1, x1 + BLOCK, -h, h, 0, lf.D)                                       # block
    s -= lf.cyl(lf.CLEAR / 2, (TL - lf.HOLE_IN, -h - 1, lf.D / 2), "y", w + 2)         # #6 clearance hole
    xc = x1 + BLOCK / 2
    s -= lf.cyl(lf.JACK_HOLE / 2, (xc, -h - 1, lf.D / 2), "y", 11.5)                   # jack bolt
    ny = -h + 2.5
    s -= lf.box(xc - lf.NUT_W / 2, xc + lf.NUT_W / 2, ny, ny + lf.NUT_T, lf.D / 2 - lf.NUT_W / 2 - 1, lf.D + 1)
    # same outside finish as the elbow: front chamfers on the long outer edges
    front = s.edges().filter_by(lambda e: abs(e.bounding_box().max.Z) < 0.01 and e.bounding_box().max.X - e.bounding_box().min.X > 4
                                and abs(abs(e.bounding_box().min.Y) - h) < 0.01)
    return bd.chamfer(front, lf.CH)


@model
def test_tenon():
    return lf._label(lf._rear_down(tenon_local()), "test_tenon")


@model
def test_socket():
    s = bd.Rot(0, 90, 0) * socket_local()          # block end down, socket opening up
    return lf._label(lf._to_origin(s), "test_socket")


@model
def test_crossbar():
    return lf._label(lf.crossbar_body(60.0), "test_crossbar")


@model
def test_cover():
    return lf._label(lf.cover_body(40.0), "test_cover")


@model
def test_fit():
    """Tenon coupon seated in the socket coupon, as assembled (for the interference and flush checks)."""
    t, s = tenon_local(), socket_local()
    t.label, s.label = "tenon", "socket"
    return bd.Compound(children=[t, s], label="tenon_in_socket")


if __name__ == "__main__":
    for m in (test_tenon, test_socket, test_crossbar, test_cover, test_fit):
        m()
