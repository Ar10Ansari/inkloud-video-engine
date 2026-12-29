# Kite rooftops

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** High over the flat roofs of an old town on a windy winter afternoon, the camera flies like a kite; each sung word is a string of thin paper kites, one letter on each, that the wind snaps tight at the moment it is sung.

**Built on:** block-world, for its fast EEVEE renderer. Reuse `listen.py`, `sync.py`, `clock.py`, `plan.py`, the render loop at the end of `film.py`, `grade.py`, `final.sh`. New: town, kites, string, flight. No blocks, no planets.

## First second
The picture is one glowing orange sheet with a cross of bamboo behind it. The sheet tips away: it was a kite in front of the lens, and the whole town lies below. The first word pulls tight across the sky.

## Look
- **World:** a town 160 x 160 units, 500 plain houses 3 to 9 high, flat roofs with water tanks, washing lines, stairs. Small people on the roofs, seen from far, arms moving with the line. Above them 300 loose kites up to 60 high. Most of the picture is sky.
- **Materials:** kites are one sheet of tissue paper that lets the sun through: bright and full of colour with the sun behind, dull from the front, two fine creases, bamboo cross as a dark shadow in the sheet. Houses: lime wash, matte, faded pink, blue and cream, much quieter than the kites. String: pale, with a glint that runs along it.
- **Colours:** sky from dusty blue (150,186,206) to warm cream near the ground. Kites in five clear colours: orange, magenta, lemon, leaf, white. The words use one colour per line, only orange, lemon or white: indigo letters are weak on magenta and leaf.
- **Light:** low sun, 18 degrees, always behind the active word but outside the frame, so its paper glows. Long shadows on the roofs. In the last part the sun sets and small lanterns hang under the strings.
- **Camera:** 28 mm. It rides on the wind: 3 to 5 units a second, slow S-curves, leaning up to 15 degrees into a turn, dipping 5 units in a gust. At 4 units a second a 30 s reel covers 120 of the 160 units. During a word it flies beside the word, at the same speed, looking 10 to 25 degrees up.
- **Movement:** kites tremble (2 degrees, quick) and swing (8 degrees, slow); their tails trail 4 frames behind. A gust runs through the whole sky on bar starts, from the left, as a wave you can see. On a drop one string is cut: the line of kites goes slack, tumbles and is carried off; roofs answer with a hundred new kites.

## Lettering
One heavy letter on each diamond kite, dark indigo paper glued on the sheet, cap height 0.95 on a kite 1.9 wide, corner to corner: inside a diamond a letter may be only half as wide and high as the kite. Kites of a word hang on one string, 2 apart; a gap of one kite between words. On the sung start the string pulls straight in 5 frames and the sheets turn to face the lens; before that they flutter edge-on and cannot be read. They hold still, trembling only, until the word's sung end.
- Up to 6 kites in a row: 6 x 2 = 12 units, the gap counted as a kite. Up to three rows, one above the other. Longer words go over two strings only at a natural break.
- Camera for 9:16 = 12 x 28 / 18.5 = 18.2 units; for 4:5 = 12 x 28 / 26.4 = 12.7. At 18.2 a unit is 82 pixels, a letter 78 pixels, a string 0.03 thick 2.5 pixels. A word of 7 or 8 letters: 16 units, camera 24.2 away in 9:16, a letter 59 pixels.

## Songs
Hindi love songs with lift, Punjabi romance, friendship and holiday songs, dreamy English pop. 80 to 120 beats a minute, best with a big open chorus. Not for dark rap, and not for fast lines: with one kite a letter, more than 12 letters a second cannot be shown.

## Build: Blender 5.3, EEVEE, 4 GB card
1. Write a new `film.py` with the old render loop. There is no `STYLE=kite-rooftops`; the copied block-world film does not make this look.
2. Kite: a bent sheet of 8 x 8 squares, two bamboo sticks, a tail strip. The light through the paper is glow by sun angle in the material, not real scattering: quick and free of noise.
3. The shadow of the bamboo in the sheet is painted in the material from the kite's own coordinates.
4. String: a curve through the kites with a hanging sag; the sag goes to zero in 5 frames on the word.
5. Loose kites: instances of a 20-triangle version; five colours by random number.
6. Houses: 12 types as instances, under 400,000 triangles in all. One sun with shadows, ray tracing off, haze by distance.
7. All wind is one formula of place and time, used by kites, washing and tails, so a gust hits them in the right order.
8. Motion blur 0.5 for the town. The word flies with the camera and stays sharp.

**Render time (guess):** 1 to 2.2 s a frame in 9:16 against 0.65 s measured for block-world in 4:5 (9:16 has 1.4 times the pixels, so about 0.9 s for the same scene), plus about 1.3 s finishing. 900 frames: about 35 to 55 minutes. Probably the quickest of the four new styles of this day.

## Hard parts
- Thin strings can break into dots when they are far away: fade them out beyond 40 units.
- Letters on glowing paper lose contrast: the letter is cut-out dark paper, never a printed tint. Check a still at 270 pixels wide.
- Banking with a wide lens can make people sick: horizon speed under 20 degrees a second.
- It must not look like our paper theatre: single see-through sheets in open air and sun, no card, no folds, no stage.
- Hindi script: one sign per kite breaks joined signs. Use Latin letters, or one whole word on one wide kite, drawn by a tool with text shaping (this PC's Pillow has none, checked) and read by someone who knows the script.
- Real kite string hurts birds and people. Show plain cotton string, no glass coating, no birds near it.

## Sources: what we took
- https://shop.amarchitrakatha.com/blogs/news/uttarayan-skies-the-history-of-kite-flying-in-india (2026-02-11): roofs full of people and reels of string on the festival morning in January; a cut kite is the cry of victory. The timing fits a January reel; it is not proof of a style trend.
- https://www.thisiscolossal.com/2022/12/martin-smatana-the-kite/ : a hand-made film about a kite and a grandfather (2022-12-27; stop motion from old cloth). We take neither story nor figures.
- One search for 3D kite letters found a letter-and-sound project without kites and films about kites without letters. Not proof that none exists.
- Ours: the camera as a kite, a word as a kite string that snaps tight, the cut string as the drop.
