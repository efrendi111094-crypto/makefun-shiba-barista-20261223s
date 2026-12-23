#!/usr/bin/env python3
"""A focused Shiba Inu barista pouring latte art, against the clock.
Deterministic, stdlib only, no assets, no fonts, no randomness.
Renders a 1024x1024 PNG to /output/entry.png (or $1 if given)."""
import math, os, struct, sys, zlib

S = 2
W = 1024
N = W * S

def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))

def shade(c, f):
    return tuple(max(0, min(255, round(v * f))) for v in c)

class Canvas:
    def __init__(self):
        self.buf = bytearray(N * N * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0); x1 = min(N - 1, x1)
        if x1 < x0:
            return
        i = (y * N + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0); x1 = min(N - 1, x1)
        for x in range(x0, x1 + 1):
            i = (y * N + x) * 3
            for k in range(3):
                self.buf[i + k] = round(self.buf[i + k] * (1 - alpha) + col[k] * alpha)

    def rect(self, x, y, w, h, col):
        for yy in range(round(y * S), round((y + h) * S)):
            self.span(yy, round(x * S), round((x + w) * S) - 1, col)

    def grad(self, x, y, w, h, top, bottom):
        rows = max(1, round(h * S))
        for r in range(rows):
            self.span(round(y * S) + r, round(x * S),
                      round((x + w) * S) - 1, mix(top, bottom, r / rows))

    def poly(self, pts, col, alpha=1.0):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(max(0, int(min(ys))), min(N - 1, int(max(ys)) + 1)):
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self.span(yy, round(xs[i]), round(xs[i + 1]), col)
                else:
                    self.blend_span(yy, round(xs[i]), round(xs[i + 1]), col, alpha)

    def ell(self, cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(56):
            a = 2 * math.pi * i / 56
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, col, alpha)

    def circ(self, cx, cy, r, col, alpha=1.0):
        self.ell(cx, cy, r, r, col, 0.0, alpha)

    def ring(self, cx, cy, r, wdt, col, a0=0.0, a1=2 * math.pi):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circ(cx + r * math.cos(a), cy + r * math.sin(a), wdt / 2, col)

    def line(self, x1, y1, x2, y2, wdt, col):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circ(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, col)

    def curve(self, pts, wdt, col):
        p = [pts[0]] + list(pts) + [pts[-1]]
        for i in range(len(p) - 3):
            for j in range(24):
                t = j / 24; t2, t3 = t * t, t * t * t
                xy = []
                for k in range(2):
                    xy.append(0.5 * ((2 * p[i + 1][k]) +
                              (-p[i][k] + p[i + 2][k]) * t +
                              (2 * p[i][k] - 5 * p[i + 1][k] + 4 * p[i + 2][k] - p[i + 3][k]) * t2 +
                              (-p[i][k] + 3 * p[i + 1][k] - 3 * p[i + 2][k] + p[i + 3][k]) * t3))
                self.circ(xy[0], xy[1], wdt / 2, col)

    def rrect(self, x, y, w, h, r, col):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(9):
                a = math.radians(a0 + 90 * i / 8)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, col)

    def tri(self, a, b, c, col):
        self.poly([a, b, c], col)

    def star(self, cx, cy, r, col, rot=-math.pi / 2):
        pts = []
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = rot + math.pi * i / 5
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.poly(pts, col)

    def heart(self, cx, cy, s, col):
        pts = []
        for i in range(41):
            t = 2 * math.pi * i / 40
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t) -
                 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * s, cy - y * s))
        self.poly(pts, col)

    def leaf(self, cx, cy, ln, wd, ang, col):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((cx + math.cos(ang) * ln * (t - 0.5) -
                        math.sin(ang) * wd * math.sin(math.pi * t),
                        cy + math.sin(ang) * ln * (t - 0.5) +
                        math.cos(ang) * wd * math.sin(math.pi * t)))
        for i in range(24, -1, -1):
            t = i / 24
            pts.append((cx + math.cos(ang) * ln * (t - 0.5) +
                        math.sin(ang) * wd * math.sin(math.pi * t),
                        cy + math.sin(ang) * ln * (t - 0.5) -
                        math.cos(ang) * wd * math.sin(math.pi * t)))
        self.poly(pts, col)

    def save(self, path):
        raw = bytearray()
        src = self.buf
        for y in range(W):
            raw.append(0)
            r0 = (2 * y) * N * 3; r1 = r0 + N * 3
            for x in range(W):
                i = r0 + 6 * x; j = r1 + 6 * x
                raw += bytes(((src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2,
                              (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2,
                              (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2))
        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
               chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)

# Palette: warm café cream, teal accents, espresso browns.
WALL   = (246, 230, 204); WALL_D = (234, 212, 178)
TEAL   = (44, 110, 116);  TEAL_D = (32, 86, 92)
CREAM  = (252, 246, 234); INK    = (54, 40, 34)
WOOD   = (150, 102, 64);  WOOD_D = (116, 76, 46)
FUR    = (226, 142, 70);  FUR_D  = (192, 108, 48); FUR_L = (250, 234, 210)
PINK   = (244, 156, 150)
COFFEE = (122, 76, 44);   CREMA  = (206, 156, 102); MILK = (255, 250, 240)
STEEL  = (188, 196, 204); STEEL_D = (140, 150, 160)
RED    = (196, 64, 56);   GOLD   = (250, 200, 80);  GREEN = (76, 150, 92)

def bean(c, x, y, s, ang):
    c.ell(x, y, 13 * s, 17 * s, (110, 66, 38), ang)
    c.curve([(x - 8 * s * math.sin(ang), y - 13 * s * math.cos(ang)),
             (x + 4 * s, y), (x + 8 * s * math.sin(ang), y + 13 * s * math.cos(ang))],
            4 * s, (74, 42, 24))

def mini_cup(c, x, y, s, col):
    c.poly([(x - 24 * s, y), (x + 24 * s, y), (x + 18 * s, y + 34 * s),
            (x - 18 * s, y + 34 * s)], col)
    c.ell(x, y, 24 * s, 7 * s, COFFEE)
    c.ell(x, y, 15 * s, 4.5 * s, CREMA)
    c.ring(x + 28 * s, y + 16 * s, 11 * s, 6 * s, col, -1.2, 1.2)

def room(c):
    c.grad(0, 0, W, 760, WALL, WALL_D)
    # Subway tiles on the lower wall.
    for row, yy in enumerate(range(470, 760, 46)):
        off = 58 if row % 2 else 0
        for xx in range(-58 + off, 1024, 116):
            c.rrect(xx + 3, yy + 3, 110, 40, 6, mix(WALL, TEAL, 0.16))
    # Pendant lamps with warm glow.
    for x in (196, 512, 828):
        c.line(x, 0, x, 84, 6, INK)
        c.circ(x, 140, 86, GOLD, 0.16)
        c.poly([(x - 56, 140), (x + 56, 140), (x + 24, 84), (x - 24, 84)], TEAL)
        c.ell(x, 142, 56, 12, TEAL_D)
        c.circ(x, 148, 17, (255, 224, 140))
    # Menu board with picture-menu icons (no lettering needed).
    c.rrect(42, 108, 268, 300, 14, WOOD_D)
    c.rrect(58, 124, 236, 268, 10, (52, 62, 60))
    for i, yy in enumerate((176, 252, 328)):
        mini_cup(c, 116, yy - 22, 1.05, CREAM)
        for j in range(3):                                    # chalk lines
            c.rrect(168, yy - 26 + j * 20, 96 - j * 22, 9, 4, (226, 232, 224))
        c.heart(116, yy - 18, 0.62, MILK) if i == 0 else None
        if i == 1:
            c.star(116, yy - 18, 11, MILK)
        if i == 2:
            bean(c, 116, yy - 18, 0.8, 0.4)
    c.star(268, 150, 15, GOLD)
    # Shelf of cups and jars, top right.
    c.rect(716, 238, 272, 14, WOOD)
    c.rect(716, 252, 272, 6, WOOD_D)
    for i, col in enumerate((RED, TEAL, GOLD, GREEN)):
        mini_cup(c, 752 + i * 62, 196, 0.95, col)
    c.rect(716, 356, 272, 14, WOOD)
    for i, col in enumerate(((150, 96, 58), (196, 132, 66), (110, 66, 38))):
        x = 740 + i * 84
        c.rrect(x, 286, 62, 70, 9, (228, 238, 240))
        c.rrect(x + 6, 306, 50, 44, 7, col)
        c.rrect(x + 4, 274, 54, 15, 6, TEAL)
        bean(c, x + 31, 328, 0.85, 0.4)
    # Sprint timer on the wall, seconds hand flying.
    c.circ(640, 168, 58, RED)
    c.circ(640, 168, 49, CREAM)
    for i in range(12):
        a = 2 * math.pi * i / 12
        c.line(640 + 38 * math.cos(a), 168 + 38 * math.sin(a),
               640 + 45 * math.cos(a), 168 + 45 * math.sin(a), 5, INK)
    c.line(640, 168, 640, 134, 7, INK)
    c.line(640, 168, 668, 150, 5, RED)
    c.circ(640, 168, 7, INK)
    for a in (-2.6, -2.2, -1.8):                              # motion arcs
        c.ring(640, 168, 70, 6, RED, a, a + 0.28)
    # Bunting across the top.
    for i in range(13):
        x = 24 + i * 80
        y = 44 + 30 * math.sin(math.pi * i / 12)
        col = (RED, GOLD, TEAL, GREEN)[i % 4]
        c.tri((x, y), (x + 46, y + 4), (x + 23, y + 48), col)
    c.curve([(0, 40), (256, 78), (512, 84), (768, 78), (1024, 40)], 4, INK)

def espresso_machine(c):
    """The machine, right side: group head, portafilter, steam wand."""
    c.rrect(762, 452, 238, 238, 18, STEEL)
    c.rrect(762, 452, 238, 44, 18, STEEL_D)
    c.rrect(782, 516, 198, 92, 12, shade(STEEL, 1.08))
    for i in range(3):                                        # gauges + lights
        x = 806 + i * 62
        c.circ(x, 474, 17, CREAM)
        c.line(x, 474, x + 10, 464, 4, RED)
        c.circ(x, 474, 3.5, INK)
    for i, col in enumerate((RED, GOLD, GREEN)):
        c.circ(946, 462 + i * 0, 1, col)
        c.circ(796 + i * 30, 632, 8, col)
    c.rrect(826, 540, 66, 30, 8, STEEL_D)                     # group head
    c.line(884, 562, 956, 596, 17, WOOD_D)                    # portafilter handle
    c.circ(960, 598, 13, INK)
    c.line(848, 570, 848, 606, 7, COFFEE)                     # espresso stream
    mini_cup(c, 848, 608, 0.9, RED)
    c.curve([(778, 560), (748, 620), (756, 678)], 10, STEEL_D)  # steam wand
    c.circ(756, 686, 9, STEEL_D)
    for x, y, r in ((742, 716, 12), (766, 738, 16), (736, 752, 10)):
        c.circ(x, y, r, (255, 255, 255), 0.75)                # steam puffs
    c.rrect(782, 652, 198, 18, 7, STEEL_D)                    # drip tray
    for x in range(796, 972, 24):
        c.line(x, 654, x, 668, 4, shade(STEEL_D, 0.75))
    for i in range(3):                                        # cups warming on top
        mini_cup(c, 806 + i * 66, 418, 0.85, (TEAL, GOLD, RED)[i])

def counter(c):
    c.ell(512, 986, 520, 32, (0, 0, 0), 0, 0.18)
    c.rrect(0, 724, W, 300, 0, WOOD)
    c.rrect(0, 700, W, 40, 10, shade(WOOD, 1.2))              # counter top
    for x in range(36, 1000, 128):                            # front panels
        c.rrect(x, 772, 104, 196, 10, shade(WOOD, 0.9))
        c.rrect(x + 10, 784, 84, 172, 8, shade(WOOD, 0.96))
    # Queue of takeaway cups waiting: the sprint is real.
    for i in range(5):
        x = 84 + i * 74
        c.poly([(x - 27, 612), (x + 27, 612), (x + 21, 700), (x - 21, 700)],
               CREAM)
        c.rrect(x - 29, 596, 58, 19, 8, TEAL if i % 2 else RED)
        c.rrect(x - 24, 640, 48, 34, 6, (216, 178, 138))      # sleeve
        bean(c, x, 657, 0.8, 0.3)
    # Croissants under a glass dome, left foreground.
    c.ell(150, 850, 112, 18, STEEL)
    for dx, dy in ((-54, 2), (0, -20), (54, 2)):
        for k in range(5):
            t = k / 4
            c.ell(150 + dx + (t - 0.5) * 84, 824 + dy + 18 * abs(t - 0.5),
                  21 - 9 * abs(t - 0.5) * 2, 19 - 8 * abs(t - 0.5) * 2,
                  (222, 158, 82) if k % 2 else (192, 124, 56), (t - 0.5) * 0.9)
    c.ell(150, 806, 118, 66, (210, 232, 238), 0, 0.30)        # dome glass
    c.ring(150, 850, 118, 7, STEEL, math.pi, 2 * math.pi)
    c.circ(150, 736, 13, STEEL_D)
    # Scattered beans + a spoon on the counter.
    for x, y, a in ((452, 930, 0.4), (492, 952, -0.5), (420, 962, 0.9),
                    (880, 936, 0.2), (922, 958, -0.7), (848, 962, 0.6)):
        bean(c, x, y, 1.0, a)
    c.ell(560, 946, 30, 13, STEEL, 0.4)
    c.line(584, 958, 640, 982, 9, STEEL)

def shiba(c):
    """The barista: cap, apron, bow tie, total concentration.
    One paw pours, the other steadies; tongue out, ears forward."""
    cx = 396
    # Curled tail wagging behind, motion lines included.
    c.ring(cx - 158, 566, 46, 38, FUR, math.pi * 0.55, math.pi * 1.95)
    c.circ(cx - 188, 528, 24, FUR_L)
    for a in (2.4, 2.75, 3.1):
        c.ring(cx - 168, 560, 92, 7, FUR_D, a, a + 0.3)
    # Body behind the counter in a teal apron.
    c.ell(cx, 580, 138, 168, FUR)
    c.ell(cx, 612, 92, 128, FUR_L)
    c.poly([(cx - 92, 506), (cx + 92, 506), (cx + 112, 724), (cx - 112, 724)],
           TEAL)
    c.poly([(cx - 92, 506), (cx + 92, 506), (cx + 96, 556), (cx - 96, 556)],
           TEAL_D)
    c.line(cx - 92, 506, cx - 44, 438, 14, TEAL)              # straps
    c.line(cx + 92, 506, cx + 44, 438, 14, TEAL)
    c.rrect(cx - 48, 624, 96, 72, 10, TEAL_D)                 # pocket
    bean(c, cx, 660, 1.15, 0.35)
    c.line(cx - 30, 724, cx + 30, 724, 8, GOLD)               # apron trim
    # Left paw resting on the counter, steady as a rock.
    c.curve([(cx - 116, 560), (cx - 176, 632), (cx - 168, 696)], 50, FUR)
    c.ell(cx - 166, 704, 38, 22, FUR_L)
    for tx in (-15, 0, 15):
        c.line(cx - 166 + tx, 692, cx - 166 + tx, 708, 4, FUR_D)
    # Right arm reaching out with the milk pitcher.
    c.curve([(cx + 112, 548), (cx + 188, 540), (cx + 232, 578)], 50, FUR)
    c.ell(cx + 238, 586, 34, 28, FUR_L)
    # Head: pointy ears, cream cheeks, classic shiba markings.
    hy = 356
    c.tri((cx - 112, hy - 60), (cx - 100, hy - 188), (cx - 24, hy - 104), FUR)
    c.tri((cx + 112, hy - 60), (cx + 100, hy - 188), (cx + 24, hy - 104), FUR)
    c.tri((cx - 96, hy - 82), (cx - 90, hy - 156), (cx - 48, hy - 104), PINK)
    c.tri((cx + 96, hy - 82), (cx + 90, hy - 156), (cx + 48, hy - 104), PINK)
    c.ell(cx, hy, 134, 118, FUR)
    c.ell(cx - 66, hy + 44, 58, 52, FUR_L)                    # cream cheeks
    c.ell(cx + 66, hy + 44, 58, 52, FUR_L)
    c.ell(cx, hy + 62, 66, 50, FUR_L)                         # muzzle
    c.ell(cx - 58, hy - 52, 26, 15, FUR_L)                    # eyebrow spots
    c.ell(cx + 58, hy - 52, 26, 15, FUR_L)
    # Eyes locked on the pour: pupils down-right, brows low.
    for sx in (-1, 1):
        c.ell(cx + sx * 56, hy - 14, 25, 29, CREAM)
        c.circ(cx + sx * 56 + 10, hy - 2, 13, INK)
        c.circ(cx + sx * 56 + 15, hy - 8, 4.5, CREAM)
        c.curve([(cx + sx * 28, hy - 52), (cx + sx * 58, hy - 60),
                 (cx + sx * 86, hy - 46)], 9, FUR_D)          # focused brows
    c.ell(cx + 8, hy + 36, 30, 21, INK)                       # nose
    c.ell(cx - 2, hy + 29, 10, 6, shade(INK, 2.1))
    c.curve([(cx + 8, hy + 56), (cx + 2, hy + 72), (cx - 20, hy + 74)], 6, INK)
    c.curve([(cx + 8, hy + 56), (cx + 16, hy + 74), (cx + 40, hy + 70)], 6, INK)
    c.ell(cx + 44, hy + 80, 16, 22, PINK, 0.3)                # tongue tip of focus
    c.ell(cx - 98, hy + 34, 24, 13, PINK, 0, 0.55)            # blush
    c.ell(cx + 102, hy + 30, 22, 12, PINK, 0, 0.45)
    # Barista cap worn at a jaunty angle + bow tie.
    c.poly([(cx - 104, hy - 96), (cx + 96, hy - 118), (cx + 84, hy - 158),
            (cx - 60, hy - 168), (cx - 108, hy - 132)], TEAL)
    c.poly([(cx - 104, hy - 96), (cx + 96, hy - 118), (cx + 92, hy - 96),
            (cx - 100, hy - 76)], TEAL_D)
    c.ell(cx + 118, hy - 104, 44, 13, TEAL_D, -0.18)          # cap brim
    bean(c, cx - 6, hy - 132, 0.95, 0.3)
    c.tri((cx - 8, hy + 112), (cx - 58, hy + 92), (cx - 54, hy + 134), RED)
    c.tri((cx + 8, hy + 112), (cx + 58, hy + 92), (cx + 54, hy + 134), RED)
    c.circ(cx, hy + 112, 14, shade(RED, 0.82))
    # One sweat drop: the queue is watching.
    c.poly([(cx + 158, hy - 74), (cx + 171, hy - 42), (cx + 145, hy - 42)],
           (140, 200, 240))
    c.circ(cx + 158, hy - 42, 13, (140, 200, 240))

def big_cup_and_pour(c):
    """Foreground ceramic cup, rosetta latte art, milk stream mid-pour."""
    x, y = 686, 806
    c.ell(x, y + 118, 196, 30, (0, 0, 0), 0, 0.18)
    c.ell(x, y + 108, 188, 34, shade(CREAM, 0.94))            # saucer
    c.ell(x, y + 102, 150, 26, CREAM)
    # Cup body, teal ceramic with a cream band.
    c.poly([(x - 158, y - 58), (x + 158, y - 58), (x + 128, y + 92),
            (x - 128, y + 92)], TEAL)
    c.poly([(x - 158, y - 58), (x - 108, y - 58), (x - 92, y + 92),
            (x - 128, y + 92)], shade(TEAL, 1.14))            # highlight side
    c.poly([(x - 146, y + 18), (x + 146, y + 18), (x + 140, y + 52),
            (x - 140, y + 52)], CREAM)                        # band
    bean(c, x, y + 35, 1.0, 0.3)
    c.ring(x + 176, y + 8, 52, 26, TEAL, -1.25, 1.25)         # handle
    c.ring(x + 176, y + 8, 52, 12, shade(TEAL, 1.15), -1.25, 1.25)
    # Coffee surface with a rosetta: stem, leaves, heart on top.
    c.ell(x, y - 58, 158, 46, CREAM)                          # rim
    c.ell(x, y - 58, 144, 40, COFFEE)
    c.ell(x, y - 60, 128, 34, CREMA)
    c.ell(x, y - 60, 112, 29, COFFEE)
    for i in range(6):                                        # rosetta leaves
        t = i / 5
        ly = y - 34 - t * 42
        spread = 58 * math.sin(math.pi * (0.25 + 0.65 * t))
        for sx in (-1, 1):
            c.leaf(x + sx * spread * 0.62, ly, spread, 7,
                   sx * 0.30 if sx > 0 else math.pi - 0.30, MILK)
    c.line(x, y - 30, x, y - 80, 7, MILK)                     # stem
    c.heart(x, y - 84, 0.85, MILK)
    # Steam curls rising off the cup.
    for dx in (-84, 88):
        c.curve([(x + dx, y - 108), (x + dx - 16, y - 146),
                 (x + dx + 10, y - 182), (x + dx - 6, y - 214)], 7,
                (255, 255, 255))
    # Milk pitcher tilted in the paw, stream arcing into the cup.
    px, py = 634, 586
    c.poly([(px - 52, py - 44), (px + 58, py - 66), (px + 74, py + 34),
            (px - 30, py + 62)], STEEL)
    c.poly([(px - 52, py - 44), (px - 12, py - 54), (px + 2, py + 56),
            (px - 30, py + 62)], shade(STEEL, 1.1))
    c.ell(px + 4, py - 56, 56, 15, STEEL_D, -0.18)            # pitcher mouth
    c.ell(px + 4, py - 56, 44, 10, MILK, -0.18)
    c.tri((px + 56, py - 62), (px + 96, py - 34), (px + 62, py - 18), STEEL)
    c.ring(px - 56, py + 2, 34, 13, STEEL_D, math.pi * 0.55, math.pi * 1.5)
    c.curve([(px + 92, py - 36), (px + 104, py + 40), (x + 6, y - 96),
             (x, y - 66)], 11, MILK)                          # the pour
    c.curve([(px + 92, py - 36), (px + 100, py + 30), (x + 2, y - 92)], 5,
            shade(MILK, 0.94))
    c.ell(x, y - 62, 26, 8, MILK)                             # splash pool
    for dx, dy in ((-34, -76), (36, -80), (-18, -92)):
        c.circ(x + dx, y + dy, 5, MILK)
    # Sparkles of a pour going perfectly.
    for sx, sy, r in ((x - 196, y - 160, 15), (x + 208, y - 196, 12),
                      (px - 92, py - 84, 11)):
        c.star(sx, sy, r, GOLD)

def main():
    c = Canvas()
    room(c)
    espresso_machine(c)
    shiba(c)
    counter(c)
    big_cup_and_pour(c)
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    print("wrote", out, c.save(out), "bytes")

if __name__ == "__main__":
    main()
