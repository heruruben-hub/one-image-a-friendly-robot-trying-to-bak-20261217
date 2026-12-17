#!/usr/bin/env python3
"""A tiny flour-dusted kitchen robot proudly presenting a hilariously
lopsided sourdough loaf. Pure-stdlib procedural illustration rendered at
2x and box-downsampled to a 1024x1024 PNG at /output/entry.png."""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for smooth edges
W = 1024 * SS
H = 1024 * SS


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        px = self.px
        i = (y * W + x0) * 3
        ia = 1.0 - alpha
        for _ in range(x0, x1 + 1):
            px[i] = int(px[i] * ia + color[0] * alpha)
            px[i + 1] = int(px[i + 1] * ia + color[1] * alpha)
            px[i + 2] = int(px[i + 2] * ia + color[2] * alpha)
            i += 3

    def rect(self, x0, y0, x1, y1, color):
        for y in range(round(y0 * SS), round(y1 * SS) + 1):
            self.span(y, round(x0 * SS), round(x1 * SS), color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
        """Filled ellipse, optionally rotated (degrees)."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        th = math.radians(rot)
        c, s = math.cos(th), math.sin(th)
        ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        # (dx*c + dy*s)^2/rx^2 + (-dx*s + dy*c)^2/ry^2 <= 1, solve for dx
        A = (c / rx) ** 2 + (s / ry) ** 2
        for y in range(int(cy - exty), int(cy + exty) + 1):
            dy = y - cy
            B = 2.0 * dy * s * c * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            C = (dy * s / rx) ** 2 + (dy * c / ry) ** 2 - 1.0
            disc = B * B - 4.0 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            x0 = cx + (-B - root) / (2.0 * A)
            x1 = cx + (-B + root) / (2.0 * A)
            if alpha >= 1.0:
                self.span(y, round(x0), round(x1), color)
            else:
                self.blend_span(y, round(x0), round(x1), color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, round(nodes[i]), round(nodes[i + 1]), color)

    def capsule(self, p1, p2, width, color):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                      (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color)
        self.circle(p1[0], p1[1], width / 2, color)
        self.circle(p2[0], p2[1], width / 2, color)

    def polyline(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.capsule(a, b, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, rot=0.0):
        steps = max(8, int(abs(a1 - a0) / 4))
        th = math.radians(rot)
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * math.cos(th) - ey * math.sin(th),
                        cy + ex * math.sin(th) + ey * math.cos(th)))
        self.polyline(pts, width, color)

    def sparkle(self, cx, cy, r, color):
        pts = []
        for i in range(8):
            a = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color)

    def heart(self, cx, cy, s, color):
        self.circle(cx - s * 0.45, cy - s * 0.25, s * 0.52, color)
        self.circle(cx + s * 0.45, cy - s * 0.25, s * 0.52, color)
        self.polygon([(cx - s * 0.92, cy - s * 0.05),
                      (cx + s * 0.92, cy - s * 0.05),
                      (cx, cy + s * 1.05)], color)


FONT = {
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def draw_text(cv, text, x, y, scale, color):
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rrect(x + col * scale, y + row * scale,
                             x + (col + 1) * scale,
                             y + (row + 1) * scale, scale * 0.3, color)
        x += 6 * scale


# Palette: warm bakery creams against teal robot metal and golden crust.
INK = (74, 42, 28)          # warm dark brown outlines
CREAM = (255, 243, 214)
PEACH_TOP = (255, 228, 178)
PEACH_BOT = (255, 176, 116)
TERRA = (214, 96, 58)
RED = (205, 62, 52)
TEAL = (38, 148, 150)
TEAL_DARK = (24, 104, 112)
TEAL_LIGHT = (120, 205, 198)
METAL = (246, 240, 226)
METAL_SHADE = (214, 204, 182)
GOLD = (232, 158, 66)
GOLD_LIGHT = (250, 196, 104)
CRUST = (176, 98, 36)
CRUST_DARK = (128, 64, 24)
SCORE = (255, 231, 188)
WOOD = (176, 106, 60)
WOOD_DARK = (138, 78, 40)
WHITE = (255, 252, 246)
PINK = (250, 150, 138)


def background(cv):
    for y in range(1024):
        # y + 0.5 so the band covers both supersampled rows.
        cv.rect(0, y, 1024, y + 0.5, lerp(PEACH_TOP, PEACH_BOT, y / 1023))
    # Wallpaper dots, subtle.
    for row, yy in enumerate(range(46, 850, 92)):
        for xx in range(46 + (row % 2) * 46, 1024, 92):
            cv.circle(xx, yy, 7, (255, 205, 150))
    # Big cream arch / halo behind the hero, with a terracotta ring.
    cv.circle(512, 468, 392, TERRA)
    cv.circle(512, 468, 374, CREAM)
    cv.circle(512, 468, 340, (255, 236, 196))
    # Sun-ray wedges inside the halo, very pale.
    for i in range(12):
        a = math.radians(i * 30 + 8)
        a2 = a + math.radians(11)
        cv.polygon([(512, 468),
                    (512 + 338 * math.cos(a), 468 + 338 * math.sin(a)),
                    (512 + 338 * math.cos(a2), 468 + 338 * math.sin(a2))],
                   (255, 226, 170))
    # Wooden floor.
    cv.rect(0, 848, 1024, 1024, WOOD)
    cv.rect(0, 848, 1024, 862, WOOD_DARK)
    for x in range(64, 1024, 128):
        cv.capsule((x, 866), (x - 26, 1024), 5, WOOD_DARK)
    cv.capsule((0, 930), (1024, 930), 4, WOOD_DARK)
    # Round braided rug under the robot.
    cv.ellipse(478, 940, 308, 62, RED)
    cv.ellipse(478, 940, 268, 50, (240, 170, 92))
    cv.ellipse(478, 940, 222, 40, CREAM)
    cv.ellipse(478, 940, 172, 30, (240, 170, 92))
    # Soft contact shadow.
    cv.ellipse(478, 936, 215, 34, (90, 44, 20), alpha=0.28)


def props(cv):
    # Flour sack, right side, with a wheat sprig printed on it.
    cv.ellipse(842, 946, 104, 20, (90, 44, 20), alpha=0.25)
    cv.polygon([(772, 812), (912, 812), (930, 948), (754, 948)], (238, 220, 188))
    cv.polygon([(772, 812), (912, 812), (918, 856), (766, 856)], (222, 198, 158))
    cv.rrect(766, 788, 918, 826, 16, (250, 238, 210))
    cv.rrect(766, 788, 918, 826, 16, (250, 238, 210))
    cv.capsule((842, 936), (842, 866), 7, (196, 140, 52))
    for i, yy in enumerate(range(876, 928, 13)):
        cv.ellipse(824, yy, 20, 9, GOLD, rot=-38)
        cv.ellipse(860, yy, 20, 9, GOLD, rot=38)
    cv.ellipse(842, 862, 11, 22, GOLD_LIGHT)
    # Flour spilling from the sack mouth.
    cv.ellipse(806, 792, 42, 15, WHITE)
    cv.ellipse(862, 786, 52, 18, WHITE)
    cv.circle(742, 952, 13, WHITE)
    cv.circle(724, 940, 8, WHITE)
    # Rolling pin, left floor.
    cv.ellipse(168, 950, 128, 16, (90, 44, 20), alpha=0.22)
    cv.capsule((66, 928), (116, 914), 17, CRUST)
    cv.capsule((222, 884), (272, 870), 17, CRUST)
    cv.capsule((104, 918), (234, 882), 46, (226, 176, 116))
    cv.capsule((112, 906), (226, 874), 13, (244, 205, 152))
    # Small mixing bowl with dough, far left.
    cv.ellipse(128, 856, 86, 18, (90, 44, 20), alpha=0.2)
    cv.polygon([(48, 796), (208, 796), (184, 852), (72, 852)], TEAL)
    cv.ellipse(128, 796, 80, 17, TEAL_DARK)
    cv.ellipse(128, 790, 66, 15, (252, 238, 208))
    cv.circle(104, 778, 17, (252, 238, 208))
    cv.circle(146, 776, 13, (252, 238, 208))
    cv.capsule((62, 820), (196, 820), 6, TEAL_LIGHT)


def robot_body(cv):
    # Legs and big proud feet (one heel lifted, mid-bounce).
    cv.capsule((428, 862), (420, 916), 34, TEAL_DARK)
    cv.capsule((532, 862), (552, 908), 34, TEAL_DARK)
    cv.ellipse(402, 930, 58, 24, RED)
    cv.ellipse(402, 920, 58, 20, (226, 84, 66))
    cv.ellipse(574, 918, 56, 23, RED, rot=-14)
    cv.ellipse(574, 908, 56, 19, (226, 84, 66), rot=-14)
    # Rounded tin body.
    cv.rrect(352, 726, 606, 896, 74, TEAL_DARK)
    cv.rrect(362, 716, 596, 888, 70, TEAL)
    cv.ellipse(430, 770, 58, 96, TEAL_LIGHT, rot=12)
    # Belly panel with a glowing heart-core gauge.
    cv.rrect(416, 756, 544, 856, 34, METAL)
    cv.rrect(426, 766, 534, 846, 28, (255, 248, 230))
    cv.heart(480, 800, 30, RED)
    for i, xx in enumerate((444, 468, 492, 516)):
        cv.circle(xx, 840, 7, GOLD if i < 3 else METAL_SHADE)
    # Rivets.
    for xx, yy in ((386, 752), (574, 752), (386, 862), (574, 862)):
        cv.circle(xx, yy, 8, TEAL_DARK)
        cv.circle(xx - 2, yy - 2, 3, TEAL_LIGHT)
    # Red neckerchief knot peeking under the chin.
    cv.polygon([(428, 724), (532, 724), (480, 782)], RED)
    cv.circle(480, 728, 17, (226, 84, 66))


def robot_arms(cv):
    # Both arms stretched high, straining a little under the board.
    for pts in (((376, 762), (296, 648), (308, 492)),
                ((584, 762), (676, 632), (716, 452))):
        cv.polyline(list(pts), 52, TEAL_DARK)
        cv.polyline(list(pts), 38, TEAL)
        cv.circle(pts[1][0], pts[1][1], 27, TEAL_DARK)
        cv.circle(pts[1][0], pts[1][1], 19, GOLD)
        cv.circle(pts[1][0], pts[1][1], 8, CRUST_DARK)
        # Segment rings.
        for t in (0.35, 0.65):
            x = pts[0][0] + (pts[1][0] - pts[0][0]) * t
            y = pts[0][1] + (pts[1][1] - pts[0][1]) * t
            cv.circle(x, y, 21, TEAL_LIGHT)


def robot_head(cv):
    cx, cy = 480, 606
    # Ear dials.
    for ex in (cx - 176, cx + 176):
        cv.circle(ex, cy + 6, 42, TEAL_DARK)
        cv.circle(ex, cy + 6, 32, GOLD)
        cv.circle(ex, cy + 6, 13, CRUST_DARK)
        for a in range(0, 360, 60):
            cv.circle(ex + 23 * math.cos(math.radians(a)),
                      cy + 6 + 23 * math.sin(math.radians(a)), 5, CRUST)
    # Head shell.
    cv.ellipse(cx, cy, 178, 150, TEAL_DARK)
    cv.ellipse(cx, cy - 6, 168, 142, METAL)
    cv.ellipse(cx - 62, cy - 66, 84, 52, WHITE, rot=-16)
    # Face screen.
    cv.rrect(cx - 128, cy - 86, cx + 128, cy + 96, 58, (38, 52, 64))
    cv.rrect(cx - 118, cy - 78, cx + 118, cy + 88, 52, (52, 72, 88))
    # Huge earnest eyes gazing up at the loaf, sparkly with pride.
    for ex in (cx - 58, cx + 58):
        cv.ellipse(ex, cy - 26, 37, 46, WHITE)
        cv.ellipse(ex + 4, cy - 42, 21, 27, (34, 40, 52))
        cv.circle(ex - 4, cy - 56, 9, WHITE)
        cv.circle(ex + 13, cy - 30, 5, WHITE)
    # Raised happy brows.
    cv.arc(cx - 58, cy - 66, 40, 26, 205, 335, 11, GOLD_LIGHT)
    cv.arc(cx + 58, cy - 66, 40, 26, 205, 335, 11, GOLD_LIGHT)
    # Rosy cheeks.
    cv.ellipse(cx - 92, cy + 34, 27, 16, PINK)
    cv.ellipse(cx + 92, cy + 34, 27, 16, PINK)
    # Wide open proud grin with a little tongue.
    cv.ellipse(cx, cy + 44, 46, 34, (96, 36, 34))
    cv.ellipse(cx, cy + 30, 46, 24, (52, 72, 88))   # carve the top flat
    cv.ellipse(cx, cy + 58, 27, 15, (244, 128, 128))
    cv.arc(cx, cy + 26, 48, 36, 18, 162, 9, WHITE)
    # A single happy sweat / effort drop flying off.
    cv.ellipse(cx - 196, cy - 96, 15, 24, (120, 200, 240), rot=-24)
    cv.ellipse(cx - 200, cy - 104, 6, 10, WHITE, rot=-24)
    # Small chef hat perched jauntily on the right side of the head,
    # clear of the board so its puffs stay visible.
    cv.ellipse(692, 566, 80, 44, METAL_SHADE, rot=14)
    for hx, hy, hr in ((650, 550, 44), (700, 532, 51), (740, 562, 38)):
        cv.circle(hx, hy, hr, METAL_SHADE)
    cv.circle(650, 550, 38, WHITE)
    cv.circle(700, 532, 45, WHITE)
    cv.circle(740, 562, 32, WHITE)
    cv.ellipse(692, 566, 78, 27, WHITE, rot=14)
    cv.polygon([(614, 580), (758, 554), (764, 594), (620, 622)], METAL_SHADE)
    cv.polygon([(618, 576), (754, 550), (760, 588), (624, 616)], METAL)
    cv.polygon([(618, 576), (754, 550), (757, 570), (621, 598)], WHITE)
    cv.capsule((626, 610), (758, 582), 7, RED)
    cv.capsule((652, 606), (650, 578), 6, METAL_SHADE)
    cv.capsule((696, 598), (695, 570), 6, METAL_SHADE)
    cv.capsule((736, 588), (736, 562), 6, METAL_SHADE)


def flour_dust(cv):
    """White flour smears and speckles all over the little baker."""
    spots = [
        (352, 560, 30, 15, -24), (618, 540, 24, 12, 20), (560, 700, 34, 14, 8),
        (392, 706, 26, 12, -12), (330, 820, 30, 16, 18), (612, 828, 26, 14, -20),
        (470, 884, 40, 13, 0), (300, 612, 18, 26, 30), (676, 596, 16, 24, -28),
        (420, 478, 26, 11, -14), (540, 470, 20, 10, 16),
    ]
    for x, y, rx, ry, rot in spots:
        cv.ellipse(x, y, rx, ry, WHITE, rot=rot, alpha=0.88)
    speckles = [(338, 640), (366, 596), (596, 626), (626, 676), (404, 788),
                (566, 790), (452, 730), (512, 742), (322, 700), (648, 716),
                (286, 560), (700, 540), (438, 866), (530, 872), (372, 862)]
    for x, y in speckles:
        cv.circle(x, y, 6, WHITE, alpha=0.9)
    # A flour handprint smudge on the belly panel.
    cv.ellipse(448, 792, 15, 19, WHITE, alpha=0.75)
    for dx in (-16, -6, 5, 15):
        cv.ellipse(448 + dx, 766, 5, 11, WHITE, rot=dx, alpha=0.75)


def board(cv):
    # Tilted wooden serving board, sagging toward the heavy side. Drawn
    # before the head so its ends peek out beside the robot.
    cv.polygon([(228, 492), (816, 436), (824, 472), (236, 534)], INK)
    cv.polygon([(238, 494), (808, 440), (814, 468), (244, 526)], WOOD)
    cv.capsule((262, 512), (792, 460), 6, WOOD_DARK)
    cv.circle(778, 454, 10, WOOD_DARK)
    cv.circle(778, 454, 5, CREAM)


def loaf(cv):
    # The hilariously lopsided loaf: a union of ellipses. Enormous dome
    # on the right, a sad drooping tip melting down on the left.
    shapes = [
        (575, 322, 288, 152, -6),    # main body
        (718, 272, 168, 140, -10),   # giant right dome
        (648, 196, 98, 74, -8),      # proud top bubble
        (512, 414, 196, 62, 2),      # sagging belly
        (336, 396, 130, 76, 26),     # drooping left tip
        (266, 452, 54, 68, 16),      # the tip, dripping further
        (428, 252, 120, 84, -14),    # left shoulder
    ]
    for grow, color in ((13, CRUST_DARK), (6, CRUST), (0, GOLD)):
        for cx, cy, rx, ry, rot in shapes:
            cv.ellipse(cx, cy, rx + grow, ry + grow, color, rot=rot)
    # Toasted shading low on the crust, kept inside the silhouette.
    cv.ellipse(590, 418, 238, 72, CRUST, rot=-3)
    cv.ellipse(726, 372, 128, 66, CRUST, rot=-12)
    cv.ellipse(300, 448, 66, 40, CRUST, rot=24)
    cv.ellipse(560, 448, 190, 44, (196, 118, 44), rot=-2)
    # Golden highlights on the domes.
    cv.ellipse(690, 226, 118, 74, GOLD_LIGHT, rot=-14)
    cv.ellipse(636, 178, 62, 40, (253, 214, 140), rot=-10)
    cv.ellipse(470, 262, 104, 58, GOLD_LIGHT, rot=-12)
    cv.ellipse(352, 366, 66, 34, GOLD_LIGHT, rot=24)
    # Flour dusting baked onto the crust.
    for x, y, rx, ry, rot in ((560, 206, 74, 20, -10), (742, 300, 52, 17, -22),
                               (430, 300, 58, 16, -16), (640, 300, 66, 18, -6)):
        cv.ellipse(x, y, rx, ry, WHITE, rot=rot, alpha=0.55)
    # Uneven sourdough scores, grinning open along the top.
    scores = [(452, 246, 66, 13, -26), (572, 210, 76, 14, -20),
              (700, 206, 68, 13, -30), (330, 372, 42, 10, 22),
              (790, 286, 44, 11, -38)]
    for cx, cy, rx, ry, rot in scores:
        cv.ellipse(cx, cy + 5, rx, ry, CRUST_DARK, rot=rot)
        cv.ellipse(cx, cy, rx, ry, SCORE, rot=rot)
    # Little cracks and baked speckles.
    cv.polyline([(520, 330), (548, 352), (540, 378)], 6, CRUST_DARK)
    cv.polyline([(756, 356), (732, 380), (740, 404)], 6, CRUST_DARK)
    for x, y in ((486, 368), (612, 356), (676, 330), (404, 330), (820, 330),
                 (556, 292), (368, 420), (700, 420)):
        cv.circle(x, y, 7, CRUST, alpha=0.8)


def oven_mitts(cv):
    # Red oven mitts gripping the board from underneath.
    for cx, cy, rot in ((306, 532, -18), (722, 488, 14)):
        cv.ellipse(cx, cy, 46, 38, INK, rot=rot)
        cv.ellipse(cx, cy - 3, 42, 34, RED, rot=rot)
        cv.circle(cx + (34 if rot < 0 else -34), cy - 22, 19, RED)
        cv.ellipse(cx, cy - 14, 30, 18, (226, 84, 66), rot=rot)
        cv.rrect(cx - 34, cy + 22, cx + 34, cy + 44, 10, CREAM)
        cv.capsule((cx - 34, cy + 33), (cx + 34, cy + 33), 5, PINK)


def effects(cv):
    # Steam curls rising off the fresh loaf.
    for base_x, top_y, phase in ((520, 44, 0.0), (664, 30, 1.7), (796, 62, 3.4)):
        pts = []
        for i in range(21):
            t = i / 20
            pts.append((base_x + 30 * math.sin(phase + t * 5.2),
                        150 - (150 - top_y) * t))
        cv.polyline(pts, 21, (238, 196, 154))
        cv.polyline(pts, 13, WHITE)
    # Sparkles and hearts celebrating the bake.
    for x, y, r in ((150, 300, 30), (902, 196, 34), (936, 420, 26),
                    (196, 620, 24), (872, 620, 28), (120, 470, 20)):
        cv.sparkle(x, y, r, (244, 176, 64))
        cv.sparkle(x, y, r * 0.55, (253, 220, 140))
    cv.heart(884, 322, 24, RED)
    cv.heart(138, 396, 19, (226, 84, 66))
    cv.heart(918, 540, 17, PINK)
    # Flour puffs drifting around the board.
    for x, y, r in ((212, 520, 30), (248, 496, 22), (838, 486, 28),
                    (806, 516, 20), (168, 700, 24), (806, 700, 22)):
        cv.circle(x, y, r, WHITE, alpha=0.92)
        cv.circle(x + r * 0.7, y + 6, r * 0.62, WHITE, alpha=0.92)
        cv.circle(x - r * 0.7, y + 8, r * 0.55, WHITE, alpha=0.92)
    # Stray flour on the floorboards.
    for x, y, rx in ((330, 902, 44), (640, 912, 52), (470, 978, 60),
                      (210, 966, 36), (760, 972, 42)):
        cv.ellipse(x, y, rx, 11, WHITE, alpha=0.8)


def speech_bubble(cv):
    # The proud little "TA-DA!" announcement.
    cv.polygon([(252, 168), (356, 262), (196, 182)], INK)
    cv.polygon([(246, 160), (340, 248), (192, 174)], WHITE)
    cv.rrect(48, 58, 330, 186, 44, INK)
    cv.rrect(57, 67, 321, 177, 38, WHITE)
    draw_text(cv, "TA-DA!", 82, 92, 6, INK)


def downsample(cv):
    """Box-downsample the 2x canvas to 1024x1024 RGB bytes."""
    src = cv.px
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        top = (2 * y) * row
        bot = top + row
        dst = y * 1024 * 3
        for x in range(1024):
            i = top + x * 6
            j = bot + x * 6
            out[dst] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            out[dst + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
            out[dst + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
            dst += 3
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cv = Canvas()
    background(cv)
    props(cv)
    robot_body(cv)
    robot_arms(cv)
    board(cv)
    robot_head(cv)
    flour_dust(cv)
    loaf(cv)
    oven_mitts(cv)
    effects(cv)
    speech_bubble(cv)
    rgb = downsample(cv)
    try:
        os.makedirs("/output", exist_ok=True)
        out = "/output/entry.png"
        size = write_png(out, rgb)
    except OSError:
        os.makedirs("output", exist_ok=True)
        out = os.path.join("output", "entry.png")
        size = write_png(out, rgb)
    print(f"wrote {out}: 1024x1024 PNG, {size} bytes")


if __name__ == "__main__":
    main()
