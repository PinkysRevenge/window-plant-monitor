W, H = 1500, 1000
C = {"3v3": "#d62728", "gnd": "#222222", "sda": "#1f77b4", "scl": "#e6a100", "a": "#2ca02c", "usb": "#7f7f7f"}
out = []
def t(x, y, s, size=16, w="normal", anchor="start", fill="#222", italic=False):
    st = ' font-style="italic"' if italic else ""
    out.append(f'<text x="{x}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="{size}" font-weight="{w}" text-anchor="{anchor}" fill="{fill}"{st}>{s}</text>')
def line(pts, c, w=4, dash=None):
    d = " ".join(f"{x},{y}" for x, y in pts)
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<polyline points="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"{ds}/>')
def dot(x, y, c): out.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{c}"/>')
def boxx(x, y, w, h, title, sub=None, fill="#f4f6f8", ty=30):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#333" stroke-width="2.5"/>')
    t(x + w / 2, y + ty, title, 20, "bold", "middle")
    if sub: t(x + w / 2, y + ty + 22, sub, 14, "normal", "middle", "#555")
def pin(x, y, label, side):
    out.append(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" fill="#fff" stroke="#333" stroke-width="2"/>')
    if side == "r": t(x - 14, y + 5, label, 15, "bold", "end")
    elif side == "l": t(x + 14, y + 5, label, 15, "bold", "start")
    elif side == "t": t(x, y + 24, label, 14, "bold", "middle")
    elif side == "b": t(x, y - 14, label, 14, "bold", "middle")

out.append(f'<rect width="{W}" height="{H+40}" fill="white"/>')
t(40, 50, "Plant Cam wiring (left window)", 30, "bold")
t(40, 80, "Everything runs on the ESP32-CAM's 3.3 V. One I2C bus (GPIO14 / GPIO15) shared by the light sensor and the ADC.", 16, fill="#444")

# rails
RX0, RX1 = 330, 1010
R = {"3v3": 300, "gnd": 340, "sda": 380, "scl": 420}
lab = {"3v3": "3.3 V", "gnd": "GND", "sda": "SDA", "scl": "SCL"}
REND = {"3v3": 960, "gnd": 990, "sda": 770, "scl": 770}
for k, y in R.items():
    line([(RX0, y), (REND[k], y)], C[k])

# ESP32-CAM
boxx(40, 200, 290, 380, "ESP32-CAM", "AI-Thinker, on ESP32-CAM-MB")
pins_esp = [("3V3", "3v3"), ("GND", "gnd"), ("IO14  (SDA)", "sda"), ("IO15  (SCL)", "scl")]
for (name, k) in pins_esp:
    pin(330, R[k], name, "r")
t(60, 460, "Solder to the tops of the", 14, fill="#555")
t(60, 480, "ESP32-CAM header pins", 14, fill="#555")
t(60, 510, "On board, no wiring:", 14, "bold", fill="#555")
t(60, 530, "camera (ribbon), flash LED GPIO4,", 14, fill="#555")
t(60, 550, "status LED GPIO33", 14, fill="#555")
# USB
pin(185, 580, "", "b")
t(200, 610, "micro-USB on the MB board", 13, "bold")
line([(185, 580), (185, 680)], C["usb"], 6)
boxx(85, 680, 200, 90, "5 V USB supply", "phone charger, 1 A+")
t(200, 632, "power + programming", 13, "normal", "start", "#555", True)

# BH1750 (above rails)
bx, by, bw, bh = 470, 120, 330, 110
boxx(bx, by, bw, bh, "BH1750 light sensor", "on the crossbar clip   addr 0x23")
bp = [("VCC", "3v3", bx + 45), ("GND", "gnd", bx + 105), ("SCL", "scl", bx + 165), ("SDA", "sda", bx + 225)]
for name, k, x in bp:
    pin(x, by + bh, name, "b")
    line([(x, by + bh), (x, R[k])], C[k]); dot(x, R[k], C[k])
pin(bx + 290, by + bh, "ADDR", "b")
t(bx + 290, by + bh + 26, "leave open", 12, anchor="middle", fill="#777", italic=True)

# ADS1115 (below rails)
ax, ay, aw, ah = 470, 520, 330, 300
boxx(ax, ay, aw, ah, "ADS1115 ADC", "16-bit, addr 0x48", ty=90)
ap = [("VDD", "3v3", ax + 45), ("GND", "gnd", ax + 105), ("SCL", "scl", ax + 245), ("SDA", "sda", ax + 300)]
for name, k, x in ap:
    pin(x, ay, name, "t")
    line([(x, ay), (x, R[k])], C[k]); dot(x, R[k], C[k])
pin(ax + 165, ay, "ADDR", "t")
line([(ax + 165, ay), (ax + 165, ay - 30), (ax + 105, ay - 30)], C["gnd"], 3); dot(ax + 105, ay - 30, C["gnd"])
t(ax + 176, ay - 12, "to GND", 12, "normal", "start", "#444", True)
for i, nm in enumerate(["A0", "A1", "A2", "A3"]):
    pin(ax + aw, ay + 110 + i * 50, nm, "r")
t(ax + aw + 14, ay + 110 + 3 * 50 + 5, "spare", 13, fill="#777", italic=True)
pin(ax + aw - 290 + 0, ay + ah, "ALRT", "b")
t(ax + 40, ay + ah + 26, "not used", 12, anchor="middle", fill="#777", italic=True)

# soil sensors
V3X, GX = 960, 990
line([(V3X, R["3v3"]), (V3X, 480 + 2 * 170 + 66)], C["3v3"])
line([(GX, R["gnd"]), (GX, 480 + 2 * 170 + 88)], C["gnd"])
sx, sw, sh = 1130, 320, 120
for i in range(3):
    sy = 480 + i * 170
    boxx(sx, sy, sw, sh, f"Soil sensor, pot {i+1}", "DIYables capacitive (TLC555I)")
    yv, yg, ya = sy + 75, sy + 95, sy + 115 - 2
    # pins on left side
    for y_, nm in ((sy + 70, "VCC"), (sy + 92, "GND"), (sy + 114, "AOUT")):
        pass
    pin(sx, sy + 66, "VCC", "l"); pin(sx, sy + 88, "GND", "l"); pin(sx, sy + 110, "AOUT", "l")
    line([(V3X, sy + 66), (sx, sy + 66)], C["3v3"], 3); dot(V3X, sy + 66, C["3v3"])
    line([(GX, sy + 88), (sx, sy + 88)], C["gnd"], 3); dot(GX, sy + 88, C["gnd"])
    ay_i = ay + 110 + i * 50
    xm = 1040 + i * 25
    line([(ax + aw, ay_i), (xm, ay_i), (xm, sy + 110), (sx, sy + 110)], C["a"], 3)
# cut the extra rails at the bottom so they end at the last sensor
# legend
lx, ly = 40, 860
t(lx, ly, "Wire colours (suggested)", 16, "bold")
for i, (k, nm) in enumerate([("3v3", "3.3 V"), ("gnd", "GND"), ("sda", "SDA  (GPIO14)"), ("scl", "SCL  (GPIO15)"), ("a", "analog signal")]):
    x = lx + (i % 2) * 200; y = ly + 30 + (i // 2) * 28
    line([(x, y - 5), (x + 40, y - 5)], C[k], 5); t(x + 50, y, nm, 14)
t(470, 900, "Notes", 16, "bold")
notes0 = None
notes = ["Wires only connect where there is a dot (or at a pin).", "Use the 3V3 pin, not the VCC pin. Total sensor draw is a few mA.",
         "Leave GPIO12 unconnected (boot pin). GPIO13 is kept free for a future pump driver.",
         "Seal the top of each soil probe; insert only to the marked line.",
         "Grow lights are on the Kasa HS103 plug (Wi-Fi, controlled by the PC); no wires to the ESP32."]
for i, n in enumerate(notes):
    t(470, 925 + i * 20, "• " + n, 14, fill="#333")
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H+40}" viewBox="0 0 {W} {H+40}">' + "".join(out) + "</svg>"
open("wiring.svg", "w").write(svg)
