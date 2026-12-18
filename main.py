"""Tiny flour-dusted robot proudly hoisting a hilariously lopsided sourdough.

Pure-stdlib code-drawn PNG: span-fill rasteriser at 2x supersampling,
box downsample, own zlib/struct PNG encoder. Deterministic.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
SW, SH = W * SS, H * SS
rows = [bytearray(SW * 3) for _ in range(SH)]


def C(hexs):
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


def blend_span(y, x0, x1, col, alpha=1.0):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0))
    x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    r = rows[y]
    if alpha >= 0.999:
        r[x0 * 3:(x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        ia = 1.0 - alpha
        cr, cg, cb = col
        for x in range(x0, x1 + 1):
            i = x * 3
            r[i] = int(r[i] * ia + cr * alpha)
            r[i + 1] = int(r[i + 1] * ia + cg * alpha)
            r[i + 2] = int(r[i + 2] * ia + cb * alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        blend_span(y, cx - dx, cx + dx, col, alpha)


def ring(cx, cy, rx, ry, thick, col, alpha=1.0, a0=0.0, a1=360.0):
    steps = max(24, int(abs(a1 - a0) * 1.2))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                thick, thick, col, alpha)


def poly(pts, col, alpha=1.0):
    p = [(x * SS, y * SS) for x, y in pts]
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
            blend_span(y, xs[i], xs[i + 1], col, alpha)


def capsule(x1, y1, x2, y2, rad, col, alpha=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(2.0, rad * 0.45)))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, rad, rad, col, alpha)


def rrect(x0, y0, x1, y1, rad, col, alpha=1.0):
    poly([(x0 + rad, y0), (x1 - rad, y0), (x1, y0 + rad), (x1, y1 - rad),
          (x1 - rad, y1), (x0 + rad, y1), (x0, y1 - rad), (x0, y0 + rad)],
         col, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        ellipse(cx, cy, rad, rad, col, alpha)


def sparkle(cx, cy, s, col, alpha=0.9):
    poly([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
          (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
          (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
          (cx - s * 0.22, cy - s * 0.22)], col, alpha)


def heart(cx, cy, s, col, alpha=1.0):
    ellipse(cx - s * 0.42, cy - s * 0.25, s * 0.48, s * 0.48, col, alpha)
    ellipse(cx + s * 0.42, cy - s * 0.25, s * 0.48, s * 0.48, col, alpha)
    poly([(cx - s * 0.86, cy - s * 0.05), (cx + s * 0.86, cy - s * 0.05),
          (cx, cy + s * 0.95)], col, alpha)


# lean transform: everything above the stool tips left with the heavy lobe
def L(x, y):
    return (x - max(0.0, 845.0 - y) * 0.115, y)


def lellipse(cx, cy, rx, ry, col, alpha=1.0):
    x, y = L(cx, cy)
    ellipse(x, y, rx, ry, col, alpha)


def lcapsule(x1, y1, x2, y2, rad, col, alpha=1.0):
    ax, ay = L(x1, y1)
    bx, by = L(x2, y2)
    capsule(ax, ay, bx, by, rad, col, alpha)


def lpoly(pts, col, alpha=1.0):
    poly([L(x, y) for x, y in pts], col, alpha)


def lrrect(x0, y0, x1, y1, rad, col, alpha=1.0):
    # sheared rounded rect approximated by sheared polygon + corner discs
    lpoly([(x0 + rad, y0), (x1 - rad, y0), (x1, y0 + rad), (x1, y1 - rad),
           (x1 - rad, y1), (x0 + rad, y1), (x0, y1 - rad), (x0, y0 + rad)],
          col, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        lellipse(cx, cy, rad, rad, col, alpha)


def background():
    top, bot = C("f7e3c2"), C("eecfa5")
    for y in range(SH):
        t = y / SH
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        blend_span(y, 0, SW - 1, col)
    ellipse(512, 470, 430, 430, C("fbeed3"), 0.85)          # halo
    ellipse(512, 470, 430, 430, C("ffffff"), 0.0)
    ring(512, 470, 430, 430, 3, C("e3b87e"), 0.55)
    # faint wall tiles
    for gx in range(70, 1024, 128):
        capsule(gx, 60, gx, 800, 2, C("e8c491"), 0.35)
    for gy in range(120, 820, 128):
        capsule(40, gy, 984, gy, 2, C("e8c491"), 0.35)
    # counter
    poly([(0, 838), (1024, 838), (1024, 1024), (0, 1024)], C("b5794e"))
    poly([(0, 838), (1024, 838), (1024, 866), (0, 866)], C("cd9260"))
    for gx in range(90, 1024, 170):
        capsule(gx, 900, gx + 60, 900, 3, C("9d653c"), 0.5)
    ellipse(470, 880, 300, 34, C("8a552f"), 0.35)           # soft shadow


def stool():
    capsule(392, 852, 368, 968, 15, C("7c4a2d"))
    capsule(560, 852, 588, 968, 15, C("7c4a2d"))
    capsule(380, 928, 578, 928, 9, C("8a552f"))
    rrect(338, 818, 618, 856, 18, C("a5683c"))
    rrect(338, 818, 618, 838, 16, C("c07f4b"))


def flour_sack():
    # slumped sack leaning the same way as the robot, spilling flour
    poly([(742, 968), (758, 842), (806, 800), (872, 806), (902, 968)],
         C("e8dcc4"))
    poly([(758, 842), (806, 800), (872, 806), (884, 880), (770, 884)],
         C("f2e8d2"))
    ellipse(838, 806, 52, 22, C("ffffff"))
    ellipse(820, 796, 34, 16, C("ffffff"))
    rrect(786, 866, 872, 926, 10, C("fffaf0"), 0.95)
    capsule(829, 916, 829, 876, 4, C("c9a15e"))
    for dy in (0, 12, 24):
        capsule(829, 884 + dy, 812, 872 + dy, 4, C("c9a15e"))
        capsule(829, 884 + dy, 846, 872 + dy, 4, C("c9a15e"))
    ellipse(712, 972, 78, 18, C("ffffff"), 0.95)            # spill
    ellipse(668, 980, 40, 12, C("ffffff"), 0.9)
    for x, y, r in ((640, 962, 7), (700, 950, 5), (768, 958, 6), (610, 978, 5)):
        ellipse(x, y, r, r * 0.6, C("ffffff"), 0.9)


def steam_curl(x, y, s, col):
    pts = [(x + s * 0.55 * math.sin(t * 2.4), y - t * s * 2.2)
           for t in [i / 16 for i in range(17)]]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        capsule(x1, y1, x2, y2, 9, col, 0.9)


def loaf():
    # hilariously lopsided: one huge lobe, one apologetic nub, a droop.
    # Raised and tilted so the chef hat and proud face stay visible.
    lellipse(442, 212, 240, 140, C("8f5424"))               # crust shade
    lellipse(436, 196, 240, 140, C("c97e35"))
    lellipse(408, 170, 206, 114, C("e09a47"))
    lellipse(356, 138, 132, 68, C("eda856"), 0.9)           # lit crown
    lellipse(452, 300, 196, 42, C("a8642c"), 0.85)          # underside
    lellipse(448, 288, 190, 38, C("d68c3e"), 0.9)
    lellipse(646, 252, 26, 44, C("8f5424"), 0.8)            # pinch shadow
    lellipse(700, 268, 70, 54, C("8f5424"))                 # tiny nub
    lellipse(696, 258, 68, 52, C("d68c3e"))
    lellipse(686, 242, 42, 30, C("e8a24e"))
    lcapsule(624, 300, 646, 356, 24, C("c97e35"))           # drooping drip
    lellipse(650, 366, 28, 32, C("d68c3e"))
    lellipse(642, 352, 15, 17, C("eda856"))
    # scoring slashes on the big lobe
    for x, y in ((282, 146), (372, 112), (466, 108), (550, 134)):
        lcapsule(x - 34, y + 16, x + 38, y - 18, 13, C("f6ddae"))
        lcapsule(x - 30, y + 12, x + 34, y - 16, 6, C("fff3d6"))
    lcapsule(668, 238, 714, 220, 8, C("f6ddae"))            # nub slash
    # flour dusting on crust
    for x, y, r in ((312, 222, 30), (482, 232, 38), (566, 196, 24),
                    (392, 268, 26), (690, 284, 18)):
        lellipse(x, y, r, r * 0.45, C("ffffff"), 0.35)
    # wavy steam + one steam heart
    steam_curl(286, 84, 30, C("ffffff"))
    steam_curl(540, 76, 26, C("ffffff"))
    heart(414, 52, 30, C("f2a0a0"), 0.9)


def robot():
    teal, teal_d, cream = C("2fa8a0"), C("1f7d78"), C("fdf3df")
    coral, ink = C("f2735c"), C("263238")
    # legs: one planted tiptoe, one kicked up with effort
    lcapsule(452, 742, 446, 812, 24, teal_d)
    lellipse(438, 824, 42, 20, coral)                       # shoe
    lcapsule(540, 740, 612, 786, 24, teal_d)
    lellipse(640, 794, 42, 20, coral)
    lellipse(624, 782, 20, 12, C("ffffff"), 0.5)
    # arms reaching up to hold the loaf high
    lcapsule(398, 620, 296, 362, 32, teal)
    lcapsule(606, 620, 676, 368, 32, teal)
    lellipse(290, 344, 40, 36, cream)                       # mitt hands
    lellipse(682, 352, 38, 34, cream)
    for dx in (-18, 0, 18):                                 # fingers over crust
        lellipse(290 + dx, 316, 11, 17, cream)
        lellipse(682 + dx, 326, 11, 16, cream)
    # body (dark offset copy first for a soft outline)
    lrrect(392, 574, 632, 772, 74, teal_d, 0.55)
    lrrect(386, 566, 626, 766, 74, teal)
    lrrect(386, 566, 626, 640, 74, C("3db8ad"), 0.8)
    # apron
    lpoly([(446, 596), (568, 596), (592, 752), (424, 752)], C("fffaf0"))
    lpoly([(446, 596), (568, 596), (576, 652), (438, 652)], C("fdeeda"))
    lcapsule(470, 596, 488, 566, 8, coral)                  # neck strap
    lcapsule(544, 596, 526, 566, 8, coral)
    heart(507, 678, 26, coral, 0.9)                         # apron heart
    lrrect(472, 712, 542, 748, 10, C("fdeeda"))              # pocket
    lcapsule(472, 722, 542, 722, 4, C("f0dcc0"))
    # flour handprint + patches on apron/body
    lellipse(470, 640, 20, 16, C("ffffff"), 0.95)
    for dx, dy in ((-16, -20), (0, -26), (16, -20)):
        lellipse(470 + dx, 640 + dy, 6, 11, C("ffffff"), 0.95)
    lellipse(584, 724, 30, 20, C("ffffff"), 0.75)
    lellipse(420, 716, 22, 15, C("ffffff"), 0.7)
    # neck + head
    lrrect(478, 540, 536, 586, 14, teal_d)
    lellipse(352, 472, 30, 44, coral)                       # ear caps
    lellipse(662, 472, 30, 44, coral)
    lellipse(352, 472, 15, 26, C("ffb199"))
    lellipse(662, 472, 15, 26, C("ffb199"))
    lrrect(356, 356, 658, 572, 96, cream)
    lrrect(356, 356, 658, 430, 96, C("ffffff"), 0.75)
    # face screen
    lrrect(392, 392, 622, 540, 72, C("22333b"))
    lrrect(392, 392, 622, 452, 72, C("2e454f"), 0.85)
    # huge glossy eyes glancing up at the loaf
    for cx in (462, 552):
        lellipse(cx, 458, 37, 46, C("ffffff"))
        lellipse(cx - 8, 444, 25, 33, ink)
        lellipse(cx - 17, 430, 10, 13, C("ffffff"))
        lellipse(cx + 4, 462, 5, 7, C("ffffff"), 0.9)
    # star sparkles in pupils: beaming with pride
    for cx in (462, 552):
        sx, sy = L(cx - 14, 452)
        sparkle(sx, sy, 11, C("ffd166"))
    # open beaming smile
    pts = []
    for i in range(21):
        a = math.pi * i / 20
        pts.append(L(507 + 44 * math.cos(a), 492 + 38 * math.sin(a)))
    poly(pts, C("f2735c"))
    lellipse(507, 518, 24, 11, C("ff9d8a"))
    # blush + flour smear on cheek
    lellipse(424, 506, 24, 14, C("ffb199"), 0.85)
    lellipse(592, 506, 24, 14, C("ffb199"), 0.85)
    lellipse(604, 470, 20, 12, C("ffffff"), 0.65)
    lellipse(410, 424, 14, 10, C("ffffff"), 0.6)
    lellipse(430, 528, 18, 10, C("ffffff"), 0.55)
    # chef hat, tilted, flour-dusted
    lpoly([(404, 368), (612, 368), (600, 316), (416, 316)], C("ffffff"))
    lellipse(448, 316, 62, 52, C("ffffff"))
    lellipse(530, 298, 72, 60, C("ffffff"))
    lellipse(592, 322, 48, 42, C("fdf3df"))
    lellipse(500, 286, 40, 26, C("ffffff"), 0.9)
    lcapsule(410, 356, 606, 356, 7, C("f0dcc0"))
    lellipse(462, 306, 30, 18, C("f7e8cf"), 0.8)            # flour on hat
    lellipse(566, 330, 22, 13, C("f7e8cf"), 0.8)
    # antenna peeking beside hat with glowing tip
    lcapsule(640, 380, 688, 318, 8, teal_d)
    lellipse(694, 308, 17, 17, C("ffd166"))
    lellipse(688, 302, 6, 6, C("ffffff"))


def speckles():
    # deterministic flour dust in the air + on the counter
    seed = 1234567
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = 120 + seed % 780
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = 120 + seed % 660
        r = 2 + seed % 4
        ellipse(x, y, r, r, C("ffffff"), 0.55)
    for x, y, s in ((150, 300, 26), (880, 240, 30), (842, 470, 22),
                    (140, 560, 20), (900, 640, 18)):
        sparkle(x, y, s, C("ffd166"), 0.9)


def render():
    background()
    flour_sack()
    stool()
    robot()
    loaf()
    # chef-hat band across the forehead, puffs peeking under the loaf,
    # so the kitchen cue stays readable without hiding the face
    for cx, cy, r in ((428, 336, 30), (507, 328, 36), (586, 336, 30)):
        lellipse(cx, cy, r, r * 0.8, C("ffffff"))
    lrrect(384, 338, 630, 374, 16, C("ffffff"))
    lcapsule(392, 366, 622, 366, 5, C("f0dcc0"))
    lellipse(452, 352, 26, 11, C("f7e8cf"), 0.9)            # flour on band
    lellipse(566, 348, 18, 9, C("f7e8cf"), 0.9)
    # hands grip in front of crust bottom edge
    lellipse(290, 344, 40, 36, C("fdf3df"))
    lellipse(682, 352, 38, 34, C("fdf3df"))
    for dx in (-18, 0, 18):
        lellipse(290 + dx, 316, 11, 17, C("fdf3df"))
        lellipse(682 + dx, 326, 11, 16, C("fdf3df"))
    speckles()


def downsample():
    out = []
    for y in range(H):
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        line = bytearray(W * 3)
        for x in range(W):
            i, j = x * 6, x * 3
            line[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            line[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            line[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        out.append(bytes(line))
    return out


def png_bytes(lines):
    raw = b"".join(b"\x00" + ln for ln in lines)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    render()
    data = png_bytes(downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "entry.png"), "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
