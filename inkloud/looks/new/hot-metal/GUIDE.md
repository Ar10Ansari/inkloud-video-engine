# Hot metal

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** A dark night foundry casts the song: glowing metal runs into letter moulds, a press slams down on the beat, and each line comes out as heavy chrome type that still smokes.

**Built on:** paper-theatre. Reuse the sound tools, `r.py`, `setup()`, the letter outlines, `grade.py`, `encode.py`. New: machine, metal, words. The book is not used.

## Look
- **World:** one long line of machines in black sand: ladle, channel, moulds, press, cooling rail. No people, only a pair of thick gloves at the start and the end.
- **Materials:** hot metal is a glow that cools by age: 0 s white-yellow (255,226,150) at strength 12, 0.4 s orange (255,120,30) at 5, 1.2 s dark red (120,16,8) at 1, 2 s chrome. Chrome: metallic 1, roughness 0.08, small dents (bump 0.03). Iron: roughness 0.55, soot in the corners. Sand: roughness 1, grain bump.
- **Light:** chrome shows the room, so build the room: one white strip 1 x 8 units above, one black wall beside it for the hard line in the metal, one weak blue strip behind (20 %). The hot metal is the only warm light.
- **Camera:** 35 mm, low, 0.5 to 1.5 units above the rail, sliding along the line 2 to 5 units a second. On a press hit it stops for 3 frames, shakes 0.06 units, and goes on. Close shots at 85 mm for the pour.
- **Movement:** machines on ones, with weight: the press lifts slowly for one beat, falls in 4 frames, lands on the beat, bounces 0.05 once. 40 to 80 sparks a hit, gone in 0.5 s. Not every beat: bar starts and strong hits only.

## Lettering
Wide heavy capitals, 1.8 to 2.6 units high, 0.7 deep, edge rounded 0.05, font checked for its licence. Metal fills each letter from the bottom and reaches the top on the word's sung start; for fast words the whole row fills like a wave. The press stamps the end of the line. Chrome type faces the white strip, with black sand behind it. Three rows, 10 letters a row. Every sung word is shown, stars inside harsh words.

## Songs
Rap, aggressive, epic, dark, electronic. 80 to 150 beats a minute with strong drums.

## Build: Blender 5.3, 4 GB card, Cycles
1. Machine parts: plain boxes and cylinders with rounded edges, one mesh per machine, repeated as instances. Under 1 million triangles.
2. No liquid simulation. The stream is a tapered curve with moving noise. In each mould the metal is the letter shape cut off at a rising height, with a small ripple on top.
3. Cooling is one material with the time since the word as input.
4. Light from the glow: one area lamp per row of letters follows the glow strength. Do not rely on the glowing mesh alone; it is noisy.
5. Sparks: short stretched drops placed by a formula from the hit time, so frames can be made in any order.
6. Smoke: 6 to 10 soft cards. No volume. Glossy bounces 3.

**Render time (guess):** 12 to 30 s a frame against 10 to 27 s measured for paper-theatre. A 30 s reel is 900 frames, so about 3 to 7.5 hours.

## Hard parts
- Chrome letters can vanish into their own reflections. Test one word as a still, at 270 pixels wide, first.
- Small bright reflections can sparkle from frame to frame: do not go under roughness 0.08.
- Glow and sparks must not flash the whole picture more than 3 times a second.
- Fast rap needs row fills; one mould per word will be too slow to read.

## Sources: what we took
- https://memorabl.es/inspiration/chrome-and-liquid-metal (newest entry 2026-12-28): chrome shows its room, a bright panel beside a dark one, wide heavy letters.
- https://elements.envato.com/learn/3d-design-trends (2026-11-16): chrome, and letters that behave like a material.
- https://www.stashmedia.tv/charm-of-chairs-frame-takes-a-seat-or-two-with-hay/ (2026-06-16): movement with intent and resistance, held frames before a cut.
- Known already: metal poured into letters has been used for a big series title. Ours must differ in the press, the beat and the singer.
- Ours: the foundry as the singer, filling timed to the word, cooling from fire to chrome.
