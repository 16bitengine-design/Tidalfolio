# Puppet engine: code-drawn storybook videos (free)

A second way to make a tidalfolio video. Instead of generating images, everything is **drawn by code**: inked eagles,
squirrels, fish and rabbits with feathers and blinking eyes, painted parallax hills and cliffs, paper grain, parchment
pop-ups, word-by-word captions, a synthesized music bed, and a **free offline storyteller voice** (Kokoro).
Cost per video: **nothing**. No fal.ai, no OpenAI. The story text can be written for free too: add a `GEMINI_API_KEY` secret (free key from aistudio.google.com, no card; optional repository variable `LLM_MODEL` to pick the model). When it is set it is used instead of OpenAI.

It lives next to the image pipeline and does not touch it. The image pipeline (`pipeline.py`) is unchanged.

## Make a video

- **On GitHub:** Actions tab > *Make puppet video (code-drawn, free)* > **Run workflow**. Type a script file name from
  `scripts/` (for example `005-the-eagle-who-waited-ink-part-1.json`) or leave it blank to render the next one in
  `queue-puppet.txt`. Tick *upload* to send it to YouTube (same `YT_*` secrets and `UPLOAD_PRIVACY` as the main workflow).
  Download the `tidalfolio-puppet-videos` artifact. About 5 to 10 minutes per video; the first run also downloads the voice model (cached afterwards).
- **On a computer:** `pip install -r puppet/requirements.txt`, install ffmpeg, then
  `python puppet_render.py scripts/005-the-eagle-who-waited-ink-part-1.json`. Add `--dry-run` for a quick silent check of the scenes.

Output matches the image pipeline, so `upload_youtube.py` and `post_tiktok.py` work unchanged:
`output/<slug>/vertical/video.mp4` (9:16, also copied to `youtube/video.mp4`, which YouTube treats as a Short), `thumbnail.png`,
`captions.srt`, `metadata.md`. Every video must run **45 to 60 seconds** or nothing is rendered. The narrator speaks at ONE steady speed (long sentences are spoken in clauses; all-capital words and digits are made voice-safe), so the pace never speeds up. Every story is **one video (one part)** by default (set the repository variable `STORY_PARTS` to `auto` for 2 to 4 parts, or to 2, 3 or 4); nothing about parts is shown or spoken inside a video. A part followed by another part simply ends (the music fades) and the next part picks up where it stopped; only the last part gets a plain end screen (name and tagline) that fades to black. There is no spoken sign-off.

## Script format

A puppet script is JSON with `"engine": "puppet"`, plus the usual `slug`, `title`, `youtube`, `tiktok`, `series_part`,
`thumbnail_scene`, and `voice` (`{"kokoro": "tidal"}`, the channel's own radio-presenter voice: a 60/40 blend of `bm_lewis` and `am_michael` with a radio finish, defined in `tts.py`; `bm_george` also maps to it; any other Kokoro name such as `bm_fable` or `am_michael` is used as a plain voice). Each scene:

```
{ "narration": "Full sentences. Short ones are spoken slowly and dramatically.",
  "world": "dawn",                       dawn | day | dusk | storm | night | sunset  (or your own under "worlds")
  "camera": {"x": 470, "y": 1010, "z": {"kf": [[0, 1.0], [7, 1.1]]}},
  "things": [ ...drawn in order... ],
  "popups": [ {"text": "Z", "at": 0.6, "x": 470, "y": 700, "dur": 2.0, "size": 58} ],
  "tone":   "playful|joyful|tense|sad|eerie|tender|calm",
  "music":  {"pad": 0.5, "pluck": {"step": 1.6, "notes": [0,3,2,4], "vol": 0.5}, "silence_before": "No mother"},
  "freeze": "@No mother-0.5",             optional: everything stops here (the camera keeps moving)
  "end_card": true }                     last scene of the video: the tidalfolio title card
```

**Things:** `eagle` (`who`: orrin, dad, mom), `squirrel` (`item`: popcorn, `hat`: bowler), `fish`, `rabbit`, `nest`, `tree`, `pole`, `net`,
`sign`, `poly`, `line`. Eagles take `x`, `y`, `scale`, `face` (1 right, -1 left), `eye` (open, half, closed, wide), `beak`, `brow`,
`look`, `flap` (`{"rate", "amp", "rest"}`), `legs`, `tear`, `head_dx`/`head_dy`, `tailsway`, `droop`. A thing can `"show": [from, to]`,
and can follow another with `"attach": {"to": "<id>", "dx": -112, "dy": -70}`. World coordinates: the cliff top is at y = 1240.

**Anything that changes over time** is a channel: a plain number, `{"kf": [[t, v], ...]}` (smooth), `{"lin": ...}` (straight),
`{"step": [[t, v], ...]}` (jumps, for eyes and poses), and `{"base": b, "sin": {"amp", "rate", "from", "to"}}` (wobble).

**Times follow the narrator.** Any time can be seconds into the scene, or `"@some words"` = the moment the voice says those words
(`"@He flew+1.5"`, `"@Mom, Dad-0.3"`, `"@end"`). So a net can snap shut exactly on "caught her", and nothing drifts when the voice speed changes.

Look at `scripts/005-the-eagle-who-waited-ink-part-1.json` and `-part-2.json` for a worked example (the style can also be asked of Claude:
*"write the next story as a puppet script"*).

## Files

- `puppet_render.py`: command line. `puppet/render.py`: narration, timing, frames, mixing. `puppet/dsl.py`: reads scenes.
- `puppet/engine.py`: the drawing (characters, painted worlds, paper grain, pop-ups, captions). `puppet/worlds.py`: world presets.
- `puppet/tts.py`: the voice. `puppet/music.py`: the music synth (copyright-safe, made from scratch each run).
- `puppet/fonts/Lora-Variable.ttf`: Lora, SIL Open Font License.

## Limits

- Motion is storybook "puppet" animation (bobbing, wing flaps, camera moves, pop-ups), not fluid cartoon animation.
- Stories are limited to what the engine can draw: eagles, squirrels and a rabbit on a clifftop/tree stage (see `puppet/storyboard.py`). `generate_script.py` still writes scripts for the image pipeline only.
- The voice is clear and warm but not a paid voice. Change `voice.kokoro` to compare. Kokoro is Apache-2.0; check its current licence before relying on it commercially.
- Two music themes, one per video, chosen with `"theme"` in the script: `"fusion"` (the default: ethereal pad + pentatonic plucks) or `"nursery"` ("Tidal Hush": an original lullaby composed for the channel, D Dorian in a slow rocking 6/8, music box over a felt body and a soft pad; its level follows each scene's emotion and it ducks under the narrator like the fusion theme). Both are synthesized from scratch each run in `puppet/music.py`; the tune is the `TIDAL_HUSH` table there.
- **Tone.** Every scene has a `tone` (playful, joyful, tense, sad, eerie, tender, calm). It sets, together: the colour grade (`engine.TONE_GRADE`: saturation, light, tint, vignette, mist, glow, blended over 0.8 s from the previous scene), a hand-held tremble (tense, eerie), the default camera (tense pushes in, sad pulls back), the music (own chords, note scale and pattern per tone in `storyboard.MUSIC`) and a small pitch and volume cue on the narrator at constant pace (`render.VOICE_TONE`). Dark tones are forced onto a dark sky, joyful onto a bright one. The writer plans a story tone and a tone arc per part, and each part must change tone at least twice. Old scripts without `tone` render as calm (unchanged).
- Linux or macOS with ffmpeg (the frame workers use `fork`).

## Looks
Set `"look": "toon"` in a script for the bold comic-cartoon style (thick outlines, saturated colours, big eyes, castle/sun-ray/moon-crater worlds `toon_day|dawn|dusk|storm|night|sunset`, outlined dust puffs `puff`, `sparkle`, `speed` things, popup `shape`: `bubble|burst|card`). Default is `"ink"` (storybook). Quick preview without rendering video: `python puppet_render.py <script> --stills /tmp/preview`.

## Automatic stories
`python puppet_story.py --ensure 1` (add `--parts 3` to choose) asks an AI model (OpenAI, `OPENAI_API_KEY`; text only, a few cents a story; set the repository
variable `OPENAI_TEXT_MODEL` to a stronger model for better stories) for a *storyboard*: narration plus who stands where, their mood, what they do and
when (tied to words in the narration). `puppet/storyboard.py` checks it against the channel rules (narrator never says "I", exactly one uncommon word,
valid cast and cues, popups of 4 words or fewer), compiles it to a script, draws a test frame of every scene and measures the narration with the real voice
(45 to 60 s for every part, measured with the real voice). Any problem goes back to the model (up to 4 tries). A story is one video by default (`--parts 1`; `STORY_PARTS=auto` lets the writer pick 2 to 4); all parts are saved to `scripts/` and queued in order, so Part 2 follows Part 1 on the next daily run. Every part but the last ends on a line that pulls into the next part. Each story gets a different lead animal from the story before (eagle, squirrel, cat, fox or rabbit; the cat, fox and rabbit are drawn in `engine.critter`).
An editor pass (a second AI call scoring the story on the master-brief questions; set `STORY_CRITIC=0` to skip it) can send a weak story back for a rewrite. The daily workflow runs this step when the queue is empty (one story = 2 to 4 days of videos), so no one has to write anything. `python puppet_story.py --storyboard file.json` checks and queues a storyboard you wrote yourself (no AI, no key).


## People instead of animals

New stories are about people, identified only by **role, gender and age, never by name** (`puppet/people.py`). A cast entry is
`{"role": "baker", "gender": "female", "age": "adult", "skin": "tan", "hair": "black", "extras": ["glasses"]}`; roles come with their own outfit,
hat and tool (baker, chef, doctor, teacher, mechanic, farmer, police officer, judge, boss, grandmother, boy ... see `people.ROLES`).
The writer refuses names in the narration (`storyboard.personal_names`) and picks a lead role and gender that differ from the last two stories.
Settings (`puppet/towns.py`): street, park, kitchen, shop, office, classroom, home, each in every time of day. People stand in `ground_left|mid|right`
(max 3 per scene) and the camera starts zoomed in (`ZOOM_H`). Older animal scripts still render.

## The vector look (default for new stories)

`"look": "vector"` draws everything with anti-aliased vector shapes (skia): flat rounded shapes, soft gradients, coloured shadows (violet instead of grey), no black outlines, and a different sky, light and palette for every time of day (dawn, day, dusk, storm, night, sunset). Backgrounds are drawn live, so the camera can move freely. It uses the same story files, roles, moods, poses, captions and music as the ink look; it draws people only (animal stories keep `"look": "toon"`).

- `vector.py`: canvas helpers, skies, hills, streets, parks, and the five interiors (kitchen, shop, office, classroom, home)
- `vector_people.py`: the people (front and walking views), hats, held items, puffs and sparkles
- world names stay the same (`toon_dawn_shop` = dawn, shop interior); pop-ups, captions and the end card are restyled for this look in `engine.py`

## The director's rule: nothing goes off script

Whatever the narrator names that has a physical form must be on screen, in the scene where he names it, doing what the line says.

- **Built-in props** (`puppet/builtin_props.py`, always available by name, no design needed): `map`, `notebook`, `notebook_page`, `whistle`, `flag`, `folding_chair`, `train` (with its steam whistle), `train_doors_open|closing|closed|jammed`, `door`, `door_open`, `station_clock`, `bridge`, `soup`, `pigeon`, `crowd`, `marching_crowd` (a flag and a folding chair held high). Use one as a scene prop or an actor's `carry`; built-ins are drawn larger in the hand. A story's own `props` designs still work and win on a name clash.
- **On the narrator's words.** A scene prop takes `"from"` and/or `"to"` (words copied from the narration): it is on screen only between them. Doors are three props swapped on words: `train_doors_closing` until `"jammed"`, then `train_doors_jammed` (the folding chair wedged in the gap). A carry can change too: `"carry": {"step": [[0, null], ["@a folding chair", "folding_chair"], ["@a flag", "flag"]]}` (`"none"` empties the hands).
- **The dark.** Words that mean darkness (`dark`, `night`, `midnight`, `nightfall` ...) need `"world": "night"`.
- **The check** (`storyboard._unseen`) runs on every storyboard the writer produces: each word in `MUST_SHOW` (about 150 nameable objects and creatures) must be a scene prop, a carried item, a built-in that answers to that word (`ALIASES`: a map may be a notebook page, a train carries its whistle) or something the setting really paints (`STAGE_HAS`). Otherwise the writer is told, in plain words, which built-in to use, and the story goes back for a rewrite.
- **The audit** runs the same rule over finished scripts: `python -m puppet.audit [scripts/...json]` (no argument = every script). `puppet_render.py` runs it before every render: a script that fails is not rendered; with `--next` it is logged in `blocked-puppet.txt` and the next clean script in the queue is rendered instead. The same happens to a script whose real narration is outside the 90 to 210 s rule (`LengthError`): it is blocked with the measured length and the next one is rendered, so one bad script never stalls the queue. To use a blocked script again, lengthen or shorten its narration and delete its line from `blocked-puppet.txt`. Measure first with the real voice: the channel narrator runs about 3.3 words a second, so a 40-scene story needs roughly 320 to 340 words to land near 100 s (251 words in 29 scenes ran only 69 s). `--allow-off-script` skips the gate.
- **Tests:** `python tests/test_director.py`.

## Standing on the floor

People are drawn on the line y = 1240; the background (wall base, kerb, horizon, dressing) is drawn `vector.FLOOR_RAISE` (95) world units higher, so the floor shows behind their feet and they no longer look pasted on the back wall. Only the background moves (`vector._BG`, set inside `stage_world`); people, props, pop-ups and effects keep their coordinates, so no script needs changing. Each character also has a three-layer shadow (wide soft, tighter, and a dark contact line under the shoes: `vector.ground_shadow`). Tests: `python tests/test_grounding.py`.

## The picture must show what the narrator says (puppet/sync.py)

`storyboard._unseen` only knows a short list of object words. `puppet/sync.py` checks the rest of what a viewer notices, on the compiled script, for every story:

- **motion**: running, chasing, walking, marching... must cross the screen (a standing actor is caught)
- **people**: every person the narration names (boy, old woman, shopkeeper, a "fish seller"...) is on screen (a relative, "his mother's kitchen", is not)
- **objects**: water, a fishing rod, a window, steps, a desk, a pot, letters, books, cakes, cups, bags, fish... are drawn (a negated one, "never caught a fish", is not)
- **time of day**: morning/dawn, afternoon, evening/dusk, sunset, night match the sky (a habit, "every morning", pins nothing)
- **place**: kitchen, classroom, office, garden/pond are not painted as another setting

`autodirect()` fixes what it can without a writer (it runs in `compile_storyboard` and in the render gate); `check_script()` reports the rest and is part of `python -m puppet.audit` and of the writer's feedback in `check_storyboard`.

    python -m puppet.sync scripts/020-the-customer-who-never-bought.json      # report
    python -m puppet.sync --fix scripts/*.json                                # fix what can be fixed, write the files, report the rest

### Hats, coats and slippers
If the narration puts a hat, cap, coat or slippers on someone ("tipped his hat", "in his slippers", "a long coat"), `puppet/sync.py` checks the person wears it and `autodirect` adds `hat`, `cap`, `coat` or `slippers` to their `extras`, in every scene they are in (nobody changes hats between cuts). A job's own outfit counts (a baker already has a chef hat, a judge a coat). Things taken off, held, lost or refused ("took off his hat", "hat in hand", "never wore slippers") are not demanded. Drawn in both looks (`people.py`, `vector_people.py`) through `_worn`.

### On the word
What the narrator names appears on the word that names it, and a gesture happens on its verb (`_direct_timing` in `puppet/sync.py`): a held thing is in the hand from "the cake", a set piece stands from "the pond", the baker waves on "waved". A mention in the first few characters of a scene is visible from the first frame. Running the director twice changes nothing.

## On-screen truth (who, when, what)

- **Captions** show about three words at a time (`engine.caption_groups`), timed to the spoken words, current word in yellow. Never a wall of text.
- **Entrances**: `_direct_cast` brings each person in on the word that names them ("the judge"), removes people the narration never mentions, and never leaves an empty stage. First time a role appears it gets a small label ("THE NEIGHBOUR") so unnamed look-alikes are told apart.
- **Burnt loaves** (`burnt_loaves`) and a **line of people** (`queue`) are real props, triggered by "burned the loaves" / "lined up / queue / line of people".
- Run `python -m puppet.sync --fix scripts/NNN-*.json` on every new script; the audit gate refuses what it can't show.

## Calm hands, and who lives where

- Hands rest unless the narration gives them something to do. A person who is speaking only lifts the near hand a little on each stressed beat; a happy person no longer waves non-stop; idle hand drift is tiny. Real gestures come only from the narration (`autodirect` gestures).
- "Outside / in front of her kitchen" puts the scene on the street, not inside the room named.
- A neighbour is not in the room of the person next door: unless the narration brings him in (came in, stove, cupboard ...), the scene moves to the street or park and he stands in front of his own house (`house` prop). If the audit would break outdoors (a bowl only the kitchen draws), the scene stays indoors.

## A line of real people, and a different dress code every video

- "A long line of people / queue / lined up" draws five real people (same characters as the cast: mother, father, grandfather, student, passer-by), one behind the other, entering on the word. Never a prop of shapes.
- `_direct_wardrobe`: every person without a writer's own design gets `{"keep_role": true, top, bottom, shoes, accent, hair_style}` from the `WARDROBE` palette, shifted by the story number so neighbouring stories never dress alike and nobody in a story matches anybody else. `keep_role` recolours the job's own outfit (the baker keeps the chef's hat and apron, the judge keeps the robe) instead of replacing it. A writer's own `design` is left alone.

## Lead cast and the narrator's genres

- `puppet/cast.py`: five recurring lead players with a name, a personality and a locked look: **Mara** (hero), **Tomas** (trickster), **Bram** (mentor), **Ines** (rival), **Pip** (child). A story's cast just says `{"mara": {"star": "Mara"}}`. The narrator calls them by name (the "no personal names" check allows these five), their name appears as a small label the first time they walk in, and `_direct_wardrobe` never changes them. Their mood still picks the pose, and the scene gives the place, light and camera. Everybody else is still named by role and dresses differently every story.
- A story has a top-level `"genre"`: `comic`, `fairytale`, `drama` or `fiction`. `tts.PROFILES` gives each its own voice blend, pitch, warmth and breathing space (pace is still one speed per story), so the narrator sounds like he is choosing the feeling. The writer prompt asks for a genre and for lead players.
- Colours must be names the designer knows (`design.NAMES`); a test guards the wardrobe and the stars.
