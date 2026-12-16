#!/usr/bin/env python3
"""Sofa Fluff Denial: a golden retriever, proudly innocent, amid exploded
sofa-cushion fluff. Pure-stdlib editorial-cartoon renderer.

Writes one 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default /output,
falling back to ./entry.png when /output is not writable).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor for anti-aliasing
SW = W * SS

INK = (32, 48, 58)
WALL = (246, 226, 188)
WALL_SH = (238, 210, 164)
FLOOR = (181, 121, 78)
FLOOR_D = (158, 101, 62)
RUG = (196, 70, 66)
RUG_D = (168, 52, 52)
SOFA = (27, 127, 140)
SOFA_D = (18, 94, 107)
SOFA_L = (47, 157, 173)
HOLE = (24, 58, 66)
GOLD = (233, 168, 59)
GOLD_D = (201, 127, 34)
EAR = (185, 111, 30)
CREAM = (255, 240, 210)
FLUFF = (255, 255, 255)
FLUFF_SH = (205, 224, 232)
RED = (214, 69, 69)
PINK = (244, 165, 150)


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SW * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), col)

    def ellipse(self, cx, cy, rx, ry, col):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col)

    def ring(self, cx, cy, rx, ry, width, col, a0=0.0, a1=2 * math.pi):
        steps = max(24, int(max(rx, ry) * abs(a1 - a0) / 3))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.line(pts, width, col)

    def poly(self, pts, col):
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
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col)

    def line(self, pts, width, col):
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(d / max(1.0, r * 0.55)))
            for i in range(steps + 1):
                t = i / steps
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col)

    def shape(self, pts, col, outline=INK, ow=7):
        self.poly(pts, col)
        if outline:
            self.line(pts + [pts[0]], ow, outline)

    def blob(self, cx, cy, rx, ry, col, outline=INK, ow=7):
        if outline:
            self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, outline)
        self.ellipse(cx, cy, rx, ry, col)

    def rrect(self, x0, y0, x1, y1, r, col, outline=INK, ow=7):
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
            for x in range(W):
                i = ((2 * y) * SW + 2 * x) * 3
                j = (y * W + x) * 3
                for c in range(3):
                    out[j + c] = (self.px[i + c] + self.px[i + 3 + c] +
                                  self.px[i + SW * 3 + c] +
                                  self.px[i + SW * 3 + 3 + c] + 2) // 4
        return bytes(out)


def bez(p0, p1, p2, p3, n=24):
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


# --- tiny stroke font (uppercase), glyphs in a 0..1 box -------------------
GLYPHS = {
    "I": [[(0.2, 0), (0.8, 0)], [(0.5, 0), (0.5, 1)], [(0.2, 1), (0.8, 1)]],
    "S": [[(0.82, 0.18), (0.62, 0.02), (0.34, 0.02), (0.16, 0.2), (0.2, 0.42),
           (0.5, 0.52), (0.8, 0.6), (0.84, 0.82), (0.64, 0.99), (0.34, 0.99),
           (0.14, 0.84)]],
    "A": [[(0.05, 1), (0.5, 0), (0.95, 1)], [(0.27, 0.62), (0.73, 0.62)]],
    "W": [[(0.02, 0), (0.2, 1), (0.5, 0.3), (0.8, 1), (0.98, 0)]],
    "N": [[(0.08, 1), (0.08, 0), (0.92, 1), (0.92, 0)]],
    "O": [[(0.5, 0), (0.85, 0.08), (0.98, 0.35), (0.98, 0.65), (0.85, 0.92),
           (0.5, 1), (0.15, 0.92), (0.02, 0.65), (0.02, 0.35), (0.15, 0.08),
           (0.5, 0)]],
    "T": [[(0.05, 0), (0.95, 0)], [(0.5, 0), (0.5, 1)]],
    "H": [[(0.1, 0), (0.1, 1)], [(0.9, 0), (0.9, 1)], [(0.1, 0.5), (0.9, 0.5)]],
    "G": [[(0.9, 0.22), (0.66, 0.03), (0.34, 0.03), (0.1, 0.26), (0.08, 0.66),
           (0.3, 0.96), (0.66, 0.99), (0.92, 0.82), (0.92, 0.56), (0.58, 0.56)]],
    ".": [[(0.12, 0.9), (0.14, 0.98)]],
    " ": [],
}


def text(cv, s, cx, cy, height, col=INK, width=9):
    adv = height * 0.78
    x = cx - adv * len(s) / 2
    for ch in s:
        for stroke in GLYPHS[ch]:
            pts = [(x + px * height * 0.66, cy - height / 2 + py * height)
                   for px, py in stroke]
            cv.line(pts, width, col)
        x += adv


def puff(cv, cx, cy, r, seed=0):
    """One cloud of cushion stuffing: outlined white lobes + soft shading."""
    base = [(-0.62, 0.18, 0.55), (-0.3, -0.28, 0.62), (0.18, -0.4, 0.66),
            (0.62, -0.05, 0.56), (0.34, 0.34, 0.58), (-0.18, 0.4, 0.6),
            (0.0, 0.05, 0.72)]
    flip = -1 if seed % 2 else 1
    squish = 0.9 + (seed % 3) * 0.09
    lobes = [(dx * flip, dy * squish, s) for dx, dy, s in base]
    for dx, dy, s in lobes:
        cv.ellipse(cx + dx * r, cy + dy * r, r * s + 4, r * s * 0.88 + 4, INK)
    for dx, dy, s in lobes:
        cv.ellipse(cx + dx * r, cy + dy * r - 3, r * s, r * s * 0.88, FLUFF)
    cv.ring(cx - r * 0.25, cy + r * 0.22, r * 0.34, r * 0.2, 5, FLUFF_SH,
            0.15 * math.pi, 0.85 * math.pi)
    cv.ring(cx + r * 0.38, cy - r * 0.18, r * 0.26, r * 0.16, 5, FLUFF_SH,
            0.1 * math.pi, 0.8 * math.pi)


def draw():
    cv = Canvas()
    # room
    cv.rect(0, 0, 1024, 768, WALL)
    for x in range(0, 1024, 128):
        cv.rect(x, 0, x + 34, 768, WALL_SH)
    cv.rect(0, 742, 1024, 772, (255, 248, 230))
    cv.rect(0, 772, 1024, 1024, FLOOR)
    for y in (828, 892, 956):
        cv.line([(0, y), (1024, y)], 5, FLOOR_D)
    for x, y in ((140, 800), (420, 862), (760, 800), (250, 928), (640, 928)):
        cv.line([(x, y), (x, y + 58)], 5, FLOOR_D)
    cv.ellipse(512, 938, 472, 92, RUG_D)
    cv.ellipse(512, 930, 452, 84, RUG)
    cv.ring(512, 930, 392, 64, 6, (238, 190, 140))

    # crooked picture, knocked askew by the blast (upper left)
    pic = [(66, 96), (292, 66), (316, 248), (92, 282)]
    cv.shape(pic, (140, 92, 52), INK, 8)
    inner = [(88, 112), (276, 86), (296, 232), (110, 260)]
    cv.shape(inner, (168, 216, 228), None)
    cv.ellipse(238, 128, 26, 26, (250, 205, 84))
    cv.poly([(96, 254), (170, 168), (226, 254)], (92, 158, 110))
    cv.poly([(180, 250), (246, 182), (292, 236)], (70, 138, 96))

    # ---- sofa ------------------------------------------------------------
    cv.ellipse(512, 852, 470, 46, FLOOR_D)          # ground shadow
    cv.rrect(96, 332, 928, 672, 64, SOFA_D)         # backrest shell
    cv.rrect(118, 368, 500, 648, 48, SOFA)          # left back cushion
    cv.rrect(524, 368, 906, 648, 48, SOFA)          # right back cushion
    for cx, cy in ((220, 460), (308, 460), (396, 460),
                   (220, 556), (308, 556), (396, 556)):
        cv.ellipse(cx, cy, 11, 11, SOFA_D)
        cv.ellipse(cx - 3, cy - 3, 4, 4, SOFA_L)
    cv.line([(142, 396), (142, 620)], 6, SOFA_L)
    # seat cushions + base
    cv.rrect(150, 622, 512, 776, 40, SOFA_L)
    cv.rrect(512, 622, 874, 776, 40, SOFA)
    cv.rrect(120, 748, 904, 842, 34, SOFA_D)
    # arms
    cv.rrect(58, 516, 218, 838, 58, SOFA)
    cv.rrect(806, 516, 966, 838, 58, SOFA)
    cv.ellipse(138, 544, 72, 34, SOFA_L)
    cv.ellipse(886, 544, 72, 34, SOFA_L)
    cv.line(curve(((86, 580), (80, 700), (86, 800), (104, 832))), 6, SOFA_D)
    cv.line(curve(((938, 580), (944, 700), (938, 800), (920, 832))), 6, SOFA_D)
    cv.line([(176, 656), (500, 656)], 6, SOFA_D)
    for x in (168, 856):
        cv.rect(x - 13, 838, x + 13, 884, (110, 72, 44))
    # intact throw pillow tucked on the left seat, clear of the wreck
    cv.shape([(206, 596), (316, 580), (332, 696), (220, 712)], RED, INK, 7)
    cv.shape([(238, 622), (292, 614), (300, 670), (246, 680)], CREAM, None)

    # ---- the exploded right cushion --------------------------------------
    hole = []
    for i in range(18):
        a = i / 18 * 2 * math.pi
        r = 140 if i % 2 == 0 else 100
        hole.append((758 + r * 1.05 * math.cos(a), 492 + r * 0.95 * math.sin(a)))
    cv.shape(hole, HOLE, INK, 8)
    # torn fabric flaps curling out of the hole
    for pts in ([(668, 408), (588, 336), (690, 368)],
                [(842, 396), (926, 326), (880, 434)],
                [(856, 584), (946, 630), (826, 650)],
                [(656, 580), (574, 640), (688, 642)]):
        cv.shape(pts, SOFA_L, INK, 7)
    # a sprung coil poking out
    coil = [(758 + 26 * math.sin(t * 5.2), 448 + t * 100) for t in
            [i / 40 for i in range(41)]]
    cv.line(coil, 8, (120, 132, 140))
    # stuffing bursting out of the hole
    puff(cv, 716, 452, 54, 1)
    puff(cv, 806, 470, 58, 2)
    puff(cv, 758, 548, 62, 3)
    puff(cv, 650, 566, 48, 4)
    puff(cv, 868, 560, 50, 5)
    puff(cv, 770, 378, 46, 6)
    # redraw the dark rip over the stuffing so the tear reads first
    rip = []
    for i in range(16):
        a = i / 16 * 2 * math.pi
        r = 86 if i % 2 == 0 else 58
        rip.append((758 + r * 1.05 * math.cos(a), 492 + r * 0.95 * math.sin(a)))
    cv.shape(rip, HOLE, INK, 8)
    cv.line(coil, 8, (150, 164, 172))
    puff(cv, 706, 530, 34, 2)
    puff(cv, 812, 448, 32, 5)
    # stuffing strands trailing from the rip to the seat
    for pts in ([(716, 556), (692, 612), (706, 664)],
                [(800, 556), (826, 614), (812, 668)]):
        cv.line(curve((pts[0], pts[1], pts[1], pts[2])), 20, INK)
        cv.line(curve((pts[0], pts[1], pts[1], pts[2])), 12, FLUFF)
    cv.shape([(668, 408), (588, 336), (690, 368)], SOFA_L, INK, 7)
    cv.shape([(842, 396), (926, 326), (880, 434)], SOFA_L, INK, 7)
    # torn seat cushion: dark gash + stuffing spilling down the sofa front
    gash = [(676, 656), (724, 632), (762, 662), (806, 636), (848, 668),
            (820, 706), (760, 692), (706, 712), (680, 690)]
    cv.shape(gash, HOLE, INK, 7)
    puff(cv, 764, 678, 58)
    puff(cv, 800, 752, 52)
    puff(cv, 838, 824, 48)
    # blast lines + flying fluff with trails
    for a in (-2.6, -2.1, -1.55, -1.0, -0.45, 0.15, 0.7):
        x0 = 758 + 168 * math.cos(a)
        y0 = 492 + 156 * math.sin(a)
        cv.line([(x0, y0), (x0 + 44 * math.cos(a), y0 + 44 * math.sin(a))],
                9, INK)
    for cx, cy, r in ((918, 330, 40), (596, 300, 34), (952, 470, 34),
                      (560, 668, 36), (952, 632, 34)):
        cv.line([(cx - r - 34, cy + 16), (cx - r + 4, cy + 4)], 6, FLUFF_SH)
        puff(cv, cx, cy, r)

    # ---- the dog ----------------------------------------------------------
    # tail, wagging hard (right side, behind body)
    tail = curve(((640, 830), (764, 812), (858, 772), (892, 700)),
                 ((892, 700), (916, 762), (900, 838), (830, 884)),
                 ((830, 884), (756, 916), (680, 900), (640, 866)),
                 ((640, 866), (628, 850), (632, 838), (640, 830)))
    cv.shape(tail, GOLD, INK, 8)
    for pts in ([(700, 852), (796, 826), (862, 762)],
                [(706, 878), (806, 862), (874, 806)]):
        cv.line(curve((pts[0], pts[1], pts[1], pts[2])), 7, GOLD_D)
    for r in (46, 74):
        cv.ring(896, 700, r, r * 0.8, 8, INK, -0.7, 0.55)

    # haunches + torso
    body = curve(((408, 548), (344, 640), (322, 780), (344, 884)),
                 ((344, 884), (420, 922), (604, 922), (680, 884)),
                 ((680, 884), (702, 780), (680, 640), (616, 548)),
                 ((616, 548), (556, 512), (468, 512), (408, 548)))
    cv.shape(body, GOLD, INK, 8)
    cv.ellipse(384, 812, 86, 104, GOLD_D)           # haunch shading
    cv.ellipse(640, 812, 86, 104, GOLD_D)
    cv.ellipse(512, 706, 104, 162, CREAM)           # proud chest
    cv.ring(512, 706, 104, 162, 6, GOLD_D, 0.15 * math.pi, 0.85 * math.pi)
    # hind paws peeking out at the sides
    for cx in (352, 672):
        cv.blob(cx, 906, 62, 34, GOLD, INK, 7)
        for dx in (-24, 0, 24):
            cv.line([(cx + dx, 884), (cx + dx, 906)], 6, INK)
    # planted front leg (left)
    leg = curve(((432, 664), (420, 760), (418, 840), (424, 898)),
                ((424, 898), (448, 910), (472, 910), (488, 898)),
                ((488, 898), (490, 800), (486, 724), (480, 664)),
                ((480, 664), (464, 650), (446, 650), (432, 664)))
    cv.poly(leg, GOLD)
    cv.line(curve(((432, 664), (420, 760), (418, 840), (424, 898))), 7, INK)
    cv.line(curve(((488, 898), (490, 800), (486, 724), (480, 664))), 7, INK)
    cv.blob(455, 908, 52, 30, CREAM, INK, 7)
    for dx in (-20, 2, 24):
        cv.line([(455 + dx, 890), (455 + dx, 910)], 6, INK)

    # raised front paw: the universal "wasn't me" wave (right)
    arm = curve(((418, 612), (334, 596), (276, 540), (258, 452)))
    cv.line(arm, 68, INK)
    cv.line(arm, 50, GOLD)
    cv.blob(252, 420, 52, 62, GOLD, INK, 7)         # raised paw
    cv.ellipse(252, 438, 30, 34, CREAM)             # paw pad
    for dx, dy in ((-34, -34), (0, -46), (34, -34)):
        cv.blob(252 + dx, 420 + dy, 15, 19, GOLD, INK, 6)
    for r in (84, 116):                             # wave motion arcs
        cv.ring(252, 420, r, r, 8, INK, -2.95, -1.85)
    puff(cv, 302, 488, 30)                          # fluff stuck to the paw

    # collar + tag
    cv.shape([(420, 528), (604, 528), (592, 578), (432, 578)], RED, INK, 7)
    cv.blob(512, 592, 24, 24, (250, 205, 84), INK, 6)
    cv.ellipse(512, 592, 8, 8, GOLD_D)

    # ears (behind head)
    ear_l = curve(((392, 282), (318, 320), (300, 452), (338, 548)),
                  ((338, 548), (372, 588), (424, 566), (430, 500)),
                  ((430, 500), (436, 392), (428, 316), (392, 282)))
    cv.shape(ear_l, EAR, INK, 8)
    ear_r = curve(((632, 282), (700, 316), (720, 438), (690, 532)),
                  ((690, 532), (660, 572), (608, 552), (600, 492)),
                  ((600, 492), (594, 390), (600, 316), (632, 282)))
    cv.shape(ear_r, EAR, INK, 8)
    cv.line(curve(((362, 360), (344, 440), (356, 520), (388, 548))), 7, GOLD_D)
    cv.line(curve(((662, 360), (678, 436), (668, 512), (640, 540))), 7, GOLD_D)

    # head, chin up
    cv.blob(512, 392, 168, 156, GOLD, INK, 8)
    cv.ellipse(420, 470, 58, 44, GOLD_D)            # cheek shading
    cv.ellipse(604, 470, 58, 44, GOLD_D)
    cv.ellipse(398, 452, 30, 20, PINK)              # blush
    cv.ellipse(626, 452, 30, 20, PINK)
    # muzzle
    cv.blob(512, 472, 98, 70, CREAM, INK, 7)
    cv.blob(512, 436, 40, 28, INK, None)
    cv.ellipse(498, 426, 13, 8, (255, 255, 255))
    cv.line([(512, 462), (512, 484)], 7, INK)
    # smug, lopsided, absolutely-innocent smile
    cv.line(curve(((448, 492), (486, 518), (548, 520), (584, 488))), 9, INK)
    cv.line([(584, 488), (596, 476)], 9, INK)
    # side-eye: pupils slid hard away from the wreckage
    for cx in (444, 580):
        cv.blob(cx, 378, 36, 42, FLUFF, INK, 7)
        cv.ellipse(cx - 16, 372, 15, 19, INK)
        cv.ellipse(cx - 21, 364, 6, 7, FLUFF)
    # brows raised to the ceiling
    cv.line(curve(((402, 316), (432, 292), (474, 290), (492, 308))), 11, INK)
    cv.line(curve(((534, 308), (552, 290), (594, 292), (624, 316))), 11, INK)
    # forehead wrinkles of pure innocence
    cv.line(curve(((468, 282), (492, 268), (532, 268), (556, 282))), 6, GOLD_D)

    puff(cv, 614, 508, 24, 3)  # a guilty tuft at the corner of the smile
    # evidence: a fluff wig + a tuft on the ear
    puff(cv, 512, 232, 62)
    puff(cv, 356, 300, 34)

    # ---- fluff everywhere on the floor ------------------------------------
    for cx, cy, r in ((120, 884, 58), (226, 946, 50), (806, 946, 54),
                      (918, 876, 60), (512, 966, 48), (322, 972, 40),
                      (706, 972, 42), (88, 782, 36), (944, 780, 38),
                      (168, 968, 38), (880, 962, 40)):
        puff(cv, cx, cy, r, int(cx + cy) % 7)
    # torn fabric scraps among the fluff
    for pts in ([(196, 852), (262, 838), (240, 884)],
                [(780, 856), (848, 842), (822, 890)],
                [(438, 950), (492, 938), (472, 978)]):
        cv.shape(pts, SOFA_L, INK, 6)

    # ---- speech bubble -----------------------------------------------------
    cv.shape([(648, 196), (606, 300), (700, 214)], FLUFF, INK, 7)
    cv.blob(764, 126, 242, 104, FLUFF, INK, 8)
    text(cv, "I SAW", 764, 92, 54, width=8)
    text(cv, "NOTHING.", 764, 162, 54, width=8)
    return cv


def png_bytes(rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(png_bytes(draw().downsample()))
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(png_bytes(draw().downsample()))


if __name__ == "__main__":
    main()
