#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A one-frame flat illustration rendered with a tiny home-grown rasterizer
(standard library only) and encoded as a 1024x1024 PNG via zlib+struct.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor, downsampled for smooth edges
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def _span(y, x0, x1, rgb):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    row = y * CW * 3
    canvas[row + x0 * 3: row + (x1 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def rect(x, y, w, h, rgb):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, cx - dx, cx + dx, rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def polygon(points, rgb):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i], xs[i + 1], rgb)


def line(x1, y1, x2, y2, width, rgb):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * SS / max(1.0, width * SS * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, rgb)


def polyline(points, width, rgb):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, rgb)


def arc(cx, cy, r, a0, a1, width, rgb):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
            cy + r * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
    polyline(pts, width, rgb)


def rounded_rect(x, y, w, h, r, rgb):
    rect(x + r, y, w - 2 * r, h, rgb)
    rect(x, y + r, w, h - 2 * r, rgb)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, rgb)


# palette
NAVY = (38, 34, 74)
PLUM = (74, 44, 92)
CREAM = (255, 243, 214)
ORANGE = (245, 146, 52)
ORANGE_D = (214, 104, 32)
ORANGE_L = (255, 183, 92)
PINK = (255, 150, 168)
PINK_D = (238, 105, 135)
INK = (43, 32, 48)
WHITE = (255, 252, 245)
CYAN = (168, 240, 235)
CYAN_D = (38, 120, 140)
SLATE = (52, 54, 84)
KEY = (238, 232, 216)
KEY_D = (196, 190, 172)
DESK = (122, 74, 52)
DESK_D = (94, 54, 40)
YELLOW = (255, 205, 66)
RED = (232, 76, 76)


def glyph(x, y, s, rgb, rng):
    """One gibberish character made of little strokes."""
    kind = rng.randrange(6)
    if kind == 0:      # vertical + bowl
        line(x, y, x, y + s, 4, rgb)
        arc(x + s * 0.32, y + s * 0.62, s * 0.32, -1.4, 1.6, 4, rgb)
    elif kind == 1:    # zigzag
        polyline([(x, y + s * 0.3), (x + s * 0.4, y), (x + s * 0.4, y + s),
                  (x + s * 0.75, y + s * 0.55)], 4, rgb)
    elif kind == 2:    # loop with tail
        arc(x + s * 0.35, y + s * 0.55, s * 0.34, 0, 6.29, 4, rgb)
        line(x + s * 0.65, y + s * 0.2, x + s * 0.65, y + s, 4, rgb)
    elif kind == 3:    # cross scribble
        line(x, y, x + s * 0.7, y + s, 4, rgb)
        line(x + s * 0.7, y, x, y + s, 4, rgb)
    elif kind == 4:    # hump
        arc(x + s * 0.35, y + s * 0.7, s * 0.35, 3.14, 6.29, 4, rgb)
        line(x, y + s * 0.7, x, y + s, 4, rgb)
        line(x + s * 0.7, y + s * 0.7, x + s * 0.7, y + s, 4, rgb)
    else:              # dot + stem
        circle(x + s * 0.35, y + s * 0.12, 4, rgb)
        line(x + s * 0.35, y + s * 0.4, x + s * 0.35, y + s, 4, rgb)


def draw():
    rng = random.Random(7)

    # --- wall: vertical gradient with soft polka dots ---
    for yy in range(H):
        t = yy / H
        rgb = tuple(int(NAVY[i] + (PLUM[i] - NAVY[i]) * t) for i in range(3))
        for sy in range(SS):
            _span(yy * SS + sy, 0, CW - 1, rgb)
    for _ in range(46):
        circle(rng.uniform(20, 1004), rng.uniform(20, 700),
               rng.uniform(3, 8), (96, 74, 128))

    # --- glowing monitor, top right ---
    rounded_rect(548, 66, 424, 372, 26, SLATE)
    rounded_rect(570, 88, 380, 310, 16, CYAN)
    # screen glow sheen
    polygon([(570, 398), (760, 88), (880, 88), (700, 398)], (196, 248, 243))
    # title bar dots
    for i, c in enumerate((RED, YELLOW, (96, 200, 120))):
        circle(600 + i * 34, 116, 11, c)
    rect(716, 108, 200, 16, (140, 214, 210))
    # gibberish the cat just typed
    for row in range(6):
        gy = 150 + row * 40
        gx = 596.0
        while gx < 905:
            if rng.random() < 0.16:
                gx += 26  # word gap
                continue
            glyph(gx, gy, 24, CYAN_D if row < 5 else RED, rng)
            gx += 30
    # blinking cursor block
    rect(902, 352, 26, 34, RED)
    # monitor stand
    polygon([(724, 438), (796, 438), (824, 512), (696, 512)], SLATE)
    rounded_rect(664, 504, 192, 24, 12, SLATE)

    # --- speech bubble: pure innocence ---
    ellipse(168, 128, 118, 82, WHITE)
    polygon([(228, 188), (292, 252), (196, 206)], WHITE)
    arc(168, 112, 34, -2.6, 1.1, 17, INK)          # "?" hook
    line(190, 132, 168, 158, 17, INK)
    circle(168, 190, 11, INK)

    # --- desk ---
    rect(0, 792, W, H - 792, DESK)
    rect(0, 792, W, 16, DESK_D)

    # --- tail curling up on the right ---
    tail = [(700, 830), (826, 812), (902, 726), (906, 606), (856, 530)]
    polyline(tail, 64, ORANGE)
    polyline(tail[2:], 64, ORANGE)
    for tx, ty in ((884, 668), (904, 580)):
        line(tx - 26, ty + 14, tx + 26, ty - 14, 20, ORANGE_D)
    circle(856, 530, 34, CREAM)

    # --- cat body ---
    ellipse(420, 790, 302, 252, ORANGE)
    ellipse(420, 828, 178, 168, CREAM)             # belly

    # --- raised "not me!" paw (left) ---
    line(214, 716, 110, 548, 92, ORANGE)
    ellipse(100, 500, 64, 78, ORANGE)
    for tx in (-40, 0, 40):
        line(100 + tx, 446, 100 + tx, 486, 9, ORANGE_D)
    ellipse(100, 522, 34, 28, PINK)                # pad
    for tx in (-42, 0, 42):
        circle(100 + tx, 472, 13, PINK)

    # --- head ---
    # ears
    polygon([(196, 356), (168, 128), (356, 232)], ORANGE)
    polygon([(644, 356), (672, 128), (484, 232)], ORANGE)
    polygon([(214, 322), (198, 176), (322, 240)], PINK)
    polygon([(626, 322), (642, 176), (518, 240)], PINK)
    ellipse(420, 452, 288, 254, ORANGE)
    # forehead stripes
    for sx, ln in ((330, 58), (420, 74), (510, 58)):
        line(sx, 216, sx, 216 + ln, 24, ORANGE_D)
    # cheek stripes
    for side in (-1, 1):
        for i in range(3):
            y = 500 + i * 44
            line(420 + side * 252, y, 420 + side * 196, y + 16, 18, ORANGE_D)
    # muzzle + blush
    ellipse(420, 566, 150, 96, CREAM)
    ellipse(252, 556, 52, 32, PINK)
    ellipse(588, 556, 52, 32, PINK)

    # wide innocent eyes, locked on the viewer
    for ex in (318, 522):
        ellipse(ex, 438, 74, 92, WHITE)
        ellipse(ex, 446, 38, 54, INK)
        circle(ex - 14, 420, 15, WHITE)
        circle(ex + 16, 470, 8, WHITE)
    # raised brows: who, me?
    arc(318, 356, 62, 3.5, 5.9, 15, ORANGE_D)
    arc(522, 356, 62, 3.5, 5.9, 15, ORANGE_D)

    # nose + tiny denying mouth
    polygon([(392, 532), (448, 532), (420, 562)], PINK_D)
    arc(396, 562, 26, 0.25, 2.4, 9, INK)
    arc(444, 562, 26, 0.75, 2.9, 9, INK)
    ellipse(420, 618, 20, 26, INK)                 # small "o" of protest
    ellipse(420, 626, 11, 13, PINK_D)

    # whiskers
    for side in (-1, 1):
        for i, dy in enumerate((-26, 4, 34)):
            line(420 + side * 118, 552 + dy // 2,
                 420 + side * 302, 536 + dy, 7, WHITE)

    # --- keyboard in the foreground (perspective trapezoid) ---
    polygon([(120, 806), (904, 806), (986, 1024), (38, 1024)], SLATE)
    polygon([(120, 806), (904, 806), (918, 842), (106, 842)], (70, 72, 106))
    rows = [(856, 892), (902, 942), (952, 996)]
    for r, (y0, y1) in enumerate(rows):
        n = 13
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            # interpolate along the trapezoid's slanted sides
            def edge(t, y):
                xl = 120 + (38 - 120) * (y - 806) / 218
                xr = 904 + (986 - 904) * (y - 806) / 218
                return xl + (xr - xl) * t
            pad = 0.006
            pressed = (r == 1 and i in (8, 9)) or (r == 0 and i == 9)
            polygon([(edge(t0 + pad, y0), y0), (edge(t1 - pad, y0), y0),
                     (edge(t1 - pad, y1), y1), (edge(t0 + pad, y1), y1)],
                    YELLOW if pressed else (KEY if (i + r) % 5 else KEY_D))
    # spacebar row hint at the very bottom
    polygon([(330, 1006), (694, 1006), (700, 1024), (324, 1024)], KEY)

    # --- the guilty paw, still planted on the keys ---
    line(618, 712, 676, 884, 104, ORANGE)
    line(640, 780, 700, 762, 22, ORANGE_D)         # arm stripe
    ellipse(688, 916, 96, 66, ORANGE)
    for tx in (-58, -20, 20, 58):
        line(688 + tx, 958, 688 + tx, 922, 9, ORANGE_D)
    # impact sparkles around the crime scene
    for sx, sy in ((560, 848), (806, 838), (838, 934), (548, 952)):
        polyline([(sx, sy - 19), (sx, sy + 19)], 8, YELLOW)
        polyline([(sx - 19, sy), (sx + 19, sy)], 8, YELLOW)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    p = base + dx * 3
                    acc[0] += canvas[p]
                    acc[1] += canvas[p + 1]
                    acc[2] += canvas[p + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o] = acc[0] // n
            out[o + 1] = acc[1] // n
            out[o + 2] = acc[2] // n
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    os.makedirs("/output", exist_ok=True)
    write_png("/output/entry.png", downsample())


if __name__ == "__main__":
    main()
