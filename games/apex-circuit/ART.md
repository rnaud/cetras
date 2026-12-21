# Apex Circuit Art Provenance

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn as pixel art in code by `source/ui/make_ui.py`. No AI generation was used for
these sheets. Rerun the script to regenerate both sheets and their `.preview.png` files
byte for byte:

```sh
python3 games/apex-circuit/source/ui/make_ui.py
```

- **Frame:** the title menu box has a checkered-flag top and bottom edge over a red stripe,
  and red-and-cream kerb blocks down its sides. The HUD and header bars use a cream, red and
  asphalt speed-striped beam. Start lights mark the corners, a `>` speed chevron stands in
  for `.`, and the gauge cells lean forward.
- **Font:** an oblique racing face built from the shared 5x7 letters. Its top rows lean
  right, its upper half is bright and its lower half darker, and a heavy shadow down and to
  the right keeps it legible over the banner and the stage art.
- **Colours:** asphalt (colour 1 in every palette); racing red and flag cream; amber and
  start-light yellow; green for lit gauge cells. The screen backdrop is a dark pit-lane
  maroon.

The menus are laid out in `scene.menu`:
- **Title:** a left-aligned box below the banner, so the airships stay in view, with a
  PRESS START bar.
- **Clear screen:** the minimal layout: one kerb-edged strip (GRAND PRIX WON, then the result and
  grade) with the aurora horizon above it and the last view of the final circuit below it, and a
  PRESS START bar.

## Other art

The title banner, HUD portrait, horizon, karts and pylons (`*_nb3.png`) are earlier Nano
Banana 3 art. The project history records them.
