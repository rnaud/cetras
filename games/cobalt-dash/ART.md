# Cobalt Dash art provenance

## Menu frame and font (hand-drawn in code from a Nano Banana 3 exploration)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`, redrawn by hand FROM the Nano Banana 3 title-menu exploration below.
The exploration is a reference for the look, not an art input: the script does not read it,
and no generation runs during builds. To regenerate the sheets byte for byte, run:

    python3 games/cobalt-dash/source/ui/make_ui.py

**Exploration (provenance):**

- File: `cobalt-dash_ui_menu_b.png` (1024×1024), kept outside the repository
- Model: `gemini-nano-banana-3`
- Generated: 2026-12-21T16:16:28Z
- Direction: "Frosted ice glass with icicles hanging from the top edge"
- Reference image: `art/title_banner_nb3.png`
- SHA-256: `4834f4cde8f475db9e4861c6c22fd37cf9f63ead97bae3cba0624b9f1b052f9a`
- Full prompt: "Original Super Nintendo menu art for COBALT DASH, an action platformer. Frosted ice glass with icicles hanging from the top edge. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

**What was redrawn from it:**

- **Frame:** frosted ice glass on night navy.
  - Menu boxes have a chunky pale-ice rim with a navy outline and rounded corners. Short icicles drip off the rim into the box, and the corners carry a drip of their own. The flipped bottom edge shows the same drips as frost growing up from the rim.
  - The PRESS START bar and the clear strip are ice slabs: a navy outline, a two-pixel white band and a navy inner line, with rounded pale-ice ends.
  - HUD bar pieces (beam, pillar, joint) use the same slab profile in pale ice.
  - The jewel is a small ice crystal, white on its lit facets and violet in shade. The bullet is a frost dot.
  - Gauge cells are slanted ice shards: dull frost when empty, white and violet when lit. Heart and pip sockets are frost outlines.
- **Font:** the same thin, slanted tech capitals, with all 38 glyphs written out by hand in the script. Each letter is now one ice-white tone over a navy drop shadow. The shadow moved from tone 1 to tone 2, because panel letters keep only tones 2 and 3 over the frosted fill, so a tone-1 shadow would vanish.
- **Palettes:**
  - Every palette shares the frosted steel blue `3b6686` as colour 1, the fill of every box and bar.
  - Text is navy `0e1527` and ice white `e8f8ff`.
  - Accent is navy and pale ice `aacad5`, used for the rim, the START line, the prompt and the HUD stage name.
  - Highlight is violet `9a5cf0` and ice white. This is the only place the game's violet crystal survives: jewels, lit gauge cells, the HUD gem and the phase tower.
  - Recess is deep frost `2b4760` and light frost `759cb1`.
  - The backdrop is `0d1528`, the navy sampled under the mock-up's banner.
- **Layout (`scene.menu`):**
  - Title: 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save) straight on the dark water under the banner, with an ice crystal as the cursor. The exploration's glass box, control lines and start bar are left out to keep the title simple.
  - Clear: `minimal`, a single ice-slab strip across the stage, with a start bar.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, sky, tileset, sprites) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.

## Title screen (`art/title_screen.png`)

- **Picture:** `art/title_banner_nb3.png` (1344×756, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save), in slanted letters in ice blue that pulse violet, with the moth-winged runner from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
