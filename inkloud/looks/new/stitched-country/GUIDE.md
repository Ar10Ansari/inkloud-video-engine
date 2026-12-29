# Stitched country

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** A whole country sewn from quilt squares lies on a table at night; one red thread runs through it, and each sung word is stitched by that thread at the moment it is sung.

**Built on:** paper-theatre. Reuse the sound tools, `r.py`, `setup()`, the letter outlines from `letters.py`, `grade.py`, `encode.py`. New: the world, the materials, the sewn words. The book, columns and card letters are not used.

## Look
- **World:** 16 x 48 patches, each 1 unit wide, puffed 0.18 in the middle and pinched to 0 at the seams. Hills are padding under the cloth. Trees, houses and people are flat felt shapes, 0.08 thick, with a sewn edge.
- **Materials:** cotton (roughness 0.9, weave bump of 60 threads a unit in close shots without words only; from the word distance it is finer than a pixel), wool felt (roughness 1, sheen 0.4, fine noise bump), thread (roughness 0.55, two twisted strands, radius 0.02). Stitches 0.16 long, gap 0.09, each turned by up to 4 degrees and shifted by up to 0.01.
- **Colours:** indigo (38,44,78), oat (222,206,176), moss (92,104,70), rose (186,112,108). The thread, red (204,38,40), is the only strong red.
- **Light:** one warm lamp low on the left, 15 degrees above the table, 2900 K, soft size 1.5, so every stitch throws a shadow. Cool fill at 1/8 of its strength. No coloured lamp on the words.
- **Camera:** 60 mm, 35 to 50 degrees down, focus on the needle, about f/4 at this scale. For a 12-unit row it stands about 38 units away. It moves at most 1.2 units a second; the needle runs ahead of it across the row. No cuts: a square of cloth folds over the lens to change the place.
- **Movement:** everything, the camera too, on twos (15 poses a second). Things have weight: 2 poses of pull before a move, 1 pose past the end, then rest. On strong beats a row of patches lifts 0.12 and settles. A stitch may change its angle by 1 degree at most between poses; more looks like flicker.

## Lettering
Words are satin stitch: outline cut into parallel threads, capitals 0.55 to 0.8 units high, oat thread on indigo cloth. Threads fill left to right and end on the sung word's start. Two rows, 14 letters a row at most: such a row is 9 to 12 units wide. Used words stay in the land behind us; the last shot rises and shows the thread's whole path as one simple picture (a house, a hand, a bird).

## Songs
Romantic, nostalgic, sad, calm, story. Slow to middle speed, 60 to 100 beats a minute. Not for hard rap: the stitches cannot keep up with fast words.

## Build: Blender 5.3, 4 GB card, Cycles
1. One patch mesh, 6 shapes, placed as instances. Stitches: one capsule mesh as instances from a points list. Target under 1.5 million real triangles.
2. No hair system. Loose fibres only on edges near the lens: at most 30,000 short curves, 3 points each.
3. Thread: a curve with a bevel; its end factor follows the word times.
4. Satin letters: slice each outline from `words.json` into strips 0.03 wide, one mesh per word, revealed by a strip number in the material.
5. Ask `r.py` for every second frame (`0-898:2`), then copy each picture to the next number before `encode.py`, which needs unbroken numbers.

**Render time (guess):** a full paper-theatre frame was measured at 10 to 27 s. This has more detail: 15 to 40 s. A 30 s reel on twos is 450 pictures, so about 2 to 5 hours. Time one full-size still first.

## Hard parts
- Fine weave may shimmer after compression: fade the weave bump out beyond 12 units.
- Thin letters may be hard to read on a phone: check the still at 270 pixels wide.
- Twos while the camera moves can look like stutter. Compare in the rough film, once the user has agreed to one.

## Sources: what we took
- https://elements.envato.com/learn/3d-design-trends (2026-11-16): handmade 3D with stitched seams and one or two clear flaws.
- https://www.stashmedia.tv/charm-of-chairs-frame-takes-a-seat-or-two-with-hay/ (2026-06-16): objects that move with weight and resistance, and held poses.
- https://www.cartoonbrew.com/shorts/bea-lema-el-cuerpo-de-cristo-258549.html (2026-01-30): a film that looks sewn. It used 2D drawing brushes and scanned real embroidery, and its makers found it harder than expected, so it does not prove that sewn 3D letters work. We take no drawing and no story.
- Near neighbours: red-yarn journeys and embroidered music videos exist. Keep away from a yarn figure and from memory-photo stories.
- Ours: the country on a table, the thread as camera path and singer, the picture shown at the end.
