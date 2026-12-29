# Powder drum

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** Close above the skin of a big drum lies bright festival powder; every strong hit throws it into the air, and when it comes down it lands as the next words.

**Built on:** paper-theatre, for its tools only: the sound tools, the queue `r.py`, the frame loop of `film.py`, the outline tracing of `letters.py`, `grade.py`, `encode.py`. No book, no fold. Replace `setup()` by an EEVEE one (`BLENDER_EEVEE`, as in block-world's `film.py`) and write our own words class. Time estimates the engine gives for paper-theatre are for Cycles and do not fit here.

## Look
- **World:** one round drum skin, radius 6, seen so close that it is a landscape. 1 unit = 3 cm, so the drum is 36 cm across. A rope-laced wooden rim, black air around it. The bent stick is seen only on the biggest hits, as a dark shape coming in from the edge. No player, no crowd.
- **Materials:** skin: warm cream (226,206,170), roughness 0.7, fine veins, a darker worn ring in the middle, a little light through it from below. Powder: fully matte grains, magenta (214,20,110), and per part of the song turmeric (240,170,10), blue (20,60,190) or green (20,140,70). At most two colours at a time; the words are always in the darker one. Rim wood: dark, oiled.
- **Light:** hard and flat, like a sports photo: one white lamp from the left, 20 degrees high, so each grain has a shadow; one narrow white edge light from behind that draws the flying powder against black. No coloured lamp: all colour comes from the powder.
- **Camera:** 60 mm (sensor 24 mm high), 24 units away, looking 50 degrees down, creeping sideways at 0.3 units a second. On the largest hits only it drops for one bar to 12 degrees above the skin, 35 mm, and looks **through** the powder wall as it rises. It never shakes: the skin does.
- **Movement:** two speeds. The skin is quick: a hit dents it 0.25 deep, and a ring runs to the rim in 5 frames. The powder is slow, as if filmed at high speed: fall 60 units per second squared, so a jump of 1.0 lasts 0.37 s.

## Lettering
Letters are real heaps: wide bold capitals without thin parts, 0.8 high, strokes 0.2, the heap 0.12 deep with crumbly edges and a few stray grains. Three rows of 8 letters: 8 x 0.8 x 1.1 = 7.0 units; the picture is 7.7 wide at 24 units, so the row fills 92 %, the safe limit. Rows 1.25 apart; the corner of the block is 3.9 from the middle, well inside the skin. A letter is 113 pixels, about 86 after the slope; a grain of 0.035 is 5 pixels. Grains leave the skin 0.37 s before the word and the last ones land on its sung start. If a strong hit falls up to 0.15 s before the word, they land on the hit. To let a hit throw them too, take the last strong hit 0.25 to 0.6 s before the word and set the height from the time: height = 7.5 x time squared (0.5 at 0.25 s, 2.7 at 0.6 s). With no such hit, the skin gives a small push of its own. A clean ring of bare skin, 0.4 wide, stays round each line. The old line jumps up and its grains become the next line; none appear from nowhere.
Hindi and Punjabi: Latin letters work with the tools we have (`align.py` already reads Hindi and Punjabi script and writes it in Latin). For Devanagari or Gurmukhi on screen the letters join and change places, `letters.py` goes letter by letter, and our Python picture library has no script shaping (checked: raqm is missing). So whole words must first be drawn by a program that shapes them, for example a browser, and traced as one outline. Test that before promising it.

## Songs
Rap, aggressive, party, epic: Punjabi rap, bhangra, dhol and tabla breaks, sports and victory songs, 85 to 150 beats a minute with a strong drum. Not for tender or quiet songs: without hits nothing moves. Stars inside harsh words.

## First second
Bare skin and one flat heap of magenta. The first hit: the heap stands in the air as a crown, and it falls down as the first word.

## Build: Blender 5.3, 4 GB card, EEVEE
1. Skin: a disc of 160 rings x 256, its height worked out from the hit times (`sync.json`): dent, ring wave, fade in 0.3 s.
2. Grains: 40,000 instances of one 20-face stone (0.8 million triangles): 24,000 for the words, 16,000 loose. Each keeps its number for the whole film.
3. Landing places: spread points inside the letter outlines from `letters.py`, more in the middle of a stroke. Give each grain the nearest free place in the next line, so that paths are short and do not look like a swarm.
4. Flight is one formula: start, landing place, start time, height (0.4 to 2.7, from the flight time) and the fixed fall. No simulation, so any frame can be made alone. Compute the places with numpy and write them to a point cloud in one go; about 0.1 s a frame.
5. Under each letter a flat patch in the powder colour hides the gaps between grains.
6. Fine dust: 12 soft cards round a hit, gone in 0.6 s, never in front of a finished word.
7. One sun-like lamp with shadows, one edge lamp without. Small drop in quality of shadows during flight will not be seen.

**Render time (guess):** 1.5 to 4 s a frame. 900 frames: 25 to 60 minutes, plus about 15 minutes finishing.

## Hard parts
- The word must be there in one blink: let 85 % of the grains land in the last 3 frames before the sung start, strays earlier, never later.
- Fast rap: land a whole row at once, then light word by word by a small hop of 0.06.
- Not every beat: bar starts and hits of force 0.7 or more, or the picture never rests and cannot be read.
- Fine grains cost a lot of picture data after upload; loose grains thin out towards the rim.
- Must not turn into a picture of a holy rite; powder is colour here, nothing else.
- The engine allows 9:16 for this style, but the copied `paper.py` sets 1080x1350: change that first. In 9:16: 5 letters a row, four rows (rows 1.2 apart), at 22 units.

## Sources: what we took
- https://en.wikipedia.org/wiki/Dhol: two skins, a deep and a high side, a heavy bent stick for the bass and a thin one for the high side.
- https://en.wikipedia.org/wiki/Chladni_figure: sand on a shaking plate leaves the moving parts and collects where the plate is still. In ours the letters are those still places.
- https://laughingsquid.com/paint-powder-drum/ (2025-12-18): bright powder thrown off a real drum, filmed at 10,000 pictures a second, a new version of a well-known 2016 film (the page we first used for that one is gone). Nearest neighbour, and widely seen: never copy its shot of a rainbow of powders on a plain drum. Ours differs in the landing: chaos becomes words, on the voice, line after line.
- Ours: one handful of powder that writes the whole song, landing on the sung word.
