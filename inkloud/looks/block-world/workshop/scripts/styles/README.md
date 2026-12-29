> `test.sh` makes a video. The user must say yes first. To look at a style use still frames (`look.sh`).

# The 28 styles

**None of these styles has been rendered or seen.** No picture and no video was made while writing or checking them. Every "look" below is what the code is meant to do, not what anyone has watched. Test one still per style before committing to a full render.

## How to use one

Run in Git Bash from the project folder. `STYLE` unset (or `classic`) is the film as before.

```bash
python scripts/style.py                                    # list the styles
STYLE=ps1 bash scripts/look.sh try 14 50 200,700             # stills: name, samples, percent, frames
STYLE=ps1 bash scripts/test.sh clip 0 90                     # short clip with sound
STYLE=ps1 bash scripts/final.sh my-song                      # full 1080x1920
STYLE=ps1 FMT=4x5 bash scripts/final.sh my-song-4x5          # full 1080x1350
STYLE=hand_painted PAINT=crayon bash scripts/test.sh clip 0 90
STYLE=woodcut_blueprint PRINT=blueprint bash scripts/test.sh clip 0 90
```

`look.sh`, `test.sh`, `final.sh`, `patch.sh` and `ab.sh` add the style name to their folders and files (`out/clip-ps1.mp4`).

**Variants** (`PAINT` = oil, watercolour, crayon; `PRINT` = auto, woodcut, blueprint) share the rendered frames and only need a new grade. The graded folder and mp4 get the variant name too (`out/clip-hand_painted-crayon.mp4`). The default (oil, auto) adds nothing.

**Rules**

- Each style needs its own render. Frames rendered without a style cannot be re-graded with one.
- Rendered frames are kept and reused. After editing a style's Blender side, use `patch.sh` or move its frame folder away.
- `test.sh` re-grades styled clips every time. Classic clips behave as before.
- Grading a styled frame costs extra time. Writers measured roughly 0.3 to 8 s per frame per worker for the slower passes.
- Effects that read an earlier frame (`datamosh`, the `popup_book` page turn) are skipped where that frame is not in the folder, for example a clip that starts after the cut.

## The styles

"Source" is where the idea came from. All code was written from scratch; nothing was copied or downloaded. Licences are as read on each repository and are not legal advice. "Where" is where the work happens: **render** changes the Blender frames, **finish** is a pass in `grade.py`.

### Painted and drawn

| STYLE | Look | Where | Idea source and licence | Approximations and known risks |
|---|---|---|---|---|
| `hand_painted` | Painted blocks: oil dabs, watercolour washes or crayon (`PAINT`) | render + finish | [pykuwahara](https://github.com/yoch/pykuwahara), GPL-3.0 | Brush and paper are fixed to the screen. Faces and distance may soften too much; crayon may fleck black space. |
| `storybook` | Two flat tones, hard shadows, brown ink, painted patches, cloud shadows | render + finish | [blender-toon-kit](https://github.com/AZ0318/blender-toon-kit), MIT | Ink comes from depth and colour, so some block edges get no line. Patch and shadow strength are guesses. |
| `comic_toon` | Flat tones, halftone dots, heavy black lines, speed lines on drops; on twos | render + finish | [mochitoon](https://github.com/kanaworksai-hue/mochitoon), GPL-3.0; [reshade-shaders](https://github.com/Daodan317081/reshade-shaders), BSD-3-Clause | Dots are fixed to the page and may swim or moire after compression. |
| `pencil_ink` | Cross-hatching and doubled ink lines on cream paper | render + finish | [xdog](https://github.com/heitorrapela/xdog), MIT; [senga-sketch](https://github.com/kanaworksai-hue/senga-sketch), GPL-3.0 | Hatching does not follow the form. Space may print mid grey; lyrics may look pasted on. |
| `anime_90s` | Flat cel colour, blue shadows, thin lines, bloom, colour bleed; on twos | render + finish | [blender-90s-anime-shader](https://github.com/taro8/blender-90s-anime-shader), GPL-3.0, author asks for credit | Not a toon shader. Lifted blacks and bloom may wash out. |
| `woodcut_blueprint` | Colour woodcut on the ground, white-on-blue blueprint in space (`PRINT`) | render + finish | [Matita](https://github.com/darkwave3d-rgb/Matita), GPL-3.0 | Carving follows the screen, not the objects. Night may print very dark; fine lines may shimmer. Hokusai, ink wash and patent looks are not built. |

### Lighting and world

| STYLE | Look | Where | Idea source and licence | Approximations and known risks |
|---|---|---|---|---|
| `golden_hour` | Low orange sun, long shadows, warm haze, soft bloom | render + finish | [spectrum](https://github.com/zombye/spectrum), MIT; [Revelation](https://github.com/HaringPro/Revelation), Apache-2.0 | Faces may go dark; haze and bloom untuned. |
| `neon_rain` | Rainy night, neon signs, wet ground, falling rain | render + finish | [neon-zenith](https://github.com/billpwchan/neon-zenith), MIT code, assets separate | Reflections are gloss plus a smear, not mirrors. Signs may clip walls; the smear can touch figures; night may be too dark. |
| `tilt_shift` | Miniature: narrow sharp band, toy colours; on twos | render + finish | [Blender-TiltShift-Camera](https://github.com/ricperry/Blender-TiltShift-Camera), GPL-3.0 | A blur, not a tilt lens. May be too soft; lyrics over blurred sky may show a patch edge. |
| `synthwave` | Purple blocks, glowing grid, striped sun, towers moving to the beat | render + finish | [Unity-AudioSpectrum-Synthwave](https://github.com/CristianQiu/Unity-AudioSpectrum-Synthwave), MIT code | Sun or towers may be hidden; thin grid lines may shimmer. |
| `isometric` | Angled diorama view through a long lens | render + finish | [silicon-baires](https://github.com/Aerolab/silicon-baires), 0BSD | Not orthographic, no generated city. Trees or roofs may block figures; transitions unwatched. |

### Toy and material

| STYLE | Look | Where | Idea source and licence | Approximations and known risks |
|---|---|---|---|---|
| `clay_stop_motion` | Lumpy plasticine, fingerprints, on twos, boil and flicker | render + finish | [blender-claymation-skill](https://github.com/angrypenguinpng/blender-claymation-skill), MIT; [clayvoyant](https://github.com/xIBBAx/clayvoyant), MIT | Lumps do not change between poses; the boil is a 2D wobble. Amounts are guesses. |
| `toy_bricks` | Glossy studded bricks | render | [ImportLDraw](https://github.com/TobyLobster/ImportLDraw), GPL-2.0 | Seams are painted, not gaps; far blocks have no studs. About 100k extra faces per set may strain a 4 GB card. |
| `weathered` | Chipped edges, grime, streaks, rust, moss | render | [patinel-shader](https://github.com/egenbearo1986/patinel-shader), GPL-3.0 | Shader only; wears every block edge. May be too heavy or too faint. |
| `popup_book` | Card colours, sets and people springing up, page turns | render + finish | [folio-popup-book](https://github.com/giaBaoJS/folio-popup-book), MIT | Squashed voxels, not folded paper. Opening frames are nearly flat and may z-fight. |

### Retro screen

| STYLE | Look | Where | Idea source and licence | Approximations and known risks |
|---|---|---|---|---|
| `vhs_crt` | Worn tape on a curved tube | finish | [ntsc-rs](https://github.com/ntsc-rs/ntsc-rs), MIT/ISC/Apache-2.0 (GUI GPL-3.0); [Cathode-Retro](https://github.com/DeadlyRedCube/Cathode-Retro), BSL-1.0 file, README says MIT | No real signal encode. Stripes may moire; edge lyrics bend inward. |
| `limited_palette` | Eight colours per place, big pixels, ordered dither | finish | [hitherdither](https://github.com/hbldh/hitherdither), MIT | Lyric colours are lost. Skies may band; faces lose detail. |
| `ps1` | Wobbling corners, big dithered pixels, close fog; on twos | render + finish | [godot-psx-style-demo](https://github.com/MenacingMecha/godot-psx-style-demo), MIT | No texture swim. Wobble strength and seams unknown (`STEP` in the file, never 0). |
| `ascii` | Coloured text characters, clean lyrics on top | finish | [BlendSCII](https://github.com/nvneik3d/BlendSCII), GPL-3.0; [ascii_shader_eevee](https://github.com/vickussya/ascii_shader_eevee), MIT | Faces may be unreadable; characters may flicker. |
| `noir_one_colour` | Hard black and white, only red kept | render + finish | [prod80 ReShade](https://github.com/prod80/prod80-ReShade-Repository), MIT | Warm sky or lamps may slip into the red window; night may crush. Non-red lyrics turn white. |
| `night_vision` | Green intensified image, grain, scope mask | finish | [night-vision-demo](https://github.com/Izzy-net/night-vision-demo), MIT | May wash out dusk; grain costs bitrate; mask may crop the planet. |
| `thermal` | Heat camera | render + finish | [obs-shaderfilter](https://github.com/exeldro/obs-shaderfilter), GPL-2.0 (own ramp; its upstream shader terms were not checked) | Temperatures are assigned, not simulated. Parts may merge into one colour. |

### Effects and transitions

| STYLE | Look | Where | Idea source and licence | Approximations and known risks |
|---|---|---|---|---|
| `point_dissolve` | Blocks and people break into rising slivers at cuts | render + finish | [dissolve-fx](https://github.com/dheeraj080/dissolve-fx), GPL-3.0-or-later | Slivers of real faces, coarse on the ground. The picture may look very empty at a cut. |
| `pixel_sort` | Sorted streaks, heavy at big moments | finish | [pixelsort](https://github.com/satyarth/pixelsort), MIT | May be faint on dark scenes or busy at drops. |
| `matrix_rain` | Dim green picture with falling glyphs | finish | [matrix](https://github.com/Rezmason/matrix), MIT | Rain is not on the 3D surfaces; night and space may be very dim. |
| `hologram` | Wire block edges, blue flickering projection | render + finish | [hologram-effect](https://github.com/jackhumbert/hologram-effect), MIT | Not see-through; flicker is deliberate; fine lines may shimmer. |
| `anaglyph` | Red-cyan 3D (needs glasses) | finish | [three.js](https://github.com/mrdoob/three.js) AnaglyphEffect, MIT | Warped from one frame and depth, not two cameras. Depth and comfort untested. |
| `datamosh` | The old shot drags in blocks into the new one | finish | [python-moshion](https://github.com/rjmoggach/python-moshion), MIT per its README | Imitation, not a corrupted stream. |

## What has been checked

- All style files compile and load, and each has `DESC` and `SOURCE`.
- All 28 pass a headless Blender dry run (`LOOK=none`, 21 frames, 9:16): no errors, no invalid node links, no image written.
- All 26 finishing passes run on synthetic pictures with the real lyric boxes from those dry runs; output has the right shape and range. Where `TEXT` is 1, lyric pixels come out unchanged.
- With `STYLE` unset: the dry-run numbers are byte-identical to the original scripts (9:16 and 4:5), the grade output is pixel-identical on synthetic frames, and the five shell scripts issue the same commands.

**Not checked:** any rendered picture, render time or graphics memory, the default `LOOK` parts together with a style (the light bake above all), Blender dry runs in 4:5, readability of the lyrics by eye, and video compression.

## Known limits of the engine

- There is no normal or object-ID pass, so outline styles cannot line block creases properly.
- There is no second camera render, so `anaglyph` is warped from depth.
- With `isometric`, the frame note still gives the planet radius as 27. Nothing that style runs uses it.

## Writing another style

The contract is at the top of `scripts/style.py`. Import `bpy`, `scipy` and `PIL` inside functions, never at the top (loading is refused). In depth, only the sky reads 1; use `style.planet_mask()` to find the planet. `meta["look_back_text"](k)` gives the lyric mask of an earlier frame.
