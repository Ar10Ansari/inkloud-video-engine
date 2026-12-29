---
name: crayon-rain-lyrics
description: >-
  Direct and render a quiet, sad 16:9 crayon-rain lyric video from a song MP3,
  exact Devanagari Hindi lyrics, and user-supplied Google Flow images and video
  clips — rendered frame-by-frame via HTML5 Canvas + headless Chrome + FFmpeg
  with Demucs + torchaudio MMS_FA forced word alignment. Use through /inkloud when the user
  asks for a minimal crayon rain Hindi lyric video,
  or provides Google Flow clips/images for the 5-scene walk / spring / bus stand
  + Spotify player / lightning bedroom / unread WhatsApp chat edit.
---

# Crayon Rain Lyrics

Build a quiet, melancholic **16:9 (`1920×1080`, `30 fps`)** lyric video in minimal textured crayon-world aesthetics, pairing user-created **Google Flow** images and clips with code-animated rain, handwriting, perspective road text, dream bubble camera moves, a glowing Spotify-style lyric card, lightning flashes, and an unread WhatsApp chat finale.

> **Prompts first:** If the user has not generated their Google Flow images and clips yet, read [references/flow-prompts.md](references/flow-prompts.md) and give them the exact prompts first. Never invent, substitute, or AI-generate images or clips yourself.

---

> **Before `prep_media.py`:** the audio Python also needs `opencv-python`, `pillow` and `torchvision`. Installing them needs the user's yes.

> **The part and its sound:** `inkloud.py part` stores the chosen part, `scripts/part.py` cuts it into `audio/reel.wav` and `audio/reel.json`. Time the scenes by that file; the check needs both.

## Hard Constraints (Every Run)

1. **Zero placeholders:** Required user assets are:
   - Song audio (`*.mp3` / `*.wav`) + exact **Devanagari** lyrics
   - **2 Flow video clips:** `walk_clip` (Scene 1 rain walk) and `spring_clip` (Scene 2 her spring)
   - **4 Flow images:** `her_portrait` (Scene 1 bubble + Scene 5 avatar), `bus_stand` (Scene 3), `phone_closeup` (Scene 3 transition), `dark_room` (Scene 4 + Scene 5 blurred backdrop)
   - If **any** required image, clip, audio file, or lyric block is missing, stop and ask the user for that exact missing item (providing the matching prompt from [references/flow-prompts.md](references/flow-prompts.md)).
2. **Code handles all overlays & motion:** Draw crayon rain, rising dots & thought bubble, falling petals, road perspective text, Spotify-style now-playing card + word sparkles, lightning exposure curves, wall chalk glow, WhatsApp dark chat UI + voice-note playhead, ease-out transitions, and final encoding strictly in HTML5 Canvas + headless Chrome + FFmpeg.
3. **Forced alignment only:** Separate vocals with **Demucs** (`htdemucs`) and force-align every Devanagari word using **`torchaudio.pipelines.MMS_FA`** (`$INKLOUD_AUDIO_PYTHON`). Never guess, hand-estimate, or extrapolate word timestamps.
4. **Preserve original asset colours:** Extract 30 fps frames cleanly in `bt709`. Do **not** colour-grade or shift original colours anywhere except Scene 2's scripted rainy grey-blue desaturation wash at its tail.
5. **Pacing & transitions:** Keep every camera pan, push, bubble drift, and scroll calm and slow with smooth **ease-out** curves. Use **exactly one hard cut** in the entire film: Scene 3 → Scene 4 right on Scene 4's first word.
6. **Human checkpoints:**
   - Pause after Step 1 to show the **5-scene line split and word timestamps** before writing the render code.
   - Pause after building the HTML stage to render and show a **15-frame contact sheet** before running the full 30 fps render.
   - Ask before overwriting any existing rendered MP4 or project files.

---

## Step-by-Step Workflow

### Step 1 — Vocal Separation, Devanagari Forced Alignment & 5-Scene Split
> In an Inkloud reel `scripts/listen.py` does steps 1 and 2: it separates the voice and times Devanagari, Gurmukhi or English words (`audio/timing.json`, song seconds, each word as written in `w`, and `sure`). The older script below is a second opinion.

1. Run Demucs (`htdemucs`) using `$INKLOUD_AUDIO_PYTHON` to isolate `vocals.wav` and `no_vocals.wav` from the song MP3.
2. Run [scripts/align_devanagari.py](scripts/align_devanagari.py) on `vocals.wav` and the exact Devanagari lyrics file.
   - The script preserves every original Devanagari word verbatim (`original_word`), maps each word 1:1 to `torchaudio.pipelines.MMS_FA`'s 29-token Romanized alphabet at `16000 Hz`, runs Viterbi forced alignment (`torchaudio.functional.forced_align` + `merge_words`), verifies against vocal RMS energy, and writes `words.json`.
   - Spot-check any silent/low-energy gap warnings reported by the script against `vocals.wav` envelope before continuing.
3. Divide the lines cleanly across all 5 emotional scenes:
   - **Scene 1 — Rain Walk:** Opening walking lines (Line 1 sky cream crayon, Line 2 wet road perspective under walker, final word/phrase triggering the dream bubble)
   - **Scene 2 — Her Spring:** Dream/memory lines inside her spring sky
   - **Scene 3 — Bus Stand & Phone:** Waiting / solitude lines (start over shelter → end on wet road → remaining lines inside the Spotify teal lyrics card)
   - **Scene 4 — Sleepless Room:** 4 lightning-key lines (pick 4 pivotal emotional words for the 4 flashes + wall chalk glow progression)
   - **Scene 5 — Unread Chat:** Final unanswered lines sent as green single-tick messages until the last word + `2.0s` instrumental tail
4. **Present the complete 5-scene split table** (scene name, lines verbatim in Devanagari, exact aligned start–end times, and the 4 chosen lightning words for Scene 4) and wait for user approval before editing/rendering.

---

### Step 2 — Extract 30 fps Frames & Person Matte
Run [scripts/prep_media.py](scripts/prep_media.py) (requires `pillow`, `opencv-python`, and `torchvision` in that environment; install any missing helper package cleanly or ask if offline):
1. **30 fps frame extraction:** Convert `walk_clip` and `spring_clip` into numbered `1920×1080` `30 fps` frames (`frames/walk/00001.jpg`, `frames/spring/00001.jpg`) preserving untouched colour values (`-color_primaries bt709 -color_trc bt709`).
2. **Scene 1 person matte:** Generate a clean binary + feathered alpha silhouette matte for every frame of `walk_clip` (`frames/walk_mask/00001.png` using DeepLabV3 person class + temporal morphology smoothing) so Scene 1 composites the road perspective words **underneath** the walker's feet and coat.

---

### Step 3 — Build the Deterministic HTML5 Canvas Film Engine
Create a self-contained web stage (`index.html`, `render.mjs`) implementing `window.DUR`, deterministic `window.render(t)` (pure function of timestamp `t` so worker processes can render any frame independently), `window.READY = true` (after fonts and key assets preload), and real Devanagari webfont shaping (`Kalam` / `Noto Sans Devanagari` stacked with textured multi-pass crayon/chalk/graphite stroke synthesis).

Implement all 5 scenes cleanly:

- **Scene 1 — Rain Walk (`walk_clip`):**
  - Draw the 30 fps `walk_clip` frame (`Math.floor(t * 30)` clamped cleanly) full-bleed 16:9, layered under gentle diagonal hand-textured **crayon rain streaks** + sidewalk splash ticks.
  - **Line 1 (top-right clear sky):** Writes on word by word in large **cream crayon handwriting** (`#F6EBD8`, rough dry-brush multi-offset crayon texture) positioned inside the uncluttered upper-right zone.
  - **Line 2 (wet asphalt perspective):** Warp rendered text cleanly onto a trapezoidal road quad vanishing toward the street horizon and sliding horizontally/longitudinally in lockstep with the camera/ground drift (`dx`, `dz`). Composite the Scene 1 **person matte** *over* the road layer so the walker passes naturally across the words.
  - **Thought bubble (`dream` keyword):** Triggered on the dream word — three small hand-drawn crayon circles float upward above the walker's head (`ease-out`) and blossom into a soft organic crayon thought cloud framing `her_portrait` (with subtle interior parallax). Smoothly ease the virtual camera toward and into the bubble.

- **Scene 2 — Her Spring (`spring_clip`):**
  - Smoothly complete the zoom-through transition until `spring_clip` fills 1920×1080 cleanly.
  - Overlay gentle drifting pastel blossom petals in wind arcs.
  - Write each line smoothly across the open sky in warm **graphite pencil/crayon** (`#36383E`), highlighting **one pivotal word in soft rose pink** (`#DE6B8A`).
  - Near the end of Scene 2, smoothly bleed saturation toward a **rainy grey-blue** wash and transition with an ease-out cross-dissolve into Scene 3.

- **Scene 3 — Bus Stand & Spotify Now-Playing Card (`bus_stand`, `phone_closeup`):**
  - **Bus Stand:** Write the opening words of the shelter line in **chalky crayon** above the bus shelter roof, kept strictly left/clear of the glowing streetlamp cone; warp the ending words flat onto the wet foreground road in perspective.
  - **Push into Phone:** Smooth `ease-out` zoom toward the phone area → soft dissolve through `phone_closeup` → smooth reveal of a coded dark **Spotify-style Now Playing UI** featuring a rounded **teal lyrics card** (`#164E54`–`#1E6A72` vertical gradient, album art + song title + scrub bar advancing continuously).
  - Inside the teal card: previous/upcoming lines sit dimmed; the active line **fills word by word in luminous white** with a subtle glow and **4–8 tiny lifting golden-white sparkles** floating off each newly sung word as the card glides smoothly upward (`ease-out`) line by line.

- **Scene 4 — Sleepless Room (`dark_room`) — THE ONLY HARD CUT:**
  - **Hard cut** directly on the exact timestamp frame of Scene 4's first word (zero crossfade frames).
  - Render `dark_room` deeply darkened (`~18–24%` ambient brightness, keeping shadows intact).
  - On the **4 chosen key words**, fire realistic sharp-attack, stepped-flicker, exponential-decay **lightning flashes** bringing `dark_room` cleanly back to `100%` original brightness before dimming back into shadow.
  - Scratch Scene 4 lyrics onto the empty bedroom wall in natural **wall chalk handwriting** word by word; each word carries a **soft blue-white ambient glow** (`#CFE8FF`) whose blur/bloom step brightens cumulatively with each successive lightning strike (`flash 1 -> 2 -> 3 -> 4`).

- **Scene 5 — Unread WhatsApp Chat (`dark_room` blurred + UI overlay):**
  - Smooth ease-out dissolve onto a centered **WhatsApp-style dark chat phone** (`#0B141A` chat wallpaper with subtle doodle pattern) hovering over Gaussian-blurred `dark_room` (`blur(18px)` dimmed).
  - Top bar: her circular `her_portrait` DP, her name, and **`last seen on <old date>`** subtitle.
  - Pin/show her old received **voice-note bubble** near the top of the thread (`#202C33`), actively playing through Scene 5 with an animating blue-teal waveform scrubber moving steadily forward.
  - As he sings each phrase, render his lines as outgoing **WhatsApp dark-green bubbles** (`#005C4B`) filling **word by word** inside the active bubble, each stamped at the bottom-right with a **single grey tick (`✓`)** (unread).
  - Exactly on the **last sung word**, freeze the voice note playhead, dim the phone and background gently across **2.0 seconds of instrumental tail**, and finish with a clean fade to pure black.

---

### Step 4 — Contact Sheet Checkpoint & Dual MP4 Render
> **Films need the user's yes, one yes for each film:** the draft, every test clip, the full render, and a small copy for WhatsApp. A yes to a contact sheet or a storyboard is not a yes to a film. Without the words of that yes in your brief, make stills only.

1. Capture 15–18 evenly distributed verification frames covering every scene beat, road-occluded walker feet, dream bubble, petals, bus stand + Spotify card, lightning peak, and unread WhatsApp finale, stitch them into `contact_sheet.jpg`, and **display it to the user for approval**. Then ask separately for the render.
2. Check if target output MP4s already exist; **ask before overwriting**.
3. Drive headless Chrome/Playwright via parallel workers (like `render.mjs`) at `1920×1080`, `30 fps`, encoding with FFmpeg:
   - **Master MP4 (`<project>-master.mp4`):** `libx264 -crf 15 -pix_fmt yuv420p -colorspace bt709`, muxed with original song audio, lowered only as far as needed for a peak of -1 dB (`-c:a aac -b:a 256k`, `-movflags +faststart`).
   - **WhatsApp Copy (`<project>-whatsapp.mp4`):** Scaled cleanly to `1280×720` (`-crf 23 -maxrate 1600k -bufsize 3200k` or sized safely under 16 MB with `-c:a aac -b:a 128k -movflags +faststart`).
4. Verify both MP4s with `ffprobe` (`1920x1080` and `1280x720`, `30 fps`, exact duration = audio + 2.0s tail) and report both file paths.
