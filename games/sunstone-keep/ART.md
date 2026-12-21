# Sunstone Keep art provenance

## Menu frame and font (hand-drawn in code)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`. No AI generation was used for them. To regenerate them byte for byte, run:

    python3 games/sunstone-keep/source/ui/make_ui.py

- **Frame:** carved sandstone tablets.
  - A terracotta edge with a gold inlay line and a carved groove.
  - Corners are cut off, and the menu-box corners hold a small gold sun disc.
  - The PRESS START and dialogue bars carry a frieze of step pyramids.
  - Jewels are rayed sun glyphs in turquoise, and gauge cells are carved slots.
- **Font:** heavy chiselled capitals: 2-pixel stems and hairline bars, with stems sliced at a slant where they meet the cap line and the baseline. Each letter is cut into the stone in deep brown, with a sunlit lower-right wall. C, G, M and W are redrawn by hand.
- **Palettes:** every palette shares sand `dab074` as colour 1.
  - Text is deep brown with a cream edge.
  - Accent is terracotta with gold.
  - Highlight is turquoise.
  - Recess is shadowed sand with gold.
  - The backdrop is dark umber `2e1a12`.
- **Layout (`scene.menu`):**
  - Title: a wide 30×11 stone tablet under the banner, with left-aligned key/action lines, above a frieze start bar.
  - Clear: the `panel` layout, a header plaque and a tablet of results, which keeps the room map's rows clear.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, tileset, sprites) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.
