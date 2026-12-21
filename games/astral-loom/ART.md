# Astral Loom art provenance

## Menu frame and font (hand-drawn in code)

`art/ui_frame.pixels.json` and `art/ui_font.pixels.json` are drawn pixel by pixel by
`source/ui/make_ui.py`. No AI generation was used for them. To regenerate them byte for byte, run:

    python3 games/astral-loom/source/ui/make_ui.py

- **Frame:** a midnight-blue storybook window. A bright gold outer rule curls into a small scroll at each corner, with a fine dotted dark-gold inner rule. The HUD bars use the same curled corners. Jewels are four-point stars, and gauge cells are small glass beads.
- **Font:** serif capitals, white on the upper half and pale blue below, with a navy drop shadow. The serifs are added to the 5×7 base letters where a stem or an arm ends on the cap line or the baseline. A, C, G, J, M, O, Q, S and W are redrawn by hand.
- **Palettes:** every palette shares navy `0e1446` as colour 1. Text is pale blue and white; accent is two golds; highlight is cyan; recess is slate with star yellow. The backdrop is `0a0a28`.
- **Layout (`scene.menu`):**
  - Title: a centred 24×13 window under the banner, holding the start, resume and control lines and the prompt.
  - Clear: the `full` layout, with a header plaque and the result written straight over the sanctum art.

## Other art

The `*_nb3` pictures (title banner, HUD portrait, overworld, battle backdrop and sprites, tileset) came from the earlier Nano Banana 3 pass and are not changed by the menu sheets.
