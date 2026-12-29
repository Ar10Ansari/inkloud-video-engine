# Lemo-Opuscar looks inside Inkloud

99 styles, rendered in the browser: 26 are real 3D scenes, 73 are drawn flat (`kind` in `inkloud/brain/styles.json`; list in `inkloud/STYLES.md`). The library is third-party and not part of this repository: get it from https://github.com/lemomo-ai/lemo-opuscar, read its licence (its guides are CC BY-NC 4.0), and put it in `lemo-opuscar\` in the project root. Skip the setup step of the `/lemo-opuscar` skill: it would fetch a second copy.

1. Pick a style in `lemo-opuscar/styles/README.md`; read its `STYLE.md`. Styles marked ✦ need pictures from an image generator, which we do not have. `text-flash-cuts` is one.
2. Follow `lemo-opuscar/AGENTS.md`, `DIRECTOR.md` and `TECHNIQUE.md` for the craft. Where they differ from the stages in the `/inkloud` skill, the skill wins. The film's page goes in `projects/<slug>/film/`.
3. `inkloud.py part` stores the part the user chose; `scripts/part.py` cuts it into `audio/reel.wav` and `audio/reel.json` (word times, beats and hits in reel seconds). Use both: the check measures the sound against `reel.wav`.
4. Films need the user's yes, one yes for each film; stills do not. Draft: `node core/render/video.mjs` at half size with 4 workers; full size with 2 (see `core/README.md` for the flags). Run it inside `lemo-opuscar`, with the film's full path.
5. The renderer writes full-range colour. Convert to yuv420p, BT.709, limited range.

