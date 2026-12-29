# Weather under glass

**Nothing here has been built or rendered (2026-12-28). All numbers are starting values, all times are guesses.**

**Idea.** On a dark shelf stand hand-sized glass domes, each holding one small storm; the camera slips through the glass, rides through the weather at the height of a tiny traveller, and comes out into the next dome.

**Built on:** paper-theatre. Reuse the sound tools, `r.py`, `setup()`, the letter outlines, `grade.py`, `encode.py`. New: domes, weather, words. The book is not used.

## Look
- **World:** 4 or 5 low, wide domes, 6 units high and 9 wide, one for each part of the song: rain on a street, snow at a railway halt, dust on a plain, fog at sea, and one that is empty and clear. One small traveller with a lamp is seen from behind; draw the figure once.
- **Glass:** the wall is a thin shell without bending: clear, plus mirror shine by viewing angle (3 % head-on, 60 % at the edge). Only the thick foot is real glass (index 1.45). Dust and two small scratches make it an object, not a computer picture.
- **Light:** near-black room (4,5,8). A tall soft strip on each side draws the glass edge: left 4200 K, right 7500 K at half strength. Inside each dome one lamp of its own: amber, white, copper, sea green, dawn pink. Coloured lamps stay off the words.
- **Camera:** outside 75 mm, slow, close, thin focus. Inside 24 mm, 0.4 units above the ground, 3 to 6 units a second, with a small step sway (0.03 units). Going through the wall takes 8 frames and lands on a bar start: shine crosses the whole lens, drops stay on it for one second.
- **Movement:** weather follows the song: rain and wind strength from the energy per frame, gusts on bar starts. Lightning at most once in two bars, rising over 3 frames, never more than 3 flashes a second. The empty dome holds still for the quietest line.

## Lettering
Outside: words are etched in the dome, white frost, 0.9 to 1.3 units high, lit from the foot; each word frosts over in 5 frames ending on its sung start. Inside: the same letters stand on the ground as frosted glass 2 units high and the ride passes them. On the dome two rows of 6 letters at most; on the ground inside two rows of 12. A soft dark patch behind the letters keeps them readable. Never lay words over the shine at the glass edge.

## Songs
Dreamy, sad, romantic, dark, epic. 60 to 120 beats a minute, best with clear quiet and loud parts.

## Build: Blender 5.3, 4 GB card, Cycles
1. Shell: mix clear and glossy by a facing value; no transmission, so it stays quick and clean. Only the current dome and its neighbours are visible.
2. The foot needs `max_bounces` 8 and `transmission_bounces` 6; `setup()` sets 4. Raise them for this look only.
3. Caustics stay off. Paint the light patch under each dome as a soft glowing picture on the shelf.
4. Rain, snow, dust: at most 20,000 instances in a box round the camera, moved by a formula from the time, so any frame can be made alone and in any order. No simulation.
5. Fog: 10 to 16 soft see-through cards, not a volume. `transparent_max_bounces` 32: the walls of three domes add 6 layers.
6. The land inside grows from 6 to 60 units while the shine hides the lens: two sets, one change of place.

**Render time (guess):** 15 to 45 s a frame against 10 to 27 s measured for paper-theatre. A 30 s reel is 900 frames, so about 4 to 11 hours. If the first full-size still takes over 30 s, use fewer fog cards and draw the foot as a thin shell too.

## Hard parts
- The change through the wall: it must look like one move.
- Noise and swimming dots in dark glass after noise removal; needs a check on frames next to each other.
- Many see-through layers are slow and can turn black if the bounce limit is too low.
- The domes must not look like shop snow globes: no glitter, no printed foot.

## Sources: what we took
- https://memorabl.es/inspiration/best-3d-design-2026 (newest entry 2026-12-27): hand-sized objects, glass on dark ground, light that slides as things turn.
- https://www.revid.ai/claude-3d-animation (list of 2026-12-24): weather clips at eye height, water left on the lens. One page only, so an example and not a trend. A desert walker and a snow train are in those clips: design our own traveller and places.
- https://elements.envato.com/learn/3d-design-trends (2026-11-16): see-through materials.
- Ours: storms kept in domes, the step through the wall, words as frost, the empty dome.
