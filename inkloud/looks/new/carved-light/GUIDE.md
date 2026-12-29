# Carved light

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** In a still sandstone hall hang thin marble slabs with the words cut right through them; a shutter opens on each sung word, the sun falls through, and the line is written on the floor in light while the day passes.

**Built on:** paper-theatre, for its tools only: the sound tools, the queue `r.py`, the frame loop of `film.py`, the outline tracing of `letters.py`, `grade.py`, `encode.py`. No book, no fold. Replace `setup()` by an EEVEE one (`BLENDER_EEVEE`, as in block-world's `film.py`) and write our own words class. Time estimates the engine gives for paper-theatre are for Cycles and do not fit here.

## Look
- **World:** an open hall, 10 wide and 84 long, two rows of plain pillars, pierced lattice walls with our own star-and-leaf pattern, a narrow water channel along one side. Nobody is there; a pair of sandals by a pillar is the only trace of a person. The floor must be in shade except for the words: a plain sheet at slab height, with a hole for each slab, hidden from the camera but casting shadow, holds back all other sun. Every 9 units one slab, 6.8 x 2.4, hangs 3 units above the floor on four bronze rods.
- **Materials:** red-buff sandstone (176,116,84), roughness 0.95, chisel bump 0.01; slab in warm white marble (232,224,208), roughness 0.45; bronze shutters, roughness 0.35. The frame of a slab is 0.2 thick, but the panel with the letters only 0.02: a thick one would swallow the thin strokes.
- **Light:** one sun, disc 0.25 degrees (half the real one, for a cleaner edge), 4300 K, coming from the far end towards the camera. Its height falls from 62 to 38 degrees over the song, so the written light slides from 1.6 to 3.8 units in front of the slab. Fill: blue-grey sky at 1/10. No other lamp. The dark floor is 5 to 6 times darker than the light words.
- **Camera:** 28 mm (sensor 24 mm high), 8.5 units high and 8.6 in front of the slab, looking 45 to 48 degrees down. The slab is then in the upper half of the picture and its light in the lower half, and neither covers the other. While a line is sung it only drifts 0.2 units a second; between lines it glides 9 units in 0.8 to 1.2 s, eased at both ends.
- **Movement:** calm. Shutters, light, dust and water move, stone never does. On bar starts the ripples in the channel throw a moving net of light on one pillar.

## Lettering
Plain wide stencil capitals, 0.56 high, strokes at least 0.10, level strokes too: the low sun eats those first. Closed letters (A, B, D, O, P, Q, R) need two small bridges or their middle falls out; this is real stone logic and also the character of the lettering. Two rows of 10 letters: 10 x 0.56 x 1.1 = 6.2 units. At 10.4 units away the picture is 7.1 wide, so the row fills 87 %. A letter is about 85 pixels, about 69 after the slope of the floor. The shutter under a word slides away in 5 frames and is fully open on the sung start. It closes at the line's end, so the floor goes dark before the next line.
Hindi and Punjabi: Latin letters work with the tools we have (`align.py` already reads Hindi and Punjabi script and writes it in Latin). For Devanagari or Gurmukhi on screen the letters join and change places, `letters.py` goes letter by letter, and our Python picture library has no script shaping (checked: raqm is missing). So whole words must first be drawn by a program that shapes them, for example a browser, and traced as one outline. Test that before promising it.

## Songs
Sad, calm, romantic, devotional: ghazal, sufi, slow Hindi film-type ballads, one voice with few instruments, 55 to 90 beats a minute. Not for rap or party songs: more than about 3 words a second leaves no time for the light. Use no holy text or symbol as decoration.

## First second
A nearly black floor. At frame 6 the first shutter slides and a word of light lands on the stone on the first sung word. If the singer starts later, one lattice star opens on the first note instead.

## Build: Blender 5.3, 4 GB card, EEVEE
1. Pillar, lattice panel, slab frame: one mesh each, placed as instances. Under 600,000 triangles.
2. Slab panel: a rectangle with the outlines from `letters.py` as holes, bridges added first, filled and 0.02 deep. One mesh per card.
3. Shutters: one bronze strip per word, moved by the word times.
4. Sun: shadows on, resolution limit low enough for 0.01 units, light angle 0.25 degrees. By calculation the blur on the floor is about 0.017 units at 62 degrees and 0.034 at 38 degrees, where the panel's thickness also cuts 0.026 off every level stroke; a real sun disc (0.53) would blur twice as much and nearly close them. **Test this first with one still, at the lowest sun,** and also test that the hidden sheet still casts its shadow in EEVEE.
5. Way out if the shadow edge crawls or leaks: work the light out ourselves. Take the letter outline as a picture, shift it by 3 / tan(sun height), blur it, and use it as the sun mask in the floor material. The slab above stays a real object, and both agree.
6. Bounced light: one light-probe volume baked per sun position is too slow; use a weak warm area lamp above the lit words, its strength following the open shutters.
7. Dust: 300 small points inside the light only, placed by a formula from the time. No volume.

**Render time (guess):** 1.5 to 4 s a frame at 1080x1350. 900 frames: 25 to 60 minutes, plus about 15 minutes finishing. Block-world was measured at 0.65 s, with a simpler light.

## Hard parts
- Clean shadow edges in EEVEE; see steps 4 and 5.
- The slab is seen flat and its letters are weaker than their light. That is right: the light is the text to read, and nothing else in the picture may be as bright.
- A still camera can look like a photo. The sun must visibly travel during every line held longer than 2 s.
- The engine allows 9:16 for this style, but the copied `paper.py` sets 1080x1350: change that first. In 9:16 the picture is only 13.5 mm wide on the sensor: use 7 letters a row and three rows, or go 14.7 units away.

## Sources: what we took
- https://en.wikipedia.org/wiki/Jali: pierced stone screens, stone or marble, holes about as wide as the stone is thick; that rule is why our letter panel is thinned.
- https://www.thisiscolossal.com/2019/01/theory-of-time-by-daku/ (2019-01-15): letters hung over a street in Goa whose shadows write sentences. Nearest neighbour. Ours turns it round: light letters, not shadow letters, no net, no street, none of its sentences.
- https://makezine.com/article/craft/sunlight_poem_projector/ (2008-04-18): a pavilion with holes through which the sun writes a poem at certain times of the year.
- Ours: the shutter that opens on the sung word, a whole day in one song, slab and light seen together.
