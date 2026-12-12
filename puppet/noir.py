"""The "noir" look: dark, one-colour (gold) psychology parables.

A near-black frame, a warm light cone, drifting dust, simple yellow-faced figures, glowing outlines, and cards that carry the lesson
(a counter like WEEK 1 or YEAR 28, one big word, THEN / NOW). The camera never rests and a new picture arrives every two to three seconds.
Captions are two to three words, white, with one gold keyword. See puppet/PARABLE.md for how the stories are written.

A scene carries a "noir" block:
  set   alley | void | pit | tower | board | office       the place (one light, one colour)
  cast  [{"k": "man", "x": 0.7, "act": "talk", "col": "gold", "s": 1.0}, ...]
        k: man | woman | kid | crowd (n people in a row, "gap") | ring | eye | crown | coin | pick | window
  card  {"kind": "counter", "big": "WEEK 1", "small": "7 DAYS LATER", "at": 0.2}
        {"kind": "big", "text": "TRASH.", "at": "@word"}   |  {"kind": "split", "a": "THEN", "b": "NOW"}  |  {"kind": "stat", "n": 20, "unit": "WORKERS"}
        a counter can carry "seq": ["YEAR 14", "YEAR 28", "YEAR 40"]: it ticks through them across the scene
  key   ["word", ...]   words that are lit gold in the captions (otherwise the longest word of each run)
  cam   push | pull | hold | left | right
"""
import math
import random
import re

import numpy as np
import skia
from PIL import Image, ImageDraw

from . import engine as E, vector as V, noir_props as NP

W, H = E.W, E.H
GOLD = (255, 176, 28)
GOLD_HI = (255, 214, 96)
AMBER = (214, 128, 20)
BROWN = (86, 44, 18)
INK = (8, 6, 10)
NAVY = (26, 34, 70)
CROWD = [(52, 86, 190), (190, 52, 60), (60, 160, 90), (150, 90, 200), (236, 120, 40), (40, 150, 170), (110, 76, 58)]
COLS = {"gold": GOLD, "blue": CROWD[0], "red": CROWD[1], "green": CROWD[2], "purple": CROWD[3], "orange": CROWD[4], "teal": CROWD[5], "brown": CROWD[6],
        "white": (236, 232, 224), "grey": (120, 118, 126), "dark": (46, 40, 52)}
PALETTES = {                      # the one light colour of the frame (accent), its highlight, and the hue the walls and earth are tinted with
    "gold": ((255, 176, 28), (255, 214, 96)),
    "teal": ((38, 214, 190), (150, 248, 232)),
    "violet": ((176, 128, 255), (222, 200, 255)),
    "coral": ((255, 112, 96), (255, 182, 168)),
    "sky": ((80, 170, 255), (178, 218, 255)),
}
_PAL = {"name": "gold"}


def set_palette(name):
    """switch the accent colour of the whole look (the figures, light, cards and the caption keyword)"""
    global GOLD, GOLD_HI
    name = name if name in PALETTES else "teal"
    GOLD, GOLD_HI = PALETTES[name]
    COLS["gold"] = GOLD
    _PAL["name"] = name


def tn(c):
    """a warm brown of the original look re-tinted to the palette's hue, same lightness"""
    import colorsys
    if _PAL["name"] == "gold":
        return c
    h, sat, _ = colorsys.rgb_to_hsv(*[v / 255 for v in GOLD])
    r, g, b = colorsys.hsv_to_rgb(h, 0.55, max(c) / 255 * 1.05)
    return (int(r * 255), int(g * 255), int(b * 255))


SETS = ("alley", "void", "pit", "tower", "board", "office")
CAMS = ("push", "pull", "hold", "left", "right")
CARDS = ("counter", "big", "split", "stat")
KINDS = ("man", "woman", "kid", "crowd", "ring", "eye", "crown", "coin", "pick", "window") + tuple(k for k in NP.PROPS if k != "window")
ACTS = ("stand", "talk", "point", "dig", "slump", "cheer", "reach", "cower", "shove", "climb", "lean", "run")


def ease(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def back(k):
    k = max(0.0, min(1.0, k)) - 1
    return 1 + 2.2 * k ** 3 + 1.2 * k ** 2


def _rng(seed):
    return random.Random(seed)


# ------------------------------------------------------------------ the place
def dust(t, seed, n=46, lit=1.0):
    r = _rng(seed)
    for _ in range(n):
        x, y, s, sp = r.uniform(0, W), r.uniform(0, H), r.uniform(2, 6), r.uniform(8, 26)
        a = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 0.8 + x))) * 150 * lit
        V.oval((x + 18 * math.sin(t * 0.4 + y)) % W, (y - sp * t) % H, s, s, V.paint(GOLD_HI, a, blur=1.5))


def shafts(t):
    for i, x in enumerate((-100, 240, 620, 940)):
        sway = 24 * math.sin(t * 0.3 + i)
        V.poly([(x + sway, 0), (x + sway + 110, 0), (x + sway - 250, H), (x + sway - 360, H)], V.paint(GOLD, 9 + 5 * math.sin(t * 0.5 + i)))


def spot(cx, top, base, spread, t, a=120):
    """a lamp's light cone with a pool of light on the ground"""
    V.poly([(cx - 26, top), (cx + 26, top), (cx + spread, base), (cx - spread, base)],
           V.paint(shader=V.lin(cx, top, cx, base, [(0, GOLD_HI + (a,)), (1, GOLD + (10,))])))
    V.oval(cx, base, spread * 1.1, 56, V.paint(shader=V.rad(cx, base, spread * 1.1, [(0, GOLD_HI + (a * 0.7,)), (1, GOLD + (0,))])))
    V.oval(cx, top, 40, 14, V.paint(GOLD_HI, 255))
    V.glow(cx, top, 120, GOLD_HI, 130 + 25 * math.sin(t * 3))


GROUND_Y = 1500


def place(kind, t, seed):
    V.rect(0, 0, W, H, V.paint(shader=V.lin(0, 0, 0, H, [(0, (6, 5, 10)), (0.6, tn((16, 10, 12))), (1, (4, 3, 6))])))
    if kind == "alley":
        V.rect(0, 120, W, GROUND_Y, V.paint(shader=V.lin(0, 0, 0, GROUND_Y, [(0, tn((28, 14, 10))), (1, tn((70, 34, 20)))])))
        r = _rng(seed)
        for row in range(14):
            y = 130 + row * 90
            V.line(0, y, W, y, tn((20, 10, 8)), 4, 120)
            for c in range(-1, 9):
                x = c * 150 + (75 if row % 2 else 0)
                V.line(x, y, x, y + 90, tn((20, 10, 8)), 4, 120)
        V.rrect(430, 560, 650, GROUND_Y - 10, 8, V.paint(tn((16, 10, 12))))          # a door
        V.rrect(448, 580, 632, GROUND_Y - 10, 6, V.paint(tn((30, 18, 16))))
        V.rect(0, GROUND_Y, W, H, V.paint((10, 8, 10)))
        for x in (110, 880):                                                     # bins
            V.rrect(x, GROUND_Y - 150, x + 100, GROUND_Y, 8, V.paint((22, 20, 26)))
            V.rrect(x - 8, GROUND_Y - 170, x + 108, GROUND_Y - 146, 6, V.paint((34, 30, 38)))
        spot(540, 330, GROUND_Y + 40, 330, t)
    elif kind == "pit":
        for i in range(12):
            y = 220 + i * 120
            c = V.mixc(tn((84, 52, 30)), tn((26, 17, 12)), i / 11)
            V.rect(0, y, W, y + 124, V.paint(c))
            r = _rng(seed + i)
            for _ in range(9):
                V.oval(r.uniform(0, W), y + r.uniform(10, 110), r.uniform(6, 22), r.uniform(4, 12), V.paint(V.mixc(c, (0, 0, 0), 0.35), 200))
        V.rect(0, 0, W, 220, V.paint((8, 6, 12)))
        V.rect(0, 190, W, 230, V.paint(tn((70, 44, 22))))
        spot(540, 300, 1100, 300, t, 90)
    elif kind == "tower":
        x0, x1, top = 300, 780, 330
        V.rrect(x0, top, x1, H, 10, V.paint((22, 20, 30)))
        r = _rng(seed)
        for row in range(14):
            for col in range(4):
                lit = r.random() < 0.55 or row < 2
                V.rrect(x0 + 40 + col * 108, top + 50 + row * 96, x0 + 40 + col * 108 + 66, top + 50 + row * 96 + 52, 5,
                        V.paint(GOLD if lit else (34, 32, 44), 230 if lit else 255))
    elif kind == "board":
        n = 10
        for j in range(n):
            y0 = 760 + 1160 * (j / n) ** 1.5 / 1.0 * 0.62
            y1 = 760 + 1160 * ((j + 1) / n) ** 1.5 * 0.62
            for i in range(-6, n + 6):
                k0 = (i - 5) * (60 + 140 * j / n) + 540
                k1 = (i - 5 + 1) * (60 + 140 * j / n) + 540
                f0, f1 = (i - 5) * (60 + 140 * (j + 1) / n) + 540, (i - 4) * (60 + 140 * (j + 1) / n) + 540
                V.poly([(k0, y0), (k1, y0), (f1, y1), (f0, y1)], V.paint((236, 228, 214) if (i + j) % 2 == 0 else (20, 18, 24)))
        V.rect(0, 0, W, 760, V.paint((6, 5, 10)))
        V.glow(540, 900, 520, GOLD, 60)
    elif kind == "office":
        V.rect(0, GROUND_Y, W, H, V.paint((12, 10, 14)))
        for i in range(5):
            V.rrect(90 + i * 190, 520 + (i % 2) * 40, 90 + i * 190 + 130, 760, 8, V.paint((28, 26, 38)))
            V.rrect(104 + i * 190, 534 + (i % 2) * 40, 90 + i * 190 + 116, 746, 6, V.paint(GOLD if (i * 7 + seed) % 3 else (40, 38, 52), 200))
        spot(540, 260, GROUND_Y + 30, 360, t, 70)
    else:
        V.glow(540, 960, 760, GOLD, 22)
    shafts(t)
    dust(t, seed + 5)


# ------------------------------------------------------------------ figures
def eyes(x, y, s, look=0.0, wide=1.0, blink=False):
    for dx in (-24, 24):
        V.oval(x + dx * s, y, 17 * s * wide, 17 * s * wide, V.paint((255, 250, 238)))
        V.oval(x + (dx + 6 * look) * s, y, 8 * s, 8 * s, V.paint((20, 12, 8)))
        V.oval(x + (dx + 6 * look) * s - 3 * s, y - 3 * s, 3 * s, 3 * s, V.paint((255, 255, 255)))
        if blink:
            V.oval(x + dx * s, y, 19 * s, 19 * s, V.paint(GOLD))


def person(x, y, s, t, act="stand", col=None, face=1, seed=0, mood="calm", pointing=None):
    """a yellow-faced figure: round head, big eyes, a plain coat, navy legs. y = the ground under the feet"""
    col = col or GOLD
    ph = t * 2.6 + seed * 1.7
    bob = 4 * math.sin(ph * 0.7) + (7 * max(0.0, math.sin(ph)) ** 6 if act == "talk" else 0)
    slump = 26 if act in ("slump", "cower") else 0
    cx = x
    cv = V.cv
    cv.save()
    rise = 0
    if act == "climb":
        rise = 120 + 90 * math.sin(t * 1.3 + seed)
    cv.translate(cx, y - rise * s)
    if act == "lean":
        cv.rotate(-11 * face, 0, 0)
    elif act == "run":
        cv.rotate(-6 * face, 0, 0)
    cv.scale(s * face, s)
    V.soft_shadow(0, 4, 90, 18, (0, 0, 0), 150)
    for dx in (-28, 28):                                                            # legs
        lift = 0
        if act in ("climb", "run"):
            lift = max(0.0, math.sin(t * (9 if act == "run" else 3.2) + (0 if dx < 0 else math.pi) + seed)) * (70 if act == "climb" else 46)
        V.rrect(dx - 17, -210 - lift * 0.4, dx + 17, -14 - lift, 14, V.paint(NAVY))
        V.rrect(dx - 25, -26 - lift, dx + 25, 2 - lift, 10, V.paint((190, 190, 200)))
    body_top = -430 + slump - bob
    V.rrect(-74, body_top, 74, -180, 40, V.paint(col))
    V.rrect(-74, body_top, 74, -180, 40, V.paint(V.lite(col, 0.4), 120, stroke=6))
    if act != "climb":
        V.rrect(-34, body_top + 120, 34, body_top + 170, 12, V.paint(V.dark(col, 0.25)))           # (no front pocket when seen from behind)
    arm = V.paint(col, stroke=34)
    sh_y = body_top + 44
    if act == "point" or pointing:
        V.line(60, sh_y, 190, sh_y - 64 + 8 * math.sin(ph), col, 34)
        V.line(-60, sh_y, -74, sh_y + 150, col, 34)
    elif act == "cheer":
        V.line(60, sh_y, 110, sh_y - 150 - 20 * math.sin(ph * 2), col, 34)
        V.line(-60, sh_y, -110, sh_y - 150 + 20 * math.sin(ph * 2), col, 34)
    elif act == "reach":
        V.line(60, sh_y, 170, sh_y + 20 + 10 * math.sin(ph), col, 34)
        V.line(-60, sh_y, -70, sh_y + 150, col, 34)
    elif act == "dig":
        sw = math.sin(t * 4 + seed)
        V.line(60, sh_y, 120 + 30 * sw, sh_y + 100 - 40 * sw, col, 34)
        V.line(-60, sh_y, 90 + 30 * sw, sh_y + 130 - 40 * sw, col, 34)
        V.line(100 + 30 * sw, sh_y + 110 - 40 * sw, 190 + 70 * sw, sh_y - 110 + 140 * (sw + 1) / 2, (150, 120, 90), 14)
        V.poly([(170 + 70 * sw, sh_y - 130 + 140 * (sw + 1) / 2), (260 + 70 * sw, sh_y - 90 + 140 * (sw + 1) / 2), (190 + 70 * sw, sh_y - 70 + 140 * (sw + 1) / 2)], V.paint((200, 200, 210)))
    elif act == "shove":
        V.line(60, sh_y, 190 + 16 * math.sin(ph * 2), sh_y + 20, col, 34)
        V.line(-60, sh_y, 150 + 16 * math.sin(ph * 2), sh_y + 50, col, 34)
    elif act == "climb":
        up = math.sin(t * 3.2 + seed)
        V.line(60, sh_y, 130, sh_y - 90 - 40 * up, col, 34)
        V.line(-60, sh_y, -130, sh_y - 90 + 40 * up, col, 34)
    elif act == "run":
        sw = math.sin(t * 9 + seed)
        V.line(60, sh_y, 100 + 60 * sw, sh_y + 110, col, 34)
        V.line(-60, sh_y, -100 - 60 * sw, sh_y + 110, col, 34)
    elif act == "lean":
        V.line(60, sh_y, 190, sh_y + 20, col, 34)
        V.line(-60, sh_y, 160, sh_y + 60, col, 34)
    elif act == "cower":
        V.line(60, sh_y, 20, sh_y - 70, col, 34)
        V.line(-60, sh_y, -20, sh_y - 70, col, 34)
    else:
        sw = 5 * math.sin(ph * 0.5) + (14 * max(0.0, math.sin(ph)) ** 8 if act == "talk" else 0)
        V.line(60, sh_y, 74, sh_y + 150 - sw, col, 34)
        V.line(-60, sh_y, -74, sh_y + 150, col, 34)
    hy = body_top - 62 + (14 if act == "slump" else 0)
    V.oval(0, hy, 78, 82, V.paint(col))                                                # head
    V.oval(0, hy, 78, 82, V.paint(V.lite(col, 0.45), 130, stroke=6))
    V.oval(0, hy - 62, 66, 30, V.paint(V.dark(col, 0.4)))                              # hair
    if act == "climb":                                                                  # seen from behind: all hair, no face
        V.oval(0, hy - 4, 80, 84, V.paint(V.dark(col, 0.4)))
        for sx in (-1, 1):
            V.oval(sx * 130, sh_y - 90 + sx * 40 * math.sin(t * 3.2 + seed), 20, 20, V.paint(V.lite(col, 0.3)))     # hands on the rungs
        cv.restore()
        return
    wide = 1.0 + (0.45 if mood == "shock" else 0)
    eyes(0, hy - 6, 1.0, 0.7 if act not in ("slump",) else 0.0, wide, blink=(int(t * 2 + seed * 3) % 9 == 0 and (t * 2 + seed * 3) % 1 < 0.12))
    if mood == "grim" or act in ("slump", "shove"):
        V.curve([(-26, hy + 40), (0, hy + 28), (26, hy + 40)], V.paint((70, 30, 10), stroke=7))
        V.line(-42, hy - 34, -10, hy - 24, (70, 30, 10), 8)
        V.line(42, hy - 34, 10, hy - 24, (70, 30, 10), 8)
    elif act == "talk":
        V.oval(0, hy + 36, 16, 8 + 8 * max(0.0, math.sin(ph * 3)), V.paint((90, 30, 10)))
    else:
        V.curve([(-24, hy + 34), (0, hy + 46), (24, hy + 34)], V.paint((90, 40, 10), stroke=7))
    cv.restore()


def ring(x, y, r, t, face=False, crown=False, col=None):
    col = col or GOLD
    V.glow(x, y, r * 1.5, col, 90)
    V.oval(x, y, r, r, V.paint(col, 255, stroke=r * 0.16))
    V.oval(x, y, r * 0.86, r * 0.86, V.paint(V.lite(col, 0.4), 160, stroke=4))
    if face:
        person_head(x, y + 10, r * 0.0 + 1.0 * r / 150)
    if crown:
        s = r / 150
        V.poly([(x - 80 * s, y - 70 * s), (x - 80 * s, y - 130 * s), (x - 40 * s, y - 95 * s), (x, y - 140 * s), (x + 40 * s, y - 95 * s), (x + 80 * s, y - 130 * s), (x + 80 * s, y - 70 * s)], V.paint(col))


def person_head(x, y, s, col=None):
    col = col or GOLD
    V.oval(x, y, 78 * s, 82 * s, V.paint(col))
    eyes(x, y - 6 * s, s)
    V.curve([(x - 24 * s, y + 34 * s), (x, y + 46 * s), (x + 24 * s, y + 34 * s)], V.paint((90, 40, 10), stroke=7 * s))


def eye_closeup(x, y, s, t, cold=True):
    rx, ry = 380 * s, 230 * s
    V.oval(x, y, rx, ry, V.paint((226, 214, 230)))
    V.oval(x, y, rx * 0.5, rx * 0.5, V.paint((120, 108, 150) if cold else GOLD))
    V.oval(x, y, rx * 0.2, rx * 0.2, V.paint((8, 6, 10)))
    V.oval(x - rx * 0.12, y - rx * 0.12, rx * 0.07, rx * 0.07, V.paint((255, 255, 255)))
    lid = ease((math.sin(t * 0.6) + 1) / 2) * 0.12
    V.rect(x - rx, y - ry - 20, x + rx, y - ry + (ry * (0.9 + lid)), V.paint((8, 6, 10), 255)) if False else None
    V.poly([(x - rx - 10, y - ry * 0.1), (x - rx * 0.4, y - ry * 1.1), (x + rx * 0.4, y - ry * 1.1), (x + rx + 10, y - ry * 0.1), (x + rx + 10, y - ry * 1.4), (x - rx - 10, y - ry * 1.4)],
           V.paint((8, 6, 10)))


def coin(x, y, r, t):
    V.glow(x, y, r * 2.2, GOLD, 90 + 30 * math.sin(t * 4))
    V.oval(x, y, r, r, V.paint(GOLD))
    V.oval(x, y, r * 0.72, r * 0.72, V.paint(V.dark(GOLD, 0.25), 255, stroke=5))
    V.line(x - r * 0.3, y - r * 0.3, x + r * 0.1, y - r * 0.6, GOLD_HI, 6)


def window(x, y, s, t):
    V.rrect(x - 90 * s, y - 130 * s, x + 90 * s, y + 130 * s, 10 * s, V.paint((24, 22, 34)))
    V.rrect(x - 74 * s, y - 114 * s, x + 74 * s, y + 114 * s, 8 * s, V.paint(GOLD, 235))
    V.line(x, y - 114 * s, x, y + 114 * s, (24, 22, 34), 8 * s)
    V.line(x - 74 * s, y, x + 74 * s, y, (24, 22, 34), 8 * s)
    V.glow(x, y, 300 * s, GOLD, 60)


def figure(c, t, ent):
    k = c.get("k", "man")
    x = c.get("x", 0.5) * W
    y = c.get("y", GROUND_Y + 30) if not isinstance(c.get("y"), float) or c["y"] > 5 else c["y"] * H
    s = c.get("s", 1.0) * 1.55
    col = COLS.get(c.get("col", "gold"), GOLD)
    a = c.get("act", "stand")
    face = -1 if c.get("face") in (-1, "left") else 1
    seed = int(c.get("seed", int(x) % 7))
    k0 = ease(ent / 0.45)
    if k0 <= 0:
        return
    if k in NP.PROPS and k not in ("window",):
        py = c.get("y", GROUND_Y + 30)
        NP.draw(k, x, py if not isinstance(py, float) or py > 5 else py * H, c.get("s", 1.0), t, ent, c)
        return
    if k in ("man", "woman", "kid"):
        sc_ = s * (0.62 if k == "kid" else 1.0)
        person(x + (1 - k0) * 80 * face * -1, y, sc_, t, a, col, face, seed, c.get("mood", "calm"))
    elif k == "crowd":
        n = max(2, min(12, int(c.get("n", 6))))
        gap = c.get("gap", 1.0)
        width = min(W - 120, n * 120 * gap * s)
        for i in range(n):
            xi = x - width / 2 + (width * (i + 0.5) / n)
            ci = CROWD[(i + seed) % len(CROWD)]
            lag = ease((ent - i * 0.05) / 0.4)
            if lag <= 0:
                continue
            ai = a
            if c.get("fall") is not None and i in c["fall"]:
                ai = "slump"
            person(xi, y + 20 * (1 - lag), s * 0.40, t, ai, ci, 1 if i % 2 else -1, seed + i)
    elif k == "ring":
        ring(x, y if c.get("y") else 900, 180 * s * (0.6 + 0.4 * back(ent / 0.6)), t, face=bool(c.get("face")), crown=bool(c.get("crown")))
    elif k == "crown":
        ring(x, 900, 150 * s, t, face=True, crown=True)
    elif k == "eye":
        eye_closeup(x, y if c.get("y") else 900, s, t)
    elif k == "coin":
        coin(x, y if c.get("y") else 900, 70 * s * back(ent / 0.5), t)
    elif k == "window":
        window(x, y if c.get("y") else 900, s, t)
    elif k == "pick":
        V.line(x - 120 * s, 1100, x + 120 * s, 800, (150, 120, 90), 18)
        V.poly([(x + 60 * s, 760), (x + 220 * s, 840), (x + 120 * s, 880)], V.paint((210, 210, 220)))


# ------------------------------------------------------------------ cards
def _font(size):
    return E.tfont(size)


def text_c(img, text, cx, cy, size, fill, stroke=0, sfill=(0, 0, 0), alpha=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    f = _font(size)
    w = d.textlength(text, font=f)
    d.text((cx - w / 2, cy - size * 0.62), text, font=f, fill=tuple(fill) + (int(255 * alpha),), stroke_width=stroke, stroke_fill=tuple(sfill) + (int(255 * alpha),))


def card_back(x0, y0, x1, y1, a=1.0, tilt=0.0):
    cv = V.cv
    cv.save()
    cv.rotate(tilt, (x0 + x1) / 2, (y0 + y1) / 2)
    V.rrect(x0 + 8, y0 + 14, x1 + 8, y1 + 14, 20, V.paint((0, 0, 0), 120 * a, blur=14))
    V.rrect(x0, y0, x1, y1, 20, V.paint((30, 28, 40), 230 * a))
    V.rrect(x0, y0, x1, y1, 20, V.paint(GOLD, 90 * a, stroke=3))
    cv.restore()


def draw_card_shapes(card, u, clk_t):
    """the plate behind a card's text (skia); the words are written afterwards with PIL"""
    kind = card["kind"]
    k = ease((u - clk_t) / 0.35)
    if k <= 0:
        return
    if kind == "counter":
        card_back(330 - 40, 380, 750 + 40, 640, k, tilt=-2.5 * (1 - k) - 1.5)
    elif kind == "stat":
        card_back(110, 150, 520, 300, k)
    elif kind == "split":
        x = 540
        V.line(x, 0, x, H * (0.2 + 0.8 * k), GOLD, 6, 220)
        V.glow(x, 0, 260, GOLD, 80)
    elif kind == "big":
        V.rrect(120, 420, 960, 640, 24, V.paint((8, 6, 10), 150 * k))


def draw_card_text(img, card, u, t0, seq_n=0):
    kind = card["kind"]
    k = ease((u - t0) / 0.35)
    if k <= 0:
        return
    if kind == "counter":
        big = card.get("big", "")
        if card.get("seq"):
            idx = min(len(card["seq"]) - 1, int(max(0.0, u - t0) / max(0.6, card.get("each", 1.7))))
            big = card["seq"][idx]
        if card.get("small"):
            text_c(img, card["small"].upper(), 540, 430, 46, (190, 184, 170), alpha=k)
        text_c(img, big.upper(), 540, 540, 120 if len(big) < 10 else 96, (240, 236, 226), alpha=k)
    elif kind == "stat":
        text_c(img, str(card.get("n", "")), 300, 235, 128, GOLD, alpha=k)
        text_c(img, card.get("unit", "").upper(), 470, 262, 40, (240, 236, 226), alpha=k)
    elif kind == "split":
        text_c(img, card.get("a", "THEN").upper(), 300, 300, 70, GOLD, alpha=k)
        text_c(img, card.get("b", "NOW").upper(), 790, 300, 70, (190, 184, 170), alpha=k)
    elif kind == "big":
        sz = int(card.get("size", 140))
        sc_ = back(k) if k < 1 else 1.0
        text_c(img, card.get("text", "").upper(), 540, 520, int(sz * min(1.08, 0.4 + 0.6 * sc_)), card.get("col", GOLD) if isinstance(card.get("col"), (tuple, list)) else GOLD, stroke=6, sfill=(8, 6, 10), alpha=k)


# ------------------------------------------------------------------ the scene
def _time(sc, v, ctx, default):
    if v is None:
        return default
    if isinstance(v, str) and v.startswith("@"):
        return max(0.0, ctx.nt(sc["_i"], v[1:]))
    return float(v)


ANCHORS = {"roof": (-125, -410, 125), "table": (0, -190, 0), "hill": (0, -270, 0), "chair": (0, -190, 0), "bed": (0, -120, 0), "boat": (0, -120, 0)}


def stack(cast):
    """things with "on": "roof" (etc.) are placed on top of that thing in the same scene; people stand on its other side"""
    out = []
    for c in cast:
        base = next((b for b in cast if b.get("k") == c.get("on")), None) if c.get("on") else None
        if base is None:
            out.append(c)
            continue
        dx, dy, pdx = ANCHORS.get(base["k"], (0, -200, 0))
        bs = base.get("s", 1.0)
        by = base.get("y", GROUND_Y + 30)
        c = dict(c)
        c["x"] = base.get("x", 0.5) + ((pdx if c.get("k") in ("man", "woman", "kid") else dx) * bs) / W
        c["y"] = by + dy * bs
        out.append(c)
    return out


def draw_scene(img, sc, u, D, ctx):
    nr = sc.get("noir") or {}
    seed = int(sc.get("_i", 0)) * 11 + 3
    t = sc.get("_start", 0.0) + u
    V.begin()
    cvs = V.cv
    cam = nr.get("cam", "push")
    k = u / max(D, 0.1)
    z = {"push": 1.0 + 0.10 * k, "pull": 1.10 - 0.10 * k, "hold": 1.0 + 0.012 * math.sin(t * 0.5), "left": 1.05, "right": 1.05}.get(cam, 1.0)
    dx = {"left": 36 * (0.5 - k) * 2, "right": -36 * (0.5 - k) * 2}.get(cam, 0.0)
    if sc.get("_i", 0) == 0:
        z *= 1.0 + 0.12 * (1 - ease(u / 1.0))
    hit = float(sc.get("_hit", 0.0))                      # 1 as a caption run is spoken, back to 0 in a fraction of a second
    z *= 1.0 + 0.045 * hit * hit
    sh = 9 * hit
    cvs.translate(W / 2 + dx + sh * math.sin(t * 61), H / 2 + 6 * math.sin(t * 0.7) + sh * math.cos(t * 53))
    cvs.scale(z, z)
    cvs.translate(-W / 2, -H / 2)
    place(nr.get("set", "void"), t, seed)
    for c in sorted(stack(nr.get("cast", [])), key=lambda c: c.get("k") not in NP.PROPS):          # props behind the people
        at = _time(sc, c.get("at"), ctx, 0.0)
        figure(c, t, u - at)
    cvs.resetMatrix()
    card = nr.get("card")
    t0 = 0.0
    if card:
        t0 = _time(sc, card.get("at"), ctx, 0.2)
        draw_card_shapes(card, u, t0)
    img.paste(V.to_pil(), (0, 0))
    if card:
        draw_card_text(img, card, u, t0)
    glow_vignette(img)


_VIG = {}


def glow_vignette(img):
    if "m" not in _VIG:
        yy, xx = np.mgrid[0:H:8, 0:W:8]
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.65)) ** 2)
        m = np.clip(1.18 - d * 0.7, 0.25, 1.0)
        _VIG["m"] = Image.fromarray((m * 255).astype("uint8")).resize((W, H), Image.BILINEAR)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img.paste(Image.composite(img, dark, _VIG["m"]))


# ------------------------------------------------------------------ captions
STOP = set("a an the and or but of to in on at for with from by as is are was were be been it its this that these those he she they them his her their you your i we our my me so if then than not no".split())


def keyword(run, keys):
    low = [re.sub(r"[^\w']", "", w).lower() for w in run]
    for i, w in enumerate(low):
        if w in keys:
            return i
    cand = [(len(w), -i) for i, w in enumerate(low) if w and w not in STOP]
    return -max(cand)[1] if cand else len(run) - 1


def hit_at(timed, u, span=0.2):
    """punch strength 1..0 since the narrator last began a caption run"""
    if not timed:
        return 0.0
    groups = E.caption_groups([w for w, _ in timed])
    ts = [timed[g[0]][1] for g in groups if timed[g[0]][1] <= u]
    if not ts:
        return 0.0
    return max(0.0, 1 - (u - ts[-1]) / span)


def captions(img, timed, u, keys=(), y=1030, size=76):
    """two or three words at a time, centred in the frame, white with one gold keyword; the run appears when its first word is spoken"""
    if not timed:
        return
    words = [w for w, _ in timed]
    groups = E.caption_groups(words)
    active = 0
    for k, (_, tw) in enumerate(timed):
        if u >= tw:
            active = k
    if u < timed[0][1] - 0.05:
        return
    g = next((g for g in groups if g[0] <= active <= g[1]), groups[0])
    run = [re.sub(r"[“”\"]", "", w).upper() for w in words[g[0]:g[1] + 1]]
    keys = {re.sub(r"[^\w']", "", k).lower() for k in keys}
    gi = keyword(run, keys)
    d = ImageDraw.Draw(img)
    while True:
        f = E.tfont(size)
        sp = d.textlength(" ", font=f)
        ws = [d.textlength(w, font=f) for w in run]
        if sum(ws) + sp * (len(run) - 1) <= W - 160 or size <= 46:
            break
        size -= 4
    if len(run) > 2 and sum(ws) + sp * (len(run) - 1) > W - 160:
        pass
    pop = ease((u - timed[g[0]][1]) / 0.12)
    big = 1 + 0.22 * max(0.0, 1 - (u - timed[g[0]][1]) / 0.18)
    xx = (W - (sum(ws) + sp * (len(run) - 1))) / 2
    for i, (w, ww) in enumerate(zip(run, ws)):
        if i == gi and big > 1.01:
            fk = E.tfont(int(size * big))
            d.text((xx - (d.textlength(w, font=fk) - ww) / 2, y - size * 0.6 - (1 - pop) * 10 - size * (big - 1) * 0.5), w, font=fk, fill=GOLD, stroke_width=8, stroke_fill=(6, 4, 8))
        else:
            d.text((xx, y - size * 0.6 - (1 - pop) * 10), w, font=f, fill=GOLD if i == gi else (255, 255, 255), stroke_width=8, stroke_fill=(6, 4, 8))
        xx += ww + sp
