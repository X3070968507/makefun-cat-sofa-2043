#!/usr/bin/env python3
"""The Cat Who Definitely Didn't Touch the Sofa.

Draws one 1024x1024 PNG with nothing but the Python standard library:
a small hand-rolled rasterizer (supersampled shapes -> zlib PNG).
The scene: a torn sofa cushion, a trail of paw prints, and one very
innocent cat sitting beside it with its paws up.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges


class Canvas:
    def __init__(self, w, h, ss=SS):
        self.w, self.h, self.ss = w, h, ss
        self.pw, self.ph = w * ss, h * ss
        self.buf = bytearray(self.pw * self.ph * 3)

    def _set(self, x, y, rgb):
        if 0 <= x < self.pw and 0 <= y < self.ph:
            i = (y * self.pw + x) * 3
            self.buf[i:i + 3] = bytes(rgb)

    def fill(self, rgb):
        row = bytes(rgb) * self.pw
        for y in range(self.ph):
            self.buf[y * self.pw * 3:(y + 1) * self.pw * 3] = row

    def vgrad(self, y0, y1, top, bottom):
        """Vertical gradient band between y0 and y1 (logical coords)."""
        s = self.ss
        for ly in range(int(y0 * s), int(y1 * s)):
            t = (ly / s - y0) / max(1.0, (y1 - y0))
            rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
            row = bytes(rgb) * self.pw
            self.buf[ly * self.pw * 3:(ly + 1) * self.pw * 3] = row

    def rect(self, x0, y0, x1, y1, rgb):
        s = self.ss
        row = bytes(rgb) * max(0, int((x1 - x0) * s))
        for ly in range(int(y0 * s), int(y1 * s)):
            if 0 <= ly < self.ph:
                a = (ly * self.pw + int(x0 * s)) * 3
                self.buf[a:a + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, rgb):
        s = self.ss
        for ly in range(int((cy - ry) * s), int((cy + ry) * s) + 1):
            dy = (ly / s - cy) / ry
            if abs(dy) > 1:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            self.rect(cx - half, ly / s, cx + half, ly / s + 1.0 / s, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def rrect(self, x0, y0, x1, y1, rad, rgb):
        self.rect(x0 + rad, y0, x1 - rad, y1, rgb)
        self.rect(x0, y0 + rad, x1, y1 - rad, rgb)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.circle(cx, cy, rad, rgb)

    def polygon(self, pts, rgb):
        s = self.ss
        ys = [p[1] for p in pts]
        for ly in range(int(min(ys) * s), int(max(ys) * s) + 1):
            y = ly / s
            nodes = []
            for i in range(len(pts)):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % len(pts)]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    nodes.append(x_a + (y - y_a) / (y_b - y_a) * (x_b - x_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], y, nodes[i + 1], y + 1.0 / s, rgb)

    def line(self, x0, y0, x1, y1, width, rgb):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * self.ss))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb):
        steps = max(8, int(abs(a1 - a0) * 60))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, rgb)
            prev = p

    def downsample(self):
        s, out = self.ss, bytearray(self.w * self.h * 3)
        for y in range(self.h):
            for x in range(self.w):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * self.pw + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += self.buf[i]; g += self.buf[i + 1]; b += self.buf[i + 2]
                o = (y * self.w + x) * 3
                n = s * s
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        return bytes(out)


def write_png(path, w, h, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


# palette
CREAM = (248, 233, 210); WALL_LO = (232, 203, 168)
FLOOR = (176, 124, 82); FLOOR_D = (150, 102, 64)
TEAL = (38, 128, 130); TEAL_D = (27, 96, 100); TEAL_L = (64, 156, 156)
PILLOW = (240, 178, 84); PILLOW2 = (214, 96, 92)
ORANGE = (238, 146, 58); ORANGE_D = (205, 108, 34); CREAM_CAT = (255, 238, 214)
PINK = (244, 150, 160); DARK = (52, 40, 36); WHITE = (255, 252, 246)
GOLD = (246, 196, 76); RUG = (196, 84, 78); RUG_D = (168, 64, 60)


def paw(c, cx, cy, scale, rgb, angle=0.0):
    """One paw print: main pad plus four toes, rotated by angle."""
    ca, sa = math.cos(angle), math.sin(angle)
    def rot(dx, dy):
        return cx + (dx * ca - dy * sa) * scale, cy + (dx * sa + dy * ca) * scale
    x, y = rot(0, 6)
    c.ellipse(x, y, 13 * scale, 10 * scale, rgb)
    for dx, dy in ((-16, -8), (-6, -14), (6, -14), (16, -8)):
        x, y = rot(dx, dy)
        c.ellipse(x, y, 5.5 * scale, 7 * scale, rgb)


def draw():
    c = Canvas(W, H)
    # room: wall, skirting, plank floor
    c.vgrad(0, 730, CREAM, WALL_LO)
    c.rect(0, 700, W, 732, (250, 244, 230))
    c.vgrad(732, H, FLOOR, FLOOR_D)
    for i in range(9):
        y = 732 + i * 34
        c.line(0, y, W, y, 3, FLOOR_D)
    for i in range(7):
        x = 60 + i * 150
        c.line(x, 732 + (i % 3) * 34, x - 30, 766 + (i % 3) * 34, 3, FLOOR_D)

    # crooked picture frame on the wall (someone bumped it)
    c.polygon([(118, 128), (330, 104), (344, 282), (132, 306)], (120, 82, 52))
    c.polygon([(140, 148), (312, 128), (322, 262), (150, 284)], (188, 222, 226))
    c.circle(258, 172, 26, GOLD)
    c.polygon([(150, 284), (226, 208), (282, 252), (322, 262)], (110, 168, 120))
    # wall clock, also slightly askew
    c.circle(838, 190, 74, WHITE)
    c.arc(838, 190, 74, 74, 0, 2 * math.pi, 10, (120, 82, 52))
    c.line(838, 190, 838, 142, 8, DARK)
    c.line(838, 190, 876, 208, 8, DARK)
    c.circle(838, 190, 8, PILLOW2)

    # rug under the scene
    c.ellipse(540, 900, 440, 104, RUG)
    c.ellipse(540, 900, 388, 84, RUG_D)
    c.ellipse(540, 900, 330, 64, RUG)

    # ---- sofa (centre-right) ----
    c.ellipse(620, 830, 318, 26, (150, 58, 54))          # soft shadow on rug
    for lx in (352, 852):                                 # legs
        c.rect(lx, 768, lx + 26, 838, (96, 62, 40))
    c.rrect(320, 372, 920, 660, 64, TEAL_D)               # back
    c.rrect(344, 396, 896, 640, 52, TEAL)
    c.rrect(356, 420, 604, 612, 40, TEAL_L)               # back cushions
    c.rrect(624, 420, 872, 612, 40, TEAL_L)
    c.rrect(300, 540, 420, 792, 48, TEAL_D)               # arms
    c.rrect(820, 540, 940, 792, 48, TEAL_D)
    c.rrect(316, 556, 404, 776, 40, TEAL)
    c.rrect(836, 556, 924, 776, 40, TEAL)
    c.rrect(404, 616, 624, 760, 34, TEAL_L)               # seat cushions
    c.rrect(624, 616, 836, 760, 34, TEAL_L)
    # cushion piping + a soft top highlight so the seats read as padded
    for x0, x1 in ((420, 608), (640, 820)):
        c.line(x0, 636, x1, 636, 6, (96, 182, 180))
        c.line(x0, 742, x1, 742, 6, TEAL)
    c.line(372, 438, 588, 438, 6, (96, 182, 180))
    c.line(640, 438, 856, 438, 6, (96, 182, 180))
    c.rect(404, 740, 836, 786, TEAL_D)                    # base
    # throw pillows
    # tufted buttons on the back cushions
    for bx in (440, 520, 700, 788):
        for by in (472, 548):
            c.circle(bx, by, 9, TEAL_D)
            c.circle(bx - 3, by - 3, 3, TEAL_L)
    c.rrect(428, 500, 556, 628, 30, PILLOW)
    c.rrect(452, 524, 532, 604, 22, (248, 200, 120))
    c.rrect(700, 492, 828, 620, 30, PILLOW2)
    # the crime scene: torn right cushion, stuffing spilling out
    c.polygon([(700, 640), (770, 622), (806, 668), (752, 706), (706, 690)], (250, 246, 238))
    for sx, sy, sr in ((728, 656, 26), (766, 644, 22), (748, 686, 24),
                       (792, 678, 18), (714, 684, 18)):
        c.circle(sx, sy, sr, WHITE)
    for i in range(4):                                    # scratch marks
        x = 724 + i * 22
        c.line(x, 726, x - 14, 776, 6, (18, 66, 70))
    for i in range(3):                                    # scratches on arm
        y = 592 + i * 30
        c.line(848, y, 906, y - 18, 6, (18, 66, 70))
    # a few loose threads
    c.arc(790, 700, 34, 20, 0.2, 2.6, 4, WHITE)
    c.arc(720, 712, 26, 16, 3.4, 5.8, 4, WHITE)

    # ball of yarn that rolled away, string trailing to the sofa
    c.arc(560, 852, 120, 26, 3.3, 6.0, 5, PILLOW2)
    c.circle(448, 848, 42, PILLOW2)
    for a in (0.4, 1.2, 2.0, 2.8):
        c.arc(448, 848, 38, 30, a, a + 2.4, 5, (178, 66, 62))

    # paw-print trail: from the sofa, straight to the suspect
    # stray bits of stuffing scattered on the rug below the tear
    for sx, sy, sr in ((668, 818, 14), (726, 842, 11), (792, 820, 13), (612, 852, 9)):
        c.circle(sx, sy, sr, WHITE)
    trail = [(700, 868, 0.95, 2.6), (604, 898, 1.0, 2.9), (512, 876, 1.0, 3.2),
             (430, 906, 1.05, 3.5), (350, 884, 1.05, 3.8)]
    for x, y, s, a in trail:
        paw(c, x, y, s, (96, 62, 48), a)
    paw(c, 640, 700, 0.8, (20, 74, 78), 0.4)              # print ON the sofa
    paw(c, 520, 668, 0.7, (20, 74, 78), -0.3)

    # ---- the suspect: sitting left, paws up, halo on ----
    cx, base = 218, 916
    c.ellipse(cx, base + 8, 150, 30, (120, 70, 44))      # shadow
    # tail curling around, tip twitching
    c.arc(cx - 96, base - 60, 92, 66, 2.4, 5.6, 34, ORANGE)
    c.arc(cx - 96, base - 60, 92, 66, 4.9, 5.6, 34, ORANGE_D)
    # body
    c.ellipse(cx, base - 118, 104, 124, ORANGE)
    c.ellipse(cx, base - 84, 62, 88, CREAM_CAT)           # belly
    # chest fluff: little zigzag tuft under the chin
    c.polygon([(cx - 34, base - 188), (cx - 17, base - 162), (cx, base - 190),
               (cx + 17, base - 162), (cx + 34, base - 188), (cx + 24, base - 210),
               (cx - 24, base - 210)], CREAM_CAT)
    # tail stripes
    for a in (3.1, 3.7, 4.3):
        tx = cx - 96 + 92 * math.cos(a)
        ty = base - 60 + 66 * math.sin(a)
        c.line(tx - 8, ty - 12, tx + 8, ty + 12, 9, ORANGE_D)
    for i in range(3):                                    # back stripes
        c.arc(cx - 84 + i * 6, base - 190 + i * 44, 30, 16, 3.6, 5.6, 9, ORANGE_D)
        c.arc(cx + 84 - i * 6, base - 190 + i * 44, 30, 16, 3.8, 5.9, 9, ORANGE_D)
    # hind feet
    c.ellipse(cx - 88, base - 12, 46, 24, ORANGE)
    c.ellipse(cx + 88, base - 12, 46, 24, ORANGE)
    for fx in (cx - 88, cx + 88):
        for dx in (-18, 0, 18):
            c.line(fx + dx, base - 30, fx + dx, base - 8, 5, ORANGE_D)
    # raised front paws: "wasn't me"
    c.line(cx - 66, base - 168, cx - 118, base - 268, 40, ORANGE)
    c.line(cx + 66, base - 168, cx + 118, base - 268, 40, ORANGE)
    for px in (cx - 122, cx + 122):
        c.circle(px, base - 282, 34, ORANGE)
        c.ellipse(px, base - 276, 16, 13, PINK)           # paw pads
        for dx, dy in ((-20, -22), (0, -28), (20, -22)):
            c.circle(px + dx, base - 282 + dy, 8, PINK)
    # head
    hy = base - 330
    c.polygon([(cx - 92, hy - 52), (cx - 78, hy - 150), (cx - 18, hy - 96)], ORANGE)
    c.polygon([(cx + 92, hy - 52), (cx + 78, hy - 150), (cx + 18, hy - 96)], ORANGE)
    c.polygon([(cx - 76, hy - 72), (cx - 68, hy - 126), (cx - 34, hy - 92)], PINK)
    c.polygon([(cx + 76, hy - 72), (cx + 68, hy - 126), (cx + 34, hy - 92)], PINK)
    c.circle(cx, hy, 108, ORANGE)
    c.ellipse(cx, hy + 52, 58, 44, CREAM_CAT)             # muzzle
    for dx in (-36, 0, 36):                               # forehead stripes
        c.line(cx + dx, hy - 104, cx + dx, hy - 66, 10, ORANGE_D)
    # big innocent eyes, glancing sideways at the sofa
    for ex in (cx - 46, cx + 46):
        c.ellipse(ex, hy - 18, 30, 36, WHITE)
        c.ellipse(ex + 13, hy - 14, 16, 24, (70, 140, 90))
        c.ellipse(ex + 15, hy - 14, 8, 17, DARK)
        c.circle(ex + 9, hy - 28, 6, WHITE)
    # raised brows
    c.arc(cx - 46, hy - 58, 30, 14, 3.5, 5.9, 7, ORANGE_D)
    c.arc(cx + 46, hy - 58, 30, 14, 3.5, 5.9, 7, ORANGE_D)
    # nose + tiny "o" mouth
    c.polygon([(cx - 13, hy + 34), (cx + 13, hy + 34), (cx, hy + 50)], PINK)
    c.ellipse(cx, hy + 72, 13, 16, (150, 70, 60))
    c.ellipse(cx, hy + 76, 8, 10, (110, 44, 40))
    # whiskers
    for side in (-1, 1):
        for i, dy in enumerate((-6, 10, 26)):
            c.line(cx + side * 52, hy + 44 + dy // 2,
                   cx + side * 138, hy + 30 + dy, 4, (150, 120, 100))
    # blush
    c.ellipse(cx - 78, hy + 40, 20, 12, (246, 170, 150))
    c.ellipse(cx + 78, hy + 40, 20, 12, (246, 170, 150))
    # halo of innocence, with two sparkles for extra believability
    c.arc(cx, hy - 176, 62, 18, 0, 2 * math.pi, 11, GOLD)
    c.arc(cx, hy - 176, 62, 18, 3.4, 5.9, 11, (255, 226, 140))
    for sx, sy, sr in ((cx - 96, hy - 196, 16), (cx + 102, hy - 168, 12)):
        c.polygon([(sx, sy - sr), (sx + sr // 3, sy - sr // 3), (sx + sr, sy),
                   (sx + sr // 3, sy + sr // 3), (sx, sy + sr),
                   (sx - sr // 3, sy + sr // 3), (sx - sr, sy),
                   (sx - sr // 3, sy - sr // 3)], GOLD)

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw()
    rgb = canvas.downsample()
    write_png(os.path.join(out_dir, "entry.png"), W, H, rgb)


if __name__ == "__main__":
    main()
