#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot's first sourdough.

Pure-stdlib procedural illustration. A tiny SDF rasterizer paints soft,
gradient-shaded shapes (the warm 3D-film feel) into a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
VARIANT = int(os.environ.get("LOAF_VARIANT", "1"))


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def blend(self, x, y, col, a):
        if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
            return
        if a > 1.0:
            a = 1.0
        i = (y * W + x) * 3
        ia = 1.0 - a
        self.px[i] = int(col[0] * a + self.px[i] * ia)
        self.px[i + 1] = int(col[1] * a + self.px[i + 1] * ia)
        self.px[i + 2] = int(col[2] * a + self.px[i + 2] * ia)

    def _shade(self, col, x, y, top, bot):
        """col: tuple | (top,bottom) y-gradient | callable(x,y)->rgb"""
        if callable(col):
            return col(x, y)
        if isinstance(col[0], (tuple, list)):
            t = clamp((y - top) / max(1.0, bot - top))
            return mix(col[0], col[1], t)
        return col

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0, rot=0.0, soft=1.0, gy=None):
        cr, sr = math.cos(rot), math.sin(rot)
        ex = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2) + 2
        ey = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2) + 2
        rmin = min(rx, ry)
        px, grad = self.px, isinstance(col[0], (tuple, list))
        top, bot = gy if gy else (cy - ry, cy + ry)
        # quadratic coefficients of u^2+v^2 in dx, per row
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        for y in range(max(0, int(cy - ey)), min(H, int(cy + ey) + 1)):
            dy = y - cy
            if grad:
                rc = mix(col[0], col[1], clamp((y - top) / max(1.0, bot - top)))
            else:
                rc = col
            B = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            C = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2
            disc = B * B - 4 * A * (C - 1.0)
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            lo, hi = cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A)
            if alpha >= 1.0 and soft <= 1.0:
                # opaque interior as one slice; blend only the AA edge pixels
                x0, x1 = int(math.ceil(lo + 0.6)), int(math.floor(hi - 0.6))
                x0, x1 = max(0, x0), min(W - 1, x1)
                if x1 >= x0:
                    i = (y * W + x0) * 3
                    px[i:i + (x1 - x0 + 1) * 3] = bytes(
                        (int(rc[0]), int(rc[1]), int(rc[2]))) * (x1 - x0 + 1)
                edge = list(range(max(0, int(lo) - 1), min(W, x0)))
                edge += list(range(max(0, x1 + 1), min(W, int(hi) + 2)))
            else:
                edge = range(max(0, int(lo) - 2), min(W, int(hi) + 3))
            for x in edge:
                dx = x - cx
                u = (dx * cr + dy * sr) / rx
                v = (-dx * sr + dy * cr) / ry
                d = (math.sqrt(u * u + v * v) - 1.0) * rmin
                a = clamp(0.5 - d / soft) * alpha
                if a > 0.003:
                    i = (y * W + x) * 3
                    ia = 1.0 - a
                    px[i] = int(rc[0] * a + px[i] * ia)
                    px[i + 1] = int(rc[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(rc[2] * a + px[i + 2] * ia)

    def glow(self, cx, cy, r, col, alpha=0.35):
        """Radial falloff disc (lamp light, eye glow, soft shadow)."""
        px = self.px
        for y in range(max(0, int(cy - r)), min(H, int(cy + r) + 1)):
            dy = (y - cy) / r
            span = math.sqrt(max(0.0, 1.0 - dy * dy)) * r
            for x in range(max(0, int(cx - span)), min(W, int(cx + span) + 1)):
                d = math.hypot(x - cx, y - cy) / r
                if d < 1.0:
                    a = alpha * (1.0 - d) ** 2
                    i = (y * W + x) * 3
                    ia = 1.0 - a
                    px[i] = int(col[0] * a + px[i] * ia)
                    px[i + 1] = int(col[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(col[2] * a + px[i + 2] * ia)

    def rrect(self, cx, cy, w, h, r, col, alpha=1.0, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        ex = abs(w / 2 * cr) + abs(h / 2 * sr) + 2
        ey = abs(w / 2 * sr) + abs(h / 2 * cr) + 2
        hw, hh = w / 2 - r, h / 2 - r
        px, grad = self.px, isinstance(col[0], (tuple, list))
        for y in range(max(0, int(cy - ey)), min(H, int(cy + ey) + 1)):
            dy = y - cy
            rc = mix(col[0], col[1], clamp((y - (cy - h / 2)) / h)) if grad else col
            if rot == 0.0 and alpha >= 1.0:
                ady = abs(dy)
                if ady > h / 2:
                    continue
                half = w / 2 if ady <= hh else hw + math.sqrt(
                    max(0.0, r * r - (ady - hh) ** 2))
                x0 = max(0, int(math.ceil(cx - half + 0.6)))
                x1 = min(W - 1, int(math.floor(cx + half - 0.6)))
                if x1 >= x0:
                    i = (y * W + x0) * 3
                    px[i:i + (x1 - x0 + 1) * 3] = bytes(
                        (int(rc[0]), int(rc[1]), int(rc[2]))) * (x1 - x0 + 1)
                xs = list(range(max(0, int(cx - half) - 1), min(W, x0)))
                xs += list(range(max(0, x1 + 1), min(W, int(cx + half) + 2)))
            else:
                xs = range(max(0, int(cx - ex)), min(W, int(cx + ex) + 1))
            for x in xs:
                dx = x - cx
                u = abs(dx * cr + dy * sr) - hw
                v = abs(-dx * sr + dy * cr) - hh
                d = math.hypot(max(u, 0), max(v, 0)) + min(max(u, v), 0) - r
                a = clamp(0.5 - d) * alpha
                if a > 0.003:
                    i = (y * W + x) * 3
                    ia = 1.0 - a
                    px[i] = int(rc[0] * a + px[i] * ia)
                    px[i + 1] = int(rc[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(rc[2] * a + px[i + 2] * ia)

    def capsule(self, x1, y1, x2, y2, width, col, alpha=1.0):
        r = width / 2
        minx, maxx = int(min(x1, x2) - r - 2), int(max(x1, x2) + r + 2)
        miny, maxy = int(min(y1, y2) - r - 2), int(max(y1, y2) + r + 2)
        vx, vy = x2 - x1, y2 - y1
        vv = vx * vx + vy * vy or 1.0
        px, grad = self.px, isinstance(col[0], (tuple, list))
        for y in range(max(0, miny), min(H, maxy + 1)):
            rc = mix(col[0], col[1],
                     clamp((y - miny) / max(1, maxy - miny))) if grad else col
            for x in range(max(0, minx), min(W, maxx + 1)):
                t = clamp(((x - x1) * vx + (y - y1) * vy) / vv)
                d = math.hypot(x - (x1 + vx * t), y - (y1 + vy * t)) - r
                a = clamp(0.5 - d) * alpha
                if a > 0.003:
                    i = (y * W + x) * 3
                    ia = 1.0 - a
                    px[i] = int(rc[0] * a + px[i] * ia)
                    px[i + 1] = int(rc[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(rc[2] * a + px[i + 2] * ia)

    def poly(self, pts, col, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(max(0, int(min(ys)) - 2), min(H, int(max(ys)) + 3)):
            for x in range(max(0, int(min(xs)) - 2), min(W, int(max(xs)) + 3)):
                inside = False
                dmin = 1e9
                for i in range(n):
                    ax, ay = pts[i]
                    bx, by = pts[(i + 1) % n]
                    if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                        inside = not inside
                    vx, vy = bx - ax, by - ay
                    t = clamp(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy or 1))
                    dmin = min(dmin, math.hypot(x - (ax + vx * t), y - (ay + vy * t)))
                d = -dmin if inside else dmin
                a = clamp(0.5 - d) * alpha
                if a > 0.003:
                    self.blend(x, y, self._shade(col, x, y, min(ys), max(ys)), a)

    def blob(self, cx, cy, rx, ry, wobble, seed, col, alpha=1.0, rot=0.0):
        """Organic splat / spill shape: radius modulated by angle harmonics."""
        cr, sr = math.cos(rot), math.sin(rot)
        ex = (abs(rx * cr) + abs(ry * sr)) * (1 + wobble) + 2
        ey = (abs(rx * sr) + abs(ry * cr)) * (1 + wobble) + 2
        px, grad = self.px, isinstance(col[0], (tuple, list))
        for y in range(max(0, int(cy - ey)), min(H, int(cy + ey) + 1)):
            dy = y - cy
            rc = mix(col[0], col[1],
                     clamp((y - (cy - ry)) / (2 * ry))) if grad else col
            for x in range(max(0, int(cx - ex)), min(W, int(cx + ex) + 1)):
                dx = x - cx
                u = (dx * cr + dy * sr) / rx
                v = (-dx * sr + dy * cr) / ry
                d = math.hypot(u, v)
                if d > 1.6:
                    continue
                th = math.atan2(v, u)
                rr = 1.0 + wobble * (0.6 * math.sin(3 * th + seed)
                                     + 0.4 * math.sin(5 * th + seed * 2.7))
                dist = (d - rr) * min(rx, ry)
                a = clamp(0.5 - dist) * alpha
                if a > 0.003:
                    i = (y * W + x) * 3
                    ia = 1.0 - a
                    px[i] = int(rc[0] * a + px[i] * ia)
                    px[i + 1] = int(rc[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(rc[2] * a + px[i + 2] * ia)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], width, col, alpha)
            prev = p

    def sparkle(self, cx, cy, r, col, alpha=0.9):
        pts = []
        for i in range(8):
            ang = i * math.pi / 4
            rad = r if i % 2 == 0 else r * 0.22
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, col, alpha)

    def save(self, path):
        raw = b"".join(b"\x00" + bytes(self.px[y * W * 3:(y + 1) * W * 3])
                       for y in range(H))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


# tiny 5x7 bitmap font, just enough for the flour sack
FONT = {
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
}


def draw_text(c, text, cx, cy, scale, col, rot=0.0):
    w = len(text) * 6 * scale - scale
    cr, sr = math.cos(rot), math.sin(rot)
    for ci, ch in enumerate(text):
        for row, line in enumerate(FONT[ch]):
            for col_i, bit in enumerate(line):
                if bit == "1":
                    lx = -w / 2 + (ci * 6 + col_i) * scale
                    ly = -3.5 * scale + row * scale
                    x = cx + lx * cr - ly * sr
                    y = cy + lx * sr + ly * cr
                    c.ellipse(x, y, scale * 0.62, scale * 0.62, col)


def scene():
    c = Canvas()
    # palette shifts per variant
    if VARIANT == 2:
        body_top, body_bot = (94, 199, 178), (38, 138, 128)      # mint
        wall_top, wall_bot = (255, 232, 196), (244, 178, 116)
        droop, lean = 26, 0.16
    elif VARIANT == 3:
        body_top, body_bot = (240, 128, 96), (196, 74, 58)       # coral
        wall_top, wall_bot = (255, 226, 188), (238, 164, 104)
        droop, lean = 8, 0.05
    else:
        body_top, body_bot = (64, 178, 188), (26, 116, 134)      # teal
        wall_top, wall_bot = (255, 233, 199), (246, 184, 122)
        droop, lean = 22, 0.13

    # ---- warm kitchen wall -------------------------------------------
    for y in range(H):
        t = y / H
        col = mix(wall_top, wall_bot, t ** 1.15)
        row = bytes((int(col[0]), int(col[1]), int(col[2]))) * W
        c.px[y * W * 3:(y + 1) * W * 3] = row
    c.glow(512, 430, 430, (255, 244, 214), 0.5)                  # halo behind hero
    # subtle wall tiles, lower half
    for gx in range(0, W, 128):
        c.capsule(gx, 470, gx, 770, 3, (255, 255, 255), 0.10)
    for gy in range(470, 780, 100):
        c.capsule(0, gy, W, gy, 3, (255, 255, 255), 0.10)

    # ---- arched window, left -----------------------------------------
    c.rrect(168, 292, 196, 330, 92, (146, 92, 58))               # frame
    c.rrect(168, 292, 172, 306, 80, ((255, 246, 214), (255, 205, 140)))
    c.glow(128, 205, 95, (255, 252, 230), 0.85)                  # sun
    c.ellipse(128, 205, 34, 34, (255, 236, 170))
    c.blob(205, 360, 46, 24, 0.18, 1.3, (255, 250, 238), 0.8)    # cloud
    c.blob(120, 415, 52, 22, 0.18, 4.1, (255, 250, 238), 0.7)
    c.capsule(168, 150, 168, 440, 10, (146, 92, 58))             # mullions
    c.capsule(84, 300, 252, 300, 10, (146, 92, 58))
    c.rrect(168, 468, 224, 26, 10, ((176, 116, 72), (138, 84, 48)))  # sill
    c.ellipse(112, 448, 26, 20, ((214, 110, 76), (172, 78, 52)))     # herb pot
    for dx, dy, r in ((-16, -26, 15), (0, -38, 18), (16, -26, 15), (-8, -16, 13), (10, -14, 12)):
        c.ellipse(112 + dx, 448 + dy, r, r * 0.8, ((110, 176, 96), (70, 138, 72)))

    # ---- shelf with jars, right --------------------------------------
    c.rrect(842, 300, 240, 24, 9, ((176, 116, 72), (138, 84, 48)))
    for jx, jw, jh, fill in ((772, 54, 86, (246, 214, 150)),
                             (842, 62, 104, (238, 164, 110)),
                             (918, 50, 74, (250, 238, 218))):
        c.rrect(jx, 288 - jh / 2, jw, jh, 14, ((255, 250, 240), (240, 224, 200)), 0.92)
        c.rrect(jx, 288 - jh / 2 + 12, jw - 12, jh - 26, 10, fill, 0.95)
        c.rrect(jx, 288 - jh - 4, jw - 8, 16, 7, (146, 92, 58))
        c.capsule(jx - jw / 2 + 10, 288 - jh + 16, jx - jw / 2 + 10, 272, 6,
                  (255, 255, 255), 0.55)
    # hanging utensils under shelf
    for ux in (786, 842, 898):
        c.capsule(ux, 316, ux, 356, 7, (120, 84, 58))
    c.ellipse(786, 378, 17, 24, ((196, 200, 206), (150, 156, 166)))   # ladle
    c.rrect(842, 380, 34, 44, 8, ((196, 200, 206), (150, 156, 166)))  # spatula
    c.arc(898, 382, 20, 26, 0, math.tau, 7, (150, 156, 166))          # whisk loop

    # ---- string lights across the top -------------------------------
    for i in range(9):
        t = i / 8
        x = 60 + t * 904
        y = 66 + math.sin(t * math.pi) * 46
        if i:
            pt = (i - 1) / 8
            c.capsule(60 + pt * 904, 66 + math.sin(pt * math.pi) * 46, x, y,
                      4, (120, 84, 58), 0.8)
        c.glow(x, y + 16, 34, (255, 214, 130), 0.55)
        c.ellipse(x, y + 16, 9, 11, (255, 224, 150))

    # ---- counter ------------------------------------------------------
    c.rrect(512, 902, 1080, 280, 30, ((198, 132, 80), (150, 94, 54)))
    c.rrect(512, 778, 1080, 44, 18, ((226, 164, 104), (196, 132, 80)))
    for gx in range(70, W, 150):
        c.capsule(gx, 806, gx, 1010, 4, (120, 74, 42), 0.35)
    c.glow(512, 800, 420, (255, 230, 190), 0.28)
    c.ellipse(512, 916, 300, 44, (90, 50, 28), 0.28, soft=26)    # hero shadow

    # flour spill + footprints on the counter
    c.blob(300, 908, 170, 34, 0.35, 2.2, (255, 252, 246), 0.95)
    c.blob(700, 922, 130, 26, 0.4, 5.0, (255, 252, 246), 0.85)
    c.blob(512, 940, 210, 30, 0.3, 0.7, (255, 252, 246), 0.8)
    for fx, fy, fr in ((392, 952, 0.4), (452, 972, -0.3), (618, 958, 0.3), (676, 976, -0.4)):
        c.ellipse(fx, fy, 17, 26, (238, 228, 214), 0.9, rot=fr)

    # ---- tipped flour sack, left -------------------------------------
    sack_rot = -0.5
    c.ellipse(196, 884, 108, 30, (90, 50, 28), 0.25, soft=18)
    c.rrect(196, 818, 168, 196, 34, ((250, 238, 218), (226, 204, 170)), rot=sack_rot)
    c.rrect(196, 818, 168, 196, 34, (255, 255, 255), 0.0, rot=sack_rot)
    # folded top + spilling mouth
    c.rrect(258, 738, 120, 44, 18, ((238, 220, 190), (214, 190, 152)), rot=sack_rot)
    c.blob(300, 778, 42, 24, 0.3, 3.3, (255, 252, 246))
    c.blob(322, 810, 32, 18, 0.35, 1.1, (255, 252, 246), 0.95)
    # label
    c.rrect(186, 830, 118, 92, 14, ((214, 110, 76), (188, 88, 58)), rot=sack_rot)
    draw_text(c, "FLOUR", 186, 822, 3.4, (255, 244, 224), rot=sack_rot)
    # wheat sprig under the word
    for k in range(3):
        c.ellipse(172 + k * 14, 862 - abs(k - 1) * 6, 7, 12,
                  (255, 224, 150), 0.95, rot=sack_rot + (k - 1) * 0.5)
    c.blob(150, 760, 40, 26, 0.3, 6.0, (255, 252, 246), 0.9)     # dust on sack

    # ---- rolling pin + eggs, right -----------------------------------
    c.ellipse(838, 906, 118, 24, (90, 50, 28), 0.22, soft=16)
    c.capsule(742, 884, 934, 858, 46, ((232, 188, 134), (202, 152, 96)))
    c.capsule(706, 890, 748, 884, 20, ((176, 116, 72), (146, 92, 58)))
    c.capsule(928, 859, 972, 852, 20, ((176, 116, 72), (146, 92, 58)))
    c.blob(838, 866, 90, 16, 0.3, 2.9, (255, 252, 246), 0.75)    # flour on pin
    c.ellipse(884, 942, 86, 18, (90, 50, 28), 0.22, soft=14)
    for ex, ey in ((852, 922), (896, 930), (820, 934)):
        c.ellipse(ex, ey, 24, 30, ((255, 248, 234), (240, 224, 198)))
        c.ellipse(ex - 8, ey - 12, 7, 10, (255, 255, 255), 0.8)

    # ============================ ROBOT ==============================
    cx = 512
    # legs + shoes
    c.capsule(458, 838, 452, 884, 34, ((90, 96, 110), (62, 68, 84)))
    c.capsule(566, 838, 572, 884, 34, ((90, 96, 110), (62, 68, 84)))
    for sx in (446, 578):
        c.ellipse(sx, 902, 52, 28, ((244, 138, 74), (214, 102, 52)))
        c.ellipse(sx - 14, 890, 20, 10, (255, 255, 255), 0.35)
        c.blob(sx + 18, 894, 24, 12, 0.35, sx, (255, 252, 246), 0.9)  # floury toes

    # body
    c.ellipse(cx, 742, 158, 140, (body_top, body_bot))
    c.ellipse(cx - 62, 676, 62, 44, (255, 255, 255), 0.28, rot=-0.5)  # sheen
    c.rrect(cx, 862, 190, 34, 16, ((70, 78, 94), (48, 54, 70)))       # waist band

    # apron
    c.poly([(cx - 108, 668), (cx + 108, 668), (cx + 128, 856), (cx - 128, 856)],
           ((255, 250, 238), (240, 226, 202)))
    c.capsule(cx - 108, 668, cx - 128, 856, 6, (222, 204, 176))
    c.capsule(cx + 108, 668, cx + 128, 856, 6, (222, 204, 176))
    c.arc(cx, 668, 74, 40, math.pi * 0.08, math.pi * 0.92, 13,
          (244, 150, 96))                                              # neck strap
    c.rrect(cx, 796, 104, 74, 14, ((248, 238, 220), (232, 216, 190)))  # pocket
    c.capsule(cx - 52, 766, cx + 52, 766, 6, (214, 110, 76))
    c.ellipse(cx, 802, 17, 17, (244, 150, 96))                         # pocket button
    # flour handprint + splats on apron (the lost fight, documented)
    hx, hy = cx - 66, 742
    c.ellipse(hx, hy, 24, 28, (255, 255, 255), 0.92)
    for k, ang in enumerate((-1.9, -1.35, -0.85, -0.35, 0.25)):
        c.capsule(hx, hy, hx + 44 * math.cos(ang), hy + 44 * math.sin(ang),
                  13, (255, 255, 255), 0.92)
    c.blob(cx + 72, 706, 34, 24, 0.4, 4.4, (255, 255, 255), 0.9)
    c.blob(cx + 40, 842, 44, 18, 0.4, 1.9, (255, 255, 255), 0.85)
    c.blob(cx - 96, 822, 26, 20, 0.4, 7.7, (255, 255, 255), 0.85)
    for dx, dy, r in ((88, 762, 8), (-30, 700, 7), (18, 736, 6), (-104, 724, 6)):
        c.ellipse(cx + dx, dy, r, r, (255, 255, 255), 0.9)

    # arms hoisting overhead (drawn before head so shoulders tuck in,
    # after body so they read in front of the kitchen)
    arm_col = ((120, 128, 144), (84, 92, 110))
    c.capsule(396, 694, 258, 606, 42, arm_col)                   # left upper
    c.capsule(258, 606, 348, 336, 38, arm_col)                   # left forearm
    c.capsule(628, 694, 766, 614, 42, arm_col)                   # right upper
    c.capsule(766, 614, 680, 366, 38, arm_col)                   # right forearm
    for jx, jy in ((258, 606), (766, 614)):                     # elbow joints
        c.ellipse(jx, jy, 27, 27, ((244, 138, 74), (214, 102, 52)))
        c.ellipse(jx - 8, jy - 9, 9, 9, (255, 255, 255), 0.4)
    for jx, jy in ((386, 688), (638, 688)):                     # shoulder caps
        c.ellipse(jx, jy, 36, 36, (body_top, body_bot))
    # flour dusting along the arms
    for dx, dy, r in ((310, 642, 15), (292, 462, 13), (714, 650, 15), (732, 482, 12)):
        c.blob(dx, dy, r, r * 0.75, 0.4, dx, (255, 252, 246), 0.85)

    # head dome
    c.ellipse(cx, 540, 196, 172, ((252, 246, 234), (232, 218, 196)))
    c.ellipse(cx - 78, 452, 70, 42, (255, 255, 255), 0.55, rot=-0.5)  # dome sheen
    # ear knobs
    for ex in (cx - 196, cx + 196):
        c.ellipse(ex, 556, 30, 40, ((244, 138, 74), (214, 102, 52)))
        c.ellipse(ex, 556, 14, 20, (255, 196, 140))
    # tilted chef hat, flour-dusted, sliding off (grey shadow so it reads
    # against the cream dome)
    hat_rot = -0.38
    for dx, dy, r in ((-52, 0, 44), (0, -26, 54), (52, -2, 42), (-24, -34, 40), (28, -32, 40)):
        hx2 = cx - 126 + dx * math.cos(hat_rot) - dy * math.sin(hat_rot)
        hy2 = 392 + dx * math.sin(hat_rot) + dy * math.cos(hat_rot)
        c.ellipse(hx2, hy2 + 7, r, r * 0.86, (206, 196, 182))
        c.ellipse(hx2, hy2, r, r * 0.86, ((255, 253, 248), (236, 224, 206)))
    c.rrect(cx - 120, 420, 150, 44, 16, ((250, 242, 228), (228, 212, 190)), rot=hat_rot)
    c.capsule(cx - 186, 442, cx - 58, 398, 6, (206, 196, 182), 0.8)
    c.blob(cx - 158, 378, 34, 20, 0.35, 3.8, (255, 255, 255), 0.95)

    # face visor
    c.rrect(cx, 552, 300, 216, 96, ((52, 60, 92), (30, 36, 62)))
    c.ellipse(cx - 84, 486, 66, 30, (255, 255, 255), 0.16, rot=-0.35)  # glass sheen
    # rosy cheeks (inside the glass, animated-film style)
    c.ellipse(cx - 104, 612, 34, 20, (255, 140, 140), 0.55)
    c.ellipse(cx + 104, 612, 34, 20, (255, 140, 140), 0.55)

    # LEFT eye: big, glowing, hopeful
    c.glow(cx - 66, 538, 74, (255, 196, 92), 0.55)
    c.ellipse(cx - 66, 538, 37, 47, ((255, 226, 150), (255, 176, 66)))
    c.ellipse(cx - 66, 546, 19, 26, (120, 62, 20))
    c.ellipse(cx - 78, 520, 11, 15, (255, 255, 255))
    c.ellipse(cx - 52, 556, 5, 7, (255, 255, 255), 0.9)
    # RIGHT eye: squinting with pride — a narrow glowing crescent
    c.glow(cx + 68, 540, 62, (255, 196, 92), 0.5)
    c.arc(cx + 68, 528, 40, 30, math.pi * 0.12, math.pi * 0.88, 17, (255, 196, 92))
    c.arc(cx + 68, 528, 40, 30, math.pi * 0.2, math.pi * 0.8, 8, (255, 232, 170))
    # brows: left raised in hope, right cocked in triumph
    c.arc(cx - 66, 486, 42, 26, math.pi * 1.15, math.pi * 1.85, 11, (255, 244, 224))
    c.arc(cx + 70, 492, 42, 24, math.pi * 1.1, math.pi * 1.8, 11, (255, 244, 224))
    # proud open smile with tongue
    c.ellipse(cx, 624, 40, 30, (96, 40, 44))
    c.ellipse(cx, 640, 26, 15, (248, 130, 140))
    c.rrect(cx, 604, 62, 18, 8, (255, 250, 240))                  # teeth
    c.arc(cx, 612, 44, 34, math.pi * 0.05, math.pi * 0.95, 7, (255, 214, 170))

    # flour splats on the dome + visor edge (lost the fight, won the loaf)
    c.blob(cx + 128, 442, 52, 36, 0.42, 2.6, (255, 255, 255), 0.96)
    c.blob(cx + 58, 404, 34, 22, 0.4, 5.5, (255, 255, 255), 0.92)
    c.blob(cx - 158, 500, 30, 40, 0.4, 1.4, (255, 255, 255), 0.9)
    c.blob(cx + 150, 612, 26, 34, 0.42, 8.2, (255, 255, 255), 0.9)
    for dx, dy, r in ((96, 486, 9), (168, 520, 8), (-120, 430, 8),
                      (30, 428, 7), (182, 470, 7), (-176, 576, 8)):
        c.ellipse(cx + dx, dy, r, r, (255, 255, 255), 0.92)
    # dust smudge across the visor corner
    c.blob(cx + 118, 478, 40, 20, 0.45, 4.9, (255, 252, 246), 0.55)
    c.blob(cx - 128, 636, 34, 18, 0.45, 6.6, (255, 252, 246), 0.5)

    # ===================== BOARD + LOPSIDED LOAF =====================
    board_rot = lean  # right side lower: the loaf is sliding that way
    bcx, bcy = 512, 294
    c.ellipse(bcx, bcy + 34, 280, 34, (90, 50, 28), 0.26, soft=20)  # loaf's weight
    c.rrect(bcx, bcy, 566, 42, 18, ((222, 170, 108), (182, 126, 72)), rot=board_rot)
    c.rrect(bcx + 300, bcy + 30, 70, 28, 13, ((206, 150, 92), (170, 114, 66)),
            rot=board_rot)                                            # handle
    c.ellipse(bcx + 322, bcy + 34, 8, 8, (120, 76, 44))               # handle hole
    for k in (-11, 0, 11):                                            # grain
        c.capsule(bcx - 258, bcy + k - 258 * math.tan(board_rot),
                  bcx + 258, bcy + k + 258 * math.tan(board_rot), 4,
                  (160, 108, 62), 0.5)
    c.blob(bcx - 196, bcy - 20, 62, 11, 0.35, 3.1, (255, 252, 246), 0.85)
    c.blob(bcx + 196, bcy + 2, 52, 10, 0.35, 6.3, (255, 252, 246), 0.8)

    # hands gripping the board underside
    for hx3, hy3 in ((348, 322), (680, 360)):
        c.ellipse(hx3, hy3, 30, 26, ((244, 150, 96), (216, 110, 62)))
        for f in (-18, 0, 18):
            c.capsule(hx3 + f, hy3 - 6, hx3 + f, hy3 - 30, 13, (244, 150, 96))
        c.blob(hx3 - 10, hy3 + 8, 18, 12, 0.4, hx3, (255, 252, 246), 0.9)
    # tremble lines: this loaf is HEAVY and the board knows it
    for tx, ty, flip in ((306, 318, -1), (722, 356, 1)):
        for k in range(3):
            c.arc(tx, ty, 20 + k * 13, 26 + k * 13,
                  math.pi * (0.62 if flip < 0 else -0.38),
                  math.pi * (1.38 if flip < 0 else 0.38),
                  6, (160, 100, 60), 0.55 - k * 0.13)

    # the loaf: union of ellipses sharing one global y-gradient (gy) so it
    # shades as a single mass. High proud dome left, sagging droop right.
    crust = ((248, 194, 112), (186, 110, 52))
    gy = (66, 322)
    lx, ly = 500, 196
    c.ellipse(lx, ly + 62, 192, 60, crust, rot=board_rot, gy=gy)     # base
    c.ellipse(lx - 82, ly - 24, 126, 110, crust, rot=-0.14, gy=gy)    # proud dome
    c.ellipse(lx + 34, ly - 38, 136, 100, crust, rot=0.06, gy=gy)     # crown
    c.ellipse(lx + 138, ly + 4, 102, 86, crust, rot=0.35, gy=gy)      # sagging shoulder
    c.ellipse(lx + 194, ly + 56 + droop, 60, 78, crust, rot=0.5, gy=gy)    # droop
    c.ellipse(lx + 214, ly + 118 + droop, 38, 48, crust, rot=0.4, gy=gy)   # droop tip
    c.ellipse(lx - 166, ly + 28, 64, 66, crust, rot=-0.2, gy=gy)      # left heel
    c.ellipse(lx + 168, ly + 42, 88, 82, (206, 122, 58), 0.32, rot=0.4)  # baked blush
    # baked sheen + soft underside shade
    c.ellipse(lx - 70, ly - 80, 94, 40, (255, 232, 180), 0.5, rot=-0.18)
    c.ellipse(lx + 88, ly - 66, 64, 30, (255, 226, 170), 0.4, rot=0.15)
    c.ellipse(lx + 16, ly + 98, 150, 24, (140, 76, 36), 0.18, rot=board_rot)
    # flour dusting still on top
    c.blob(lx - 96, ly - 96, 72, 28, 0.35, 2.4, (255, 250, 240), 0.72, rot=-0.15)
    c.blob(lx + 50, ly - 104, 58, 22, 0.35, 5.9, (255, 250, 240), 0.62, rot=0.1)
    c.blob(lx + 156, ly - 38, 42, 20, 0.4, 1.7, (255, 250, 240), 0.52, rot=0.4)
    # score slashes opening pale along the crown
    for sx, sy, srot in ((-104, -72, -0.55), (-24, -96, -0.45), (58, -88, -0.32)):
        c.ellipse(lx + sx, ly + sy, 46, 10, (252, 228, 182), 0.95, rot=srot)
        c.ellipse(lx + sx, ly + sy - 3, 38, 5, (255, 244, 214), 0.9, rot=srot)
    # a crack where the sag is winning, plus fold creases in the droop
    c.arc(lx + 166, ly + 34, 50, 68, math.pi * 1.15, math.pi * 1.75, 7,
          (150, 84, 40), 0.65)
    c.arc(lx + 196, ly + 78 + droop, 34, 44, math.pi * 1.05, math.pi * 1.6, 6,
          (150, 84, 40), 0.5)

    # steam curls + triumph sparkles
    for sx, ph in ((420, 0.0), (540, 2.1), (650, 4.0)):
        prev = None
        for i in range(17):
            t = i / 16
            p = (sx + math.sin(t * 5.2 + ph) * 20 * (0.4 + t), 122 - t * 78)
            if prev:
                c.capsule(prev[0], prev[1], p[0], p[1], 9 - t * 4,
                          (255, 252, 246), 0.5 * (1 - t * 0.6))
            prev = p
    for sx, sy, r in ((272, 196, 26), (756, 150, 30), (806, 262, 20),
                      (232, 320, 18), (700, 84, 18)):
        c.glow(sx, sy, r * 2.2, (255, 222, 150), 0.5)
        c.sparkle(sx, sy, r, (255, 236, 180))
    # one small heart of pure pride
    hx4, hy4 = 786, 420
    c.ellipse(hx4 - 16, hy4, 19, 19, (248, 120, 140))
    c.ellipse(hx4 + 16, hy4, 19, 19, (248, 120, 140))
    c.poly([(hx4 - 33, hy4 + 8), (hx4 + 33, hy4 + 8), (hx4, hy4 + 48)],
           (248, 120, 140))

    # drifting flour motes in the warm light
    motes = [(150, 560, 5), (240, 640, 4), (330, 470, 4), (700, 470, 5),
             (800, 560, 4), (880, 660, 5), (180, 700, 4), (760, 720, 4),
             (420, 150, 4), (620, 130, 5), (120, 360, 4), (910, 460, 4)]
    for mx, my, mr in motes:
        c.glow(mx, my, mr * 3.4, (255, 248, 230), 0.5)
        c.ellipse(mx, my, mr, mr, (255, 252, 246), 0.9)

    return c


def main():
    out = os.environ.get("LOAF_OUT", "/output/entry.png")
    size = scene().save(out)
    print(f"wrote {out} {W}x{H} {size} bytes variant={VARIANT}")


if __name__ == "__main__":
    main()
