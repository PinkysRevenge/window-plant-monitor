"""Printed grow-light frame for a 34.5 in window sill (one frame per window).

Press-fits between the side jambs, holds two linked Barrina T5 1 ft bars about
11 in above the soil of three self-watering planters, routes the light cord and
sensor wires inside rear-open channels, and carries an ESP32-CAM and a BH1750.

World frame (left half of the frame is modelled; the right is a mirror):
  x along the window (0 = centre), y depth (0 = sill front edge, + toward the
  glass), z up (0 = sill top). Millimetres.

Printed in PETG on a Flashforge Creator 5 Pro (256 mm cube).
Check: cad model dfm "$ID" --process printing --technology fdm --material petg --build-volume 256x256x256
"""
import build123d as bd
import math
from cad import model

# ---------------------------------------------------------------- site data
SILL_W = 876.3          # 34.5 in between jambs
SILL_D = 162.6          # 6.4 in sill depth
POT_W, POT_D, POT_H = 235.0, 120.0, 160.0
POT_GAP = 25.0
POT_Y0 = 12.7           # pot front 0.5 in behind the sill front edge
SOIL_Z = 155.0          # assumed soil surface above the sill
LIGHT_ABOVE_SOIL = 279.4  # 11 in
BAR_L, BAR_W, BAR_H = 300.0, 20.0, 20.0
CLIP_BASE = 1.0         # Barrina metal clip base under the hanger pad (assumed)

# ---------------------------------------------------------------- frame data
# Flush joints: channels are as wide as the elbows and feet; where a channel enters a socket its
# sides step in by INSET, and the socket's walls fill that step, so the outer faces run flush.
A, D, T = 30.0, 32.0, 2.4      # channel: face width, depth, front wall and rear lips
TS = 4.4                       # channel side walls (cavity stays 21.2 wide, as before)
INSET = 2.4                    # tenon: each side stepped in by this where it enters a socket
SLOT = 14.0                    # rear opening of the channel
FIT = 0.15                     # socket clearance per side
SWW = INSET - FIT              # socket wall thickness (2.25)
TF = 4.4                       # channel front wall: thick enough to step in at a tenon too
SOCK = 30.0                    # elbow socket depth
FOOT_SOCK = 45.0               # foot socket depth
SW = 3.0                       # wall of the clips (hangers, sensor clip)
HOLE_IN = 17.5                 # screw hole distance from a channel end
PILOT, CLEAR = 2.6, 3.8        # #6 sheet-metal screw (or M3) pilot and clearance
JACK_HOLE, NUT_W, NUT_T = 6.9, 11.5, 6.0   # 1/4"-20 jack bolt + nut slot (7/16" AF, 7/32" thick nut)
X_OUT = 433.0                  # outer face of elbows, feet and uprights (2 x 433 = 866 < 876.3)

Y0 = POT_Y0 + POT_D / 2 - D / 2          # channel front face, centred over pots
YC = Y0 + D / 2
BAR_Z0 = SOIL_Z + LIGHT_ABOVE_SOIL       # bar underside
HANGER_PAD = 3.0
CB_Z0 = BAR_Z0 + BAR_H + CLIP_BASE + HANGER_PAD   # crossbar underside
ZC = CB_Z0 + A / 2                       # crossbar centre line
X_U = -(X_OUT - A / 2)                   # left upright centre line
X_SLEEVE_IN = -(X_OUT - A)               # inner face of the elbow corner block / upright
FOOT_TOP = 40.0                          # solid foot block under the socket
UP_TOP = CB_Z0 - 0.05                    # upright top, under the elbow corner block
UP_LEN = (UP_TOP - FOOT_TOP) / 2         # two segments per upright
CB_LEN = (2 * -X_SLEEVE_IN) / 4          # four segments across
COUPLER_L = 70.0
COUPLER_W, COUPLER_H = A - 2 * TS - 2 * 0.3, 21.2   # fits the channel cavity under the lip chamfers

PETG = "#f2f2ee"


def box(x0, x1, y0, y1, z0, z1):
    return bd.Pos(x0, y0, z0) * bd.Box(x1 - x0, y1 - y0, z1 - z0, align=(bd.Align.MIN,) * 3)


def cyl(r, p0, axis, length):
    """Cylinder of radius r starting at p0 along a unit axis ('x', 'y' or 'z')."""
    c = bd.Cylinder(r, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    if axis == "x":
        c = bd.Rot(0, 90, 0) * c
    elif axis == "y":
        c = bd.Rot(-90, 0, 0) * c
    return bd.Pos(*p0) * c


def yz_prism(pts, x0, x1):
    """Extrude a (y, z) polygon along x from x0 to x1."""
    face = bd.Plane.YZ * bd.Polygon(*pts, align=None)
    return bd.Pos(x0, 0, 0) * bd.extrude(face, amount=x1 - x0, dir=(1, 0, 0))


def xz_prism(pts, y0, y1):
    """Extrude an (x, z) polygon along y from y0 to y1."""
    face = bd.Plane.XZ * bd.Polygon(*pts, align=None)
    return bd.Pos(0, y0, 0) * bd.extrude(face, amount=y1 - y0, dir=(0, 1, 0))


# ================================================================= channel
CH = 1.2               # chamfer on room-facing edges
VAL = 25.0             # valance depth below the crossbar: hides the bars from the room
LEDGE_Z0, LEDGE_Z1 = 5.5, 3.5    # ledge on the valance's inner face, below the crossbar underside


def channel_body(length, chamfer_top=True, chamfer_bottom=True, tenon_start=0.0, tenon_end=0.0):
    """Rear-open C channel, in its print frame: length along x, front face on z=0,
    face width along y (-A/2..A/2), opening up (+z). Pilot holes through the -y wall.
    The two front long edges are chamfered (they face the room). tenon_* step the sides in
    by INSET over that length at that end, to sit flush inside an elbow or foot socket."""
    h = A / 2
    li = h - TS                      # inner side-wall face
    a = CH if chamfer_bottom else 0.0
    b = CH if chamfer_top else 0.0
    pts = [(-h + a, 0), (h - b, 0), (h, b), (h, D), (SLOT / 2, D), (SLOT / 2, D - T),
           (li, D - T - (li - SLOT / 2)), (li, TF), (-li, TF),
           (-li, D - T - (li - SLOT / 2)), (-SLOT / 2, D - T), (-SLOT / 2, D), (-h, D), (-h, a)]
    pts = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    body = yz_prism(pts, 0, length)
    for x0, x1 in ((0, tenon_start), (length - tenon_end, length)):
        if x1 - x0 > 0:
            for sgn in (-1, 1):
                ylo, yhi = (h - INSET, h + 1) if sgn > 0 else (-h - 1, -h + INSET)
                body -= box(x0 - 1 if x0 == 0 else x0, x1 + 1 if x1 == length else x1, ylo, yhi, -1, D + 1)
            body -= box(x0 - 1 if x0 == 0 else x0, x1 + 1 if x1 == length else x1, -h - 1, h + 1, -1, INSET)   # front steps in too
    for x in (HOLE_IN, length - HOLE_IN):
        body -= cyl(PILOT / 2, (x, -h - 1, D / 2), "y", TS + 2)
    return body


def crossbar_body(length, trim_start=0.0, trim_end=0.0):
    """Crossbar channel plus a valance hanging below its front edge, with a ledge on the
    valance's inner face that holds the front edge of each bar hanger. Print frame as the
    channel (local -y = down in the window). trim_* leave the valance off where an end
    sits in an elbow sleeve."""
    h = A / 2
    body = channel_body(length, chamfer_top=True, chamfer_bottom=False,
                        tenon_start=SOCK if trim_start else 0.0, tenon_end=SOCK if trim_end else 0.0)
    x0, x1 = trim_start, length - trim_end
    val = [(-h - VAL, 0), (-h + 0.01, 0), (-h + 0.01, T), (-h - VAL, T)]
    valance = yz_prism(val, x0, x1)
    ledge = [(-h - LEDGE_Z0, T - 0.01), (-h - LEDGE_Z1, T - 0.01), (-h - LEDGE_Z1, T + 3.0), (-h - LEDGE_Z0, T + 3.0)]
    valance += yz_prism(ledge, x0, x1)

    # taper the valance at 45 degrees where it stops short of an elbow (cut from the valance alone,
    # so the slope runs cleanly up to the channel's underside)
    def taper(xe, sgn):
        tri = [(xe - sgn * 0.01, -h + 0.5), (xe - sgn * 0.01, -h - VAL - 1), (xe + sgn * (VAL + 1), -h - VAL - 1), (xe, -h)]
        if sgn < 0:
            tri = list(reversed(tri))
        face = bd.Plane.XY * bd.Polygon(*tri, align=None)
        return bd.Pos(0, 0, -1) * bd.extrude(face, amount=T + 5, dir=(0, 0, 1))
    if trim_start > 0:
        valance -= taper(x0, +1)
    if trim_end > 0:
        valance -= taper(x1, -1)
    body += valance

    def valance_front(e):
        bb = e.bounding_box()
        if bb.max.Z > 0.01:
            return False
        along_x = bb.max.Y - bb.min.Y < 0.01
        along_y = bb.max.X - bb.min.X < 0.01
        if along_x:
            return bb.max.Y < -h - 0.5          # the valance's bottom edge, not the channel's
        return not along_y                      # the 45 degree edges
    return bd.chamfer(body.edges().filter_by(valance_front), CH)


def coupler_body():
    """U insert joining two channels; print frame like the channel."""
    w, h = COUPLER_W / 2, COUPLER_H
    pts = [(-w, 0), (w, 0), (w, h), (w - 3, h), (w - 3, 3), (-w + 3, 3), (-w + 3, h), (-w, h)]
    body = yz_prism(pts, 0, COUPLER_L)
    zc = D / 2 - (TF + 0.3)           # matches the channel hole height
    for x in (HOLE_IN, COUPLER_L - HOLE_IN):
        body -= cyl(PILOT / 2, (x, -w - 1, zc), "y", 3 + 2)
    return body


# ================================================================= elbow (left)
def elbow_body():
    """Corner block plus sockets walled on the sides and front (open at the rear for cables). The
    channel tenons step in on the sides and front, and the socket walls fill that step, so the
    elbow's outside runs flush into the channel with one plain seam."""
    xo = -X_OUT
    yf, yr = Y0, Y0 + D
    bz0, bz1 = ZC - A / 2, ZC + A / 2
    solid = box(xo, xo + A, yf, yr, bz0, bz1)                                    # corner block
    solid += box(xo + A, xo + A + SOCK, yf, yr, bz1 - SWW, bz1)                  # crossbar socket, top wall
    solid += box(xo + A, xo + A + SOCK, yf, yr, bz0, bz0 + SWW)                  # crossbar socket, bottom wall
    solid += box(xo, xo + SWW, yf, yr, bz0 - SOCK, bz0)                          # upright socket, outer wall
    solid += box(xo + A - SWW, xo + A, yf, yr, bz0 - SOCK, bz0)                  # upright socket, inner wall
    solid += box(xo + A, xo + A + SOCK, yf, yf + SWW, bz0, bz1)                  # crossbar socket, front wall
    solid += box(xo, xo + A, yf, yf + SWW, bz0 - SOCK, bz0)                      # upright socket, front wall
    # cable path through the corner, open toward the glass
    solid -= box(xo + 10, xo + A + 0.5, yf + TF, yr + 1, ZC - (A / 2 - TS), ZC + (A / 2 - TS))
    solid -= box(xo + TS, xo + A - TS, yf + TF, yr + 1, bz0 - 1, ZC - (A / 2 - TS) + 0.01)
    # 1/4"-20 jack: bolt hole along x, nut slot dropped in from the rear
    solid -= cyl(JACK_HOLE / 2, (xo - 1, YC, ZC), "x", 11.5)
    nx0 = xo + 2.5
    solid -= box(nx0, nx0 + NUT_T, YC - NUT_W / 2 - 1, yr + 1, ZC - NUT_W / 2, ZC + NUT_W / 2)
    # screw clearance holes into the channel tenons
    solid -= cyl(CLEAR / 2, (xo + A + HOLE_IN, YC, bz0 - 1), "z", SWW + 2)
    solid -= cyl(CLEAR / 2, (xo - 1, YC, bz0 - HOLE_IN), "x", SWW + 2)
    return _soften_elbow(solid, yf, bz0, bz1)


def _soften_elbow(solid, yf, bz0, bz1):
    import math
    # concave fillet in the inside corner of the L
    r_in = 8.0
    xi = X_SLEEVE_IN
    cove = box(xi - 0.01, xi + r_in, yf, Y0 + D, bz0 - r_in, bz0 + 0.01)
    cove -= cyl(r_in, (xi + r_in, yf - 1, bz0 - r_in), "y", D + 2)
    solid += cove
    # round the outer top corner
    edges = solid.edges().filter_by(bd.Axis.Y).filter_by(
        lambda e: abs(e.center().X + X_OUT) < 0.01 and abs(e.center().Z - bz1) < 0.01)
    solid = bd.fillet(edges, 10.0)
    # chamfer the room-facing (front) face edges to match the channels
    xo = -X_OUT
    inner_planes_z = (bz1 - SWW, bz0 + SWW)
    inner_planes_x = (xo + SWW, xo + A - SWW)

    def outer_front(e):
        bb = e.bounding_box()
        if abs(bb.min.Y - yf) > 0.01 or abs(bb.max.Y - yf) > 0.01 or e.length < 4.0:
            return False
        flat_z = abs(bb.max.Z - bb.min.Z) < 0.01
        flat_x = abs(bb.max.X - bb.min.X) < 0.01
        if flat_x and abs(bb.min.X - (xo + A + SOCK)) < 0.01:
            return False                       # crossbar socket mouth: a plain seam
        if flat_z and abs(bb.min.Z - (bz0 - SOCK)) < 0.01:
            return False                       # upright socket mouth: a plain seam
        return True

    front = solid.edges().filter_by(outer_front)
    return bd.chamfer(front, CH)


# ================================================================= foot (left)
def foot_body():
    """Solid block on a sill plate with a two-walled socket on top, flush with the upright.
    No jack: the elbows' bolts wedge the frame. Printed flat on its sill plate, no supports."""
    import math
    xo = -X_OUT
    yf, yr = Y0, Y0 + D
    ztop = FOOT_TOP + FOOT_SOCK
    solid = box(xo, xo + 43, 5, 150, 0, 5)                                       # sill plate
    solid += box(xo, xo + A, yf, yr, 0, FOOT_TOP)                                # solid block
    solid += box(xo, xo + SWW, yf, yr, FOOT_TOP, ztop)                           # socket, outer wall
    solid += box(xo + A - SWW, xo + A, yf, yr, FOOT_TOP, ztop)                   # socket, inner wall
    solid += box(xo, xo + A, yf, yf + SWW, FOOT_TOP, ztop)                       # socket, front wall

    def front_upright_edge(e):
        bb = e.bounding_box()
        return (abs(bb.min.Y - yf) < 0.01 and abs(bb.max.Y - yf) < 0.01 and abs(bb.max.X - bb.min.X) < 0.01
                and any(abs(bb.min.X - xx) < 0.01 for xx in (xo, xo + A)) and bb.max.Z - bb.min.Z > 4.0)
    front = solid.edges().filter_by(front_upright_edge)
    assert len(front) == 2, len(front)
    solid = bd.chamfer(front, CH)

    def cove(y_wall, direction, r, x0, x1):
        # concave fillet between the block face and the plate, a true arc stopped at 72 deg
        # so it ends in a blunt step on the plate rather than a knife edge
        reach = r * math.sin(math.radians(72))
        ya, yb = sorted((y_wall, y_wall + direction * reach))
        rib = box(x0, x1, ya - (0.01 if direction > 0 else 0), yb + (0.01 if direction < 0 else 0), 4.99, 5.0 + r)
        return rib - cyl(r, (x0 - 1, y_wall + direction * r, 5.0 + r), "x", x1 - x0 + 2)

    solid += cove(yf, -1, FOOT_TOP - 8, X_U - 2.5, X_U + 2.5)      # front rib on the block
    solid += cove(yr, +1, FOOT_TOP - 5.0, xo, xo + 4.0)            # rear rib on the block, along the outer side
    for z in (FOOT_TOP + HOLE_IN, ztop - 8):
        solid -= cyl(CLEAR / 2, (xo - 1, YC, z), "x", SWW + 2)
    px1 = xo + 43
    corners = solid.edges().filter_by(bd.Axis.Z).filter_by(
        lambda e: e.length < 5.5 and any(abs(e.center().X - xx) < 0.01 for xx in (xo, px1))
        and any(abs(e.center().Y - yy) < 0.01 for yy in (5.0, 150.0)))
    return bd.fillet(corners, 6.0)


# ================================================================= clips on the crossbar
PAD_GAP = 0.2


def hanger_profile():
    """(y, z) outline: a pad under the crossbar whose front edge sits on the valance ledge, and a
    hook behind the crossbar that hangs on the lower lip of its rear opening."""
    yb = Y0 + D
    y_front = Y0 + T + 0.3
    pad_top = CB_Z0 - PAD_GAP
    pad_bot = pad_top - HANGER_PAD
    hk_bot = ZC - SLOT / 2 + 0.2
    hk_top = hk_bot + 1.6
    return [(y_front, pad_bot), (yb + 2.0, pad_bot), (yb + 2.0, hk_top), (yb - T + 0.2, hk_top),
            (yb - T + 0.2, hk_bot), (yb + 0.3, hk_bot), (yb + 0.3, pad_top), (y_front, pad_top)]


def hanger_body(xc=0.0, w=20.0):
    body = yz_prism(hanger_profile(), xc - w / 2, xc + w / 2)
    pad_bot = CB_Z0 - PAD_GAP - HANGER_PAD
    body -= cyl(1.25, (xc, YC, pad_bot - 0.5), "z", HANGER_PAD + 1)       # clip screw, also locks the hanger
    return body


# Light sensor clip (GY-302 / BH1750 board, 13.9 x 18.5 mm, wires soldered to its back at one short end).
# u runs along the crossbar from the closed end of the clip (+x) to the wire end (-x, facing the left jamb).
SC_BL, SC_BW = 18.5, 13.9        # sensor board length (along the crossbar) and width
SC_STOP = 1.2                    # end wall the board slides up against
SC_TAIL = 2.5                    # room past the board's wire end for the wires to turn
SC_W = SC_STOP + 0.3 + SC_BL + SC_TAIL          # 22.5 overall
SC_RELIEF = 5.5                  # floor removed under this much of the board's wire end (solder, wires)
SC_POCKET = 4.0                  # depth of that relief
SC_LIP_END = SC_STOP + 10.2      # rail lips stop short of the parts on the board's face
SC_G, SC_GU = 3.6, 12.0          # wire channel width, and the u where it starts (open at the wire end)
SC_ROOF = 1.8                    # cap thickness over the wire channel
SC_POST = (4.2, 11.0)            # post, front and rear faces behind the crossbar's front face
SC_TRAY = 5.6                    # tray thickness behind the board (relief + 1.6 back wall)


def sensor_frame():
    """Tray origin and directions in (y, z): s down the slope toward the glass, k out of the board's face."""
    c = math.sqrt(0.5)
    zt = CB_Z0 + A + FIT + SC_G + SC_ROOF
    return (Y0 + 2.0, zt + 24.0), (c, -c), (c, c), zt


def sensor_clip_body(xc=0.0):
    O, t, n, zt = sensor_frame()
    P = lambda s, k: (O[0] + s * t[0] + k * n[0], O[1] + s * t[1] + k * n[1])
    X = lambda u: xc + SC_W / 2 - u
    ext = lambda pts, u0, u1: yz_prism(pts, X(u1), X(u0))
    ybox = lambda u0, u1, y0, y1, z0, z1: box(X(u1), X(u0), y0, y1, z0, z1)
    top, yb = CB_Z0 + A, Y0 + D
    zb = top + FIT                              # underside of the cap
    yo = yb + 0.3 + SC_G + 1.5                  # rear face
    z_low = ZC - SLOT / 2 - 1.5                 # rear box closes the gap between the cable covers
    hk_top = ZC + SLOT / 2 - 0.2

    # cap, front lip and rear box (same fit on the crossbar as the first print)
    cap = [(Y0 - FIT - 2.4, top - 5), (Y0 - FIT, top - 5), (Y0 - FIT, zb), (yb + 0.3, zb),
           (yb + 0.3, z_low), (yo, z_low), (yo, zt), (Y0 - FIT - 2.4, zt)]
    capb = ext(cap, 0, SC_W)
    outer = capb.edges().filter_by(bd.Axis.X).filter_by(
        lambda e: any(abs(e.center().Y - y) < 0.01 and abs(e.center().Z - z) < 0.01
                      for y, z in ((Y0 - FIT - 2.4, zt), (yo, zt), (yo, z_low))))
    body = bd.fillet(outer, 1.2)
    body += ybox(0, SC_GU, yb - T + 0.2, yb + 0.5, hk_top - 1.6, hk_top)               # hook under the slot's upper lip

    # tray and post
    L, edge, gap, hook = SC_BW + 0.2 + 5.0, 2.5, 1.9, 1.2
    kt = gap + 1.2
    tray = ext([P(0, -SC_TRAY), P(L, -SC_TRAY), P(L, kt), P(0, kt)], 0, SC_W)
    corners = tray.edges().filter_by(bd.Axis.X)
    tray = bd.fillet(corners, 0.8)
    y0p, y1p = Y0 + SC_POST[0], Y0 + SC_POST[1]
    k_line = lambda y, k: O[1] - (y - O[0]) + k * math.sqrt(2)     # z of the line at depth k under board height y
    post = ext([(y0p, zt - 0.5), (y1p, zt - 0.5), (y1p, k_line(y1p, -SC_TRAY + 0.8)), (y0p, k_line(y0p, -SC_TRAY + 0.8))], 0, SC_W)
    body += tray
    body += post

    # board slot: open at the wire end, lips only where the board's face is bare
    body -= ext([P(edge, 0), P(L - edge, 0), P(L - edge, gap), P(edge, gap)], SC_STOP, SC_W + 1)
    body -= ext([P(edge + hook, gap - 0.01), P(L - edge - hook, gap - 0.01), P(L - edge - hook, kt + 1), P(edge + hook, kt + 1)], SC_STOP, SC_W + 1)
    body -= ext([P(edge, gap - 0.01), P(L - edge, gap - 0.01), P(L - edge, kt + 1), P(edge, kt + 1)], SC_LIP_END, SC_W + 1)

    # solder relief behind the wire end of the board
    u_rel = SC_STOP + 0.15 + SC_BL - SC_RELIEF
    body -= ext([P(edge, -SC_POCKET), P(L - edge, -SC_POCKET), P(L - edge, 0.01), P(edge, 0.01)], u_rel, SC_W + 1)

    # wire channel: down the post, back along the cap, down behind the crossbar into its rear slot
    yg0 = y0p + 1.6
    yg1 = yg0 + SC_G
    yr1 = yb + 0.3 + SC_G
    def channel(u0, u1, lip):
        # lip narrows the mouth from the outer side of the path
        c = ext([(yg0 + lip, zb - 0.01), (yg1, zb - 0.01), (yg1, k_line(yg1, -SC_POCKET + 0.5)),
                 (yg0 + lip, k_line(yg0 + lip, -SC_POCKET + 0.5))], u0, u1)
        c += ybox(u0, u1, yg0 + lip, yr1 - lip, zb - 0.01, zb + SC_G - lip)
        c += ybox(u0, u1, yb + 0.29, yr1 - lip, z_low + 1.5, zb + SC_G - lip)
        return c
    body -= channel(SC_GU, SC_W - 1.0, 0.0)
    body -= channel(SC_W - 1.01, SC_W - 0.5, 0.5)
    body -= channel(SC_W - 0.51, SC_W + 1, 1.0)
    return body


# ================================================================= rear cable covers
COVER_L = 240.0


def cover_body(length=COVER_L):
    """Snap-in strip closing a channel's rear opening. Print frame: flange on the bed (z 0..1.6),
    two legs up that press into the opening and catch under its lips. Cut to length as needed."""
    fl, legt = 1.6, 1.0
    yo = SLOT / 2 - 0.05             # leg outer face, just inside the opening
    barb = SLOT / 2 + 0.1            # catches 0.1 mm under each lip (light snap; mostly friction)
    ztip = fl + T + 1.0
    flange = box(0, length, -(SLOT / 2 + 2), SLOT / 2 + 2, 0, fl)
    body = flange
    for sgn in (-1, 1):
        prof = [(sgn * (yo - legt), fl - 0.01), (sgn * yo, fl - 0.01), (sgn * yo, fl + T + 0.05),
                (sgn * barb, fl + T + 0.25), (sgn * yo, ztip), (sgn * (yo - legt), ztip)]
        if sgn < 0:
            prof = list(reversed(prof))
        body += yz_prism(prof, 1.0, length - 1.0)
    return body


# ================================================================= camera mount (left)
CAM_Z = 395.0          # clip centre height on the upright, just under the light bars
CAM_TILT = 45.0        # degrees below horizontal, looking down the row


def xy_prism(pts, z0, z1):
    face = bd.Plane.XY * bd.Polygon(*pts, align=None)
    return bd.Pos(0, 0, z0) * bd.extrude(face, amount=z1 - z0, dir=(0, 0, 1))


CAM_BASE = 2.4          # mount base plate = depth of its pocket in the upright
CAM_POCKET_FIT = 0.15
CSK_D = 7.0             # #6 flat-head countersink diameter


def cam_frame():
    """Plate geometry shared with the checks: (M, t, n, wall)."""
    import math
    a = math.radians(CAM_TILT)
    n = (math.cos(a), -math.sin(a))          # plate face normal (x, z): down the row and down
    t = (math.sin(a), math.cos(a))           # up along the plate
    wall = X_U + A / 2                       # base plate face, flush with the upright's inner face
    M = (wall + 1.0 + 23 * t[0] + 3 * n[0], CAM_Z)
    return M, t, n, wall


# camera enclosure (local frame: X along the plate t from its lower end, Y across the frame = world -y,
# so +Y is the room side; Z along n, out of the plate). The board lies with its USB end toward the glass,
# so the 22 mm rigid plug and the cable stay behind the box, out of sight and clear of the upright.
BASE_Z0, BASE_Z1 = CAM_Z - 44, CAM_Z + 31     # base plate extent: screws clear the box above and below
CAM_SCREW_Z = (CAM_Z - 39, CAM_Z + 26)
BOX_WALL = 2.0
BOX_LX = 29.5 + 1.0 + 2 * BOX_WALL           # along t: board width 29.5 + clearance
BOX_LY = 40.0 + 2.0 + 2 * BOX_WALL           # across the frame: board length 40 + clearance
BOX_H = 17.0                                 # wall height above the floor; 8 mm off the first print (test fit)
LID_T, SKIRT_H, SKIRT_T = 2.0, 4.0, 1.2
# measured stack: 40 x 29.5 mm, MB pin tails on the floor, lens front 23.2 mm up (camera folded flat),
# 8 mm barrel, lens centred across the board, 9.6 mm from the end away from the USB port
LENS_X = BOX_LX / 2
LENS_Y = BOX_LY / 2 - BOX_WALL - 1.0 - 9.6   # toward the room; the USB end faces the glass
LENS_K = BOX_H + 1.5                         # test fit: the 8 mm barrel pokes up into the lid's lens hole
LENS_MODULE_TOP = LENS_K - 4.5               # square camera module under the barrel stays below the lid
LENS_HOLE = 7.8                              # test print came out 0.5 mm over size: prints about 8.3 on an 8 mm barrel; flares 45 deg outward
USB_W, USB_K0, USB_K1 = 12.0, 3.0, 11.0      # plug 10.3 x 6.15, port centre 7.0 up (2.5 tails + 4.5)
WIRE_X0, WIRE_W, WIRE_K0 = 3.0, 6.0, 6.0     # 4-wire sensor bundle notch, lower (upright) side of the back wall


def cam_box_loc():
    M, t, n, wall = cam_frame()
    o = (M[0] - 23 * t[0], Y0 + BOX_LY / 2, M[1] - 23 * t[1])     # front face flush with the frame front
    return bd.Location(bd.Plane(o, x_dir=(t[0], 0, t[1]), z_dir=(n[0], 0, n[1])))


def cam_tray_local():
    """Floor (the 45 deg plate) plus four walls, open on top for the lid."""
    hy, w = BOX_LY / 2, BOX_WALL
    tray = box(0, BOX_LX, -hy, hy, -3.0, BOX_H)
    tray -= box(w, BOX_LX - w, -hy + w, hy - w, 0, BOX_H + 1)
    tray -= box(LENS_X - USB_W / 2, LENS_X + USB_W / 2, -hy - 1, -hy + w + 1, USB_K0, USB_K1)   # plug, glass side
    # sensor-wire notch in the same wall, open at the top so a connector-less bundle drops in;
    # the lid skirt closes its top 4 mm, leaving a 6 x 7 mm passage at the level of the ESP32 header pins
    tray -= box(WIRE_X0, WIRE_X0 + WIRE_W, -hy - 1, -hy + w + 1, WIRE_K0, BOX_H + 1)
    for y in (-8.0, 0.0, 8.0):                                                       # vents, upper and lower walls
        tray -= box(-1, BOX_LX + 1, y - 1.0, y + 1.0, 4.0, BOX_H - SKIRT_H - 1.5)
    k = BOX_H - SKIRT_H / 2                                                          # lid detent grooves
    tray -= box(w - 0.5, BOX_LX - w + 0.5, -10, 10, k - 0.7, k + 0.7)
    return tray


def cam_lid_local():
    """Lid with a skirt that snaps into the tray, and a flared lens hole."""
    hy, w, f = BOX_LY / 2, BOX_WALL, 0.15
    lid = box(0, BOX_LX, -hy, hy, BOX_H, BOX_H + LID_T)
    x0, x1, y0, y1 = w + f, BOX_LX - w - f, -hy + w + f, hy - w - f
    skirt = box(x0, x1, y0, y1, BOX_H - SKIRT_H, BOX_H + 0.01)
    skirt -= box(x0 + SKIRT_T, x1 - SKIRT_T, y0 + SKIRT_T, y1 - SKIRT_T, BOX_H - SKIRT_H - 1, BOX_H + 1)
    k = BOX_H - SKIRT_H / 2
    skirt += box(x0 - 0.35, x1 + 0.35, -9, 9, k - 0.4, k + 0.4)                       # detent bumps
    skirt -= box(x0 + SKIRT_T - 0.01, x1 - SKIRT_T + 0.01, -10, 10, k - 1, k + 1)
    lid += skirt
    top = lid.edges().filter_by(lambda e: abs(e.center().Z - (BOX_H + LID_T)) < 0.01)
    lid = bd.chamfer(top, CH)
    r0 = LENS_HOLE / 2
    cone = bd.Cone(r0, r0 + LID_T + 0.02, LID_T + 0.02, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    lid -= bd.Pos(LENS_X, LENS_Y, BOX_H - 0.01) * cone
    lid -= bd.Pos(LENS_X, LENS_Y, BOX_H - SKIRT_H - 1) * bd.Cylinder(r0, SKIRT_H + 1.1, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    return lid


def camera_pocket_cut():
    """World-frame cut for the left upright: the base plate's pocket and two pilot holes."""
    xi = X_U + A / 2
    f = CAM_POCKET_FIT
    cut = box(xi - CAM_BASE, xi + 1, YC - 13 - f, YC + 13 + f, BASE_Z0 - f, BASE_Z1 + f)
    for z in CAM_SCREW_Z:
        cut += cyl(PILOT / 2, (xi - TS - 1, YC, z), "x", TS + 2)
    return cut


def camera_mount_body():
    """Base plate screwed flat into a pocket on the inner face of the left upright (two countersunk
    #6 screws), carrying a closed box for the ESP32-CAM + MB stack, looking down the row."""
    xi = X_U + A / 2                          # upright inner face
    M, t, n, wall = cam_frame()
    P = lambda s_, k: (M[0] + (s_ - 23) * t[0] + k * n[0], M[1] + (s_ - 23) * t[1] + k * n[1])
    yw0, yw1 = YC - 13, YC + 13
    body = box(xi - CAM_BASE, xi, yw0, yw1, BASE_Z0, BASE_Z1)                # base plate, sits in its pocket
    csk_h = (CSK_D - CLEAR) / 2 / math.tan(math.radians(41))
    for z in CAM_SCREW_Z:
        body -= cyl(CLEAR / 2, (xi - CAM_BASE - 1, YC, z), "x", CAM_BASE + 2)
        cone = bd.Cone(CLEAR / 2, CSK_D / 2 + 0.01, csk_h + 0.01, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        body -= bd.Pos(xi - csk_h, YC, z) * bd.Rot(0, 90, 0) * cone
    body += cam_box_loc() * cam_tray_local()
    lo, hi = P(6, -1.5), P(BOX_LX - 6, -1.5)
    gusset = [(wall - 0.5, lo[1] - (lo[0] - wall)), lo, hi, (wall - 0.5, hi[1])]
    body += xz_prism(gusset, yw0, yw1)
    return body


def camera_lid_body():
    return cam_box_loc() * cam_lid_local()


# ================================================================= print-orientation wrappers
def _label(s, name):
    from bd_materials import plastics
    from bd_materials.processes import fdm
    s.label, s.color = name, PETG
    s.material = plastics.petg(process=fdm(layer_height_mm=0.2))
    s.color = PETG
    return s


def _front_down(s):
    """Rotate so the world front face (min y) lies on the bed, then drop to z=0 at the origin."""
    r = bd.Rot(90, 0, 0) * s
    bb = r.bounding_box()
    return bd.Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * r


def _side_down(s):
    r = bd.Rot(0, 90, 0) * s
    bb = r.bounding_box()
    return bd.Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * r


def _rear_down(s):
    """Channel print frame flipped: the rear lips on the bed, front face up. A tenon's front step
    is then a step down from the top instead of an unsupported shelf."""
    return _to_origin(bd.Rot(180, 0, 0) * s)


def _to_origin(s):
    bb = s.bounding_box()
    return bd.Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * s


def upright_loc(side, k):
    """Placement of upright segment k (0 lower, 1 upper) on side 'left' or 'right'."""
    z0 = FOOT_TOP + k * UP_LEN
    if side == "left":
        return bd.Location(bd.Plane((X_U, Y0, z0), x_dir=(0, 0, 1), z_dir=(0, 1, 0)))
    return bd.Location(bd.Plane((-X_U, Y0, z0 + UP_LEN), x_dir=(0, 0, -1), z_dir=(0, 1, 0)))


def upright_body(side, k):
    """Upright segment in its own (channel) frame. The screw pilots sit in the outer wall, so the
    right-hand segments are mirror images of the left. The left upper carries the camera pocket."""
    if side == "left":
        ten = dict(tenon_start=FOOT_SOCK) if k == 0 else dict(tenon_end=SOCK)
    else:
        ten = dict(tenon_end=FOOT_SOCK) if k == 0 else dict(tenon_start=SOCK)
    body = channel_body(UP_LEN, **ten)
    if side == "left" and k == 1:
        body -= upright_loc(side, k).inverse() * camera_pocket_cut()
    return body


@model
def upright_lower_left():
    return _label(_rear_down(upright_body("left", 0)), "upright_lower_left")


@model
def upright_lower_right():
    return _label(_rear_down(upright_body("right", 0)), "upright_lower_right")


@model
def upright_upper_left():
    """Left upper segment, with the pocket and pilots for the camera mount."""
    return _label(_rear_down(upright_body("left", 1)), "upright_upper_left")


@model
def upright_upper_right():
    return _label(_rear_down(upright_body("right", 1)), "upright_upper_right")


@model
def crossbar_segment():
    return _label(crossbar_body(CB_LEN), "crossbar_segment")


@model
def crossbar_end_left():
    """Left end segment: no valance where it sits in the elbow (installed with local x=L at the elbow)."""
    return _label(crossbar_body(CB_LEN, trim_end=SOCK + 0.5), "crossbar_end_left")


@model
def crossbar_end_right():
    return _label(crossbar_body(CB_LEN, trim_start=SOCK + 0.5), "crossbar_end_right")


@model
def cover_strip():
    return _label(cover_body(), "cover_strip")


@model
def coupler():
    return _label(coupler_body(), "coupler")


@model
def elbow_left():
    return _label(_front_down(elbow_body()), "elbow_left")


@model
def elbow_right():
    return _label(_front_down(bd.mirror(elbow_body(), about=bd.Plane.YZ)), "elbow_right")


@model
def foot_left():
    return _label(_to_origin(foot_body()), "foot_left")


@model
def foot_right():
    return _label(_to_origin(bd.mirror(foot_body(), about=bd.Plane.YZ)), "foot_right")


@model
def bar_hanger():
    return _label(_side_down(hanger_body()), "bar_hanger")


@model
def sensor_clip():
    return _label(_to_origin(bd.Rot(0, 90, 0) * sensor_clip_body()), "sensor_clip")


@model
def camera_mount():
    """Printed lying on its base plate's back face."""
    return _label(_to_origin(bd.Rot(0, -90, 0) * camera_mount_body()), "camera_mount")


@model
def camera_lid():
    """Printed outer face down."""
    return _label(_to_origin(bd.Rot(180, 0, 0) * cam_lid_local()), "camera_lid")


# ================================================================= assembly (left window)
def _ghost(s, name, color):
    s.label, s.color = name, color
    return s


def _assembly(context=True):
    parts = []
    # site context
    if context:
      parts.append(_ghost(box(-SILL_W / 2 - 40, SILL_W / 2 + 40, 0, SILL_D, -25, 0), "sill", "#e9e4da"))
    for sx in (-1, 1) if context else ():
        parts.append(_ghost(box(sx * SILL_W / 2, sx * (SILL_W / 2 + 60), 0, SILL_D, 0, 700) if sx > 0
                            else box(-SILL_W / 2 - 60, -SILL_W / 2, 0, SILL_D, 0, 700), f"jamb_{'r' if sx > 0 else 'l'}", "#d8d0c0"))
    for i, xc in enumerate((-(POT_W + POT_GAP), 0, POT_W + POT_GAP)):
        parts.append(_ghost(box(xc - POT_W / 2, xc + POT_W / 2, POT_Y0, POT_Y0 + POT_D, 0, POT_H), f"planter_{i+1}", "#ffffff"))
    for i, (x0, x1) in enumerate(((-BAR_L - 2, -2), (2, BAR_L + 2))):
        parts.append(_ghost(box(x0, x1, YC - BAR_W / 2, YC + BAR_W / 2, BAR_Z0, BAR_Z0 + BAR_H), f"light_bar_{i+1}", "#fff6d8"))

    # frame
    for side, mir in (("left", False), ("right", True)):
        e, f = elbow_body(), foot_body()
        if mir:
            e, f = bd.mirror(e, about=bd.Plane.YZ), bd.mirror(f, about=bd.Plane.YZ)
        parts.append(_label(e, f"elbow_{side}"))
        parts.append(_label(f, f"foot_{side}"))
        xu = -X_U if mir else X_U
        for k in range(2):
            parts.append(_label(upright_loc(side, k) * upright_body(side, k), f"upright_{side}_{k+1}"))
        # upright coupler at the mid joint
        zj = FOOT_TOP + UP_LEN
        if not mir:
            loc = bd.Location(bd.Plane((xu, Y0 + TF + 0.3, zj - COUPLER_L / 2), x_dir=(0, 0, 1), z_dir=(0, 1, 0)))
        else:
            loc = bd.Location(bd.Plane((xu, Y0 + TF + 0.3, zj + COUPLER_L / 2), x_dir=(0, 0, -1), z_dir=(0, 1, 0)))
        parts.append(_label(loc * coupler_body(), f"coupler_upright_{side}"))
    for k in range(4):
        x_end = X_SLEEVE_IN + (k + 1) * CB_LEN
        loc = bd.Location(bd.Plane((x_end, Y0, ZC), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)))
        trims = {0: dict(trim_end=SOCK + 0.5), 3: dict(trim_start=SOCK + 0.5)}.get(k, {})
        parts.append(_label(loc * crossbar_body(CB_LEN, **trims), f"crossbar_{k+1}"))
    # rear cable covers, leaving gaps at the hangers, the sensor clip and the camera cable
    yb = Y0 + D
    for i, (a, b) in enumerate(((-398, -247), (-223, -164), (-136, -87), (-63, 63), (87, 223), (247, 398))):
        loc = bd.Location(bd.Plane((a, yb + 1.6, ZC), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))
        parts.append(_label(loc * cover_body(b - a), f"cover_crossbar_{i+1}"))
    zc0, zc1 = FOOT_TOP + FOOT_SOCK + 2, UP_TOP - 3
    for side, xu, spans in (("left", X_U, ((zc0, 300), (300, 378), (398, zc1))), ("right", -X_U, ((zc0, 300), (300, zc1)))):
        for i, (a, b) in enumerate(spans):
            loc = bd.Location(bd.Plane((xu, yb + 1.6, a), x_dir=(0, 0, 1), z_dir=(0, -1, 0)))
            parts.append(_label(loc * cover_body(b - a), f"cover_upright_{side}_{i+1}"))
    for k in range(1, 4):
        xj = X_SLEEVE_IN + k * CB_LEN
        loc = bd.Location(bd.Plane((xj + COUPLER_L / 2, Y0 + TF + 0.3, ZC), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)))
        parts.append(_label(loc * coupler_body(), f"coupler_crossbar_{k}"))
    for i, xc in enumerate((-235, -75, 75, 235)):
        parts.append(_label(hanger_body(xc), f"hanger_{i+1}"))
    parts.append(_label(sensor_clip_body(-150), "sensor_clip"))
    parts.append(_label(camera_mount_body(), "camera_mount"))
    parts.append(_label(camera_lid_body(), "camera_lid"))
    return bd.Compound(children=parts, label="window_light_frame")


@model
def frame_assembly():
    return _assembly(True)


@model
def frame_only():
    return _assembly(False)


@model
def hanger_detail():
    """Close-up of one light attachment: crossbar, snap hanger, Barrina metal clip, bar (not for printing)."""
    xc = -235.0
    loc = bd.Location(bd.Plane((xc + 70, Y0, ZC), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)))
    cb = loc * crossbar_body(140)
    cb.label, cb.color = "crossbar", PETG
    h = hanger_body(xc)
    h.label, h.color = "bar_hanger", "#9fc5e8"
    zt = CB_Z0 - PAD_GAP - HANGER_PAD - CLIP_BASE   # bar top, clip base flush under the hanger pad
    clip_w = BAR_W + 2 * 0.6
    base = box(xc - 8, xc + 8, YC - clip_w / 2, YC + clip_w / 2, zt, zt + CLIP_BASE)
    sides = (box(xc - 8, xc + 8, YC - clip_w / 2, YC - clip_w / 2 + 0.6, zt - 8, zt)
             + box(xc - 8, xc + 8, YC + clip_w / 2 - 0.6, YC + clip_w / 2, zt - 8, zt))
    clip = base + sides
    clip.label, clip.color = "barrina_metal_clip", "#8a8f96"
    bar = box(xc - 110, xc + 110, YC - BAR_W / 2, YC + BAR_W / 2, zt - BAR_H, zt)
    bar.label, bar.color = "light_bar", "#fff3c4"
    return bd.Compound(children=[cb, h, clip, bar], label="light_attachment")


PRINTED = [upright_lower_left, upright_lower_right, upright_upper_left, upright_upper_right, crossbar_segment,
           crossbar_end_left, crossbar_end_right, cover_strip, coupler, elbow_left, elbow_right, foot_left,
           foot_right, bar_hanger, sensor_clip, camera_mount, camera_lid]

if __name__ == "__main__":
    for m in PRINTED:
        m()
    frame_assembly()
    frame_only()
    hanger_detail()
