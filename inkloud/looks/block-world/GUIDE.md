---
name: block-world
description: >-
  Direct and render a premium 9:16 Minecraft-style 3D lyric film in Blender from
  a song MP3 and its lyrics: a block village and a cherry grove, original block
  characters, a giant block Earth in the sky with the lyrics assembling from
  pixels on its face, one flowing camera from ground to space, and a beat-timed
  finale (two Earths collide, crack, burst, spiral into a ring). Includes the
  working engine, word alignment and beat tools. Use whenever the user invokes
  /inkloud and asks for a Minecraft, voxel or block-world lyric video or
  reel, or asks for this look by name.
---

# Block World Lyrics

Vertical `1080x1920`, 30 fps, 25 to 40 s, Blender EEVEE, everything drawn in code.

## Rules
1. **One pixel size.** Blocks are 16x16 pixel tiles; characters, crates, lanterns and flowers sit on the same 1/16-block grid (`Figure`, `PixBox`). Never leave a flat unpainted box. Mottle each pixel in visible steps.
2. **Own designs only.** No Mojang skins, mobs, logos or game textures, and no copying of a reference creator's characters or watermark.
3. **Lyrics are objects in the world.** A `Card` wraps onto the planet (`host="A"`/`"B"`) or floats before the camera (`"cam"`). Serif pixel capitals, cream with a dark outline; one coloured key word per card. Pixels fly in left to right, lock on the sung word, and scatter when the line is over. At most three rows, at most about 9 letters a row.
4. **Timing is measured, never guessed.** Words from forced alignment on the vocal stem; beats, bars and hits from `sync.py`; big moments placed by `plan.py`. A word's first letter locks on the sung start (target: median under 33 ms).
5. **Everything breathes on the beat:** heart, lamps, city lights, planet rim, camera push, workers' tools, the wave. Big story events sit on strong onsets.
6. **One flowing camera.** No plain cuts. Hide each change of place inside speed (dive into the planet, climb out of the sky) with a short tinted flash.
7. **Each sung line gets one literal picture**, and there is a story: someone, something lost, the world not noticing.
8. **Safe area:** lyrics between 12.5 % (y 240 of 1920) and 45 % of the height in 9:16, from 5 % in 4:5; nothing important in the bottom 20 % or beyond 4 % from the sides.

## The look (engine v2)
`scripts/look.py` holds the parts; all are on by default. Switch with `LOOK=gi,relief,...`; `LOOK=none` gives the first look.
- `gi`: light bounce baked once per place (6 s at most), less flat sky light, stronger lamps. `relief`: textures get tilted pixels and their own shine. `rim`: a back light only the characters receive. `halo`: lit air round lanterns.
- `focus`: background goes soft, lyrics, planet and sky stay sharp. `rays`: faint light streaks behind the subject. Both happen in `grade.py`, using the depth stored in the frame's alpha channel and the `.json` note beside each `.exr`.
- `face`: singing mouths, glances, brows. `spring`: scarf, hair and breath. `wind`: swaying flowers.
- Test clip with an old/new comparison (**a video: only after the user's yes**): `BEFORE=<graded folder> bash scripts/test.sh <name> <from> <to>`. Flicker check: `flicker.py <old graded> <new graded>`.
- Times on the GTX 1650 at 4:5: about 0.65 s a frame to render, about 0.9 s to finish. Frames take about 4 MB each; clear old `out/final*` folders when done, after asking.

## Steps
Python for audio: `"$INKLOUD_AUDIO_PYTHON"`. Python for images: `python`. Blender: `$BLENDER_EXE` (default `blender` on PATH). The shell scripts run in bash (Git Bash on Windows). Run from the new project folder.

1. **Project:** `python inkloud/inkloud.py new <slug> --look block-world/classic --song "<file>" --format 9x16` makes `projects/<slug>` with the scripts and data in it.
2. **Reference, if given:** contact sheets at 2 fps, then 8 fps around the transitions.
3. **Stems and song facts:** put the sung words in `audio/lyrics.txt` (no `[Verse]` tags or page clutter) and run `scripts/listen.py`. It makes the stems from the WAV, `timing.json` and `sync.json`: beats, bar starts, sections, drops, how strong each hit is, energy per frame. Read what it prints. If the bar certainty is weak, or it sounds wrong on the click track, run it again with `--first <time of a bar start>`, `--bpm` or `--meter 3`. For a whole song: `python scripts/sync_view.py audio/sync.json audio/song.wav out/song` draws it and makes a click track. To find which part a reference video uses: `ffmpeg -i ref/reference.mp4 -vn ref/ref.wav`, then `beats.py ref/ref.wav`.
4. **Words, part and plan:** `python scripts/plan.py --pick 40` then suggests the three best 40-second parts for this story. The user chooses one: `inkloud.py part <slug> <start> <seconds>` writes `audio/cut.json`; run `audio.py`. That takes one unbroken section. To join two, add `"join": {"leave": .., "enter": .., "semitones": 0}` to `cut.json`, run once, read the printed key shift, and lift the first section to match. Then run `vocal_check.py`: its control line must be at least twice the median, or the check says nothing. Next, `python scripts/plan.py` puts every story moment on a real hit (`audio/plan.json`); pin one with `--set HIT=31.5` (seconds of the reel), undo all with `--off`. Look at and listen to `python scripts/sync_view.py` (`out/sync.png`, `out/sync-clicks.wav`; add `thirds` or `bells` for more clicks; let the user listen too) before any render. Last, run `mouth.py` for the singing mouths; add new words to its `SOUND` table if a mouth looks wrong.
5. **Film:** copy `data/cards.example.json` to `data/cards.json` and write the cards for your words (the film stops with a message if a card shows a word the singer does not sing there). Then, in `film.py`, retime and change `camera()`, `sep()`, `planets()`, `pose()` (all transforms) and `dress()` (colour, light, particles).
   **Two clocks.** Every second typed in `film.py` is *story* time (0 to 40, HIT at 31.78 and so on). The song runs on *song* time. `audio/plan.json` bends the story to fit, so cuts, dives, tears, orbits, the finale, the flashes in `grade.py` and other reel lengths all follow; do not retime plain seconds by hand. Convert with `CK.story(song seconds)` and `CK.song(story seconds)`. Sung words (`W`) are converted already; any other time taken from the song must be converted too. A film with other moments needs `audio/story.json` (same form as `STORY` in `plan.py`) and those names in `clock.moments(...)`.
   Pulse: `beat(t)` is weighted (bar starts and loud parts harder), `bphase(t)` drives steps and hammers, `glow(t)` follows the energy. Keep `voxel.py` as the shared engine.
6. **Look before you render:** `bash scripts/look.sh <name> 6 30 <frames> [frames]` makes a graded, time-stamped contact sheet in under a minute. Check one frame at 100 %, then sheets of consecutive stills of every fast move (a moving draft only after the user's yes).
7. **Final, only after the user's yes to the full render:** `bash scripts/final.sh <name> [samples]` in the background: it waits for other Blenders, renders two halves, grades, encodes and runs `verify.py`. About 25 minutes for 40 s on the free GTX 1650. It never redraws a finished frame, so after any later change to the film use `patch.sh <name> 14 <rangesA> <rangesB>`, which redraws only those frames (or move `out/final` away and run `final.sh` again).
   **4:5 (1080x1350):** put `FMT=4x5` in front of `look.sh`, `final.sh` or `patch.sh`, and end the name with `-4x5`. It uses its own folders, so the 9:16 frames stay. Zoom and framing per scene are `Z45` and `frame45()` in `film.py`; retime them with the cuts.
8. **Check:** read what `verify.py` printed (size, length, frozen or black frames, picture change on the hits). Any large one-frame change away from a planned event is a fault: open that frame and its neighbours.

## Traps
- The 28 extra styles are in `workshop/scripts/styles` (see its README). `setlook <slug> block-world/<style>` copies the workshop version, which reads `STYLE=<style>`.
- Beat finders often count songs in threes 1.5 times too fast (one song pulsed every 0.58 s in the first try and every 0.87 s in truth). `sync.py` tests rival counts, but check: bar starts should fall on the words the singer leans on.
- After `audio.py`, run `plan.py` and `mouth.py` again. The film stops if they belong to another cut.
- Known limits of `sync.py`: mix-only reggaeton or house with loud off-beat bass can sit half a beat off (use stems or `--first`); free-time intros get a made-up pulse, marked by a low `pulse` value; section borders in slow songs can be one bar off.
- After changing `sync.py` run `sync_test.py`, `sync_test.py mix` and `sync_test.py odd` side by side. One failure is known: `ballad 60, threes` with `mix` (section borders). `film.py ... dry` checks every movement without making pictures.
- Faces: an open mouth four pixels wide at the top looks like a grin; for sad songs keep it narrower at the top. A dark mouth with no tongue looks like a moustache. Leave a skin row between eyes and mouth.
- When a new place is added, give it its own light probe in `PROBES` and hide characters, planets and lyrics while baking. Fog must be far away during the bake or its colour is baked in as light.
- Light rays over the subject look like milk; keep them behind it.
- "Shadow buffer full" in the log means missing shadows: lower `shadow_maximum_resolution` detail on the lamps.
- Lettering and alignment take English letters only: capitals A to Z and the straight apostrophe on cards; romanise Hindi, spell out numbers.
- When both motion-blur keys store a turn as a quaternion, keep them on the same side (`QP` in the render loop), or one frame spins the long way round and smears.
- Particles must shrink to nothing near the lens, or one will fill a frame.
- City lights are close to the letter colour; dim them behind a card.
- Put the last burst on the drum hit you measured, not on the quiet before it, and hold the finished end card for about a second.
- Run `nvidia-smi` and list Blender processes first. Another session may be rendering; two Blenders are the limit on the 4 GB GTX 1650. Never stop a job you did not start.
- The pixel font and land map are not in the repository. Make them once with `scripts/prep.py` (see the root README), in `inkloud/looks/block-world` itself or in the new project.
- Glowing tiles above about 1.6 emission lose their pixels.
- Particles that cast shadows leave odd dark spots on characters; keep `visible_shadow` off.
- Two planets must fit the frame: half-width is 33.8 units at distance 100, so centre offset plus radius stays under 33.
- Lava needs falloff and clumps (`reach`, `lump`); one flat orange looks like cardboard.
- Motion blur uses keys on this frame and the next, with the shutter opening on the frame, so a change of place never smears.
