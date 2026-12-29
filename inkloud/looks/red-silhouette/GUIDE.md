---
name: red-silhouette-lyrics
description: >-
  Direct and render a still, cinematic 16:9 (1920x1080, 24 fps) lyric video in
  code in a minimal style: flat orange-red (#E0462E) original
  silhouettes of a guitarist and a standing man on a charcoal-green (#1F2622)
  old-film background, hard cuts on the beat across wide, medium, profile,
  close, guitar-neck ECU, and empty framings, one small centered EB Garamond
  (~54 px) off-white lyric phrase cutting cleanly without animation, and rare
  sweeping dry-brush paint strokes on strong beats. Use through /inkloud when the user
  asks for this look and provides a song MP3, |-split lyrics, and song title
  for a minimalist red-silhouette lyric video.
---

# Red Silhouette Lyrics

Produce a stark, still, cinematic **16:9 (`1920×1080`, `24 fps`)** lyric video rendered 100% in deterministic HTML5 Canvas + headless Chrome + FFmpeg — zero stock footage, zero image generators, zero camera moves, and zero fades between shots.

---

## Hard Rules (Every Run)

1. **Draw everything in code:** Render background grain, dust specks, vertical film scratches, original silhouettes, guitar strings, centered typography, and sweeping dry-brush strokes inside an HTML5 Canvas driven frame-by-frame by `window.render(t)` in headless Chrome. Never use stock video, traced references, or image generators.
2. **Exact colour & flatness discipline:**
   - **Background:** Flat charcoal green **`#1F2622`** with only a faint soft central glow, old-film dust specks, thin vertical scratches flickering for 1–2 frames, and fine film grain over everything.
   - **Figures:** Flat orange-red **`#E0462E`** with subtle paper-tooth grain and a slightly darker guitar body (`#B8331F`). **No gradients on the figures** and **no other background colours** (aside from off-white lyrics and rare dry-brush strokes).
   - **Separation:** Draw two ORIGINAL figures (a guitarist playing and a man standing still) that stand clearly apart and **never touch**.
3. **Forced alignment + beat tracking:** Separate vocals with **Demucs** (`htdemucs`), force-align every word verbatim on `vocals.wav` using **`torchaudio.pipelines.MMS_FA`**, and detect song beats with **`librosa`**. Never guess timings.
4. **Hard cuts on the beat, zero camera moves, zero lyric animation:**
   - Cut exclusively on musical beats — no crossfades, pans, zooms, or camera shake.
   - Show **one short phrase at a time**, cutting cleanly ON at the start of its sung phrase and cutting OFF at its end with **no fade or motion**.
5. **User checkpoints:**
   - Present the **Shot Table** (`phrase | time | shot | brush stroke`) right after Step 1 before building scenes.
   - Show a **contact sheet of stills** across shots, empty frames, and brush strokes before rendering all `24 fps` frames.
   - **Ask before overwriting** any existing project files or rendered MP4s.

---

## Workflow

This look ships only the alignment and beat script; the agent writes the Canvas stage and renderer for each project.

### Step 1 — Vocal Separation, Alignment, Beats & Shot Table
1. Isolate `vocals.wav` and `no_vocals.wav` from the user's MP3 (40–60 s cut or full clip) via:
   `demucs --two-stems=vocals -n htdemucs`
2. Strip non-sung structural tags (`[Verse]`, `[Chorus]`, etc.) while keeping the lyrics **exact as written**. Split strictly at user **`|`** marks into short phrases (one phrase displayed at a time; if `|` marks are omitted, split gently on clauses and confirm).
3. Run `scripts/align_and_beats.py` (`torchaudio.pipelines.MMS_FA` on `vocals.wav` resampled to `16 kHz` + `librosa.beat.beat_track` & onset strengths).
4. Map every phrase and instrumental beat span onto the curated 6-framing vocabulary, snapping shot transitions to `librosa` beats:
   - **`both-wide`** — Both silhouettes in wide landscape composition, standing well apart (`guitarist` left-third, `standing man` right-third)
   - **`guitarist-med`** — Medium waist-up framing of the guitarist strumming/fretting
   - **`man-profile-med`** — Medium profile framing of the standing man in stillness
   - **`guitarist-close`** — Close portrait-shoulder framing of guitarist & headstock
   - **`guitar-neck-ecu`** — Very close tight detail across guitar neck, frets, fingers, and strings
   - **`empty`** — Completely empty charcoal-green frame (centered lyric phrase alone on `#1F2622` grain/dust/scratches) so figures feel like they come and go
5. Reserve **dry-brush paint strokes** (`green`, `pink`, or `red`) for only a few (~2–4) strong beats so each sweep feels like a rare visual event.
6. Output the **Shot Table** (`Phrase | Time | Shot | Brush Stroke`) to the user for confirmation.

### Step 2 — Deterministic `1920×1080 @ 24 fps` Canvas Renderer
Build an HTML5 Canvas page exposing `window.DUR` and deterministic `window.render(t)` (`frameIdx = Math.floor(t * 24)`):
- **Old-Film Base (`1920×1080`):** Charcoal green `#1F2622`, faint radial center lift (`rgba(44, 54, 48, 0.25)`), seeded dust specks per frame, 1–2 frame thin vertical film scratches, and fine monochrome grain across canvas + figures.
- **Original Silhouettes (Geometry + Paper Texture):**
  - Clean flat vector silhouettes filled with `#E0462E` (`#B8331F` guitar body, `#1F2622` negative string/soundhole cutouts where close) textured only with subtle neutral paper grain — strictly zero colour gradients.
  - Lock each shot's framing (`both-wide`, `guitarist-med`, `man-profile-med`, `guitarist-close`, `guitar-neck-ecu`) between beat cuts.
- **Centered Typography (`EB Garamond`, ~54 px, off-white `#F2EFE9`):**
  - Always centered horizontally and vertically at **`(960, 540)`**, even directly over silhouettes. Keep legibility clean without breaking silhouette flatness.
  - Cuts cleanly ON at phrase start and OFF at phrase end — zero fade, scale, or slide animation.
- **Rare Sweeping Dry-Brush Light Strokes:**
  - Drawn dynamically along a curved trajectory on selected strong beats (~0.25–0.38 s sweep) with layered split-bristle streaks in muted emerald green (`#4EA876`), dusky rose-pink (`#E47B97`), or crimson-red (`#E0462E`), clearing cleanly after completion.
- **Ending:**
  - Place the **final phrase alone** over empty charcoal green (`empty`), hard-cut to a **final holding silhouette** after the last word ends, and fade the audio smoothly out over the final **`0.50 s`**.

### Step 3 — Contact Sheet & Dual MP4 Render
> **Films need the user's yes, one yes for each film:** the draft, every test clip, the full render, and a small copy for WhatsApp. A yes to a contact sheet or a storyboard is not a yes to a film. Without the words of that yes in your brief, make stills only.

> The part and its sound: `inkloud.py part` stores the chosen part, `scripts/part.py` cuts it into `audio/reel.wav` and `audio/reel.json` (`"fade": 0.5` in `cut.json`). Use that file; the check needs it.

1. Render sample keyframes covering every shot framing, empty phrase, brush-stroke sweep, and ending hold into a single **`contact_sheet.jpg`**, inspect every panel visually, and **show the contact sheet to the user**. Then ask separately for the render.
2. Check if target folder/MP4 files already exist and **ask before overwriting**.
3. Render every frame of `1920×1080` at **`24 fps`** in headless Chrome (`playwright` / Chromium) and encode via FFmpeg:
   - **Master MP4 (`<song-slug>-master.mp4`):** `1920×1080`, `24 fps`, `libx264 -crf 15 -pix_fmt yuv420p -colorspace bt709`, paired with **original song audio, lowered only as far as needed for a peak of -1 dB** (with a smooth `0.50 s` audio fade-out at the end), `-c:a aac -b:a 256k -movflags +faststart`.
   - **WhatsApp / 720p Copy (`<song-slug>-whatsapp.mp4`):** `1280×720` (`720p`), `24 fps`, `-c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart`, rate-controlled cleanly **under 20 MB**.
4. Verify resolution, fps, duration, file sizes, and `blackdetect` via `ffprobe`/`ffmpeg` before delivering final paths.
