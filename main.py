#!/usr/bin/env python3
"""Brewed to Perfection: A Sleepy Owl Barista's First Latte Art.

Draws a flat-vector style 1024x1024 PNG using only the Python standard
library: shapes are rasterised on a 2x supersampled canvas with scanline
spans, box-downsampled for anti-aliasing, and encoded as PNG by hand
(zlib + struct). No text appears anywhere in the image.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
H = SIZE * SS

# Palette (from the brief)
CREAM = (244, 235, 221)     # #F4EBDD background
SAGE = (168, 183, 154)      # #A8B79A counter / apron
ESPRESSO = (74, 51, 39)     # #4A3327 outlines
TERRACOTTA = (196, 106, 74)  # #C46A4A mug / heart / beak
MILK = (255, 248, 236)      # #FFF8EC
FEATHER = (139, 107, 79)    # #8B6B4F owl body
WING = (119, 86, 61)        # darker wing brown
MACHINE = (107, 74, 53)     # espresso machine body
LATTE = (243, 227, 194)     # latte surface
SHADOW = (217, 205, 187)    # #D9CDBB
SAGE_DARK = (147, 164, 135)
CHEEK = (217, 142, 106)

buf = bytearray(bytes(CREAM) * (W * H))


def span(y, x0, x1, color):
    """Fill one horizontal run on supersampled row y."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(W - 1, int(round(x1)))
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, x0 * SS, x1 * SS, color)


def ellipse(cx, cy, rx, ry, color):
    top = int((cy - ry) * SS)
    bottom = int((cy + ry) * SS)
    for y in range(top, bottom + 1):
        dy = (y / SS - cy) / ry
        if abs(dy) > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        span(y, (cx - dx) * SS, (cx + dx) * SS, color)


def outlined_ellipse(cx, cy, rx, ry, fill, line=8):
    ellipse(cx, cy, rx, ry, ESPRESSO)
    ellipse(cx, cy, rx - line / 2, ry - line / 2, fill)


def rounded_rect(x0, y0, x1, y1, r, color):
    top = int(y0 * SS)
    bottom = int(y1 * SS)
    for y in range(top, bottom + 1):
        fy = y / SS
        inset = 0.0
        if fy < y0 + r:
            d = (y0 + r - fy) / r
            inset = r - r * math.sqrt(max(0.0, 1.0 - d * d))
        elif fy > y1 - r:
            d = (fy - (y1 - r)) / r
            inset = r - r * math.sqrt(max(0.0, 1.0 - d * d))
        span(y, (x0 + inset) * SS, (x1 - inset) * SS, color)


def outlined_rounded_rect(x0, y0, x1, y1, r, fill, line=8):
    rounded_rect(x0, y0, x1, y1, r, ESPRESSO)
    h = line / 2
    rounded_rect(x0 + h, y0 + h, x1 - h, y1 - h, max(2, r - h), fill)


def polygon(points, color):
    ys = [p[1] for p in points]
    top = int(min(ys) * SS)
    bottom = int(max(ys) * SS)
    n = len(points)
    for y in range(top, bottom + 1):
        fy = y / SS
        nodes = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                t = (fy - y_a) / (y_b - y_a)
                nodes.append(x_a + t * (x_b - x_a))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i] * SS, nodes[i + 1] * SS, color)


def stamp(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def thick_polyline(points, width, color, closed=False):
    pts = list(points)
    if closed and pts:
        pts.append(pts[0])
    r = width / 2.0
    step = max(1.5, width / 4.0)
    for i in range(len(pts) - 1):
        x_a, y_a = pts[i]
        x_b, y_b = pts[i + 1]
        dist = math.hypot(x_b - x_a, y_b - y_a)
        count = max(1, int(dist / step))
        for k in range(count + 1):
            t = k / count
            stamp(x_a + t * (x_b - x_a), y_a + t * (y_b - y_a), r, color)


def outlined_polygon(points, fill, line=8):
    polygon(points, fill)
    thick_polyline(points, line, ESPRESSO, closed=True)


def arc_points(cx, cy, rx, ry, a0, a1, count=48):
    return [
        (cx + rx * math.cos(a0 + (a1 - a0) * i / count),
         cy + ry * math.sin(a0 + (a1 - a0) * i / count))
        for i in range(count + 1)
    ]


def bezier(p0, p1, p2, p3, count=40):
    pts = []
    for i in range(count + 1):
        t = i / count
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        pts.append((x, y))
    return pts


def draw():
    # --- background + counter -------------------------------------------
    rect(0, 0, SIZE, SIZE, CREAM)
    rect(0, 800, SIZE, SIZE, SAGE)
    thick_polyline([(0, 800), (SIZE, 800)], 8, ESPRESSO)
    ellipse(666, 968, 185, 22, SAGE_DARK)       # shadow under mug

    # --- espresso machine (behind the owl, peeking out right) -----------
    outlined_rounded_rect(455, 215, 700, 578, 30, MACHINE)
    outlined_rounded_rect(512, 250, 656, 344, 18, MILK, line=7)
    outlined_ellipse(604, 296, 28, 28, SAGE, line=7)     # the one dial
    thick_polyline([(604, 296), (620, 282)], 7, ESPRESSO)  # dial needle
    outlined_rounded_rect(560, 438, 648, 476, 10, ESPRESSO, line=6)
    polygon([(586, 476), (622, 476), (604, 502)], ESPRESSO)  # group stub
    thick_polyline([(604, 462), (684, 486)], 16, ESPRESSO)  # portafilter arm
    thick_polyline([(516, 548), (676, 548)], 10, ESPRESSO)  # drip tray

    # --- three unruly head feathers, curling up-left --------------------
    for base, ctrl, tip in [
        ((322, 338), (278, 290), (226, 292)),
        ((356, 326), (334, 262), (290, 252)),
        ((390, 334), (390, 268), (350, 246)),
    ]:
        path = bezier(base, ctrl, ctrl, tip, 30)
        thick_polyline(path, 27, ESPRESSO)
        thick_polyline(path, 17, FEATHER)

    # --- owl body + belly -----------------------------------------------
    outlined_ellipse(360, 532, 172, 238, FEATHER)
    ellipse(360, 618, 110, 142, MILK)           # cream belly

    # left wing resting at the side
    wing_pts = []
    for i in range(25):
        a = math.pi * i / 12
        wing_pts.append((224 + 34 * math.cos(a + 0.5),
                         622 + 96 * math.sin(a + 0.5)))
    outlined_polygon(wing_pts, WING, line=7)

    # --- oversized sage apron (hem wider than the body) -----------------
    for strap in [((292, 496), (266, 580)), ((428, 496), (454, 580))]:
        thick_polyline(list(strap), 21, ESPRESSO)
        thick_polyline(list(strap), 12, SAGE)
    apron = [(248, 572), (472, 572), (512, 800), (208, 800)]
    outlined_polygon(apron, SAGE)
    outlined_rounded_rect(314, 668, 406, 734, 12, SAGE_DARK, line=6)
    # bow tied at the left hip
    outlined_polygon([(222, 652), (170, 626), (176, 682)], SAGE_DARK, line=6)
    outlined_polygon([(222, 652), (190, 700), (238, 692)], SAGE_DARK, line=6)
    outlined_ellipse(222, 654, 15, 15, SAGE, line=6)

    # --- face ------------------------------------------------------------
    ellipse(302, 466, 62, 62, MILK)             # facial discs
    ellipse(418, 466, 62, 62, MILK)
    ellipse(250, 530, 19, 13, CHEEK)            # sleepy blush
    ellipse(470, 530, 19, 13, CHEEK)
    # worried brows, gently slanting down toward the middle
    thick_polyline([(262, 394), (332, 404)], 11, ESPRESSO)
    thick_polyline([(458, 394), (388, 404)], 11, ESPRESSO)
    # left eye half closed: droopy lid sagging down, pupil peeking beneath
    ellipse(302, 480, 14, 10, ESPRESSO)
    lid = arc_points(302, 452, 36, 30, math.radians(15), math.radians(165))
    thick_polyline(lid, 12, ESPRESSO)
    # right eye wide open with a cream highlight
    ellipse(418, 468, 30, 32, ESPRESSO)
    ellipse(408, 456, 10, 10, MILK)
    # small terracotta beak
    outlined_polygon([(337, 500), (383, 500), (360, 536)], TERRACOTTA, line=6)

    # --- wing reaching right, holding the milk pitcher ------------------
    reach = [(452, 628), (538, 618), (550, 646), (470, 682), (444, 656)]
    outlined_polygon(reach, WING, line=7)
    # pitcher handle
    handle = arc_points(528, 640, 26, 34, math.radians(80), math.radians(280))
    thick_polyline(handle, 17, ESPRESSO)
    thick_polyline(handle, 9, MILK)
    # pitcher body + spout pointing right-down
    pitcher = [(524, 594), (618, 594), (606, 684), (536, 684)]
    outlined_polygon(pitcher, MILK)
    outlined_polygon([(612, 604), (656, 634), (612, 650)], MILK, line=7)
    ellipse(571, 598, 44, 11, LATTE)            # milk surface in pitcher

    # --- big foreground mug ---------------------------------------------
    mug_handle = arc_points(802, 866, 54, 70,
                            math.radians(-74), math.radians(74))
    thick_polyline(mug_handle, 38, ESPRESSO)
    thick_polyline(mug_handle, 25, TERRACOTTA)
    mug_body = [(512, 820), (820, 820), (800, 938), (764, 958),
                (568, 958), (532, 938)]
    outlined_polygon(mug_body, TERRACOTTA)
    outlined_ellipse(666, 822, 156, 76, LATTE)  # rim / latte surface

    # --- milk stream: spout tip down into the rim -----------------------
    stream = bezier((648, 640), (664, 700), (632, 742), (642, 802), 48)
    thick_polyline(stream, 17, ESPRESSO)
    thick_polyline(stream, 10, MILK)

    # --- the crooked latte heart ----------------------------------------
    # Big left lobe, small right lobe, tip shifted right of centre.
    cx, cy = 656, 830
    dip = (cx + 6, cy - 26)
    right = (cx + 58, cy - 6)
    tip = (cx + 22, cy + 52)
    left = (cx - 68, cy - 4)
    heart = []
    heart += bezier(dip, (cx + 30, cy - 50), (cx + 58, cy - 40), right)
    heart += bezier(right, (cx + 56, cy + 24), (cx + 36, cy + 40), tip)
    heart += bezier(tip, (cx - 8, cy + 36), (cx - 50, cy + 26), left)
    heart += bezier(left, (cx - 74, cy - 44), (cx - 30, cy - 56), dip)
    outlined_polygon(heart, TERRACOTTA, line=7)
    # one thin cream wobble stroke inside the big lobe
    wobble = arc_points(cx - 34, cy - 14, 24, 18,
                        math.radians(150), math.radians(330))
    thick_polyline(wobble, 6, MILK)


def downsample():
    """Box-average the 2x canvas down to 1024x1024 RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bottom = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + 6 * x
            j = bottom + 6 * x
            o = 3 * x
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def encode_png(rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    png = encode_png(downsample())

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png)

    # Read back and verify the gate: whole PNG, <= 1 MiB, <= 1024x1024.
    with open(path, "rb") as fh:
        data = fh.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    width, height = struct.unpack(">II", data[16:24])
    assert width <= 1024 and height <= 1024, (width, height)
    assert len(data) <= 1024 * 1024, len(data)
    print("wrote %s (%dx%d, %d bytes)" % (path, width, height, len(data)))


if __name__ == "__main__":
    main()
