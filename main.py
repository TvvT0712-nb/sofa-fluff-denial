#!/usr/bin/env python3
"""Sofa Fluff Denial, revision: a huge, proud, side-eyeing golden retriever
sitting in the wreckage of an exploded sofa cushion, denying everything.

Pure-stdlib painterly renderer (supersampled scanline shapes, alpha glazes,
deterministic fur strokes, 5x7 bitmap lettering) writing one 1024x1024 PNG
to $MAKEFUN_OUTPUT_DIR/entry.png (default /output, ./entry.png fallback).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2
SW = W * SS

INK = (43, 32, 28)
WALL_T = (252, 231, 199)
WALL_B = (238, 199, 152)
FLOOR = (166, 106, 66)
FLOOR_D = (138, 84, 50)
RUG = (178, 58, 62)
RUG_D = (146, 42, 50)
SOFA = (24, 116, 128)
SOFA_D = (15, 82, 96)
SOFA_L = (44, 150, 162)
HOLE = (18, 48, 56)
GOLD = (236, 172, 66)
GOLD_L = (250, 204, 110)
GOLD_D = (205, 132, 38)
EAR = (208, 140, 46)
CREAM = (255, 242, 214)
FLUFF = (255, 255, 252)
FLUFF_SH = (206, 226, 236)
FLUFF_D = (172, 198, 214)
RED = (205, 52, 52)
PINK = (248, 170, 152)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SW * 3)

    def _span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[i:i + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            b = 1.0 - a
            r, g, bl = col
            for k in range(i, i + n * 3, 3):
                self.px[k] = int(r * a + self.px[k] * b)
                self.px[k + 1] = int(g * a + self.px[k + 1] * b)
                self.px[k + 2] = int(bl * a + self.px[k + 2] * b)

    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), col, alpha)

    def vgrad(self, y0, y1, top, bot):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            col = tuple(int(top[c] + (bot[c] - top[c]) * t) for c in range(3))
            self._span(y, 0, SW - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col, alpha)

    def line(self, pts, width, col, alpha=255):
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(d / max(1.0, r * 0.6)))
            for i in range(steps + 1):
                t = i / steps
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, alpha)

    def ring(self, cx, cy, rx, ry, width, col, a0=0.0, a1=2 * math.pi, alpha=255):
        steps = max(24, int(max(rx, ry) * abs(a1 - a0) / 3))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.line(pts, width, col, alpha)

    def blob(self, cx, cy, rx, ry, col, outline=INK, ow=9):
        if outline:
            self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, outline)
        self.ellipse(cx, cy, rx, ry, col)

    def shape(self, pts, col, outline=INK, ow=9):
        self.poly(pts, col)
        if outline:
            self.line(pts + [pts[0]], ow, outline)

    def rrect(self, x0, y0, x1, y1, r, col, outline=INK, ow=9):
        if outline:
            self.rrect(x0 - ow / 2, y0 - ow / 2, x1 + ow / 2, y1 + ow / 2,
                       r + ow / 2, outline, None)
        self.rect(x0 + r, y0, x1 - r, y1, col)
        self.rect(x0, y0 + r, x1, y1 - r, col)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, col)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            base = (2 * y) * SW * 3
            for x in range(W):
                i = base + 2 * x * 3
                j = (y * W + x) * 3
                for c in range(3):
                    out[j + c] = (self.px[i + c] + self.px[i + 3 + c] +
                                  self.px[i + SW * 3 + c] +
                                  self.px[i + SW * 3 + 3 + c] + 2) // 4
        return bytes(out)


def bez(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def curve(*segs):
    pts = []
    for s in segs:
        pts.extend(bez(*s)[:-1])
    pts.append(segs[-1][3])
    return pts


# 5x7 bitmap font (rows top->bottom), only the letters the punchline needs
FONT = {
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def text(cv, s, cx, cy, cell, col=INK):
    """Bold block lettering centred at (cx, cy); cell = pixel size of a bit."""
    adv = cell * 6
    x0 = cx - adv * len(s) / 2 + cell / 2
    y0 = cy - cell * 7 / 2
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == "1":
                    cv.rect(x0 + col_i * cell - cell * 0.56,
                            y0 + row * cell - cell * 0.56,
                            x0 + col_i * cell + cell * 0.56,
                            y0 + row * cell + cell * 0.56, col)
        x0 += adv


def puff(cv, cx, cy, r, seed=0):
    """A cloud of cushion stuffing: shaded lobes, dark outline, inner curls."""
    rng = random.Random(1000 + seed * 37 + int(cx) * 3 + int(cy))
    lobes = []
    for i in range(8):
        a = i / 8 * 2 * math.pi + rng.uniform(-0.25, 0.25)
        lobes.append((cx + math.cos(a) * r * 0.52, cy + math.sin(a) * r * 0.42,
                      r * rng.uniform(0.42, 0.58)))
    lobes.append((cx, cy, r * 0.62))
    for x, y, s in lobes:                       # outline pass
        cv.ellipse(x, y, s + 5, s * 0.88 + 5, INK)
    for x, y, s in lobes:                       # shadow then lit top
        cv.ellipse(x, y + s * 0.16, s, s * 0.88, FLUFF_SH)
        cv.ellipse(x - s * 0.1, y - s * 0.14, s * 0.92, s * 0.78, FLUFF)
    cv.ring(cx - r * 0.28, cy + r * 0.26, r * 0.3, r * 0.17, 6, FLUFF_D,
            0.15 * math.pi, 0.9 * math.pi)
    cv.ring(cx + r * 0.34, cy - r * 0.2, r * 0.24, r * 0.14, 6, FLUFF_D,
            0.05 * math.pi, 0.85 * math.pi)


def fur(cv, cx, cy, rx, ry, count, seed, cols=((242,188,92),(222,152,52)), alpha=255):
    """Short deterministic fur strokes inside an ellipse, flowing downward."""
    rng = random.Random(seed)
    for _ in range(count):
        a = rng.uniform(0, 2 * math.pi)
        rr = math.sqrt(rng.uniform(0, 1)) * 0.80
        x = cx + math.cos(a) * rx * rr
        y = cy + math.sin(a) * ry * rr
        ln = rng.uniform(10, 22)
        sway = rng.uniform(-7, 7)
        cv.line([(x, y), (x + sway, y + ln)], rng.uniform(4, 7),
                rng.choice(cols), alpha)


def draw():
    cv = Canvas()
    rng = random.Random(48346)

    # ---- room: warm wall, window light, floor, rug ------------------------
    cv.vgrad(0, 760, WALL_T, WALL_B)
    for x in range(0, 1024, 170):               # soft wallpaper stripes
        cv.rect(x, 0, x + 46, 760, (248, 220, 182))
    cv.poly([(0, 0), (430, 0), (240, 760), (0, 760)], (253, 238, 210))
    cv.rect(0, 736, 1024, 770, (255, 246, 226))
    cv.rect(0, 770, 1024, 1024, FLOOR)
    for y in (832, 900, 964):
        cv.line([(0, y), (1024, y)], 6, FLOOR_D)
    cv.ellipse(512, 946, 500, 96, RUG_D)
    cv.ellipse(512, 938, 478, 88, RUG)
    cv.ring(512, 938, 410, 66, 7, (240, 196, 146))

    # crooked picture knocked askew by the blast (upper right)
    cv.shape([(742, 58), (972, 96), (944, 268), (716, 226)], (146, 94, 52), INK, 9)
    cv.shape([(764, 80), (948, 112), (926, 244), (740, 208)], (172, 220, 232), None)
    cv.ellipse(896, 140, 27, 27, (252, 208, 84))
    cv.poly([(748, 210), (828, 128), (884, 216)], (94, 160, 112))
    cv.poly([(838, 214), (902, 150), (928, 206)], (70, 140, 98))

    # ---- sofa: teal, spanning the frame, BOTH cushions wrecked ------------
    cv.ellipse(512, 866, 492, 50, FLOOR_D)
    cv.rrect(66, 318, 958, 690, 70, SOFA_D)
    cv.rrect(92, 352, 498, 664, 52, SOFA)       # left back cushion
    cv.rrect(526, 352, 932, 664, 52, SOFA)      # right back cushion
    for cx, cy in ((196, 448), (296, 448), (396, 448),
                   (196, 556), (296, 556), (396, 556)):
        cv.ellipse(cx, cy, 12, 12, SOFA_D)
        cv.ellipse(cx - 3, cy - 3, 5, 5, SOFA_L)
    cv.rrect(128, 630, 512, 792, 42, SOFA_L)    # seat cushions
    cv.rrect(512, 630, 896, 792, 42, SOFA)
    cv.rrect(98, 758, 926, 856, 36, SOFA_D)     # base
    cv.rrect(36, 506, 206, 856, 60, SOFA)       # arms
    cv.rrect(818, 506, 988, 856, 60, SOFA)
    cv.ellipse(121, 538, 76, 36, SOFA_L)
    cv.ellipse(903, 538, 76, 36, SOFA_L)
    for x in (150, 874):
        cv.rect(x - 14, 852, x + 14, 902, (110, 72, 44))

    # left cushion: smaller tear (the dog started here)
    tear = []
    for i in range(16):
        a = i / 16 * 2 * math.pi
        r = 96 if i % 2 == 0 else 66
        tear.append((252 + r * math.cos(a), 512 + r * 0.92 * math.sin(a)))
    cv.shape(tear, HOLE, INK, 9)
    puff(cv, 218, 478, 46, 11)
    puff(cv, 292, 540, 50, 12)
    puff(cv, 252, 512, 38, 13)

    # right cushion: the main explosion
    hole = []
    for i in range(20):
        a = i / 20 * 2 * math.pi
        r = 168 if i % 2 == 0 else 118
        hole.append((742 + r * 1.02 * math.cos(a), 500 + r * 0.94 * math.sin(a)))
    cv.shape(hole, HOLE, INK, 10)
    for pts in ([(646, 404), (548, 312), (668, 356)],
                [(838, 392), (938, 302), (884, 428)],
                [(862, 596), (964, 652), (828, 664)],
                [(630, 592), (536, 656), (664, 656)]):
        cv.shape(pts, SOFA_L, INK, 8)           # torn fabric flaps
    coil = [(742 + 30 * math.sin(t * 5.6), 442 + t * 118)
            for t in [i / 44 for i in range(45)]]
    cv.line(coil, 10, (128, 140, 148))          # sprung coil
    puff(cv, 694, 452, 62, 21)
    puff(cv, 800, 474, 66, 22)
    puff(cv, 742, 562, 70, 23)
    puff(cv, 626, 576, 54, 24)
    puff(cv, 866, 568, 56, 25)
    puff(cv, 756, 368, 52, 26)
    rip = []
    for i in range(16):
        a = i / 16 * 2 * math.pi
        r = 92 if i % 2 == 0 else 60
        rip.append((742 + r * math.cos(a), 500 + r * 0.92 * math.sin(a)))
    cv.shape(rip, HOLE, INK, 9)                 # dark rip reads first
    cv.line(coil, 9, (158, 172, 180))
    puff(cv, 688, 542, 38, 27)
    puff(cv, 800, 448, 36, 28)
    for a in (-2.7, -2.15, -1.6, -1.05, -0.5, 0.1, 0.65, 1.2):
        x0 = 742 + 196 * math.cos(a)
        y0 = 500 + 182 * math.sin(a)
        cv.line([(x0, y0), (x0 + 52 * math.cos(a), y0 + 52 * math.sin(a))], 10, INK)
    # seat gash spilling stuffing down the front
    cv.shape([(664, 668), (722, 640), (766, 672), (816, 644), (862, 680),
              (828, 720), (762, 704), (702, 724), (674, 700)], HOLE, INK, 8)
    puff(cv, 766, 692, 64, 31)
    puff(cv, 806, 770, 58, 32)
    puff(cv, 848, 842, 52, 33)
    # airborne fluff with motion trails
    for cx, cy, r in ((934, 322, 44), (566, 268, 38), (966, 478, 38),
                      (92, 372, 40), (540, 700, 40), (968, 700, 36),
                      (150, 250, 34), (884, 196, 36)):
        cv.line([(cx - r - 42, cy + 20), (cx - r + 2, cy + 6)], 7, FLUFF_D)
        puff(cv, cx, cy, r, int(cx + cy) % 9)

    # ---- the dog: huge, central, proud ------------------------------------
    tail = curve(((652, 856), (768, 852), (856, 826), (898, 764)),
                 ((898, 764), (928, 820), (912, 884), (848, 914)),
                 ((848, 914), (768, 940), (690, 922), (652, 888)),
                 ((652, 888), (642, 872), (644, 862), (652, 856)))
    cv.shape(tail, GOLD, INK, 9)
    cv.line(curve(((700, 884), (800, 878), (866, 838), (888, 788))), 7, GOLD_D)
    cv.line(curve(((706, 908), (806, 906), (872, 874), (896, 830))), 7, GOLD_D)
    for r in (52, 84):                          # wag arcs
        cv.ring(908, 756, r, r * 0.82, 9, INK, -0.75, 0.6)

    body = curve(((396, 560), (322, 668), (300, 816), (330, 918)),
                 ((330, 918), (420, 962), (606, 962), (696, 918)),
                 ((696, 918), (726, 816), (704, 668), (630, 560)),
                 ((630, 560), (560, 520), (466, 520), (396, 560)))
    cv.shape(body, GOLD, INK, 10)
    cv.ellipse(372, 830, 84, 100, (226, 156, 54))
    cv.ellipse(654, 830, 84, 100, (226, 156, 54))
    fur(cv, 513, 740, 170, 190, 220, 42)
    cv.ellipse(513, 726, 118, 176, CREAM)       # proud cream chest
    fur(cv, 513, 726, 96, 152, 110, 43, cols=((248,232,196),(255,250,238)))
    for cx in (338, 688):                       # hind paws
        cv.blob(cx, 928, 68, 38, GOLD, INK, 8)
        for dx in (-27, 0, 27):
            cv.line([(cx + dx, 904), (cx + dx, 928)], 7, INK)
    # planted front leg (right), paw flat on a pile of evidence
    leg = curve(((552, 686), (544, 792), (542, 874), (548, 928)),
                ((548, 928), (576, 942), (604, 942), (618, 928)),
                ((618, 928), (620, 824), (616, 744), (610, 686)),
                ((610, 686), (592, 670), (568, 670), (552, 686)))
    cv.poly(leg, GOLD)
    cv.line(curve(((552, 686), (544, 792), (542, 874), (548, 928))), 8, INK)
    cv.line(curve(((618, 928), (620, 824), (616, 744), (610, 686))), 8, INK)
    fur(cv, 581, 800, 30, 110, 80, 44)
    cv.blob(583, 938, 58, 34, CREAM, INK, 8)
    for dx in (-22, 2, 26):
        cv.line([(583 + dx, 918), (583 + dx, 940)], 7, INK)

    # raised front paw (left): the universal "wasn't me" wave
    arm = curve(((416, 628), (322, 606), (252, 540), (228, 440)))
    cv.line(arm, 78, INK)
    cv.line(arm, 58, GOLD)
    cv.blob(222, 402, 58, 70, GOLD, INK, 8)
    cv.ellipse(222, 424, 34, 38, CREAM)         # paw pad
    cv.ellipse(222, 410, 15, 17, PINK)
    for dx, dy in ((-38, -38), (0, -52), (38, -38)):
        cv.blob(222 + dx, 402 + dy, 17, 21, GOLD, INK, 7)
        cv.ellipse(222 + dx, 402 + dy + 4, 8, 10, PINK)
    for r in (96, 132):                         # wave arcs
        cv.ring(222, 402, r, r, 9, INK, -3.0, -1.8)
    puff(cv, 282, 478, 34, 51)                  # fluff stuck to the paw

    # collar + tag
    cv.shape([(404, 542), (622, 542), (608, 598), (418, 598)], RED, INK, 8)
    cv.blob(513, 614, 27, 27, (252, 208, 84), INK, 7)
    cv.ellipse(513, 614, 9, 9, GOLD_D)

    # ears, floppy and enormous
    ear_l = curve(((368, 268), (284, 308), (262, 430), (300, 522)),
                  ((300, 522), (322, 492), (344, 528), (366, 500)),
                  ((366, 500), (388, 530), (406, 500), (404, 440)),
                  ((404, 440), (410, 360), (404, 304), (368, 268)))
    cv.shape(ear_l, EAR, INK, 10)
    ear_r = curve(((658, 268), (740, 304), (764, 424), (732, 516)),
                  ((732, 516), (712, 486), (690, 522), (668, 496)),
                  ((668, 496), (646, 526), (630, 496), (630, 436)),
                  ((630, 436), (624, 356), (630, 304), (658, 268)))
    cv.shape(ear_r, EAR, INK, 10)
    fur(cv, 336, 410, 48, 96, 90, 46, cols=((206,128,44),(176,102,30)))
    fur(cv, 694, 406, 48, 94, 90, 47, cols=((206,128,44),(176,102,30)))

    # head: chin up, filling the frame
    cv.blob(513, 388, 196, 182, GOLD, INK, 10)
    fur(cv, 513, 388, 170, 156, 200, 48)
    cv.ellipse(398, 478, 60, 44, (228, 158, 56))
    cv.ellipse(628, 478, 60, 44, (228, 158, 56))
    cv.ellipse(374, 458, 36, 24, (248, 178, 158))     # blush
    cv.ellipse(652, 458, 36, 24, (248, 178, 158))
    # muzzle
    cv.blob(513, 486, 114, 80, CREAM, INK, 8)
    fur(cv, 513, 500, 96, 62, 90, 49, cols=((248,232,196),(255,250,238)))
    cv.blob(513, 444, 47, 33, INK, None)        # nose
    cv.ellipse(496, 432, 16, 10, WHITE)
    cv.line([(513, 474), (513, 500)], 8, INK)
    # smug lopsided grin, one tooth, fluff strand hanging from the corner
    cv.line(curve(((436, 506), (482, 538), (556, 540), (600, 498))), 11, INK)
    cv.line([(600, 498), (616, 482)], 11, INK)
    cv.shape([(540, 532), (566, 530), (562, 556), (544, 556)], WHITE, INK, 6)
    cv.line(curve(((600, 498), (626, 528), (620, 566), (596, 584))), 16, INK)
    cv.line(curve(((600, 498), (626, 528), (620, 566), (596, 584))), 9, FLUFF)
    puff(cv, 592, 592, 26, 52)
    # eyes: huge, pupils slid hard AWAY from the wreckage (to the left)
    for cx in (428, 598):
        cv.blob(cx, 376, 45, 52, WHITE, INK, 8)
        cv.ellipse(cx - 22, 366, 19, 24, INK)
        cv.ellipse(cx - 29, 356, 8, 9, WHITE)
        cv.ring(cx, 376, 45, 52, 7, INK, 1.15 * math.pi, 1.85 * math.pi)
    # brows raised to the ceiling
    cv.line(curve(((368, 306), (406, 276), (462, 272), (488, 296))), 14, INK)
    cv.line(curve(((540, 296), (566, 272), (622, 276), (660, 306))), 14, INK)
    cv.line(curve(((452, 262), (486, 246), (542, 246), (576, 262))), 7, GOLD_D)
    # evidence: fluff wig on top, tuft on the ear
    puff(cv, 513, 196, 72, 53)
    puff(cv, 330, 286, 40, 54)
    puff(cv, 706, 300, 34, 55)

    # ---- foreground fluff drifts + paw-print trail -------------------------
    for cx, cy, r in ((108, 902, 66), (224, 962, 56), (812, 962, 60),
                      (930, 894, 68), (430, 978, 50), (640, 982, 46),
                      (76, 796, 42), (956, 792, 44), (150, 982, 44),
                      (896, 978, 46), (320, 990, 40), (726, 990, 40)):
        puff(cv, cx, cy, r, int(cx * 7 + cy) % 13)
    for pts in ([(772, 862), (838, 848), (814, 892)],):
        cv.shape(pts, SOFA_L, INK, 7)           # torn fabric scraps
    for cx, cy in ((700, 916), (770, 884), (838, 916)):   # paw prints in fluff
        cv.ellipse(cx, cy, 17, 13, FLUFF_D)
        for dx in (-18, 0, 18):
            cv.ellipse(cx + dx, cy - 18, 7, 9, FLUFF_D)

    # ---- speech bubble: the denial, in letters nobody can miss -------------
    cv.shape([(356, 150), (428, 252), (452, 128)], WHITE, INK, 8)
    cv.blob(282, 108, 262, 94, WHITE, INK, 10)
    text(cv, "I SAW", 282, 68, 10)
    text(cv, "NOTHING.", 282, 146, 10)

    return cv


def png_bytes(rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    data = png_bytes(draw().downsample())
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
