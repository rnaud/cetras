# Apex Circuit Art Provenance

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Redrawn by hand as pixel art in code by `source/ui/make_ui.py`, FROM a Nano Banana 3
exploration the user chose. The exploration is a reference read by eye, not an art input:
nothing reads it during the build, and generation never runs during builds. Rerun the
script to regenerate both sheets and their `.preview.png` files byte for byte:

```sh
python3 games/apex-circuit/source/ui/make_ui.py
```

**Exploration (option C):**
- File: `apex-circuit_ui_menu_c.png` (1024×1024), kept on the user's computer, not in the repository
- Model: `gemini-nano-banana-3`
- Generated: 2026-12-21T16:16:20Z
- Direction: "Pit-lane LED scoreboard with orange dot-matrix lettering"
- Reference image: `art/title_banner_nb3.png`
- SHA-256: `b7b6888342b9de813d778c1922878a904e32844e6b4b8923d00f181cd4e52a01`
- Prompt: "Original Super Nintendo menu art for APEX CIRCUIT, a Mode 7 kart racer. Pit-lane LED
  scoreboard with orange dot-matrix lettering. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

What was taken from it:
- **Frame:** the title menu box is a brass rim (an orange-lit outer edge over two rows of
  brass) round a dark leather-brown fill, with a small square riveted plate in each corner
  and lit LED lamps inside the corners. The PRESS START bar and the clear strip are edged
  with a brass rule over a row of square LED blocks, every other one lit; the bar's ends
  are brass rules whose corners hold one orange lamp, and a lit lamp marks its right end.
  The HUD bars (unused by this kit's in-race HUD) take the same LED rail and rules, so they
  meet the corners the same way. `.` on a menu line is one square LED, the gauge cells are
  LED segments (dark when off, lit when on).
- **Font:** an upright LED dot-matrix face built from the shared 5x7 letters. Dots on a
  checkerboard are bright lamp cores; a dot between two of them in a straight run is dimmed
  to a brass glow, so each stroke reads as a row of separate lamps, while corners, stroke
  ends and diagonals stay bright (D and O stay distinct). A dark outline round every dot
  keeps the HUD legible over the sky.
- **Colours:** dark leather brown (colour 1 in every palette); brass and cream (menu lines);
  brass and LED orange (first line, PRESS START, the frame); orange and hot amber (lit
  lamps and gauge cells); dark LED-off browns (empty gauge cells). The screen backdrop is
  the near-black of an LED panel.

The menus are laid out in `scene.menu`:
- **Title:** the choices alone, straight on the dark LED panel under the banner: GRAND PRIX,
  and CONTINUE once a cup is saved, with an amber lamp as the cursor. The exploration's box,
  control lines and PRESS START bar are left out to keep the title simple.
- **Clear screen:** the minimal layout: one LED-edged strip (GRAND PRIX WON, then the
  result and grade) with the aurora horizon above it and the last view of the final
  circuit below it, and a PRESS START bar.

## Other art

The title banner, HUD portrait, horizon, karts and pylons (`*_nb3.png`) are earlier Nano
Banana 3 art. The project history records them.

## Title screen (`art/title_screen.png`)

- **Picture:** `art/title_banner_nb3.png` (1344×756, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** GRAND PRIX and CONTINUE (once there is a save), in slanted letters in sunset orange, with the red racer from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
