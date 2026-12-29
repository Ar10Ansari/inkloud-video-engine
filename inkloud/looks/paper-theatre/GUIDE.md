# Paper theatre: pop-up-book lyric reels

4:5, 1080x1350, 30 fps, Blender Cycles. One book; each scene folds up out of the pages and folds away; the lyrics stand on two steps. A full-quality frame takes 10 to 27 s on the GTX 1650, so a 30 s reel needs about 4 hours.

## A new reel
1. `python inkloud/inkloud.py new <name> --look paper-theatre/dark --song "<song file>"` makes `projects\<name>`. Work in that folder from here on.
2. Put the sung words of the whole song in `audio/lyrics.txt`, one line per sung line, no website text.
3. `"$INKLOUD_AUDIO_PYTHON" scripts/listen.py`: voice, word times, beats, click track.
4. `inkloud.py part <name> <start> <seconds>` writes `audio/cut.json`. Add the cards there (one or two rows of words each, like `scripts/cut.example.json`). Run `scripts/audio.py`, then `python scripts/letters.py`. Have someone listen to the word times.
5. Set the shots in `scripts/cuts.py`; write one file per shot in `scripts/shots/` (copy `demo.py`). Draw new figures with `scripts/cut.py`; the other shot files start from `demo.py`.
6. Rough film, **only after the user's yes to it**: `python scripts/r.py out/draft 36 8 0-947`. Look at every frame with `scripts/sheet.py` and `scripts/pops.py`.
7. Full quality, **only after a second yes**: `out/full 100 32 0-947`. Then `scripts/grade.py out/full out/full_g` and `scripts/encode.py out/full_g out/<name>.mp4`.

## Rules that saved time
- `r.py` is a queue: never more than two Blenders.
- One sample count for the whole film; frames in rising order if a shot changes the base lights.
- Draw a character's head once and reuse it in every scene.
- Keep coloured lamps off the letters.

## What this look can build (plan with these)
- **Moves:** `fold` (up from the page, back to 90 degrees), `side` (like a door), `hang` (comes down from above), `turn` (one part of a figure turns flat, like a paper joint), `spring`, `hit`, `beatpulse`. Not there: a card that swings over past 90 degrees, a figure that turns round, cloth. New moves cost a test first.
- **Stage:** the floor goes from x -5.15 to 5.15 and from y 1.35 to 4.3, at z 2.58; the upright page is at y 7.4. Behind y 4.3 the stage edge hides everything below about z 2.2.
- **Ready things:** columns, moon, sun, clouds, sea waves, stairs, threads (`Thread`; the usual radius .011 is only about 2 px wide on screen), lamps, cut figures (`Fig`, drawn with `cut.py`).
- **Camera:** `x y z` looked at, distance `r`, `el`, `az`, `roll`, `focus`. One lens (40 mm), nearly everything sharp. `HOME` is r 26, el 12. A long row of big letters keeps the camera far away: shorten the row before you plan a close shot.
- **Words:** two steps in front of the book, at most two rows a card; each card replaces the one before. A word folds away at its sung end, or .12 s before the next line, whichever comes first.
- **Cuts:** only with the bare book and the camera at `HOME`.
- **Sound:** `audio.py` fades the last .9 s. If the last word is sung there, set `"fade": 0.2` in `cut.json` or make the part longer.
- **Sizes:** nothing here fixes how tall a figure is. Write the height of every figure and set in the plan, in units, or the camera plan cannot be checked.
