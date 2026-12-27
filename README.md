# Inkloud Video Engine

Turns a song and its lyrics into a lyric music video (16:9 or 9:16). The Python package and command are named `mve-v2`.

The pipeline:

1. analyses the audio (tempo, key, sections, word timings) and the lyrics
   (English, Devanagari or romanised Hindi/Urdu/Punjabi);
2. plans scenes with a creative director: Gemini, an OpenAI-compatible API, or
   a local rule-based one;
3. finds or generates a moving background per scene (stock video, AI video or
   built-in WebGL shaders) and scores each candidate;
4. renders the lyrics over them and muxes the audio with FFmpeg.

## My reels

Short animated films I made, drawn in code and posted as [**@inkloudfilms** on Instagram](https://www.instagram.com/inkloudfilms/). They show the kind of video I make; they were **not** produced by the `mve-v2` pipeline in this repository.

Each preview is a few silent seconds. Click one to download the full silent video, or watch the posted version on Instagram.

<table><tr>
<td align="center" valign="top" width="20%"><a href="samples/loser-cartoon.mp4?raw=true"><img src="samples/loser-cartoon.webp" alt="Loser" width="160"></a><br><b>Loser</b><br><sub>“Loser” by Tame Impala</sub><br><a href="https://www.instagram.com/inkloudfilms/reel/DhVcgD0p283/">Watch on Instagram</a></td>
<td align="center" valign="top" width="20%"><a href="samples/making-of.mp4?raw=true"><img src="samples/making-of.webp" alt="I type, he suffers" width="160"></a><br><b>I type, he suffers</b><br><sub>making-of clip</sub><br><a href="https://www.instagram.com/inkloudfilms/reel/DhVhpkeph4r/">Watch on Instagram</a></td>
<td align="center" valign="top" width="20%"><a href="samples/rade-rapate.mp4?raw=true"><img src="samples/rade-rapate.webp" alt="Kaaju Bhai" width="160"></a><br><b>Kaaju Bhai</b><br><sub>“Rade Rapate” by Yung DSA</sub><br><a href="https://www.instagram.com/inkloudfilms/reel/DhVx2p0pYBi/">Watch on Instagram</a></td>
<td align="center" valign="top" width="20%"><a href="samples/all-eyes.mp4?raw=true"><img src="samples/all-eyes.webp" alt="All Eyes" width="160"></a><br><b>All Eyes</b><br><sub>“All Eyez on Me” by 2Pac feat. Big Syke</sub><br><a href="https://www.instagram.com/inkloudfilms/reel/DhaImghJX2h/">Watch on Instagram</a></td>
<td align="center" valign="top" width="20%"><a href="samples/pal-pal.mp4?raw=true"><img src="samples/pal-pal.webp" alt="Pal Pal" width="160"></a><br><b>Pal Pal</b><br><sub>“Pal Pal” by Afusic &amp; AliSoomroMusic</sub><br>Not posted yet</td>
</tr></table>

The files in `samples/` are not covered by the MIT license. Songs and lyrics belong to their owners, and the audio has been removed.

## Status

Tested only on Windows 11 with Python 3.11, Node 24 and FFmpeg 9.1.

- A smoke run with a generated tone, shader backgrounds and the local director
  produced a 1920x1080 H.264/AAC video. The audio analysis step was replaced
  with fixed test data in that run.
- **Real audio analysis has not been run from this copy.** It needs the `audio`
  extra and downloads model weights on first use.
- The online providers (Gemini, OpenAI-compatible, fal, Pexels, Pixabay,
  Wikimedia, NASA) were not run against their real services.
- The clone and `npm install` steps below were not run; an existing
  lemo-opuscar checkout was used.

## Requirements

- Python 3.11+
- FFmpeg 7+ (`ffmpeg` and `ffprobe` on `PATH`)
- Node.js 20+
- [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar), a separate project
  whose render scripts drive headless Chromium. It is required for rendering and
  is not included here.
- A POSIX shell for audio muxing (Git Bash on Windows)

## Install

```sh
python -m venv .venv
.venv/Scripts/activate          # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"         # add ,audio for analysis and ,gemini for Gemini

git clone https://github.com/lemomo-ai/lemo-opuscar
cd lemo-opuscar
npm install
node node_modules/playwright-core/cli.js install chromium-headless-shell
cd ..
```

## Run

```sh
mve-v2 --audio song.mp3 --lyrics lyrics.txt --title "Song" --artist "Artist" \
  --aspect 9:16 --out out-dir
```

Lyrics are plain text, one line per phrase. Lines such as `[Chorus]` are
skipped and `|` splits a line. `--stills-only` stops after the preview stills;
`--director semantic_local` avoids calling an online director. Run `mve-v2 --help`
for all options.

With default settings the pipeline uses the network and any API keys it finds:

- stock video is searched and downloaded from Wikimedia Commons and NASA, and
  from Pexels or Pixabay if `PEXELS_API_KEY` or `PIXABAY_API_KEY` is set;
- `GEMINI_API_KEY` or `GOOGLE_API_KEY` sends the song analysis and lyrics to
  Gemini for direction, sends frames and lyrics to Gemini for scoring, and can
  request Veo video (direction and scoring also need the `gemini` extra, as does
  Veo);
- `OPENAI_API_KEY` sends the song analysis and lyrics to the OpenAI-compatible
  endpoint for direction, if Gemini is not used or fails;
- `FAL_KEY` can request fal.ai video.

These calls may be billed. Each run makes at most `max_ai_video_clips` (2) AI
video requests, rejected clips included, and stops Gemini frame scoring after
`max_gemini_calls` (4) Gemini calls. `max_ai_cost_usd` (1.50) is checked against
a rough estimate of 0.35 per video request, not against your provider's prices.

To use only the built-in shaders and call no online provider, use Python (audio
analysis may still download its model weights):

```python
from pathlib import Path
from mve_v2.config import EngineConfig
from mve_v2.pipeline import run_music_video_v2

cfg = EngineConfig(director_provider="semantic_local",
                   allow_stock_video=False, allow_ai_video=False,
                   allow_gemini_vision=False)
run_music_video_v2(Path("song.mp3"), Path("lyrics.txt").read_text("utf-8"),
                   "Song", out_dir=Path("out-dir"), cfg=cfg)
```

## Configuration

Set these as environment variables (see `.env.example`).

| Variable | Default |
| --- | --- |
| `MVE_LEMO_ROOT` | `./lemo-opuscar` |
| `MVE_WORKSPACE` (output when `--out` is omitted) | current folder |
| `MVE_CACHE_DIR` | `./mve_v2_cache` |
| `MVE_FONTS_DIR` | `./fonts` |
| `MVE_AUDIO_PYTHON` (interpreter with the `audio` packages, used if the current one lacks them) | current interpreter |
| `MVE_SH` | Git Bash if installed, else `sh` |
| `MVE_CONTACT` (email or URL sent in the User-Agent to stock sites) | not set |

Fonts are not shipped. Without them the browser uses fallback fonts and logs a
warning for each. The file names looked for are listed in
`mve_v2/renderer/bridge.py`.

## Tests

```sh
pytest -rs
```

Tests that need the renderer or a sample audio file (`MVE_TEST_AUDIO`) are
skipped when it is absent. The live download test runs only with
`MVE_LIVE_TESTS=1`.

## Licence

MIT, see `LICENSE`. Third-party code, tools, models and media are covered in
`THIRD_PARTY_NOTICES.md`. You are responsible for the rights to the song and
lyrics you use.
