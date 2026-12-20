#!/usr/bin/env python3
"""Wordless comedy image: a proud guard dog holds a towel snack-slide
from the kitchen counter while a tiny raccoon surfs down it on a cookie.

Pure standard library. Draws at 2x and box-downsamples for anti-aliasing,
then writes a deterministic 1024x1024 PNG to /output/entry.png
(or to a path given as argv[1], for local testing).
"""
import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024
INK = (74, 44, 32)         # warm dark-brown outline


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w * S, h * S
        self.rows = [bytearray(bytes(bg) * self.w) for _ in range(self.h)]

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * S), int(y1 * S)):
            self._span(y, int(x0 * S), int(x1 * S) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(y, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(xs[i]), int(xs[i + 1]), color)

    def line(self, p1, p2, width, color):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(dist / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p1[0] + (p2[0] - p1[0]) * t,
                        p1[1] + (p2[1] - p1[1]) * t, width / 2, color)

    def path(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color)

    def outline_poly(self, pts, width, color=INK):
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.line(a, b, width, color)

    def shape(self, pts, color, width=7):
        self.poly(pts, color)
        if width:
            self.outline_poly(pts, width)

    def blob(self, cx, cy, rx, ry, color, width=7):
        if width:
            self.ellipse(cx, cy, rx + width / 2, ry + width / 2, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def rot_ellipse_pts(self, cx, cy, rx, ry, deg, n=40):
        a = math.radians(deg)
        return [(cx + rx * math.cos(t) * math.cos(a) - ry * math.sin(t) * math.sin(a),
                 cy + rx * math.cos(t) * math.sin(a) + ry * math.sin(t) * math.cos(a))
                for t in [2 * math.pi * i / n for i in range(n)]]

    def rot_blob(self, cx, cy, rx, ry, deg, color, width=7):
        self.shape(self.rot_ellipse_pts(cx, cy, rx, ry, deg), color, width)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color=INK):
        pts = [(cx + rx * math.cos(math.radians(a)),
                cy + ry * math.sin(math.radians(a)))
               for a in range(int(a0), int(a1) + 1, 4)]
        self.path(pts, width, color)

    def downsample(self):
        out = []
        for y in range(H):
            r0, r1 = self.rows[2 * y], self.rows[2 * y + 1]
            row = bytearray(W * 3)
            for x in range(W):
                i, j = x * 6, x * 3
                row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) // 4
                row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) // 4
                row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) // 4
            out.append(bytes(row))
        return out


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def cookie(c, cx, cy, r, seed=0):
    c.blob(cx, cy, r, r * 0.94, (222, 164, 92), 6)
    chips = [(-0.42, -0.25), (0.15, -0.48), (0.48, 0.05),
             (-0.12, 0.28), (0.38, 0.48), (-0.52, 0.38)]
    for i, (dx, dy) in enumerate(chips):
        a = math.radians(seed * 47 + i * 13)
        px = cx + (dx * math.cos(a) - dy * math.sin(a)) * r
        py = cy + (dx * math.sin(a) + dy * math.cos(a)) * r
        c.circle(px, py, max(4, r * 0.13), (105, 62, 38))


def sparkle(c, cx, cy, r, color=(255, 190, 60)):
    pts = []
    for i in range(8):
        ang = math.pi * i / 4
        rad = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    c.shape(pts, color, 4)


def heart(c, cx, cy, r, color=(244, 110, 130)):
    pts = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * r / 16, cy - y * r / 16))
    c.shape(pts, color, 4)


def draw():
    c = Canvas(W, H, (250, 231, 196))

    # ---- kitchen backdrop -------------------------------------------------
    c.rect(0, 0, 1024, 920, (250, 231, 196))
    # wall tiles behind the counter
    for x in range(600, 1024, 72):
        c.line((x, 0), (x, 405), 3, (238, 210, 164))
    for y in range(0, 405, 72):
        c.line((600, y), (1024, y), 3, (238, 210, 164))
    # floor
    c.rect(0, 918, 1024, 1024, (196, 138, 92))
    c.line((0, 918), (1024, 918), 8, INK)
    for x in (-80, 190, 470, 750):
        c.line((x, 1024), (x + 130, 918), 4, (170, 112, 70))
    c.line((0, 972), (1024, 972), 4, (170, 112, 70))

    # night window, top left
    c.shape([(52, 52), (318, 52), (318, 300), (52, 300)], (52, 74, 122), 10)
    c.circle(258, 118, 34, (255, 238, 170))
    c.circle(240, 104, 30, (52, 74, 122))
    for sx, sy in [(96, 96), (150, 150), (104, 216), (210, 238), (282, 206)]:
        sparkle(c, sx, sy, 13, (255, 244, 190))
    c.line((185, 52), (185, 300), 9, (146, 96, 62))
    c.line((52, 176), (318, 176), 9, (146, 96, 62))
    c.outline_poly([(52, 52), (318, 52), (318, 300), (52, 300)], 12, (146, 96, 62))

    # ---- counter + cabinets (right) ---------------------------------------
    c.shape([(628, 448), (1024, 448), (1024, 920), (628, 920)], (84, 158, 152), 8)
    c.shape([(600, 402), (1024, 402), (1024, 452), (600, 452)], (248, 240, 222), 8)
    # drawer + door fronts, blank handles
    c.outline_poly([(660, 486), (1000, 486), (1000, 580), (660, 580)], 6, (58, 118, 112))
    c.line((790, 533), (872, 533), 12, (255, 205, 92))
    c.outline_poly([(660, 612), (822, 612), (822, 884), (660, 884)], 6, (58, 118, 112))
    c.outline_poly([(846, 612), (1000, 612), (1000, 884), (846, 884)], 6, (58, 118, 112))
    c.circle(800, 660, 11, (255, 205, 92))
    c.circle(868, 660, 11, (255, 205, 92))

    # open cookie jar on the counter
    cookie(c, 838, 268, 40, 1)
    cookie(c, 912, 258, 44, 2)
    cookie(c, 876, 226, 42, 3)
    jar = [(792, 262), (958, 262), (944, 404), (806, 404)]
    c.poly(jar, (196, 228, 232))
    cookie(c, 852, 336, 42, 4)
    cookie(c, 916, 352, 36, 5)
    c.outline_poly(jar, 8)
    c.ellipse(875, 262, 86, 20, (225, 244, 246))
    c.arc(875, 262, 86, 20, 0, 180, 7)
    c.arc(875, 262, 86, 20, 180, 360, 7)
    # a snack scattered on the counter
    cookie(c, 982, 384, 24, 7)
    # glass highlight so the jar reads as a jar, not a bucket
    c.line((822, 292), (830, 378), 13, (240, 252, 252))

    # ---- striped towel snack-slide ----------------------------------------
    # from the counter edge down to the dog's paws
    top_a, top_b = (622, 388), (732, 488)
    bot_a, bot_b = (322, 706), (452, 822)
    c.shape([top_a, top_b, bot_b, bot_a], (255, 250, 238), 8)
    for t in (0.18, 0.42, 0.66, 0.88):
        p1 = (top_a[0] + (bot_a[0] - top_a[0]) * t, top_a[1] + (bot_a[1] - top_a[1]) * t)
        p2 = (top_b[0] + (bot_b[0] - top_b[0]) * t, top_b[1] + (bot_b[1] - top_b[1]) * t)
        c.line(p1, p2, 26, (232, 96, 84))
    c.outline_poly([top_a, top_b, bot_b, bot_a], 8)
    # cookies already sliding down the chute
    cookie(c, 668, 448, 24, 8)
    cookie(c, 428, 742, 26, 9)
    # motion arcs behind the sled
    for r in (86, 118):
        c.arc(492, 640, r, r * 0.72, 96, 168, 8, (240, 170, 90))

    # ---- the raccoon, surfing a giant cookie -------------------------------
    # striped tail curling up behind, bands across it
    tail = [(602, 592), (682, 572), (722, 506), (708, 442)]
    c.path(tail, 46, INK)
    c.path(tail, 36, (150, 150, 162))
    for p1, p2 in [((666, 552), (692, 588)), ((710, 500), (734, 524)),
                   ((698, 448), (724, 464))]:
        c.line(p1, p2, 17, (74, 74, 88))
    c.circle(708, 438, 19, (74, 74, 88))
    # body
    c.rot_blob(548, 562, 62, 74, -18, (150, 150, 162), 7)
    c.rot_blob(540, 588, 40, 50, -18, (232, 232, 238), 0)
    # feet planted on the cookie sled
    c.rot_blob(500, 648, 30, 16, -28, (74, 74, 88), 6)
    c.rot_blob(584, 622, 30, 16, -28, (74, 74, 88), 6)
    # arms thrown up, a cookie in each paw
    c.line((490, 534), (440, 468), 30, (150, 150, 162))
    c.line((586, 514), (650, 448), 30, (150, 150, 162))
    cookie(c, 432, 448, 31, 10)
    cookie(c, 660, 434, 30, 11)
    # head with bandit mask and stuffed cheeks
    c.blob(478, 452, 20, 26, (128, 128, 140), 6)   # ears
    c.blob(580, 446, 20, 26, (128, 128, 140), 6)
    c.circle(478, 452, 9, (244, 190, 200))
    c.circle(580, 446, 9, (244, 190, 200))
    c.blob(530, 486, 66, 58, (168, 168, 180), 7)
    c.blob(486, 524, 30, 24, (232, 232, 238), 0)   # bulging cheeks
    c.blob(576, 520, 30, 24, (232, 232, 238), 0)
    mask = [(468, 478), (592, 470), (588, 512), (530, 526), (474, 516)]
    c.shape(mask, (66, 66, 82), 5)
    c.blob(502, 492, 17, 20, (255, 255, 255), 4)   # delighted eyes
    c.blob(558, 490, 17, 20, (255, 255, 255), 4)
    c.circle(506, 496, 8, (40, 32, 30))
    c.circle(562, 494, 8, (40, 32, 30))
    c.circle(509, 492, 3, (255, 255, 255))
    c.circle(565, 490, 3, (255, 255, 255))
    c.blob(531, 522, 15, 11, (52, 44, 48), 4)       # nose
    c.arc(531, 524, 34, 24, 25, 155, 7)             # smug grin
    cookie(c, 574, 540, 20, 12)                     # one more, mid-bite
    # the giant cookie sled (drawn last of the pair so feet sit behind its rim)
    c.rot_blob(536, 664, 104, 34, -24, (222, 164, 92), 7)
    for dx, dy in [(-58, 2), (-8, -8), (44, 0), (76, 8)]:
        c.circle(536 + dx, 664 + dy, 9, (105, 62, 38))

    # ---- the guard dog ------------------------------------------------------
    # wagging tail with motion arcs
    c.path([(128, 800), (66, 762), (52, 692)], 44, (232, 168, 92))
    c.circle(52, 686, 26, (255, 240, 214))
    for r in (52, 80):
        c.arc(96, 706, r, r, 155, 232, 8, (240, 170, 90))
    # body, chest out with pride, in an open guard vest
    c.blob(238, 700, 138, 196, (240, 184, 106), 8)
    c.shape([(128, 580), (196, 556), (206, 872), (140, 858), (104, 700)],
            (52, 84, 150), 7)
    c.shape([(348, 572), (288, 552), (296, 866), (356, 846), (378, 692)],
            (52, 84, 150), 7)
    sparkle(c, 150, 660, 20, (255, 205, 92))
    c.blob(248, 724, 82, 150, (255, 240, 214), 0)
    # hind feet with oval toe beans (no glyph-like lines anywhere)
    c.rot_blob(150, 902, 62, 30, -6, (240, 184, 106), 7)
    c.rot_blob(338, 902, 62, 30, 6, (240, 184, 106), 7)
    for fx, fy in [(118, 894), (152, 890), (308, 890), (342, 894)]:
        c.blob(fx, fy, 10, 13, (250, 205, 170), 4)
    # waving paw (ta-da!) on the left
    c.line((142, 612), (66, 500), 52, (240, 184, 106))
    c.blob(58, 478, 40, 46, (255, 240, 214), 7)
    for tx, ty in [(36, 456), (60, 448), (84, 456)]:
        c.blob(tx, ty, 9, 12, (250, 205, 170), 4)
    # paw gripping the towel's lower edge, doing the helping
    c.line((330, 660), (386, 726), 52, (240, 184, 106))
    c.blob(392, 734, 42, 38, (255, 240, 214), 7)
    for tx, ty in [(368, 716), (394, 710), (420, 718)]:
        c.blob(tx, ty, 9, 12, (250, 205, 170), 4)

    # floppy ears
    c.rot_blob(122, 392, 48, 104, 16, (176, 112, 62), 7)
    c.rot_blob(362, 384, 48, 100, -18, (176, 112, 62), 7)
    # head
    c.blob(242, 396, 138, 124, (240, 184, 106), 8)
    c.blob(242, 452, 92, 66, (255, 240, 214), 0)    # muzzle
    # guard cap, tilted, blank gold star badge (no lettering anywhere)
    cap = [(128, 300), (150, 220), (242, 186), (340, 214), (362, 292), (300, 314), (186, 316)]
    c.shape(cap, (52, 84, 150), 8)
    c.rot_blob(246, 312, 132, 28, -3, (38, 62, 116), 7)
    sparkle(c, 246, 254, 30, (255, 205, 92))
    # collar with a blank round tag
    c.arc(242, 512, 104, 62, 18, 162, 26, (216, 72, 72))
    c.circle(242, 578, 24, (255, 205, 92))
    c.arc(242, 578, 24, 24, 0, 360, 6)
    sparkle(c, 242, 578, 13, (255, 240, 190))
    # face: raised brows, eyes glancing proudly at the raccoon, huge grin
    c.arc(180, 368, 30, 15, 200, 335, 9)
    c.arc(306, 364, 30, 15, 205, 340, 9)
    c.blob(184, 392, 30, 36, (255, 255, 255), 6)
    c.blob(304, 390, 30, 36, (255, 255, 255), 6)
    c.circle(196, 384, 14, (40, 32, 30))
    c.circle(316, 382, 14, (40, 32, 30))
    c.circle(201, 378, 5, (255, 255, 255))
    c.circle(321, 376, 5, (255, 255, 255))
    c.blob(148, 448, 26, 17, (250, 166, 150), 0)    # rosy cheeks
    c.blob(338, 444, 26, 17, (250, 166, 150), 0)
    c.blob(242, 430, 34, 25, (64, 44, 40), 6)       # nose
    c.ellipse(230, 420, 11, 7, (255, 255, 255))
    # open grin with tongue lolling out
    mouth = [(176, 466), (308, 462), (292, 528), (242, 548), (194, 526)]
    c.shape(mouth, (122, 52, 52), 7)
    c.shape([(196, 470), (288, 467), (282, 492), (204, 494)], (255, 255, 255), 4)
    c.rot_blob(258, 534, 34, 40, 14, (244, 128, 148), 6)
    c.line((258, 506), (266, 552), 5, (216, 96, 118))

    # raccoon's far arm + cookie, redrawn over the dog's ear so it reads,
    # angled clear of its face
    c.line((490, 534), (440, 468), 30, (150, 150, 162))
    cookie(c, 432, 448, 31, 10)
    for cx, cy in [(488, 532), (580, 528), (512, 544)]:
        c.circle(cx, cy, 5, (170, 112, 62))

    # pride sparkles + a friendly heart around the dog
    sparkle(c, 96, 300, 24)
    sparkle(c, 402, 268, 20)
    heart(c, 78, 392, 18)

    # ---- loot pile where the slide lands -----------------------------------
    cookie(c, 452, 912, 44, 13)
    cookie(c, 530, 924, 38, 14)
    cookie(c, 492, 878, 40, 15)
    cookie(c, 398, 936, 32, 16)
    for cx, cy in [(430, 852), (548, 876), (500, 830)]:
        c.circle(cx, cy, 7, (170, 112, 62))
    return c


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        write_png(out, draw().downsample())
    except OSError:
        fallback = os.path.join(os.getcwd(), "output", "entry.png")
        os.makedirs(os.path.dirname(fallback), exist_ok=True)
        write_png(fallback, draw().downsample())


if __name__ == "__main__":
    main()
