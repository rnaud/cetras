# Sunstone Keep art provenance

## Menu frame and font (hand-drawn in code from a Nano Banana 3 exploration)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`. The look is redrawn by hand from a Nano Banana 3 title-menu
exploration (below). The exploration is a reference only: the script does not read it,
it is not an art input, and no generation runs during builds. To regenerate the sheets
byte for byte, run:

    python3 games/sunstone-keep/source/ui/make_ui.py

**Exploration (reference, kept outside the repository):**

- File: `sunstone-keep_ui_menu_c.png` (1024×1024)
- Model: `gemini-nano-banana-3`
- Generated: 2026-12-21T16:16:00Z
- Direction: "Lapis lazuli and gold cartouche border with scarab corners"
- Reference image sent with the request: `art/title_banner_nb3.png`
- SHA-256: `3c695b6f45d36764505ffb6f4151befdca80259be2d9dd2a29e635711b98e40e`
- Full prompt: "Original Super Nintendo menu art for SUNSTONE KEEP, a top-down action adventure. Lapis lazuli and gold cartouche border with scarab corners. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

The colours below were sampled from it: lapis `294171` (fleck `6b7995`, deep `1d2c55`),
gold `d0a667` (highlight `f0d080`), bronze `8f6136`, dark umber `3b2522` and a dark brown
backdrop.

- **Frame:** a lapis-lazuli cartouche.
  - The menu box is a double gold rule (umber outline, gold, umber gap, gold) around a lapis field, with a small gold rosette inside each corner.
  - The HUD bars use the same double gold rule. Every screen corner holds a square gold boss with an umber ring and a gold eye; the rules run into its rim.
  - The PRESS START and dialogue bars carry the same double rule in ivory over a lapis band studded with small ivory stars.
  - Jewels are gold scarabs (corners of the clear box, right end of the PRESS START bar). The bullet is a small gold diamond.
  - Gauge cells are round beads, lapis when empty and gold when lit. The heart sockets are hearts cut into the lapis, opaque so the HUD shows no holes around the hearts.
- **Font:** unchanged in shape: heavy chiselled capitals with 2-pixel stems and hairline bars, stems sliced at a slant where they meet the cap line and the baseline. C, G, M and W are redrawn by hand. Only the colours changed: tone 2 is the letter, tone 3 its dark lower-right edge (and the slash of the 0).
- **Palettes:** every palette shares lapis `294171` as colour 1.
  - Text is ivory `f8ecc8` with a dark umber edge.
  - Accent (frames and the START line) is gold `d0a667` with umber `3b2522`.
  - Highlight (scarabs, lit beads, highlighted words) is pale gold `f0d080` with bronze `8f6136`.
  - Recess (sockets, empty beads, items not yet found) is deep lapis `1d2c55` with fleck `6b7995`.
  - The backdrop is dark brown `2a1c18`.
- **Layout (`scene.menu`):**
  - Title: 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save) under the banner, with the gold scarab as the cursor. The exploration's cartouche, control lines and start bar are left out to keep the title simple.
  - Clear: the `panel` layout, a header plaque and a 24-wide box of results with a scarab in each inner corner, It keeps the room's rows clear.
- **Not matched:** the exploration edges the whole screen with a lapis border, which `scene.menu` cannot draw.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, tileset, sprites) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.

## Title screen (`art/title_screen.png`)

- **Picture:** `art/title_banner_nb3.png` (1344×756, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save), in block letters in sun gold, with the walking scarab from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
