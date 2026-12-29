# Inkloud Video Engine

Makes lyric music videos (9:16, 4:5 or 16:9) from a song and its lyrics. It is
built to be driven by [Claude Code](https://claude.com/claude-code): a
command-line program keeps the order of work, the checks and a memory of what
worked, a skill runs the job, and twelve agents do the parts. You supply the
song, and you say yes before any video is made.

It is not a one-command renderer. A reel is directed, built and checked in
stages, and several looks expect the agent to write or retime scene code for
each song.

## Layout

| Path | Contents |
| --- | --- |
| `inkloud/inkloud.py` | Stages, look choice, approvals and memory |
| `inkloud/studio.py` | Storyboard sheets, openings, shared parts, scores, results, dashboard |
| `inkloud/check.py` | Measures a finished video (size, black or frozen frames, flashing, loudness, sound sync) |
| `inkloud/tools/` | Word timing, beats, contact sheets and fault finding; copied into each reel |
| `inkloud/looks/` | The looks and their guides |
| `inkloud/shelf/` | Characters, props, lights, moves and camera paths to reuse |
| `inkloud/brain/` | Memory: lessons, styles and looks |
| `inkloud/tests/` | Tests of the program and of the video checker |
| `.claude/` | The `/inkloud` skill and its agents |
| `tools/blender/` | Launcher for a local Blender MCP server |

[`inkloud/README.md`](inkloud/README.md) describes the engine,
[`inkloud/STYLES.md`](inkloud/STYLES.md) lists the styles.

## Looks

| Look | What it makes | What ships |
| --- | --- | --- |
| Block world | 9:16 or 4:5 block-world film in Blender EEVEE | Engine and one 40 s choreography to retime |
| Paper theatre | 4:5 pop-up book in Blender Cycles | Engine, prop drawings and a sample shot |
| Crayon rain | 16:9 crayon-rain Devanagari video from your own images and clips | Alignment and media-prep scripts; the agent writes the renderer |
| Red silhouette | 16:9 still red figures, cuts on the beat | Alignment and beat script; the agent writes the renderer |
| Lemo-Opuscar | 99 browser-drawn styles | A guide only; the library is third-party and not included |

Not finished:

- The 28 extra Block world styles in `inkloud/looks/block-world/workshop` have
  never been rendered or seen.
- The styles under `inkloud/looks/new/` are written guides without code.

## Requirements

- Python 3.11+ with `numpy`, Pillow and `scipy`
- FFmpeg (`ffmpeg` and `ffprobe` on `PATH`)
- For word timing and beats: `torch`, `torchaudio`, `demucs`, `librosa`,
  `soundfile` (and `numba`). They can live in a separate environment, which then
  needs `numpy`, `scipy` and Pillow too.
- Blender for Block world and Paper theatre
- Git Bash (or another POSIX shell) for the Block world shell scripts

The program was written on Windows. Contact sheets use Windows fonts and fall
back to Pillow's default font elsewhere.

## Install

```sh
python -m venv .venv
.venv/Scripts/activate          # Linux/macOS: source .venv/bin/activate
pip install -e .                # add ".[audio]" for word timing and beats
```

Then set what differs from the defaults (see `.env.example`):

| Variable | Used for | Default |
| --- | --- | --- |
| `INKLOUD_AUDIO_PYTHON` | Python with the audio packages | `python` |
| `BLENDER_EXE` | Blender | `blender` on `PATH` |
| `PYTHON` | Python the Block world shell scripts use (`numpy`, Pillow, `scipy`) | `python` |
| `INKLOUD_ROOT` | folder that holds `projects/` | the repository root |
| `INKLOUD_BRAIN` | memory folder | `inkloud/brain` |
| `INKLOUD_HANDLE` | name drawn on the phone preview | `yourpage` |
| `PAPER_FONT` | letter font of Paper theatre | `palab.ttf` (Palatino Linotype) |
| `BLOCKWORLD_FONT` | font for the Block world pixel letters | `georgiab.ttf` (Georgia Bold) |
| `WORLD_ATLAS_JSON` | path to `countries-110m.json`, for `prep.py` | not set |

The program does not load `.env` files.

Block world needs its pixel font and land maps once. Get `countries-110m.json`
from [world-atlas](https://github.com/topojson/world-atlas), then:

```sh
WORLD_ATLAS_JSON=/path/to/countries-110m.json python inkloud/looks/block-world/scripts/prep.py
```

## Use

In Claude Code, open the repository and type `/inkloud` with a song and its
lyrics. The program can also be run by hand:

```sh
python inkloud/inkloud.py -h                 # all commands
python inkloud/inkloud.py status
python inkloud/inkloud.py styles --mood romantic --kind 3d
python inkloud/inkloud.py new my-reel --song song.mp3 --format 9x16
```

The stages are listen, look, plan, board, draft, review, render, finish, check,
send and learn. Each needs proof before the next one opens.

**Your memory is stored in tracked files.** Making reels writes song names,
choices and results into `inkloud/brain/`, and shared parts into
`inkloud/shelf/`. Do not commit those changes to a public fork unless you mean
to publish them. Reels themselves go to `projects/`, which git ignores.

## Tests

```sh
python inkloud/tests/test_engine.py
python inkloud/tests/test_check.py
```

Both use made-up sound and short films in a temporary folder.

## What has been run from this copy

On Windows 11 with Python 3.14 and FFmpeg 9.1:

- `test_engine.py`: 173 of 173 checks passed.
- `test_check.py`: all 13 planted-fault cases passed.

Not run from this copy: word timing and beat analysis (they download model
weights on first use), any full Blender render, the browser-drawn looks and the
Blender MCP launcher.

## Blender MCP

`tools/blender/start-blender-mcp.ps1` opens Blender with the MCP server on
port 9876. It needs the `blender_mcp` add-on installed in Blender (not shipped
here) and `uv` for `uvx`. Set `BLENDER_EXE` or put `blender` on `PATH`, then
copy `.mcp.json.example` to `.mcp.json`. The launcher also turns on the
add-on's Poly Haven downloads.

## Licence

MIT, see `LICENSE`. Third-party tools, models, data and fonts are covered in
`THIRD_PARTY_NOTICES.md`. You are responsible for the rights to the song and
lyrics you use.
