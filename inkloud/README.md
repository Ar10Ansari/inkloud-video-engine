# Inkloud: one engine

In Claude Code, open this project and type `/inkloud` with a song and its lyrics.

| Part | What it is |
|---|---|
| `inkloud.py` | the program: stages, look choice, checks, memory. `python inkloud/inkloud.py -h` lists the commands |
| `studio.py` | taste, storyboard, openings, shelf, score, results, phone preview, covers, dashboard |
| `check.py` | measures a finished video |
| `HOUSE.md` | rules every agent reads first |
| `shelf\` | characters, props, lights, moves and camera paths shared between reels |
| `tests\` | tests of the program and the video checker |
| `dashboard.html` | made by `inkloud.py dash`, not stored in the repository |
| `tools\` | shared tools copied into each new reel: listening, beats, picture sheets, fault finder |
| `looks\` | Block world, Paper theatre, Crayon rain, Red silhouette, and the guide to the 99 Lemo-Opuscar styles (the library is third-party, not included) |
| `brain\` | the memory: `lessons.json`, `runs.json`, `looks.json`, `styles.json` (every style and the songs it suits), `trends.json`, `taste.json`; older copies go to `backup\`; the repository starts it without reels |
| `..\.claude\agents\ink-*.md` | the twelve agents: matcher, listener, stylist, director, choreographer, camera, builder, critic, finisher, learner, scout (new styles), manager (Instagram) |

**Stages:** listen, look, plan, board, draft, review, render, finish, check, send, learn. Each needs proof before the next one opens.

**What "learns" means.** After each reel the learner writes down what held, what failed and what was new. The next reel's agents read the strongest lessons first, and look suggestions and time estimates use past reels. It does not train an AI model, and it only learns when a reel is made through these stages.

**Add a look:** make `looks\<name>\GUIDE.md`, add an entry to `brain\looks.json` (the one file you may edit by hand; `proven` stays false until a reel is made), then `inkloud.py addstyle <name>/classic ..`, or nobody can choose it.

`looks\block-world\workshop` holds 28 more styles that nobody has rendered yet.

Every style, sorted into 3D and 2D: [`STYLES.md`](STYLES.md).
