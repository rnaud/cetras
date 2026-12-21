# Cobalt Dash art provenance

## Menu frame and font (hand-drawn in code)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`. No AI generation was used for them. To regenerate them byte for byte, run:

    python3 games/cobalt-dash/source/ui/make_ui.py

- **Frame:** crystal-cavern chrome on deep indigo.
  - The PRESS START bar and the clear strip are edged with rows of small prisms, each with a lit face and a shaded face.
  - Bars have sharp 45° cut corners, and menu boxes have a faceted rim.
  - Jewels are cut gems, and gauge cells are slanted energy shards.
- **Font:** thin, slanted tech capitals with square bowls, an ice-white upper half over a glowing lower half, and an indigo drop shadow. All 38 glyphs are written out by hand in the script.
- **Palettes:**
  - Every palette shares indigo `0a0a26` as colour 1.
  - Text is periwinkle over ice white.
  - Accent runs from violet to cyan, so gold-slot lines glow cyan on top and violet below.
  - Highlight is magenta and pink; recess is dusk with amber.
  - The backdrop is `101e32`, the cavern teal at the bottom edge of the banner, so the banner runs on into the menu.
- **Layout (`scene.menu`):**
  - Title: `frameless`, left-aligned key/action lines under the banner, so the banner stays uncovered, with the prompt in a crystal start bar.
  - Clear: `minimal`, a single crystal strip across the stage, with a start bar.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, sky, tileset, sprites) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.
