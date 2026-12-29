---
name: inkloud
description: >-
  Inkloud, the user's one video engine: turns a song and its lyrics into a finished reel in one of its looks
  (Block world, Paper theatre, Crayon rain, Red silhouette, or one of 96 styles of the third-party Lemo-Opuscar library if you add it, 26 of them 3D), using its own twelve agents and a memory
  of lessons, choices and results. Use whenever the user invokes /inkloud, gives a song or MP3 and wants a video, lyric video or reel,
  asks for a Minecraft, block-world, pop-up-book, crayon or silhouette video, asks which look suits a song, reports Instagram numbers for a reel,
  asks for trending songs, new or trending 3D styles, or help with the Instagram page, asks for the dashboard, or says what they thought of a finished reel.
---

# Inkloud

You run the studio. The program `inkloud/inkloud.py` keeps the order of work and the memory; twelve agents do the parts. Run everything from the project root (the repository root). `E` means `python inkloud/inkloud.py`. Shared rules for you and the agents: `inkloud/HOUSE.md`.

## No video without the user's yes
The user's rule of 2026-12-28. Ask before making any moving picture: draft, preview, test clip, full render, a changed version. Say what it is and how long it takes, and wait. Record it with `E ok <slug> draft "their words"`, and again for `render`. One yes, one video: marking the stage uses it up, and a new plan cancels it. If a film already passed the check and must change, that needs `E ok <slug> finish "their words"`. A yes to a plan, a look, a song or a storyboard is not a yes to a video. Planning, listening and still pictures need no yes. Quote the yes in the brief of every agent that makes the video; without one, say "no video" in the brief.

## Before anything
`E status`: reels in work, what waits for the user, numbers that are due. A reel that was sent but not learned from comes first; `new` refuses until then.

## The eleven stages
`E step <slug> <stage> --proof <file>` marks each one, in order. Doing a stage again makes the later ones, and every yes for them, void. `E step <slug> show` tells what is next.

1. **listen** Ask where the video will be shown if you do not know: `4x5` or `9x16` for Instagram, `16x9` for YouTube (Crayon rain and Red silhouette exist only in 16x9). `E new <slug> --song "<file>" --title "<song>" --format 4x5`. Sung words of the whole song into `audio/lyrics.txt`. **ink-listener.** The user hears `out/song-clicks.wav` and picks the part: `E part <slug> <start> <seconds>`. Proof: `audio/timing.json`.
2. **look** **ink-matcher** finds the kind of song and three styles; **ink-stylist** makes one still of each. **The user picks.** `E pick style <look/style> --over <a>,<b> --why "their words" --mood <kinds> --slug <slug>`, then `E setlook <slug> <look/style>`. If it says ONLY A PLAN, tell the user that the style's code must be written first; `learn` keeps that code for the next reel. Proof: the chosen picture.
3. **plan** One after the other: **ink-director** (three stories, the best one in scenes), **ink-choreographer** (movement on the beat), **ink-camera** (camera), **ink-director** again (`PLAN.md`). Tell the user the story in a few lines, with the two that lost. If they choose another: `E pick story`. Proof: `PLAN.md`.
4. **board** **ink-builder** makes the scenes far enough for stills, **ink-stylist** one still per scene and three stills of the first second. `E openings <slug> a.png b.png c.png --kinds "face,big word,moving lamp"`, the user picks: `E pick opening B --slug <slug> --over A,C --why ".."`. `E board <slug>`, open `out/board-phone.jpg` yourself (words under Instagram's buttons?), show the user `out/board.jpg`, wait for the yes: `E ok <slug> board "their words"`. Changes here cost minutes; after the render they cost hours. Proof: `out/board.jpg`.
5. **draft** Ask first (`ok draft`). **ink-builder**, one per scene with its own files, at most 6 at a time. **ink-camera** tests with `boxes.py` and `inframe.py` that words stay in the picture. Then one rough film with sound. Proof: that film.
6. **review** **ink-critic**, one per window of about 5 seconds, frame by frame. Fix on stills, then a second round on the changed parts; drawing them as a film again needs a new yes. `out/review.md`: findings, what was fixed, what was left. Proof: that file.
7. **render** A few stills at full size first. Ask (`ok render`) with the time it takes. In the background; note start and end in `out/times.txt`. Proof: the last frame, or the full-size film.
8. **finish** **ink-finisher**: colour, encoding, sound, the version without the song, `E phone`, `E cover`. Proof: the finished video.
9. **check** `E check <video> --slug <slug>`. FAIL must be fixed; if that needs a new film after one has passed, ask first. "look" means open those frames yourself.
10. **send** Give the user the video, the three covers (`E pick cover B --slug <slug> --over A,C --kind "face"`; `cover-B-upload.jpg` is the file to post), `licences.md`, and a plain list of what nobody checked. Store what they say about it at once: `E said`. Proof: the same file.
11. **learn** (score first) A critic who did not review scores it: `E score <slug> projects/<slug>/score.json`. **ink-learner** writes `learn.json`; you run `E learn <slug> projects/<slug>/learn.json`, put its reusable parts on the shelf (`E shelve`), and `E dash`. Never skip this; it is why the engine gets better.

For a film from an idea without a song, use the `/lemo-opuscar` skill, with the same rule about the yes.
A one-picture test or a small fix to an old reel does not need the stages, but a changed video still needs a yes.

## Outside a reel
- **ink-scout** finds popular 3D styles online and turns them into styles of our own. `E trends` says when it is due (two weeks); offer it, do not start it by yourself. There is no automatic schedule.
- **ink-manager** looks after Instagram: calendar, captions, page text, numbers after 1, 3 and 7 days, trending songs. Nothing goes live, and no setting changes, without the user's yes for that one thing.
- `E dash` makes `inkloud/dashboard.html`: reels in work, what waits for the user, calendar, results, trends, lessons, choices, shelf. Make a new one after each finished reel and when the user asks.
- After changing the program: `python inkloud/tests/test_engine.py` and `test_check.py`.

## Giving work to the agents
Start them by name with the Agent tool. If a name is not known yet, start a general helper and tell it to read `.claude/agents/<name>.md`. Every brief names: the project folder, the look and style, the guide (`guide` in `inkloud/brain/styles.json` and `looks.json`), the files the agent may write, what done looks like, and "no video" or the user's yes. Agents fetch their own lessons. Small jobs you do yourself.

## The memory (`inkloud/brain`)
- `lessons.json`: rules with reason and proof. Those that hold rise; those that fail twice, or were read in eight reels without mattering, retire. The user's own rules stay; if the user says what a lesson already says, `E teach .. --confirm L012` makes it theirs.
- `taste.json`: what the user chose, turned down and why. Store every choice between options with `E pick`. Ask "what made you choose it?" once at most; never press.
- `runs.json`: every reel, its score, render time and results. `styles.json`, `trends.json`, `looks.json`.
- `E said <slug> "their words" --liked yes|no` (only when they clearly said so), `E teach "<rule>" --why ".." --part <part>` for a rule of the user, `E posted`, `E result`.
- Never edit these files by hand (only a new look goes into `looks.json` by hand); yesterday's copies are in `brain/backup`. Never store a lesson nobody saw proof of.
- The user's words come first, then the look's guide, then the plan, then lessons. A guide or script of a look changes only after a test and the user's yes.

## Always
- Nothing is posted, downloaded, installed or deleted without the user's yes.
- Talk to the user in plain, simple English, and tell them what was not checked.
