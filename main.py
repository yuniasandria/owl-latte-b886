#!/usr/bin/env python3
"""Sleepy owl barista pouring a crooked-heart latte.

Original storybook illustration drawn programmatically with the Python
standard library only. Writes one 1024x1024 PNG to the output directory
named by MAKEFUN_OUTPUT_DIR (or ENTRY_OUT), defaulting to /output.
"""
import math
import os
import struct
import zlib

W = H = 1024
PIX = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend_px(x, y, color, a):
    if a <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        PIX[i:i + 3] = bytes(color)
    else:
        ia = 1.0 - a
        PIX[i] = clamp(PIX[i] * ia + color[0] * a)
        PIX[i + 1] = clamp(PIX[i + 1] * ia + color[1] * a)
        PIX[i + 2] = clamp(PIX[i + 2] * ia + color[2] * a)


def span(y, x0, x1, color, a=1.0):
    """Fill one row from x0 to x1 (floats) with edge anti-aliasing."""
    if y < 0 or y >= H or x1 <= x0:
        return
    ix0 = max(0, int(math.floor(x0)))
    ix1 = min(W - 1, int(math.ceil(x1)) - 1)
    if ix1 < ix0:
        return
    if a >= 1.0 and ix1 - ix0 > 2:
        lo = ix0 + (1 if x0 - ix0 > 0.02 else 0)
        hi = ix1 - (1 if ix1 + 1 - x1 > 0.02 else 0)
        if hi >= lo:
            i = (y * W + lo) * 3
            PIX[i:i + (hi - lo + 1) * 3] = bytes(color) * (hi - lo + 1)
        if lo > ix0:
            blend_px(ix0, y, color, a * (ix0 + 1 - x0))
        if hi < ix1:
            blend_px(ix1, y, color, a * (x1 - ix1))
    else:
        for x in range(ix0, ix1 + 1):
            cov = min(x + 1.0, x1) - max(float(x), x0)
            if cov > 0:
                blend_px(x, y, color, a * min(1.0, cov))


def ellipse(cx, cy, rx, ry, color, a=1.0, rot=0.0):
    if rx <= 0 or ry <= 0:
        return
    if rot == 0.0:
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(H - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            span(y, cx - dx, cx + dx, color, a)
        return
    cr, sr = math.cos(rot), math.sin(rot)
    ex = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
    ey = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
    y0 = max(0, int(math.floor(cy - ey)))
    y1 = min(H - 1, int(math.ceil(cy + ey)))
    # Quadratic form of the rotated ellipse, solved per row.
    A = (cr / rx) ** 2 + (sr / ry) ** 2
    B = 2.0 * cr * sr * (1.0 / rx ** 2 - 1.0 / ry ** 2)
    C = (sr / rx) ** 2 + (cr / ry) ** 2
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        disc = (B * dy) ** 2 - 4.0 * A * (C * dy * dy - 1.0)
        if disc <= 0:
            continue
        root = math.sqrt(disc)
        span(y, cx + (-B * dy - root) / (2 * A), cx + (-B * dy + root) / (2 * A), color, a)


def polygon(points, color, a=1.0):
    ys = [p[1] for p in points]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        nodes = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                nodes.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], color, a)


def capsule(p1, p2, r, color, a=1.0):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * r, dx / length * r
    polygon([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
             (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color, a)
    ellipse(p1[0], p1[1], r, r, color, a)
    ellipse(p2[0], p2[1], r, r, color, a)


def polyline(points, r, color, a=1.0):
    for i in range(len(points) - 1):
        capsule(points[i], points[i + 1], r, color, a)


def arc_points(cx, cy, rx, ry, a0, a1, steps=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
             cy + ry * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]


def bezier(p0, p1, p2, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def rrect(x0, y0, x1, y1, r, color, a=1.0):
    polygon([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
              (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)], color, a)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x1 - r, y1 - r), (x0 + r, y1 - r)):
        ellipse(cx, cy, r, r, color, a)
    span_rows(y0, y1, x0 + r, x1 - r, color, a)


def span_rows(y0, y1, x0, x1, color, a=1.0):
    for y in range(max(0, int(y0)), min(H - 1, int(y1)) + 1):
        span(y, x0, x1, color, a)


def vgrad(y0, y1, top, bottom, x0=0, x1=W):
    for y in range(max(0, int(y0)), min(H - 1, int(y1)) + 1):
        t = (y - y0) / max(1.0, y1 - y0)
        c = tuple(clamp(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        span(y, x0, x1, c)


def heart(cx, cy, s, color, a=1.0, tilt=0.0, lop=1.0, squash=1.0):
    """Parametric heart; lop > 1 fattens the left lobe and starves the right."""
    pts = []
    for i in range(72):
        t = 2.0 * math.pi * i / 72
        x = 16.0 * math.sin(t) ** 3
        y = 13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)
        x = x * (lop if x < 0 else 2.0 - lop)
        px, py = x * s / 16.0, -y * s / 16.0 * squash
        cr, sr = math.cos(tilt), math.sin(tilt)
        pts.append((cx + px * cr - py * sr, cy + px * sr + py * cr))
    polygon(pts, color, a)


def sparkle(cx, cy, s, color, a=1.0):
    polygon([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
             (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
             (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
             (cx - s * 0.22, cy - s * 0.22)], color, a)


def zed(cx, cy, s, r, color, a=1.0):
    polyline([(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s), (cx + s, cy + s)], r, color, a)


# Palette
INK = (74, 44, 32)
CREAM = (255, 243, 222)
FOAM = (255, 250, 238)
BROWN = (146, 92, 58)
BROWN_D = (110, 66, 40)
BROWN_L = (178, 122, 80)
TEAL = (38, 128, 122)
TEAL_D = (26, 96, 94)
CORAL = (214, 84, 66)
CORAL_D = (178, 60, 48)
COFFEE = (92, 52, 30)
COFFEE_L = (128, 78, 44)
GOLD = (244, 178, 84)
PINK = (244, 150, 138)
STEEL = (196, 206, 214)
STEEL_D = (140, 154, 166)
WHITE = (255, 255, 255)


def draw(variant):
    night = variant == "B"
    minimal = variant == "C"
    owl_x = 404 if night else 428
    mug_x = 648 if night else 736
    mug_s = 1.12 if night else 1.0
    apron = CORAL if night else TEAL
    apron_d = CORAL_D if night else TEAL_D

    # --- cafe wall ---
    if night:
        vgrad(0, H, (38, 48, 84), (24, 30, 58))
    elif minimal:
        vgrad(0, H, (250, 238, 214), (244, 220, 182))
    else:
        vgrad(0, H, (250, 231, 196), (238, 199, 148))
    # soft vignette glow behind the owl
    ellipse(owl_x, 470, 430, 430, (255, 240, 205) if not night else (70, 84, 130), 0.35)
    ellipse(owl_x, 470, 300, 300, (255, 246, 220) if not night else (86, 100, 146), 0.30)

    if not minimal:
        # arched window with dawn (or moon) on the left
        wx = 92 if not night else 96
        rrect(wx - 14, 96, wx + 268, 586, 120, INK)
        rrect(wx, 110, wx + 254, 572, 108, (252, 196, 128) if not night else (52, 66, 112))
        for y in range(110, 573):
            t = (y - 110) / 462.0
            if night:
                c = tuple(clamp((52, 66, 112)[i] + ((30, 40, 78)[i] - (52, 66, 112)[i]) * t) for i in range(3))
            else:
                c = tuple(clamp((255, 214, 150)[i] + ((246, 150, 104)[i] - (255, 214, 150)[i]) * t) for i in range(3))
            # keep inside the arch: narrow the span near the rounded top
            inset = 0
            if y < 218:
                d = (218 - y) / 108.0
                inset = 127 - 127 * math.sqrt(max(0.0, 1.0 - d * d))
            span(y, wx + inset, wx + 254 - inset, c)
        if night:
            ellipse(wx + 178, 196, 40, 40, (246, 238, 205))
            ellipse(wx + 160, 184, 34, 34, (44, 56, 98))
            for sx, sy in ((50, 170), (96, 250), (210, 300), (60, 360), (190, 150)):
                sparkle(wx + sx, sy, 9, (255, 246, 210), 0.9)
        else:
            ellipse(wx + 127, 430, 74, 74, (255, 226, 150))
            ellipse(wx + 127, 430, 56, 56, (255, 240, 186))
            polygon([(wx, 572), (wx + 90, 452), (wx + 180, 540), (wx + 254, 470),
                     (wx + 254, 572)], (196, 120, 88))
            polygon([(wx, 572), (wx + 70, 500), (wx + 170, 572)], (164, 96, 72))
        capsule((wx + 127, 112), (wx + 127, 572), 7, INK)
        capsule((wx + 2, 348), (wx + 252, 348), 7, INK)
        # hanging lamp, top right
        capsule((838, 0), (838, 120), 5, INK)
        ellipse(838, 238, 150, 120, (255, 214, 140), 0.28)
        polygon([(778, 196), (898, 196), (862, 118), (814, 118)], TEAL_D if not night else GOLD)
        ellipse(838, 196, 60, 14, INK)
        ellipse(838, 202, 34, 20, (255, 232, 170))
        # little shelf with jars
        if not night:
            rrect(700, 330, 952, 348, 6, BROWN_D)
            rrect(726, 262, 782, 330, 10, (222, 160, 110))
            rrect(726, 262, 782, 284, 10, BROWN_D)
            ellipse(754, 306, 16, 16, COFFEE)
            rrect(806, 282, 850, 330, 8, TEAL)
            rrect(806, 282, 850, 298, 8, TEAL_D)
            ellipse(902, 316, 30, 22, CORAL)
            for ang in (-0.9, -0.4, 0.1, 0.6):
                capsule((902, 300), (902 + 44 * math.sin(ang), 300 - 52 * math.cos(ang)), 7, (86, 150, 92))

    # --- owl body ---
    ox, oy = owl_x, 566
    # tail feathers peeking left
    for i, ang in enumerate((2.55, 2.85, 3.15)):
        tx = ox + 215 * math.cos(ang)
        ty = oy + 235 * math.sin(ang) + 60
        capsule((ox - 150, oy + 190), (tx, ty), 26 - i * 3, BROWN_D)
    ellipse(ox, oy + 8, 238, 268, INK)                 # outline
    ellipse(ox, oy, 228, 258, BROWN)
    ellipse(ox - 60, oy - 120, 150, 150, BROWN_L, 0.45)  # light
    # ruffled ear tufts
    for sgn in (-1, 1):
        base_x = ox + sgn * 150
        for i in range(3):
            tip_x = base_x + sgn * (66 - i * 26)
            tip_y = oy - 330 + i * 34
            polygon([(base_x - sgn * 34, oy - 196 + i * 10),
                     (base_x + sgn * 40, oy - 210 + i * 16),
                     (tip_x, tip_y)], BROWN_D if i % 2 else BROWN)
    # stray ruffled feathers on top
    for dx, dy, ln in ((-30, -258, 54), (14, -268, 66), (56, -250, 44)):
        capsule((ox + dx, oy + dy + 30), (ox + dx + 16, oy + dy - ln + 30), 11, BROWN_D)
    # face disc
    ellipse(ox, oy - 118, 162, 144, CREAM)
    ellipse(ox, oy - 118, 178, 158, (0, 0, 0), 0.0)
    # cheek ruffles
    for sgn in (-1, 1):
        for i in range(3):
            cy = oy - 60 + i * 44
            polygon([(ox + sgn * 168, cy - 20), (ox + sgn * 206, cy + 6),
                     (ox + sgn * 164, cy + 26)], BROWN_L)
    # belly
    ellipse(ox, oy + 150, 150, 140, CREAM)
    for row in range(3):
        for col in range(-2, 3):
            fx = ox + col * 52 + (26 if row % 2 else 0)
            fy = oy + 96 + row * 46
            if (fx - ox) ** 2 / 140 ** 2 + (fy - oy - 150) ** 2 / 130 ** 2 < 0.82:
                polyline(arc_points(fx, fy, 24, 18, 0.15 * math.pi, 0.85 * math.pi, 14), 5, (222, 192, 152))

    # apron over the belly
    polygon([(ox - 128, oy + 66), (ox + 128, oy + 66), (ox + 158, oy + 268),
             (ox - 158, oy + 268)], apron)
    polygon([(ox - 128, oy + 66), (ox + 128, oy + 66), (ox + 134, oy + 104),
             (ox - 134, oy + 104)], apron_d)
    capsule((ox - 96, oy + 70), (ox - 128, oy - 34), 15, apron)   # straps
    capsule((ox + 96, oy + 70), (ox + 128, oy - 34), 15, apron)
    ellipse(ox - 104, oy + 84, 11, 11, GOLD)
    ellipse(ox + 104, oy + 84, 11, 11, GOLD)
    # pocket with a crooked stitched heart patch
    rrect(ox - 62, oy + 116, ox + 62, oy + 196, 14, apron_d)
    heart(ox, oy + 152, 32, FOAM, 1.0, tilt=0.32, lop=1.35)
    polyline([(ox - 62, oy + 130), (ox + 62, oy + 130)], 4, FOAM, 0.8)

    # --- face: one eye half-shut, one wide on the mug ---
    ex_l, ex_r, ey = ox - 82, ox + 82, oy - 138
    for ex in (ex_l, ex_r):
        ellipse(ex, ey, 62, 66, WHITE)
        ellipse(ex, ey, 62, 66, INK, 0.0)
    # wide eye (right) looking down toward the mug
    ellipse(ex_r + 14, ey + 16, 30, 34, (58, 36, 26))
    ellipse(ex_r + 24, ey + 2, 11, 13, WHITE)
    ellipse(ex_r + 2, ey + 30, 6, 7, WHITE, 0.85)
    polyline(arc_points(ex_r, ey - 4, 62, 66, math.pi * 1.08, math.pi * 1.92, 24), 8, INK)
    # half-shut eye (left): heavy lid, iris peeking low
    ellipse(ex_l + 8, ey + 34, 26, 28, (58, 36, 26))
    ellipse(ex_l + 16, ey + 22, 9, 10, WHITE)
    ellipse(ex_l, ey - 30, 64, 52, BROWN_L)
    ellipse(ex_l, ey - 42, 54, 40, BROWN)
    polyline([(ex_l - 64, ey - 6), (ex_l - 34, ey + 14), (ex_l + 30, ey + 26),
              (ex_l + 64, ey + 6)], 9, INK)
    for i in range(3):  # lashes on the heavy lid
        lx = ex_l - 38 + i * 36
        capsule((lx, ey + 16 + i * 4), (lx - 8, ey + 34 + i * 4), 5, INK)
    # sleepy brow over the wide eye, raised in earnest effort
    polyline(arc_points(ex_r, ey - 66, 52, 26, math.pi * 1.12, math.pi * 1.8, 20), 9, BROWN_D)
    # tiny open beak, concentrating
    polygon([(ox - 34, oy - 70), (ox + 34, oy - 70), (ox, oy - 26)], (240, 150, 62))
    ellipse(ox, oy - 42, 16, 12, (146, 72, 44))
    # blush
    ellipse(ox - 138, oy - 52, 34, 20, PINK, 0.75)
    ellipse(ox + 138, oy - 52, 34, 20, PINK, 0.75)
    # floating Zzz
    zed(ox - 238, oy - 316, 16, 7, TEAL if not night else GOLD, 0.95)
    zed(ox - 282, oy - 382, 24, 9, TEAL if not night else GOLD, 0.8)
    zed(ox - 332, oy - 462, 32, 11, TEAL if not night else GOLD, 0.6)

    # left wing raised, wiping a sleepy brow with a towel
    capsule((ox - 196, oy + 40), (ox - 258, oy - 116), 44, BROWN)
    capsule((ox - 258, oy - 116), (ox - 202, oy - 192), 38, BROWN)
    for i in range(3):
        capsule((ox - 196 + i * 6, oy - 196), (ox - 168 + i * 16, oy - 238 + i * 8), 13, BROWN_D)
    polygon([(ox - 268, oy - 128), (ox - 196, oy - 210), (ox - 150, oy - 168),
             (ox - 216, oy - 84)], FOAM)
    polyline([(ox - 240, oy - 116), (ox - 186, oy - 182)], 6, CORAL, 0.85)

    # --- counter front (owl stands behind it) ---
    vgrad(792, H, (150, 96, 60), (112, 68, 42))
    span_rows(792, 806, 0, W, (176, 120, 76))
    for x in range(64, W, 128):
        capsule((x, 820), (x, 1010), 4, (96, 58, 36), 0.7)
    ellipse(mug_x, 936, 250 * mug_s, 30, (70, 42, 26), 0.45)

    # --- right wing + milk pitcher, mid-pour ---
    px, py = mug_x - 6, 452 if not night else 420
    capsule((ox + 180, oy + 30), (px - 96, py + 66), 54, BROWN)
    capsule((px - 96, py + 66), (px - 52, py + 30), 44, BROWN)
    # pitcher body, tilted toward the mug
    tilt = 0.62
    def rotp(x, y):
        cr, sr = math.cos(tilt), math.sin(tilt)
        return (px + x * cr - y * sr, py + x * sr + y * cr)
    polygon([rotp(-64, -58), rotp(64, -58), rotp(48, 78), rotp(-48, 78)], STEEL)
    polygon([rotp(-64, -58), rotp(-18, -58), rotp(-26, 78), rotp(-48, 78)], (226, 234, 240))
    ellipse(*rotp(0, -58), 64, 17, STEEL_D, 1.0, tilt)
    ellipse(*rotp(0, -60), 52, 13, FOAM, 1.0, tilt)
    polygon([rotp(52, -52), rotp(104, -30), rotp(58, -6)], STEEL)      # spout
    polyline([rotp(-60, -34), rotp(-104, 6), rotp(-52, 52)], 13, STEEL_D)  # handle
    for i in range(3):  # wing-tip feathers gripping the handle
        fx, fy = rotp(-66, -6 + i * 22)
        capsule((fx, fy), (fx - 34, fy + 18), 12, BROWN_D)

    # --- the mug, foreground, with the crooked heart ---
    mx, my = mug_x, 700 if not night else 716
    mw, mh = 196 * mug_s, 118 * mug_s
    # handle
    polyline(arc_points(mx + mw - 6, my + 108 * mug_s, 74 * mug_s, 84 * mug_s,
                        -math.pi * 0.52, math.pi * 0.52, 36), 30 * mug_s, CORAL_D)
    polyline(arc_points(mx + mw - 6, my + 108 * mug_s, 74 * mug_s, 84 * mug_s,
                        -math.pi * 0.52, math.pi * 0.52, 36), 20 * mug_s, CORAL)
    # saucer
    ellipse(mx, my + mh * 2 - 6, mw + 58, 34, INK)
    ellipse(mx, my + mh * 2 - 14, mw + 52, 32, CREAM)
    ellipse(mx, my + mh * 2 - 16, mw - 30, 20, (238, 214, 182))
    # mug body
    polygon([(mx - mw, my), (mx + mw, my), (mx + mw - 34, my + mh * 2 - 26),
             (mx - mw + 34, my + mh * 2 - 26)], INK)
    polygon([(mx - mw + 8, my + 6), (mx + mw - 8, my + 6),
             (mx + mw - 40, my + mh * 2 - 32), (mx - mw + 40, my + mh * 2 - 32)], CORAL)
    polygon([(mx - mw + 8, my + 6), (mx - mw + 74, my + 6),
             (mx - mw + 92, my + mh * 2 - 32), (mx - mw + 40, my + mh * 2 - 32)],
            (232, 118, 98))
    # a wonky cream stripe the owl painted on the mug
    polyline([(mx - mw + 34, my + 146 * mug_s), (mx - 60, my + 136 * mug_s),
              (mx + 40, my + 148 * mug_s), (mx + mw - 48, my + 140 * mug_s)],
             9 * mug_s, CREAM, 0.85)
    # coffee surface
    ellipse(mx, my, mw, 64 * mug_s, INK)
    ellipse(mx, my - 4, mw - 10, 58 * mug_s, COFFEE)
    ellipse(mx - 40, my - 10, mw - 90, 40 * mug_s, COFFEE_L, 0.55)
    # THE crooked heart: one fat lobe, one starved lobe, leaning hard,
    # with a dribble tail escaping toward the rim
    heart(mx - 20, my - 4, 124 * mug_s, FOAM, 1.0, tilt=0.30, lop=1.42, squash=0.42)
    capsule((mx + 52 * mug_s, my + 26 * mug_s), (mx + 108 * mug_s, my + 36 * mug_s),
            9 * mug_s, FOAM)
    ellipse(mx + 122 * mug_s, my + 38 * mug_s, 12 * mug_s, 7 * mug_s, FOAM)
    ellipse(mx - 96 * mug_s, my - 26 * mug_s, 12 * mug_s, 7 * mug_s, FOAM, 0.9)
    ellipse(mx + 30 * mug_s, my - 40 * mug_s, 9 * mug_s, 6 * mug_s, FOAM, 0.85)

    # milk stream from spout to the heart, with splash droplets
    sx, sy = rotp(104, -30)
    stream = bezier((sx - 6, sy + 8), (sx + 34, (sy + my) / 2), (mx + 62 * mug_s, my - 30))
    for i in range(len(stream) - 1):
        r = 10 - 4 * i / len(stream)
        capsule((stream[i][0] + 5, stream[i][1] + 3),
                (stream[i + 1][0] + 5, stream[i + 1][1] + 3), r, (214, 196, 172), 0.7)
    for i in range(len(stream) - 1):
        r = 9 - 4 * i / len(stream)
        capsule(stream[i], stream[i + 1], r, FOAM)
    for dx, dy, r in ((96, -52, 9), (122, -34, 7), (44, -58, 7), (150, -12, 6)):
        ellipse(mx + dx * mug_s, my + dy * mug_s, r, r * 1.25, FOAM)
    # steam curls, one trying to be a heart and failing
    for base_x, phase in ((mx - 140 * mug_s, 0.0), (mx - 62 * mug_s, 1.4)):
        pts = []
        for i in range(30):
            t = i / 29.0
            pts.append((base_x + 30 * math.sin(phase + t * 5.2) * (0.4 + t),
                        my - 66 - t * 128))
        polyline(pts, 6, WHITE, 0.38)
    heart(mx + 150 * mug_s, my - 176, 30, WHITE, 0.5, tilt=0.5, lop=1.4)
    sparkle(mx - 190 * mug_s, my - 120, 20, GOLD, 0.95)
    sparkle(mx + 196 * mug_s, my - 210, 15, GOLD, 0.85)
    sparkle(ox + 292, oy - 348, 16, GOLD, 0.8)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += PIX[y * stride:(y + 1) * stride]
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    variant = os.environ.get("OWL_VARIANT", "A").upper()
    if variant not in ("A", "B", "C"):
        variant = "A"
    draw(variant)
    out_dir = (os.environ.get("MAKEFUN_OUTPUT_DIR")
               or os.environ.get("ENTRY_OUT") or "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
