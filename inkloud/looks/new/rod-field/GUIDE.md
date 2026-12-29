# Rod field

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** A black floor made of seventy thousand square rods breathes with the music; the words push up out of it and show the one hot colour hidden on the rods' sides, and between the lines the camera dives into the canyons the bass has opened.

**Built on:** block-world, for its fast EEVEE renderer. Reuse `listen.py`, `sync.py`, `clock.py`, `plan.py`, the render loop at the end of `film.py`, `grade.py`, `final.sh`. New: the field, its height formula, the light bar. No blocks with textures, no characters, no planets.

## First second
A flat black mirror-like floor, no scale to read. On the first hit it falls by a rod's width in one ring, and you see that it is made of thousands of parts. The first word is already coming up.

## Look
- **World:** one field, 32 x 56 units, 200 x 350 rods, spacing 0.16, gap 0.01. Nothing else exists: no horizon, black air.
- **Materials:** tops black lacquer (10,10,12), roughness 0.22, each turned by up to 0.6 degrees so that light breaks up over the field. Sides one matte hot colour per reel: vermilion (232,52,24), or acid yellow, or ultramarine. At rest no side can be seen; the picture gets colour only when something moves. Tops of word rods fade to bone (236,228,212) as they rise.
- **Light:** one long, narrow white bar, 40 x 1.5 units, 14 above the field, that travels from end to end once in four bars; a weak second one from the side at 15 %. The bar's reflection is a thin line that bends over every hill: it draws the sound.
- **Camera:** two states. *Reading:* 45 mm, looking down 60 degrees, 47 units away, turning 2 degrees a second at most. *Canyon:* 24 mm, 1.5 units above the floor, flying at 8 units a second between walls up to 6 high (only for the flights the bass hills grow from 1.2 to 6, so the rods must be at least 7 long). The drop from one to the other takes one bar, about 40 units of height, and lands on a bar start. Three flights of 2 s are 48 units, inside the 56 of the field.
- **Movement:** machine-exact. Bass: wide slow hills, up to 1.2. Drums: a ring from the hit point, 0.5 high, 12 units a second. Voice: only the words. Rods rise fast (3 frames) and sink slowly (12 frames). In silence the field goes perfectly flat.

## Lettering
The word is a shape in the height of the rods. Heavy wide capitals, 2.2 units or 14 rods high, strokes at least 3 rods wide, raised 0.8. Under and around a line the field is pressed flat, 1.5 units on each side, so nothing fights the words. Rods rise from the middle of each stroke outward and the shape is complete on the sung start. A held note lifts the word by another 0.3. Harsh or shouted words may rise to 1.4.
- Up to 8 letters a row, three rows: 8 x 2.2 x 1.1 = 19.4 units, inside 32.
- Camera for 9:16 = 19.4 x 45 / 18.5 = 47 units; for 4:5 = 19.4 x 45 / 26.4 = 33. At 47 a unit is 51 pixels: a letter is about 97 pixels high from 60 degrees, one rod 8 pixels.
- Longer words: split at a syllable over two rows, or use letters 1.76 high (11 rods), 10 a row.

## Songs
Electronic, hard rap, drill, bass-heavy Punjabi rap, dark pop, epic drops. 90 to 160 beats a minute. The best choice for a song without a picture or story. Not for romance, folk or prayer: it has no warmth and no people.

## Build: Blender 5.3, EEVEE, 4 GB card
1. Write a new `film.py` with the old render loop. There is no `STYLE=rod-field`; the copied block-world film does not make this look.
2. One mesh with all rods: 5 faces each, 10 triangles, 0.7 million in all, 8 corners a rod. Only the four top corners move; numpy writes their heights into the mesh once a frame (`foreach_set`, as `move()` in `voxel.py` does).
3. Height = hills + rings + words, one formula of place and time. The sound for each frame comes from the stems, measured beforehand and saved as a table: bass, drums and voice apart. Do not use Blender's new sound node for this until it has been tried; we only know it from a test version.
4. Words: draw each line with Pillow at one pixel per rod, clean the shapes by hand if a stroke is thin, save as a height picture.
5. Colour on the sides comes from the face direction, bone on the tops from the height above rest.
6. EEVEE shows the bar in the lacquer as an area lamp; no ray tracing. Contact between rods is darkened by a formula from the height of the neighbours.
7. No motion blur on the rods: moving mesh corners need extra copies on the card. For the canyon flight, camera blur only.

**Render time (guess):** 1 to 2.5 s a frame in 9:16, of which 0.2 s is moving the rods, against 0.65 s measured for block-world in 4:5; plus about 1 s finishing. 900 frames: about 30 to 55 minutes.

## Hard parts
- Moire: 200 rods across the picture can shimmer. If neighbours differ at rest, make the gap darker and wider, or render 25 % larger and shrink.
- Seen from a low angle, raised rods hide the row behind: words are only for the reading camera, never for the canyon.
- Fast songs can look like noise. Only one of the three movements may be large at a time; words always win.
- White bar plus hits: not more than 3 bright flashes a second.
- It must not look like a bar chart: no even rows of single columns, only wide hills and rings.

## Sources: what we took
- https://80.lv/articles/awesome-pin-screen-animation-made-with-blender-s-geometry-nodes (2025-06-09): a pin screen whose pin heights follow the dark parts of a picture, as a flowing wave. Too old to be a trend. Ours adds the voice, the words and the flight between the rods.
- https://blenderartists.org/t/audio-visualization-using-blender-5-3-alphas-sample-sound-frequencies-node/1647493.md (2026-07-10): a sound node in a test version of Blender 5.3.
- https://www.opus.pro/blog/audio-reactive-video (2026-05-06, changed 2026-10-26): the seller of a video tool says pictures that follow the sound ruled short videos in 2026, and describes splitting drums, bass and voice. A seller's claim without numbers, and not about 3D.
- Moving rod sculptures exist in museums and showrooms (a search showed two). Ours must keep its own black and one-colour rule and no metal rods on wires.
- Nearest we own: the data style with physical bars, which shows figures; this one shows sound and words.
- Ours: hidden colour on the sides, the light bar as a drawn sound line, the dive into the bass.
