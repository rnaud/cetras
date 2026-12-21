# Solar Strike Art Provenance

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn as pixel art in code by `source/ui/make_ui.py`. No AI generation was used for
these sheets. Rerun the script to regenerate both sheets and their `.preview.png` files
byte for byte:

```sh
python3 games/solar-strike/source/ui/make_ui.py
```

- **Frame:** riveted brass pipes for the bars, quarter-cog corners, and a gear-rack ribbon
  for the PRESS START bar and the victory strip. A furnace-lit cog serves as the jewel, a
  domed rivet stands in for `.`, and the gauge cells are copper capsules.
- **Font:** a heavy arcade fighting face. Every stroke is two pixels wide, and the letters
  that would clog (M, W, N, K, X and others) are hand-cut. The ivory top is banded over
  brass, inside a full dark outline.
- **Colours:** forge soot (colour 1 in every palette); brass and ivory; copper and brass
  gold; furnace red and spark yellow; amber charge.

The menus are laid out in `scene.menu`:
- **Title:** frameless, centred lines under the banner, with a gear-rack PRESS START bar.
- **Clear screen:** a minimal strip on rows 7-11, so the stage and the fighters stay in view.

## Other art

The title banner, HUD portrait, fighters and stages (`*_nb3.png`) are earlier Nano Banana 3
art. The project history records them.
