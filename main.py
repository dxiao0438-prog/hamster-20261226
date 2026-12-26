#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue.

A tiny hamster in a red rescue scarf hauls a giant croissant across a
cozy kitchen counter.  Pure standard library: every shape is drawn
analytically into a pixel buffer and encoded as a 1024x1024 PNG.
No words anywhere in the picture -- the strain tells the story.
"""
import math
import os
import struct
import zlib

W = H = 1024
OUT = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")

# --- palette -------------------------------------------------------------
INK = (74, 44, 32)          # warm brown outline
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 160)
TILE = (196, 216, 196)
TILE_ALT = (183, 205, 184)
GROUT = (232, 214, 180)
WOOD = (176, 116, 70)
WOOD_D = (140, 86, 50)
WOOD_L = (205, 148, 92)
CRUST = (214, 138, 58)
CRUST_D = (168, 92, 34)
CRUST_L = (242, 186, 104)
CRUST_XL = (250, 214, 148)
FUR = (232, 164, 96)
FUR_D = (196, 122, 64)
CREAM = (255, 240, 214)
PINK = (244, 150, 150)
RED = (206, 64, 58)
RED_D = (164, 42, 42)

buf = bytearray(W * H * 3)


def blend(x, y, color, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    buf[i] = int(buf[i] * ia + color[0] * a)
    buf[i + 1] = int(buf[i + 1] * ia + color[1] * a)
    buf[i + 2] = int(buf[i + 2] * ia + color[2] * a)


def ellipse(cx, cy, rx, ry, ang, color, alpha=1.0):
    """Filled rotated ellipse with a soft 1.5px edge."""
    ca, sa = math.cos(ang), math.sin(ang)
    ext = max(rx, ry) + 3
    x0, x1 = int(cx - ext), int(cx + ext) + 1
    y0, y1 = int(cy - ext), int(cy + ext) + 1
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d < 1.06:
                # approximate edge distance for anti-aliasing
                a = alpha * min(1.0, max(0.0, (1.0 - math.sqrt(d)) * min(rx, ry) / 1.5 + 0.5))
                blend(x, y, color, a)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, 0.0, color, alpha)


def capsule(x0, y0, x1, y1, r, color, alpha=1.0):
    """Thick line segment with round caps."""
    minx, maxx = int(min(x0, x1) - r - 3), int(max(x0, x1) + r + 3)
    miny, maxy = int(min(y0, y1) - r - 3), int(max(y0, y1) + r + 3)
    vx, vy = x1 - x0, y1 - y0
    ll = vx * vx + vy * vy or 1.0
    for y in range(max(0, miny), min(H, maxy)):
        for x in range(max(0, minx), min(W, maxx)):
            t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / ll))
            dx, dy = x - (x0 + t * vx), y - (y0 + t * vy)
            d = math.sqrt(dx * dx + dy * dy)
            if d < r + 1.5:
                blend(x, y, color, alpha * min(1.0, max(0.0, (r - d) / 1.5 + 0.5)))


def polygon(points, color, alpha=1.0):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    n = len(points)
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        for x in range(max(0, int(min(xs))), min(W, int(max(xs)) + 1)):
            inside = False
            j = n - 1
            for i in range(n):
                xi, yi = points[i]
                xj, yj = points[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                blend(x, y, color, alpha)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0):
    for y in range(max(0, int(y0)), min(H, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(W, int(x1) + 1)):
            qx = max(x0 + r - x, 0, x - (x1 - r))
            qy = max(y0 + r - y, 0, y - (y1 - r))
            d = math.sqrt(qx * qx + qy * qy) - r
            if d < 1.5:
                blend(x, y, color, alpha * min(1.0, max(0.0, -d / 1.5 + 0.5)))


def arc(cx, cy, rx, ry, ang, a0, a1, r, color, alpha=1.0):
    """Stroke along part of a rotated ellipse (for smiles, ridges)."""
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3.5))
    ca, sa = math.cos(ang), math.sin(ang)
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        u, v = rx * math.cos(t), ry * math.sin(t)
        p = (cx + u * ca - v * sa, cy + u * sa + v * ca)
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, color, alpha)
        prev = p


# --- scene ---------------------------------------------------------------
def background():
    for y in range(H):
        t = y / H
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        row = y * W * 3
        buf[row:row + W * 3] = bytes(c) * W
    # sage tile backsplash
    for ty in range(6):
        for tx in range(9):
            x0, y0 = tx * 128 - 40, 250 + ty * 76
            rrect(x0 + 4, y0 + 4, x0 + 124, y0 + 72, 10,
                  TILE if (tx + ty) % 2 else TILE_ALT)
    # counter top: a warm wood plane running toward the viewer
    polygon([(0, 706), (W, 706), (W, 842), (0, 842)], WOOD)
    polygon([(0, 706), (W, 706), (W, 736), (0, 736)], WOOD_L, 0.65)
    for yy in (762, 800):
        capsule(0, yy, W, yy, 2.5, WOOD_D, 0.28)
    for xx in range(-80, W + 200, 190):       # plank seams, slight fan
        capsule(xx, 706, xx - 70, 842, 2.5, WOOD_D, 0.22)
    for gx, gy, gl in ((120, 728, 90), (560, 724, 120), (860, 730, 80),
                       (300, 820, 110), (700, 824, 130)):
        capsule(gx, gy, gx + gl, gy + 3, 2, WOOD_D, 0.18)   # grain
    # front edge of the slab, then cabinet doors below
    polygon([(0, 842), (W, 842), (W, 868), (0, 868)], WOOD_D)
    capsule(0, 842, W, 842, 3, (250, 220, 180), 0.5)
    polygon([(0, 868), (W, 868), (W, H), (0, H)], (150, 176, 152))
    for dx in (36, 286, 536, 786):
        rrect(dx, 892, dx + 202, 1004, 14, (132, 160, 136))
        rrect(dx + 16, 908, dx + 186, 988, 10, (160, 186, 162))
        circle(dx + 178, 948, 9, WOOD_D)
        circle(dx + 176, 946, 4, (240, 210, 160))
    window_and_shelf()


def window_and_shelf():
    # morning window, top left: pale sky, low sun, terracotta curtains
    rrect(64, 52, 424, 316, 26, INK)
    rrect(72, 60, 416, 308, 20, (190, 224, 232))
    circle(330, 138, 44, (252, 214, 120))
    circle(330, 138, 34, (253, 228, 156))
    ellipse(170, 128, 62, 24, 0, (255, 250, 240), 0.9)
    ellipse(214, 112, 44, 20, 0, (255, 250, 240), 0.9)
    # soft hills, kept inside the window frame
    polygon([(72, 308), (72, 262), (150, 238), (250, 258), (340, 244),
             (416, 268), (416, 308)], (168, 198, 150))
    polygon([(72, 308), (72, 288), (180, 268), (300, 284), (416, 272),
             (416, 308)], (140, 180, 132))
    capsule(244, 62, 244, 306, 7, (250, 244, 228))
    capsule(74, 184, 414, 184, 7, (250, 244, 228))
    polygon([(72, 60), (140, 60), (118, 240), (96, 308), (72, 308)], (196, 102, 78))
    polygon([(416, 60), (348, 60), (370, 240), (392, 308), (416, 308)], (196, 102, 78))
    capsule(56, 52, 432, 52, 8, WOOD_D)              # curtain rod
    circle(56, 52, 11, WOOD_D)
    circle(432, 52, 11, WOOD_D)
    rrect(52, 306, 436, 330, 8, (250, 244, 228))     # sill
    # tiny potted herb on the sill
    polygon([(288, 306), (328, 306), (322, 274), (294, 274)], (196, 102, 78))
    rrect(290, 266, 326, 278, 5, (172, 84, 62))
    for dx, dy in ((-16, -22), (0, -34), (16, -22), (-8, -12), (10, -12)):
        ellipse(308 + dx, 266 + dy, 15, 9, dx * 0.04, (104, 160, 96))
    # open shelf, top right: jam jars and a trailing plant
    rrect(596, 196, 972, 220, 8, WOOD_D)
    rrect(596, 196, 972, 210, 8, WOOD)
    for bx in (640, 900):
        polygon([(bx, 220), (bx + 18, 220), (bx, 252)], WOOD_D)
    jars = [(640, 104, (214, 96, 84)), (722, 84, (240, 176, 84)),
            (788, 112, (150, 182, 120))]
    for jx, jh, fill in jars:
        rrect(jx, 196 - jh, jx + 64, 196, 14, INK)
        rrect(jx + 3, 199 - jh, jx + 61, 193, 12, (238, 240, 232))
        rrect(jx + 7, 196 - jh * 0.60, jx + 57, 189, 9, fill)
        rrect(jx + 2, 188 - jh, jx + 62, 206 - jh, 7, WOOD_D)
        capsule(jx + 15, 196 - jh + 28, jx + 15, 178, 4, (255, 255, 255), 0.55)
    # potted plant: leafy crown above, one vine trailing off the shelf
    polygon([(884, 196), (942, 196), (934, 150), (892, 150)], (196, 102, 78))
    rrect(886, 142, 940, 156, 6, (172, 84, 62))
    for dx, dy in ((-26, -26), (-8, -40), (12, -38), (28, -22), (0, -18)):
        ellipse(913 + dx, 142 + dy, 19, 11, dx * 0.03, (116, 172, 104))
    capsule(936, 158, 954, 226, 4, (104, 160, 96))
    for vx, vy in ((944, 186), (952, 212), (954, 236)):
        ellipse(vx, vy, 13, 8, 0.7, (116, 172, 104))


def croissant():
    # the empty plate it was stolen from, peeking out at the right
    ellipse(918, 740, 118, 27, 0, INK)
    ellipse(918, 736, 118, 27, 0, (250, 246, 238))
    ellipse(918, 736, 84, 18, 0, (230, 222, 208))
    # soft contact shadow: this pastry is HEAVY
    ellipse(665, 748, 315, 40, 0, (90, 48, 28), 0.35)
    ellipse(665, 744, 250, 30, 0, (90, 48, 28), 0.30)
    # crescent spine: tips droop to the counter, fat rolled middle.
    # Each lobe is a roll: long axis radial (perpendicular to the spine).
    # (cx, rx, ry, angle); cy is derived so every roll rests on the
    # counter line y=742 -- flat heavy bottom, arched flaky top.
    raw_lobes = [
        (398, 46, 50, 0.95),    # left tip, being hauled
        (468, 78, 86, 0.72),
        (558, 110, 122, 0.45),
        (662, 130, 150, 0.16),  # fat middle
        (768, 120, 136, -0.14),
        (856, 94, 102, -0.44),
        (928, 60, 66, -0.74),   # right tip
    ]
    lobes = []
    for cx, rx, ry, ang in raw_lobes:
        vext = math.sqrt((rx * math.sin(ang)) ** 2 + (ry * math.cos(ang)) ** 2)
        lobes.append((cx, 742 - vext, rx, ry, ang))
    for cx, cy, rx, ry, ang in lobes:
        ellipse(cx, cy + 8, rx + 7, ry + 7, ang, INK)
    for cx, cy, rx, ry, ang in lobes:
        ellipse(cx, cy, rx, ry, ang, CRUST)
        # toasted underside, then layered flaky highlights on top
        ellipse(cx + rx * 0.10, cy + ry * 0.38, rx * 0.78, ry * 0.55, ang, CRUST_D, 0.55)
        ellipse(cx - rx * 0.14, cy - ry * 0.30, rx * 0.74, ry * 0.58, ang, CRUST_L)
        ellipse(cx - rx * 0.26, cy - ry * 0.46, rx * 0.44, ry * 0.32, ang, CRUST_XL, 0.9)
        # seam where this roll meets the next
        arc(cx, cy, rx * 0.86, ry * 0.86, ang, 2.4, 4.5, 6, CRUST_D, 0.6)
        arc(cx, cy, rx * 0.60, ry * 0.60, ang, 3.4, 5.2, 4, CRUST_D, 0.35)
        # toasted flake speckles, placed deterministically per lobe
        for k, (fx, fy) in enumerate(((-0.35, -0.15), (0.15, -0.42),
                                      (0.42, 0.05), (-0.05, 0.28))):
            if rx > 55:
                ellipse(cx + fx * rx, cy + fy * ry, 9 - k, 5, ang + 0.4,
                        CRUST_D, 0.30)


def hamster():
    # ground shadow
    ellipse(215, 812, 150, 26, 0, (90, 48, 28), 0.32)
    # (the rope itself is drawn later, over the rump, so it stays visible)
    # tail puff
    circle(332, 656, 26, INK)
    circle(332, 654, 24, CREAM)
    # back leg braced against the counter, pushing
    capsule(278, 712, 326, 784, 30, INK)
    capsule(278, 712, 326, 784, 25, FUR_D)
    ellipse(332, 794, 36, 15, 0.08, INK)
    ellipse(332, 791, 34, 14, 0.08, PINK)
    # body: horizontal, leaning into the haul (head left, rump right)
    ellipse(228, 692, 112, 76, -0.16, INK)
    ellipse(228, 686, 112, 76, -0.16, FUR)
    ellipse(216, 716, 74, 44, -0.16, CREAM)
    # front leg digging in ahead
    capsule(172, 720, 130, 786, 28, INK)
    capsule(172, 720, 130, 786, 23, FUR)
    ellipse(122, 796, 35, 15, -0.1, INK)
    ellipse(122, 793, 33, 14, -0.1, PINK)
    # head, low and forward
    circle(130, 638, 64, INK)
    circle(130, 634, 62, FUR)
    ellipse(92, 664, 42, 34, 0.25, CREAM)          # puffed cheek / muzzle
    ellipse(168, 660, 30, 36, -0.3, FUR_D, 0.45)   # cheek shading
    # ear flattened back by effort
    ellipse(176, 582, 34, 20, -0.7, INK)
    ellipse(176, 580, 31, 18, -0.7, FUR_D)
    ellipse(180, 582, 18, 10, -0.7, PINK)
    # face: squeezed-shut eye, slanted brow, gritted teeth, pink nose
    arc(114, 636, 15, 11, 0.3, 3.3, 6.0, 5, INK)
    capsule(94, 606, 128, 618, 5, INK)
    circle(66, 656, 10, (226, 110, 120))
    rrect(76, 678, 102, 698, 5, INK)
    rrect(79, 680, 99, 695, 4, (255, 255, 250))
    capsule(89, 680, 89, 695, 2, INK)
    ellipse(128, 672, 20, 13, 0.2, PINK, 0.75)     # flushed cheek
    # whiskers swept back
    for dy in (-8, 2, 12):
        capsule(72, 662 + dy, 22, 650 + dy * 2, 2.5, INK, 0.55)
    # red rescue scarf: a wavy ribbon streaming behind the neck,
    # drawn as a chain of soft capsules so it flutters, not planks
    # one short scarf tail fluttering up behind the ear: a filled
    # wavy ribbon shape, not a bent stick
    ribbon = [(188, 602), (228, 576), (268, 580), (302, 558),
              (308, 578), (276, 600), (236, 598), (198, 624)]
    polygon([(x, y + 4) for x, y in ribbon], INK)
    polygon(ribbon, RED)
    capsule(240, 588, 282, 584, 3, RED_D, 0.7)
    # scarf wrap around the neck
    arc(158, 644, 52, 58, 0.35, -1.15, 0.95, 15, INK)
    arc(158, 644, 52, 58, 0.35, -1.15, 0.95, 12, RED)
    # harness: crossed rescue straps over the flank, brass ring on top
    capsule(224, 634, 278, 720, 11, INK)
    capsule(224, 634, 278, 720, 8, RED)
    capsule(272, 640, 234, 726, 11, INK)
    capsule(272, 640, 234, 726, 8, RED_D)
    circle(251, 680, 10, INK)
    circle(251, 680, 7, (240, 196, 92))
    # taut rope from the ring down to the croissant's tip
    capsule(276, 626, 404, 682, 10, INK)
    capsule(276, 626, 404, 682, 7, (201, 160, 100))
    for t in (0.18, 0.38, 0.58, 0.78):
        x, y = 276 + 128 * t, 626 + 56 * t
        capsule(x - 4, y - 8, x + 6, y + 7, 2.5, (150, 106, 58))
    # one wrap hugging the tip, plus a knot where the rope lands
    capsule(392, 660, 416, 710, 8, INK)
    capsule(392, 660, 416, 710, 5, (201, 160, 100))
    circle(404, 682, 13, INK)
    circle(404, 682, 10, (201, 160, 100))
    circle(400, 678, 4, (150, 106, 58))
    circle(276, 626, 14, INK)
    circle(276, 626, 10, (240, 196, 92))           # brass ring


def effort_details():
    """Wordless storytelling: crumbs, skid marks, flying sweat."""
    # crumb trail shed along the drag path
    crumbs = [(372, 762, 7), (428, 776, 5), (492, 764, 8), (556, 780, 5),
              (628, 768, 7), (706, 782, 5), (788, 770, 8), (862, 780, 5),
              (330, 782, 5), (470, 792, 4), (668, 794, 4)]
    for cx, cy, r in crumbs:
        circle(cx, cy, r, CRUST_D)
        circle(cx - r * 0.3, cy - r * 0.3, r * 0.55, CRUST_L)
    # skid marks where the pastry and the feet have scraped
    for x0, x1, yy in ((420, 560, 756), (600, 760, 758), (150, 252, 810),
                       (340, 420, 808)):
        capsule(x0, yy, x1, yy, 4, (96, 56, 32), 0.35)
    # sweat drops flying off the straining head
    for cx, cy, r, tilt in ((64, 566, 13, -0.6), (108, 536, 11, -0.3),
                            (164, 522, 9, 0.1)):
        polygon([(cx, cy - r * 1.7), (cx - r, cy + r * 0.4),
                 (cx + r, cy + r * 0.4)], (150, 205, 235))
        circle(cx, cy + r * 0.35, r, (150, 205, 235))
        circle(cx - r * 0.35, cy + r * 0.1, r * 0.32, (235, 248, 255))
    # (tremble arcs tried here read as scratches; the sweat and the
    # skid marks already sell the effort)


def main():
    background()
    croissant()
    effort_details()
    hamster()
    raw = b"".join(b"\x00" + bytes(buf[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
