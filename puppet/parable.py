"""The channel's story format from now on: the dark, one-colour psychology parable (see PARABLE.md, look "noir").

write(idea) asks the text model for a parable in the house style, checks it against the rules below (and sends the problems back for a rewrite),
compiles it into a puppet script, saves it in scripts/ and queues it. compile_parable() also turns a hand-written spec into a script."""
import json
import re
import sys
from pathlib import Path

from . import noir, storyboard as SB, storywriter as W

ROOT = Path(__file__).resolve().parent.parent
SCENES_LO, SCENES_HI = 24, 36
WORDS_LO, WORDS_HI = 190, 270
SCENE_WORDS_MAX = 14
VOICE = "sweet"
CONCEPTS = ("sunk cost", "learned helplessness", "crab mentality", "intermittent reward", "the spotlight effect", "confirmation bias", "the bystander effect",
            "hedonic adaptation", "the planning fallacy", "social proof", "scarcity mindset", "the Dunning-Kruger effect", "loss aversion", "the halo effect",
            "self-sabotage", "people pleasing", "comparison", "perfectionism and procrastination", "the comfort zone", "the Ben Franklin effect", "the Zeigarnik effect",
            "cognitive dissonance", "the endowment effect", "the IKEA effect", "the pygmalion effect", "decision fatigue", "the foot-in-the-door effect")

SYSTEM = """You write short dark "psychology parables" for the channel Tidal Folio: a small story about one person that turns into a truth about the viewer. Plain, warm, gentle voice (a sweet, soft narrator), never preachy, never cruel.

HOW THE STORY GOES
1. HOOK in the first line: one concrete person (or number) doing one repeated thing. No scene-setting, no "once upon a time".
2. About 60% is the parable: one person, one repeated action, a small reward, a cost that grows.
3. A TURN the viewer does not expect (the neighbour strikes gold, the helper was the rival, the door was never locked).
4. Name the real psychological effect ONCE in a short sentence ("Psychologists call it the sunk cost trap."), then show it in 2 or 3 ordinary adult lives (a relationship, a job, a plan, a habit).
5. CLOSE on the viewer: one question or one line to "you". No sign-off, no "follow", no "like and subscribe".
6. Only real, well-known effects. No invented statistics, no expert quotes, no medical or legal advice.

HOW IT IS WRITTEN
- {lo} to {hi} scenes. ONE short sentence per scene, 3 to {mx} words. About {wlo} to {whi} words in all (it is spoken slowly: about 100 to 125 seconds).
- Plain words, concrete nouns. No dashes, no semicolons, no "suddenly", no "little did", no "in that moment". Gentle, never violent or gory (no blood, weapons, killing).
- Each scene is a PICTURE of its sentence. Show the idea with a figure, a symbol or one big word.

PICTURES (the "noir" block of every scene)
  "set":  alley | void | pit | tower | board | office     (the place: alley = brick wall and lamp; pit = digging, strata; tower = a lit building; board = chess floor; office = desks; void = black)
  "cast": a list of at most 3 things, each {{"k": ..., "x": 0.0 to 1.0, "act": ..., "col": ...}}
      k:   man | woman | kid | crowd (add "n": 3 to 9) | ring (add "face": true or "crown": true) | eye | coin | window | pick
      act: stand | talk | point | dig | slump | cheer | reach | cower | shove          col: gold | blue | red | green | purple | orange | teal | brown | white
      a person needs "x" (0.3 left, 0.5 middle, 0.7 right); two people share a scene at x 0.3 and 0.7.
  "card": optional. {{"kind": "big", "text": "PRIDE", "size": 150}} (one or two capital words, the idea of the line) | {{"kind": "split", "a": "PAST", "b": "FUTURE"}}
      A timeline counter {{"kind": "counter", "big": "YEAR 3", "small": "THE HOLE"}} is allowed ONLY if the story is truly about time passing (waiting, ageing, a streak): then set "needs_time": true at the top. Otherwise never use counters or day/month/year cards.
  "key":  1 or 2 words of the sentence to light gold in the captions.     "cam": push | pull | hold | left | right
Use a big-word card on about one scene in four, never two in a row. Vary the set and the camera. Every sentence's key word should be something you can SEE or the idea itself.

Reply with ONE JSON object only:
{{"title": "...", "concept": "the effect named", "needs_time": false, "hook": "2 to 4 capital words for the thumbnail",
  "description": "one sentence for YouTube", "tags": ["psychology", "..."], "hashtags": ["#psychology", "..."], "pinned_comment": "the closing question",
  "scenes": [{{"narration": "...", "set": "pit", "cast": [{{"k": "man", "x": 0.5, "act": "dig"}}], "card": null, "key": ["dug"], "cam": "push"}}, ...]}}"""

EXAMPLE = ("Example opening of a good parable (sunk cost): 'Every dawn, a miner dug the same hole.' / 'On the first day, he found one speck of gold.' / "
           "'Just a speck. But his heart raced.' / 'So he dug a little deeper.' ... turn: 'A mile east, the neighbours struck gold.' ... "
           "close: 'So tell me. What are you still digging?'")


def system_prompt():
    return SYSTEM.format(lo=SCENES_LO, hi=SCENES_HI, mx=SCENE_WORDS_MAX, wlo=WORDS_LO, whi=WORDS_HI) + "\n\n" + EXAMPLE


def _words(t):
    return len(re.findall(r"\S+", t))


def problems(spec):
    bad = []
    sc = spec.get("scenes")
    if not isinstance(sc, list) or not (SCENES_LO <= len(sc) <= SCENES_HI):
        return [f"write {SCENES_LO} to {SCENES_HI} scenes (you wrote {len(sc) if isinstance(sc, list) else 0})."]
    for k in ("title", "hook", "description"):
        if not str(spec.get(k, "")).strip():
            bad.append(f"'{k}' is missing.")
    total = sum(_words(s.get("narration", "")) for s in sc)
    if not (WORDS_LO <= total <= WORDS_HI):
        bad.append(f"the narration has {total} words; it needs {WORDS_LO} to {WORDS_HI} (it is spoken slowly).")
    needs_time = bool(spec.get("needs_time"))
    big_run = 0
    for i, s in enumerate(sc, 1):
        n = s.get("narration", "")
        w = _words(n)
        if not (2 <= w <= SCENE_WORDS_MAX):
            bad.append(f"scene {i}: {w} words; one short sentence of 3 to {SCENE_WORDS_MAX} words.")
        if SB.UNSAFE.search(n):
            bad.append(f"scene {i}: unsafe or violent word ({SB.UNSAFE.search(n).group(0)}); keep it gentle.")
        if W.META_AI.search(n):
            bad.append(f"scene {i}: AI-sounding phrase ({W.META_AI.search(n).group(0)}); use plain words.")
        if s.get("set") not in noir.SETS:
            bad.append(f"scene {i}: 'set' must be one of {noir.SETS}.")
        if s.get("cam", "push") not in noir.CAMS:
            bad.append(f"scene {i}: 'cam' must be one of {noir.CAMS}.")
        cast = s.get("cast") or []
        if len(cast) > 3:
            bad.append(f"scene {i}: at most 3 things in 'cast'.")
        for c in cast:
            if c.get("k") not in noir.KINDS:
                bad.append(f"scene {i}: cast kind {c.get('k')!r} must be one of {noir.KINDS}.")
            if c.get("act", "stand") not in noir.ACTS:
                bad.append(f"scene {i}: act {c.get('act')!r} must be one of {noir.ACTS}.")
            if c.get("col", "gold") not in noir.COLS:
                bad.append(f"scene {i}: col {c.get('col')!r} must be one of {tuple(noir.COLS)}.")
            if not isinstance(c.get("x", 0.5), (int, float)) or not 0 <= c.get("x", 0.5) <= 1:
                bad.append(f"scene {i}: 'x' must be a number from 0 to 1.")
        card = s.get("card")
        if card:
            if card.get("kind") not in noir.CARDS:
                bad.append(f"scene {i}: card kind must be one of {noir.CARDS}.")
            if card.get("kind") in ("counter", "stat") and not needs_time:
                bad.append(f"scene {i}: no timeline or counter cards in this story (set needs_time true only if the story is about time passing).")
            if card.get("kind") == "big":
                if len(str(card.get("text", "")).split()) > 3:
                    bad.append(f"scene {i}: a big-word card holds one to three words.")
                big_run += 1
                if big_run > 1:
                    bad.append(f"scene {i}: two big-word cards in a row.")
            else:
                big_run = 0
        else:
            big_run = 0
    last = sc[-1].get("narration", "")
    if "?" not in last and not re.search(r"\byou\b", last, re.I):
        bad.append("the last line must speak to the viewer (a question, or a line with 'you').")
    if re.search(r"subscribe|follow (me|us|for)|like and|part 2|next time", " ".join(s.get("narration", "") for s in sc), re.I):
        bad.append("no sign-off, no calls to subscribe or follow, no 'part 2'.")
    return bad


def compile_parable(spec, number):
    """a checked parable spec -> a puppet script (look noir, the sweet narrator)"""
    scenes = []
    for s in spec["scenes"]:
        nr = {"set": s["set"], "cast": s.get("cast") or [], "key": s.get("key") or [], "cam": s.get("cam", "push")}
        if s.get("card"):
            nr["card"] = s["card"]
        scenes.append({"narration": s["narration"].strip(), "noir": nr, "tone": "tense"})
    title = spec["title"].strip()
    slug = f"{number:03}-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48].strip("-")
    tags = list(spec.get("tags") or ["psychology", "story"])
    return {"engine": "puppet", "look": "noir", "slug": slug, "title": title, "short_title": title,
            "series_part": {"story": title, "part": 1, "of": 1}, "thumbnail_scene": min(len(scenes), 3), "thumbnail_hook": str(spec.get("hook", title))[:28].upper(),
            "voice": {"kokoro": "tidal", "profile": VOICE}, "theme": "nursery", "genre": VOICE, "scenes": scenes,
            "story": {"concept": spec.get("concept", "")},
            "youtube": {"title": title[:100], "description": spec.get("description", ""), "tags": tags, "pinned_comment": spec.get("pinned_comment", "")},
            "tiktok": {"caption": spec.get("pinned_comment") or title, "hashtags": list(spec.get("hashtags") or ["#psychology", "#story"]) + ["#tidalfolio"]}}


def save(script):
    path = W.SCRIPTS / f"{script['slug']}.json"
    path.write_text(json.dumps(script, indent=1))
    with open(W.QUEUE, "a") as f:
        f.write(path.name + "\n")
    return path.name


def _used_titles():
    out = []
    for p in W.SCRIPTS.glob("*.json"):
        try:
            out.append(json.loads(p.read_text()).get("short_title", ""))
        except Exception:
            pass
    return [t for t in out if t][-60:]


def write(idea=None, log=print, tries=4):
    sys.path.insert(0, str(ROOT))
    import random
    import generate_script as G
    number = G.next_number()
    concept = idea or random.choice(CONCEPTS)
    brief = (f"Write one parable about: {concept}. Pick a fresh, concrete person and situation (not a miner digging a hole, not a dog with a collar). "
             f"Titles already used, do not repeat their idea: {'; '.join(_used_titles()) or 'none yet'}.")
    msgs = [{"role": "system", "content": system_prompt()}, {"role": "user", "content": brief}]
    last_bad = []
    for t in range(1, tries + 1):
        log(f"Writing a parable on '{concept}' (try {t} of {tries}) ...")
        raw = G.call_openai(msgs, 1.0)
        try:
            spec = json.loads(G._json_only(raw)) if hasattr(G, "_json_only") else json.loads(raw)
        except Exception as e:
            msgs += [{"role": "assistant", "content": str(raw)[:2000]}, {"role": "user", "content": f"That was not valid JSON ({e}). Reply with the JSON object only."}]
            continue
        last_bad = problems(spec)
        if not last_bad:
            name = save(compile_parable(spec, number))
            log(f"Queued {name}")
            return [name]
        log("Rewrite needed: " + " | ".join(last_bad[:4]))
        msgs += [{"role": "assistant", "content": json.dumps(spec)[:6000]},
                 {"role": "user", "content": "Fix these problems and reply with the whole JSON object again:\n- " + "\n- ".join(last_bad[:12])}]
    sys.exit("The parable could not be made valid: " + "; ".join(last_bad[:5]))
