# Bangle tunnel

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** We glide through the inside of an endless stack of glass bangles, lit from outside like a church window at noon; the words are cast in thick glass, hang in the tunnel ahead, and open like a curtain to let us through.

**Built on:** paper-theatre, for its tools only: the sound tools, the queue `r.py`, the frame loop of `film.py`, the outline tracing of `letters.py`, `grade.py`, `encode.py`. No book, no fold. Replace `setup()` by an EEVEE one (`BLENDER_EEVEE`, as in block-world's `film.py`) and write our own words class. Time estimates the engine gives for paper-theatre are for Cycles and do not fit here.

## Look
- **World:** one tunnel, 72 long, radius 3.2, of about 450 rings, 0.16 apart, bending gently left and right (at most 1.5 units off the straight line). Rings come in families of 12 to 30: smooth, twisted, faceted, gold-striped, dotted. Every 12 units a gap of 1.5 through which plain white light falls in. At the far end a round white opening: the hand that will wear them is hinted at only as a soft shadow in the last shot.
- **Materials:** ring glass is a fake that costs little: colour by viewing angle, deep at the edge and light in the middle, a clear coat with roughness 0.05, no bending of light. Gold: metallic 1, roughness 0.25. Colours by part of the song: green and red for the verse, wine and gold for the chorus, clear and pale blue for the quiet part. Never all colours at once.
- **Light:** no lamp inside. The glow comes from **outside through the glass**, as if the stack stood in the sun: strength follows the energy of the song, 0.6 to 1.4. One small white light rides 1 unit above the camera and gives each ring and letter one sharp spark.
- **Camera:** 24 mm (sensor 24 mm high), in the middle of the tunnel, looking straight ahead, rolling slowly up to 8 degrees. 1.2 units a second while words are read; between lines a rush of 4 units a second for one second. About 24 s and 6 rushes make 53 units; with 15 units of view ahead that needs 68 of the 72.
- **Movement:** rings hang loose. On a hit a wave runs away from us down the tunnel, 14 units a second: each ring turns 10 degrees and jumps 0.05, and its spark jumps with it. Good to match with bangle or hand-clap sounds in the song.

## Lettering
Thick rounded capitals of milk-white glass with a coloured rim 0.04 wide and one gold line. 0.62 high, two rows of 7 letters: 7 x 0.62 x 1.1 = 4.8 units. They hang 6.5 units ahead, where the picture is 5.2 wide, so the row fills 92 %, the safe limit; a letter is 129 pixels. The block is 1.5 high and reaches 2.5 from the middle, inside the ring of 3.2. Behind it a soft dark disc of air (45 % darker) holds the bright glass back. Each letter swings in on a short thread and stands still on the sung start. While they are read the words travel ahead of us at our speed; at the line's end the left half swings left, the right half right, and we pass between them.
Hindi and Punjabi: Latin letters work with the tools we have (`align.py` already reads Hindi and Punjabi script and writes it in Latin). For Devanagari or Gurmukhi on screen the letters join and change places, `letters.py` goes letter by letter, and our Python picture library has no script shaping (checked: raqm is missing). So whole words must first be drawn by a program that shapes them, for example a browser, and traced as one outline. Test that before promising it.

## Songs
Romantic, party, dreamy: Punjabi and Hindi wedding songs, songs about bangles, hands and dressing up, bright pop with a female voice, 80 to 120 beats a minute. Not for rough rap, grief or devotion.

## First second
One red ring fills the picture, very close, turning. It slips past the lens, and behind it stand hundreds, with the first word in the middle.

## Build: Blender 5.3, 4 GB card, EEVEE
1. Five ring shapes, 96 x 8 faces, placed as instances: about 690,000 triangles in all (1,536 a ring); 96 x 4 faces beyond 12 units brings it near 400,000. Colour and family as instance values.
2. Rings are drawn **solid**, with the glow in the material. Real see-through would stack hundreds of layers and be slow and noisy. Only the 10 rings nearest to the lens may be half clear.
3. Path: one curve; ring places, camera and words all read from it, so frames can be made in any order.
4. Words: outlines from `letters.py`, 0.18 deep, edge rounded 0.04, core plain white with a weak glow of its own.
5. Beyond 25 units fade the rings into an even glow, or fine rings turn into moving patterns.
6. Rush: 8 stretched copies of the nearest rings, or motion blur on these frames only.

**Render time (guess):** 1 to 3 s a frame: one small lamp, no see-through layers. 900 frames: 15 to 45 minutes, plus about 15 minutes finishing.

## Hard parts
- **Rings against 30 frames a second.** At 1.2 units a second we move a quarter of a ring gap each frame, which looks smooth. Near 2.4 the rings flicker, at 4.8 they seem to stand still. So: slow, or a smeared rush; nothing between without blur.
- Rings rushing by are also flashes. Keep the ones next to the lens dark.
- Glass drawn solid can look like painted plastic. It is the light middle and dark edge that sell it; test ten rings in one still.
- Colourful walls fight the words: keep the dark disc, and only two colours at a time.
- The engine allows 9:16 for this style, but the copied `paper.py` sets 1080x1350: change that first. In 9:16: 5 letters a row, three rows, still 0.62 high, at 6.6 units.

## Sources: what we took
- https://www.outlooktraveller.com/amp/story/celebrating-people/all-about-the-glass-bangle-craft-of-firozabad-that-is-slowly-losing-its-sheen and https://www.aljazeera.com/indepth/inpictures/2015/02/indian-town-glass-making-household-craft-150209200924438.html : the first tells how hot glass is wound like thick wire round a turning iron rod, about 368 bangles a rod; the second (2015-02-13) shows only melting, sorting and decorating at home.
- https://www.millenniumpost.in/sundaypost/beacon/an-alluring-ornament-of-firozabad-498190 (2022-11-06): the glass spiral on the rod is cut into bangles, joined and decorated later. That spiral is our tunnel.
- https://www.maxon.net/en/article/dblg-designs-a-flight-of-fantasy-for-decca-classics (film of 2016-03-09): one unbroken flight through a glass instrument. Nearest neighbour. Ours has rings, words, a singer's timing and light from outside; it has no instrument.
- Tunnels as such are common in stock loops. The bangles, the hanging words and the ring wave must carry it.
- Ours: the stack as a road, words that open like a curtain, the beat as a wave through the rings.
