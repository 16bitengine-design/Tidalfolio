"""Narration-to-picture sync: the picture must show what the narrator says, in every video.

storyboard._unseen only checks a short word list of objects. This module checks the rest of what a viewer notices:

  * MOTION   a person the narration has running, chasing, walking, marching... must actually cross the screen
  * PEOPLE   every person the narration names (the boy, the old woman, the shopkeeper...) is on screen
  * OBJECTS  water, a fishing rod, a window, steps, a desk, a pot, letters, books, cakes, cups, bags, fish... are drawn
  * TIME     morning/dawn, afternoon, evening/dusk, sunset and night match the scene's sky
  * PLACE    a kitchen, classroom, office or garden is not painted as some other setting

autodirect() FIXES what can be fixed without a writer (motion, time of day, a missing person); check_script() reports everything that is left,
in plain words the story writer can act on. Both run on the COMPILED puppet script (scripts/*.json), so they cover every story, old or new:
    python -m puppet.sync scripts/020-the-customer-who-never-bought.json        (report)
    python -m puppet.sync --fix scripts/*.json                                  (fix what can be fixed, write the files, report the rest)
"""
import json
import re
import sys
from pathlib import Path

from . import people as PE

HSLOTS = {"ground_left": 130.0, "ground_mid": 300.0, "ground_right": 470.0}


# ------------------------------------------------------------------------------------------ text helpers
def _blank_quotes(text):
    """the narrator's own words only: quoted speech is blanked out with spaces so every index still lines up with the original text"""
    t = (text or "").replace("“", '"').replace("”", '"')
    return re.sub(r'"[^"]*("|$)', lambda m: " " * len(m.group(0)), t)


def _y0(h):
    """where a person stands vertically at the start (a hopping person's y is a recipe with a base)"""
    y = h.get("y", 1240)
    if isinstance(y, dict):
        y = y.get("base", 1240)
    return float(y) if isinstance(y, (int, float)) else 1240.0


def _uniq(nar, i):
    """a few words of the narration starting at i that find() locates at i (so a timed @phrase means exactly that place)"""
    while i < len(nar) and not nar[i].isalnum():
        i += 1
    words = nar[i:].split(" ")
    for n in range(1, len(words) + 1):
        ph = " ".join(words[:n]).rstrip()
        if ph and nar.find(ph) == i:
            return ph
    return nar[i:].strip()


def _sentence_start(nar, i):
    return max(nar.rfind(c, 0, i) for c in ".!?") + 1


def _scene_parts(sc):
    m = re.match(r"toon_(\w+?)_(\w+)$", sc.get("world", ""))
    return (m.group(1), m.group(2)) if m else (re.sub(r"^toon_", "", sc.get("world", "")), "cliff")


def _is_role(h, role):
    """does this person on screen answer to the role word ('~elder_m' = any old man, whatever the casting called him)"""
    if role == "~elder_m":
        return h.get("age") == "elder" and h.get("gender") == "male" or h.get("role") == "grandfather"
    if role == "~elder_f":
        return h.get("age") == "elder" and h.get("gender") == "female" or h.get("role") == "grandmother"
    if str(role).startswith("star:"):
        return str(h.get("name", "")).lower() == role[5:]
    return h.get("role") == role


def _humans(sc):
    return [t for t in sc.get("things", []) if t.get("type") == "human" and not str(t.get("id", "")).startswith("bg")]


def _moving(th):
    x = th.get("x")
    return isinstance(x, dict) and "kf" in x


def _x0(th):
    x = th.get("x")
    if isinstance(x, dict) and "kf" in x:
        v = x["kf"][0][1]
        return float(v) if isinstance(v, (int, float)) else 300.0
    return float(x) if isinstance(x, (int, float)) else 300.0


# ------------------------------------------------------------------------------------------ MOTION
RUN = re.compile(r"\b(ran|run|runs|running|raced|racing|chased|chase|chasing|dashed|dashing|rushed|rushing|hurried|hurrying|sprinted|bolted|darted|fled|fleeing|charged)\b", re.I)
WALK = re.compile(r"\b(walked|walks|walking|marched|marching|strolled|shuffled|shuffling|wandered|trudged|tiptoed|crept|followed|follows|following|headed|crossed|arrived|entered|came running|went)\b", re.I)
NEGATED = re.compile(r"\b(never|not|no|nobody|without|couldn't|didn't|wouldn't|won't|n't)\b", re.I)
PRONOUN_M, PRONOUN_F = re.compile(r"\b(he|his|him|himself)\b", re.I), re.compile(r"\b(she|her|herself)\b", re.I)

ROLE_WORDS = {}
for _r in PE.ROLES:
    ROLE_WORDS[_r] = _r
for _a, _r in {"grandma": "grandmother", "granny": "grandmother", "grandpa": "grandfather", "mum": "mother", "mom": "mother", "dad": "father", "mailman": "mail carrier",
               "postman": "mail carrier", "old man": "~elder_m", "old woman": "~elder_f", "neighbor": "neighbour", "seller": "shopkeeper", "vendor": "shopkeeper"}.items():
    ROLE_WORDS[_a] = _r
from .cast import NAMES as STAR_NAMES
for _n in STAR_NAMES:                                                    # the lead players answer to their names ("Mara laughed")
    ROLE_WORDS[_n.lower()] = "star:" + _n.lower()
_ROLE_RE = re.compile(r"\b(" + "|".join(sorted((re.escape(w) for w in ROLE_WORDS), key=len, reverse=True)) + r")(s?)\b", re.I)
_POSSESSIVE_BEFORE = re.compile(r"\b(his|her|their|its|my|our|your|whose)\s+(old\s+)?$", re.I)


def _role_mentions(text):
    """(index, role) for each person the narrator names on stage: not 'his mother' / 'the baker's' (a person only talked about)"""
    out = []
    for m in _ROLE_RE.finditer(text):
        before = text[max(0, m.start() - 14):m.start()]
        after = text[m.end():m.end() + 2]
        if _POSSESSIVE_BEFORE.search(before) or after.startswith(("'s", "’s")):
            continue
        out.append((m.start(), ROLE_WORDS[m.group(1).lower()]))
    return out


def _subject(sc, text, idx):
    """the person who does the verb at idx: the nearest person-word before it in its sentence, else he/she, else the first person on screen"""
    hs = _humans(sc)
    if not hs:
        return None
    s0 = _sentence_start(text, idx)
    before = text[s0:idx]
    last = None
    for i, role in _role_mentions(before):
        last = role
    if last:
        for h in hs:
            if _is_role(h, last):
                return h
    pm = [(m.start(), "m") for m in PRONOUN_M.finditer(before)] + [(m.start(), "f") for m in PRONOUN_F.finditer(before)]
    if pm:
        g = "male" if max(pm)[1] == "m" else "female"
        for h in hs:
            if h.get("gender") == g:
                return h
    return hs[0]


def _events(sc):
    """motion the narration describes: [(kind, index_of_verb)] with negated ones left out"""
    nar = sc.get("narration", "")
    text = _blank_quotes(nar)
    out = []
    for kind, rx in (("run", RUN), ("walk", WALK)):
        for m in rx.finditer(text):
            if NEGATED.search(text[max(0, m.start() - 22):m.start()]):
                continue
            out.append((kind, m.start()))
    out.sort(key=lambda e: e[1])
    return out


def _prop_moves(sc):
    return any(t.get("type") == "prop" and not str(t.get("id", "")).startswith(("bg", "float")) and (_moving(t) or isinstance(t.get("float"), dict)) for t in sc.get("things", []))


def _direct_motion(sc, si, changes):
    nar = sc.get("narration", "")
    done = set()
    for kind, idx in _events(sc)[:2]:
        h = _subject(sc, _blank_quotes(nar), idx)
        if h is None or id(h) in done or _moving(h):
            continue
        s0 = _sentence_start(nar, idx)
        t_from = "@" + _uniq(nar, s0) if s0 < 0.6 * len(nar) else 0.6
        x = _x0(h)
        if kind == "run":
            right = (h.get("face", 1) or 1) > 0 if si % 2 == 0 else (h.get("face", 1) or 1) < 0
            h["x"] = {"kf": [[t_from, -300.0 if right else 900.0], ["@end-1.0", 900.0 if right else -300.0]]}
            h["face"] = 1 if right else -1
            h["run"] = True
        else:
            x2 = 470.0 if x <= 300 else 130.0
            h["x"] = {"kf": [[t_from, x], ["@end-1.0", x2]]}
            h["face"] = 1 if x2 >= x else -1
        done.add(id(h))
        changes.append(f"scene {si + 1}: the {h.get('role')} now {'runs across' if kind == 'run' else 'walks across'} the screen where the narration says so")


# ------------------------------------------------------------------------------------------ TIME OF DAY
TIMES = (("dawn", re.compile(r"\b(morning|mornings|dawn|sunrise|daybreak|breakfast)\b", re.I), ("dawn", "day")),
         ("day", re.compile(r"\b(afternoon|noon|midday|lunchtime|lunch)\b", re.I), ("day",)),
         ("dusk", re.compile(r"\b(evening|evenings|dusk|twilight|supper)\b", re.I), ("dusk", "sunset")),
         ("sunset", re.compile(r"\bsunset\b", re.I), ("sunset", "dusk")),
         ("night", re.compile(r"\b(night|midnight|nightfall)\b", re.I), ("night",)))
HABIT = re.compile(r"\b(every|each|all|most|any|good)\s+(single\s+)?$", re.I)


def _time_wanted(sc):
    """(category, allowed worlds) when the narration pins the time of day, else None. 'Every morning' (a habit) and mixed times pin nothing."""
    text = _blank_quotes(sc.get("narration", ""))
    found = {}
    for cat, rx, allowed in TIMES:
        for m in rx.finditer(text):
            if HABIT.search(text[max(0, m.start() - 14):m.start()]):
                continue
            found[cat] = allowed
    if len(found) != 1:
        return None
    cat = next(iter(found))
    return cat, found[cat]


def _direct_time(sc, si, changes):
    w = _time_wanted(sc)
    world, stage = _scene_parts(sc)
    if w and world not in w[1]:
        sc["world"] = f"toon_{w[0]}_{stage}"
        changes.append(f"scene {si + 1}: the sky is now {w[0]} (the narration says so; it was {world})")


# ------------------------------------------------------------------------------------------ PEOPLE
def _missing_roles(sc):
    hs = _humans(sc)
    text = _blank_quotes(sc.get("narration", ""))
    seen, out = set(), []
    for _, role in _role_mentions(text):
        if not any(_is_role(h, role) for h in hs) and role not in seen:
            seen.add(role)
            out.append(role)
    return out


def _direct_people(sc, si, changes):
    from . import storyboard as SB
    for role in _missing_roles(sc):
        hs = _humans(sc)
        used = [_x0(h) for h in hs]
        free = [k for k, v in HSLOTS.items() if all(abs(v - u) > 120 for u in used)]
        if not free or len(hs) >= 3:
            continue
        at = free[0]
        role = {"~elder_m": "grandfather", "~elder_f": "grandmother"}.get(role, role)
        skin, hair = PE.default_look(role, si * 7 + len(hs))
        who = f"sync{si}_{role.replace(' ', '_')}"
        cast = {who: {"role": role, "species": "human", "gender": PE.default_gender(role, ""), "age": PE.default_age(role), "skin": skin, "hair": hair, "extras": []}}
        centre = sum(used) / len(used) if used else 300.0
        a = {"who": who, "at": at, "face": "right" if HSLOTS[at] <= centre else "left", "mood": "neutral", "action": "stand"}
        try:
            things = SB._actor_things(a, cast, {"narration": sc.get("narration", "")}, len(hs) + 1, centre, None)
        except Exception:
            continue
        sc["things"] = list(sc["things"]) + things
        changes.append(f"scene {si + 1}: added the {role} the narration names")


# ------------------------------------------------------------------------------------------ OBJECTS
# noun (singular or plural, a regex) -> the built-in props, carried items or settings that show it
def _n(rx, shows, stages=()):
    return (re.compile(r"\b(" + rx + r")\b", re.I), set(shows), set(stages))


NOUNS = {
    "water": _n(r"water|waters|pond|ponds|river|rivers|lake|lakes|stream|shore|riverbank|waves", ("pond", "bridge"), ("kitchen", "home", "office", "classroom", "shop")),
    "fishing rod": _n(r"fishing rod|fishing line|fishing lines|rod|rods", ("fishing_rod",)),
    "window": _n(r"window|windows|windowsill|windowsills|sill", ("window",), ("street", "kitchen", "home", "classroom", "office")),
    "steps": _n(r"stairs|staircase|stairway|(?<=the )steps|(?<=front )steps|(?<=stone )steps|(?<=porch )steps", ("steps",)),
    "desk": _n(r"desk|desks", ("desk",), ("office", "classroom")),
    "pot": _n(r"pot|pots|cauldron", ("pot", "soup")),
    "letter": _n(r"letter|letters|envelope|envelopes", ("letter", "notebook_page", "pigeon_fly_letter")),
    "book": _n(r"book|books|alphabet book|diary|storybook", ("book", "notebook")),
    "cake": _n(r"cake|cakes|pie|pies|cookie|cookies", ("cake",)),
    "cup": _n(r"cup|cups|mug|mugs|teacup|teacups", ("cup",)),
    "bag": _n(r"bag|bags|satchel|backpack", ("bag",)),
    "fish": _n(r"fish|fishes", ("fish",)),
    "tray": _n(r"tray|trays", ("tray",)),
    "phone": _n(r"phone|phones", ("phone",)),
    "camera": _n(r"camera|cameras", ("camera",)),
    "hammer": _n(r"hammer", ("hammer",)),
    "brush": _n(r"brush|brushes|paintbrush", ("brush",)),
    "cane": _n(r"cane|walking stick", ("cane",)),
    "baguette": _n(r"baguette|baguettes|loaf|loaves", ("baguette", "burnt_loaves")),
    "burnt loaves": _n(r"(?:burn(?:ed|t)|charred|scorched|blackened)\s+(?:(?:the|her|his|a|some)\s+)?(?:loaf|loaves|bread|toast)", ("burnt_loaves",)),
    "queue": _n(r"queue|(?:long |\w+ )?line of (?:\w+ ){0,3}(?:people|customers|villagers|neighbours|children|strangers)|stood in line|lined up", ("queue",)),
    "towel": _n(r"towel|towels", ("towel",)),
}
NOT_FISH_LINE = re.compile(r"\bline\s+of\s+(children|people|kids|villagers|students|neighbou?rs|customers|guests)\b", re.I)


def _drawn(sc):
    """every item the picture shows in this scene: set pieces, held things, floating things (not the background set dressing)"""
    drawn = set()
    for th in sc.get("things", []):
        if th.get("type") == "prop" and not str(th.get("id", "")).startswith("bg"):
            drawn.add(str(th.get("item")).lower())
        elif th.get("type") == "human":
            if "_q" in str(th.get("id", "")) and str(th.get("id", "")).startswith("sync"):
                drawn.add("queue")                                    # a line of real people
            c = th.get("carry")
            if isinstance(c, dict):
                drawn.update(str(v).lower() for _, v in c.get("step", []) if v and v != "none")
            elif c and c != "none":
                drawn.add(str(c).lower())
    return drawn


_STORY = {"fishing": False}


def _begin(script):
    """facts about the whole story that a single scene's words lean on (a fisherman is in the story, so 'a line' anywhere is a fishing line)"""
    _STORY["fishing"] = any(t.get("role") == "fisherman" for sc in script.get("scenes", []) for t in sc.get("things", []) if isinstance(t, dict))


def _missing_objects(sc):
    from . import storyboard as SB
    text = _blank_quotes(sc.get("narration", ""))
    world, stage = _scene_parts(sc)
    drawn = _drawn(sc)
    out = []
    for label, (rx, shows, stages) in NOUNS.items():
        if label in SB.MUST_SHOW or label.split()[0] in SB.MUST_SHOW:
            pass  # the older check also covers it; this one is the stricter, still reported once
        for m in rx.finditer(text):
            if NEGATED.search(text[max(0, m.start() - 26):m.start()]):
                continue                                                        # "never caught a fish": the fish must NOT be shown
            if shows & drawn or stage in stages:
                break
            out.append(label)
            break
    # "line" is a fishing line only in a fishing scene ("a line of children" is not)
    fishing = _STORY["fishing"] or re.search(r"\b(fish|fishing|fisherman|fishermen)\b", text, re.I)
    if fishing and re.search(r"\b(line|lines)\b", NOT_FISH_LINE.sub("", text), re.I) and "fishing_rod" not in drawn and "fishing rod" not in out:
        out.append("fishing rod")
    return out


# ------------------------------------------------------------------------------------------ PLACE
PLACES = ((re.compile(r"\bkitchen\b", re.I), ("kitchen",)),
          (re.compile(r"\b(classroom|school ?room)\b", re.I), ("classroom",)),
          (re.compile(r"\boffice\b", re.I), ("office",)),
          (re.compile(r"\b(garden|park|meadow|playground|pond|river|lake|shore|riverbank|beach)\b", re.I), ("park",)),
          (re.compile(r"\b(bedroom|living room|attic)\b", re.I), ("home",)),
          (re.compile(r"\b(bakery|shop|store|market)\b", re.I), ("shop", "street", "park")))


INDOOR = ("kitchen", "classroom", "office", "home")
OUT_CUE = re.compile(r"\b(?:outside|in front of|out front of|in the street|on the street|down the street|along the street|across the street|in the town square|in the square|on the road)\b", re.I)


def _wrong_place(sc):
    text = _blank_quotes(sc.get("narration", ""))
    world, stage = _scene_parts(sc)
    if OUT_CUE.search(text):                      # "a line stood outside her kitchen": the people are on the street, not inside the room named
        return ("outside", ("street", "park", "shop")) if stage in INDOOR else None
    wanted = [(rx.search(text).group(0), allowed) for rx, allowed in PLACES if rx.search(text)]
    if len(wanted) != 1:
        return None
    word, allowed = wanted[0]
    return None if stage in allowed else (word, allowed)


ITEM_NOUNS = {"letter": "letter", "book": "book", "cake": "cake", "cup": "cup", "bag": "bag", "fish": "fish", "tray": "tray", "phone": "phone",
              "camera": "camera", "hammer": "hammer", "brush": "brush", "cane": "cane", "baguette": "baguette", "towel": "towel", "fishing rod": "fishing_rod"}
SET_PIECES = {"water": ("pond", 1.15, 300.0, 1215.0), "window": ("window", 1.0, None, 1240.0), "steps": ("steps", 1.0, None, 1240.0), "desk": ("desk", 1.0, None, 1240.0),
              "pot": ("pot", 1.0, None, 1240.0), "burnt loaves": ("burnt_loaves", 1.0, None, 1240.0), "queue": ("queue", 0.8, None, 1240.0)}
PERSON_NOUN = re.compile(r"\b(fish|fishing|bread|cake)\s+(seller|stall|market|shop|vendor)\b", re.I)


def _first_match(label, text):
    rx = NOUNS[label][0]
    for m in rx.finditer(text):
        if not NEGATED.search(text[max(0, m.start() - 26):m.start()]):
            return m
    return None


def _direct_objects(sc, si, changes):
    nar = sc.get("narration", "")
    text = _blank_quotes(nar)
    hs = _humans(sc)
    for label in _missing_objects(sc):
        m = _first_match(label, text) or (re.search(r"\b(line|lines)\b", text, re.I) if label == "fishing rod" else None)
        if m is None:
            continue
        if PERSON_NOUN.search(text) and label == "fish":                          # "the fish seller": the seller (added above as a shopkeeper) holds the fish
            h = next((h for h in hs if h.get("role") == "shopkeeper" and h.get("carry") in (None, "none")), None)
            if h is not None:
                h["carry"] = "fish"
                changes.append(f"scene {si + 1}: the seller now holds the fish")
            continue
        if label in SET_PIECES:
            item, scale, x, y = SET_PIECES[label]
            if x is None:
                x = max(HSLOTS.values(), key=lambda v: min([abs(v - _x0(h)) for h in hs] or [999]))
                if item == "queue":                                          # the line stands on the side away from the people, so none of it is hidden
                    x = 400.0 if min([_x0(h) for h in hs] or [300]) < 300 else 200.0
            if item == "queue":                                              # a line of real people, drawn like the rest of the cast, standing one behind the other
                shown = [-0.1] if not isinstance(m, re.Match) else ["@" + _uniq(sc.get("narration", ""), m.start()), None]
                left = x < 300
                for qi, (qrole, qg, qage) in enumerate((("mother", "female", "adult"), ("father", "male", "adult"), ("grandfather", "male", "elder"), ("student", "female", "adult"), ("stranger", "male", "adult"))):
                    qx = (x - 120 + qi * 62) if not left else (x + 120 - qi * 62)
                    sc["things"].insert(0, {"type": "human", "id": f"sync{si}_q{qi}", "role": qrole, "gender": qg, "age": qage, "skin": ("tan", "light", "brown", "fair", "dark")[qi],
                                            "hair": ("brown", "black", "grey", "red", "black")[qi], "extras": [], "x": float(qx), "y": float(y) - 14 * qi, "scale": 0.86 - 0.05 * qi,
                                            "face": 1 if left else -1, "show": list(shown), "eye": "open", "mood": "neutral", "action": "stand", "seed": 60 + qi})
                changes.append(f"scene {si + 1}: drew the line of people as real people")
            else:
                sc["things"].insert(0, {"type": "prop", "id": f"sync{si}_{item}", "item": item, "x": float(x), "y": float(y), "scale": scale, "face": 1, "show": [-0.1]})
                changes.append(f"scene {si + 1}: drew the {item} the narration names")
            if item == "burnt_loaves":                                       # the loaves are the burnt ones on the tray, not a plain stick in a hand
                for h in hs:
                    if h.get("carry") == "baguette" or (isinstance(h.get("carry"), dict) and any(st[1] == "baguette" for st in h["carry"].get("step", []))):
                        h["carry"] = "none"
            if item == "queue":                                              # a real line of people replaces the tiny backdrop figures
                sc["things"] = [t for t in sc["things"] if not (t.get("type") == "prop" and t.get("item") in ("crowd", "marching_crowd"))]
        elif label in ITEM_NOUNS and hs:
            subj = _subject(sc, text, m.start())
            cands = [h for h in ([subj] if subj else []) + hs if h is not None and (h.get("carry") in (None, "none"))]
            if not cands and subj is not None and isinstance(subj.get("carry"), str):   # already holds something else: show both, each from the word that names it
                old = subj["carry"]
                olabel = next((k for k, v in ITEM_NOUNS.items() if v == old), None)
                om = _first_match(olabel, text) if olabel else None
                if om is not None:
                    first, second = sorted([(om.start(), old), (m.start(), ITEM_NOUNS[label])])
                    subj["carry"] = {"step": [[0, None], ["@" + _uniq(nar, first[0]), first[1]], ["@" + _uniq(nar, second[0]), second[1]]]}
                    changes.append(f"scene {si + 1}: the {subj.get('role')} holds the {first[1]}, then the {second[1]}, each from the word that names it")
                continue
            if not cands:
                continue
            h = cands[0]
            t0 = "@" + _uniq(nar, _sentence_start(nar, m.start())) if _sentence_start(nar, m.start()) < 0.6 * len(nar) else 0
            h["carry"] = {"step": [[0, None], [t0, ITEM_NOUNS[label]]]} if t0 != 0 else ITEM_NOUNS[label]
            changes.append(f"scene {si + 1}: the {h.get('role')} now holds the {label} the narration names")


GESTURE = {  # what a person's body does when the narration says they ... (names are the engine's own actions)
    "reach": "opened shut grabbed took taken pulled pushed picked snatched reached knocked folded",
    "offer": "handed gave passed threw",
    "place": "put placed dropped poured sprinkled closed painted wrote mended swept stirred baked decorated",
    "hold": "held carried lifted read",
    "wrap": "hugged wrapped tied",
    "point": "pointed",
    "wave": "waved rang whistled blew",
    "hop": "jumped climbed",
    "wipe": "cried",
    "laugh": "laughed",
    "cower": "knelt bowed",
}
_VERB_GESTURE = {v: g for g, vs in GESTURE.items() for v in vs.split()}
VERB_RX = re.compile(r"\b(?:" + "|".join(sorted(_VERB_GESTURE, key=len, reverse=True)) + r")\b", re.I)


def _direct_gestures(sc, si, changes):
    """nobody stands idle while the narration has them doing something: the doer's body does it, from that word on"""
    nar = sc.get("narration", "")
    text = _blank_quotes(nar)
    done = set()
    for m in DOING.finditer(text):
        g = _VERB_GESTURE.get(m.group(0).lower())
        h = _subject(sc, text, m.start())
        if not g or h is None or id(h) in done or not isinstance(h.get("action"), str) or h.get("action") != "stand" or _moving(h):
            continue
        if NEGATED.search(text[max(0, m.start() - 22):m.start()]):
            continue
        h["action"] = {"step": [[0, "stand"], ["@" + _uniq(nar, m.start()), g]]}
        done.add(id(h))
        changes.append(f"scene {si + 1}: the {h.get('role')} now '{g}' where the narration says '{m.group(0)}' (nobody stands idle)")


# ------------------------------------------------------------------------------------------ CALM HANDS: A GESTURE ONLY WHEN THE NARRATION GIVES ONE
# a story file often carries a pose per person for the whole scene (cheer, clasp, shrug, hips...). A body that does something the narration never says
# looks like nervous fidgeting, so every such pose is kept only where the narration has a cue for it, and then only from the word that says it.
CUES = {
    "cheer": r"cheer\w*|celebrat\w*|applaud\w*|clapp?\w*|hooray|triumph\w*|victor\w*|danc\w*|won\b|rejoic\w*",
    "wave": r"wav\w+|greet\w*|hello|goodbye|farewell|called out|beckon\w*",
    "beckon": r"beckon\w*|waved (?:her|him|them) over|invited|called (?:her|him|them) over",
    "point": r"point\w*|showed|gestur\w*",
    "offer": r"handed|gave|offer\w*|passed|held out|shared|presented|broke it in half",
    "think": r"thought|wonder\w*|puzzl\w*|decid\w*|rememb\w*|consider\w*|pondered|realis\w*|realiz\w*|understood|worked out",
    "shrug": r"shrug\w*|no idea|did not know|could not tell|did not care",
    "laugh": r"laugh\w*|giggl\w*|chuckl\w*|cackl\w*|snicker\w*",
    "wipe": r"cri(?:ed|es)|wept|tears|sobb\w*|wiped",
    "hop": r"jump\w*|hopp\w*|leap\w*|leapt|bounc\w*|skipp\w*",
    "reach": r"reach\w*|grab\w*|took|snatch\w*|pulled|picked",
    "place": r"put|placed|dropped|poured|set down|laid",
    "cower": r"cower\w*|afraid|trembl\w*|hid\b|frighten\w*",
    "facepalm": r"groan\w*|regret\w*|forgot|mistake",
    "talk": r"said|asked|replied|whisper\w*|answered|told|spoke|cried out|shout\w*|announc\w*",
}
_CUE_RX = {k: re.compile(r"\b(?:" + v + r")", re.I) for k, v in CUES.items()}
FIDGETS = ("cheer", "clasp", "hips", "hugself", "think", "shrug", "wave", "point", "offer", "wipe", "laugh", "hop", "beckon", "facepalm", "talk", "reach", "place", "cower")


def _direct_calm(sc, si, changes):
    nar = sc.get("narration", "")
    quoted = nar                                   # a spoken line is a cue for "talk"; everything else is read outside the quotes
    text = _blank_quotes(nar)
    hs = _humans(sc)
    for h in hs:
        a = h.get("action")
        if not isinstance(a, str) or a not in FIDGETS or _moving(h) or h.get("run"):
            continue
        rx = _CUE_RX.get(a)
        hit = None
        if rx is not None:
            for m in rx.finditer(quoted if a == "talk" else text):
                who = _subject(sc, text, m.start()) if a != "talk" else None
                if a == "talk" or who is h or (who is None and len(hs) == 1):
                    hit = m
                    break
        if hit is None:
            h["action"] = "stand"
            changes.append(f"scene {si + 1}: the {h.get('role') or h.get('name')} no longer '{a}' (the narration never says it): hands rest")
        elif a != "talk" and hit.start() >= 20:
            h["action"] = {"step": [[0, "stand"], ["@" + _uniq(nar, hit.start()), a]]}
            changes.append(f"scene {si + 1}: the {h.get('role') or h.get('name')} now '{a}' only on the word '{hit.group(0)}'")


# ------------------------------------------------------------------------------------------ TIMING
# what the narrator names appears ON the word that names it, and a gesture happens on its verb (not from the start of the scene)
LATE = 14                                              # a mention in the first few characters is visible from the first frame


def _mention_start(text, m):
    """where the phrase starts: back over one determiner ('the cake', 'his hat'), so the thing is there as the noun phrase begins"""
    d = re.search(r"\b(?:a|an|the|his|her|their|some)\s+$", text[:m.start()], re.I)
    return d.start() if d else m.start()


def _item_mention(item, text):
    rxs = [rx for (rx, shows, _st) in NOUNS.values() if item in shows]
    rxs.append(re.compile(r"\b" + re.escape(str(item).replace("_", " ")) + r"s?\b", re.I))
    best = None
    for rx in rxs:
        for m in rx.finditer(text):
            if NEGATED.search(text[max(0, m.start() - 26):m.start()]):
                continue
            if best is None or m.start() < best.start():
                best = m
            break
    return best


def _direct_timing(sc, si, changes):
    nar = sc.get("narration", "")
    text = _blank_quotes(nar)
    for th in sc.get("things", []):
        if th.get("type") == "prop" and not str(th.get("id", "")).startswith("bg"):
            sh = th.get("show")
            if sh and sh[0] != -0.1:
                continue
            m = _item_mention(th.get("item"), text)
            if m is not None and _mention_start(text, m) >= LATE:
                th["show"] = ["@" + _uniq(nar, _mention_start(text, m)), None]
                changes.append(f"scene {si + 1}: the {th.get('item')} now appears on the word that names it")
        elif th.get("type") == "human" and not str(th.get("id", "")).startswith("bg"):
            c = th.get("carry")
            if isinstance(c, str) and c != "none":
                m = _item_mention(c, text)
                if m is not None and _mention_start(text, m) >= LATE:
                    th["carry"] = {"step": [[0, None], ["@" + _uniq(nar, _mention_start(text, m)), c]]}
                    changes.append(f"scene {si + 1}: the {th.get('role')} holds the {c} from the word that names it")
            a = th.get("action")
            if isinstance(a, str) and a != "stand" and not _moving(th):
                for m in VERB_RX.finditer(text):
                    if _VERB_GESTURE.get(m.group(0).lower()) == a and m.start() >= 20 and _subject(sc, text, m.start()) is th \
                            and not NEGATED.search(text[max(0, m.start() - 22):m.start()]):
                        th["action"] = {"step": [[0, "stand"], ["@" + _uniq(nar, m.start()), a]]}
                        changes.append(f"scene {si + 1}: the {th.get('role')} now '{a}' on the word '{m.group(0)}'")
                        break

# ------------------------------------------------------------------------------------------ WHO IS ON SCREEN, AND WHEN
# a person is on screen when the narrator names them: they come in on that word (unless they were already there in the cut before), a person the
# narrator does not mention in a scene is not left standing in it, and the first time a person is named a small label says who they are
def _direct_cast(script, changes):
    prev, seen = set(), set()
    for si, sc in enumerate(script.get("scenes", [])):
        if not isinstance(sc.get("things"), list):
            continue
        nar = sc.get("narration", "")
        text = _blank_quotes(nar)
        first, word = {}, {}
        for m in _ROLE_RE.finditer(text):                             # 'her neighbour sighed' names the neighbour too
            role = ROLE_WORDS[m.group(1).lower()]
            for h in _humans(sc):
                if _is_role(h, role) and id(h) not in first:
                    first[id(h)] = m.start()
                    word[id(h)] = m.group(1).lower()
        male = bool(PRONOUN_M.search(text))
        female = bool(PRONOUN_F.search(text))
        for h in list(_humans(sc)):
            if id(h) in first or h.get("id") in prev or str(h.get("id", "")).startswith("sync") or len(_humans(sc)) < 2 or _moving(h) or h.get("run") \
                    or h.get("carry") not in (None, "none") or h.get("go"):
                continue                                              # named, already there, or doing the scene's work (moving, holding)
            if (h.get("gender") == "male" and male) or (h.get("gender") == "female" and female):
                continue                                              # 'he' / 'she' may be them
            sc["things"].remove(h)
            changes.append(f"scene {si + 1}: the {h.get('role')} is not in this scene's narration, so they are not left standing in it")
        there = [h for h in _humans(sc) if h.get("id") in prev or id(h) not in first or _mention_start(text, _ROLE_RE.match(text, first[id(h)])) < LATE]
        for h in _humans(sc):
            idx = first.get(id(h))
            if idx is None:
                continue
            start = _mention_start(text, _ROLE_RE.match(text, idx))
            sh = h.get("show")
            if not there:                                              # never an empty stage: the first person named stands there from the start
                there = [h]
                start = 0
            if h.get("id") not in prev and start >= LATE and (not sh or sh[0] == -0.1):
                h["show"] = ["@" + _uniq(nar, start), None]
                changes.append(f"scene {si + 1}: the {h.get('role')} comes in on the word that names them")
            key = _identity(h)
            label = word[id(h)].upper() if h.get("name") else ("THE " + word[id(h)]).upper()
            if key not in seen and not any(p.get("text") == label for p in sc.get("popups", [])):
                s_ = float(h.get("scale", 1.0) or 1.0)
                above = 450 * s_ * (0.72 if h.get("age") == "child" else 1.0)
                sc.setdefault("popups", []).append({"text": label, "at": "@" + _uniq(nar, idx), "dur": 2.0, "size": 38,
                    "x": round(max(130.0, min(480.0, _x0(h)))), "y": round(_y0(h) + 90), "shape": "bubble"})
                changes.append(f"scene {si + 1}: a label '{label}' marks who the {h.get('role')} is the first time they are named")
        prev = {h.get("id") for h in _humans(sc)}
        seen |= {_identity(h) for h in _humans(sc)}


OUTDOOR = ("street", "park", "shop")


def _direct_variety(scenes, changes, props=None):
    """three scenes in a row in the same place and sky blur together: where the narration names no place, the third moves to another outdoor setting
    (street, park, shop), as long as everything the narration names is still drawn there"""
    import copy
    for i in range(2, len(scenes)):
        a, b, c = scenes[i - 2], scenes[i - 1], scenes[i]
        key = lambda sc: (_scene_parts(sc)[0], _scene_parts(sc)[1])
        if not (key(a) == key(b) == key(c)) or _scene_parts(c)[1] not in OUTDOOR or any(rx.search(_blank_quotes(c.get("narration", ""))) for rx, _ in PLACES):
            continue
        world, stage = _scene_parts(c)
        for new in [x for x in OUTDOOR if x != stage]:
            trial = copy.deepcopy(c)
            trial["world"] = f"toon_{world}_{new}"
            from . import audit as AU                          # the whole audit, so nothing the narration names stops being drawn (a park paints flowers, a street does not)
            if AU.audit_script({"engine": "puppet", "props": props, "scenes": [trial]}) == []:
                c["world"] = trial["world"]
                changes.append(f"scene {i + 1}: moved to the {new} so three scenes in a row do not look the same")
                break


def _direct_place(sc, si, changes):
    pl = _wrong_place(sc)
    if not pl:
        return
    world, stage = _scene_parts(sc)
    new = pl[1][0]
    sc["world"] = f"toon_{world}_{new}"
    if new not in ("park", "street", "shop"):
        sc["things"] = [t for t in sc["things"] if not str(t.get("id", "")).startswith("bg")]
    changes.append(f"scene {si + 1}: the setting is now the {new} (the narration says {pl[0]}; it was painted as a {stage})")


# ------------------------------------------------------------------------------------------ THE NEIGHBOUR LIVES IN ANOTHER BUILDING
# a neighbour is not in the room of the person next door: unless the narration brings him in, he is shown outdoors in front of his own house
NEIGHBOUR_ROLES = ("neighbour", "neighbor")
INSIDE_CUE = re.compile(r"\b(?:came (?:in|into|over|to)|walked in|stepped in|burst in|knocked|visited|inside|into (?:her|his|the|their)|at (?:her|his|the) (?:door|table|counter|stove)|stove|oven|cupboard|sink)\b", re.I)


def _direct_neighbour(script, changes):
    import copy
    from . import audit as AU
    for si, sc in enumerate(script.get("scenes", [])):
        if not isinstance(sc.get("things"), list):
            continue
        nb = [h for h in _humans(sc) if h.get("role") in NEIGHBOUR_ROLES]
        if not nb or any(t.get("id") == "sync_house" for t in sc["things"]):
            continue
        text = _blank_quotes(sc.get("narration", ""))
        world, stage = _scene_parts(sc)
        if stage in INDOOR and not INSIDE_CUE.search(text) and not any(rx.search(text) and stage in allowed for rx, allowed in PLACES):
            for new in ("street", "park"):
                trial = copy.deepcopy(sc)
                trial["world"] = f"toon_{world}_{new}"
                if AU.audit_script({"engine": "puppet", "props": script.get("props"), "scenes": [trial]}) == []:
                    sc["world"] = trial["world"]
                    changes.append(f"scene {si + 1}: moved outdoors, because the neighbour is not in the room of the person next door")
                    break
        if _scene_parts(sc)[1] not in ("street", "park"):
            continue
        h = nb[0]
        x = h.get("x") if isinstance(h.get("x"), (int, float)) else 470.0
        x = min(x, 400.0)                                          # the camera sees about x 100 to 500: keep the whole building in view, set back behind the people
        house = {"type": "prop", "id": "sync_house", "item": "house", "x": x, "y": 1150.0, "scale": 0.95, "face": 1, "show": copy.deepcopy(h.get("show", [-0.1]))}
        sc["things"].insert(0, house)                                    # first in the list: behind everybody
        changes.append(f"scene {si + 1}: the neighbour stands in front of his own house (a different building)")


# ------------------------------------------------------------------------------------------ DRESS CODE: EVERY VIDEO WEARS SOMETHING DIFFERENT
# one outfit palette; a story's number shifts who wears which, so neighbouring stories never repeat an outfit and nobody in a story matches anybody else
WARDROBE = [  # (top, bottom, shoes, accent): only colour names the designer knows (design.NAMES)
    ("red", "navy", "brown", "mustard"), ("teal", "charcoal", "white", "coral"), ("mustard", "blue", "brown", "teal"),
    ("purple", "khaki", "black", "cream"), ("green", "tan", "brown", "red"), ("coral", "grey", "white", "navy"),
    ("sky", "olive", "brown", "orange"), ("maroon", "cream", "black", "gold"), ("mint", "violet", "white", "pink"),
    ("orange", "teal", "black", "white"), ("lavender", "charcoal", "grey", "mustard"), ("crimson", "blue", "white", "sky"),
    ("turquoise", "brown", "black", "coral"), ("beige", "green", "brown", "purple"),
]
UNIFORM_ROLES = ("judge", "police officer", "firefighter", "nurse", "doctor", "scientist", "chef", "baker", "waiter", "mail carrier", "taxi driver", "barber", "boss")
HAIR_STYLES_BY = {"female": ("long", "bun", "ponytail", "curly", "braids", "short"), "male": ("short", "spiky", "curly", "afro", "short")}


def _story_number(script):
    import zlib
    m = re.match(r"(\d+)", str(script.get("slug") or ""))
    return int(m.group(1)) if m else zlib.crc32(str(script.get("title", "")).encode()) % 97


def _direct_wardrobe(script, changes):
    """each person without a design of their own gets a different outfit from the last story's: colours, hair style (a job's signature - the chef's hat, the judge's robe - stays)"""
    n = _story_number(script)
    people = {}
    for sc in script.get("scenes", []):
        for h in _humans(sc):
            people.setdefault(h.get("id") or h.get("role"), h)
    done = 0
    for k, (pid, h0) in enumerate(sorted(people.items(), key=lambda kv: str(kv[0]))):
        top, bottom, shoes, accent = WARDROBE[(n * 5 + k * 3) % len(WARDROBE)]
        dz = {"keep_role": True, "bottom": bottom, "shoes": shoes, "accent": accent}
        role = h0.get("role")
        if role not in UNIFORM_ROLES:
            dz["top"] = top
        if h0.get("age") != "elder" and h0.get("gender") in HAIR_STYLES_BY and role not in UNIFORM_ROLES:
            opts = HAIR_STYLES_BY[h0["gender"]]
            dz["hair_style"] = opts[(n + k) % len(opts)]
        for sc in script.get("scenes", []):
            for h in _humans(sc):
                if (h.get("id") or h.get("role")) != pid:
                    continue
                cur = h.get("design")
                if cur and not cur.get("keep_role"):
                    continue                                  # the writer designed this person: leave it
                if cur != dz:
                    h["design"] = dict(dz)
                    done += 1
    if done:
        changes.append(f"dress code: {done} outfit(s) varied for story {n}")


# ------------------------------------------------------------------------------------------ the two entry points
# ------------------------------------------------------------------------------------------ CLOTHES
# a hat, a coat or slippers the narration puts on someone must be on them, in every scene that person is in (a man does not change hats between cuts)
CLOTHES = (("hat", re.compile(r"\b(?:hats?|bonnet)\b", re.I)), ("cap", re.compile(r"\bcaps?\b", re.I)),
           ("coat", re.compile(r"\b(?:coats?|overcoat|raincoat|jacket|cloak)\b", re.I)), ("slippers", re.compile(r"\bslippers?\b", re.I)))
WORN_CUE = re.compile(r"\b(?:wore|wearing|wears|put on|pulled on|slipped on|buttoned|zipped|tipped|tugged|adjusted|in (?:a|an|his|her|the|their)|his|her|their)\b", re.I)
NOT_WORN = re.compile(r"\b(?:took off|taking off|take off|hung|hanging|dropped|lost|forgot|left|without|no|never|threw|handed|held|carrying|carried|grabbed|found|bought|sold|pile of)\b", re.I)


def _identity(h):
    return (h.get("role"), h.get("gender"), h.get("age"), h.get("skin"), h.get("hair"))


def _wears(h, what):
    """does this person already have it on (their job's outfit, a design, or an extra added by autodirect)"""
    ex = h.get("extras") or []
    if what in ex or (what == "hat" and "cap" in ex) or (what == "cap" and "hat" in ex):
        return True
    spec = PE.ROLES.get(h.get("role"), {})
    hat = spec.get("hat")
    if what == "hat" and hat:
        return True
    if what == "cap" and hat in ("cap", "flatcap"):
        return True
    if what == "coat" and spec.get("coat"):
        return True
    des = h.get("design") or {}
    if what in ("hat", "cap") and des.get("hat") not in (None, "", "none"):
        return True
    if what == "coat" and (des.get("top_style") in ("coat", "robe") or "cape" in (des.get("accessories") or [])):
        return True
    return False


def _clothes_wanted(sc):
    """[(person, what)] the narration puts on someone who is on screen and does not wear it"""
    text = _blank_quotes(sc.get("narration", ""))
    out = []
    for what, rx in CLOTHES:
        for m in rx.finditer(text):
            before = text[_sentence_start(text, m.start()):m.start()]
            tail = before[-40:]
            if not WORN_CUE.search(tail) or NOT_WORN.search(tail):
                continue
            h = _subject(sc, text, m.start())
            if h is not None and not _wears(h, what) and (h, what) not in out:
                out.append((h, what))
    return out


def _direct_clothes(script, changes):
    need = {}
    for si, sc in enumerate(script.get("scenes", [])):
        if isinstance(sc.get("things"), list):
            for h, what in _clothes_wanted(sc):
                need.setdefault(_identity(h), {}).setdefault(what, si)
    for si, sc in enumerate(script.get("scenes", [])):
        for h in _humans(sc) if isinstance(sc.get("things"), list) else []:
            for what, first in need.get(_identity(h), {}).items():
                ex = h.setdefault("extras", [])
                if what not in ex:
                    ex.append(what)
                    if si == first:
                        changes.append(f"scene {si + 1}: the {h.get('role')} now wears the {what} the narration gives them (in every scene they are in)")


def autodirect(script):
    """fix, in place, what can be fixed without a writer: motion, time of day, a missing person. Returns the list of changes made."""
    if script.get("look") == "noir":
        return False
    changes = []
    if script.get("engine") != "puppet":
        return changes
    _begin(script)
    for si, sc in enumerate(script.get("scenes", [])):
        if not isinstance(sc.get("things"), list):
            continue
        _direct_time(sc, si, changes)
        _direct_place(sc, si, changes)
        _direct_people(sc, si, changes)
        _direct_motion(sc, si, changes)
        _direct_objects(sc, si, changes)
        _direct_calm(sc, si, changes)
        _direct_gestures(sc, si, changes)
        _direct_timing(sc, si, changes)
    _direct_cast(script, changes)
    _direct_neighbour(script, changes)
    _direct_wardrobe(script, changes)
    _direct_clothes(script, changes)
    _direct_variety([sc for sc in script.get("scenes", []) if isinstance(sc.get("things"), list)], changes, script.get("props"))
    return changes


def check_script(script):
    """plain-language problems left in a compiled script: the narration says something the picture does not show"""
    bad = []
    if script.get("engine") != "puppet":
        return bad
    _begin(script)
    for si, sc in enumerate(script.get("scenes", []), 1):
        if not isinstance(sc.get("things"), list):
            continue
        where = f"scene {si}"
        for kind, idx in _events(sc):
            h = _subject(sc, _blank_quotes(sc.get("narration", "")), idx)
            if h is not None and not _moving(h) and not _prop_moves(sc):
                bad.append(f"{where}: the narration has someone {'running' if kind == 'run' else 'walking'} but nobody moves. Give that actor \"go\" (and \"run\": true for running) with from/to words.")
                break
        for role in _missing_roles(sc):
            bad.append(f"{where}: the narration names the {role.replace('~elder_m', 'old man').replace('~elder_f', 'old woman')} but they are not on screen. Put them in the scene's actors, or take them out of the narration.")
        for obj in _missing_objects(sc):
            bad.append(f"{where}: the narration names {obj} but it is not drawn. Use a built-in prop or carry for it (see puppet/builtin_props.py) or take it out of the narration.")
        w = _time_wanted(sc)
        world, stage = _scene_parts(sc)
        if w and world not in w[1]:
            bad.append(f"{where}: the narration says it is {w[0]} but the sky is {world}. Set the scene's world to {w[0]}.")
        for h, what in _clothes_wanted(sc):
            bad.append(f"{where}: the narration puts a {what} on the {h.get('role')} but they are not wearing one. Add \"{what}\" to that cast member's extras.")
        pl = _wrong_place(sc)
        if pl:
            bad.append(f"{where}: the narration names the {pl[0]} but the scene is painted as a {stage}. Use stage {' or '.join(pl[1])}.")
    return bad


# ------------------------------------------------------------------------------------------ BEAT RULES (writer feedback)
# one beat = one clear visible action: no idle beat, no beat that crams several actions, no long run of identical settings
DOING = re.compile(r"\b(opened|closed|shut|grabbed|took|taken|held|handed|gave|pulled|pushed|threw|dropped|knocked|picked|carried|put|wrote|read|poured|waved|pointed|hugged|"
                   r"jumped|climbed|lifted|snatched|tied|wrapped|stirred|baked|decorated|lit|rang|blew|whistled|shouted|laughed|cried|bowed|knelt|stamped|"
                   r"set|placed|reached|passed|sprinkled|mended|folded|swept|painted)\b", re.I)
MAX_BEAT_WORDS = 34


def _idle(sc):
    hs = _humans(sc)
    return bool(hs) and all(isinstance(h.get("action"), str) and h.get("action") == "stand" and not _moving(h) and h.get("carry") in (None, "none") for h in hs) \
        and not any(t.get("type") == "prop" and not str(t.get("id", "")).startswith(("bg", "sync")) for t in sc.get("things", []))


def check_beats(script):
    """craft problems the story writer must fix (not part of the render gate): idle beats, crammed beats, scenes that blur together"""
    bad = []
    if script.get("engine") != "puppet":
        return bad
    scenes = [sc for sc in script.get("scenes", []) if isinstance(sc.get("things"), list)]
    for si, sc in enumerate(scenes, 1):
        text = _blank_quotes(sc.get("narration", ""))
        m = DOING.search(text)
        if m and _idle(sc):
            bad.append(f"scene {si}: the narration says '{m.group(0)}' but nobody on screen does anything (everyone just stands). Give the person who does it a gesture, a carried item or a prop that changes.")
        if len(re.findall(r"[A-Za-z0-9']+", sc.get("narration", ""))) > MAX_BEAT_WORDS:
            bad.append(f"scene {si}: this beat has more than {MAX_BEAT_WORDS} words. Split it: one clear action or visual change per beat.")
        if si >= 3 and len({(c.get("world"), _scene_parts(c)[1]) for c in scenes[si - 3:si]}) == 1:
            bad.append(f"scene {si}: three scenes in a row share the same setting and sky. Change the place, the light or a key prop when the story moves on.")
    return bad


def main(argv):
    fix = "--fix" in argv
    files = [a for a in argv if a != "--fix"] or sorted(str(p) for p in Path("scripts").glob("*.json"))
    left = 0
    for f in files:
        script = json.loads(Path(f).read_text())
        changes = autodirect(script) if fix else []
        if changes:
            Path(f).write_text(json.dumps(script, indent=1))
        problems = check_script(script)
        print(f"{'OFF SCRIPT' if problems else 'ok        '}  {f}" + (f"   ({len(changes)} fixed)" if changes else ""))
        for c in changes:
            print("    + " + c)
        for p in problems:
            print("    - " + p[:200])
        left += bool(problems)
    print(f"\n{left} of {len(files)} scripts still show something different from what the narrator says.")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
