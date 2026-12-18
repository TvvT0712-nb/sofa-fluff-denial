"""A cat, a scratched sofa arm, and a very firm denial.
Painted into a 2048x2048 RGB buffer with scanline slice fills (no
imaging library), box-downsampled to the 1024x1024 gate PNG.
Deterministic: speckle/knots use fixed seeds, runs byte-identical."""

import math, os, random, struct, zlib

SS, SIZE = 2, 1024          # supersampling factor, final edge
_BLEND_CACHE = {}

# Palette: warm room, teal sofa, ginger cat.
WALL_TOP, WALL_LOW = (246, 228, 196), (233, 205, 166)
FLOOR, FLOOR_DARK = (176, 124, 82), (150, 102, 64)
TEAL, TEAL_DARK, TEAL_LITE = (38, 116, 118), (27, 88, 92), (64, 142, 142)
CREAM, MUSTARD, CORAL = (252, 246, 232), (226, 170, 62), (216, 104, 84)
GINGER, GINGER_DARK, GINGER_PALE = (232, 140, 58), (196, 104, 36), (250, 214, 170)
INK, RUG, RUG_IN = (52, 42, 38), (168, 74, 66), (196, 104, 84)

# 5x7 bitmap glyphs, only the letters the speech bubble needs.
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"), "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"), "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"), "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    " ": ("00000",) * 7}


class Canvas:
    # RGB framebuffer addressed in final-image coordinates.

    def __init__(self, edge):
        self.edge, self.px = edge, bytearray(edge * edge * 3)

    def _span(self, y, x0, x1, rgb, alpha):  # one horizontal run, buffer row y
        x0, x1 = max(0, x0), min(self.edge - 1, x1)
        if x1 < x0 or not 0 <= y < self.edge:
            return
        base, count = (y * self.edge + x0) * 3, x1 - x0 + 1
        if alpha >= 1.0:
            self.px[base:base + count * 3] = bytes(rgb) * count
            return
        # Alpha blend via cached per-channel translation tables.
        tables = _BLEND_CACHE.get((rgb, alpha))
        if tables is None:
            keep = 1.0 - alpha
            tables = tuple(bytes(int(v * keep + ch * alpha)
                                 for v in range(256)) for ch in rgb)
            _BLEND_CACHE[(rgb, alpha)] = tables
        seg = self.px[base:base + count * 3]
        for ch in range(3):
            seg[ch::3] = seg[ch::3].translate(tables[ch])
        self.px[base:base + count * 3] = seg

    def rect(self, x0, y0, x1, y1, rgb, alpha=1.0):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), rgb, alpha)

    def rrect(self, x0, y0, x1, y1, radius, rgb, alpha=1.0):  # rounded rect
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            dy = max(y0 + r - y, y - (y1 - r), 0.0)
            inset = r - math.sqrt(max(r * r - dy * dy, 0.0)) if dy else 0.0
            self._span(yy, int((x0 + inset) * SS),
                       int((x1 - inset) * SS), rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int((cx - half) * SS),
                       int((cx + half) * SS), rgb, alpha)

    def poly(self, points, rgb, alpha=1.0):  # scanline polygon fill
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y, hits = yy / SS, []
            for (ax, ay), (bx, by) in edges:
                if (ay <= y < by) or (by <= y < ay):
                    hits.append(ax + (y - ay) * (bx - ax) / (by - ay))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(yy, int(hits[i] * SS),
                           int(hits[i + 1] * SS), rgb, alpha)

    def line(self, x0, y0, x1, y1, width, rgb, alpha=1.0):  # quad + round caps
        dx, dy = x1 - x0, y1 - y0
        norm = math.hypot(dx, dy) or 1.0
        px, py = -dy / norm * width / 2, dx / norm * width / 2
        self.poly([(x0 + px, y0 + py), (x1 + px, y1 + py),
                   (x1 - px, y1 - py), (x0 - px, y0 - py)], rgb, alpha)
        self.ellipse(x0, y0, width / 2, width / 2, rgb, alpha)
        self.ellipse(x1, y1, width / 2, width / 2, rgb, alpha)

    def curve(self, points, width, rgb, alpha=1.0):  # quadratic bezier stroke
        (ax, ay), (cx, cy), (bx, by) = points
        prev = (ax, ay)
        for i in range(1, 21):
            t = i / 20
            x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * cx + t * t * bx
            y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t * t * by
            self.line(prev[0], prev[1], x, y, width, rgb, alpha)
            prev = (x, y)

    def text(self, cx, y, message, scale, rgb):  # centred bitmap text
        x = cx - (len(message) * 6 * scale - scale) / 2
        for ch in message:
            for row, bits in enumerate(GLYPHS[ch]):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        self.rect(x + col * scale, y + row * scale,
                                  x + (col + 1) * scale,
                                  y + (row + 1) * scale, rgb)
            x += 6 * scale

    def downsample(self):
        # Average 2x2 blocks: bytes widened into 16-bit lanes of a
        # big int sum in parallel, no carries between lanes.
        out = Canvas(SIZE)
        src, dst, stride = self.px, out.px, self.edge * 3
        for y in range(SIZE):
            rows = (src[2 * y * stride:(2 * y + 1) * stride],
                    src[(2 * y + 1) * stride:(2 * y + 2) * stride])
            base = y * SIZE * 3
            for ch in range(3):
                total = 0
                for row in rows:
                    for off in (ch, ch + 3):
                        lanes = bytearray(SIZE * 2)
                        lanes[0::2] = row[off::6]
                        total += int.from_bytes(lanes, "little")
                avg = (total >> 2).to_bytes(SIZE * 2, "little")
                dst[base + ch:base + SIZE * 3:3] = avg[0::2]
        return out


def png_bytes(img):  # encode RGB canvas as PNG (filter-0 scanlines)
    raw, stride = bytearray(), img.edge * 3
    for y in range(img.edge):
        raw.append(0)
        raw += img.px[y * stride:(y + 1) * stride]

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", img.edge, img.edge, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))

def paint_room(c):  # gradient wall, plank floor, skirting, fish, plant
    for y in range(0, 792, 6):
        t = y / 792
        c.rect(0, y, SIZE, y + 6, tuple(
            int(WALL_TOP[i] + (WALL_LOW[i] - WALL_TOP[i]) * t)
            for i in range(3)))
    rng = random.Random(20261218)
    for _ in range(240):                     # faint wall speckle
        c.ellipse(rng.uniform(0, SIZE), rng.uniform(0, 780),
                  1.6, 1.6, (250, 240, 222))
    c.rect(0, 792, SIZE, SIZE, FLOOR)
    for y in range(826, SIZE, 42):           # plank seams + grain
        c.line(0, y, SIZE, y, 3, FLOOR_DARK, 0.55)
        for _ in range(6):
            x, gy = rng.uniform(0, 900), y - rng.uniform(6, 30)
            c.line(x, gy, x + rng.uniform(50, 130), gy, 2, FLOOR_DARK, 0.3)
    c.rect(0, 764, SIZE, 792, (250, 240, 220))   # skirting board + edge
    c.line(0, 764, SIZE, 764, 3, (214, 190, 152))  # skirting top line
    c.rrect(86, 104, 344, 316, 10, (120, 82, 52))    # framed fish print
    c.rrect(102, 120, 328, 300, 6, (214, 232, 226))
    c.ellipse(205, 212, 74, 40, CORAL)
    c.poly([(268, 212), (316, 172), (316, 252)], CORAL)
    c.ellipse(168, 200, 8, 8, INK)
    c.curve([(196, 182), (222, 212), (196, 242)], 5, (176, 72, 56))
    for bx, by in ((128, 150), (150, 132), (292, 140)):
        c.ellipse(bx, by, 9, 9, (255, 255, 255), 0.65)
    c.poly([(34, 720), (118, 720), (104, 800), (48, 800)], CORAL)  # plant
    c.rect(28, 700, 124, 724, (188, 82, 64))
    for tip_x, tip_y in ((30, 560), (66, 520), (104, 548), (126, 600)):
        c.curve([(76, 706), ((76 + tip_x) / 2 - 14, 620),
                 (tip_x, tip_y)], 9, (72, 132, 84))
        c.ellipse(tip_x, tip_y, 17, 26, (88, 152, 96))

def paint_rug(c):  # oval rug: bands, knots, fringed front edge
    for rx, ry, shade in ((448, 104, RUG), (398, 86, RUG_IN),
                          (330, 66, (214, 140, 104)), (252, 48, RUG_IN)):
        c.ellipse(512, 902, rx, ry, shade)
    rng = random.Random(77)
    for _ in range(150):
        ang, rad = rng.uniform(0, math.tau), math.sqrt(rng.random())
        c.ellipse(512 + 420 * rad * math.cos(ang),
                  902 + 94 * rad * math.sin(ang), 3, 2, (150, 72, 62))
    for i in range(73):                      # fringe along front arc
        ang = math.radians(8 + i * 2.28)
        x, y = 512 + 448 * math.cos(ang), 902 + 104 * math.sin(ang)
        if y >= 918:
            c.line(x, y, x + 26 * math.cos(ang), y + 17 * math.sin(ang),
                   4, CREAM, 0.9)

def tufted_arm(c, x0, x1):  # sofa arm: diamond stitching, button tufts
    c.rrect(x0, 528, x1, 812, 46, TEAL)
    c.rrect(x0 + 14, 544, x1 - 14, 640, 36, TEAL_LITE, 0.55)
    step = (x1 - x0 - 68) / 2
    for row in range(4):
        for col in range(3):
            bx, by = x0 + 34 + col * step, 596 + row * 56
            if row < 3 and col < 2:
                mid = (bx + step / 2, by + 28)
                for sx, sy in ((bx, by), (bx + step, by),
                               (bx, by + 56), (bx + step, by + 56)):
                    c.line(sx, sy, mid[0], mid[1], 3, TEAL_DARK, 0.6)
            c.ellipse(bx, by, 8, 8, TEAL_DARK)
            c.ellipse(bx - 2, by - 2, 3, 3, TEAL_LITE)

def paint_sofa(c):  # three-seat sofa; right arm carries the evidence
    c.ellipse(512, 838, 430, 44, (90, 56, 36), 0.35)   # floor shadow
    c.rrect(158, 424, 866, 712, 54, TEAL_DARK)          # backrest shell
    for i in range(3):                                  # back cushions
        x0 = 186 + i * 222
        c.rrect(x0, 448, x0 + 204, 656, 38, TEAL)
        c.rrect(x0 + 12, 460, x0 + 192, 540, 30, TEAL_LITE, 0.45)
        c.line(x0 + 18, 638, x0 + 186, 638, 4, TEAL_DARK, 0.7)
    for i in range(3):                                  # seat cushions
        x0 = 196 + i * 212
        c.rrect(x0, 650, x0 + 196, 742, 30, TEAL_LITE)
        c.line(x0 + 14, 724, x0 + 182, 724, 4, TEAL_DARK, 0.55)
    c.rrect(180, 724, 844, 806, 26, TEAL)               # front rail
    c.line(196, 748, 828, 748, 4, TEAL_DARK, 0.6)
    for lx in (216, 772):                               # tapered legs
        c.poly([(lx, 800), (lx + 34, 800), (lx + 26, 852),
                (lx + 8, 852)], (104, 68, 42))
    tufted_arm(c, 104, 252); tufted_arm(c, 772, 920)
    c.poly([(238, 566), (352, 540), (372, 660), (256, 688)], MUSTARD)
    c.poly([(258, 584), (338, 566), (350, 646), (272, 666)], (240, 192, 92))
    c.poly([(700, 556), (796, 584), (776, 690), (682, 660)], CORAL)
    c.ellipse(738, 622, 11, 11, (176, 72, 56))  # coral pillow button
    for i in range(5):            # claw scratches down the right arm
        x = 812 + i * 19
        c.curve([(x, 646), (x + 8, 700), (x - 4, 758)], 5,
                (226, 240, 226), 0.92)
        c.curve([(x + 5, 650), (x + 12, 702), (x + 1, 754)], 2,
                TEAL_DARK, 0.5)
    for i in range(9):                                  # loose fluff
        c.ellipse(800 + (i * 37) % 104, 762 + (i * 23) % 44,
                  9, 5, CREAM, 0.85)

def paint_cat(c):  # ginger cat bolt upright, eyes sliding sideways
    cx = 612
    c.ellipse(cx, 756, 128, 26, (20, 70, 72), 0.35)    # seat shadow
    c.curve([(cx + 92, 724), (cx + 196, 700), (cx + 178, 596)], 40, GINGER)
    c.curve([(cx + 178, 596), (cx + 172, 552), (cx + 138, 528)], 34, GINGER)
    for tx, ty in ((cx + 188, 664), (cx + 186, 618), (cx + 160, 552)):
        c.line(tx - 16, ty, tx + 16, ty - 8, 9, GINGER_DARK, 0.8)
    c.ellipse(cx, 648, 116, 122, GINGER)                # body
    c.ellipse(cx, 676, 66, 86, GINGER_PALE)             # chest patch
    for sx in (-88, 88):                                # flank stripes
        for sy in (606, 650, 694):
            c.line(cx + sx, sy, cx + sx * 0.72, sy + 12, 9,
                   GINGER_DARK, 0.75)
    for px in (cx - 52, cx + 52):                       # legs and paws
        c.rrect(px - 25, 648, px + 25, 762, 24, GINGER)
        c.ellipse(px, 762, 34, 17, GINGER_PALE)
        for toe in (-12, 0, 12):
            c.line(px + toe, 750, px + toe, 766, 3, GINGER_DARK, 0.7)
    for side in (-1, 1):                                # ears + inners
        c.poly([(cx + side * 88, 452), (cx + side * 104, 356),
                (cx + side * 24, 404)], GINGER)
        c.poly([(cx + side * 80, 436), (cx + side * 90, 380),
                (cx + side * 40, 408)], (244, 178, 168))
    c.ellipse(cx, 492, 104, 94, GINGER)                 # head
    for i, sx in enumerate((-38, 0, 38)):               # forehead marks
        c.line(cx + sx, 404, cx + sx, 438 - (i == 1) * 8, 9,
               GINGER_DARK, 0.8)
    c.ellipse(cx, 540, 52, 36, GINGER_PALE)             # muzzle
    for ex in (cx - 42, cx + 42):                       # eyes, averted
        c.ellipse(ex, 492, 17, 21, (255, 252, 244))
        c.ellipse(ex - 7, 494, 8, 13, (64, 110, 66))
        c.ellipse(ex - 7, 494, 4, 10, INK)
        c.ellipse(ex - 10, 486, 3, 3, (255, 255, 255))
    c.line(cx - 62, 462, cx - 26, 470, 6, GINGER_DARK, 0.85)   # brows
    c.line(cx + 62, 462, cx + 26, 470, 6, GINGER_DARK, 0.85)   # (both)
    c.poly([(cx - 11, 528), (cx + 11, 528), (cx, 542)], (214, 110, 110))
    for side in (-1, 1):                                # mouth arcs
        c.curve([(cx, 542), (cx + side * 4, 556),
                 (cx + side * 20, 554)], 4, INK, 0.8)
    for side in (-1, 1):                                # whiskers
        for i, dy in enumerate((-14, 0, 14)):
            c.curve([(cx + side * 34, 536 + dy),
                     (cx + side * 96, 530 + dy * 1.7),
                     (cx + side * 152, 522 + dy * 2.4 - i * 2)],
                    3, (255, 250, 238), 0.95)


def paint_bubble(c):  # speech bubble, drop shadow, tail to the cat
    c.poly([(648, 308), (716, 308), (640, 404)], (96, 70, 52), 0.28)
    c.rrect(534, 84, 962, 326, 44, (96, 70, 52), 0.28)  # bubble shadow
    c.poly([(636, 296), (704, 296), (628, 392)], CREAM)  # tail
    c.rrect(520, 70, 948, 312, 44, CREAM)
    c.rrect(520, 70, 948, 128, 44, (255, 255, 255), 0.55)  # sheen
    for i, word in enumerate(("I DID NOT", "SCRATCH", "THE SOFA!")):
        c.text(734, 104 + i * 64, word, 7, INK)


def paint_yarn(c):  # yarn ball, string trailing toward the sofa
    c.curve([(300, 918), (430, 962), (586, 884)], 5, CORAL, 0.9)
    c.ellipse(272, 910, 46, 42, CORAL)
    for i in range(6):
        ang = i * math.pi / 6
        c.line(272 - 42 * math.cos(ang), 910 - 38 * math.sin(ang),
               272 + 42 * math.cos(ang), 910 + 38 * math.sin(ang),
               5, (176, 72, 56), 0.8)
    c.ellipse(256, 892, 15, 10, (240, 150, 128), 0.8)


def vignette(c):  # darken corners with nested translucent frames
    for inset in range(0, 140, 7):
        alpha, edge = 0.06 * (1 - inset / 140), SIZE - inset
        for box in ((inset, inset, edge, inset + 6),
                    (inset, edge - 6, edge, edge),
                    (inset, inset, inset + 6, edge),
                    (edge - 6, inset, edge, edge)):
            c.rect(*box, (58, 36, 24), alpha)


def draw():
    c = Canvas(SIZE * SS)
    for layer in (paint_room, paint_rug, paint_sofa, paint_cat,
                  paint_yarn, paint_bubble, vignette):
        layer(c)
    return c


def main():
    folder = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "entry.png"), "wb") as fh:
        fh.write(png_bytes(draw().downsample()))

if __name__ == "__main__":
    main()
