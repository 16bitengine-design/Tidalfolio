"""The channel's story format from now on: the dark, one-colour psychology parable (see PARABLE.md, look "noir").

write(idea) asks the text model for a parable in the house style, checks it against the rules below (and sends the problems back for a rewrite),
compiles it into a puppet script, saves it in scripts/ and queues it. compile_parable() also turns a hand-written spec into a script."""
import json
import re
import sys
from pathlib import Path

from . import noir, noir_props, storyboard as SB, storywriter as W

ROOT = Path(__file__).resolve().parent.parent
SCENES_LO, SCENES_HI = 28, 42
WORDS_LO, WORDS_HI = 320, 400      # was 280 to 360: stories inside that range still ran 57 to 70 s with the real narrator (floor is 90 s)
SEC_LO, SEC_HI = 96.0, 170.0       # real narration length the writer must reach (the render refuses anything outside 90 to 210 s)
SCENE_WORDS_MAX = 14
VOICE = "thunder"
PALETTE = "teal"
PREMISES = ("a lighthouse keeper whose lamp is stolen by a mischievous cloud", "two rival gardeners who share one magic seed",
            "a boy who sells echoes at the market", "a tailor who sews a coat for the wind", "a clockmaker whose clocks start telling jokes",
            "a village that lost its laughter and a girl who finds it in a well", "a sleepy dragon who is afraid of the dark", "a mail carrier delivering a letter to the sea",
            "a night-market cook whose soup makes people tell the truth", "a king who swaps places with his cook for one day", "a ghost who is far too polite to haunt anyone",
            "a robot learning to tell a bedtime story", "a thief who steals a lullaby and cannot stop humming it", "a snowman who wants to see summer")
GENRE_LIST = ("comic", "fairytale", "drama", "fiction")


SYSTEM = """You write short, enjoyable, entertaining stories for the channel Tidal Folio: a comic, a fairytale, a drama or a piece of fiction, told like a gripping reel. The narrator is a FIERY, COMMANDING storyteller, like a street preacher or a drill sergeant at the top of his voice: short imperatives, exclamations, direct address to the viewer. NEVER a lesson, a lecture or a talk about psychology: the viewer is here to be delighted, moved or amused.

DELIVERY: write it to be SHOUTED. Narrator lines can be commands and warnings to the viewer: 'Listen!', 'Do NOT open that door!', 'Mark my words!', 'And what happened next? Disaster!'. Use exclamation marks freely. Build dread, then pay it off. Cautionary tales are welcome (what greed, lying, laziness or cruelty costs), told as entertainment: comic, fairytale or drama, never gory, never hateful.

WHAT MAKES IT ENTERTAINING (the most important part)
- A hero with ONE clear want and ONE funny flaw, shown in the first three lines.
- THREE attempts that escalate, each failing in a new and surprising way; the third is the funniest (rule of three). Show the fails, never summarise them.
- At least 6 lines of dialogue in the plain form: the father said, it is just the wind. Give each speaker a distinct voice. Funny small details beat big vague wonder.
- A running gag that returns in the last scene.
- A REVERSAL that turns the flaw into the hero's strength, and a last image that pays off the first line.
- HIGH ENERGY: every line is an EVENT, never a thought. Use verbs of force (slam, leap, crash, bolt, snatch, tumble) and a figure ACTING in every picture (run, climb, shove, cower, cheer, point), never just standing. Give the story a CHASE, a RACE or a COUNTDOWN. Open with the hook at full volume. Every 3rd or 4th line is a one or two word shout ('Run!', 'Too late!', 'Crash!') that gets a big-word card. Keep sentences short and punchy so the narrator can hit every word.
- Never explain feelings or morals; show them. No quiet nothing-happens stories: something must go wrong in every scene.

HOW THE STORY GOES
1. HOOK in the first line: one concrete person doing or wanting one odd thing, or a startling fact about them. No scene-setting, no "once upon a time".
2. Characters with a want and a funny or tender flaw; specific, surprising details; things people say.
3. Stakes grow with what HAPPENS (an obstacle, a rival, a mistake, a promise), not with a calendar.
4. A TURN the viewer did not see coming, about two thirds in, that recasts an early detail.
5. The LAST line lands the feeling (a laugh, a wink, a lump in the throat) or leaves one question in the viewer's head. No moral stated aloud, no sign-off, no "follow".
6. VARIETY: the hero is a different kind of person (or creature) in every story: a child, a sailor, a gardener, a queen, a cat, a ghost, a clockmaker, a grandmother, a thief ... Do not default to bakers, bread or bakeries, and do not reuse the hero or setting of a title already used.
7. Give the story a "genre": comic (quick, bright, funny) | fairytale (warm, wonder) | drama (tense, tender) | fiction (steady, wry).

HOW IT IS WRITTEN
- {lo} to {hi} scenes. ONE short sentence per scene, 3 to {mx} words. About {wlo} to {whi} words in all (it is spoken fast and loud: about 100 to 125 seconds).
- Plain words, concrete nouns. No dashes, no semicolons, no "suddenly", no "little did", no "in that moment". Gentle, never violent or gory (no blood, weapons, killing).
- Each scene is a PICTURE of its sentence. Show the idea with a figure, a symbol or one big word.

EVERYTHING YOU SAY MUST BE DRAWN. If a sentence names a thing or an action below, that scene's cast MUST contain it (a sentence that says dogs needs a dog in the cast; 'climbed' needs a figure with act climb). Never mention things you cannot draw.
PICTURES (the "noir" block of every scene)
  "set":  alley | void | pit | tower | board | office     (the place: alley = brick wall and lamp; pit = digging, strata; tower = a lit building; board = chess floor; office = desks; void = black)
  "cast": a list of at most 3 things, each {{"k": ..., "x": 0.0 to 1.0, "act": ..., "col": ...}}
      k:   man | woman | kid | crowd (add "n": 3 to 9) | ring (add "face": true or "crown": true) | eye | coin | window | pick |
           props: ladder roof loaf dog jar net hill tree cloud star sun moon door chair table cake key lantern book letter flower heart bird cat fish boat bell bed clock well bucket sack ghost  (moon and ring take "face": true; a prop may take "s": size 0.5 to 2)
      act: stand | talk | point | dig | slump | cheer | reach | cower | shove | climb | lean | run          col: gold | blue | red | green | purple | orange | teal | brown | white
      "on": "roof" puts a thing or a person on top of the roof (also table, hill, chair, bed, boat) in the same scene. "sleeper": true on a bed shows someone asleep in it.
      a person needs "x" (0.3 left, 0.5 middle, 0.7 right); two people share a scene at x 0.3 and 0.7.
  "card": optional. {{"kind": "big", "text": "PRIDE", "size": 150}} (one or two capital words, the idea of the line) | {{"kind": "split", "a": "PAST", "b": "FUTURE"}}
      A timeline counter {{"kind": "counter", "big": "YEAR 3", "small": "THE HOLE"}} is allowed ONLY if the story is truly about time passing (waiting, ageing, a streak): then set "needs_time": true at the top. Otherwise never use counters or day/month/year cards.
  "key":  1 or 2 words of the sentence to light gold in the captions.     "cam": push | pull | hold | left | right
Use a big-word card on about one scene in four, never two in a row. Vary the set and the camera. Every sentence's key word should be something you can SEE or the idea itself.

Reply with ONE JSON object only:
{{"title": "...", "genre": "fairytale", "needs_time": false, "hook": "2 to 4 capital words for the thumbnail",
  "description": "one sentence for YouTube", "tags": ["story", "..."], "hashtags": ["#story", "..."], "pinned_comment": "a friendly question about the story",
  "scenes": [{{"narration": "...", "set": "pit", "cast": [{{"k": "man", "x": 0.5, "act": "dig"}}], "card": null, "key": ["dug"], "cam": "push"}}, ...]}}"""

EXAMPLE = ("The example below only shows the RHYTHM (hook, short sentences, a turn, a last line that lands). Do NOT reuse its person, job or setting: "
           "'The lamplighter decided to light the sea.' / 'Every dusk the waves came in, dark and rude.' / 'So he carried a ladder to the shore.' ... "
           "turn: 'The sea had been waiting for someone to ask.' ... close: 'And the tide came in glowing.'")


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
    for i, sc_ in enumerate(sc, 1):
        for m in noir_props.audit_scene({"narration": sc_.get("narration", ""), "noir": {"cast": sc_.get("cast") or [], "set": sc_.get("set"), "card": sc_.get("card")}}):
            bad.append(f"scene {i}: {m}. Draw what you say, or say what you can draw.")
    if spec.get("genre") not in GENRE_LIST:
        bad.append(f"'genre' must be one of {GENRE_LIST}.")
    if re.search(r"psycholog|the moral|moral of|learn(ed)? (a|that|to)\b", " ".join(s.get("narration", "") for s in sc), re.I):
        bad.append("no lessons, morals or psychology talk: tell an enjoyable story.")
    if re.search(r"subscribe|follow (me|us|for)|like and|part 2|next time", " ".join(s.get("narration", "") for s in sc), re.I):
        bad.append("no sign-off, no calls to subscribe or follow, no 'part 2'.")
    return bad


def autotime(scenes):
    """a thing that the narrator names is not on screen before the word: unless it was already there in the scene before, it comes in on its word"""
    prev = set()
    for sc in scenes:
        words = [re.sub(r"[^a-z']", "", w.lower()) for w in sc["narration"].split()]
        for c in sc["noir"]["cast"]:
            if "at" in c:
                continue
            hit = next((w for w in words if c.get("k") in (noir_props.NEEDS.get(w) or ())), None)
            if hit and c.get("k") not in prev:
                c["at"] = "@" + hit
        cast = sc["noir"]["cast"]
        for c in cast:                                       # a thing resting on another one arrives with it
            base = next((b for b in cast if c.get("on") and b.get("k") == c["on"]), None)
            if base is not None:
                if "at" in base:
                    c["at"] = base["at"]
                else:
                    c.pop("at", None)
        if cast and all("at" in c for c in cast):            # never open on an empty picture: the first thing named is there from the start
            first = min(cast, key=lambda c: words.index(c["at"][1:]) if c["at"][1:] in words else 99)
            gone = first["at"]
            for c in cast:
                if c.get("at") == gone:
                    c.pop("at", None)
        prev = {c.get("k") for c in sc["noir"]["cast"]}
    return scenes


def compile_parable(spec, number):
    """a checked parable spec -> a puppet script (look noir, the sweet narrator)"""
    scenes = []
    for s in spec["scenes"]:
        nr = {"set": s["set"], "cast": s.get("cast") or [], "key": s.get("key") or [], "cam": s.get("cam", "push")}
        if s.get("card"):
            nr["card"] = s["card"]
        scenes.append({"narration": s["narration"].strip(), "noir": nr, "tone": "tense"})
    autotime(scenes)
    title = spec["title"].strip()
    slug = f"{number:03}-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48].strip("-")
    tags = list(spec.get("tags") or ["psychology", "story"])
    return {"engine": "puppet", "look": "noir", "slug": slug, "title": title, "short_title": title,
            "series_part": {"story": title, "part": 1, "of": 1}, "thumbnail_scene": min(len(scenes), 3), "thumbnail_hook": str(spec.get("hook", title))[:28].upper(),
            "voice": {"kokoro": "tidal", "profile": VOICE}, "theme": "nursery", "genre": spec.get("genre", "fiction"), "palette": PALETTE, "scenes": scenes,
            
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


def punch_up(G, spec, log=print, number=None):
    """one tough-editor pass: score it for laughs, surprise and heart, and rewrite it if any score is weak (kept only if it still passes every rule)"""
    msgs = [{"role": "system", "content": system_prompt()},
            {"role": "user", "content": "You are a tough comedy editor. Here is a story:\n" + json.dumps(spec) +
             "\nScore it 1 to 10 for LAUGHS, SURPRISE and HEART. If any score is below 8, rewrite the story to fix the weakest part (sharper fails, funnier dialogue, a stronger reversal) "
             "while keeping every rule and the same JSON shape. Reply with ONE JSON object: {\"scores\": {\"laughs\": n, \"surprise\": n, \"heart\": n}, \"story\": <the whole story object, rewritten or unchanged>}."}]
    try:
        raw = G.call_openai(msgs, 0.9)
        out = json.loads(G._json_only(raw)) if hasattr(G, "_json_only") else json.loads(raw)
        new = out.get("story") or {}
        log(f"Editor scores: {out.get('scores')}")
        if new and not problems(new) and (number is None or not topic_problems(new, number)):
            return new
    except Exception as e:
        log(f"(the editing pass was skipped: {e})")
    return spec


def topic_problems(spec, number):
    """25-video topic cycle (see storywriter.topic_for): the story must sit in its slot's setting, and outside slot 1 must not be built around food."""
    slot, name, desc, kws = W.topic_for(number)
    words = re.findall(r"[a-z']+", (str(spec.get("title", "")) + " " + " ".join(str(s.get("narration", "")) for s in spec.get("scenes") or [])).lower())

    def hits(vocab):
        return sum(1 for w in words if any(w == v or w == v + "s" or w == v + "es" for v in vocab if " " not in v))
    bad = []
    if slot != 1 and hits(W.FOOD_WORDS) >= 4:
        bad.append(f"this is topic slot {slot} ({name}), NOT a food story: take out the cooking, soup, bread, cake, bakery or kitchen centre. Food may be a passing prop only.")
    if hits(kws) < 3:
        bad.append(f"the story must clearly be set in its topic slot {slot} - {name}: {desc}. Use that setting, and make its central object part of the plot.")
    return bad


def runtime_problems(script, log=print):
    """Narrate the story with the real channel voice (the same call the render makes, cached for it) and check the length.
    Word counts alone let 57 to 70 s stories through, and the render then failed the daily run."""
    try:
        import copy
        from . import render as R
        sc = copy.deepcopy(script)
        scenes = sc["scenes"]
        R.make_narration(sc, scenes, ROOT / "output" / sc["slug"] / "narration", False)
        total = R.plan_timing(scenes)
    except Exception as e:                      # never block on a measuring problem: the render still has its own gate
        log(f"(could not measure the narration length here: {e})")
        return [], None
    words = sum(len(str(x.get("narration", "")).split()) for x in scenes)
    rate = words / total if total else 3.2
    log(f"Real narration length: {total:.1f} s ({words} words, {len(scenes)} scenes).")
    if SEC_LO <= total <= SEC_HI:
        return [], total
    if total < SEC_LO:
        n = int(round((SEC_LO + 8 - total) * rate))
        return [f"read aloud with the real narrator the story runs only {total:.0f} s; it must run {SEC_LO:.0f} to {SEC_HI:.0f} s. Add about {n} more words "
                f"(longer escalation, one more failed attempt, a slower reveal); keep every scene one sentence of 3 to {SCENE_WORDS_MAX} words and stay within {SCENES_LO} to {SCENES_HI} scenes."], total
    n = int(round((total - SEC_HI + 8) * rate))
    return [f"read aloud with the real narrator the story runs {total:.0f} s; it must run {SEC_LO:.0f} to {SEC_HI:.0f} s. Cut about {n} words."], total


def write(idea=None, log=print, tries=4):
    sys.path.insert(0, str(ROOT))
    import random
    import generate_script as G
    number = G.next_number()
    slot, slot_name, slot_desc, _kws = W.topic_for(number)
    if idea:
        concept = idea                        # a human idea from the command line wins over the cycle
        log(f"Video {number} is topic slot {slot} ({slot_name}), but an idea was given, so the idea is used.")
    else:
        concept = f"{slot_desc} (topic slot {slot} of 25: {slot_name}); invent your own hero, setting detail and twist inside this topic"
        log(f"Video {number} uses topic slot {slot}: {slot_name}.")
    brief = (f"Write one enjoyable story about: {concept}. Make it fresh and concrete, with your own twist. "
             + ("" if idea or slot == 1 else "It must NOT be about food, cooking, soup, bread, a bakery or a kitchen. ")
             + f"Titles already used, do not repeat their idea: {'; '.join(_used_titles()) or 'none yet'}.")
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
        if not last_bad and not idea:
            last_bad = topic_problems(spec, number)
        if not last_bad:
            spec = punch_up(G, spec, log, None if idea else number)
            script = compile_parable(spec, number)
            last_bad, _secs = runtime_problems(script, log)
            if not last_bad:
                name = save(script)
                log(f"Queued {name}")
                return [name]
        log("Rewrite needed: " + " | ".join(last_bad[:4]))
        msgs += [{"role": "assistant", "content": json.dumps(spec)[:6000]},
                 {"role": "user", "content": "Fix these problems and reply with the whole JSON object again:\n- " + "\n- ".join(last_bad[:12])}]
    sys.exit("The parable could not be made valid: " + "; ".join(last_bad[:5]))
