#!/usr/bin/env python3
"""Caption-free cartoon: a cat caught on the keyboard, denying everything.

Pure-stdlib renderer. Draws at 2x and box-downsamples to a 1024x1024 PNG.
Writes /output/entry.png when that directory exists, else ./entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW = CH = W * SS

INK = (43, 38, 64)
ORANGE = (247, 155, 38)
ORANGE_D = (214, 105, 18)
CREAM = (255, 243, 214)
PINK = (255, 150, 168)
PINK_D = (238, 96, 128)
RED = (232, 57, 70)
TEAL = (32, 178, 170)
NAVY = (38, 44, 82)
SLATE = (74, 84, 128)
SCREEN = (13, 62, 74)
LIME = (150, 255, 120)
YELLOW = (255, 209, 63)
BLUE = (84, 172, 235)
WHITE = (255, 255, 255)
BROWN = (122, 72, 40)

FONT = {
    "A": ("010", "101", "111", "101", "101"),
    "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"),
    "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"),
    "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"),
    "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "110", "100", "110", "101"),
    "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "101", "101", "101"),
    "N": ("101", "111", "111", "101", "101"),
    "O": ("010", "101", "101", "101", "010"),
    "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "110", "011"),
    "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"),
    "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "101", "111", "101"),
    "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"),
    "Z": ("111", "001", "010", "100", "111"),
    "!": ("010", "010", "010", "000", "010"),
    "?": ("110", "001", "010", "000", "010"),
    ";": ("000", "010", "000", "010", "100"),
    ",": ("000", "000", "000", "010", "100"),
    ".": ("000", "000", "000", "000", "010"),
    ":": ("000", "010", "000", "010", "000"),
    "'": ("010", "010", "100", "000", "000"),
    "-": ("000", "000", "111", "000", "000"),
    " ": ("000", "000", "000", "000", "000"),
}


class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CH * 3)

    def hspan(self, y, x0, x1, color):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(CW - 1, int(round(x1)))
        if x1 < x0:
            return
        row = y * CW * 3
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def vgrad(self, top, bottom, y0=0, y1=H):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1.0, y1 - y0)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.hspan(yy, 0, CW - 1, c)

    def rect(self, x0, y0, x1, y1, color):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            self.hspan(yy, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        eyt = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        for y in range(int(cy - eyt), int(cy + eyt) + 1):
            dy = y - cy
            B = 2 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
            C = (sa * dy / rx) ** 2 + (ca * dy / ry) ** 2 - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self.hspan(y, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A), color)

    def ellipse_o(self, cx, cy, rx, ry, color, rot=0.0, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def poly(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hspan(y, xs[i], xs[i + 1], color)

    def poly_o(self, pts, color, ow=7):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        grown = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            d = max(1.0, math.hypot(dx, dy))
            grown.append((x + dx / d * ow, y + dy / d * ow))
        self.poly(grown, INK)
        self.poly(pts, color)

    def capsule(self, x0, y0, x1, y1, w, color):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, w / 2, color)

    def capsule_o(self, x0, y0, x1, y1, w, color, ow=7):
        self.capsule(x0, y0, x1, y1, w + 2 * ow, INK)
        self.capsule(x0, y0, x1, y1, w, color)

    def path(self, pts, w, color):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            self.capsule(x0, y0, x1, y1, w, color)

    def path_o(self, pts, w, color, ow=7):
        self.path(pts, w + 2 * ow, INK)
        self.path(pts, w, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, color)

    def rrect_o(self, x0, y0, x1, y1, r, color, ow=7):
        self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, INK)
        self.rrect(x0, y0, x1, y1, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, w, color, rot=0.0):
        steps = 60
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            x, y = rx * math.cos(a), ry * math.sin(a)
            r = math.radians(rot)
            p = (cx + x * math.cos(r) - y * math.sin(r),
                 cy + x * math.sin(r) + y * math.cos(r))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], w, color)
            prev = p

    def burst(self, cx, cy, r_out, r_in, n, color, rot=0.0, ow=5):
        pts = []
        for i in range(2 * n):
            a = math.radians(rot + i * 180.0 / n)
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly_o(pts, color, ow)

    def text(self, s, x, y, scale, color):
        cx = x
        for ch in s:
            glyph = FONT.get(ch, FONT[" "])
            for row_i, row in enumerate(glyph):
                for col_i, bit in enumerate(row):
                    if bit == "1":
                        self.rect(cx + col_i * scale, y + row_i * scale,
                                  cx + (col_i + 1) * scale - 1,
                                  y + (row_i + 1) * scale - 1, color)
            cx += 4 * scale
        return cx

    def text_w(self, s, scale):
        return len(s) * 4 * scale - scale

    def glow_text(self, s, x, y, scale, color):
        self.text(s, x + 3, y + 3, scale, (6, 40, 34))
        self.text(s, x, y, scale, color)

    def drop(self, cx, cy, s, color=BLUE):
        self.poly_o([(cx, cy - s), (cx - s * 0.62, cy + s * 0.35),
                     (cx + s * 0.62, cy + s * 0.35)], color, 4)
        self.ellipse(cx, cy + s * 0.35, s * 0.62, s * 0.55, color)
        self.ellipse(cx - s * 0.2, cy + s * 0.25, s * 0.16, s * 0.22, WHITE)

    def keycap(self, cx, cy, w, h, color, letter=None, rot=0.0):
        pts = []
        for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2),
                       (w / 2, h / 2), (-w / 2, h / 2)):
            a = math.radians(rot)
            pts.append((cx + dx * math.cos(a) - dy * math.sin(a),
                        cy + dx * math.sin(a) + dy * math.cos(a)))
        shadow = [(x, y + 7) for x, y in pts]
        self.poly(shadow, INK)
        self.poly_o(pts, color, 4)
        if letter:
            scale = 5 if h >= 42 else 3
            self.text(letter, cx - self.text_w(letter, scale) / 2,
                      cy - 2.5 * scale, scale, INK)


def draw():
    c = Canvas()
    # bright room: peach gradient, sunburst rays, confetti dots
    c.vgrad((255, 214, 150), (255, 243, 214))
    for i in range(12):
        a0 = i * 30
        pts = [(512, 430)]
        for a in (a0, a0 + 15):
            pts.append((512 + 900 * math.cos(math.radians(a)),
                        430 + 900 * math.sin(math.radians(a))))
        c.poly(pts, (255, 228, 175))
    for x, y, col in ((70, 90, PINK), (150, 60, TEAL), (60, 300, YELLOW),
                      (980, 560, PINK), (90, 560, TEAL), (420, 55, PINK)):
        c.ellipse(x, y, 14, 14, col)
    # desk band
    c.rect(0, 690, 1024, 1024, (140, 222, 205))
    c.rect(0, 690, 1024, 706, TEAL)

    # ---- monitor with glowing gibberish ----
    c.poly_o([(705, 470), (795, 470), (830, 552), (670, 552)], NAVY, 6)
    c.ellipse_o(750, 560, 130, 24, NAVY, ow=6)
    c.rrect_o(508, 46, 988, 478, 30, NAVY, 8)
    c.rrect(536, 76, 960, 422, 18, SCREEN)
    c.ellipse(748, 61, 9, 9, RED)  # webcam light: caught on camera
    c.glow_text("ASDFJKL;ASD", 556, 96, 8, LIME)
    c.glow_text("QWERTYUIOP!", 556, 158, 8, (170, 240, 255))
    c.glow_text("ZXCVBNM,,??", 556, 220, 8, LIME)
    # the one honest line in the gibberish
    c.rrect_o(688, 282, 952, 352, 20, YELLOW, 6)
    c.text("NOPE!!!", 820 - c.text_w("NOPE!!!", 9) / 2, 295, 9, INK)
    c.glow_text("!!!!????;;;", 556, 372, 7, (255, 190, 120))
    c.rect(916, 372, 944, 407, LIME)  # cursor block
    # sticky notes stuck on the frame
    for (x, y, col, rot) in ((520, 430, YELLOW, -8), (940, 452, PINK, 7)):
        c.keycap(x, y, 74, 66, col, None, rot)
        for k in range(3):
            c.capsule(x - 22, y - 16 + k * 16, x + 20, y - 20 + k * 16, 5, INK)

    # dangling mouse, swinging by its cord
    c.arc(958, 470, 60, 130, 0, 95, 6, INK)
    c.ellipse_o(946, 622, 42, 58, RED, rot=18, ow=6)
    c.capsule(946, 580, 938, 612, 7, INK)
    for a in (-30, 0, 30):
        c.arc(946, 622, 78, 92, 200 + a, 245 + a, 6, INK)

    # ---- the cat ----
    # ears
    c.poly_o([(168, 292), (198, 92), (336, 196)], ORANGE, 8)
    c.poly_o([(388, 192), (528, 88), (548, 300)], ORANGE, 8)
    c.poly([(212, 252), (228, 150), (300, 202)], PINK)
    c.poly([(428, 196), (502, 146), (512, 256)], PINK)
    # body sprawled behind the keyboard
    c.ellipse_o(372, 716, 278, 218, ORANGE, ow=8)
    c.ellipse(372, 762, 152, 138, CREAM)
    c.ellipse_o(158, 768, 108, 92, ORANGE, rot=-14, ow=8)
    c.ellipse_o(592, 768, 108, 92, ORANGE, rot=14, ow=8)
    for x in (300, 372, 444):  # belly stripes peeking out
        c.capsule(x, 660, x - 8, 706, 15, ORANGE_D)
    # head
    c.ellipse_o(358, 392, 248, 216, ORANGE, ow=9)
    for x, tilt in ((268, -16), (358, 0), (448, 16)):  # forehead stripes
        c.capsule(x, 196, x + tilt, 252, 20, ORANGE_D)
    c.ellipse(358, 486, 158, 108, CREAM)  # muzzle
    c.ellipse(178, 472, 46, 30, PINK, rot=-12)  # blush
    c.ellipse(538, 472, 46, 30, PINK, rot=12)
    # huge innocent eyes, pupils darting sideways at the viewer
    for ex in (268, 448):
        c.ellipse_o(ex, 386, 60, 74, WHITE, ow=7)
        c.ellipse(ex + 20, 376, 27, 40, INK)
        c.ellipse(ex + 29, 360, 10, 14, WHITE)
        c.ellipse(ex + 8, 398, 6, 8, WHITE)
    # raised denying brows
    c.arc(268, 322, 66, 40, 195, 345, 13, INK)
    c.arc(448, 322, 66, 40, 195, 345, 13, INK)
    # nose + tiny shocked "o" mouth
    c.poly_o([(330, 452), (386, 452), (358, 482)], PINK_D, 5)
    c.ellipse_o(358, 528, 20, 27, (120, 40, 50), ow=6)
    c.ellipse(358, 540, 12, 12, PINK)
    # whiskers, all sprung out
    for (x0, y0, x1, y1) in ((238, 470, 92, 438), (240, 502, 96, 512),
                             (478, 470, 624, 438), (476, 502, 620, 512)):
        c.capsule(x0, y0, x1, y1, 7, INK)
    # tilted halo of pure innocence
    c.arc(358, 118, 128, 34, 0, 360, 17, YELLOW, rot=-9)
    c.arc(358, 118, 128, 34, 150, 330, 6, (255, 240, 170), rot=-9)
    # sweat drops flying: caught!
    c.drop(112, 330, 34)
    c.drop(84, 452, 26)
    for (x0, y0, x1, y1) in ((140, 286, 104, 252),):
        c.capsule(x0, y0, x1, y1, 8, BLUE)
    c.burst(492, 96, 46, 21, 8, RED, rot=12)
    c.text("!", 492 - c.text_w("!", 8) / 2, 96 - 20, 8, WHITE)

    # ---- keyboard the cat is sitting on ----
    c.poly_o([(38, 792), (986, 792), (1024, 1024), (0, 1024)], NAVY, 6)
    c.poly([(58, 780), (966, 780), (998, 988), (26, 988)], SLATE)
    rows = [
        (816, "QWERTYUIOP", CREAM),
        (866, "ASDFGHJKL", CREAM),
        (916, "ZXCVBNM,.", CREAM),
    ]
    for row_i, (cy, letters, base) in enumerate(rows):
        left = 92 + row_i * -14
        right = 932 + row_i * 14
        n = len(letters)
        for i, ch in enumerate(letters):
            x = left + (right - left) * (i + 0.5) / n
            col = base
            if (i + row_i) % 5 == 2:
                col = (190, 235, 255)
            if (i * 2 + row_i) % 7 == 3:
                col = (255, 226, 170)
            c.keycap(x, cy, (right - left) / n - 12, 42, col, ch)
    # spacebar row
    c.keycap(150, 966, 150, 40, (190, 235, 255))
    c.keycap(512, 966, 470, 40, CREAM)
    c.keycap(884, 966, 170, 40, PINK)
    # big red ENTER key on the right of the home row
    c.keycap(884, 866, 150, 46, RED)

    # tail curling round to press ENTER by itself
    c.path_o([(618, 742), (726, 786), (828, 824), (918, 856)], 46, ORANGE, 7)
    for (x, y) in ((700, 774), (776, 812)):
        c.capsule(x - 14, y - 16, x + 10, y + 18, 13, ORANGE_D)
    c.ellipse_o(928, 860, 36, 28, CREAM, rot=-18, ow=6)

    # hind paws planted on the keys: sitting ON it
    for (x, y, rot) in ((168, 838, -10), (700, 830, 8)):
        c.ellipse_o(x, y, 86, 52, CREAM, rot=rot, ow=7)
        for dx in (-42, 0, 42):
            c.capsule(x + dx, y - 36, x + dx, y - 16, 7, INK)
    # front paw still planted mid-crime, keys squashed under it
    c.capsule_o(292, 664, 438, 842, 92, ORANGE, 8)
    for (x, y) in ((352, 738), (398, 798)):
        c.capsule(x - 30, y - 8, x + 26, y + 16, 14, ORANGE_D)
    c.ellipse_o(466, 878, 98, 56, CREAM, rot=-6, ow=8)
    for dx in (-52, 0, 52):
        c.capsule(466 + dx, 840, 466 + dx, 864, 8, INK)
    # impact bursts where the paw lands
    for a in (200, 240, 285, 330):
        x0 = 466 + 118 * math.cos(math.radians(a))
        y0 = 878 + 76 * math.sin(math.radians(a))
        x1 = 466 + 152 * math.cos(math.radians(a))
        y1 = 878 + 100 * math.sin(math.radians(a))
        c.capsule(x0, y0, x1, y1, 10, YELLOW)

    # raised paw, palm out: "stop, wasn't me"
    c.capsule_o(548, 648, 630, 522, 92, ORANGE, 8)
    c.ellipse_o(648, 462, 74, 90, CREAM, rot=-8, ow=8)
    c.ellipse(648, 488, 38, 32, PINK_D)  # main pad
    for dx, dy in ((-52, -58), (-18, -76), (18, -76), (52, -58)):
        c.ellipse_o(648 + dx, 462 + dy, 18, 23, PINK, ow=5)
    for a in (160, 200, 340, 20):  # denial shake lines
        x0 = 648 + 98 * math.cos(math.radians(a))
        y0 = 462 + 116 * math.sin(math.radians(a))
        x1 = 648 + 126 * math.cos(math.radians(a))
        y1 = 462 + 146 * math.sin(math.radians(a))
        c.capsule(x0, y0, x1, y1, 9, INK)

    # keycaps popped clean off, flying
    for (x, y, ch, rot, col) in ((330, 770, "G", -24, YELLOW),
                                 (596, 742, "H", 20, (190, 235, 255)),
                                 (82, 692, "A", 30, PINK),
                                 (788, 724, "K", -18, CREAM)):
        c.keycap(x, y, 62, 56, col, ch, rot)
        c.arc(x, y + 52, 34, 22, 20, 160, 6, INK)

    # knocked-over coffee, puddle creeping toward the keys
    c.ellipse(112, 972, 104, 34, BROWN)
    c.ellipse(196, 946, 56, 20, BROWN)
    c.ellipse_o(96, 922, 52, 42, TEAL, rot=24, ow=7)
    c.arc(58, 900, 30, 34, 90, 300, 13, TEAL)
    c.ellipse(120, 908, 34, 24, BROWN, rot=24)
    for (x, y) in ((238, 918), (268, 952), (52, 986)):
        c.ellipse(x, y, 11, 8, BROWN)
    # papers launched off the desk
    c.keycap(120, 150, 108, 138, WHITE, None, -16)
    for k in range(4):
        c.capsule(84, 112 + k * 26, 150, 96 + k * 26, 6, SLATE)
    c.keycap(238, 84, 84, 108, (255, 248, 220), None, 22)
    for k in range(3):
        c.capsule(212, 58 + k * 24, 262, 72 + k * 24, 6, SLATE)
    return c


def write_png(canvas, path):
    raw = bytearray()
    buf = canvas.buf
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = draw()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(canvas, out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
