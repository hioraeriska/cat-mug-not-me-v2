#!/usr/bin/env python3
"""Procedural square picture: an orange tabby sitting primly beside a
freshly toppled coffee mug, wearing its most convincing innocent face.
Pure standard library, deterministic, writes entry.png to the output dir.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024
px = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def put(x, y, color, alpha):
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    px[i] = clamp(px[i] * inv + color[0] * alpha)
    px[i + 1] = clamp(px[i + 1] * inv + color[1] * alpha)
    px[i + 2] = clamp(px[i + 2] * inv + color[2] * alpha)


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def shade(color, f):
    return (color[0] * f, color[1] * f, color[2] * f)


def cover(d, soft):
    """Coverage from a signed distance (negative inside)."""
    if d <= -soft:
        return 1.0
    if d >= soft:
        return 0.0
    t = 0.5 - d / (2.0 * soft)
    return t * t * (3.0 - 2.0 * t)


def bbox(cx, cy, rx, ry, pad):
    return (max(0, int(cx - rx - pad)), max(0, int(cy - ry - pad)),
            min(W - 1, int(cx + rx + pad)), min(H - 1, int(cy + ry + pad)))


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0, soft=2.0, grad=None):
    cr = math.cos(rot)
    sr = math.sin(rot)
    reach = max(rx, ry)
    x0, y0, x1, y1 = bbox(cx, cy, reach, reach, soft + 2)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            lx = dx * cr + dy * sr
            ly = -dx * sr + dy * cr
            q = math.sqrt((lx / rx) ** 2 + (ly / ry) ** 2)
            d = (q - 1.0) * min(rx, ry)
            a = cover(d, soft) * alpha
            if a > 0.0:
                c = grad(x, y, lx / rx, ly / ry) if grad else color
                put(x, y, c, a)


def rrect(cx, cy, hw, hh, rad, color, alpha=1.0, rot=0.0, soft=2.0, grad=None):
    cr = math.cos(rot)
    sr = math.sin(rot)
    reach = math.hypot(hw, hh)
    x0, y0, x1, y1 = bbox(cx, cy, reach, reach, soft + 2)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            lx = dx * cr + dy * sr
            ly = -dx * sr + dy * cr
            qx = abs(lx) - (hw - rad)
            qy = abs(ly) - (hh - rad)
            ax = max(qx, 0.0)
            ay = max(qy, 0.0)
            d = math.hypot(ax, ay) + min(max(qx, qy), 0.0) - rad
            a = cover(d, soft) * alpha
            if a > 0.0:
                c = grad(x, y, lx / hw, ly / hh) if grad else color
                put(x, y, c, a)


def seg(xa, ya, xb, yb, width, color, alpha=1.0, soft=1.6):
    pad = width / 2.0 + soft + 2
    x0 = max(0, int(min(xa, xb) - pad))
    x1 = min(W - 1, int(max(xa, xb) + pad))
    y0 = max(0, int(min(ya, yb) - pad))
    y1 = min(H - 1, int(max(ya, yb) + pad))
    vx = xb - xa
    vy = yb - ya
    vv = vx * vx + vy * vy or 1.0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            t = ((x - xa) * vx + (y - ya) * vy) / vv
            t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
            d = math.hypot(x - (xa + vx * t), y - (ya + vy * t)) - width / 2.0
            a = cover(d, soft) * alpha
            if a > 0.0:
                put(x, y, color, a)


def poly(points, color, alpha=1.0, soft=2.0, grad=None):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0 = max(0, int(min(xs) - soft - 2))
    x1 = min(W - 1, int(max(xs) + soft + 2))
    y0 = max(0, int(min(ys) - soft - 2))
    y1 = min(H - 1, int(max(ys) + soft + 2))
    n = len(points)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            inside = False
            dmin = 1e9
            for i in range(n):
                xa, ya = points[i]
                xb, yb = points[(i + 1) % n]
                if (ya > y) != (yb > y):
                    xin = xa + (y - ya) * (xb - xa) / (yb - ya)
                    if x < xin:
                        inside = not inside
                vx = xb - xa
                vy = yb - ya
                vv = vx * vx + vy * vy or 1.0
                t = ((x - xa) * vx + (y - ya) * vy) / vv
                t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
                dd = math.hypot(x - (xa + vx * t), y - (ya + vy * t))
                if dd < dmin:
                    dmin = dd
            d = -dmin if inside else dmin
            a = cover(d, soft) * alpha
            if a > 0.0:
                c = grad(x, y) if grad else color
                put(x, y, c, a)


def arc(cx, cy, r, a0, a1, width, color, alpha=1.0, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * max(r, ry) / 6.0))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(t), cy + ry * math.sin(t))
        if prev is not None:
            seg(prev[0], prev[1], p[0], p[1], width, color, alpha)
        prev = p


def blob(cx, cy, rx, ry, wobble, seed, color, alpha=1.0, grad=None):
    pts = []
    for i in range(28):
        t = i / 28.0 * math.tau
        w = 1.0 + wobble * math.sin(t * 3 + seed) \
            + wobble * 0.6 * math.sin(t * 5 + seed * 2.7) \
            + wobble * 0.35 * math.sin(t * 8 + seed * 5.1)
        pts.append((cx + rx * w * math.cos(t), cy + ry * w * math.sin(t)))
    poly(pts, color, alpha, 2.5, grad)


# Palette
TEAL_D = (23, 58, 54)
TEAL = (38, 96, 84)
TEAL_L = (74, 138, 116)
CREAM = (247, 227, 194)
WARM = (255, 214, 150)
WOOD = (138, 90, 51)
WOOD_D = (104, 64, 36)
ORANGE = (232, 137, 58)
ORANGE_L = (247, 171, 92)
ORANGE_D = (185, 95, 30)
STRIPE = (160, 76, 24)
PINK = (232, 140, 160)
RED = (198, 47, 59)
RED_D = (148, 30, 42)
COFFEE = (74, 36, 16)
COFFEE_L = (138, 75, 34)
INK = (38, 26, 20)


def background():
    for y in range(H):
        t = y / H
        if y < 700:
            c = mix(TEAL_D, TEAL, y / 700.0)
            glow = max(0.0, 1.0 - abs(y - 260) / 420.0) * 0.16
            c = mix(c, TEAL_L, glow)
        else:
            c = mix(WOOD, WOOD_D, (y - 700) / 324.0)
        i = y * W * 3
        row = bytes((clamp(c[0]), clamp(c[1]), clamp(c[2]))) * W
        px[i:i + W * 3] = row
    # warm radial glow behind the cat so the silhouette pops
    ellipse(390, 400, 430, 400, WARM, 0.20, soft=180)
    ellipse(830, 250, 330, 300, WARM, 0.16, soft=160)
    # window, top right, morning light
    rrect(838, 252, 152, 196, 14, (240, 226, 196))
    rrect(838, 252, 134, 178, 10, (250, 226, 168))
    rrect(838, 252, 134, 178, 10, (255, 240, 198), 0.55,
          grad=lambda x, y, u, v: mix((255, 244, 205), (196, 222, 226),
                                       max(0.0, min(1.0, (v + 1) / 2))))
    ellipse(900, 150, 52, 52, (255, 250, 220), 0.9, soft=26)
    seg(838, 78, 838, 428, 13, (240, 226, 196))
    seg(708, 252, 968, 252, 13, (240, 226, 196))
    # little plant silhouettes on the sill
    for cx, s in ((752, 1.0), (930, 0.8)):
        poly([(cx - 26 * s, 428), (cx + 26 * s, 428),
              (cx + 18 * s, 392), (cx - 18 * s, 392)], (172, 84, 52))
        for k in range(7):
            ang = -math.pi / 2 + (k - 3) * 0.34
            seg(cx, 396, cx + 44 * s * math.cos(ang),
                396 + 44 * s * math.sin(ang), 7 * s, (52, 110, 66), 0.95)
    # light rays slanting from the window across the table
    poly([(700, 120), (985, 90), (760, 760), (430, 760)], WARM, 0.10, 60)
    poly([(760, 300), (985, 280), (900, 820), (620, 820)], WARM, 0.08, 60)
    # shelf with jars, top left
    rrect(150, 196, 150, 11, 5, WOOD_D)
    rrect(150, 204, 150, 5, 3, shade(WOOD_D, 0.7))
    jars = [(62, 52, 74, (214, 164, 96)), (128, 42, 58, (168, 196, 188)),
            (188, 58, 86, (222, 120, 92)), (252, 40, 54, (240, 214, 160))]
    for cx, hw, hh, col in jars:
        rrect(cx, 196 - hh, hw // 2, hh, 9, col, 0.92)
        rrect(cx, 196 - 2 * hh - 4, hw // 2 - 4, 8, 4, shade(col, 0.72), 0.95)
        rrect(cx - hw // 4, 196 - hh, 7, hh - 12, 4, (255, 255, 255), 0.28)
    # tilted picture frame: the room itself looks startled
    rrect(596, 150, 84, 64, 8, (240, 226, 196), rot=0.10)
    rrect(596, 150, 68, 48, 6, (150, 196, 200), rot=0.10)
    ellipse(566, 132, 26, 20, (255, 240, 190), 0.9, rot=0.10)
    poly([(540, 188), (596, 140), (632, 176), (660, 150), (668, 192)],
         (84, 138, 104), 0.9)
    # hanging pans, soft shapes on the wall
    for cx, cy, r in ((92, 330, 46), (196, 368, 36)):
        seg(cx, cy - r - 44, cx, cy - r, 7, (60, 66, 66), 0.8)
        ellipse(cx, cy, r, r, (96, 108, 112), 0.85)
        ellipse(cx, cy, r - 12, r - 12, (128, 142, 146), 0.85)
        ellipse(cx - r // 3, cy - r // 3, r // 4, r // 5,
                (255, 255, 255), 0.30, soft=10)
    # table planks with perspective seams and a front edge
    for k in range(6):
        y = 716 + k * 52
        seg(0, y, W, y - 14, 4, shade(WOOD_D, 0.78), 0.55)
    for k in range(5):
        x = 90 + k * 215
        seg(x, 702, x - 70, H, 4, shade(WOOD_D, 0.82), 0.4)
    rrect(512, 700, 540, 10, 5, shade(WOOD, 1.22), 0.8)
    # scattered soft bokeh dust in the light
    for i in range(46):
        hx = (i * 173 + 61) % 1000 + 12
        hy = (i * 271 + 37) % 640 + 24
        r = 3 + (i * 7) % 9
        ellipse(hx, hy, r, r, WARM, 0.10 + (i % 4) * 0.035, soft=r)


def cat_body():
    # soft contact shadow
    ellipse(392, 938, 330, 62, (40, 22, 12), 0.42, soft=42)
    # tail curled neatly around the front paws, tip near the spill
    arc(398, 742, 224, math.radians(24), math.radians(156), 54, ORANGE)
    arc(398, 742, 224, math.radians(24), math.radians(156), 54, ORANGE_D,
         0.22)
    for k in range(5):
        t = math.radians(44 + k * 22)
        x = 398 + 224 * math.cos(t)
        y = 742 + 224 * math.sin(t)
        seg(x - 7, y - 24, x + 7, y + 24, 14, STRIPE, 0.7)
    ellipse(612, 838, 38, 28, ORANGE_L, rot=0.5)
    # haunches and pear-shaped sitting body
    ellipse(196, 822, 128, 150, ORANGE, rot=0.28,
            grad=lambda x, y, u, v: mix(ORANGE_D, ORANGE_L,
                                         max(0.0, min(1.0, 0.62 - u * 0.4 - v * 0.3))))
    ellipse(588, 822, 128, 150, ORANGE, rot=-0.28,
            grad=lambda x, y, u, v: mix(ORANGE_D, ORANGE_L,
                                         max(0.0, min(1.0, 0.55 + u * 0.25 - v * 0.3))))
    ellipse(392, 726, 238, 272, ORANGE,
            grad=lambda x, y, u, v: mix(ORANGE_D, ORANGE_L,
                                         max(0.0, min(1.0, 0.66 - abs(u) * 0.34 - v * 0.22))))
    # side stripes on the body
    for side in (-1, 1):
        for k in range(4):
            y = 640 + k * 74
            x = 392 + side * (196 - k * 14)
            seg(x, y, x - side * 52, y + 26, 17, STRIPE, 0.55)
    # cream chest bib
    ellipse(392, 742, 118, 196, CREAM,
            grad=lambda x, y, u, v: mix((232, 205, 168), (252, 240, 216),
                                         max(0.0, min(1.0, 0.7 - abs(u) * 0.4))))
    # prim front legs, pressed together like a statue
    for cx in (330, 454):
        rrect(cx, 824, 47, 128, 44, ORANGE_L,
              grad=lambda x, y, u, v: mix(ORANGE, ORANGE_L,
                                           max(0.0, min(1.0, 0.75 - abs(u) * 0.5))))
        for k in range(3):
            seg(cx - 34, 742 + k * 46, cx + 34, 734 + k * 46, 12,
                STRIPE, 0.5)
    # neat front paws with toe lines
    for cx in (322, 462):
        ellipse(cx, 944, 66, 34, CREAM)
        ellipse(cx, 936, 60, 28, (252, 240, 216))
        for dx in (-24, 0, 24):
            seg(cx + dx, 924, cx + dx, 948, 5, (196, 158, 118), 0.8)
    # one paw turned outward, coffee-stained pad facing the viewer:
    # the evidence the face is denying
    ellipse(580, 916, 62, 52, CREAM, rot=-0.5)
    ellipse(584, 922, 30, 24, (206, 128, 128), rot=-0.5)
    ellipse(584, 922, 30, 24, COFFEE, 0.45, rot=-0.5)
    for dx, dy in ((-38, -30), (-14, -44), (14, -44), (38, -28)):
        ellipse(584 + dx, 916 + dy, 13, 16, (214, 138, 138), rot=-0.3)
        ellipse(584 + dx, 916 + dy, 13, 16, COFFEE, 0.35, rot=-0.3)


def cat_head():
    cx, cy = 392, 372
    # ears, tall and alert, with pink inners and tufts
    poly([(cx - 196, cy - 96), (cx - 178, cy - 318), (cx - 40, cy - 168)],
         ORANGE_D)
    poly([(cx + 196, cy - 96), (cx + 178, cy - 318), (cx + 40, cy - 168)],
         ORANGE_D)
    poly([(cx - 168, cy - 122), (cx - 160, cy - 262), (cx - 76, cy - 160)],
         PINK)
    poly([(cx + 168, cy - 122), (cx + 160, cy - 262), (cx + 76, cy - 160)],
         PINK)
    poly([(cx - 150, cy - 150), (cx - 146, cy - 222), (cx - 104, cy - 162)],
         shade(PINK, 0.82))
    poly([(cx + 150, cy - 150), (cx + 146, cy - 222), (cx + 104, cy - 162)],
         shade(PINK, 0.82))
    for side in (-1, 1):
        for k in range(3):
            seg(cx + side * 168, cy - 300 + k * 8,
                cx + side * (196 + k * 10), cy - 332 + k * 14,
                5, ORANGE_D, 0.8)
    # huge round head filling the frame: the denial is the subject
    ellipse(cx, cy, 252, 228, ORANGE,
            grad=lambda x, y, u, v: mix(ORANGE_D, ORANGE_L,
                                         max(0.0, min(1.0, 0.72 - abs(u) * 0.30 - v * 0.26))))
    # cheek fluff tufts
    for side in (-1, 1):
        for k in range(3):
            y = cy + 40 + k * 52
            poly([(cx + side * 218, y - 30), (cx + side * 292, y + 6),
                  (cx + side * 214, y + 34)], ORANGE)
    # forehead tabby stripes
    for k, dx in enumerate((-96, -48, 0, 48, 96)):
        seg(cx + dx, cy - 214 + abs(dx) // 4, cx + dx, cy - 138,
            17, STRIPE, 0.72)
    # cheek stripes sweeping back
    for side in (-1, 1):
        for k in range(3):
            y = cy + 6 + k * 44
            seg(cx + side * 150, y, cx + side * 232, y - 14, 14,
                STRIPE, 0.55)
    # cream muzzle
    ellipse(cx, cy + 118, 128, 88, CREAM,
            grad=lambda x, y, u, v: mix((236, 210, 172), (253, 242, 220),
                                         max(0.0, min(1.0, 0.75 - abs(u) * 0.4))))
    ellipse(cx - 58, cy + 104, 62, 52, (253, 242, 220))
    ellipse(cx + 58, cy + 104, 62, 52, (253, 242, 220))
    # enormous innocent eyes, pupils dilated, locked on the viewer
    for side in (-1, 1):
        ex = cx + side * 98
        ey = cy - 18
        ellipse(ex, ey, 70, 80, (255, 252, 240))
        ellipse(ex, ey, 58, 70, (63, 158, 77),
                grad=lambda x, y, u, v: mix((28, 104, 52), (126, 205, 110),
                                             max(0.0, min(1.0, 0.65 - v * 0.45 - u * 0.2))))
        ellipse(ex, ey + 4, 34, 52, (16, 14, 12))
        ellipse(ex - 18, ey - 30, 15, 19, (255, 255, 255), 0.95)
        ellipse(ex + 20, ey + 26, 8, 10, (255, 255, 255), 0.75)
        # raised brow ridge and upper lid line sell the innocence
        arc(ex, ey - 16, 76, math.radians(196), math.radians(344), 13,
            STRIPE, 0.85, ry=86)
        arc(ex, ey - 58, 62, math.radians(205), math.radians(335), 10,
            ORANGE_D, 0.65, ry=40)
    # tiny pink nose and a small, flat, butter-would-not-melt mouth
    poly([(cx - 30, cy + 74), (cx + 30, cy + 74), (cx, cy + 108)],
         (226, 110, 128))
    ellipse(cx, cy + 80, 30, 13, (238, 140, 156))
    seg(cx, cy + 106, cx, cy + 126, 6, (150, 96, 84), 0.9)
    arc(cx - 26, cy + 118, 27, math.radians(18), math.radians(158), 7,
        (150, 96, 84), 0.95, ry=20)
    arc(cx + 26, cy + 118, 27, math.radians(22), math.radians(162), 7,
        (150, 96, 84), 0.95, ry=20)
    # whiskers, stiff with outrage at the accusation
    for side in (-1, 1):
        for k in range(4):
            y = cy + 78 + k * 24
            seg(cx + side * 86, y, cx + side * (300 + (k % 2) * 26),
                y - 34 + k * 22, 5, (255, 250, 238), 0.9)
    # one coffee droplet on the chin: the tell
    seg(cx + 34, cy + 138, cx + 44, cy + 168, 7, COFFEE, 0.85)
    ellipse(cx + 44, cy + 176, 11, 16, COFFEE)
    ellipse(cx + 40, cy + 168, 4, 6, COFFEE_L)
    ellipse(cx + 30, cy + 214, 7, 10, COFFEE, 0.85)


FONT = {
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    " ": ("00000",) * 7,
}


def mug_text(cx, cy, rot):
    lines = ("NOT", "ME")
    cell = 10
    cr = math.cos(rot)
    sr = math.sin(rot)
    for row, text in enumerate(lines):
        width = len(text) * 6 * cell
        for n, ch in enumerate(text):
            glyph = FONT[ch]
            for gy in range(7):
                for gx in range(5):
                    if glyph[gy][gx] != "1":
                        continue
                    lx = -width / 2 + (n * 6 + gx) * cell
                    ly = (row * 8.6 + gy - 7.8) * cell
                    x = cx + lx * cr - ly * sr
                    y = cy + lx * sr + ly * cr
                    rrect(x, y, cell * 0.52, cell * 0.52, 3, RED_D, rot=rot)


def spill_and_props():
    # glossy coffee river pouring from the mug toward the viewer,
    # kept low and right so the prim front paws stay visible
    blob(618, 934, 312, 76, 0.16, 1.3, COFFEE,
         grad=lambda x, y: mix(COFFEE, COFFEE_L,
                               max(0.0, min(1.0, (y - 860) / 170.0))))
    blob(580, 922, 222, 48, 0.18, 4.1, COFFEE_L, 0.55)
    blob(492, 910, 118, 26, 0.2, 2.2, (176, 104, 52), 0.5)
    # bright specular streaks on the wet surface
    arc(470, 900, 170, math.radians(196), math.radians(322), 9,
        (255, 226, 180), 0.5, ry=42)
    arc(640, 922, 120, math.radians(205), math.radians(330), 7,
        (255, 226, 180), 0.42, ry=34)
    arc(330, 930, 90, math.radians(200), math.radians(320), 6,
        (255, 226, 180), 0.38, ry=26)
    # splatter droplets flung across the table
    drops = [(86, 842, 13), (120, 900, 9), (64, 952, 16), (884, 884, 12),
             (926, 830, 9), (820, 946, 14), (668, 760, 8), (700, 806, 10),
             (140, 820, 8), (958, 918, 10)]
    for x, y, r in drops:
        ellipse(x, y, r, r * 0.72, COFFEE, 0.92)
        ellipse(x - r // 3, y - r // 4, r // 3, r // 4, COFFEE_L, 0.8)
    # wet paw-print trail leading from the mug straight to the cat
    prints = [(688, 848, 0.5, 0.95), (612, 884, 0.2, 0.85),
              (540, 850, -0.2, 0.75), (472, 888, 0.15, 0.62),
              (612, 946, 0.4, 0.8)]
    for x, y, rot, a in prints:
        ellipse(x, y, 21, 16, COFFEE, a, rot=rot)
        for dx, dy in ((-24, -14), (-8, -22), (9, -22), (25, -13)):
            ellipse(x + dx, y + dy, 8, 10, COFFEE, a, rot=rot)
    # spoon flung aside into the foreground, sugar cubes, beans
    seg(806, 972, 928, 916, 15, (196, 204, 208))
    ellipse(792, 978, 42, 26, (214, 222, 226), rot=-0.42)
    ellipse(792, 978, 30, 17, (164, 176, 182), rot=-0.42)
    ellipse(784, 970, 13, 7, (255, 255, 255), 0.65, rot=-0.42)
    for x, y, rot, col in ((952, 700, 0.4, (250, 246, 238)),
                           (906, 664, -0.3, (244, 236, 224)),
                           (964, 756, 0.9, (196, 148, 104))):
        rrect(x, y, 27, 27, 7, col, rot=rot)
        rrect(x - 6, y - 8, 16, 12, 6, (255, 255, 255), 0.5, rot=rot)
    for x, y, rot in ((96, 946, 0.6), (152, 982, -0.4), (916, 724, 1.1),
                      (70, 884, 0.2), (700, 700, -0.8)):
        ellipse(x, y, 17, 12, (92, 52, 28), rot=rot)
        seg(x - 12 * math.cos(rot), y - 12 * math.sin(rot),
            x + 12 * math.cos(rot), y + 12 * math.sin(rot),
            4, (56, 30, 16), 0.9)


def mug():
    # lying on its side, mouth down-left pouring into the spill,
    # base kicked up to the right, handle arched over the top
    cx, cy, rot = 772, 806, math.radians(-17)
    ellipse(786, 928, 210, 42, (40, 22, 12), 0.4, soft=34)
    cr = math.cos(rot)
    sr = math.sin(rot)

    def local(lx, ly):
        return (cx + lx * cr - ly * sr, cy + lx * sr + ly * cr)

    # handle: a half-ring rising from the upper side near the base
    hx, hy = local(96, -96)
    arc(hx, hy, 66, math.radians(178), math.radians(362), 30, RED_D,
        ry=78)
    arc(hx, hy, 66, math.radians(178), math.radians(362), 17, RED, ry=78)
    # body of the toppled mug
    rrect(cx, cy, 152, 102, 34, RED, rot=rot,
          grad=lambda x, y, u, v: mix(RED_D, (226, 82, 92),
                                       max(0.0, min(1.0, 0.72 - abs(v) * 0.55))))
    # cream band carrying the denial, text along the mug axis
    bx, by = local(10, 0)
    rrect(bx, by, 118, 102, 30, CREAM, rot=rot)
    rrect(bx, by, 118, 102, 30, (255, 246, 226), 0.5, rot=rot)
    mug_text(bx, by, rot)
    # glossy highlight running along the ceramic
    hx2, hy2 = local(-96, -70)
    hx3, hy3 = local(110, -70)
    seg(hx2, hy2, hx3, hy3, 18, (255, 255, 255), 0.30)
    # open mouth at the low end: cream rim, dark coffee still inside
    mx, my = local(-152, 0)
    ellipse(mx, my, 42, 102, CREAM, rot=rot)
    ellipse(mx, my, 33, 88, (238, 220, 196), rot=rot)
    ix, iy = local(-146, 8)
    ellipse(ix, iy, 27, 78, COFFEE, rot=rot)
    ellipse(ix - 6, iy - 22, 12, 36, COFFEE_L, 0.85, rot=rot)
    # coffee dribble running from the mouth down to the table
    dx1, dy1 = local(-146, 62)
    dx2, dy2 = local(-118, 118)
    seg(dx1, dy1, dx2, dy2, 16, COFFEE, 0.92)
    ellipse(dx2, dy2, 14, 18, COFFEE, 0.95)
    # steam curls rising off the fresh spill
    for sx, sy, ph in ((648, 812, 0.0), (724, 700, 2.1), (560, 846, 4.0)):
        prev = None
        for i in range(25):
            t = i / 24.0
            x = sx + 30 * math.sin(t * 5.2 + ph) * (0.4 + t)
            y = sy - t * 150
            if prev is not None:
                seg(prev[0], prev[1], x, y, 13 - t * 5, (255, 248, 232),
                    0.42 * (1.0 - t * 0.7))
            prev = (x, y)


def front_paws():
    # redrawn over the spill edge so the prim pose reads clearly
    for cx in (322, 462):
        ellipse(cx, 944, 66, 34, CREAM)
        ellipse(cx, 936, 60, 28, (252, 240, 216))
        for dx in (-24, 0, 24):
            seg(cx + dx, 924, cx + dx, 948, 5, (196, 158, 118), 0.8)


def finish():
    # gentle vignette only; grain would bloat the PNG past its size cap
    for y in range(H):
        dy = (y - 500) / 720.0
        base = y * W * 3
        for x in range(W):
            dx = (x - 512) / 720.0
            r2 = dx * dx + dy * dy
            f = 1.0 - 0.30 * max(0.0, r2 - 0.42)
            i = base + x * 3
            px[i] = clamp(px[i] * f)
            px[i + 1] = clamp(px[i + 1] * f)
            px[i + 2] = clamp(px[i + 2] * f)


def write_png(path):
    # per-row adaptive PNG filters keep smooth gradients small
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for y in range(H):
        row = bytes(px[y * stride:(y + 1) * stride])
        cands = []
        sub = bytearray(stride)
        up = bytearray(stride)
        avg = bytearray(stride)
        pae = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            above = prev[i]
            corner = prev[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 255
            up[i] = (row[i] - above) & 255
            avg[i] = (row[i] - (left + above) // 2) & 255
            p = left + above - corner
            pa = abs(p - left)
            pb = abs(p - above)
            pc = abs(p - corner)
            pred = left if pa <= pb and pa <= pc else \
                above if pb <= pc else corner
            pae[i] = (row[i] - pred) & 255
        for kind, data in ((0, row), (1, bytes(sub)), (2, bytes(up)),
                           (3, bytes(avg)), (4, bytes(pae))):
            score = sum(b if b < 128 else 256 - b for b in data)
            cands.append((score, kind, data))
        cands.sort(key=lambda c: c[0])
        raw.append(cands[0][1])
        raw.extend(cands[0][2])
        prev = row

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    background()
    cat_body()
    cat_head()
    spill_and_props()
    front_paws()
    mug()
    finish()
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out, exist_ok=True)
    write_png(os.path.join(out, "entry.png"))


if __name__ == "__main__":
    main()
