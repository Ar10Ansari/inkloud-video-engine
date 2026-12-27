---
name: block-world-lyrics
description: >-
  Direct and render a premium 9:16 Minecraft-style 3D lyric film in Blender from
  a song MP3 and its lyrics: a block village and a cherry grove, original block
  characters, a giant block Earth in the sky with the lyrics assembling from
  pixels on its face, one flowing camera from ground to space, and a beat-timed
  finale (two Earths collide, crack, burst, spiral into a ring). Includes the
  working engine, word alignment and beat tools. Use whenever the user invokes
  /block-world-lyrics, asks for a Minecraft, voxel or block-world lyric video or
  reel, or asks for a block-world film with lyrics on a planet.
---

# Block World Lyrics

Vertical `1080x1920`, 30 fps, 25 to 40 s, Blender EEVEE, everything drawn in code. Read `references/analysis.md` for what makes the style work.

The scripts carry one worked example's 40 s choreography (camera, planets, cuts, flashes) as plain seconds. You supply the song, `audio/lyrics.txt`, `data/cards.json` and the section times in `audio.py`, then retime the film to your song.

## Rules
1. **One pixel size.** Blocks are 16x16 pixel tiles; characters, crates, lanterns and flowers sit on the same 1/16-block grid (`Figure`, `PixBox`). Never leave a flat unpainted box. Mottle each pixel in visible steps.
2. **Own designs only.** No Mojang skins, mobs, logos or game textures, and no copying of a reference creator's characters or watermark.
3. **Lyrics are objects in the world.** A `Card` wraps onto the planet (`host="A"`/`"B"`) or floats before the camera (`"cam"`). Serif pixel capitals, cream with a dark outline; one coloured key word per card. Pixels fly in left to right, lock on the sung word, and scatter when the line is over. At most three rows, at most about 9 letters a row.
4. **Timing is measured, never guessed.** Words from forced alignment on the vocal stem, hits from the instrumental stem's onsets. A word's first letter locks on the sung start (target: median under 33 ms).
5. **Everything breathes on the beat:** heart, lamps, city lights, planet rim, camera push, workers' tools, the wave. Big story events sit on strong onsets.
6. **One flowing camera.** No plain cuts. Hide each change of place inside speed (dive into the planet, climb out of the sky) with a short tinted flash.
7. **Each sung line gets one literal picture**, and there is a story: someone, something lost, the world not noticing.
8. **Safe area:** lyrics between 5 and 45 % of the height; nothing important in the bottom 20 % or beyond 4 % from the sides.

## Steps
Set up once (environment variables):

- `MVE_AUDIO_PYTHON`: a Python with torch, torchaudio, demucs, librosa and soundfile (`TORCH_HOME` moves the model cache).
- `PYTHON`: a Python with numpy, pillow and scipy (default `python`).
- `BLENDER_EXE`: the Blender executable (default `blender` on PATH).
- `WORLD_ATLAS_JSON`, `BLOCKWORLD_FONT`: inputs for `prep.py`, see its docstring.

The `.sh` scripts need Git Bash on Windows (they use `tasklist`). Run from the new project folder.

1. **Project:** make `projects/<slug>-9x16/{audio,scripts,data,out,ref}`, copy this skill's `scripts/` in, copy `cards.example.json` to `data/cards.json`, run `prep.py` (the pixel font and land maps are not shipped; it makes them), put the song at `audio/song.mp3` and convert it to `audio/song.wav`.
2. **Reference, if given:** contact sheets at 2 fps, then 8 fps around the transitions.
3. **Stems:** `$MVE_AUDIO_PYTHON -m demucs --two-stems=vocals -n htdemucs -o sep song.wav` in `audio/`. Then, from the project folder, `beats.py` finds beats and hits. To find which part of the song a reference uses: `ffmpeg -i ref/reference.mp4 -vn ref/ref.wav`, then `beats.py ref/ref.wav`.
4. **Words:** put the sung lyrics in `audio/lyrics.txt`, one line each (drop `[Verse]` tags, links and page clutter), and run `align.py`. Set `DUR`, `A0`, `A1`, `B_GUESS`, `SEMITONES` at the top of `audio.py` and run it. `A1 = None` takes one unbroken section. With a join, run once with `SEMITONES = 0`, read the printed key shift, and lift the first section to match. Then run `vocal_check.py`: its control line must be at least twice the median, or the check says nothing.
5. **Film:** edit `data/cards.json` (words, times, title and credit; `#n` is the start of aligned word n). In `film.py` edit the cut times (`CUT_G`, `CUT_S`, `HIT`, `BURST`, `GONE`, `RING`), `camera()`, `sep()`, `planets()`, `pose()` (all transforms) and `dress()` (colour, light, particles). **The cut constants do not retime the whole film.** Many story times are plain seconds inside those functions (dives, sky fades, crate drop, tears, orbit, end card, ring closing). Whenever one moves, search `film.py` for the old times and move their neighbours too. `FLASH` and `SPACE` in `grade.py` follow the same clock. The length comes from `DUR` in `audio.py`; for another length move the end card, the ring closing and the burst glow (`GK`) as well. Keep `voxel.py` as the shared engine.
6. **Look before you render:** `bash scripts/look.sh <name> 6 30 <frames> [frames]` makes a graded, time-stamped contact sheet in under a minute. Check one frame at 100 %, then a half-rate 25 % draft of every fast move.
7. **Final:** `bash scripts/final.sh <name> [samples]` in the background: it waits for other Blenders, renders two halves, grades, encodes and runs `verify.py`. About 25 minutes for 40 s on a GTX 1650. It never redraws a finished frame, so after any later change to the film use `patch.sh <name> 14 <rangesA> <rangesB>`, which redraws only those frames (or move `out/final` away and run `final.sh` again).
   **4:5 (1080x1350):** put `FMT=4x5` in front of `look.sh`, `final.sh` or `patch.sh`, and end the name with `-4x5`. It uses its own folders, so the 9:16 frames stay. Zoom and framing per scene are `Z45` and `frame45()` in `film.py`; retime them with the cuts.
8. **Check:** read what `verify.py` printed (size, length, frozen or black frames, picture change on the hits). Any large one-frame change away from a planned event is a fault: open that frame and its neighbours.

## Traps
- Lettering and alignment take English letters only: capitals A to Z and the straight apostrophe on cards; romanise Hindi, spell out numbers.
- When both motion-blur keys store a turn as a quaternion, keep them on the same side (`QP` in the render loop), or one frame spins the long way round and smears.
- Particles must shrink to nothing near the lens, or one will fill a frame.
- City lights are close to the letter colour; dim them behind a card.
- Put the last burst on the drum hit you measured, not on the quiet before it, and hold the finished end card for about a second.
- Run `nvidia-smi` and list Blender processes first. Another session may be rendering; two Blenders are the limit on a 4 GB GPU. Never stop a job you did not start.
- `prep.py` must run once before the first render: it writes the pixel font and land maps into `data/`.
- Glowing tiles above about 1.6 emission lose their pixels.
- Particles that cast shadows leave odd dark spots on characters; keep `visible_shadow` off.
- Two planets must fit the frame: half-width is 33.8 units at distance 100, so centre offset plus radius stays under 33.
- Lava needs falloff and clumps (`reach`, `lump`); one flat orange looks like cardboard.
- Motion blur uses keys on this frame and the next, with the shutter opening on the frame, so a change of place never smears.
