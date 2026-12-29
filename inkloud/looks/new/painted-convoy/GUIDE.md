# Painted convoy

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** A convoy of hand-painted Indian goods trucks rolls through mustard fields from dawn to night; every line of the song is one truck, and its side boards flip over to show the words as they are sung.

**Built on:** block-world, for its fast EEVEE renderer. Reuse `listen.py`, `sync.py`, `clock.py`, `plan.py`, the render loop at the end of `film.py`, `grade.py`, `final.sh`. New: the whole world, the trucks, the lettering. No blocks, no pixel tiles, no planets. One unit is one metre.

## First second
Black, one horn-like hit, two round headlamps come on. On the first strong beat the truck swings past the lens at 1 m and its painted side fills the picture. The first sung word flips over on that side.

## Look
- **World:** a straight two-lane country road, mustard fields, a line of trees, a brick kiln chimney, a tea stall with bulbs. The trucks stay near the middle of the scene and the land moves back at 14 m/s: a 30 s reel needs 420 m, so repeat a 60 m piece seven times and change what stands on it.
- **Trucks:** three bodies of our own drawing: short (box 7.6 long), long (box 12), tanker (barrel 9). All 2.5 wide and 3.6 high, with a carved crown over the cab, tassels, a row of small mirrors, chains. No maker's badge, no real number plate, no copied slogan.
- **Materials:** gloss enamel over steel: base colour in flat areas, roughness 0.28, brush ridges as bump 0.02, thick paint edges. Worn corners show primer. Chrome only on hubs and mirrors. Dust: a brown layer from the wheels up to 0.8 m, stronger on the last truck.
- **Colours:** each truck has one ruling colour: vermilion (206,44,30), peacock (0,104,116), marigold (240,156,20), parrot green (40,128,60). Borders use the other three. The land stays quieter than the paint: mustard (196,160,40), road (92,84,78).
- **Light:** one hard sun, 12 degrees high at dawn, 45 at noon, 6 at dusk, each part of the song its own hour. The sun is always on the lens side, so the boards are front-lit. At night: strings of warm bulbs round each board, two soft lamps riding with the camera at 20 degrees to the board.
- **Camera:** 35 mm, 1.2 to 1.8 m high, small road shake (0.015 m), as if from a motorbike. While words are read it must stand 13 to 20 m off, which is beyond a two-lane road: let it ride a dirt track beside the road, with only short grass between track and road, or the mustard hides the words. In 9:16 the truck then fills about a quarter of the picture's height, so sky and foreground must be composed too. It drifts at 0 to 3 m/s against the truck. Between lines it slips under a chain, round the front, or lets the next truck overtake. No cuts: a passing truck wipes the picture.
- **Movement:** bodies rock on their springs, 1.5 degrees on bar starts, 4 cm down on strong hits; tassels and chains follow 3 frames late. Horn-lamp flash only on the biggest hits, at most twice in a bar.

## Lettering
Each word is a wooden board on a hinge in the truck's side. Its back is a painted pattern (lotus, peacock feather, diamond border); it turns 180 degrees in 6 frames and lies flat on the word's sung start. Fat sign-painter capitals, cream with a dark drop shade, standing 0.06 m proud of the board so the sun gives them a real shadow. Height 0.8 m.
- Short truck: two rows of up to 8 letters. Row 8 x 0.8 x 1.1 = 7.0 m, inside 7.6.
- Long truck: two rows of up to 12 letters. Row 10.6 m, inside 12.
- Camera distance for 9:16 at 35 mm = row x 35 / 18.5: 13.3 m and 20 m. A letter is then about 112 and 75 pixels high, and a 2 cm paint line 2.8 and 1.9 pixels wide: use 3 cm lines on the long truck. For 4:5 divide by 26.4 instead.
- Words stay until the line's end; the truck leaves with them. Every sung word is shown, stars inside harsh words.

## Songs
Punjabi folk-pop and bhangra, Punjabi rap, wedding and road songs, funny Hindi songs. 85 to 130 beats a minute. Not for quiet heartbreak or prayer: the trucks are loud. Not for very fast rap: one board per word needs at least 0.2 s a word; put two words on a board otherwise.

## Build: Blender 5.3, EEVEE, 4 GB card
1. Write a new `film.py`: keep the arguments, clock and render loop of the old one, remove its world. `setlook` copies the block-world film and there is no `STYLE=painted-convoy`; the scripts will not make this look by themselves.
2. Three truck meshes, 40,000 triangles each, wheels separate. Side art is drawn with Pillow in code as 2048 x 1024 pictures: borders, flowers, birds. Six pictures are about 50 MB on the card without compression.
3. Letters: outlines from a licensed sign-painting font, converted to meshes with 0.06 depth.
4. Fields: 6,000 instances of one mustard clump (60 triangles), only within 60 m. Behind that, a painted strip.
5. One sun with shadows, at most four lamps at night. Ray tracing off; a small baked sky picture feeds the gloss.
6. Dust: 12 soft cards behind the wheels, never between lens and words.
7. Motion blur: shutter 0.5 for road and fields. The camera rides with the truck, so the words stay sharp by themselves.

**Render time (guess):** block-world was measured at 0.65 s a frame in 4:5. Here 1 to 2.5 s in 9:16, plus about 1 s finishing. 900 frames: about 30 to 55 minutes.

## Hard parts
- The painting makes or breaks it. If the pictures look like clip art, the style fails. Judge one truck side as a still first.
- Busy patterns eat words: the word side of a board is one flat colour, patterns stay in the border.
- Road and fields moving at 14 m/s compress badly; keep them soft with blur and low contrast.
- Hindi or Punjabi script: `letters.py` cuts single letters, and this PC's Pillow has no text shaping (checked), so joined signs would break. Use the sung words in Latin letters, or draw whole words with another tool and let a reader of the script check them.

## Sources: what we took
- https://hyperallergic.com/india-vibrant-idiosyncratic-truck-art (2021-06-02): only that this is a living craft under threat; the rest of the page was closed. Colours and patterns above are our general knowledge and need real photo study before drawing.
- https://www.spinmagazine.com/2026/12/best-music-videos-of-2026/ (2026-12-15): one listed video uses candy-painted cars with neon signs. One example, not a trend, and filmed, not 3D.
- https://blenderartists.org/t/big-dawgs-fan-animation/1548389 : an Indian car film to a rap song made in Blender (2024-09-11). We take no car, song or shot.
- One search for lyrics on trucks in a 3D film found none; that is not proof that none exists.
- Different from our night-drive reel: daylight, enamel paint, and the vehicles themselves carry the words.
- Ours: one truck per line, boards that flip on the word, the day passing with the song.
