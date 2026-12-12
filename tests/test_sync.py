"""The picture must show what the narrator says: motion, people, objects, time of day, place (puppet/sync.py).
Run:  python tests/test_sync.py     (or pytest tests)"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from puppet import audit, sync as SY   # noqa: E402


def _human(role, gender="male", age="adult", x=300.0, who="a"):
    return {"type": "human", "id": who, "role": role, "gender": gender, "age": age, "x": x, "y": 1240.0, "face": 1, "carry": "none", "action": "stand"}


def _script(narr, humans, world="toon_day_street"):
    return {"engine": "puppet", "scenes": [{"narration": narr, "world": world, "things": humans, "popups": []}]}


def test_a_runner_runs_across_the_screen():
    s = _script("The boy ran after the pigeon until his legs burned.", [_human("boy", who="b")])
    assert SY.check_script(s)                               # standing still while the narrator says he runs: caught
    SY.autodirect(s)
    th = s["scenes"][0]["things"][0]
    assert isinstance(th["x"], dict) and th["run"] is True
    assert SY.check_script(s) == []


def test_nobody_moves_when_the_narration_says_never():
    s = _script("He never walked anywhere without counting.", [_human("clerk", who="c")])
    assert not any("walking" in p for p in SY.check_script(s))


def test_time_of_day_sets_the_sky_but_a_habit_does_not():
    s = _script("On the forty-second morning the shopkeeper marched out.", [_human("shopkeeper", who="s")], "toon_dusk_shop")
    SY.autodirect(s)
    assert s["scenes"][0]["world"] == "toon_dawn_shop"
    h = _script("Every morning after that, a student arrived.", [_human("student", who="s")], "toon_sunset_shop")
    assert not any("sky" in p for p in SY.check_script(h))


def test_a_named_person_is_brought_on_screen_but_a_relative_is_not():
    s = _script("The fisherman looked at the girl.", [_human("fisherman", who="f")])
    SY.autodirect(s)
    assert {t.get("role") for t in s["scenes"][0]["things"] if t.get("type") == "human"} >= {"fisherman", "girl"}
    r = _script("Salt, borrowed from his mother's kitchen.", [_human("boy", who="b")], "toon_day_kitchen")
    assert not any("mother" in p for p in SY.check_script(r))


def test_water_is_drawn_outdoors_and_not_in_a_living_room():
    s = _script("He sat beside the pond all day.", [_human("fisherman", who="f")], "toon_day_park")
    assert any("water" in p for p in SY.check_script(s))
    SY.autodirect(s)
    assert any(t.get("item") == "pond" for t in s["scenes"][0]["things"]) and SY.check_script(s) == []
    k = _script("She poured water into the pot.", [_human("chef", "female", who="c")], "toon_day_kitchen")
    assert not any("water" in p for p in SY.check_script(k))


def test_a_held_thing_is_given_to_the_right_person_and_a_negated_one_is_not():
    s = _script("The baker carried a cake to the girl.", [_human("baker", who="b"), _human("girl", "female", "child", 470.0, "g")])
    SY.autodirect(s)
    assert [t["carry"] for t in s["scenes"][0]["things"] if t["id"] == "b"][0] != "none"
    n = _script("He had never caught a fish.", [_human("fisherman", who="f")], "toon_day_park")
    assert not any("fish" in p for p in SY.check_script(n))


def test_beat_rules_catch_an_idle_beat_a_crammed_beat_and_a_blur():
    idle = _script("She opened the door and took the letter.", [_human("mother", "female", who="m")])
    assert any("nobody on screen does anything" in p for p in SY.check_beats(idle))
    long_beat = _script(" ".join(["word"] * 40) + ".", [_human("boy", who="b")])
    assert any("more than" in p for p in SY.check_beats(long_beat))
    blur = {"engine": "puppet", "scenes": [{"narration": "A day.", "world": "toon_day_street", "things": [_human("boy", who="b")]} for _ in range(3)]}
    assert any("same setting" in p for p in SY.check_beats(blur))
    ok = _script("She opened the door.", [dict(_human("mother", "female", who="m"), action="reach")])
    assert SY.check_beats(ok) == []


def test_autodirect_gives_the_doer_a_gesture_so_nobody_stands_idle():
    s = _script("She opened the door and handed him the letter.", [_human("mother", "female", who="m"), _human("boy", x=470.0, who="b")])
    assert SY.check_beats(s)
    SY.autodirect(s)
    m = [t for t in s["scenes"][0]["things"] if t.get("id") == "m"][0]
    assert isinstance(m["action"], dict) and m["action"]["step"][-1][1] in ("reach", "offer")
    assert not any("nobody on screen" in p for p in SY.check_beats(s))


def test_three_scenes_in_the_same_outdoor_place_get_a_change_of_scenery():
    scenes = [{"narration": "He kicked a stone along the road.", "world": "toon_day_street", "things": [_human("boy", who="b")]} for _ in range(3)]
    s = {"engine": "puppet", "scenes": scenes}
    assert any("same setting" in p for p in SY.check_beats(s))
    SY.autodirect(s)
    assert not any("same setting" in p for p in SY.check_beats(s)) and SY.check_script(s) == []


def test_the_writer_prompt_carries_the_beat_rules():
    from puppet import storywriter as W
    assert "BEATS (the picture must show every line)" in W._system_prompt_text(8, 14, 1)


def test_the_render_gate_runs_the_sync_check():
    s = _script("The boy ran home.", [_human("boy", who="b")])
    assert any("running" in p for p in audit.audit_script(s))


def test_every_story_that_has_not_gone_out_shows_what_it_says():
    done = set((ROOT / "done-puppet.txt").read_text().split())
    queued = set((ROOT / "queue-puppet.txt").read_text().split())            # parked stories are not rendered, so they are not checked
    for f in sorted((ROOT / "scripts").glob("*.json")):
        if f.name in done or f.name not in queued or not f.name[:3].isdigit() or int(f.name[:3]) < 14:
            continue
        s = json.loads(f.read_text())
        t = copy.deepcopy(s)
        SY.autodirect(t)                                   # what the render gate does
        assert audit.audit_script(t) == [], f.name


def test_a_hat_coat_or_slippers_the_narrator_gives_someone_is_on_them_in_every_scene():
    man = _human("shopkeeper", who="a")
    s = {"engine": "puppet", "scenes": [
        {"narration": "The shopkeeper pulled on his coat and tipped his hat.", "world": "toon_day_street", "things": [man], "popups": []},
        {"narration": "He waited at the corner.", "world": "toon_day_street", "things": [copy.deepcopy(man)], "popups": []}]}
    assert len(SY.check_script(s)) == 2                     # a coat and a hat the picture does not show
    SY.autodirect(s)
    assert SY.check_script(s) == []
    for sc in s["scenes"]:                                  # and he does not take them off between cuts
        assert {"coat", "hat"} <= set(sc["things"][0]["extras"])


def test_clothes_taken_off_or_refused_are_not_demanded():
    for line in ("He took off his hat and sat down.", "She never wore slippers.", "A hat lay on the bench."):
        s = _script(line, [_human("shopkeeper")])
        assert SY.check_script(s) == [], line


def test_a_job_that_already_has_the_clothing_needs_nothing_added():
    s = _script("The baker tipped his hat.", [_human("baker")])        # the baker's chef hat counts
    assert SY.check_script(s) == []


def test_the_puppet_can_wear_what_the_cast_gives_it():
    from puppet import people as PE
    spec = PE._worn(PE.ROLES["shopkeeper"], ["hat", "coat", "slippers"])
    assert spec["hat"] and spec["coat"] and spec["shoe"]
    assert not PE.ROLES["shopkeeper"].get("hat")                      # the role table itself is untouched


def test_an_item_and_a_gesture_come_on_the_word_that_names_them():
    h = _human("baker")
    h["carry"] = "cake"
    h["action"] = "wave"
    s = _script("The shop was quiet that morning. Then the baker waved and carried the cake outside.", [h])
    SY.autodirect(s)
    th = s["scenes"][0]["things"][0]
    assert isinstance(th["carry"], dict) and th["carry"]["step"][1][1] == "cake"     # not in the hand from the first frame
    assert th["carry"]["step"][1][0].startswith("@") and "cake" in th["carry"]["step"][1][0]
    assert isinstance(th["action"], dict) and th["action"]["step"][1][1] == "wave"
    assert SY.check_script(s) == []
    again = json.dumps(s, sort_keys=True)
    SY.autodirect(s)
    assert json.dumps(s, sort_keys=True) == again                                    # running it twice changes nothing


def test_a_person_comes_in_on_the_word_that_names_them_and_nobody_unnamed_is_left_standing():
    baker, judge, boy = _human("baker", who="baker"), _human("judge", who="judge"), _human("boy", who="boy")
    s = {"engine": "puppet", "scenes": [
        {"narration": "The baker kneaded the dough all morning long.", "world": "toon_dawn_kitchen", "things": [baker, copy.deepcopy(boy)], "popups": []},
        {"narration": "She waited for a long while. Then the judge came in and sat down.", "world": "toon_day_kitchen",
         "things": [copy.deepcopy(baker), copy.deepcopy(judge)], "popups": []}]}
    SY.autodirect(s)
    first, second = s["scenes"]
    assert [h["role"] for h in SY._humans(first)] == ["baker"]                      # the boy is never named: he is not left standing there
    judge_now = next(h for h in SY._humans(second) if h["role"] == "judge")
    nar = second["narration"]
    assert judge_now["show"][0].startswith("@") and nar.find(judge_now["show"][0][1:]) == nar.find("the judge")   # he walks in on his word, not before it
    assert any(p["text"] == "THE JUDGE" for p in second["popups"])                  # and a label says who he is the first time
    before = json.dumps(s, sort_keys=True)
    SY.autodirect(s)
    assert json.dumps(s, sort_keys=True) == before


def test_burnt_loaves_and_a_line_of_people_are_drawn_as_themselves():
    s = _script("She burned the loaves on purpose. By noon a long line of hungry people waited outside.", [_human("baker")])
    SY.autodirect(s)
    items = {t.get("item") for t in s["scenes"][0]["things"] if t.get("type") == "prop"}
    assert "burnt_loaves" in items and "queue" not in items                          # the line is real people, not a prop of shapes
    line = [t for t in s["scenes"][0]["things"] if t.get("type") == "human" and "_q" in t.get("id", "")]
    assert len(line) >= 4 and len({t["role"] for t in line}) >= 3
    assert SY.check_script(s) == []


def test_every_story_gets_its_own_dress_code():
    mk = lambda: _script("The baker met a neighbour.", [dict(_human("baker"), id="baker"), dict(_human("neighbour"), id="neighbour")])
    a, b = mk(), mk()
    a["slug"], b["slug"] = "040-x", "041-y"
    SY.autodirect(a); SY.autodirect(b)
    fit = lambda s: [(t["role"], json.dumps(t["design"], sort_keys=True)) for t in s["scenes"][0]["things"] if t.get("type") == "human"]
    assert fit(a) != fit(b)                                                           # neighbouring stories never dress alike
    designs = [t["design"] for t in a["scenes"][0]["things"] if t.get("type") == "human"]
    assert designs[0]["top"] if "top" in designs[0] else True
    assert designs[0] != designs[1]                                                   # nor do two people in one story


def test_captions_show_about_three_words_at_a_time():
    from puppet import engine as E
    words = "The worst cook wins a restaurant. The baker wants it badly, though nothing she makes comes out wrong.".split()
    runs = [words[a:b + 1] for a, b in E.caption_groups(words)]
    assert all(len(r) <= 4 for r in runs) and sum(len(r) == 3 for r in runs) >= 3 and sum(len(r) for r in runs) == len(words)
    assert runs[1] == ["wins", "a", "restaurant."]                                 # a run ends at the end of a sentence


if __name__ == "__main__":
    fns = [f for k, f in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("ok  ", f.__name__)
    print(f"\n{len(fns)} passed")


def test_hands_rest_unless_the_narration_gives_them_something_to_do():
    from puppet import vector_people as VP
    assert VP.resolve_pose("stand", "happy", 0.0, 0.0) == "stand"            # a happy person does not wave non-stop
    for t in (0.0, 0.7, 1.9, 3.3, 6.1):                                       # a speaker's hands stay near rest, no wandering gestures
        x, y = VP.hand_target("talk", 1, 50, -260, t, 3, 1, -380, 0.0, 0.0, 0.0)
        assert abs(x - (50 + 24)) <= 31 and 120 - 34 + -260 - 1 <= y <= -260 + 121


def test_people_outside_are_on_the_street_and_the_neighbour_has_his_own_house():
    scr = {"engine": "puppet", "scenes": [
        {"narration": "A long line of hungry people stood outside her kitchen.", "world": "toon_day_kitchen", "things": [], "popups": []},
        {"narration": "The baker waved and her neighbour sighed.", "world": "toon_day_kitchen", "things": [
            {"type": "human", "id": "baker", "role": "baker", "gender": "female", "x": 130.0, "y": 1240.0, "show": [-0.1, None]},
            {"type": "human", "id": "neighbour", "role": "neighbour", "gender": "male", "x": 470.0, "y": 1240.0, "show": [-0.1, None]}], "popups": []}]}
    SY.autodirect(scr)
    assert SY._scene_parts(scr["scenes"][0])[1] == "street"
    sc = scr["scenes"][1]
    assert SY._scene_parts(sc)[1] in ("street", "park") and any(t.get("id") == "sync_house" for t in sc["things"])


def test_a_hopping_person_can_still_get_a_label():
    scr = _script("The judge laughed. Then the neighbour hopped for joy.", [dict(_human("judge"), id="judge"), dict(_human("neighbour"), id="neighbour", y={"base": 1240.0, "sin": {"amp": -50, "rate": 9}})])
    SY.autodirect(scr)                                                                 # used to crash: the label read y as a number


def test_every_colour_in_the_wardrobe_and_the_lead_cast_is_one_the_designer_knows():
    from puppet import design as DZ, cast as CA
    for row in SY.WARDROBE:
        assert all(c in DZ.NAMES for c in row), row
    for name, st in CA.STARS.items():
        assert DZ.sanitize_design(st["design"]) == DZ.sanitize_design(DZ.sanitize_design(st["design"])), name
        for k in ("top", "bottom", "shoes", "accent", "hat_color"):
            assert st["design"].get(k) is None or st["design"][k] in DZ.NAMES, (name, k)
    assert [n for n in CA.STARS] == list(CA.NAMES) and len(CA.NAMES) == 5


def test_hands_rest_unless_the_narration_says_the_gesture():
    scr = {"engine": "puppet", "scenes": [{"narration": "The baker stood in the shop. Later she waved at the judge.", "world": "toon_day_shop", "popups": [], "things": [
        {"type": "human", "id": "baker", "role": "baker", "gender": "female", "x": 130.0, "y": 1240.0, "action": "cheer", "mood": "happy"},
        {"type": "human", "id": "judge", "role": "judge", "gender": "male", "x": 400.0, "y": 1240.0, "action": "clasp", "mood": "neutral"}]}]}
    SY.autodirect(scr)
    hs = {t["id"]: t for t in scr["scenes"][0]["things"] if t.get("type") == "human"}
    assert hs["judge"]["action"] == "stand"                                              # the narration never says he clasps anything
    assert hs["baker"]["action"] == "stand" or (isinstance(hs["baker"]["action"], dict) and hs["baker"]["action"]["step"][0][1] == "stand")   # no cheering the whole scene


def test_noir_frame_draws_and_captions_have_a_gold_word():
    from puppet import noir, engine as E
    from PIL import Image
    E.set_look("noir")
    img = Image.new("RGB", (E.W, E.H))
    ctx = type("C", (), {"nt": staticmethod(lambda i, p: 0.5)})()
    sc = {"_i": 0, "_start": 0.0, "noir": {"set": "pit", "cast": [{"k": "man", "act": "dig"}, {"k": "crowd", "n": 5}, {"k": "eye"}, {"k": "ring", "face": True}],
                                          "card": {"kind": "counter", "seq": ["DAY 1", "DAY 2"]}}}
    noir.draw_scene(img, sc, 1.0, 3.0, ctx)
    assert img.getbbox() is not None
    assert noir.keyword(["THE", "SPECK", "OF"], set()) == 1
    assert noir.keyword(["THE", "HOLE"], {"the"}) == 0


def test_parable_rules_and_compile():
    import json, glob
    from puppet import parable as P
    s = json.load(open(glob.glob("scripts/045-*.json")[0]))
    spec = {"title": "T", "hook": "H", "description": "d", "genre": "fairytale", "scenes": [
        {"narration": sc["narration"], "set": sc["noir"]["set"], "cast": sc["noir"]["cast"], "card": sc["noir"].get("card"), "key": sc["noir"]["key"], "cam": sc["noir"]["cam"]}
        for sc in s["scenes"]]}
    P.WORDS_LO = 250                     # the baker fixture was written for the earlier, shorter target
    try:
        assert P.problems(spec) == []
    finally:
        P.WORDS_LO = 280
    out = P.compile_parable(spec, 99)
    assert out["look"] == "noir" and out["voice"]["profile"] == "thunder" and out["slug"].startswith("099-") and out["palette"] == "teal"
    spec["scenes"][3]["card"] = {"kind": "counter", "big": "DAY 9"}
    spec["needs_time"] = False
    assert any("counter" in b for b in P.problems(spec))
    spec["needs_time"] = True
    assert not any("counter" in b for b in P.problems(spec))
    spec["scenes"][3]["card"] = None
    spec["scenes"][3]["card"] = None
    spec["scenes"][5]["cast"] = [{"k": "dragon"}]
    assert any("dragon" in b for b in P.problems(spec))


def test_a_named_thing_comes_in_on_its_word_and_no_picture_opens_empty():
    from puppet import parable as P
    sc = [{"narration": "The moon stayed still. The dogs all joined in.", "noir": {"cast": [{"k": "moon", "x": 0.5}, {"k": "dog", "x": 0.3}]}},
          {"narration": "Then he went to bed.", "noir": {"cast": [{"k": "bed", "x": 0.5}]}}]
    P.autotime(sc)
    assert sc[0]["noir"]["cast"][1]["at"] == "@dogs"
    assert "at" not in sc[0]["noir"]["cast"][0]
    assert "at" not in sc[1]["noir"]["cast"][0]
