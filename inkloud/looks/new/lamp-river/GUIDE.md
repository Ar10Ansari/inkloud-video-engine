# Lamp river

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** A black river at night, seen from above; shallow brass trays shaped like letters float down it, and a flame runs along their wicks to light each word as it is sung.

**Built on:** block-world, for its fast EEVEE renderer. Reuse `listen.py`, `sync.py`, `clock.py`, `plan.py`, the render loop at the end of `film.py`, `grade.py`, `final.sh`. New: river, steps, lamps, letter trays. No blocks, no planets.

## First second
Complete black water. One hand-sized lamp drifts in from the lower edge; its reflection arrives first. The flame leans, touches a wick, and fire runs through the first word.

## Look
- **World:** water 60 units wide and 120 long. Worn stone steps along one side, 14 of them, half under water. Small leaf bowls with a lamp and petals, thin mist at the far end. People only as still, dark shapes on the steps. No gods, no priests, no temple copied from life.
- **Materials:** water almost black (4,8,14), roughness 0.05, ripples 0.02 high. Brass: metallic, roughness 0.3, darker in the corners, soot by the wicks. Oil: a flat amber skin inside the tray. Leaf: matte green-brown. Petals: marigold (232,140,20), the only bright thing that does not burn.
- **Light:** only fire (255,150,50), plus a weak blue moon fill at 5 % so the stone does not vanish. Each flame flickers 8 % in strength with slow noise, never on the beat.
- **Camera:** 50 mm, looking down 60 degrees, about 30 units away. It drifts downstream at 0.5 units a second, 15 to 20 units in a whole reel, and turns at most 10 degrees. Nothing sudden. In the last 5 s it rises from 30 to 80 units and shows that all the earlier words drift together into one round pattern of light.
- **Movement:** all things float: 0.03 up and down, 2 degrees of lean, with a period of 3 to 5 s. A drum hit is a drop falling in the water: one ring runs out at 4 units a second and lifts every lamp by 0.05 as it passes.

## Lettering
Each letter is a tray 1.0 high, 0.22 deep, wall 0.05, strokes 0.2 wide, with a wick every 0.16 along the middle of the stroke. Clear, round capitals without thin parts. The flame front runs left to right through a word and ends on its sung start; a held note makes the flames taller by 30 %. A used line drifts on and burns lower, at 35 %.
- Two rows, 10 letters a row: 10 x 1.0 x 1.1 = 11 units. Camera for 9:16 = 11 x 50 / 18.5 = 29.7 units; for 4:5 = 11 x 50 / 26.4 = 20.8.
- At 29.7 a unit is 90 pixels; seen from 60 degrees a letter is about 78 pixels high, a flame (0.3 high, 0.08 wide) about 14 x 7, because from 60 degrees above we see only half its height. At the last height, 80 units, a flame is about 5 x 3 pixels: still a point of light.

## Songs
Hindi devotional songs, soft qawwali, slow love songs, songs of parting. 55 to 90 beats a minute. Not for rap or dance: lighting a word takes 0.3 s at least. A prayer needs respect: no jokes, no logo floating among the lamps, holy names never cut off by the frame.

## Build: Blender 5.3, EEVEE, 4 GB card
1. Write a new `film.py` with the old render loop. There is no `STYLE=lamp-river`; the copied block-world film does not make this look.
2. Letter trays: take the font outline, push it out into a wall, close the bottom. Wicks: thin the letter picture to its middle line, then place points 0.16 apart. About 25 wicks a letter, 20 letters on screen: 500 flames, plus the older lines.
3. Flames: one soft glowing card each, always turned to the camera, as instances (a crossed pair would look like an X from above). Loose lamps: 3,000 instances of a 200-triangle bowl.
4. Reflection without ray tracing: a mirrored copy of flames and trays under a half see-through water sheet, its corners moved by the same ripple formula. The water sheet does not bend what is behind it, so the copy itself must wobble.
5. Light on the brass: 12 soft lamps at most, placed along the active line, following how much of the word burns. All other glow is a painted picture of light on water and stone.
6. Everything is a formula of the time: drift, rings, flame front. No simulation; frames can be made in any order.
7. Mist: 6 soft cards, at the far end only.

**Render time (guess):** 1 to 3 s a frame in 9:16 against 0.65 s measured for block-world in 4:5, plus about 1 s finishing. 900 frames: about 30 to 60 minutes.

## Hard parts
- Fire letters can melt into blobs through glow. Keep the glow narrow (12 pixels), and let the brass wall draw a dark edge. Check one word as a still at 270 pixels wide.
- The mirrored copy must sit exactly under its tray, or the word looks doubled.
- Dark gradients break into bands on phones: keep fine grain in the grade.
- Two styles we own are near: firefly dots (drawn, flat) and the paper lightbox (still paper layers). This one stays apart through water, metal and real flames.
- Hindi script: `letters.py` cuts single letters, and this PC's Pillow has no text shaping (checked), so joined signs would break. Use Latin letters, or draw whole words with another tool and have them read by someone who knows the script.

## Sources: what we took
- https://www.republicworld.com/india/varanasi-glows-on-dev-deepawali-2026-11-lakh-diyas-light-up-84-ghats-2026-11-24-141794 (address dated 2026-11-24, page dated 2026-11-25): lamps along the river steps on one night of the year. News of a festival, not proof of a style trend.
- https://en.wikipedia.org/wiki/Dev_Deepavali_(Varanasi) (read): the custom of giving lamps to the river.
- https://blenderartists.org/t/river-animation-with-dynamic-paint-free/1536934.md : a river made with a paint simulation (2024-07-01). We chose a formula instead.
- One search for lyric letters on water with lamps found nothing close; that is not proof that none exists.
- Ours: letters as oil trays, the running flame as the singer, drum hits as drops, the pattern at the end.
