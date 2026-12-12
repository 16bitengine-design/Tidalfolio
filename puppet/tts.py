"""Narration with a FREE offline voice (Kokoro, Apache-2.0): no API key, no per-video cost.
Steady storyteller pacing: one speed for every sentence, a short breath between clauses, a longer pause after short dramatic sentences.
The model files (about 350 MB) are downloaded once from the kokoro-onnx GitHub release and cached in ~/.cache/tidalfolio."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SR = 24000
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
CACHE = Path(os.environ.get("TIDAL_MODEL_DIR", Path.home() / ".cache" / "tidalfolio" / "kokoro"))
_k = None


def split_sents(text):
    return re.findall(r'[^.!?]+[.!?]+"?', text)


def ensure_models():
    import requests
    CACHE.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        dest = CACHE / f
        if dest.exists() and dest.stat().st_size > 1_000_000:
            continue
        print(f"      downloading {f} (one time) ...", flush=True)
        with requests.get(MODEL_URL + f, stream=True, timeout=120) as r:
            r.raise_for_status()
            tmp = dest.with_suffix(".part")
            with open(tmp, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
            tmp.rename(dest)
    return CACHE / FILES[0], CACHE / FILES[1]


def _kokoro():
    global _k
    if _k is None:
        from kokoro_onnx import Kokoro
        m, v = ensure_models()
        _k = Kokoro(str(m), str(v))
    return _k


# The channel's own voice ("tidal"): a middle-aged radio presenter, easy and warm. It is a blend of two Kokoro voices
# (60% bm_lewis, 40% am_michael) plus a radio finish (a touch lower, bass warmth, presence, gentle compression).
# Old scripts that still ask for "bm_george" get this voice too, so every video sounds the same.
CHANNEL_VOICE = "tidal"
CHANNEL_BLEND = (("bm_lewis", 0.6), ("am_michael", 0.4))
LEGACY_NAMES = ("bm_george", "tidal")
PITCH_SEMITONES, BASS_DB, PRESENCE_DB = -0.5, 3.0, 2.5
_style = None


def channel_style():
    global _style
    if _style is None:
        k = _kokoro()
        _style = sum(w * k.get_voice_style(v) for v, w in CHANNEL_BLEND) / sum(w for _, w in CHANNEL_BLEND)
    return _style


# The narrator changes how he tells a story to stir a different feeling in the listener. One profile per genre; the pace is still ONE speed
# for the whole story (the profile fixes it), only the colour of the voice, the pitch, the warmth and the breathing space change.
PROFILES = {
    "fiction":   dict(blend=CHANNEL_BLEND, speed=0.82, pitch=-0.5, bass=3.0, presence=2.5, sent_gap=0.50, short_gap=0.70, clause_gap=0.14),   # the channel's own voice
    "comic":     dict(blend=(("bm_lewis", 0.4), ("am_michael", 0.4), ("am_puck", 0.2)), speed=0.90, pitch=0.3, bass=2.0, presence=3.5, sent_gap=0.38, short_gap=0.50, clause_gap=0.10),
    "fairytale": dict(blend=(("bm_fable", 0.6), ("bm_george", 0.4)), speed=0.80, pitch=-0.2, bass=2.5, presence=1.5, sent_gap=0.50, short_gap=0.70, clause_gap=0.16),
    "preacher":  dict(blend=(("am_fenrir", 0.5), ("am_adam", 0.3), ("am_michael", 0.2)), speed=1.06, pitch=-0.2, bass=3.0, presence=5.0, sent_gap=0.16, short_gap=0.22, clause_gap=0.05, loud=True, exclaim=True),   # fiery, commanding, full volume
    "thunder":   dict(blend=(("am_fenrir", 0.7), ("am_adam", 0.3)), speed=1.14, pitch=0.3, bass=2.0, presence=6.5, sent_gap=0.12, short_gap=0.16, clause_gap=0.03, loud=True, exclaim=True),
    "sweet":     dict(blend=(("bm_fable", 0.45), ("am_michael", 0.35), ("af_heart", 0.20)), speed=0.84, pitch=0.4, bass=1.0, presence=0.5, sent_gap=0.42, short_gap=0.55, clause_gap=0.14),   # gentle, warm, a little brighter: parables
    "sweet_f":   dict(blend=(("af_heart", 0.6), ("bf_emma", 0.4)), speed=0.86, pitch=-0.3, bass=1.5, presence=0.5, sent_gap=0.42, short_gap=0.55, clause_gap=0.14),
    "drama":     dict(blend=(("bm_daniel", 0.5), ("bm_lewis", 0.5)), speed=0.80, pitch=-1.4, bass=4.5, presence=2.0, sent_gap=0.50, short_gap=0.80, clause_gap=0.16),
}
for _g, _sp in (("fiction", 1.04), ("comic", 1.10), ("fairytale", 1.02), ("drama", 1.04)):    # every genre keeps the channel's loud preacher voice; only the pace differs
    PROFILES[_g] = dict(PROFILES["preacher"], speed=_sp)
GENRES = tuple(PROFILES)
_styles = {}


def profile(name):
    return PROFILES.get(name) or PROFILES["preacher"]


def profile_style(name):
    if name not in _styles:
        k = _kokoro()
        bl = profile(name)["blend"]
        _styles[name] = sum(w * k.get_voice_style(v) for v, w in bl) / sum(w for _, w in bl)
    return _styles[name]


LOUD_CHAIN = ("equalizer=f=1500:t=q:w=1:g=3,acompressor=threshold=-34dB:ratio=9:attack=4:release=70:makeup=14,"
              "asoftclip=type=tanh:param=1.6,alimiter=limit=0.97:level=disabled")


def radio_finish(audio, pitch=None, bass=None, presence=None, loud=False):
    """Lower the pitch a little, add low-end warmth and presence, and level it gently (ffmpeg). The length stays the same, so the
    sentence timings measured by speak() stay valid. If ffmpeg is missing the plain audio is returned."""
    try:
        import soundfile as sf
        pitch, bass, presence = PITCH_SEMITONES if pitch is None else pitch, BASS_DB if bass is None else bass, PRESENCE_DB if presence is None else presence
        r = 2 ** (pitch / 12)
        af = (f"asetrate={int(SR * r)},aresample={SR},atempo={1 / r:.4f},"
              f"equalizer=f=110:t=h:w=100:g={bass},equalizer=f=3200:t=q:w=1.2:g={presence},"
              + (LOUD_CHAIN if loud else "acompressor=threshold=-20dB:ratio=3:attack=15:release=180:makeup=4,alimiter=limit=0.9:level=disabled"))
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "in.wav"), os.path.join(d, "out.wav")
            sf.write(src, audio, SR)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", af, "-ac", "1", "-ar", str(SR), dst], check=True)
            out, _ = sf.read(dst, dtype="float32")
        n = len(audio)
        return out[:n] if len(out) >= n else np.concatenate([out, np.zeros(n - len(out), dtype="float32")])
    except Exception as e:
        print(f"      radio finish skipped: {e}")
        return audio


SPEED = 0.82          # ONE speed for every sentence: the pace must never speed up or slow down inside a story
SENT_GAP, SHORT_GAP, CLAUSE_GAP = 0.50, 0.70, 0.14
_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()


def _num(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return _ONES[n // 100] + " hundred" + (" " + _num(n % 100) if n % 100 else "")
    if n < 1000000:
        return _num(n // 1000) + " thousand" + (" " + _num(n % 1000) if n % 1000 else "")
    return str(n)


def speakable(text):
    """Make the text safe for the voice: all-capital words (MINE) are spelled out letter by letter by many voices, so lower-case them;
    digits become words; symbols the voice would read aloud or stumble on are replaced."""
    t = text.replace("&", " and ").replace("%", " percent").replace("\u2014", ", ").replace("\u2013", ", ").replace(" - ", ", ").replace("*", "")
    t = re.sub(r"\b\d{1,6}\b", lambda m: _num(int(m.group(0))), t)
    t = re.sub(r"\b([A-Z]{2,})\b", lambda m: m.group(1).lower(), t)
    t = re.sub(r"\s+", " ", t).replace(" ,", ",").replace(",,", ",")
    return t.strip()


def clauses(snt, max_words=11):
    """Long sentences are spoken in clauses (split at commas, semicolons, colons): a voice given a long run of words hurries through it."""
    if len(snt.split()) <= max_words:
        return [snt]
    out, cur = [], ""
    for piece in re.split(r"(?<=[,;:])\s+", snt):
        if cur and len((cur + " " + piece).split()) > max_words and len(cur.split()) >= 4:
            out.append(cur)
            cur = piece
        else:
            cur = (cur + " " + piece).strip()
    if cur:
        if out and len(cur.split()) < 3:
            out[-1] += " " + cur
        else:
            out.append(cur)
    return out


def _say(text, voice, dry, prof=None):
    words = len(text.split())
    if dry:
        return np.zeros(int(words / 2.2 * SR / (profile(prof)["speed"] / SPEED if prof else 1.0)), dtype="float32")
    if prof and voice in LEGACY_NAMES:
        a, _ = _kokoro().create(text, voice=profile_style(prof), speed=profile(prof)["speed"], lang="en-gb")
        return a
    if voice in LEGACY_NAMES:
        a, _ = _kokoro().create(text, voice=channel_style(), speed=SPEED, lang="en-gb")
        return a
    a, _ = _kokoro().create(text, voice=voice, speed=SPEED, lang="en-gb" if voice.startswith("b") else "en-us")
    return a


LAST_DETAIL = []          # set by speak(): for every sentence, its clauses as (chars_from, chars_to, start_s, duration_s) in the spoken text


def speak(text, voice=CHANNEL_VOICE, dry=False, prof=None):
    """returns (audio float32 @24 kHz, marks) where marks = [(start_s, duration_s)] per sentence.
    tts.LAST_DETAIL then holds the clause timings, so words can be placed in time much more exactly than by sentence."""
    sents = split_sents(text)
    if not sents:
        raise SystemExit(f"Narration has no full sentence (end each with . ? or !): {text!r}")
    pr = profile(prof) if prof else dict(sent_gap=SENT_GAP, short_gap=SHORT_GAP, clause_gap=CLAUSE_GAP)
    parts, t, marks, detail = [], 0.0, [], []
    for snt in sents:
        pieces, cl, tc, pos = [], [], t, 0
        spoken = speakable(snt)
        if pr.get("exclaim"):                                   # a preacher does not end a sentence quietly
            spoken = re.sub(r"[.]+$", "!", spoken)
        for k, c in enumerate(clauses(spoken)):
            if k:
                pieces.append(np.zeros(int(pr["clause_gap"] * SR), dtype="float32"))
                tc += pr["clause_gap"]
            a_ = _say(c, voice, dry, prof)
            pieces.append(a_)
            c0 = spoken.find(c, pos)
            pos = c0 + len(c)
            cl.append((c0, pos, round(tc, 3), round(len(a_) / SR, 3)))
            tc += len(a_) / SR
        a = np.concatenate(pieces)
        gap = pr["short_gap"] if len(snt.split()) <= 3 else pr["sent_gap"]
        marks.append((round(t, 3), round(len(a) / SR, 3)))
        detail.append({"len": len(spoken), "clauses": cl})
        parts += [a, np.zeros(int(gap * SR), dtype=a.dtype)]
        t += len(a) / SR + gap
    LAST_DETAIL[:] = detail
    audio = np.concatenate(parts[:-1])
    if not dry and voice in LEGACY_NAMES:
        audio = radio_finish(audio, *(((profile(prof)["pitch"], profile(prof)["bass"], profile(prof)["presence"])) if prof else ()), loud=bool(prof and profile(prof).get("loud")))
    return audio, marks


def _syl(w):
    return max(1, len(re.findall(r"[aeiouy]+", w.lower())))


def word_time(snt, detail, idx):
    """seconds (from the start of the narration) at which the character at position idx of the sentence is spoken:
    first the clause it is in, then its place inside that clause weighted by syllables (a long word takes longer than a short one)."""
    n = max(1, len(snt))
    pos = min(detail["len"] - 1, int(idx * detail["len"] / n)) if detail["len"] else 0
    cl = detail["clauses"]
    c = next((c for c in cl if c[0] <= pos < c[1]), cl[-1] if pos >= cl[-1][1] else cl[0])
    c0, c1, st, du = c
    text = snt_text = None
    # syllable weights are taken from the original sentence characters of this clause
    s0 = int(c0 * n / max(1, detail["len"]))
    s1 = int(c1 * n / max(1, detail["len"]))
    seg = snt[s0:s1] or snt
    rel = max(0, min(len(seg), idx - s0))
    words = [(m.start(), m.end(), _syl(m.group(0))) for m in re.finditer(r"[\w'-]+", seg)] or [(0, len(seg), 1)]
    total = sum(w[2] for w in words)
    before = 0.0
    for a, b, k in words:
        if rel >= b:
            before += k
        elif rel >= a:
            before += k * (rel - a) / max(1, b - a)
            break
        else:
            break
    return st + du * before / total
