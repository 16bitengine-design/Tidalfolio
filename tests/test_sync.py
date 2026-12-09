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
    for f in sorted((ROOT / "scripts").glob("*.json")):
        if f.name in done or not f.name[:3].isdigit() or int(f.name[:3]) < 14:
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


if __name__ == "__main__":
    fns = [f for k, f in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("ok  ", f.__name__)
    print(f"\n{len(fns)} passed")
