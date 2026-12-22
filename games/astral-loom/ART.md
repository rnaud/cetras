# Astral Loom art provenance

## Menu frame and font (hand-drawn in code from a Nano Banana 3 exploration)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`, by hand, following a Nano Banana 3 title-menu exploration. The exploration
is a reference to redraw from, not an art input: the script does not read it, and no image is
generated when the script or the build runs. To regenerate the sheets byte for byte, run:

    python3 games/astral-loom/source/ui/make_ui.py

**Exploration provenance:**

- File: `astral-loom_ui_menu_b.png` (1024×1024; kept outside the repository)
- Model: `gemini-nano-banana-3`
- Generated: 2026-12-21T16:16:40Z
- Reference image: `art/title_banner_nb3.png`
- SHA-256: `dafc910f120470d2863646fc2ff2690ff309e261cf95e9be089142882a8ca0b6`
- Direction: "Classic 16-bit JRPG navy window with silver filigree corners"
- Full prompt: "Original Super Nintendo menu art for ASTRAL LOOM, a turn-based role-playing game. Classic
  16-bit JRPG navy window with silver filigree corners. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

**What was redrawn from it:**

- **Frame:** a classic JRPG window with a navy fill and a thin silver double rule: a navy outline, a
  bright silver line, a navy gap and a mid-silver line. At each window corner the bright rule ties a
  small loop and the inner rule curls in as a silver filigree scroll. The HUD bars, the RPG battle
  and overworld windows and the PRESS START bar use the same rules, with rounded corners and a
  smaller scroll. The ribbon (the PRESS START bar edge and the battle window's divider) is a bright
  line over a dotted silver line. The jewel is a small gold five-point star (the right end of the
  PRESS START bar and the overworld message; silver where the RPG kit draws it in the accent palette,
  as the battle cursor and the message's left end). The bullet is a small silver dot. The gauge cells
  are small beads, a slate ring when empty and bright silver when lit.
- **Font:** unchanged: serif capitals, the 5×7 base letters with serifs added where a stem or an arm
  ends on the cap line or the baseline, and A, C, G, J, M, O, Q, S and W redrawn by hand. Only the
  colours changed: the upper half is in tone 3 and the lower half in tone 2, with a navy shadow.
- **Palettes:** every palette shares navy `192440` as colour 1. Text is silver `c4cad8` and white
  `f4f6ff`; accent is mid silver `9ca3b4` and bright silver `d8dce8`; highlight is dark gold
  `b08030` and gold `e8c060`; recess is slate `6d727d` and bright silver `d8dce8`. The backdrop is
  `0c1022`.
- **Layout (`scene.menu`):**
  - Title: a small filigree window under the banner with NEW GAME and CONTINUE (greyed until there
    is a save) and the gold star as the cursor.
  - Clear: the `full` layout, with a header plaque and the result written straight over the
    sanctum art.
- **Not matched:** the exploration's button hints and PRESS START bar are left out to keep the
  title simple.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, overworld, battle backdrop and sprites, tileset) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.

## Title screen (`art/title_screen.png`)

- **Picture:** `art/title_banner_nb3.png` (1344×756, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** NEW GAME and CONTINUE (once there is a save), in round letters in moonlit gold, with the young mage from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
