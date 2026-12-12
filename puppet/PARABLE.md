# Parables: the dark, one-colour "psychology" style

Modelled on the reference reel the owner shared (a spotlit alley, yellow-faced figures, counter cards, a moral aimed at the viewer).
Look: `"look": "noir"` (puppet/noir.py). Voice: the `sweet` profile (`"voice": {"profile": "sweet"}`): gentle, warm, a little brighter than the drama voice. `sweet_f` is a soft female alternative. Example: `scripts/041-the-hole-that-would-not-end.json`.

## How the story is told (what the writer must do)
1. **Hook in the first line**: one concrete person or number and a promise, no scene-setting ("Every dawn, a miner dug the same hole.").
2. **A parable first, the psychology second.** About 60% is a small story of one person doing one repeated thing; the human parallel comes after the turn.
3. **One short sentence per picture.** 4 to 10 words. A new picture every 2 to 4 seconds (about 28 to 34 scenes for 100 to 120 s). No filler, no adjectives that the picture can carry.
4. **Escalate with what happens, not with a calendar.** Counter cards (DAY 9, YEAR 3) are used ONLY when the story itself is about time passing (waiting, ageing, a streak); otherwise use big-word cards, figures and props.
5. **A turn** the viewer did not expect (the neighbour finds gold; the dog stops running; the rival is the helper).
6. **Name the idea once** ("Psychologists call it the sunk cost trap."), then show it in 2 to 3 ordinary lives (a relationship, a job, a plan).
7. **Close on the viewer**: one question or one line addressed to "you" ("What are you still digging?"). No sign-off, no "follow for more".
8. Plain words, concrete nouns, present or simple past, no quotes of experts, no invented statistics. Name real effects only (sunk cost, learned helplessness, crab mentality, intermittent reward).

## Scene schema (`scene["noir"]`)
`set` alley | void | pit | tower | board | office; `cast` figures (man, woman, kid, crowd, ring, eye, crown, coin, pick, window) with `x`, `act`
(stand, talk, point, dig, slump, cheer, reach, cower, shove), `col`, `s`; `card` counter / big / split / stat (a counter may `seq` through values);
`key` the gold caption words; `cam` push | pull | hold | left | right. Pictures are symbols: the card or figure should carry the sentence's idea.

## Captions and timing
Two to three words, centre of the frame, white with one gold keyword. Scenes run back to back (0.05 s lead, 0.14 s tail).
The "narration must match the picture" audit is skipped for noir scripts because the pictures are symbolic; the writer keeps each picture on its sentence.

## Everything said is drawn (the noir audit)
`puppet/noir_props.py` holds the props (ladder, roof, loaf, dog, jar, net, hill, tree, cloud, star, sun, moon, door, chair, table, cake, key, lantern, book, letter,
flower, heart, bird, cat, fish, boat, bell, bed, clock, well, bucket, sack) and the actions (climb, lean, run, dig, point, cheer, reach, cower, shove).
`NEEDS` lists the words that must be drawn: if a sentence says "ladder", "dogs", "roof", "bread" or "climbed", that scene's `cast` must contain the matching prop or act.
The writer's checks and `puppet.audit` both enforce it, so the picture always shows what the narrator says. To use a new thing in a story, add a drawing and a `NEEDS` entry first.
