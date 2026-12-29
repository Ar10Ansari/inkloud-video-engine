# Sugar coil

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** Straight down into a sweet-maker's wide iron pan at dusk: a thin stream of batter writes each line in orange coils, syrup makes them shine, and a pinch of pistachio lands on the beat.

**Built on:** paper-theatre, for its tools only: the sound tools, the queue `r.py`, the frame loop of `film.py`, the outline tracing of `letters.py`, `grade.py`, `encode.py`. No book, no fold. Replace `setup()` by an EEVEE one (`BLENDER_EEVEE`, as in block-world's `film.py`) and write our own words class. Time estimates the engine gives for paper-theatre are for Cycles and do not fit here.

## Look
- **World:** one tabletop and nothing else. 1 unit = 4 cm. A black iron pan, radius 5.2 (42 cm across), on a worn stone counter; around it a brass syrup bowl, a cloth, a tray of finished sweets, a heap of marigold petals. A hand is never shown, only the tip of the piping cloth and a flat brass skimmer.
- **Materials:** fried batter: orange (232,120,18), deeper (170,62,8) where coils touch, roughness 0.25, small bubbles as bump, a clear coat for the syrup. Oil: near black-gold, roughness 0.05, slow ripples. Iron: roughness 0.6. Silver leaf: metallic 1, crumpled. Pistachio green is the only cold colour.
- **Light:** one bare bulb at the upper left, 2700 K, size 0.4, for a small sharp shine on every coil; a big soft window at the lower right, 6000 K, at 1/6. Below the pan a weak red-orange glow that swells with the bass. The glow in the coils is painted: thin parts lighter, joints darker.
- **Camera:** hung above the pan, looking straight down, 50 mm (sensor 24 mm high), 29 units away: the whole pan just fits (picture 11.1 wide). It does not travel. **The pan turns instead**, like a record: at most 6 degrees of sway while a line is read, then 120 degrees in half a bar to a clean part of the oil. In breaks without words two close shots: 100 mm, 20 degrees above the counter, syrup running off a coil.
- **Movement:** liquid and quick. New coils puff up by 12 % in 6 frames and sink back to 100 %. Bubbles gather round fresh batter and follow the energy of the song. On strong hits crumbs or petals drop, 20 to 40 pieces.

## Lettering
Letters are one line of batter, radius 0.07, drawn as a hand would pipe them, with a small curl at the start and end; a 1.0-high letter is about 97 pixels and the batter line 14. We draw our own single-line alphabet (26 letters, 8 to 20 points each); a normal font has outlines, not strokes, and cannot be used. Three rows of 8 letters: 8 x 1.0 x 1.1 = 8.8 units, 79 % of the picture, rows 1.35 apart; the corner of the block is 4.8 from the middle, inside the pan. The stream ends the word on its sung start; for quick lines all letters of a word are piped at once by several streams. At the end of the line the skimmer sweeps through and the letters slide off as whole pieces.
Hindi and Punjabi: Latin letters work with the tools we have (`align.py` already reads Hindi and Punjabi script and writes it in Latin). For Devanagari or Gurmukhi on screen the letters join and change places, `letters.py` goes letter by letter, and our Python picture library has no script shaping (checked: raqm is missing). So whole words must first be drawn by a program that shapes them, for example a browser, and traced as one outline. Test that before promising it.
For this style a traced outline is not enough: Hindi or Punjabi script needs its own drawn strokes for every word used. Plan on Latin letters.

## Songs
Party, funny, romantic, story: wedding and festival songs, teasing love songs, light Hindi and Punjabi pop, songs with food or sweetness in the words, 90 to 125 beats a minute. Not for grief, anger or devotion.

## First second
Black oil, the bulb's reflection in it. At frame 2 the stream touches, and the first word is there in 10 frames, bubbles racing round it.

## Build: Blender 5.3, 4 GB card, EEVEE
1. Letters: curves with a round bevel; the end factor of each stroke follows the word time. Turn finished words into meshes once, if the bevel is slow. About 250,000 triangles a line.
2. Where strokes cross, raise one by 0.05, as real batter lies.
3. Batter material: plain surface plus clear coat. Colour by facing angle and by a noise value; no subsurface light, no real see-through.
4. Oil: a flat disc with a moving bump picture; the bulb and the window are seen in it through one reflection probe for the pan, baked once. EEVEE raytracing off at first; try it in one still.
5. Bubbles: 1,500 half balls as instances round the outline of new letters, size from a formula of age. No simulation.
6. Crumbs: falling path and resting place worked out beforehand; they rest on the oil or on a letter.
7. Steam: 4 soft cards at the edge of the pan, never over the words.

**Render time (guess):** 1.5 to 4 s a frame. 900 frames: 25 to 60 minutes, plus about 15 minutes finishing.

## Hard parts
- Orange lines with a white shine can look like plastic tube. Uneven thickness (8 %), bubbles in the surface and dark joints decide it; make one still of one word first.
- The oil must stay dark under the words; keep the bulb's reflection off the text block.
- 30 s of one view needs events: turns, sweeps, crumbs, the two close shots.
- Hot oil and hands: show no child and no splashing.
- In 9:16: 6 letters a row, four rows (letters 1.1, rows 1.5 apart), at 40 units: the picture is then 10.8 wide and the pan 10.4, and a letter is 110 pixels. The engine allows 9:16 for this style, but the copied `paper.py` sets 1080x1350: change that first.

## Sources: what we took
- https://www.adobe.com/express/learn/blog/design-trends-2027 (2026-12-17): warm pictures that make people imagine touch and taste, with shiny drips and pastry.
- https://elements.envato.com/learn/3d-design-trends (2026-11-16): materials that ask to be touched; letters that behave like a material.
- https://www.tribuneindia.com/news/sports/rcbs-sweetest-play-yet-teaching-kannada-with-jilebis (2025-04-10): an Indian advert in which real syrup coils had the shape of whole words. Nearest neighbour. Ours is 3D, sings whole lines, and has no sport, no brand and no language lesson.
- Ours: the pan as a turntable, the stream that writes in time with the voice, the sweep as the change of line.
