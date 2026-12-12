"""Things the noir stories can show: props and animals drawn as glowing outlines in the palette's one colour, and the check that
every thing and action the narration names is actually on screen.

A prop is a cast entry {"k": "ladder", "x": 0.3, "s": 1.0, "act": ...}; x is the horizontal place (0 to 1), the base stands on the ground.
NEEDS maps the words a narrator may use to the cast kind (or actor action) that draws them; audit() refuses a scene that says a word
without drawing it, so the picture always shows what is said."""
import math
import re

from . import vector as V

PROPS = ("ladder", "roof", "loaf", "dog", "jar", "net", "hill", "tree", "cloud", "star", "sun", "moon", "door", "chair", "table", "cake", "key", "lantern",
         "book", "letter", "flower", "heart", "bird", "cat", "fish", "boat", "bell", "bed", "clock", "well", "bucket", "sack", "ghost")

# word (singular or plural, lower case) -> the cast kinds that satisfy it
NEEDS = {
    "ladder": ("ladder",), "roof": ("roof",), "rooftop": ("roof",), "house": ("roof",), "cottage": ("roof",),
    "bread": ("loaf",), "loaf": ("loaf",), "loaves": ("loaf",), "slice": ("loaf", "cake"), "bite": ("loaf", "cake"), "crumbs": ("loaf",),
    "dog": ("dog",), "dogs": ("dog",), "puppy": ("dog",), "jar": ("jar",), "jars": ("jar",), "bottle": ("jar",), "net": ("net",),
    "hill": ("hill",), "mountain": ("hill",), "tree": ("tree",), "trees": ("tree",), "cloud": ("cloud",), "clouds": ("cloud",),
    "star": ("star",), "stars": ("star",), "sun": ("sun",), "moon": ("moon",), "moonlight": ("moon",), "door": ("door",), "chair": ("chair",), "chairs": ("chair",),
    "table": ("table",), "cake": ("cake",), "key": ("key",), "lantern": ("lantern",), "lamp": ("lantern",), "lighthouse": ("lantern",), "candle": ("lantern",),
    "book": ("book",), "books": ("book",), "letter": ("letter",), "letters": ("letter",), "flower": ("flower",), "flowers": ("flower",), 
    "heart": ("heart",), "bird": ("bird",), "birds": ("bird",), "cat": ("cat",), "fish": ("fish",), "boat": ("boat",), "ship": ("boat",), 
    "bell": ("bell",), "bells": ("bell",), "bed": ("bed",), "clock": ("clock",), "clocks": ("clock",), "well": ("well",), "bucket": ("bucket",), "sack": ("sack",), "bag": ("sack",),
    "window": ("window",), "ghost": ("ghost",), "ghosts": ("ghost",), "coin": ("coin",), "coins": ("coin",), "crown": ("crown",), "king": ("crown",), "queen": ("crown",),
    "crowd": ("crowd",), "town": ("crowd",), "village": ("crowd",), "villagers": ("crowd",), "everyone": ("crowd",), "neighbours": ("crowd",), "people": ("crowd",), "children": ("crowd",),
    "eye": ("eye",), "eyes": ("eye",), "pickaxe": ("pick",),
}
# an action word -> the actor actions that draw it
ACTS_FOR = {"climb": ("climb",), "climbed": ("climb",), "climbs": ("climb",), "climbing": ("climb",), "lean": ("lean",), "leaned": ("lean",), "leans": ("lean",), "leaning": ("lean",),
            "dig": ("dig",), "dug": ("dig",), "digging": ("dig",), "dance": ("cheer",), "danced": ("cheer",), "dancing": ("cheer",), "run": ("run",), "ran": ("run",), "running": ("run",),
            "reached": ("reach",), "pointed": ("point",), "hid": ("cower",), "shoved": ("shove",)}
PEOPLE = ("man", "woman", "kid", "crowd")
STOP_CONTEXT = {"a", "the"}


def pal():
    from . import noir as N
    return N.GOLD, N.GOLD_HI


def body_c():
    from . import noir as N
    return V.mixc((18, 20, 28), N.GOLD, 0.28)


def solid(pts, w=7, a=255, fill=True):
    g, hi = pal()
    if fill:
        V.poly(pts, V.paint(body_c(), a))
    V.poly(pts, V.paint(g, a, stroke=w))


def disc(cx, cy, rx, ry=None, w=7, fill=True, a=255):
    g, hi = pal()
    ry = rx if ry is None else ry
    if fill:
        V.oval(cx, cy, rx, ry, V.paint(body_c(), a))
    V.oval(cx, cy, rx, ry, V.paint(g, a, stroke=w))


def box(x0, y0, x1, y1, r=10, w=7, fill=True):
    g, hi = pal()
    if fill:
        V.rrect(x0, y0, x1, y1, r, V.paint(body_c()))
    V.rrect(x0, y0, x1, y1, r, V.paint(g, 255, stroke=w))


def ln(x0, y0, x1, y1, w=7, hi=False):
    g, h = pal()
    V.line(x0, y0, x1, y1, h if hi else g, w)


def draw_ladder(t, c):
    for dx in (-60, 60):
        V.line(dx * 0.55, 0, dx, -560, pal()[0], 14)
    for i in range(1, 9):
        y = -i * 62
        ln(-60 * 0.55 - (60 - 33) * (i / 9) * 0.4, y, 60 * 0.55 + (60 - 33) * (i / 9) * 0.4 + 6, y, 9)


def draw_roof(t, c):
    box(-230, -270, 230, 0, 8)
    solid([(-290, -270), (0, -520), (290, -270)], 9)
    box(110, -480, 170, -370, 4)
    box(-50, -190, 50, 0, 6)
    V.oval(30, -95, 6, 6, V.paint(pal()[1]))
    box(-190, -210, -110, -140, 4, 6)
    box(110, -210, 190, -140, 4, 6)
    g, hi = pal()
    V.glow(0, -170, 330, g, 40)


def draw_loaf(t, c):
    solid([(-130, 0), (-150, -50), (-120, -110), (-50, -150), (50, -150), (120, -110), (150, -50), (130, 0)], 8)
    for x in (-60, 0, 60):
        V.curve([(x - 22, -112), (x, -86), (x + 22, -112)], V.paint(pal()[1], 255, stroke=6))
    V.glow(0, -70, 220, pal()[0], 55)


def draw_dog(t, c):
    wag = math.sin(t * 9) * 20
    box(-120, -150, 80, -60, 40)
    for x in (-95, -50, 30, 65):
        ln(x, -66, x, -4, 14)
    disc(110, -170, 52, 44)
    solid([(86, -208), (70, -262), (122, -222)], 6)
    solid([(138, -150), (190, -140), (150, -118)], 6)
    V.oval(122, -178, 7, 7, V.paint(pal()[1]))
    ln(-120, -130, -170 + wag * 0.6, -190 - wag * 0.5, 14)
    if c.get("act") == "talk":
        V.oval(164, -138, 12, 8 + 8 * abs(math.sin(t * 8)), V.paint((8, 6, 10)))


def draw_jar(t, c):
    g, hi = pal()
    box(-110, -330, 110, 0, 40, 8, fill=False)
    V.rrect(-110, -330, 110, 0, 40, V.paint(g, 40))
    box(-70, -380, 70, -330, 8, 8)
    V.glow(0, -170, 200, g, 70 + 25 * math.sin(t * 3))
    V.line(-70, -280, -70, -110, hi, 7, 150)


def draw_net(t, c):
    g, hi = pal()
    ln(0, 0, -30, -420, 12)
    disc(-30, -520, 100, 100, 9, fill=False)
    for i in (-60, -20, 20, 60):
        ln(-30 + i, -600, -30 + i * 0.6, -440, 3)
    for j in (-560, -520, -480):
        ln(-120, j, 60, j, 3)


def draw_hill(t, c):
    solid([(-420, 0), (-300, -150), (-120, -260), (60, -280), (240, -210), (420, 0)], 8)
    V.glow(0, -200, 400, pal()[0], 22)


def draw_tree(t, c):
    ln(0, 0, 0, -260, 26)
    sway = math.sin(t * 1.4) * 5
    disc(sway, -380, 140, 120, 8)
    disc(-90 + sway, -320, 90, 80, 8)
    disc(90 + sway, -320, 90, 80, 8)


def draw_cloud(t, c):
    dx = math.sin(t * 0.5) * 20
    y = -700
    for (cx, cy, r) in ((-80, 0, 70), (0, -30, 90), (90, 0, 70), (20, 20, 80)):
        V.oval(dx + cx, y + cy, r, r * 0.8, V.paint(body_c()))
    for (cx, cy, r) in ((-80, 0, 70), (0, -30, 90), (90, 0, 70)):
        V.oval(dx + cx, y + cy, r, r * 0.8, V.paint(pal()[0], 255, stroke=7))


def star_pts(r, n=5, k=0.45, rot=-math.pi / 2):
    out = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * k
        a = rot + i * math.pi / n
        out.append((rr * math.cos(a), rr * math.sin(a)))
    return out


def draw_star(t, c):
    glow = 0.7 + 0.3 * math.sin(t * 3)
    V.glow(0, -700, 220, pal()[1], 90 * glow)
    solid([(x, y - 700) for x, y in star_pts(120)], 8)


def draw_sun(t, c):
    g, hi = pal()
    V.glow(0, -740, 420, hi, 90)
    for i in range(12):
        a = i * math.pi / 6 + t * 0.3
        ln(150 * math.cos(a), -740 + 150 * math.sin(a), 210 * math.cos(a), -740 + 210 * math.sin(a), 9)
    V.oval(0, -740, 110, 110, V.paint(hi))


def draw_moon(t, c):
    g, hi = pal()
    cv = V.cv
    cv.save()
    if c.get("act") == "lean":                       # tips toward the viewer's left and drifts down a little
        cv.translate(-90 * min(1.0, c.get("_k", 1.0)), 120)
        cv.rotate(-14, 0, -760)
    V.glow(0, -760, 420, hi, 100 + 20 * math.sin(t * 2))
    V.oval(0, -760, 150, 150, V.paint(V.mixc(g, (255, 255, 255), 0.55)))
    for (cx, cy, r) in ((-50, -800, 26), (46, -730, 34), (-10, -700, 16)):
        V.oval(cx, cy, r, r, V.paint(g, 120))
    if c.get("face"):
        for dx in (-52, 52):
            V.oval(dx, -790, 20, 20, V.paint((255, 252, 240)))
            V.oval(dx + 5, -788, 9, 9, V.paint((20, 14, 20)))
        V.curve([(-50, -720), (0, -690), (50, -720)], V.paint((60, 40, 30), 255, stroke=8))
    cv.restore()


def draw_door(t, c):
    box(-110, -400, 110, 0, 14)
    V.oval(60, -200, 9, 9, V.paint(pal()[1]))
    V.glow(0, -200, 280, pal()[0], 35)


def draw_chair(t, c):
    ln(-70, -150, -70, 0, 14)
    ln(70, -150, 70, 0, 14)
    box(-90, -190, 90, -140, 8)
    ln(-80, -190, -80, -380, 14)
    ln(80, -190, 80, -380, 14)
    box(-92, -390, 92, -300, 8)


def draw_table(t, c):
    box(-190, -190, 190, -150, 8)
    ln(-150, -150, -150, 0, 16)
    ln(150, -150, 150, 0, 16)


def draw_cake(t, c):
    box(-120, -110, 120, 0, 14)
    box(-90, -200, 90, -110, 12)
    for x in (-50, 0, 50):
        ln(x, -200, x, -250, 8)
        V.oval(x, -265 - 6 * math.sin(t * 6 + x), 10, 16, V.paint(pal()[1]))
    V.curve([(-120, -70), (-60, -50), (0, -70), (60, -50), (120, -70)], V.paint(pal()[1], 255, stroke=6))


def draw_key(t, c):
    disc(0, -300, 70, 70, 14, fill=False)
    ln(0, -230, 0, -20, 16)
    ln(0, -60, 50, -60, 14)
    ln(0, -110, 40, -110, 14)
    V.glow(0, -300, 200, pal()[0], 50)


def draw_lantern(t, c):
    g, hi = pal()
    V.glow(0, -300, 360, hi, 80 + 20 * math.sin(t * 5))
    box(-50, -380, 50, -190, 14)
    solid([(-60, -380), (0, -430), (60, -380)], 7)
    V.oval(0, -285, 22, 36 + 4 * math.sin(t * 7), V.paint(hi))
    ln(0, -190, 0, 0, 16)
    ln(-60, 0, 60, 0, 14)


def draw_book(t, c):
    solid([(-130, -20), (0, -50), (130, -20), (130, -200), (0, -170), (-130, -200)], 8)
    ln(0, -50, 0, -170, 6)
    for i in range(3):
        ln(-100, -80 - i * 30, -20, -92 - i * 30, 3)
        ln(20, -92 - i * 30, 100, -80 - i * 30, 3)


def draw_letter(t, c):
    box(-130, -230, 130, -60, 8)
    V.poly([(-130, -230), (0, -140), (130, -230)], V.paint(pal()[0], 255, stroke=7), False)
    V.oval(0, -120, 18, 18, V.paint(pal()[1]))


def draw_flower(t, c):
    sway = math.sin(t * 1.6) * 10
    ln(0, 0, sway, -260, 12)
    solid([(0, -80), (-80, -130), (-20, -30)], 6)
    for i in range(6):
        a = i * math.pi / 3
        disc(sway + 70 * math.cos(a), -300 + 70 * math.sin(a), 38, 38, 6)
    V.oval(sway, -300, 34, 34, V.paint(pal()[1]))


def draw_heart(t, c):
    k = 1 + 0.08 * math.sin(t * 6)
    pts = []
    for i in range(40):
        a = i / 40 * 2 * math.pi
        x = 16 * math.sin(a) ** 3
        y = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((x * 9 * k, y * 9 * k - 500))
    V.glow(0, -500, 260, pal()[0], 60)
    solid(pts, 8)


def draw_bird(t, c):
    f = math.sin(t * 10) * 50
    solid([(-80, -420), (0, -400), (100, -420), (0, -380)], 6)
    V.curve([(0, -400), (-90, -460 - f), (-150, -420 - f * 0.5)], V.paint(pal()[0], 255, stroke=9))
    V.curve([(0, -400), (90, -460 - f), (150, -420 - f * 0.5)], V.paint(pal()[0], 255, stroke=9))
    V.oval(100, -424, 7, 7, V.paint(pal()[1]))


def draw_cat(t, c):
    box(-100, -130, 80, -50, 36)
    disc(100, -160, 48, 42)
    solid([(70, -192), (68, -250), (100, -204)], 6)
    solid([(106, -204), (140, -250), (134, -190)], 6)
    for x in (-80, -40, 30, 60):
        ln(x, -56, x, -4, 12)
    V.curve([(-100, -110), (-170, -130), (-180, -220 + 10 * math.sin(t * 3))], V.paint(pal()[0], 255, stroke=12))
    V.oval(112, -166, 6, 6, V.paint(pal()[1]))


def draw_fish(t, c):
    w = math.sin(t * 6) * 10
    disc(0, -300, 110, 60)
    solid([(100, -300), (190, -350 + w), (190, -250 - w)], 7)
    V.oval(-50, -312, 8, 8, V.paint(pal()[1]))
    V.curve([(-10, -350), (20, -300), (-10, -250)], V.paint(pal()[1], 255, stroke=5))


def draw_boat(t, c):
    r = math.sin(t * 1.6) * 3
    cv = V.cv
    cv.save()
    cv.rotate(r, 0, 0)
    solid([(-230, -120), (230, -120), (160, -10), (-160, -10)], 8)
    ln(0, -120, 0, -470, 12)
    solid([(10, -450), (170, -170), (10, -170)], 6)
    cv.restore()
    for i in range(4):
        V.curve([(-300 + i * 160, 10), (-260 + i * 160, -10 + 6 * math.sin(t * 2 + i)), (-220 + i * 160, 10)], V.paint(pal()[0], 160, stroke=5))


def draw_bell(t, c):
    sw = math.sin(t * 5) * 12
    cv = V.cv
    cv.save()
    cv.rotate(sw, 0, -420)
    solid([(-90, -150), (-60, -300), (0, -370), (60, -300), (90, -150), (110, -110), (-110, -110)], 8)
    V.oval(0, -90, 24, 24, V.paint(pal()[1]))
    cv.restore()
    ln(0, -420, 0, -500, 10)


def draw_bed(t, c):
    box(-220, -120, 220, -60, 10)
    box(-220, -200, -150, -60, 8)
    box(-190, -150, -60, -120, 14)
    if c.get("sleeper"):                                           # someone asleep under a blanket, head on the pillow
        g, hi = pal()
        V.rrect(-150, -190, 215, -118, 36, V.paint(g, 255))
        V.oval(-130, -190, 66, 62, V.paint(V.mixc(g, (255, 255, 255), 0.25)))
        V.curve([(-160, -200), (-130, -190), (-100, -200)], V.paint((40, 30, 20), 255, stroke=7))
        V.curve([(-150, -150), (-120, -138), (-90, -150)], V.paint((60, 40, 20), 255, stroke=0.1))
        for i in range(3):
            tt = (t * 0.6 + i * 0.33) % 1
            V.oval(-40 + 30 * tt, -270 - 150 * tt, 10 + 14 * tt, 10 + 14 * tt, V.paint(hi, 220 * (1 - tt), stroke=4))
    ln(-210, -60, -210, 0, 14)
    ln(210, -60, 210, 0, 14)


def draw_clock(t, c):
    disc(0, -340, 130, 130, 10)
    for i in range(12):
        a = i * math.pi / 6
        ln(105 * math.sin(a), -340 - 105 * math.cos(a), 120 * math.sin(a), -340 - 120 * math.cos(a), 6)
    ln(0, -340, 60 * math.sin(t * 0.7), -340 - 60 * math.cos(t * 0.7), 9, True)
    ln(0, -340, 90 * math.sin(t * 8.4), -340 - 90 * math.cos(t * 8.4), 5)


def draw_well(t, c):
    box(-140, -170, 140, 0, 14)
    ln(-110, -170, -110, -360, 12)
    ln(110, -170, 110, -360, 12)
    solid([(-150, -360), (0, -430), (150, -360)], 8)
    ln(0, -400, 0, -250 + 20 * math.sin(t * 2), 5)
    box(-24, -250 + 20 * math.sin(t * 2), 24, -210 + 20 * math.sin(t * 2), 6, 5)


def draw_bucket(t, c):
    solid([(-80, -150), (80, -150), (60, 0), (-60, 0)], 8)
    V.curve([(-80, -150), (0, -260), (80, -150)], V.paint(pal()[0], 255, stroke=7))


def draw_sack(t, c):
    solid([(-110, 0), (-130, -140), (-70, -250), (-30, -270), (30, -270), (70, -250), (130, -140), (110, 0)], 8)
    ln(-40, -255, 40, -255, 12, True)


def draw_ghost(t, c):
    """a floating sheet-ghost: round top, wavy hem, big eyes; the act changes the arms and the mood"""
    g, hi = pal()
    act = c.get("act", "stand")
    hov = 18 * math.sin(t * 1.8) - 60
    sh = 8 * math.sin(t * 30) if act == "cower" else 0
    droop = 50 if act in ("slump", "cower") else 0
    top = -520 + droop
    pts = [(-150 + sh, hov - 40)]
    pts += [(-150 + sh, hov + top * 0.0 - 330 + droop), (-110, hov + top + 50), (0, hov + top), (110, hov + top + 50), (150 + sh, hov - 330 + droop), (150 + sh, hov - 40)]
    for i in range(7):                                                                  # the wavy hem
        x = 150 - i * 50
        pts.append((x, hov - 40 + (30 if i % 2 == 0 else -10) + 10 * math.sin(t * 4 + i)))
    solid(pts, 8, a=235)
    for dx in (-48, 48):
        V.oval(dx, hov - 290 + droop, 24, 30 if act != "cower" else 36, V.paint((255, 252, 240)))
        V.oval(dx + 6, hov - 286 + droop, 11, 13, V.paint((20, 14, 20)))
    if act == "talk":
        V.oval(0, hov - 220 + droop, 22, 10 + 14 * abs(math.sin(t * 7)), V.paint((20, 14, 20)))
    elif act in ("cower", "slump"):
        V.curve([(-30, hov - 205 + droop), (0, hov - 225 + droop), (30, hov - 205 + droop)], V.paint((20, 14, 20), 255, stroke=7))
    else:
        V.curve([(-30, hov - 225 + droop), (0, hov - 205 + droop), (30, hov - 225 + droop)], V.paint((20, 14, 20), 255, stroke=7))
    arm = {"cheer": [(-150, hov - 260), (-230, hov - 420), (-170, hov - 470)], "reach": [(150, hov - 230), (260, hov - 250), (320, hov - 230)],
           "shove": [(150, hov - 230), (250, hov - 200), (330, hov - 200)], "point": [(150, hov - 230), (260, hov - 270), (330, hov - 300)]}.get(act)
    if act == "cheer":
        V.curve(arm, V.paint(g, 255, stroke=12))
        V.curve([(150, hov - 260), (230, hov - 420), (170, hov - 470)], V.paint(g, 255, stroke=12))
    elif arm:
        V.curve(arm, V.paint(g, 255, stroke=12))
    V.glow(0, hov - 250, 340, g, 40)


DRAW = {k: globals()["draw_" + k] for k in PROPS}


def draw(k, x, y, s, t, ent, c):
    """a prop standing on the ground at (x, y); it pops in over the first 0.4 s"""
    from . import noir as N
    k0 = N.ease(ent / 0.4)
    if k0 <= 0:
        return
    cv = V.cv
    cv.save()
    cv.translate(x, y)
    sc = s * (0.8 + 0.2 * N.back(ent / 0.5))
    cv.scale(sc, sc)
    if k not in ("cloud", "star", "sun", "moon", "bird"):
        V.soft_shadow(0, 6, 120, 16, (0, 0, 0), 140)
    DRAW[k](t, c)
    cv.restore()


# ------------------------------------------------------------------ the audit
def _words(text):
    return re.findall(r"[a-z']+", text.lower())


def audit_scene(sc):
    """what this scene's narration names that its picture does not show"""
    nr = sc.get("noir") or {}
    kinds = {c.get("k") for c in nr.get("cast", [])}
    acts = {c.get("act") for c in nr.get("cast", []) if c.get("act")}
    text = (nr.get("card") or {}).get("text", "") or ""
    missing = []
    for w in _words(sc.get("narration", "")):
        for need in (NEEDS.get(w), ):
            if need and not (set(need) & kinds) and not (set(need) & {text.lower()}):
                # a scene's place can stand in for a big backdrop word
                if w in ("tower", "lighthouse") and nr.get("set") == "tower":
                    continue
                missing.append(f"'{w}' needs {'/'.join(need)} in its cast")
        act = ACTS_FOR.get(w)
        if act and not (set(act) & acts):
            missing.append(f"'{w}' needs a figure with act {'/'.join(act)}")
    return list(dict.fromkeys(missing))


def audit(script):
    out = []
    for i, sc in enumerate(script.get("scenes", []), 1):
        for m in audit_scene(sc):
            out.append(f"scene {i}: {m}")
    return out
