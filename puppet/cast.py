"""The channel's lead cast: a few recurring screen players with a name, a locked look and a personality.
The narrator calls them by name; every video that uses one draws them identically (same face, hair, outfit), and only the story
moves them: their mood picks the pose (the 'image for each emotion'), the scene gives them a place, a light and a camera.
In a story's cast, {"star": "Mara"} is enough; the full look is filled in here. Extras and everyone else still get a different dress code each story."""

STARS = {
    "Mara": dict(role="stranger", gender="female", age="adult", skin="tan", hair="black", extras=[],
                 trait="the hero: brave, stubborn, quick to laugh", voice_note="warm and determined",
                 design=dict(build="average", top_style="shirt", top="teal", bottom="navy", shoes="brown", accent="coral", hair_style="ponytail", accessories=["scarf"])),
    "Tomas": dict(role="stranger", gender="male", age="adult", skin="light", hair="red", extras=["mustache"],
                  trait="the trickster: cheerful schemer whose plans backfire", voice_note="quick and sly",
                  design=dict(build="slim", height=1.05, top_style="vest", top="mustard", bottom="charcoal", shoes="black", accent="purple", hat="flatcap", hat_color="brown", hair_style="spiky")),
    "Bram": dict(role="grandfather", gender="male", age="elder", skin="brown", hair="grey", extras=["beard"],
                 trait="the mentor: slow, wise, speaks in riddles", voice_note="gentle and deep",
                 design=dict(build="broad", height=0.97, top_style="coat", top="green", accent="cream", bottom="tan", shoes="brown", accessories=["glasses"])),
    "Ines": dict(role="stranger", gender="female", age="adult", skin="dark", hair="brown", extras=[],
                 trait="the rival: proud, elegant, secretly kind", voice_note="cool and precise",
                 design=dict(build="slim", height=1.04, top_style="robe", top="maroon", bottom="cream", shoes="black", accent="gold", hair_style="bun", accessories=["sunglasses"])),
    "Pip": dict(role="boy", gender="male", age="child", skin="fair", hair="blonde", extras=[],
                trait="the child: curious, honest, asks the question nobody dares", voice_note="bright and innocent",
                design=dict(build="round", top_style="overalls", top="sky", accent="mustard", bottom="blue", shoes="red", hat="beanie", hat_color="orange", hair_style="curly")),
}
NAMES = tuple(STARS)


def is_star(name):
    return str(name) in STARS


def expand(c):
    """a cast entry {"star": "Mara"} (or one whose key is a star's name) becomes the full locked look; other fields (extras, age...) cannot change it"""
    if not isinstance(c, dict):
        return c
    name = c.get("star")
    if name not in STARS:
        return c
    s = STARS[name]
    for k in ("role", "gender", "age", "skin", "hair", "extras"):
        c[k] = list(s[k]) if isinstance(s[k], list) else s[k]
    c["design"] = dict(s["design"])
    c["name"] = name
    c["species"] = "human"
    return c
